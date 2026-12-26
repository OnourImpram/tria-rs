#!/usr/bin/env bash
# Scoped R68 old native shadow-only map proof. No renderer timing; no retained reruns.
# The outer hosted lane installs pinned Rust/Mesa and fetches the GPU lockfile once.
set -euo pipefail
test "$#" -eq 1
E=$(realpath -m "$1")
H=$(realpath scripts/r68-shadow-map-old)
test ! -e "$E"
mkdir -p "$E/raw"
finish() {
    local status=$?
    trap - EXIT
    set +e
    python3 -B "$H/verify-r68-shadow-map-old-manifest.py" --root "$E" \
        --pins "$H/source-and-helper.sha256" --out "$E/scope-manifest.json"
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
    printf 'R68_SHADOW_MAP_COMMAND %s exit=%s\n' "$stem" "$rc"
    tail -5 "$E/$stem.log" || true
}
# Exact source and immediate helper->combined test-only->accepted main lineage.
# The root supplies literal direct Git pins once the final accepted base exists.
: "${GITHUB_SHA:?missing exact hosted helper commit}"
: "${TRIA_R68_OLD_TEST_COMMIT:?missing exact combined test source commit}"
: "${TRIA_R68_OLD_TEST_TREE:?missing exact combined test source tree}"
: "${TRIA_R68_OLD_BASE_COMMIT:?missing accepted main commit}"
: "${TRIA_R68_OLD_BASE_TREE:?missing accepted main tree}"
printf 'helper=%s\ntest=%s\ntestTree=%s\nbase=%s\nbaseTree=%s\n' \
    "$GITHUB_SHA" "$TRIA_R68_OLD_TEST_COMMIT" "$TRIA_R68_OLD_TEST_TREE" \
    "$TRIA_R68_OLD_BASE_COMMIT" "$TRIA_R68_OLD_BASE_TREE" > "$E/expected-source.txt"
printf 'helper=%s\ntest=%s\ntestTree=%s\nbase=%s\nbaseTree=%s\n' \
    "$(git rev-parse HEAD)" "$(git rev-parse HEAD^)" "$(git rev-parse 'HEAD~1^{tree}')" \
    "$(git rev-parse HEAD^^)" "$(git rev-parse 'HEAD~2^{tree}')" > "$E/source-identity.txt"
git rev-parse 'HEAD^{tree}' > "$E/helper-tree.txt"
capture identity-check cmp "$E/expected-source.txt" "$E/source-identity.txt"
test "$(cat "$E/identity-check.exit")" = 0
test -z "$(git status --porcelain --untracked-files=no)"
cp "$H/source-and-helper.sha256" "$E/source-pins.sha256"
capture source-check sha256sum -c "$H/source-and-helper.sha256"
test "$(cat "$E/source-check.exit")" = 0
capture synthetic python3 -B "$H/verify-r68-shadow-only-maps.py" --self-test
test "$(cat "$E/synthetic.exit")" = 0
# Real software Vulkan, never a CPU stand-in for these native GPU modes.
test -n "$RUNNER_TEMP" && test -n "$CARGO_TARGET_DIR"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
test -f "${icds[0]}"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r68-shadow-map-xdg"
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
capture guard python3 -B "$H/verify-r68-shadow-only-maps.py" --phase old \
    --exit-code "$(cat "$E/gpu.exit")" --log "$E/gpu.log" --raw "$E/raw" --out "$E/verified.json"
printf 'R68_SHADOW_MAP_OLD gpu=%s guard=%s\n' \
    "$(cat "$E/gpu.exit")" "$(cat "$E/guard.exit")" | tee "$E/terminal.txt"
# Exit trap keeps exact full/partial evidence; old proof demands the single
# exact intended terminal assert AFTER all 78 complete raw and controls.
test "$(cat "$E/gpu.exit")" = 101 && test "$(cat "$E/guard.exit")" = 0
