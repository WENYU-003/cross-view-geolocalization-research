#!/usr/bin/env python3
"""Bounded DTU archive throughput benchmark for NSCC CPU jobs.

Only byte ranges from official Query/Satellite TAR files are requested. Sample
payloads are deleted after each mode; JSON/CSV metrics and a recommended env
file are retained under OUTPUT_ROOT.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_BASE_URL = "https://archive.compute.dtu.dk/files/public/projects/MMLandmarks"
DATASET_GIB = 447
MAX_SAMPLE_BYTES = 64 * 1024 * 1024
MAX_CURL_PARALLEL = 6
MAX_ARIA2_CONNECTIONS = 8
MAX_ARIA2_TEST_BYTES = 64 * 1024 * 1024


@dataclass
class TransferResult:
    mode: str
    transfer_id: int
    url: str
    backend: str
    connections: int
    return_code: int
    http_code: int | None
    range_supported: bool
    bytes_received: int
    seconds: float
    bytes_per_second: float
    success: bool
    error: str


def parse_curl_metrics(stdout: str) -> tuple[int | None, int, float, float]:
    marker = "__MML_METRICS__"
    line = next((item for item in stdout.splitlines() if item.startswith(marker)), "")
    if not line:
        return None, 0, 0.0, 0.0
    fields = line.removeprefix(marker).split("|")
    if len(fields) != 4:
        return None, 0, 0.0, 0.0
    try:
        return int(fields[0]), int(float(fields[1])), float(fields[2]), float(fields[3])
    except ValueError:
        return None, 0, 0.0, 0.0


def content_range_matches(headers: str, end_byte: int) -> bool:
    expected = f"content-range: bytes 0-{end_byte}/"
    return expected in headers.lower()


def run_curl_transfer(
    *, mode: str, transfer_id: int, url: str, sample_bytes: int, work_dir: Path,
    connect_timeout: int, max_seconds: int
) -> TransferResult:
    output_path = work_dir / f"{mode}_{transfer_id}.sample"
    header_path = work_dir / f"{mode}_{transfer_id}.headers"
    end_byte = sample_bytes - 1
    command = [
        "curl", "--fail", "--location", "--silent", "--show-error",
        "--range", f"0-{end_byte}",
        "--max-filesize", str(sample_bytes),
        "--connect-timeout", str(connect_timeout),
        "--max-time", str(max_seconds),
        "--dump-header", str(header_path),
        "--output", str(output_path),
        "--write-out",
        "__MML_METRICS__%{http_code}|%{size_download}|%{speed_download}|%{time_total}\\n",
        url,
    ]
    started = time.monotonic()
    error = ""
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, timeout=max_seconds + 10, check=False
        )
        return_code = completed.returncode
        http_code, reported_bytes, reported_speed, reported_seconds = parse_curl_metrics(
            completed.stdout
        )
        error = completed.stderr.strip()
    except subprocess.TimeoutExpired:
        return_code = 124
        http_code, reported_bytes, reported_speed, reported_seconds = None, 0, 0.0, 0.0
        error = "benchmark process timeout"

    wall_seconds = max(time.monotonic() - started, 1e-9)
    actual_bytes = output_path.stat().st_size if output_path.exists() else 0
    bytes_received = max(actual_bytes, reported_bytes)
    headers = header_path.read_text(encoding="latin-1") if header_path.exists() else ""
    range_supported = http_code == 206 and content_range_matches(headers, end_byte)
    seconds = reported_seconds if reported_seconds > 0 else wall_seconds
    speed = reported_speed if reported_speed > 0 else bytes_received / seconds
    success = (
        return_code == 0
        and range_supported
        and bytes_received == sample_bytes
        and actual_bytes == sample_bytes
    )
    if not success and not error:
        error = "range, size, or HTTP status validation failed"
    output_path.unlink(missing_ok=True)
    header_path.unlink(missing_ok=True)
    return TransferResult(
        mode=mode,
        transfer_id=transfer_id,
        url=url,
        backend="curl",
        connections=1,
        return_code=return_code,
        http_code=http_code,
        range_supported=range_supported,
        bytes_received=bytes_received,
        seconds=seconds,
        bytes_per_second=speed,
        success=success,
        error=error,
    )


def run_curl_mode(
    *, parallel: int, urls: list[str], sample_bytes: int, work_dir: Path,
    connect_timeout: int, max_seconds: int
) -> tuple[list[TransferResult], float]:
    mode = "curl_single" if parallel == 1 else f"curl_parallel_{parallel}"
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=parallel) as executor:
        futures = [
            executor.submit(
                run_curl_transfer,
                mode=mode,
                transfer_id=index,
                url=urls[index],
                sample_bytes=sample_bytes,
                work_dir=work_dir,
                connect_timeout=connect_timeout,
                max_seconds=max_seconds,
            )
            for index in range(parallel)
        ]
        results = [future.result() for future in futures]
    return results, max(time.monotonic() - started, 1e-9)


def run_aria2_mode(
    *, url: str, expected_bytes: int, connections: int, work_dir: Path,
    log_dir: Path, connect_timeout: int, max_seconds: int, range_supported: bool
) -> tuple[list[TransferResult], float]:
    mode = f"aria2_{connections}_connections"
    output_name = f"{mode}.sample"
    output_path = work_dir / output_name
    log_path = log_dir / f"{mode}.log"
    if shutil.which("aria2c") is None:
        result = TransferResult(
            mode=mode, transfer_id=0, url=url, backend="aria2", connections=connections,
            return_code=127, http_code=None, range_supported=range_supported,
            bytes_received=0, seconds=0.0, bytes_per_second=0.0, success=False,
            error="aria2c is not installed or not on PATH",
        )
        return [result], 0.0

    command = [
        "aria2c",
        "--allow-overwrite=true", "--auto-file-renaming=false",
        "--continue=true", "--file-allocation=none",
        f"--max-connection-per-server={connections}", f"--split={connections}",
        "--min-split-size=1M",
        f"--connect-timeout={connect_timeout}", f"--timeout={connect_timeout}",
        "--max-tries=2", "--retry-wait=3",
        f"--dir={work_dir}", f"--out={output_name}",
        f"--log={log_path}", "--log-level=notice", "--console-log-level=warn",
        url,
    ]
    started = time.monotonic()
    error = ""
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, timeout=max_seconds, check=False
        )
        return_code = completed.returncode
        error = completed.stderr.strip()
    except subprocess.TimeoutExpired:
        return_code = 124
        error = "aria2 benchmark timeout; sample files were removed"
    elapsed = max(time.monotonic() - started, 1e-9)
    bytes_received = output_path.stat().st_size if output_path.exists() else 0
    success = return_code == 0 and range_supported and bytes_received == expected_bytes
    if not success and not error:
        error = "aria2 range or output-size validation failed"
    output_path.unlink(missing_ok=True)
    (work_dir / f"{output_name}.aria2").unlink(missing_ok=True)
    result = TransferResult(
        mode=mode, transfer_id=0, url=url, backend="aria2", connections=connections,
        return_code=return_code, http_code=None,
        range_supported=range_supported, bytes_received=bytes_received, seconds=elapsed,
        bytes_per_second=bytes_received / elapsed, success=success, error=error,
    )
    return [result], elapsed


def probe_range_and_size(
    *, url: str, work_dir: Path, connect_timeout: int, max_seconds: int
) -> tuple[bool, int, str]:
    output_path = work_dir / "aria2_range_probe.sample"
    header_path = work_dir / "aria2_range_probe.headers"
    command = [
        "curl", "--fail", "--location", "--silent", "--show-error",
        "--range", "0-0", "--max-filesize", "1",
        "--connect-timeout", str(connect_timeout), "--max-time", str(max_seconds),
        "--dump-header", str(header_path), "--output", str(output_path), url,
    ]
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, timeout=max_seconds + 10, check=False
        )
        headers = header_path.read_text(encoding="latin-1") if header_path.exists() else ""
        matches = re.findall(r"(?im)^content-range:\s*bytes\s+0-0/(\d+)\s*$", headers)
        total_bytes = int(matches[-1]) if matches else 0
        supported = completed.returncode == 0 and output_path.stat().st_size == 1 and total_bytes > 0
        error = completed.stderr.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError):
        supported, total_bytes, error = False, 0, "aria2 target Range probe failed"
    output_path.unlink(missing_ok=True)
    header_path.unlink(missing_ok=True)
    return supported, total_bytes, error


def aggregate(mode: str, results: list[TransferResult], wall_seconds: float) -> dict[str, Any]:
    total_bytes = sum(item.bytes_received for item in results)
    failures = sum(not item.success for item in results)
    throughput = total_bytes / wall_seconds if wall_seconds > 0 else 0.0
    return {
        "mode": mode,
        "transfers": len(results),
        "failures": failures,
        "failure_rate": failures / len(results) if results else 1.0,
        "range_supported": all(item.range_supported for item in results),
        "bytes_received": total_bytes,
        "wall_seconds": wall_seconds,
        "total_bytes_per_second": throughput,
        "total_mib_per_second": throughput / (1024 * 1024),
        "estimated_days_for_447_gib": (DATASET_GIB * 1024**3 / throughput / 86400)
        if throughput > 0 else None,
    }


def choose_recommendation(aggregates: list[dict[str, Any]], aria_connections: int) -> dict[str, Any]:
    by_mode = {item["mode"]: item for item in aggregates}
    stable = lambda item: bool(
        item and item["failure_rate"] == 0 and item["range_supported"]
        and item["total_bytes_per_second"] > 0
    )
    selected = by_mode.get("curl_single")
    reason = "single curl is the conservative fallback"

    curl3 = by_mode.get("curl_parallel_3")
    if stable(selected) and stable(curl3) and curl3["total_bytes_per_second"] >= 1.15 * selected["total_bytes_per_second"]:
        selected = curl3
        reason = "3-shard curl improved throughput by at least 15% with zero failures"

    curl6 = by_mode.get("curl_parallel_6")
    if stable(selected) and stable(curl3) and stable(curl6) and curl6["total_bytes_per_second"] >= 1.20 * curl3["total_bytes_per_second"]:
        selected = curl6
        reason = "6-shard curl improved over stable 3-shard curl by at least 20%"

    aria_mode = f"aria2_{aria_connections}_connections"
    aria = by_mode.get(aria_mode)
    if stable(selected) and stable(aria) and aria["total_bytes_per_second"] >= 1.20 * selected["total_bytes_per_second"]:
        return {
            "status": "recommended", "backend": "aria2", "parallel_shards": 1,
            "aria2_connections": aria_connections, "selected_mode": aria_mode,
            "reason": "aria2 improved over the best stable curl mode by at least 20%; use one shard at a time to avoid multiplying server load",
        }
    if stable(selected):
        parallel = 1 if selected["mode"] == "curl_single" else int(selected["mode"].rsplit("_", 1)[1])
        return {
            "status": "recommended", "backend": "curl", "parallel_shards": parallel,
            "aria2_connections": 1, "selected_mode": selected["mode"], "reason": reason,
        }
    return {
        "status": "manual_review", "backend": "curl", "parallel_shards": 1,
        "aria2_connections": 1, "selected_mode": None,
        "reason": "no zero-failure mode with confirmed HTTP Range support",
    }


def write_outputs(
    run_dir: Path, args: argparse.Namespace, results: list[TransferResult],
    aggregates: list[dict[str, Any]], recommendation: dict[str, Any]
) -> None:
    with (run_dir / "transfers.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(asdict(results[0]).keys()))
        writer.writeheader()
        writer.writerows(asdict(item) for item in results)
    report = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "sample_bytes_per_transfer": args.sample_bytes,
        "base_url": args.base_url,
        "parallel_levels": args.parallel_levels,
        "aria2_connections": args.aria2_connections,
        "aggregates": aggregates,
        "recommendation": recommendation,
        "evidence_boundary": "NSCC bounded network benchmark; not dataset integrity or reproduction evidence",
    }
    (run_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    env_lines = [
        f"# status={recommendation['status']}",
        f"# selected_mode={recommendation['selected_mode']}",
        f"# reason={recommendation['reason']}",
        f"MML_TRANSFER_BACKEND={recommendation['backend']}",
        f"MML_PARALLEL={recommendation['parallel_shards']}",
        f"MML_ARIA2_CONNECTIONS={recommendation['aria2_connections']}",
    ]
    (run_dir / "recommended.env").write_text("\n".join(env_lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-root", required=True, type=Path)
    parser.add_argument("--scratch-root", required=True, type=Path)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--sample-bytes", type=int, default=8 * 1024 * 1024)
    parser.add_argument("--parallel-levels", type=int, nargs="+", default=[3, 6])
    parser.add_argument("--aria2-connections", type=int, default=4)
    parser.add_argument("--connect-timeout", type=int, default=30)
    parser.add_argument("--max-seconds", type=int, default=180)
    parser.add_argument("--skip-aria2", action="store_true")
    args = parser.parse_args()

    if not 1 <= args.sample_bytes <= MAX_SAMPLE_BYTES:
        parser.error(f"--sample-bytes must be between 1 and {MAX_SAMPLE_BYTES}")
    if any(level not in (3, 6) for level in args.parallel_levels):
        parser.error("--parallel-levels accepts only the reviewed 3 and 6 shard modes")
    if max(args.parallel_levels, default=1) > MAX_CURL_PARALLEL:
        parser.error(f"curl parallelism is capped at {MAX_CURL_PARALLEL}")
    if not 1 <= args.aria2_connections <= MAX_ARIA2_CONNECTIONS:
        parser.error(f"aria2 connections must be 1..{MAX_ARIA2_CONNECTIONS}")

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output_root = args.output_root.expanduser().resolve()
    scratch_root = args.scratch_root.expanduser().resolve()
    run_dir = output_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    benchmark_scratch = scratch_root / ".mml-download" / "benchmark-samples"
    benchmark_scratch.mkdir(parents=True, exist_ok=True)
    urls = [f"{args.base_url}/query/satellite/images_{index:03d}.tar" for index in range(10)]
    all_results: list[TransferResult] = []
    aggregates: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="samples-", dir=benchmark_scratch) as temp_dir:
        work_dir = Path(temp_dir)
        url_cursor = 0
        for parallel in [1, *args.parallel_levels]:
            selected_urls = urls[url_cursor : url_cursor + parallel]
            url_cursor += parallel
            results, elapsed = run_curl_mode(
                parallel=parallel, urls=selected_urls, sample_bytes=args.sample_bytes,
                work_dir=work_dir, connect_timeout=args.connect_timeout,
                max_seconds=args.max_seconds,
            )
            all_results.extend(results)
            aggregates.append(aggregate(results[0].mode, results, elapsed))

        if not args.skip_aria2:
            aria_url = f"{args.base_url}/query/text/images_000.tar"
            range_supported, aria_bytes, probe_error = probe_range_and_size(
                url=aria_url, work_dir=work_dir, connect_timeout=args.connect_timeout,
                max_seconds=min(args.max_seconds, 30),
            )
            if not range_supported or not 1 <= aria_bytes <= MAX_ARIA2_TEST_BYTES:
                results = [TransferResult(
                    mode=f"aria2_{args.aria2_connections}_connections",
                    transfer_id=0, url=aria_url, backend="aria2",
                    connections=args.aria2_connections, return_code=1,
                    http_code=None, range_supported=range_supported,
                    bytes_received=0, seconds=0.0, bytes_per_second=0.0,
                    success=False,
                    error=probe_error or f"remote size {aria_bytes} exceeds safe aria2 test cap {MAX_ARIA2_TEST_BYTES}",
                )]
                elapsed = 0.0
            else:
                results, elapsed = run_aria2_mode(
                    url=aria_url, expected_bytes=aria_bytes,
                    connections=args.aria2_connections, work_dir=work_dir,
                    log_dir=run_dir,
                    connect_timeout=args.connect_timeout, max_seconds=args.max_seconds,
                    range_supported=range_supported,
                )
            all_results.extend(results)
            aggregates.append(aggregate(results[0].mode, results, elapsed))

    recommendation = choose_recommendation(aggregates, args.aria2_connections)
    write_outputs(run_dir, args, all_results, aggregates, recommendation)
    print(json.dumps({"run_dir": str(run_dir), "aggregates": aggregates, "recommendation": recommendation}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
