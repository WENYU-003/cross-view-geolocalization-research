#!/usr/bin/env python3
"""Static audit of pinned MMLandmarks sources without importing ML dependencies."""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
from pathlib import Path


CODE_COMMIT = "9c167ac4d2daf977cb2f0b38870071c62d1aa939"
DATA_COMMIT = "25c3ba99f7507942b563338b615560591c354d0d"


def git_head(path: Path) -> str:
    return subprocess.check_output(
        ["git", "-C", str(path), "rev-parse", "HEAD"], text=True
    ).strip()


def symbols(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return {
        node.name
        for node in ast.walk(tree)
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
    }


def simple_yaml(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        values[key.strip()] = value.strip()
    return values


def require_symbols(path: Path, expected: set[str]) -> None:
    missing = expected - symbols(path)
    if missing:
        raise AssertionError(f"{path}: missing symbols {sorted(missing)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--code-root", type=Path, required=True)
    parser.add_argument("--data-repo", type=Path, required=True)
    parser.add_argument("--config-dir", type=Path, required=True)
    args = parser.parse_args()

    assert git_head(args.code_root) == CODE_COMMIT
    assert git_head(args.data_repo) == DATA_COMMIT
    assert "MIT License" in (args.code_root / "LICENSE").read_text(encoding="utf-8")

    require_symbols(args.code_root / "mmlandmarks/models/mml_clip.py", {"MmlCLIP"})
    require_symbols(
        args.code_root / "mmlandmarks/models/encoders.py",
        {"CLIPImageEncoder", "CLIPTextEncoder"},
    )
    require_symbols(
        args.code_root / "mmlandmarks/models/location_encoder.py",
        {"LocationEncoder", "equal_earth_projection"},
    )
    require_symbols(
        args.code_root / "mmlandmarks/data/train_dataset.py",
        {"MMLDataset", "MultimodalCollator"},
    )
    require_symbols(
        args.code_root / "mmlandmarks/losses.py",
        {"FullyContrastiveLoss", "ImageBindLoss"},
    )

    for entry in (
        "train.py",
        "evaluate_retrieval.py",
        "evaluate_geolocalization.py",
        "evaluate_text.py",
    ):
        ast.parse((args.code_root / entry).read_text(encoding="utf-8"), filename=entry)

    expected = {
        "table6_gs.yaml": ("GS", "complete"),
        "table6_gst_random.yaml": ("GST", "complete"),
        "table6_gsc.yaml": ("GSC", "complete"),
        "table6_gstc_random.yaml": ("GSTC", "complete"),
        "table6_gstc_ground_centric.yaml": ("GSTC", "imagebind"),
        "released_checkpoint_gstc_first.yaml": ("GSTC", "complete"),
    }
    checked_configs = {}
    for name, (modalities, loss) in expected.items():
        values = simple_yaml(args.config_dir / name)
        assert values["modalities"] == modalities, (name, values.get("modalities"))
        assert values["loss"] == loss, (name, values.get("loss"))
        assert values["data_root"] == "null"
        assert values["cache_dir"] == "null"
        assert values["output_dir"] == "null"
        checked_configs[name] = {"modalities": modalities, "loss": loss}

    requirements = (args.code_root / "requirements.txt").read_text(encoding="utf-8").lower()
    pyyaml_declared = "pyyaml" in requirements
    assert not pyyaml_declared, "Update audit: official requirements now declares PyYAML"

    report = {
        "official_code_commit": CODE_COMMIT,
        "official_data_tools_commit": DATA_COMMIT,
        "entry_points": [
            "train.py",
            "evaluate_retrieval.py",
            "evaluate_geolocalization.py",
            "evaluate_text.py",
        ],
        "configs": checked_configs,
        "known_dependency_gap_confirmed": "PyYAML omitted from official requirements.txt",
        "status": "STATIC_SOURCE_AUDIT_OK",
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
