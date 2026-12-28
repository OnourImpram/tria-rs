#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]]
old="$1"
tarball="$2"
out="$3"
here="scripts/r85-convex-grid-corrected"
mkdir -p "$out"
[[ -z "$(find "$out" -mindepth 1 -print -quit)" ]]
finish() {
    local rc=$?
    trap - EXIT
    (
        cd "$out"
        LC_ALL=C find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS
    )
    exit "$rc"
}
trap finish EXIT
run() {
    local stem="$1" rc=0
    shift
    printf '%s\n' "$*" > "$out/$stem.command"
    "$@" > "$out/$stem.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$out/$stem.exit"
    cat "$out/$stem.log"
    return "$rc"
}
sha256sum --check "$here/source-and-helper.sha256" > "$out/helper-pins.log"
cp "$here/source-and-helper.sha256" "$out/source-and-helper.sha256"
python3 -I -B "$here/verify-source.py" > "$out/source.json"
run prior-join python3 -I -B "$here/verify-prior.py" "$old" "$tarball"
cp "$out/prior-join.log" "$out/prior-join.json"
run old-replay python3 -I -B "$here/verify-raw.py" --phase old --root "$old"
cmp "$out/old-replay.log" "$old/receipt.json"
cp "$old/official.json" "$out/official.json"
cp "$old/receipt.json" "$out/old-receipt.json"
run rustc-version rustc --version
grep -Eq '^rustc 1\.101\.0 ' "$out/rustc-version.log"
run cargo-version cargo --version
grep -Eq '^cargo 1\.101\.0 ' "$out/cargo-version.log"
run python-version python3 --version
run oracle python3 -I -B "$here/oracle.py"
cmp "$out/oracle.log" "$here/oracle.json"
mapfile -t selected < <(python3 -I -B -c 'import json,sys; j=json.load(open(sys.argv[1])); print(*j["tests"],sep="\n")' "$here/oracle.json")
[[ "${#selected[@]}" == 12 ]]
retained=(
    hulls_hold_every_point_and_are_closed
    hulls_are_closed_and_hold_every_point
    large_hulls_take_little_more_than_linear_work
    hulls_far_from_the_origin_face_outward
)
for profile in debug release; do
    rel=()
    if [[ "$profile" == release ]]; then
        rel=(--release)
    fi
    for test in "${selected[@]}"; do
        run "$profile-$test" cargo test --locked -p tria-geometry --all-features "${rel[@]}" --test r85_convex_hull_grid_translation -- "$test" --exact --nocapture --test-threads=1 || :
    done
    for test in "${retained[@]}"; do
        run "$profile-retained-$test" cargo test --locked -p tria-geometry --all-features "${rel[@]}" --lib -- "tools::tests::$test" --exact --nocapture --test-threads=1 || :
    done
done
run independent-raw python3 -I -B "$here/verify-raw.py" --phase corrected --root "$out" --prior "$old"
cp "$out/independent-raw.log" "$out/receipt.json"
printf '%s\n' 'R85_CONVEX_GRID_GENUINE_CORRECTED_PASS: 12 actual passing/26 rows,15 solids+11 retained denials,4 retained per profile,15 exact old actual official references reused.'
