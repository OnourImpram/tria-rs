#!/usr/bin/env bash
set -Eeuo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1 GIT_OPTIONAL_LOCKS=0 CARGO_TERM_COLOR=never
owner=scripts/r99-closest-surface-pruning-corrected
fixture=scripts/r99-closest-surface-pruning
out="${1:?new proof directory}"
prior="${2:?one exact original old ZIP}"
[[ ! -e "$out" && -f "$prior" && ! -L "$prior" ]]
mkdir -p "$out"
python3 -B "$owner/verify-source.py" >"$out/source.actual.json"
cp "$prior" "$out/prior-old.zip"
python3 -B "$owner/verify-corrected.py" prior "$out/prior-old.zip" >"$out/prior.actual.json"
capture() {
    local label="$1"; shift
    printf 'R99_CORRECTED_ACTUAL_COMMAND %s ' "$label"
    printf '%q ' "$@"
    printf '\n'
    local rc
    if "$@" >"$out/$label.stdout" 2>"$out/$label.stderr"; then rc=0; else rc=$?; fi
    printf '%s\n' "$rc" >"$out/$label.status"
    cat "$out/$label.stdout"
    cat "$out/$label.stderr" >&2
    printf 'R99_CORRECTED_ACTUAL_EXIT %s %s\n' "$label" "$rc"
}
capture oracle python3 -B "$fixture/oracle.py" --check "$fixture/expected.json"
[[ "$(cat "$out/oracle.status")" == 0 ]]
capture retained-oracle python3 -B "$owner/retained-oracle.py" --check "$owner/retained.json"
[[ "$(cat "$out/retained-oracle.status")" == 0 ]]
capture fetch cargo fetch --locked
[[ "$(cat "$out/fetch.status")" == 0 ]]
for profile in debug release; do
    flags=()
    [[ "$profile" == debug ]] || flags+=(--release)
    base=(cargo test --locked --offline -p tria-geometry "${flags[@]}")
    capture "$profile.compile" "${base[@]}" --lib --no-run
    [[ "$(cat "$out/$profile.compile.status")" == 0 ]]
    capture "$profile.target" "${base[@]}" --lib r99_closest_surface_pruning_tests -- --nocapture --test-threads=1
    retained=(r63_closest_surface r63_closest_surface_legacy r63_closest_surface_rational r71_world_surface_desired r71_world_surface_legacy r86_closest_surface_exact_zero)
    for i in "${!retained[@]}"; do
        capture "$profile.retained$i" "${base[@]}" --test "${retained[$i]}" -- --nocapture --test-threads=1
    done
done
python3 -B "$owner/verify-corrected.py" corrected "$out"
