#!/usr/bin/env bash
set -Eeuo pipefail

: "${PAPER4_ROOT:?Set PAPER4_ROOT to the paper4_MMLandmarks runtime directory.}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPRO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

case "$PAPER4_ROOT" in
    /*) ;;
    *) echo "ERROR: PAPER4_ROOT must be absolute" >&2; exit 2 ;;
esac

test -d "$PAPER4_ROOT/official/mml-codebase" || {
    echo "ERROR: missing $PAPER4_ROOT/official/mml-codebase" >&2
    exit 1
}
test -d "$PAPER4_ROOT/official/mmlandmarks" || {
    echo "ERROR: missing $PAPER4_ROOT/official/mmlandmarks" >&2
    exit 1
}

expected_commit="25c3ba99f7507942b563338b615560591c354d0d"
actual_commit="$(git -C "$PAPER4_ROOT/official/mmlandmarks" rev-parse HEAD)"
test "$actual_commit" = "$expected_commit" || {
    echo "ERROR: official data-tool commit is $actual_commit, expected $expected_commit" >&2
    exit 1
}

mkdir -p "$PAPER4_ROOT/scripts"
for file in \
    download_dataset.sh \
    download_shards.sh \
    download_metadata.sh \
    download_checkpoint.sh \
    benchmark_download.py \
    verify_dataset_download.py \
    check_dataset_layout.py
do
    install -m 0755 "$SCRIPT_DIR/$file" "$PAPER4_ROOT/scripts/$file"
done
install -m 0644 "$REPRO_ROOT/pbs/download_mmlandmarks_cpu.pbs" \
    "$PAPER4_ROOT/scripts/download_mmlandmarks_cpu.pbs"
install -m 0644 "$REPRO_ROOT/pbs/benchmark_mmlandmarks_download.pbs" \
    "$PAPER4_ROOT/scripts/benchmark_mmlandmarks_download.pbs"

echo "Installed MMLandmarks data tools into $PAPER4_ROOT/scripts"
echo "No data, checkpoint, model source, or configuration file was moved."
