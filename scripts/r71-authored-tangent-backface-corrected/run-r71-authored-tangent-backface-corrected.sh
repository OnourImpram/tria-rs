#!/usr/bin/env bash
# Corrected actual runner with original independently admitted immutable old maps.
set -euo pipefail
test "$#" -eq 2
E=$(realpath -m "$1"); H=$(realpath "$2"); test ! -e "$E"; mkdir -p "$E"
finish() {
    local rc=$?
    trap - EXIT
    if ! (cd "$E" && find . -type f ! -path ./SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi
    exit "$rc"
}
trap finish EXIT
(cd "$H" && sha256sum -c helper-pins.sha256)
rc=0
bash "$H/run-r71-authored-tangent-backface.sh" corrected "$E/proof" "$H" "$H/prior-old" > "$E/runner.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/runner.exit"; test "$rc" = 0
rc=0
python3 -B "$H/verify-r71-authored-tangent-backface-corrected-join.py" --root "$E/proof" --helper "$H" --out "$E/joined.json" > "$E/join.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/join.exit"; test "$rc" = 0
