#!/usr/bin/env bash
set -euo pipefail

: "${DATA_ROOT:?Set DATA_ROOT to the external MMLandmarks dataset directory.}"

BASE_URL="${MML_BASE_URL:-https://archive.compute.dtu.dk/files/public/projects/MMLandmarks}"

download() {
    local relative_path="$1"
    local destination="$DATA_ROOT/$relative_path"
    mkdir -p "$(dirname "$destination")"
    curl --fail --location --retry 4 --retry-delay 5 \
        --connect-timeout 30 --speed-limit 1024 --speed-time 180 \
        --output "$destination.part" \
        "$BASE_URL/$relative_path"
    mv "$destination.part" "$destination"
    printf 'Downloaded metadata: %s\n' "$destination"
}

download "__LICENSE__"
download "__README__"
download "mmlandmarks.csv"

for file in \
    mml_train.csv \
    mml_train_ground.csv \
    mml_train_ground_subset.csv \
    mml_train_licenses.csv \
    mml_train_satellite.csv \
    mml_train_text.csv
do
    download "train/$file"
done

for file in mml_index_ground.csv mml_index_satellite.csv
do
    download "index/$file"
done

for file in \
    mml_query.csv \
    mml_query_all_satellite.csv \
    mml_query_ground.csv \
    mml_query_licenses.csv \
    mml_query_satellite.csv \
    mml_query_text.csv \
    mml_query_text_sentences.csv
do
    download "query/$file"
done

echo "Metadata download complete. The archive does not publish checksums for CSV files."
