#!/usr/bin/env bash
set -euo pipefail
# Args are the exact shared official tar and an empty output directory.
[[ $# == 2 ]]
tarball="$1"
out="$2"
here="scripts/r85-convex-grid-old"
mkdir -p "$out"
[[ -z "$(find "$out" -mindepth 1 -print -quit)" ]]
tmp="$(mktemp -d "$RUNNER_TEMP/r85-convex-grid.XXXXXX")"
finish() {
    local rc=$?
    trap - EXIT
    rm -rf -- "$tmp"
    (
        cd "$out"
        LC_ALL=C find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS
    )
    exit "$rc"
}
trap finish EXIT

# Preserve genuine command, exit and complete raw output, including failure.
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
sha256sum "$tarball" > "$out/official-tar.sha256"
[[ "$(wc -c < "$tarball")" == 4490394 ]]
[[ "$(sha256sum "$tarball" | cut -d' ' -f1)" == 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9 ]]
tar -xzf "$tarball" -C "$tmp"
[[ "$(sha256sum "$tmp/package/examples/jsm/math/ConvexHull.js" | cut -d' ' -f1)" == 7b7d53ed4533556f555440676d2cbc3680ffab32b1a910c79c9a522019bd3a06 ]]
[[ "$(sha256sum "$tmp/package/examples/jsm/geometries/ConvexGeometry.js" | cut -d' ' -f1)" == f52f4c5f0cc42eaef25d7330e912693ae1d7a9b0df0a599cd35f5854e9ecb34e ]]
sha256sum "$tmp/package/examples/jsm/math/ConvexHull.js" "$tmp/package/examples/jsm/geometries/ConvexGeometry.js" > "$out/official-sources.sha256"
run rustc-version rustc --version
grep -Eq '^rustc 1\.101\.0 ' "$out/rustc-version.log"
run cargo-version cargo --version
grep -Eq '^cargo 1\.101\.0 ' "$out/cargo-version.log"
run python-version python3 --version
run node-version node --version
run oracle python3 -I -B "$here/oracle.py"
cmp "$out/oracle.log" "$here/oracle.json"
run official node "$here/official-r188.mjs" "$tmp/package" "$here/oracle.json"
cp "$out/official.log" "$out/official.json"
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
        # Genuine intended-red commands are classified only by verify-raw.
        run "$profile-$test" cargo test --locked -p tria-geometry --all-features "${rel[@]}" --test r85_convex_hull_grid_translation -- "$test" --exact --nocapture --test-threads=1 || :
    done
    for test in "${retained[@]}"; do
        run "$profile-retained-$test" cargo test --locked -p tria-geometry --all-features "${rel[@]}" --lib -- "tools::tests::$test" --exact --nocapture --test-threads=1 || :
    done
done
run independent-raw python3 -I -B "$here/verify-raw.py" --phase old --root "$out"
cp "$out/independent-raw.log" "$out/receipt.json"
printf '%s\n' 'R85_CONVEX_GRID_GENUINE_OLD_PASS: 8 intended runtime reds + 4 healthy, 7 solids + 11 denials, 4 retained per profile, 15 official solid charts.'
