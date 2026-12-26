#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: run-r69-mesh-surface.sh baseline|corrected E H' >&2; exit 64; }
mode=$1; E=$2; H=$3
[[ "$mode" == baseline || "$mode" == corrected ]]
[[ ! -e "$E" ]]; mkdir -p "$E"
for profile in debug release; do
    flags=(); [[ "$profile" == release ]] && flags+=(--release)
    rc=0
    cargo test --locked "${flags[@]}" -p tria-physics --test r69_mesh_surface_legacy -- --nocapture --test-threads=1 >"$E/legacy-$profile.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" >"$E/legacy-$profile.exit"
    rc=0
    if [[ "$mode" == baseline ]]; then
        cargo check --locked "${flags[@]}" -p tria-physics --test r69_mesh_surface_desired --message-format=json >"$E/desired-check-$profile.jsonl" 2>"$E/desired-check-$profile.stderr" || rc=$?
        printf '%s\n' "$rc" >"$E/desired-check-$profile.exit"
    else
        cargo test --locked "${flags[@]}" -p tria-physics --test r69_mesh_surface_desired -- --nocapture --test-threads=1 >"$E/desired-$profile.log" 2>&1 || rc=$?
        printf '%s\n' "$rc" >"$E/desired-$profile.exit"
    fi
done
rc=0
python3 -B "$H/verify-r69-mesh-surface.py" --mode "$mode" --dir "$E" --fixture crates/tria-physics/tests/r69_mesh_surface_desired.rs --reference "$H/fraction-receipt.json" --out "$E/guard.json" >"$E/guard.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/guard.exit"
exit "$rc"
