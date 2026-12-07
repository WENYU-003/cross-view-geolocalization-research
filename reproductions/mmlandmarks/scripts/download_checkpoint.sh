#!/usr/bin/env bash
set -euo pipefail

: "${CHECKPOINT_ROOT:?Set CHECKPOINT_ROOT to an external checkpoint directory.}"

RUN_ID="125849_GSTC_textfirst_losscomplete_bs512_lr0.0001_ep20"
BASE_URL="${MML_BASE_URL:-https://archive.compute.dtu.dk/files/public/projects/MMLandmarks}/pretrained_model"
destination="$CHECKPOINT_ROOT/$RUN_ID/weights_best.pth"

mkdir -p "$(dirname "$destination")"
curl --fail --location --retry 4 --retry-delay 5 \
    --connect-timeout 30 --speed-limit 1024 --speed-time 180 \
    --continue-at - --output "$destination" \
    "$BASE_URL/$RUN_ID/weights_best.pth"

sha256_file="$destination.sha256.local"
sha256sum "$destination" | tee "$sha256_file"
echo "WARNING: the official archive does not publish a checkpoint checksum."
echo "The saved SHA-256 is a local transfer record, not an author-verified identity."
