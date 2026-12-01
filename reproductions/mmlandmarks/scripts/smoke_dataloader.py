#!/usr/bin/env python3
"""Load one small official training batch without starting model training."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--official-code-root", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--cache-root", type=Path, required=True)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--num-workers", type=int, default=0)
    parser.add_argument("--text-sampling", choices=("first", "random"), default="first")
    parser.add_argument("--last-sat-only", action="store_true")
    parser.add_argument("--outdoor-only", action="store_true")
    args = parser.parse_args()

    sys.path.insert(0, str(args.official_code_root))
    from torch.utils.data import DataLoader
    from transformers import CLIPTokenizer

    from mmlandmarks.data import MMLDataset, MultimodalCollator, get_transforms

    model_name = "openai/clip-vit-large-patch14-336"
    sat_transform, ground_transform = get_transforms(
        model_name, (336, 336), split="val"
    )
    tokenizer = CLIPTokenizer.from_pretrained(model_name, cache_dir=str(args.cache_root))
    dataset = MMLDataset(
        root=str(args.data_root / "train"),
        transform_satellite=sat_transform,
        transform_ground=ground_transform,
        text_sampling=args.text_sampling,
        split="train",
        n_val=100,
        seed=42,
        subset=True,
        last_sat_only=args.last_sat_only,
        outdoor_only=args.outdoor_only,
    )
    loader = DataLoader(
        dataset,
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=args.num_workers,
        collate_fn=MultimodalCollator(tokenizer, max_length=77),
    )
    ground, satellite, tokens, gps, labels = next(iter(loader))

    assert ground.shape == (args.batch_size, 3, 336, 336), ground.shape
    assert satellite.shape == (args.batch_size, 3, 336, 336), satellite.shape
    assert gps.shape == (args.batch_size, 2), gps.shape
    assert labels.shape == (args.batch_size,), labels.shape
    assert tokens["input_ids"].shape == (args.batch_size, 77)

    print(f"dataset_length={len(dataset)}")
    print(f"ground_shape={tuple(ground.shape)}")
    print(f"satellite_shape={tuple(satellite.shape)}")
    print(f"token_shape={tuple(tokens['input_ids'].shape)}")
    print(f"gps_shape={tuple(gps.shape)}")
    print("DATALOADER_SMOKE_OK")


if __name__ == "__main__":
    main()
