#!/usr/bin/env bash
set -euo pipefail

: "${OFFICIAL_CODE_ROOT:?Set OFFICIAL_CODE_ROOT to the pinned official code checkout.}"
: "${DATA_ROOT:?Set DATA_ROOT to the external dataset directory.}"
: "${CACHE_ROOT:?Set CACHE_ROOT to the external Hugging Face cache.}"
: "${OUTPUT_ROOT:?Set OUTPUT_ROOT to the external run-output directory.}"

OFFICIAL_CODE_COMMIT="9c167ac4d2daf977cb2f0b38870071c62d1aa939"
config="${1:?Usage: run_train.sh <config.yaml> [additional official train.py arguments]}"
shift

python_bin="${PYTHON_BIN:-python}"
num_workers="${NUM_WORKERS:-4}"
batch_size="${BATCH_SIZE:-512}"

test "$(git -C "$OFFICIAL_CODE_ROOT" rev-parse HEAD)" = "$OFFICIAL_CODE_COMMIT"
test -f "$config"
mkdir -p "$CACHE_ROOT" "$OUTPUT_ROOT"

"$python_bin" "$OFFICIAL_CODE_ROOT/train.py" \
    --config "$config" \
    --data_root "$DATA_ROOT" \
    --cache_dir "$CACHE_ROOT" \
    --output_dir "$OUTPUT_ROOT" \
    --num_workers "$num_workers" \
    --batch_size "$batch_size" \
    "$@"
