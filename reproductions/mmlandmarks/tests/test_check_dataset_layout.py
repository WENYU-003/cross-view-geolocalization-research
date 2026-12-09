#!/usr/bin/env python3
from __future__ import annotations

import csv
import sys
import tempfile
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from check_dataset_layout import CsvSpec, check_dataset, expected_path  # noqa: E402


TEST_SPECS = (
    CsvSpec("train/mml_train.csv", None, 2, None, None, "landmark_id"),
    CsvSpec(
        "train/mml_train_ground.csv", "images", 2, 3,
        ("train/ground", ".jpg"), "landmark_id", True,
    ),
    CsvSpec(
        "train/mml_train_ground_subset.csv", "images", None, None,
        ("train/ground", ".jpg"), "landmark_id", True,
    ),
    CsvSpec(
        "train/mml_train_satellite.csv", "images", 2, 2,
        ("train/satellite", ".png"), "landmark_id", True,
    ),
    CsvSpec(
        "train/mml_train_text.csv", "json", 2, 2,
        ("train/text", ".json"), "landmark_id", True,
    ),
)


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_fixture(root: Path, subset_rows: list[dict[str, str]]) -> None:
    write_csv(
        root / "train/mml_train.csv",
        ["landmark_id", "lat", "lon"],
        [
            {"landmark_id": "1", "lat": "1.0", "lon": "2.0"},
            {"landmark_id": "2", "lat": "3.0", "lon": "4.0"},
        ],
    )
    write_csv(
        root / "train/mml_train_ground.csv",
        ["landmark_id", "images"],
        [
            {"landmark_id": "1", "images": "g001 g002"},
            {"landmark_id": "2", "images": "g003"},
        ],
    )
    write_csv(
        root / "train/mml_train_ground_subset.csv",
        ["landmark_id", "images"],
        subset_rows,
    )
    write_csv(
        root / "train/mml_train_satellite.csv",
        ["landmark_id", "images"],
        [
            {"landmark_id": "1", "images": "s001"},
            {"landmark_id": "2", "images": "s002"},
        ],
    )
    write_csv(
        root / "train/mml_train_text.csv",
        ["landmark_id", "json"],
        [
            {"landmark_id": "1", "json": "t001"},
            {"landmark_id": "2", "json": "t002"},
        ],
    )
    for folder, extension, item_ids in (
        ("train/ground", ".jpg", ("g001", "g002", "g003")),
        ("train/satellite", ".png", ("s001", "s002")),
        ("train/text", ".json", ("t001", "t002")),
    ):
        for item_id in item_ids:
            path = expected_path(root, folder, item_id, extension)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"fixture")


def run_case(subset_rows: list[dict[str, str]], verify_files: bool = False) -> list[str]:
    with tempfile.TemporaryDirectory(prefix="mml-layout-test-") as temp_dir:
        root = Path(temp_dir)
        write_fixture(root, subset_rows)
        return check_dataset(root, verify_files=verify_files, specs=TEST_SPECS)


def assert_failure_contains(failures: list[str], text: str) -> None:
    if not any(text in failure for failure in failures):
        raise AssertionError(f"expected {text!r} in failures: {failures}")


def main() -> int:
    normal = run_case([{"landmark_id": "1", "images": "g001"}], verify_files=True)
    assert normal == [], normal

    invalid_id = run_case([{"landmark_id": "3", "images": "g001"}])
    assert_failure_contains(invalid_id, "landmark_id(s) absent from train/mml_train_ground.csv")

    duplicate_id = run_case(
        [
            {"landmark_id": "1", "images": "g001"},
            {"landmark_id": "1", "images": "g002"},
        ]
    )
    assert_failure_contains(duplicate_id, "duplicate landmark_id(s): 1")

    # g003 is a real full-Ground image, but it belongs to landmark 2.
    illegal_image = run_case([{"landmark_id": "1", "images": "g003"}])
    assert_failure_contains(illegal_image, "image ID(s) absent from the same landmark")

    empty_images = run_case([{"landmark_id": "1", "images": ""}])
    assert_failure_contains(empty_images, "empty images list for: 1")

    with tempfile.TemporaryDirectory(prefix="mml-layout-files-test-") as temp_dir:
        root = Path(temp_dir)
        write_fixture(root, [{"landmark_id": "1", "images": "g001"}])
        expected_path(root, "train/ground", "g001", ".jpg").unlink()
        missing_file = check_dataset(root, verify_files=True, specs=TEST_SPECS)
        assert_failure_contains(missing_file, "referenced files are missing")

    print("Dataset layout relationship tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
