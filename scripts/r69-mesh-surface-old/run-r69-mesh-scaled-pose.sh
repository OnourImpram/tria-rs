#!/usr/bin/env bash
set -euo pipefail
[[ $# == 4 ]] || { echo 'usage: run-r69-mesh-scaled-pose.sh baseline|corrected E H REFERENCE' >&2; exit 64; }
mode=$1; E=$2; H=$3; reference=$4
[[ "$mode" == baseline || "$mode" == corrected ]]
[[ ! -e "$E" ]]; mkdir -p "$E"
for profile in debug release; do
    flags=(); [[ "$profile" == release ]] && flags+=(--release)
    rc=0
    if [[ "$mode" == baseline ]]; then
        cargo check --locked "${flags[@]}" -p tria-physics --test r69_mesh_surface_scaled_pose --message-format=json >"$E/scaled-check-$profile.jsonl" 2>"$E/scaled-check-$profile.stderr" || rc=$?
        printf '%s\n' "$rc" >"$E/scaled-check-$profile.exit"
    else
        cargo test --locked "${flags[@]}" -p tria-physics --test r69_mesh_surface_scaled_pose -- --nocapture --test-threads=1 >"$E/scaled-$profile.log" 2>&1 || rc=$?
        printf '%s\n' "$rc" >"$E/scaled-$profile.exit"
    fi
done
rc=0
python3 -B "$H/verify-r69-mesh-scaled-pose.py" --mode "$mode" --dir "$E" --fixture crates/tria-physics/tests/r69_mesh_surface_scaled_pose.rs --reference "$reference" --out "$E/guard.json" >"$E/guard.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/guard.exit"
exit "$rc"
