#!/usr/bin/env bash
set -Eeuo pipefail

# Orchestrates the independent resilient shard downloader. The official source
# remains an unmodified reference; see notes/mmlandmarks_related_work/02_*.md.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
plan="${1:-all}"

case "$plan" in
    query|index|train)
        splits=("$plan")
        ;;
    all)
        # Prepare the smaller evaluation sets before the much larger train set.
        splits=(query index train)
        ;;
    *)
        echo "Usage: $0 [query|index|train|all]" >&2
        exit 2
        ;;
esac

for split in "${splits[@]}"; do
    bash "$SCRIPT_DIR/download_shards.sh" "$split"
done

echo "Requested download plan completed: ${splits[*]}"
echo "Run verify_dataset_download.py --data-root \"$DATA_ROOT\" --plan all after all 496 shards are complete."
