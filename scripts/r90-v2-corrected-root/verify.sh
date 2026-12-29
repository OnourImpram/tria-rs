#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?exact targeted helper required}"
: "${TRIA_R90_V2_HELPER_MAP_SHA:?exact targeted helper manifest required}"
[[ "$TRIA_R90_V2_HELPER_MAP_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r90-v2-corrected-root
printf '%s  %s\n' "$TRIA_R90_V2_HELPER_MAP_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B "$p/verify.py"
