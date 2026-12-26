#!/usr/bin/env bash
# R71 current test-only old shared view descriptor and R70 lifecycle actual scope. No product.
set -euo pipefail
test "$#" -eq 1
ROOT=$(pwd -P)
H=$(realpath scripts/r71-shared-view-old)
E=$(realpath -m "$1")
test ! -e "$E"
mkdir -p "$E/raw"
finish() {
    local status=$?
    trap - EXIT
    set +e
    python3 -B "$H/verify-old-manifest.py" --root "$E" --source "$ROOT" \
        --pins "$H/source-and-helper.sha256" --out "$E/scope-manifest.json"
    local proof=$?
    if [[ "$status" != 0 ]]; then exit "$status"; fi
    exit "$proof"
}
trap finish EXIT
capture() {
    local stem=$1 rc
    shift
    set +e; "$@" > "$E/$stem.log" 2>&1; rc=$?; set -e
    printf '%s\n' "$rc" > "$E/$stem.exit"
    printf 'R71_SHARED_VIEW_OLD_COMMAND %s exit=%s\n' "$stem" "$rc"
    tail -5 "$E/$stem.log" || true
}
: "${GITHUB_SHA:?missing exact hosted helper SHA}"
: "${TRIA_R71_TEST_SOURCE_COMMIT:?missing exact test-only commit}"
: "${TRIA_R71_TEST_SOURCE_TREE:?missing exact test-only tree}"
: "${TRIA_R71_BASE_COMMIT:?missing exact accepted main}"
: "${TRIA_R71_BASE_TREE:?missing exact accepted tree}"
printf 'helper=%s\ntest=%s\ntestTree=%s\nbase=%s\nbaseTree=%s\n' "$GITHUB_SHA" \
    "$TRIA_R71_TEST_SOURCE_COMMIT" "$TRIA_R71_TEST_SOURCE_TREE" "$TRIA_R71_BASE_COMMIT" "$TRIA_R71_BASE_TREE" > "$E/expected-source.txt"
printf 'helper=%s\ntest=%s\ntestTree=%s\nbase=%s\nbaseTree=%s\n' "$(git rev-parse HEAD)" \
    "$(git rev-parse HEAD^)" "$(git rev-parse 'HEAD~1^{tree}')" "$(git rev-parse HEAD^^)" "$(git rev-parse 'HEAD~2^{tree}')" > "$E/source-identity.txt"
git rev-parse 'HEAD^{tree}' > "$E/helper-tree.txt"
capture identity-check cmp "$E/expected-source.txt" "$E/source-identity.txt"
test "$(cat "$E/identity-check.exit")" = 0
test -z "$(git status --porcelain --untracked-files=no)"
cp "$H/source-and-helper.sha256" "$E/source-pins.sha256"
capture source-check sha256sum -c "$H/source-and-helper.sha256"
test "$(cat "$E/source-check.exit")" = 0
capture synthetic python3 -B "$H/self-test-verifier.py"
test "$(cat "$E/synthetic.exit")" = 0
: "${RUNNER_TEMP:?missing actual runner temp}"
: "${CARGO_TARGET_DIR:?missing target path}"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1 && test -f "${icds[0]}"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r71-shared-view-old-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/icd-path.txt"
sha256sum "$VK_ICD_FILENAMES" > "$E/icd.sha256"
cp "$VK_ICD_FILENAMES" "$E/icd.json"
rustc +1.101.0 -Vv > "$E/rustc.txt"
cargo +1.101.0 -V > "$E/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
capture gpu env TRIA_R71_SHARED_VIEW_EVIDENCE="$E/raw" \
    cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --lib \
    gpu::r71_shared_texture_view_tests::r71_shared_decoded_level_zero_texture_views \
    -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$H/verify-r71-shared-views.py" --phase old --log "$E/gpu.log" \
    --exit-code "$(cat "$E/gpu.exit")" --raw "$E/raw" --out "$E/verified.json"
printf 'R71_SHARED_VIEW_OLD gpu=%s guard=%s\n' "$(cat "$E/gpu.exit")" "$(cat "$E/guard.exit")" | tee "$E/terminal.txt"
test "$(cat "$E/gpu.exit")" = 101 && test "$(cat "$E/guard.exit")" = 0
