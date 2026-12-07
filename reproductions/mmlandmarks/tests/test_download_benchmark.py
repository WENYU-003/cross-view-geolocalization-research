#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


PAYLOAD = bytes(range(256)) * 4096


class RangeHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/ignore-range":
            self.send_response(200)
            self.send_header("Content-Length", str(len(PAYLOAD)))
            self.end_headers()
            try:
                self.wfile.write(PAYLOAD)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return
        range_header = self.headers.get("Range", "")
        if not range_header.startswith("bytes=0-"):
            self.send_error(416)
            return
        end = min(int(range_header.split("-", 1)[1]), len(PAYLOAD) - 1)
        body = PAYLOAD[: end + 1]
        self.send_response(206)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Range", f"bytes 0-{end}/{len(PAYLOAD)}")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args: object) -> None:
        return


def main() -> int:
    scripts_dir = Path(__file__).resolve().parents[1] / "scripts"
    repo_script = scripts_dir / "benchmark_download.py"
    sys.path.insert(0, str(scripts_dir))
    from benchmark_download import choose_recommendation, run_curl_transfer
    server = ThreadingHTTPServer(("127.0.0.1", 0), RangeHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with tempfile.TemporaryDirectory(prefix="mml-benchmark-test-") as temp_dir:
            output_root = Path(temp_dir) / "outputs"
            base_url = f"http://127.0.0.1:{server.server_port}"
            completed = subprocess.run(
                [
                    "python3", str(repo_script), "--output-root", str(output_root),
                    "--scratch-root", str(Path(temp_dir) / "scratch"),
                    "--base-url", base_url, "--sample-bytes", "65536",
                    "--parallel-levels", "3", "6", "--max-seconds", "10",
                    "--skip-aria2",
                ],
                capture_output=True, text=True, check=False,
            )
            if completed.returncode != 0:
                raise AssertionError(completed.stderr or completed.stdout)
            run_dirs = list(output_root.iterdir())
            assert len(run_dirs) == 1
            report = json.loads((run_dirs[0] / "report.json").read_text())
            assert [item["mode"] for item in report["aggregates"]] == [
                "curl_single", "curl_parallel_3", "curl_parallel_6"
            ]
            assert all(item["failure_rate"] == 0 for item in report["aggregates"])
            assert all(item["range_supported"] for item in report["aggregates"])
            assert (run_dirs[0] / "transfers.csv").is_file()
            assert (run_dirs[0] / "recommended.env").is_file()
            assert not any(path.name.endswith(".sample") for path in run_dirs[0].rglob("*"))
            assert not any(
                path.name.endswith(".sample")
                for path in (Path(temp_dir) / "scratch").rglob("*")
            )

            unsafe = run_curl_transfer(
                mode="range_guard", transfer_id=0,
                url=f"{base_url}/ignore-range", sample_bytes=65536,
                work_dir=Path(temp_dir), connect_timeout=2, max_seconds=5,
            )
            assert not unsafe.success
            assert not unsafe.range_supported
            assert unsafe.bytes_received <= 65536

            policy = choose_recommendation(
                [
                    {"mode": "curl_single", "failure_rate": 0, "range_supported": True, "total_bytes_per_second": 100},
                    {"mode": "curl_parallel_3", "failure_rate": 0, "range_supported": True, "total_bytes_per_second": 120},
                    {"mode": "curl_parallel_6", "failure_rate": 0, "range_supported": True, "total_bytes_per_second": 140},
                ],
                aria_connections=4,
            )
            assert policy["selected_mode"] == "curl_parallel_3"
    finally:
        server.shutdown()
        server.server_close()
    print("Bounded download benchmark test passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
