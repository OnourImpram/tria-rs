#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: run-r72-outline.sh old|corrected E H' >&2; exit 64; }
P=$1;E=$2;H=$(realpath "$3")
[[ "$P" == old || "$P" == corrected ]]
[[ ! -e "$E" ]]; mkdir -p "$E";E=$(realpath "$E")
python3 -B "$H/outline-oracle.py" --out "$E/analytic.json"
for profile in debug release; do
  flags=(); [[ "$profile" == release ]] && flags+=(--release)
  for target in legacy desired; do
    rc=0
    cargo test --locked "${flags[@]}" -p tria-geometry --test "r72_outline_$target" -- --nocapture --test-threads=1 >"$E/$profile-$target.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" >"$E/$profile-$target.exit"
  done
done
rc=0
python3 -B "$H/verify-r72-outline.py" --phase "$P" --dir "$E" --out "$E/guard.json" >"$E/guard.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/guard.exit"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS)
if [[ "$rc" != 0 ]]; then cat "$E/guard.log"; fi
exit "$rc"
