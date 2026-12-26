#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: run-r75-wide-ray.sh old|corrected E H' >&2; exit 64; }
phase=$1;E=$2;H=$3
[[ $phase == old || $phase == corrected ]]
[[ ! -e "$E" ]]; mkdir -p "$E"; E=$(realpath "$E"); H=$(realpath "$H")
capture() {
  local name=$1 rc=0; shift
  "$@" >"$E/$name.log" 2>&1 || rc=$?
  printf '%s\n' "$rc" >"$E/$name.exit"
}
archive() { (cd "$E"; find . -type f ! -path './SHA256SUMS' -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS); }
trap archive EXIT
python3 -B "$H/wide-ray-oracle.py" --out "$E/analytic.json"
for profile in debug release; do
  flags=(); [[ "$profile" == release ]] && flags=(--release)
  capture "$profile-current" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --test r75_wide_ray_nearest -- --nocapture --test-threads=1
  capture "$profile-spatial" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --test spatial -- --nocapture --test-threads=1
done
capture guard python3 -B "$H/verify-r75-wide-ray.py" --phase "$phase" --dir "$E" --out "$E/guard.json"
[[ $(cat "$E/guard.exit") == 0 ]]
