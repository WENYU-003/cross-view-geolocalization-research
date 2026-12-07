#!/usr/bin/env python3
"""Validate resilient-downloader state without reading every extracted image."""

from __future__ import annotations

import argparse
import re
from pathlib import Path


OFFICIAL_SHARDS = {
    "query": {"ground": 4, "satellite": 10, "text": 1},
    "index": {"ground": 80, "satellite": 120},
    "train": {"ground": 80, "satellite": 200, "text": 1},
}
OFFICIAL_DATA_COMMIT = "25c3ba99f7507942b563338b615560591c354d0d"
MD5_RE = re.compile(r"^[0-9a-f]{32}$")


def parse_marker(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    return values


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", required=True, type=Path)
    parser.add_argument(
        "--plan", choices=("query", "index", "train", "all"), default="all"
    )
    args = parser.parse_args()

    root = args.data_root.expanduser().resolve()
    marker_root = root / ".mml-download" / "markers"
    archive_root = root / ".mml-download" / "archives"
    splits = list(OFFICIAL_SHARDS) if args.plan == "all" else [args.plan]
    errors: list[str] = []
    complete = 0
    expected_total = 0
    expected_markers: set[Path] = set()

    for split in splits:
        for modality, count in OFFICIAL_SHARDS[split].items():
            for index in range(count):
                expected_total += 1
                shard = f"{index:03d}"
                marker = marker_root / split / modality / f"images_{shard}.complete"
                expected_markers.add(marker)
                if not marker.is_file():
                    errors.append(f"missing marker: {split}/{modality}/{shard}")
                    continue
                values = parse_marker(marker)
                expected_fields = {
                    "official_data_commit": OFFICIAL_DATA_COMMIT,
                    "split": split,
                    "modality": modality,
                    "shard": shard,
                }
                for key, expected in expected_fields.items():
                    if values.get(key) != expected:
                        errors.append(
                            f"invalid marker {marker}: {key}={values.get(key)!r}, "
                            f"expected {expected!r}"
                        )
                if not MD5_RE.fullmatch(values.get("md5", "")):
                    errors.append(f"invalid marker MD5: {marker}")
                complete += 1

    if marker_root.exists():
        for marker in marker_root.rglob("*.complete"):
            marker_split = marker.relative_to(marker_root).parts[0]
            if marker not in expected_markers and marker_split in splits:
                errors.append(f"unexpected marker: {marker}")

    leftovers = []
    if archive_root.exists():
        leftovers = sorted(
            path
            for path in archive_root.rglob("*")
            if path.is_file() and (path.name.endswith(".part") or ".part." in path.name)
        )
    for path in leftovers:
        errors.append(f"incomplete transfer remains: {path}")

    print(f"DATA_ROOT: {root}")
    print(f"Plan: {args.plan}")
    print(f"Completion markers: {complete}/{expected_total}")
    print(f"Partial transfer files: {len(leftovers)}")
    if errors:
        for error in errors[:50]:
            print(f"ERROR: {error}")
        if len(errors) > 50:
            print(f"ERROR: ... and {len(errors) - 50} more")
        return 1
    print("Download-state verification passed.")
    print("Run check_dataset_layout.py --verify-files for CSV-to-file completeness.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
