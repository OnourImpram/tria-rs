#!/usr/bin/env bash
# Current actual only; replay frozen prior archives without rerunning old GPU.
set -euo pipefail
test "$#" -eq 3
ROOT=$(pwd -P)
H=$(realpath scripts/r71-shared-view-corrected)
E=$(realpath -m "$1")
PRIOR=$(realpath "$2")
R70_PRIOR=$(realpath "$3")
test ! -e "$E" && test -d "$PRIOR" && test -d "$R70_PRIOR"
mkdir -p "$E/raw" "$E/r70-raw"
finish() {
    local status=$?
    trap - EXIT
    set +e
    python3 -B "$H/verify-corrected-manifest.py" --root "$E" --source "$ROOT" \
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
    printf 'R71_SHARED_VIEW_CORRECTED_COMMAND %s exit=%s\n' "$stem" "$rc"
    tail -5 "$E/$stem.log" || true
}
: "${GITHUB_SHA:?missing helper commit}" "${TRIA_R71_PRODUCT_COMMIT:?missing normalized product}" "${TRIA_R71_PRODUCT_TREE:?missing normalized tree}"
printf 'helper=%s\nproduct=%s\nproductTree=%s\n' "$GITHUB_SHA" "$TRIA_R71_PRODUCT_COMMIT" "$TRIA_R71_PRODUCT_TREE" > "$E/expected-source.txt"
printf 'helper=%s\nproduct=%s\nproductTree=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^)" "$(git rev-parse 'HEAD~1^{tree}')" > "$E/source-identity.txt"
git rev-parse 'HEAD^{tree}' > "$E/helper-tree.txt"
capture identity-check cmp "$E/expected-source.txt" "$E/source-identity.txt"
test "$(cat "$E/identity-check.exit")" = 0 && test -z "$(git status --porcelain --untracked-files=no)"
cp "$H/source-and-helper.sha256" "$E/source-pins.sha256"
capture source-check sha256sum -c "$H/source-and-helper.sha256"
test "$(cat "$E/source-check.exit")" = 0
capture synthetic python3 -B "$H/self-test-verifier.py"
test "$(cat "$E/synthetic.exit")" = 0
mkdir "$E/prior" "$E/r70-prior"; cp -a "$PRIOR/." "$E/prior/"; cp -a "$R70_PRIOR/." "$E/r70-prior/"
capture prior-guard python3 -B "$H/replay-r71-old.py" --prior "$E/prior" --out "$E/prior-replayed.json"
capture r70-prior-guard python3 -B "$H/replay-r70-old.py" --prior "$E/r70-prior" --out "$E/r70-prior-replayed.json"
test "$(cat "$E/prior-guard.exit")" = 0 && test "$(cat "$E/r70-prior-guard.exit")" = 0
: "${RUNNER_TEMP:?missing runner temp}" "${CARGO_TARGET_DIR:?missing target path}"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1 && test -f "${icds[0]}"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r71-shared-view-corrected-xdg"; mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/icd-path.txt"
sha256sum "$VK_ICD_FILENAMES" > "$E/icd.sha256"; cp "$VK_ICD_FILENAMES" "$E/icd.json"
rustc +1.101.0 -Vv > "$E/rustc.txt"; cargo +1.101.0 -V > "$E/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --lib)
capture gpu env TRIA_R71_SHARED_VIEW_EVIDENCE="$E/raw" "${P[@]}" gpu::r71_shared_texture_view_tests::r71_shared_decoded_level_zero_texture_views -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$H/verify-r71-shared-views.py" --phase corrected --log "$E/gpu.log" --exit-code "$(cat "$E/gpu.exit")" --raw "$E/raw" --prior-raw "$E/prior/raw" --prior-receipt "$E/prior/verified.json" --out "$E/verified.json"
capture r70-gpu env TRIA_R70_BAKED_RESIDENCY_EVIDENCE="$E/r70-raw" "${P[@]}" gpu::r70_baked_level_zero_residency_tests::r70_baked_level_zero_residency_and_promotion -- --ignored --exact --nocapture --test-threads=1
capture r70-guard python3 -B "$H/verify-r70-baked-residency.py" --phase corrected --log "$E/r70-gpu.log" --exit-code "$(cat "$E/r70-gpu.exit")" --raw "$E/r70-raw" --prior-raw "$E/r70-prior/raw" --prior-receipt "$E/r70-prior/verified.json" --out "$E/r70-verified.json"
printf 'R71_SHARED_VIEW_CORRECTED gpu=%s guard=%s r70gpu=%s r70guard=%s\n' "$(cat "$E/gpu.exit")" "$(cat "$E/guard.exit")" "$(cat "$E/r70-gpu.exit")" "$(cat "$E/r70-guard.exit")" | tee "$E/terminal.txt"
for stem in gpu guard r70-gpu r70-guard; do test "$(cat "$E/$stem.exit")" = 0;done
