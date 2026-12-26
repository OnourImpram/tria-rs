#!/usr/bin/env bash
# Exact corrected R68 scope. Reuses the one immutable old hosted artifact,
# no old rerender; new native GPU once. The caller fetches exact old Git
# objects and current GPU Cargo.lock dependencies; use pinned Rust/Mesa.
set -euo pipefail
test "$#" -eq 2
E=$(realpath -m "$1")
OLD=$(realpath -m "$2")
H=$(realpath scripts/r68-shadow-map-corrected)
O=$(realpath scripts/r68-shadow-map-old)
ROOT=$(pwd -P)
test ! -e "$E"
mkdir -p "$E/raw"
finish() {
    local status=$?
    trap - EXIT
    set +e
    python3 -B "$H/verify-r68-shadow-map-corrected.py" --mode manifest \
        --root "$E" --source "$ROOT" --pins "$H/source-and-helper.sha256" \
        --out "$E/scope-manifest.json"
    local proof=$?
    if [[ "$status" != 0 ]]; then exit "$status"; fi
    exit "$proof"
}
trap finish EXIT
capture() {
    local stem=$1 rc
    shift
    set +e
    "$@" > "$E/$stem.log" 2>&1
    rc=$?
    set -e
    printf '%s\n' "$rc" > "$E/$stem.exit"
    printf 'R68_SHADOW_MAP_CORRECTED_COMMAND %s exit=%s\n' "$stem" "$rc"
    tail -5 "$E/$stem.log" || true
}
: "${GITHUB_SHA:?missing exact hosted helper sha}"
: "${TRIA_R68_CORRECTED_PRODUCT_COMMIT:?missing exact normalized product sha}"
: "${TRIA_R68_CORRECTED_PRODUCT_TREE:?missing exact normalized product tree}"
printf 'helper=%s\nproduct=%s\nproductTree=%s\n' "$GITHUB_SHA" \
    "$TRIA_R68_CORRECTED_PRODUCT_COMMIT" "$TRIA_R68_CORRECTED_PRODUCT_TREE" > "$E/expected-source.txt"
printf 'helper=%s\nproduct=%s\nproductTree=%s\n' "$(git rev-parse HEAD)" \
    "$(git rev-parse HEAD^)" "$(git rev-parse 'HEAD~1^{tree}')" > "$E/source-identity.txt"
git rev-parse 'HEAD^{tree}' > "$E/helper-tree.txt"
capture identity-check cmp "$E/expected-source.txt" "$E/source-identity.txt"
test "$(cat "$E/identity-check.exit")" = 0
test -z "$(git status --porcelain --untracked-files=no)"
cp "$H/source-and-helper.sha256" "$E/source-pins.sha256"
capture source-check sha256sum -c "$H/source-and-helper.sha256"
test "$(cat "$E/source-check.exit")" = 0
# Keep complete old raw and metadata in the new artifact, preserving the
# independently verified old manifest and all78 actual source images literally.
test -d "$OLD" && test ! -L "$OLD"
cp -a "$OLD" "$E/prior"
capture old-replay python3 -B "$H/verify-r68-shadow-map-corrected.py" --mode old \
    --root "$E/prior" --source "$ROOT" --out "$E/old-replay.json"
test "$(cat "$E/old-replay.exit")" = 0
capture synthetic python3 -B "$O/verify-r68-shadow-only-maps.py" --self-test
test "$(cat "$E/synthetic.exit")" = 0
test -n "$RUNNER_TEMP" && test -n "$CARGO_TARGET_DIR"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
test -f "${icds[0]}"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r68-shadow-map-corrected-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/icd-path.txt"
sha256sum "$VK_ICD_FILENAMES" > "$E/icd.sha256"
cp "$VK_ICD_FILENAMES" "$E/icd.json"
rustc +1.101.0 -Vv > "$E/rustc.txt"
cargo +1.101.0 -V > "$E/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
capture gpu env TRIA_R68_SHADOW_MAP_EVIDENCE="$E/raw" \
    cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
    --lib gpu::r68_shadow_only_map_tests::shadow_only_decoded_maps_do_not_consume_color_resources \
    -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$O/verify-r68-shadow-only-maps.py" --phase corrected \
    --exit-code "$(cat "$E/gpu.exit")" --log "$E/gpu.log" --raw "$E/raw" --out "$E/verified.json" \
    --prior-raw "$E/prior/raw" --prior-receipt "$E/prior/verified.json"
printf 'R68_SHADOW_MAP_CORRECTED old=%s gpu=%s guard=%s\n' \
    "$(cat "$E/old-replay.exit")" "$(cat "$E/gpu.exit")" "$(cat "$E/guard.exit")" | tee "$E/terminal.txt"
test "$(cat "$E/gpu.exit")" = 0 && test "$(cat "$E/guard.exit")" = 0
