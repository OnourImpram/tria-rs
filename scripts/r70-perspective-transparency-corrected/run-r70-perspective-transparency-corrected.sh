#!/usr/bin/env bash
# R70 corrected native scope, exact retained old raw and explicit profile.
set -euo pipefail
test "$#" -eq 2
R=$(realpath -m "$1")
H=$(realpath "$2")
test ! -e "$R"
mkdir -p "$R"
finish() {
    local rc=$?
    trap - EXIT
    if ! (cd "$R" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi
    exit "$rc"
}
trap finish EXIT
: "${GITHUB_SHA:?exact published helper}"
: "${TRIA_R70_CORRECTED_PRODUCT_COMMIT:?exact normalized product parent}"
: "${TRIA_R70_CORRECTED_PRODUCT_TREE:?exact normalized tree}"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$TRIA_R70_CORRECTED_PRODUCT_COMMIT"
test "$(git rev-parse 'HEAD~1^{tree}')" = "$TRIA_R70_CORRECTED_PRODUCT_TREE"
test -z "$(git status --porcelain --untracked-files=no)"
test "$(rustc -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)"
git log -2 --format='%H %T %P' > "$R/checkout.txt"
{ rustc -Vv; cargo -V; uname -a; } > "$R/toolchain.log"
sha256sum -c "$H/fixture-pins.sha256" > "$R/fixture-pins.log"
(cd "$H" && sha256sum -c helper-pins.sha256) > "$R/helper-pins.log"
manifest=crates/tria-wgpu/Cargo.toml
capture() {
    local stem=$1 rc=0; shift
    "$@" > "$stem.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$stem.exit"
}
unset TRIA_R70_EXPECT_OLD_RED
rc=0
for profile in debug release; do
    D="$R/$profile"
    mkdir -p "$D"
    flags=(); [[ "$profile" == release ]] && flags=(--release)
    for phase in retained corrected; do
        E="$D/$phase"; mkdir -p "$E/raw"
        if [[ "$phase" == retained ]]; then
            target=r70_perspective_transparency_legacy
            kind=legacy
        else
            target=r70_perspective_transparency_desired
            kind=requested
        fi
        capture "$E/cpu" env TRIA_R70_TRANSPARENCY_RAW_DIR="$E/raw" cargo +1.101.0 test --locked --offline --manifest-path "$manifest" --all-features "${flags[@]}" --test "$target" "r70_${kind}_perspective_transparency_cpu" -- --exact --nocapture --test-threads=1
        capture "$E/gpu" env TRIA_R70_TRANSPARENCY_RAW_DIR="$E/raw" cargo +1.101.0 test --locked --offline --manifest-path "$manifest" --all-features "${flags[@]}" --test "$target" "r70_${kind}_perspective_transparency_gpu" -- --ignored --exact --nocapture --test-threads=1
        capture "$E/guard" python3 -B "$H/verify-r70-perspective-transparency.py" --root "$E" --phase "$phase" --old-map "$H/prior-old-map.json" --out "$E/receipt.json"
        [[ "$(cat "$E/guard.exit")" == 0 ]] || rc=1
    done
    for backend in cpu gpu; do
        ignored=(); [[ "$backend" == gpu ]] && ignored=(--ignored)
        capture "$D/r40-$backend" env TRIA_R40_REQUIRE_SOFTWARE_VULKAN=1 cargo +1.101.0 test --locked --offline --manifest-path "$manifest" --all-features "${flags[@]}" --test r40_orthographic_transparency_order "${backend}_canonical_orthographic_transparency_is_view_depth_ordered" -- "${ignored[@]}" --exact --nocapture --test-threads=1
        capture "$D/r40-$backend-guard" python3 -B scripts/verify-r40-orthographic-transparency.py "$backend" "$D/r40-$backend.log" "$(cat "$D/r40-$backend.exit")" "$D/r40-$backend.json"
        [[ "$(cat "$D/r40-$backend.exit")" == 0 && "$(cat "$D/r40-$backend-guard.exit")" == 0 ]] || rc=1
    done
done
capture "$R/join" python3 -B "$H/verify-r70-perspective-transparency-joined.py" --root "$R" --old-map "$H/prior-old-map.json" --out "$R/joined.json"
test "$rc" = 0
test "$(cat "$R/join.exit")" = 0
