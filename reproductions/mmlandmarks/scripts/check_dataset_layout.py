#!/usr/bin/env python3
"""Validate MMLandmarks metadata relationships and optionally referenced files."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CsvSpec:
    relative: str
    item_column: str | None
    expected_rows: int | None
    expected_items: int | None
    file_spec: tuple[str, str] | None
    landmark_column: str | None
    require_nonempty_items: bool = False


@dataclass
class CsvSummary:
    row_count: int
    item_count: int
    landmark_ids: set[str]
    landmark_items: dict[str, list[str]]


SPECS = (
    CsvSpec("train/mml_train.csv", None, 17_557, None, None, "landmark_id"),
    CsvSpec(
        "train/mml_train_ground.csv", "images", 17_557, 310_661,
        ("train/ground", ".jpg"), "landmark_id", True,
    ),
    # The outdoor-only CSV is a semantic subset. Its row count is derived from
    # valid landmark relationships rather than assumed equal to the full set.
    CsvSpec(
        "train/mml_train_ground_subset.csv", "images", None, 259_451,
        ("train/ground", ".jpg"), "landmark_id", True,
    ),
    CsvSpec(
        "train/mml_train_satellite.csv", "images", 17_557, 186_574,
        ("train/satellite", ".png"), "landmark_id", True,
    ),
    CsvSpec(
        "train/mml_train_text.csv", "json", 17_557, 17_557,
        ("train/text", ".json"), "landmark_id", True,
    ),
    CsvSpec(
        "index/mml_index_ground.csv", "images", 714_554, 714_554,
        ("index/ground", ".jpg"), None, True,
    ),
    CsvSpec(
        "index/mml_index_satellite.csv", "images", 99_539, 99_539,
        ("index/satellite", ".png"), None, True,
    ),
    CsvSpec("query/mml_query.csv", None, 1_000, None, None, "landmark_id"),
    CsvSpec(
        "query/mml_query_ground.csv", "images", 1_000, 18_688,
        ("query/ground", ".jpg"), "landmark_id", True,
    ),
    CsvSpec(
        "query/mml_query_satellite.csv", "images", 1_000, 1_000,
        ("query/satellite", ".png"), "landmark_id", True,
    ),
    CsvSpec(
        "query/mml_query_all_satellite.csv", "images", 1_000, 10_631,
        ("query/satellite", ".png"), "landmark_id", True,
    ),
    CsvSpec(
        "query/mml_query_text.csv", "json", 1_000, 1_000,
        ("query/text", ".json"), "landmark_id", True,
    ),
)


TRAIN_META = "train/mml_train.csv"
TRAIN_GROUND = "train/mml_train_ground.csv"
TRAIN_GROUND_SUBSET = "train/mml_train_ground_subset.csv"
TRAIN_SATELLITE = "train/mml_train_satellite.csv"
TRAIN_TEXT = "train/mml_train_text.csv"


def ids(value: str | None) -> list[str]:
    return [] if value is None else value.strip().split()


def expected_path(root: Path, folder: str, item_id: str, extension: str) -> Path:
    return root / folder / item_id[0] / item_id[1] / item_id[2] / f"{item_id}{extension}"


def preview(values: set[str] | list[str], limit: int = 8) -> str:
    ordered = sorted(values)
    shown = ", ".join(ordered[:limit])
    return shown + (f", ... ({len(ordered)} total)" if len(ordered) > limit else "")


def read_summary(
    data_root: Path,
    spec: CsvSpec,
    verify_files: bool,
    failures: list[str],
) -> CsvSummary | None:
    csv_path = data_root / spec.relative
    if not csv_path.is_file():
        failures.append(f"missing metadata: {csv_path}")
        return None

    row_count = 0
    item_count = 0
    missing_count = 0
    malformed_items: list[str] = []
    empty_rows: list[str] = []
    duplicate_landmarks: set[str] = set()
    landmark_ids: set[str] = set()
    landmark_items: dict[str, list[str]] = {}

    with csv_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or []
        required_columns = [
            column for column in (spec.landmark_column, spec.item_column)
            if column is not None
        ]
        missing_columns = [column for column in required_columns if column not in fieldnames]
        if missing_columns:
            failures.append(
                f"{spec.relative}: missing column(s) {', '.join(missing_columns)}"
            )
            return None

        for row_number, row in enumerate(reader, start=2):
            row_count += 1
            landmark_id: str | None = None
            if spec.landmark_column is not None:
                landmark_id = (row.get(spec.landmark_column) or "").strip()
                if not landmark_id:
                    failures.append(
                        f"{spec.relative}: empty {spec.landmark_column} at CSV row {row_number}"
                    )
                elif landmark_id in landmark_ids:
                    duplicate_landmarks.add(landmark_id)
                else:
                    landmark_ids.add(landmark_id)

            row_ids: list[str] = []
            if spec.item_column is not None:
                row_ids = ids(row.get(spec.item_column))
                item_count += len(row_ids)
                if spec.require_nonempty_items and not row_ids:
                    empty_rows.append(landmark_id or f"CSV row {row_number}")
                for item_id in row_ids:
                    if len(item_id) < 3:
                        malformed_items.append(item_id)
                        continue
                    if verify_files and spec.file_spec is not None:
                        folder, extension = spec.file_spec
                        if not expected_path(data_root, folder, item_id, extension).is_file():
                            missing_count += 1

            if landmark_id and landmark_id not in landmark_items:
                landmark_items[landmark_id] = row_ids

    print(
        f"{spec.relative}: rows={row_count}"
        + (f", unique_landmarks={len(landmark_ids)}" if spec.landmark_column else "")
        + (f", referenced_items={item_count}" if spec.item_column else "")
        + (f", missing_files={missing_count}" if verify_files and spec.item_column else "")
    )
    if spec.expected_rows is not None and row_count != spec.expected_rows:
        failures.append(f"{spec.relative}: rows {row_count} != {spec.expected_rows}")
    if spec.expected_items is not None and item_count != spec.expected_items:
        failures.append(f"{spec.relative}: items {item_count} != {spec.expected_items}")
    if duplicate_landmarks:
        failures.append(
            f"{spec.relative}: duplicate landmark_id(s): {preview(duplicate_landmarks)}"
        )
    if empty_rows:
        failures.append(
            f"{spec.relative}: empty {spec.item_column} list for: {preview(empty_rows)}"
        )
    if malformed_items:
        failures.append(
            f"{spec.relative}: item ID shorter than 3 characters: {preview(malformed_items)}"
        )
    if missing_count:
        failures.append(f"{spec.relative}: {missing_count} referenced files are missing")

    return CsvSummary(row_count, item_count, landmark_ids, landmark_items)


def compare_equal_landmark_sets(
    reference_name: str,
    reference: CsvSummary,
    candidate_name: str,
    candidate: CsvSummary,
    failures: list[str],
) -> None:
    missing = reference.landmark_ids - candidate.landmark_ids
    unexpected = candidate.landmark_ids - reference.landmark_ids
    if missing:
        failures.append(
            f"{candidate_name}: missing landmark_id(s) present in {reference_name}: "
            f"{preview(missing)}"
        )
    if unexpected:
        failures.append(
            f"{candidate_name}: unexpected landmark_id(s) absent from {reference_name}: "
            f"{preview(unexpected)}"
        )


def validate_train_relationships(
    summaries: dict[str, CsvSummary], failures: list[str]
) -> None:
    required = (TRAIN_META, TRAIN_GROUND, TRAIN_GROUND_SUBSET, TRAIN_SATELLITE, TRAIN_TEXT)
    if any(name not in summaries for name in required):
        return

    meta = summaries[TRAIN_META]
    full_ground = summaries[TRAIN_GROUND]
    subset_ground = summaries[TRAIN_GROUND_SUBSET]
    satellite = summaries[TRAIN_SATELLITE]
    text = summaries[TRAIN_TEXT]

    # The regular dataset expects complete one-to-one landmark coverage across
    # metadata, Ground, Satellite and Text dictionaries.
    compare_equal_landmark_sets(TRAIN_META, meta, TRAIN_GROUND, full_ground, failures)
    compare_equal_landmark_sets(TRAIN_META, meta, TRAIN_SATELLITE, satellite, failures)
    compare_equal_landmark_sets(TRAIN_META, meta, TRAIN_TEXT, text, failures)

    # outdoor_only derives sample IDs from the subset Ground dictionary. It is
    # valid for landmarks with no remaining outdoor image to be absent, but no
    # new landmark or image reference may be introduced.
    unexpected_landmarks = subset_ground.landmark_ids - full_ground.landmark_ids
    if unexpected_landmarks:
        failures.append(
            f"{TRAIN_GROUND_SUBSET}: landmark_id(s) absent from {TRAIN_GROUND}: "
            f"{preview(unexpected_landmarks)}"
        )

    for required_name, required_summary in (
        (TRAIN_META, meta),
        (TRAIN_SATELLITE, satellite),
        (TRAIN_TEXT, text),
    ):
        missing = subset_ground.landmark_ids - required_summary.landmark_ids
        if missing:
            failures.append(
                f"{TRAIN_GROUND_SUBSET}: landmark_id(s) unavailable in {required_name}: "
                f"{preview(missing)}"
            )

    illegal_references: list[str] = []
    for landmark_id in sorted(subset_ground.landmark_ids & full_ground.landmark_ids):
        full_images = set(full_ground.landmark_items.get(landmark_id, []))
        subset_images = set(subset_ground.landmark_items.get(landmark_id, []))
        for image_id in sorted(subset_images - full_images):
            illegal_references.append(f"{landmark_id}:{image_id}")
    if illegal_references:
        failures.append(
            f"{TRAIN_GROUND_SUBSET}: image ID(s) absent from the same landmark in "
            f"{TRAIN_GROUND}: {preview(illegal_references)}"
        )

    removed = full_ground.landmark_ids - subset_ground.landmark_ids
    print(
        f"outdoor_subset_relationship: full_landmarks={len(full_ground.landmark_ids)}, "
        f"subset_landmarks={len(subset_ground.landmark_ids)}, "
        f"removed_landmarks={len(removed)}, unexpected_landmarks={len(unexpected_landmarks)}"
    )


def check_dataset(
    data_root: Path,
    verify_files: bool = False,
    specs: tuple[CsvSpec, ...] = SPECS,
) -> list[str]:
    failures: list[str] = []
    summaries: dict[str, CsvSummary] = {}
    for spec in specs:
        summary = read_summary(data_root, spec, verify_files, failures)
        if summary is not None:
            summaries[spec.relative] = summary
    validate_train_relationships(summaries, failures)
    return failures


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--verify-files", action="store_true")
    args = parser.parse_args()

    failures = check_dataset(args.data_root, args.verify_files)
    if failures:
        raise SystemExit("DATASET CHECK FAILED\n- " + "\n- ".join(failures))
    print("DATASET_LAYOUT_OK")


if __name__ == "__main__":
    main()
