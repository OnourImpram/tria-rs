#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: run-r73-impulse-linear.sh old|corrected E H' >&2; exit 64; }
phase=$1;E=$2;H=$3
[[ $phase == old || $phase == corrected ]]
[[ ! -e "$E" ]];mkdir -p "$E";E=$(realpath "$E");H=$(realpath "$H")
capture() {
 local name=$1 rc=0;shift
 "$@" >"$E/$name.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" >"$E/$name.exit"
}
python3 -B "$H/verify-r73-impulse-linear.py" --phase model --out "$E/analytic.json"
for profile in debug release; do
 flags=();[[ "$profile" == release ]] && flags+=(--release)
 capture "$profile" cargo test --locked "${flags[@]}" -p tria-physics --all-features --test r73_impulse_linear_supplement -- --nocapture --test-threads=1
done
capture guard python3 -B "$H/verify-r73-impulse-linear.py" --phase "$phase" --dir "$E" --out "$E/guard.json"
(cd "$E";find . -type f ! -path './SHA256SUMS' -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS)
[[ $(cat "$E/guard.exit") == 0 ]]
