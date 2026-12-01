#!/usr/bin/env bash
set -euo pipefail

: "${OFFICIAL_CODE_ROOT:?Set OFFICIAL_CODE_ROOT to the pinned official code checkout.}"
: "${DATA_ROOT:?Set DATA_ROOT to the external dataset directory.}"
: "${CHECKPOINT_ROOT:?Set CHECKPOINT_ROOT to the checkpoint parent directory.}"
: "${CACHE_ROOT:?Set CACHE_ROOT to the external Hugging Face cache.}"
: "${OUTPUT_ROOT:?Set OUTPUT_ROOT to the external result directory.}"

OFFICIAL_CODE_COMMIT="9c167ac4d2daf977cb2f0b38870071c62d1aa939"
direction="${1:?Usage: run_eval.sh <G2S|S2G|G2C|S2C|T2G|T2S|T2C> <checkpoint_run_id> [extra arguments]}"
run_id="${2:?Provide the checkpoint run-directory prefix.}"
shift 2

python_bin="${PYTHON_BIN:-python}"
num_workers="${NUM_WORKERS:-4}"
batch_size="${BATCH_SIZE:-512}"

test "$(git -C "$OFFICIAL_CODE_ROOT" rev-parse HEAD)" = "$OFFICIAL_CODE_COMMIT"
mkdir -p "$CACHE_ROOT" "$OUTPUT_ROOT"

case "$direction" in
    G2S|S2G) entry="evaluate_retrieval.py" ;;
    G2C|S2C) entry="evaluate_geolocalization.py" ;;
    T2G|T2S|T2C) entry="evaluate_text.py" ;;
    *) echo "ERROR: unsupported direction: $direction" >&2; exit 2 ;;
esac

"$python_bin" "$OFFICIAL_CODE_ROOT/$entry" \
    --direction "$direction" \
    --checkpoint "$CHECKPOINT_ROOT" \
    --model_number "$run_id" \
    --data_root "$DATA_ROOT" \
    --cache_dir "$CACHE_ROOT" \
    --output_dir "$OUTPUT_ROOT" \
    --num_workers "$num_workers" \
    --batch_size "$batch_size" \
    "$@"
