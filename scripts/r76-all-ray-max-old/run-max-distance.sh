#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: run-max-distance.sh old|corrected E H' >&2; exit 64; }
phase=$1;E=$2;H=$3
[[ $phase == old || $phase == corrected ]]
[[ ! -e "$E" ]];mkdir -p "$E";E=$(realpath "$E");H=$(realpath "$H")
capture() {
 local name=$1 rc=0;shift
 "$@" >"$E/$name.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" >"$E/$name.exit"
}
archive() {(cd "$E";find . -type f ! -path './SHA256SUMS' -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS);}
trap archive EXIT
python3 -B "$H/max-distance-oracle.py" --out "$E/analytic.json"
test "$(sha256sum "$E/analytic.json" | cut -d' ' -f1)" = 25225c18792acf89ee9b25c2b80e4794c0388fc47b97eed2e91586f725f7e66c
for profile in debug release; do
 flags=(); [[ "$profile" == release ]] && flags=(--release)
 capture "$profile-legacy" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --test r76_all_ray_max_distance_legacy -- --nocapture --test-threads=1
 if [[ "$phase" == old ]]; then
  capture "$profile-desired" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --test r76_all_ray_max_distance_desired --no-run
 else
  capture "$profile-desired" cargo test --locked "${flags[@]}" -p tria-geometry --all-features --test r76_all_ray_max_distance_desired -- --nocapture --test-threads=1
 fi
done
capture guard python3 -B "$H/verify-max-distance.py" --phase "$phase" --dir "$E" --out "$E/guard.json"
[[ $(cat "$E/guard.exit") == 0 ]]
