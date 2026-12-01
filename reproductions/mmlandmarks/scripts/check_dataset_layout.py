#!/usr/bin/env python3
"""Validate MMLandmarks metadata counts and optionally every referenced file."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


SPECS = (
    ("train/mml_train.csv", None, 17_557, None, None),
    ("train/mml_train_ground.csv", "images", 17_557, 310_661, ("train/ground", ".jpg")),
    ("train/mml_train_ground_subset.csv", "images", 17_557, 259_451, ("train/ground", ".jpg")),
    ("train/mml_train_satellite.csv", "images", 17_557, 186_574, ("train/satellite", ".png")),
    ("train/mml_train_text.csv", "json", 17_557, 17_557, ("train/text", ".json")),
    ("index/mml_index_ground.csv", "images", 714_554, 714_554, ("index/ground", ".jpg")),
    ("index/mml_index_satellite.csv", "images", 99_539, 99_539, ("index/satellite", ".png")),
    ("query/mml_query.csv", None, 1_000, None, None),
    ("query/mml_query_ground.csv", "images", 1_000, 18_688, ("query/ground", ".jpg")),
    ("query/mml_query_satellite.csv", "images", 1_000, 1_000, ("query/satellite", ".png")),
    ("query/mml_query_all_satellite.csv", "images", 1_000, 10_631, ("query/satellite", ".png")),
    ("query/mml_query_text.csv", "json", 1_000, 1_000, ("query/text", ".json")),
)


def ids(value: str) -> list[str]:
    return value.split()


def expected_path(root: Path, folder: str, item_id: str, extension: str) -> Path:
    return root / folder / item_id[0] / item_id[1] / item_id[2] / f"{item_id}{extension}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--verify-files", action="store_true")
    args = parser.parse_args()

    failures: list[str] = []
    for relative, id_column, expected_rows, expected_items, file_spec in SPECS:
        csv_path = args.data_root / relative
        if not csv_path.is_file():
            failures.append(f"missing metadata: {csv_path}")
            continue

        row_count = 0
        item_count = 0
        missing_count = 0
        with csv_path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            if id_column is not None and id_column not in (reader.fieldnames or []):
                failures.append(f"{relative}: missing column {id_column}")
                continue
            for row in reader:
                row_count += 1
                if id_column is None:
                    continue
                row_ids = ids(row[id_column])
                item_count += len(row_ids)
                if args.verify_files and file_spec is not None:
                    folder, extension = file_spec
                    for item_id in row_ids:
                        if not expected_path(args.data_root, folder, item_id, extension).is_file():
                            missing_count += 1

        print(
            f"{relative}: rows={row_count}"
            + (f", referenced_items={item_count}" if id_column else "")
            + (f", missing_files={missing_count}" if args.verify_files and id_column else "")
        )
        if row_count != expected_rows:
            failures.append(f"{relative}: rows {row_count} != {expected_rows}")
        if expected_items is not None and item_count != expected_items:
            failures.append(f"{relative}: items {item_count} != {expected_items}")
        if missing_count:
            failures.append(f"{relative}: {missing_count} referenced files are missing")

    if failures:
        raise SystemExit("DATASET CHECK FAILED\n- " + "\n- ".join(failures))
    print("DATASET_LAYOUT_OK")


if __name__ == "__main__":
    main()
