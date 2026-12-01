#!/usr/bin/env python3
"""NSCC smoke test for MMCLIP initialization, forward shapes, and loss."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--official-code-root", type=Path, required=True)
    parser.add_argument("--cache-root", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--batch-size", type=int, default=2)
    args = parser.parse_args()

    sys.path.insert(0, str(args.official_code_root))
    import torch
    from transformers import CLIPTokenizer

    from mmlandmarks.losses import FullyContrastiveLoss, ImageBindLoss
    from mmlandmarks.models import MmlCLIP

    if args.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA requested but torch.cuda.is_available() is false")

    model_name = "openai/clip-vit-large-patch14-336"
    model = MmlCLIP(
        model_name=model_name,
        freeze=True,
        cache_dir=str(args.cache_root),
        output_dim=512,
    )
    if args.checkpoint:
        state = torch.load(args.checkpoint, map_location="cpu")
        incompatible = model.load_state_dict(state, strict=False)
        print(f"checkpoint_missing={list(incompatible.missing_keys)}")
        print(f"checkpoint_unexpected={list(incompatible.unexpected_keys)}")

    model = model.to(args.device).train()
    tokenizer = CLIPTokenizer.from_pretrained(model_name, cache_dir=str(args.cache_root))
    batch = args.batch_size
    ground = torch.randn(batch, 3, 336, 336, device=args.device)
    satellite = torch.randn(batch, 3, 336, 336, device=args.device)
    text = tokenizer(
        ["a landmark description"] * batch,
        return_tensors="pt",
        padding="max_length",
        truncation=True,
        max_length=77,
    )
    text = {key: value.to(args.device) for key, value in text.items()}
    base_gps = torch.tensor([[40.0, -74.0], [34.0, -118.0]], device=args.device)
    gps = base_gps.repeat((batch + 1) // 2, 1)[:batch]

    outputs = model(ground, satellite, text, gps)
    expected_shape = (batch, 512)
    for name, tensor in zip(("ground", "satellite", "text", "gps"), outputs):
        assert tuple(tensor.shape) == expected_shape, (name, tuple(tensor.shape))
        assert torch.isfinite(tensor).all(), name
        print(f"{name}_shape={tuple(tensor.shape)}")

    complete = FullyContrastiveLoss(device=args.device)(outputs, model.logit_scale.exp())
    ground_centric = ImageBindLoss(device=args.device)(outputs, model.logit_scale.exp())
    assert torch.isfinite(complete)
    assert torch.isfinite(ground_centric)
    print(f"complete_loss={complete.item():.6f}")
    print(f"ground_centric_loss={ground_centric.item():.6f}")
    print("MODEL_FORWARD_SMOKE_OK")


if __name__ == "__main__":
    main()
