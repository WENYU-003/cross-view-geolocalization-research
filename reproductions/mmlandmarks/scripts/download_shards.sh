#!/usr/bin/env bash
set -Eeuo pipefail

# Independent compatibility downloader derived from the behavior of
# Oshkr/mmlandmarks mml-download.sh at commit
# 25c3ba99f7507942b563338b615560591c354d0d. No official code is modified.

OFFICIAL_DATA_COMMIT="25c3ba99f7507942b563338b615560591c354d0d"
DEFAULT_BASE_URL="https://archive.compute.dtu.dk/files/public/projects/MMLandmarks"

: "${DATA_ROOT:?Set DATA_ROOT to the external MMLandmarks dataset directory.}"

BASE_URL="${MML_BASE_URL:-$DEFAULT_BASE_URL}"
TRANSFER_BACKEND="${MML_TRANSFER_BACKEND:-curl}"
if [[ "$TRANSFER_BACKEND" == aria2 ]]; then
    PARALLEL="${MML_PARALLEL:-1}"
else
    PARALLEL="${MML_PARALLEL:-3}"
fi
CURL_RETRIES="${MML_CURL_RETRIES:-4}"
SHARD_ATTEMPTS="${MML_SHARD_ATTEMPTS:-2}"
CONNECT_TIMEOUT="${MML_CONNECT_TIMEOUT:-30}"
LOW_SPEED_LIMIT="${MML_LOW_SPEED_LIMIT:-1024}"
LOW_SPEED_TIME="${MML_LOW_SPEED_TIME:-180}"
KEEP_ARCHIVES="${MML_KEEP_ARCHIVES:-0}"
ARIA2_CONNECTIONS="${MML_ARIA2_CONNECTIONS:-4}"

usage() {
    cat <<'EOF'
Usage: download_shards.sh <query|index|train> [ground|satellite|text] [n_shards]

Environment:
  DATA_ROOT             Required absolute destination directory.
  MML_BASE_URL          Archive root (defaults to the corrected official URL).
  MML_PARALLEL          Concurrent shards (curl default: 3; aria2 default: 1).
  MML_CURL_RETRIES      curl retries per transfer (default: 4).
  MML_SHARD_ATTEMPTS    clean shard attempts after checksum failure (default: 2).
  MML_CONNECT_TIMEOUT   connection timeout in seconds (default: 30).
  MML_LOW_SPEED_LIMIT   stalled-transfer threshold in bytes/s (default: 1024).
  MML_LOW_SPEED_TIME    stalled-transfer window in seconds (default: 180).
  MML_KEEP_ARCHIVES     1 keeps verified TAR and MD5 files; default 0.
  MML_TRANSFER_BACKEND  curl or aria2 (default: curl).
  MML_ARIA2_CONNECTIONS Connections per shard for aria2 (default: 4, max: 8).

The optional n_shards must equal the official count. A nonstandard count is
accepted only with MML_ALLOW_SHARD_OVERRIDE=1, which is reserved for local tests.
EOF
}

die() {
    echo "ERROR: $*" >&2
    exit 2
}

is_positive_integer() {
    [[ "$1" =~ ^[1-9][0-9]*$ ]]
}

