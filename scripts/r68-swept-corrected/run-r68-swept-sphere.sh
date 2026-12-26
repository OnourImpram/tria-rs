#!/usr/bin/env bash
set -euo pipefail
MODE=${1:?baseline or corrected}
E=$(realpath -m "${2:?fresh evidence directory}")
H=$(realpath "${3:?guard directory}")
[[ "$MODE" = baseline || "$MODE" = corrected ]]
test ! -e "$E"; mkdir -p "$E"
fixture="$PWD/crates/tria-physics/tests/r68_swept_sphere_desired.rs"
for profile in debug release; do
    flags=(); if [[ "$profile" == release ]]; then flags=(--release); fi
    rc=0
    cargo test --locked "${flags[@]}" -p tria-physics --test r68_swept_sphere_legacy -- --nocapture --test-threads=1 > "$E/legacy-$profile.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$E/legacy-$profile.exit"
    rc=0
    if [[ "$MODE" == baseline ]]; then
        cargo check --locked "${flags[@]}" -p tria-physics --test r68_swept_sphere_desired --message-format=json > "$E/desired-check-$profile.jsonl" 2> "$E/desired-check-$profile.stderr" || rc=$?
        printf '%s\n' "$rc" > "$E/desired-check-$profile.exit"
    else
        cargo test --locked "${flags[@]}" -p tria-physics --test r68_swept_sphere_desired -- --nocapture --test-threads=1 > "$E/desired-$profile.log" 2>&1 || rc=$?
        printf '%s\n' "$rc" > "$E/desired-$profile.exit"
    fi
done
rc=0
python3 -B "$H/verify-r68-swept-sphere.py" --mode "$MODE" --dir "$E" --fixture "$fixture" --reference "$H/fraction-receipt.json" --out "$E/guard.json" > "$E/guard.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/guard.exit"
test "$rc" = 0 && test -s "$E/guard.json"
