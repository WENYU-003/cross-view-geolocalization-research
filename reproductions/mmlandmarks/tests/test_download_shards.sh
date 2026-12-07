#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOWNLOADER="$(cd "$SCRIPT_DIR/../scripts" && pwd)/download_shards.sh"
VERIFIER="$(cd "$SCRIPT_DIR/../scripts" && pwd)/verify_dataset_download.py"
TEST_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/mml-download-test.XXXXXX")"
FIXTURE_ROOT="$TEST_ROOT/archive"
DATA_ROOT="$TEST_ROOT/data"
PAYLOAD_ROOT="$TEST_ROOT/payload"

cleanup() {
    rm -rf "$TEST_ROOT"
}
trap cleanup EXIT

md5_value() {
    if command -v md5sum >/dev/null 2>&1; then
        md5sum "$1" | awk '{print $1}'
    else
        md5 -q "$1"
    fi
}

make_valid_shard() {
    local index="$1"
    local remote_dir="$FIXTURE_ROOT/query/text"
    local shard
    printf -v shard '%03d' "$index"
    mkdir -p "$remote_dir" "$PAYLOAD_ROOT/$shard/a/b/c"
    printf 'fixture-%s\n' "$shard" >"$PAYLOAD_ROOT/$shard/a/b/c/${shard}.json"
    tar -cf "$remote_dir/images_${shard}.tar" -C "$PAYLOAD_ROOT/$shard" .
    printf '%s  images_%s.tar\n' \
        "$(md5_value "$remote_dir/images_${shard}.tar")" "$shard" \
        >"$remote_dir/md5.images_${shard}.txt"
}

run_downloader() {
    env \
        DATA_ROOT="$DATA_ROOT" \
        MML_BASE_URL="file://$FIXTURE_ROOT" \
        MML_PARALLEL="${MML_PARALLEL:-2}" \
        MML_TRANSFER_BACKEND="${MML_TRANSFER_BACKEND:-curl}" \
        MML_ARIA2_CONNECTIONS="${MML_ARIA2_CONNECTIONS:-4}" \
        MML_CURL_RETRIES=1 \
        MML_SHARD_ATTEMPTS="${MML_SHARD_ATTEMPTS:-2}" \
        MML_CONNECT_TIMEOUT=2 \
        MML_LOW_SPEED_LIMIT=1 \
        MML_LOW_SPEED_TIME=2 \
        MML_ALLOW_SHARD_OVERRIDE=1 \
        PATH="${MML_TEST_PATH:-$PATH}" \
        bash "$DOWNLOADER" query text "$1"
}

assert_file() {
    test -f "$1" || { echo "ASSERTION FAILED: missing $1" >&2; exit 1; }
}

make_valid_shard 0

echo "TEST 1: clean download, MD5, extraction, and marker"
run_downloader 1
assert_file "$DATA_ROOT/query/text/a/b/c/000.json"
assert_file "$DATA_ROOT/.mml-download/markers/query/text/images_000.complete"

echo "TEST 2: completed shard is skipped"
run_downloader 1
grep -q 'SKIP completion marker exists' "$DATA_ROOT/.mml-download/logs/"*.log

echo "TEST 3: a fully transferred pre-checksum partial is reused"
rm -f "$DATA_ROOT/.mml-download/markers/query/text/images_000.complete"
mkdir -p "$DATA_ROOT/.mml-download/archives/query/text"
cp "$FIXTURE_ROOT/query/text/images_000.tar" \
    "$DATA_ROOT/.mml-download/archives/query/text/images_000.tar.part"
run_downloader 1
assert_file "$DATA_ROOT/.mml-download/markers/query/text/images_000.complete"
grep -q 'existing partial is already complete and MD5-valid' \
    "$DATA_ROOT/.mml-download/logs/"*.log

echo "TEST 4: optional aria2 backend keeps the same integrity gates"
rm -f "$DATA_ROOT/.mml-download/markers/query/text/images_000.complete"
MML_TRANSFER_BACKEND=aria2 \
MML_PARALLEL=1 \
MML_TEST_PATH="$SCRIPT_DIR/fixtures:$PATH" \
    run_downloader 1
assert_file "$DATA_ROOT/.mml-download/markers/query/text/images_000.complete"
grep -q 'transfer_backend=aria2' \
    "$DATA_ROOT/.mml-download/markers/query/text/images_000.complete"

echo "TEST 5: corrupt partial is discarded and clean retry succeeds"
rm -f "$DATA_ROOT/.mml-download/markers/query/text/images_000.complete"
printf 'corrupt-prefix' >"$DATA_ROOT/.mml-download/archives/query/text/images_000.tar.part"
run_downloader 1
assert_file "$DATA_ROOT/.mml-download/markers/query/text/images_000.complete"

echo "TEST 6: matching MD5 for an invalid TAR fails extraction and retains archive"
rm -f "$DATA_ROOT/.mml-download/markers/query/text/images_000.complete"
printf 'not-a-tar\n' >"$FIXTURE_ROOT/query/text/images_000.tar"
printf '%s  images_000.tar\n' \
    "$(md5_value "$FIXTURE_ROOT/query/text/images_000.tar")" \
    >"$FIXTURE_ROOT/query/text/md5.images_000.txt"
if run_downloader 1; then
    echo "ASSERTION FAILED: invalid TAR was reported as success" >&2
    exit 1
fi
test ! -f "$DATA_ROOT/.mml-download/markers/query/text/images_000.complete"
assert_file "$DATA_ROOT/.mml-download/archives/query/text/images_000.tar.part"

echo "TEST 7: one failed parallel worker makes the whole command fail"
rm -rf "$DATA_ROOT"
make_valid_shard 0
rm -f "$FIXTURE_ROOT/query/text/images_001.tar" \
    "$FIXTURE_ROOT/query/text/md5.images_001.txt"
if run_downloader 2; then
    echo "ASSERTION FAILED: parallel failure was reported as success" >&2
    exit 1
fi
assert_file "$DATA_ROOT/.mml-download/markers/query/text/images_000.complete"
test ! -f "$DATA_ROOT/.mml-download/markers/query/text/images_001.complete"

echo "TEST 8: official Query manifest verification succeeds only with all 15 markers"
for spec in 'ground 4' 'satellite 10'; do
    set -- $spec
    modality="$1"
    count="$2"
    marker_dir="$DATA_ROOT/.mml-download/markers/query/$modality"
    mkdir -p "$marker_dir"
    for ((index = 0; index < count; index++)); do
        printf -v shard '%03d' "$index"
        {
            printf 'official_data_commit=25c3ba99f7507942b563338b615560591c354d0d\n'
            printf 'split=query\n'
            printf 'modality=%s\n' "$modality"
            printf 'shard=%s\n' "$shard"
            printf 'md5=0123456789abcdef0123456789abcdef\n'
            printf 'completed_utc=2026-12-07T00:00:00Z\n'
        } >"$marker_dir/images_${shard}.complete"
    done
done
python3 "$VERIFIER" --data-root "$DATA_ROOT" --plan query

echo "All mocked downloader tests passed."
