#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: run-r70-scene-authored.sh baseline|corrected E H' >&2; exit 64; }
mode=$1; E=$2; H=$3
[[ "$mode" == baseline || "$mode" == corrected ]]
[[ ! -e "$E" ]];mkdir -p "$E"
for profile in debug release; do
 flags=();[[ "$profile" == release ]] && flags+=(--release)
 rc=0
 cargo test --locked "${flags[@]}" -p tria-scene --test r70_scene_authored_metadata -- --nocapture --test-threads=1 >"$E/$profile.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" >"$E/$profile.exit"
done
rc=0
python3 -B "$H/verify-r70-scene-authored.py" --mode "$mode" --dir "$E" --out "$E/guard.json" >"$E/guard.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/guard.exit"
exit "$rc"
