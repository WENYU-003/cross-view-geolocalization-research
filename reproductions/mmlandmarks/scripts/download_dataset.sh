#!/usr/bin/env bash
set -euo pipefail

: "${DATA_ROOT:?Set DATA_ROOT to the external MMLandmarks dataset directory.}"
: "${OFFICIAL_DATA_REPO:?Set OFFICIAL_DATA_REPO to the pinned official mmlandmarks checkout.}"

OFFICIAL_DATA_COMMIT="25c3ba99f7507942b563338b615560591c354d0d"
split="${1:?Usage: download_dataset.sh <train|query|index> [ground|satellite|text] [n_shards]}"
modality="${2:-}"
n_shards="${3:-}"

test "$(git -C "$OFFICIAL_DATA_REPO" rev-parse HEAD)" = "$OFFICIAL_DATA_COMMIT"
test -f "$OFFICIAL_DATA_REPO/mml-download.sh"

case "$split" in
    train|query|index) ;;
    *) echo "ERROR: unsupported split: $split" >&2; exit 2 ;;
esac

mkdir -p "$DATA_ROOT/$split"
args=("$split")
if [[ -n "$modality" ]]; then
    args+=("$modality")
fi
if [[ -n "$n_shards" ]]; then
    args+=("$n_shards")
fi

(
    cd "$DATA_ROOT/$split"
    bash "$OFFICIAL_DATA_REPO/mml-download.sh" "${args[@]}"
)

if find "$DATA_ROOT/$split" -type f \( -name '*.tar' -o -name 'md5.*.txt' \) -print -quit | grep -q .; then
    echo "ERROR: archive/checksum remnants found; at least one official download may be incomplete." >&2
    exit 1
fi

echo "Download command finished. Run check_dataset_layout.py --verify-files before training."
