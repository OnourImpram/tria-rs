#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
cd "$(git rev-parse --show-toplevel)"
: "${GITHUB_SHA:?exact helper checkout required}"
: "${TRIA_R97_WEB_README_RECOVERY_HELPER_SHA:?exact new helper manifest required}"
[[ "$TRIA_R97_WEB_README_RECOVERY_HELPER_SHA" =~ ^[0-9a-f]{64}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
p=scripts/r97-web-readme-recovery
printf '%s  %s\n' "$TRIA_R97_WEB_README_RECOVERY_HELPER_SHA" "$p/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$p/helper-pins.sha256"
python3 -B "$p/verify-root.py"
