#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: run-r74-mesh-sweep.sh old|corrected E H' >&2; exit 64; }
phase=$1;E=$2;H=$3
[[ $phase == old || $phase == corrected ]]
[[ ! -e "$E" ]];mkdir -p "$E";E=$(realpath "$E");H=$(realpath "$H")
capture() {
 local name=$1 rc=0;shift
 "$@" >"$E/$name.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" >"$E/$name.exit"
}
archive() {(cd "$E";find . -type f ! -path './SHA256SUMS' -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS);}
trap archive EXIT
python3 -B "$H/mesh-sweep-oracle.py" --out "$E/analytic.json"
for profile in debug release; do
 flags=();[[ "$profile" == release ]] && flags=(--release)
 capture "$profile-legacy" cargo test --locked "${flags[@]}" -p tria-physics --all-features --test r74_mesh_sweep_legacy -- --nocapture --test-threads=1
 if [[ "$phase" == old ]];then
  capture "$profile-desired" cargo test --locked "${flags[@]}" -p tria-physics --all-features --test r74_mesh_sweep_desired --no-run
 else
  capture "$profile-desired" cargo test --locked "${flags[@]}" -p tria-physics --all-features --test r74_mesh_sweep_desired -- --nocapture --test-threads=1
 fi
 for target in r73_offcenter_impulse_legacy r73_offcenter_impulse_desired r73_impulse_linear_supplement; do
  capture "$profile-prior-$target" cargo test --locked "${flags[@]}" -p tria-physics --all-features --test "$target" -- --nocapture --test-threads=1
 done
done
capture guard python3 -B "$H/verify-r74-mesh-sweep.py" --phase "$phase" --dir "$E" --out "$E/guard.json"
[[ $(cat "$E/guard.exit") == 0 ]]
