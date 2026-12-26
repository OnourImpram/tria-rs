#!/usr/bin/env bash
# One corrected native lane, exact immutable old artifact, shared-Arc and R69 retained controls.
set -euo pipefail
test "$#" -eq 2
ROOT=$(pwd -P)
H=$(realpath scripts/r70-baked-residency-corrected)
E=$(realpath -m "$1")
PRIOR=$(realpath "$2")
test ! -e "$E" && test -d "$PRIOR"
mkdir -p "$E/raw" "$E/shared-raw" "$E/r69-cpu-raw" "$E/r69-gpu-raw" "$E/r69-supplement-raw"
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
    printf 'R70_BAKED_CORRECTED_COMMAND %s exit=%s\n' "$stem" "$rc"
    tail -5 "$E/$stem.log" || true
}
: "${GITHUB_SHA:?missing helper commit}" "${TRIA_R70_PRODUCT_COMMIT:?missing normalized product commit}" "${TRIA_R70_PRODUCT_TREE:?missing product tree}"
printf 'helper=%s\nproduct=%s\nproductTree=%s\n' "$GITHUB_SHA" "$TRIA_R70_PRODUCT_COMMIT" "$TRIA_R70_PRODUCT_TREE" > "$E/expected-source.txt"
printf 'helper=%s\nproduct=%s\nproductTree=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^)" "$(git rev-parse 'HEAD~1^{tree}')" > "$E/source-identity.txt"
git rev-parse 'HEAD^{tree}' > "$E/helper-tree.txt"
capture identity-check cmp "$E/expected-source.txt" "$E/source-identity.txt"
test "$(cat "$E/identity-check.exit")" = 0 && test -z "$(git status --porcelain --untracked-files=no)"
cp "$H/source-and-helper.sha256" "$E/source-pins.sha256"
capture source-check sha256sum -c "$H/source-and-helper.sha256"
test "$(cat "$E/source-check.exit")" = 0
capture synthetic python3 -B "$H/self-test-verifier.py"
test "$(cat "$E/synthetic.exit")" = 0
mkdir "$E/prior"; cp -a "$PRIOR/." "$E/prior/"
capture prior-guard python3 -B "$H/replay-old.py" --prior "$E/prior" --out "$E/prior-replayed.json"
test "$(cat "$E/prior-guard.exit")" = 0
: "${RUNNER_TEMP:?missing runner temp}" "${CARGO_TARGET_DIR:?missing target path}"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1 && test -f "${icds[0]}"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r70-baked-mip-corrected-xdg"; mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/icd-path.txt"
sha256sum "$VK_ICD_FILENAMES" > "$E/icd.sha256"; cp "$VK_ICD_FILENAMES" "$E/icd.json"
rustc +1.101.0 -Vv > "$E/rustc.txt"; cargo +1.101.0 -V > "$E/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture gpu env TRIA_R70_BAKED_RESIDENCY_EVIDENCE="$E/raw" "${P[@]}" --lib gpu::r70_baked_level_zero_residency_tests::r70_baked_level_zero_residency_and_promotion -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$H/verify-r70-baked-residency.py" --phase corrected --log "$E/gpu.log" --exit-code "$(cat "$E/gpu.exit")" --raw "$E/raw" --prior-raw "$E/prior/raw" --prior-receipt "$E/prior/verified.json" --out "$E/verified.json"
capture r69pure "${P[@]}" --lib r69_baked_ -- --nocapture --test-threads=1
capture r69cpu env -u TRIA_R69_EXPECT_OLD_RED TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE="$E/r69-cpu-raw" "${P[@]}" --test r69_gpu_baked_lightmap_desired r69_baked_lightmap_cpu_reference_desired -- --exact --nocapture --test-threads=1
capture r69gpu env -u TRIA_R69_EXPECT_OLD_RED TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE="$E/r69-gpu-raw" "${P[@]}" --test r69_gpu_baked_lightmap_desired r69_gpu_baked_lightmap_desired -- --ignored --exact --nocapture --test-threads=1
capture r69supplement env TRIA_R69_GPU_BAKED_LIGHTMAP_SUPPLEMENT="$E/r69-supplement-raw" "${P[@]}" --test r69_gpu_baked_lightmap_supplement r69_gpu_baked_lightmap_order_and_admission -- --ignored --exact --nocapture --test-threads=1
capture r69legacy env -u TRIA_R69_EXPECT_OLD_RED -u TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE "${P[@]}" --test r69_gpu_baked_lightmap_legacy r69_gpu_baked_lightmap_legacy -- --ignored --exact --nocapture --test-threads=1
capture r69guard python3 -B "$H/verify-retained-r69.py" --root "$E" --out "$E/r69-verified.json"
capture shared env TRIA_R70_SHARED_PHASE=corrected TRIA_R70_SHARED_EVIDENCE="$E/shared-raw" "${P[@]}" --test r70_baked_residency_same_frame r70_baked_shared_arc_same_frame -- --ignored --exact --nocapture --test-threads=1
capture shared-guard python3 -B "$H/verify-r70-baked-shared.py" --phase corrected --log "$E/shared.log" --exit-code "$(cat "$E/shared.exit")" --raw "$E/shared-raw" --out "$E/shared-verified.json"
printf 'R70_BAKED_CORRECTED gpu=%s guard=%s r69pure=%s r69cpu=%s r69gpu=%s r69supplement=%s r69legacy=%s r69guard=%s shared=%s shared-guard=%s\n' "$(cat "$E/gpu.exit")" "$(cat "$E/guard.exit")" "$(cat "$E/r69pure.exit")" "$(cat "$E/r69cpu.exit")" "$(cat "$E/r69gpu.exit")" "$(cat "$E/r69supplement.exit")" "$(cat "$E/r69legacy.exit")" "$(cat "$E/r69guard.exit")" "$(cat "$E/shared.exit")" "$(cat "$E/shared-guard.exit")" | tee "$E/terminal.txt"
for s in gpu guard r69pure r69cpu r69gpu r69supplement r69legacy r69guard shared shared-guard; do test "$(cat "$E/$s.exit")" = 0; done
