#!/usr/bin/env bash
set -euo pipefail

CODE_URL="https://github.com/Oshkr/mml-codebase.git"
CODE_COMMIT="9c167ac4d2daf977cb2f0b38870071c62d1aa939"
DATA_URL="https://github.com/Oshkr/mmlandmarks.git"
DATA_COMMIT="25c3ba99f7507942b563338b615560591c354d0d"

: "${OFFICIAL_ROOT:?Set OFFICIAL_ROOT to an external directory.}"

clone_or_update() {
    local url="$1"
    local commit="$2"
    local destination="$3"

    if [[ ! -d "$destination/.git" ]]; then
        git clone --no-tags "$url" "$destination"
    fi

    if [[ -n "$(git -C "$destination" status --porcelain)" ]]; then
        echo "ERROR: refusing to modify dirty official checkout: $destination" >&2
        exit 1
    fi

    git -C "$destination" fetch --no-tags origin "$commit"
    git -C "$destination" checkout --detach "$commit"
    test "$(git -C "$destination" rev-parse HEAD)" = "$commit"
}

mkdir -p "$OFFICIAL_ROOT"
clone_or_update "$CODE_URL" "$CODE_COMMIT" "$OFFICIAL_ROOT/mml-codebase"
clone_or_update "$DATA_URL" "$DATA_COMMIT" "$OFFICIAL_ROOT/mmlandmarks"

grep -q "MIT License" "$OFFICIAL_ROOT/mml-codebase/LICENSE"
printf 'Official code commit: %s\n' "$CODE_COMMIT"
printf 'Official data-tools commit: %s\n' "$DATA_COMMIT"
printf 'Official sources ready under: %s\n' "$OFFICIAL_ROOT"
