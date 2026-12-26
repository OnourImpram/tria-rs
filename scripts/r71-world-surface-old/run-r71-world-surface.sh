#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: run-r71-world-surface.sh baseline|corrected E H' >&2; exit 64; }
mode=$1;E=$2;H=$3
[[ "$mode" == baseline || "$mode" == corrected ]]
[[ ! -e "$E" ]];mkdir -p "$E"
python3 -B "$H/analytic-fraction.py" --out "$E/analytic-fraction.json"
for profile in debug release; do
 flags=();[[ "$profile" == release ]] && flags+=(--release)
 rc=0
 cargo test --locked "${flags[@]}" -p tria-geometry --test r71_world_surface_legacy -- --nocapture --test-threads=1 >"$E/$profile-legacy.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" >"$E/$profile-legacy.exit"
 rc=0
 if [[ "$mode" == baseline ]];then
  cargo test --locked "${flags[@]}" -p tria-geometry --test r71_world_surface_desired --no-run >"$E/$profile-desired.log" 2>&1 || rc=$?
 else
  cargo test --locked "${flags[@]}" -p tria-geometry --test r71_world_surface_desired -- --nocapture --test-threads=1 >"$E/$profile-desired.log" 2>&1 || rc=$?
 fi
 printf '%s\n' "$rc" >"$E/$profile-desired.exit"
done
rc=0
python3 -B "$H/verify-r71-world-surface.py" --mode "$mode" --dir "$E" --out "$E/guard.json" >"$E/guard.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/guard.exit"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS)
exit "$rc"