case "$DATA_ROOT" in
    /*) ;;
    *) die "DATA_ROOT must be an absolute path: $DATA_ROOT" ;;
esac

for value_name in PARALLEL CURL_RETRIES SHARD_ATTEMPTS CONNECT_TIMEOUT LOW_SPEED_LIMIT LOW_SPEED_TIME ARIA2_CONNECTIONS; do
    value="${!value_name}"
    is_positive_integer "$value" || die "$value_name must be a positive integer (got: $value)"
done
[[ "$KEEP_ARCHIVES" == 0 || "$KEEP_ARCHIVES" == 1 ]] || die "MML_KEEP_ARCHIVES must be 0 or 1"
[[ "$TRANSFER_BACKEND" == curl || "$TRANSFER_BACKEND" == aria2 ]] || die "MML_TRANSFER_BACKEND must be curl or aria2"
(( ARIA2_CONNECTIONS <= 8 )) || die "MML_ARIA2_CONNECTIONS is capped at 8"
(( PARALLEL <= 6 )) || die "MML_PARALLEL is capped at 6 to protect the official server"
if [[ "$TRANSFER_BACKEND" == aria2 ]]; then
    (( PARALLEL * ARIA2_CONNECTIONS <= 8 )) || \
        die "aria2 total connections (parallel shards x connections) are capped at 8"
fi

for command_name in curl tar; do
    command -v "$command_name" >/dev/null 2>&1 || die "required command not found: $command_name"
done
if [[ "$TRANSFER_BACKEND" == aria2 ]]; then
    command -v aria2c >/dev/null 2>&1 || die "aria2 backend selected but aria2c is not on PATH"
fi
if command -v md5sum >/dev/null 2>&1; then
    MD5_COMMAND=md5sum
elif command -v md5 >/dev/null 2>&1; then
    MD5_COMMAND=md5
else
    die "md5sum (Linux) or md5 (macOS) is required"
fi
if curl --help all 2>/dev/null | grep -q -- '--retry-all-errors'; then
    CURL_RETRY_ALL_ERRORS=(--retry-all-errors)
else
    CURL_RETRY_ALL_ERRORS=()
fi

official_shard_count() {
    case "$1/$2" in
        train/ground) echo 80 ;;
        train/satellite) echo 200 ;;
        train/text) echo 1 ;;
        index/ground) echo 80 ;;
        index/satellite) echo 120 ;;
        query/ground) echo 4 ;;
        query/satellite) echo 10 ;;
        query/text) echo 1 ;;
        *) return 1 ;;
    esac
}

official_modalities() {
    case "$1" in
        train) echo "ground satellite text" ;;
        index) echo "ground satellite" ;;
        query) echo "ground satellite text" ;;
        *) return 1 ;;
    esac
}

split="${1:-}"
requested_modality="${2:-}"
requested_count="${3:-}"
[[ -n "$split" ]] || { usage >&2; exit 2; }
modalities_string="$(official_modalities "$split")" || die "unsupported split: $split"

if [[ -n "$requested_modality" ]]; then
    official_shard_count "$split" "$requested_modality" >/dev/null || \
        die "unsupported split/modality: $split/$requested_modality"
    modalities=("$requested_modality")
else
    read -r -a modalities <<<"$modalities_string"
fi

if [[ -n "$requested_count" ]]; then
    [[ ${#modalities[@]} -eq 1 ]] || die "n_shards requires one modality"
    is_positive_integer "$requested_count" || die "n_shards must be a positive integer"
    official_count="$(official_shard_count "$split" "${modalities[0]}")"
    if [[ "$requested_count" != "$official_count" && "${MML_ALLOW_SHARD_OVERRIDE:-0}" != 1 ]]; then
        die "n_shards=$requested_count differs from official count $official_count; refusing production override"
    fi
fi

STATE_ROOT="$DATA_ROOT/.mml-download"
ARCHIVE_ROOT="$STATE_ROOT/archives"
MARKER_ROOT="$STATE_ROOT/markers"
LOG_ROOT="$STATE_ROOT/logs"
mkdir -p "$ARCHIVE_ROOT" "$MARKER_ROOT" "$LOG_ROOT"
LOG_FILE="$LOG_ROOT/${split}_$(date -u +%Y%m%dT%H%M%SZ)_$$.log"

log() {
    printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" | tee -a "$LOG_FILE"
}

compute_md5() {
    local path="$1"
    if [[ "$MD5_COMMAND" == md5sum ]]; then
        md5sum "$path" | awk '{print tolower($1)}'
    else
        md5 -q "$path" | tr '[:upper:]' '[:lower:]'
    fi
}

download_with_curl() {
    local url="$1"
    local destination="$2"
    local resume="$3"
    local -a args=(
        --fail --location --show-error --silent
        --retry "$CURL_RETRIES" --retry-delay 5
        --connect-timeout "$CONNECT_TIMEOUT"
        --speed-limit "$LOW_SPEED_LIMIT" --speed-time "$LOW_SPEED_TIME"
    )
    args+=("${CURL_RETRY_ALL_ERRORS[@]}")
    if [[ "$resume" == 1 && -s "$destination" ]]; then
        args+=(--continue-at -)
    fi
    curl "${args[@]}" --output "$destination" "$url"
}

download_tar() {
    local url="$1"
    local destination="$2"
    if [[ "$TRANSFER_BACKEND" == curl ]]; then
        download_with_curl "$url" "$destination" 1
        return
    fi
    aria2c \
        --allow-overwrite=true \
        --auto-file-renaming=false \
        --continue=true \
        --file-allocation=none \
        --max-connection-per-server="$ARIA2_CONNECTIONS" \
        --split="$ARIA2_CONNECTIONS" \
        --min-split-size=1M \
        --connect-timeout="$CONNECT_TIMEOUT" \
        --timeout="$LOW_SPEED_TIME" \
        --lowest-speed-limit="$LOW_SPEED_LIMIT" \
        --max-tries="$CURL_RETRIES" \
        --retry-wait=5 \
        --dir="$(dirname "$destination")" \
        --out="$(basename "$destination")" \
        "$url"
}

download_shard() {
    local modality="$1"
    local shard="$2"
    local destination="$DATA_ROOT/$split/$modality"
    local archive_dir="$ARCHIVE_ROOT/$split/$modality"
    local marker_dir="$MARKER_ROOT/$split/$modality"
    local tar_name="images_${shard}.tar"
    local md5_name="md5.images_${shard}.txt"
    local tar_part="$archive_dir/${tar_name}.part"
    local md5_path="$archive_dir/$md5_name"
    local marker="$marker_dir/images_${shard}.complete"
    local shard_url="$BASE_URL/$split/$modality"
    local attempt md5_expected md5_computed marker_tmp final_archive transfer_status

    mkdir -p "$destination" "$archive_dir" "$marker_dir"

    if [[ -f "$marker" ]]; then
        log "[$split/$modality/$shard] SKIP completion marker exists"
        return 0
    fi

    for ((attempt = 1; attempt <= SHARD_ATTEMPTS; attempt++)); do
        log "[$split/$modality/$shard] attempt $attempt/$SHARD_ATTEMPTS"

        rm -f "$md5_path.part"
        if ! download_with_curl "$shard_url/$md5_name" "$md5_path.part" 0; then
            log "[$split/$modality/$shard] checksum download failed"
            continue
        fi
        mv "$md5_path.part" "$md5_path"
        md5_expected="$(awk 'NR == 1 {print tolower($1)}' "$md5_path")"
        if [[ ! "$md5_expected" =~ ^[0-9a-f]{32}$ ]]; then
            log "[$split/$modality/$shard] invalid official MD5 file: $md5_expected"
            continue
        fi

        if [[ -s "$tar_part" && "$(compute_md5 "$tar_part")" == "$md5_expected" ]]; then
            log "[$split/$modality/$shard] existing partial is already complete and MD5-valid"
        elif download_tar "$shard_url/$tar_name" "$tar_part"; then
            :
        else
            transfer_status=$?
            if [[ "$TRANSFER_BACKEND" == curl && ( "$transfer_status" == 33 || "$transfer_status" == 36 ) ]]; then
                log "[$split/$modality/$shard] server rejected resume (curl $transfer_status); discarding unusable partial before clean retry"
                rm -f "$tar_part" "$tar_part.aria2"
            else
                log "[$split/$modality/$shard] TAR transfer failed ($TRANSFER_BACKEND status $transfer_status); resumable partial retained"
            fi
            continue
        fi

        md5_computed="$(compute_md5 "$tar_part")"
        if [[ "$md5_computed" != "$md5_expected" ]]; then
            log "[$split/$modality/$shard] MD5 mismatch expected=$md5_expected computed=$md5_computed; discarding corrupt partial before clean retry"
            rm -f "$tar_part" "$tar_part.aria2"
            continue
        fi

        if ! tar -tf "$tar_part" >/dev/null; then
            log "[$split/$modality/$shard] verified archive is not readable; archive retained, marker not written"
            return 1
        fi
        if ! tar -xf "$tar_part" -C "$destination"; then
            log "[$split/$modality/$shard] extraction failed; archive retained, marker not written"
            return 1
        fi

        marker_tmp="$marker.tmp.$$"
        {
            printf 'official_data_commit=%s\n' "$OFFICIAL_DATA_COMMIT"
            printf 'split=%s\n' "$split"
            printf 'modality=%s\n' "$modality"
            printf 'shard=%s\n' "$shard"
            printf 'md5=%s\n' "$md5_expected"
            printf 'transfer_backend=%s\n' "$TRANSFER_BACKEND"
            printf 'completed_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
        } >"$marker_tmp"
        mv "$marker_tmp" "$marker"

        if [[ "$KEEP_ARCHIVES" == 1 ]]; then
            final_archive="$archive_dir/$tar_name"
            mv "$tar_part" "$final_archive"
            log "[$split/$modality/$shard] COMPLETE; verified archive retained at $final_archive"
        else
            rm -f "$tar_part" "$tar_part.aria2" "$md5_path"
            log "[$split/$modality/$shard] COMPLETE; verified archive removed after marker commit"
        fi
        return 0
    done

    log "[$split/$modality/$shard] FAILED after $SHARD_ATTEMPTS attempts; marker not written"
    return 1
}

run_modality() {
    local modality="$1"
    local count
    local -a pids=()
    local -a labels=()
    local failures=0
    local index shard pid_index pid

    count="$(official_shard_count "$split" "$modality")"
    if [[ -n "$requested_count" ]]; then
        count="$requested_count"
    fi
    log "START split=$split modality=$modality shards=$count parallel=$PARALLEL backend=$TRANSFER_BACKEND aria2_connections=$ARIA2_CONNECTIONS base_url=$BASE_URL"

    for ((index = 0; index < count; index++)); do
        printf -v shard '%03d' "$index"
        download_shard "$modality" "$shard" &
        pids+=("$!")
        labels+=("$shard")

        if (( ${#pids[@]} == PARALLEL || index == count - 1 )); then
            for pid_index in "${!pids[@]}"; do
                pid="${pids[$pid_index]}"
                if ! wait "$pid"; then
                    log "[$split/$modality/${labels[$pid_index]}] worker exited nonzero"
                    failures=$((failures + 1))
                fi
            done
            pids=()
            labels=()
        fi
    done

    if (( failures > 0 )); then
        log "FAILED split=$split modality=$modality failed_workers=$failures"
        return 1
    fi
    log "COMPLETE split=$split modality=$modality shards=$count"
}

overall_failures=0
for modality in "${modalities[@]}"; do
    if ! run_modality "$modality"; then
        overall_failures=$((overall_failures + 1))
    fi
done

if (( overall_failures > 0 )); then
    log "DOWNLOAD FAILED split=$split failed_modalities=$overall_failures"
    exit 1
fi
log "DOWNLOAD COMPLETE split=$split modalities=${modalities[*]}"
