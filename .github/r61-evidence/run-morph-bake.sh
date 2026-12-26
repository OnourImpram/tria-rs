#!/usr/bin/env bash
set -euo pipefail
# Test-only capture, run from exact approved common source. The caller verifies source and r188 archive provenance.
mode=${1:?baseline or corrected}
evidence=$(realpath -m "${2:?evidence directory}")
official_module=$(realpath "${3:?official three.module.js path}")
guard=$(realpath "${4:?guard Python path}")
comparator=$(realpath "${5:?comparator JS path}")
[[ "$mode" = baseline || "$mode" = corrected ]]
mkdir -p "$evidence"
capture() {
    local prefix=$1; shift
    set +e
    "$@" >"$evidence/$prefix.log" 2>&1
    local rc=$?
    set -e
    printf '%s\n' "$rc" >"$evidence/$prefix.exit"
}
for profile in debug release; do
    flags=()
    [[ "$profile" = release ]] && flags=(--release)
    mkdir -p "$evidence/raw-$profile"
    export TRIA_R61_MORPH_BAKE_DIR="$evidence/raw-$profile"
    for lane in geometry render; do
        capture "$lane-legacy-$profile" cargo test --locked -p "tria-$lane" "${flags[@]}" --test r61_position_morph_bake_legacy -- --nocapture --test-threads=1
        if [[ "$mode" = baseline ]]; then
            prefix="$lane-desired-check-$profile"
            set +e
            cargo check --locked -p "tria-$lane" "${flags[@]}" --test r61_position_morph_bake --message-format=json >"$evidence/$prefix.jsonl" 2>"$evidence/$prefix.stderr"
            rc=$?
            set -e
            printf '%s\n' "$rc" >"$evidence/$prefix.exit"
        else
            capture "$lane-desired-$profile" cargo test --locked -p "tria-$lane" "${flags[@]}" --test r61_position_morph_bake -- --nocapture --test-threads=1
        fi
    done
    capture "official-legacy-$profile" node "$comparator" "$official_module" "$evidence/geometry-legacy-$profile.log" "$evidence/official-legacy-$profile.json"
    if [[ "$mode" = corrected ]]; then
        capture "official-desired-$profile" node "$comparator" "$official_module" "$evidence/geometry-desired-$profile.log" "$evidence/official-desired-$profile.json"
    fi
done
unset TRIA_R61_MORPH_BAKE_DIR
capture guard python3 "$guard" --mode "$mode" --dir "$evidence" --out "$evidence/guard.json"
rc=0
for required in "$evidence/guard.exit" "$evidence"/official-*.exit; do
    [[ -f "$required" && "$(cat "$required")" = 0 && -s "${required%.exit}.json" ]] || rc=1
done
exit "$rc"
