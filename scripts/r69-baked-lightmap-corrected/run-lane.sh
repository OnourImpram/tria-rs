#!/usr/bin/env bash
# One corrected actual native scope, with the already-admitted old archive.
set -euo pipefail
test "$#" -eq 3
ROOT=$(pwd -P)
E=$(realpath -m "$1")
PRIOR=$(realpath "$2")
OLD=$(realpath "$3")
H=$(realpath scripts/r69-baked-lightmap-corrected)
test ! -e "$E"
test -d "$PRIOR" && test -d "$OLD"
mkdir -p "$E/cpu-raw" "$E/gpu-raw" "$E/supplement-raw"
finish() {
    local status=$?
    trap - EXIT
    set +e
    python3 -B "$H/verify-corrected-manifest.py" --root "$E" --source "$ROOT" \
        --old-source "$OLD" --pins "$H/source-and-helper.sha256" --out "$E/scope-manifest.json"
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
    printf 'R69_BAKED_CORRECTED_COMMAND %s exit=%s\n' "$stem" "$rc"
    tail -5 "$E/$stem.log" || true
}
: "${GITHUB_SHA:?missing exact hosted helper SHA}"
: "${TRIA_R69_PRODUCT_COMMIT:?missing exact normalized product commit}"
: "${TRIA_R69_PRODUCT_TREE:?missing exact normalized product tree}"
printf 'helper=%s\nproduct=%s\nproductTree=%s\n' "$GITHUB_SHA" \
    "$TRIA_R69_PRODUCT_COMMIT" "$TRIA_R69_PRODUCT_TREE" > "$E/expected-source.txt"
printf 'helper=%s\nproduct=%s\nproductTree=%s\n' "$(git rev-parse HEAD)" \
    "$(git rev-parse HEAD^)" "$(git rev-parse 'HEAD~1^{tree}')" > "$E/source-identity.txt"
git rev-parse 'HEAD^{tree}' > "$E/helper-tree.txt"
capture identity-check cmp "$E/expected-source.txt" "$E/source-identity.txt"
test "$(cat "$E/identity-check.exit")" = 0
test -z "$(git status --porcelain --untracked-files=no)"
cp "$H/source-and-helper.sha256" "$E/source-pins.sha256"
capture source-check sha256sum -c "$H/source-and-helper.sha256"
test "$(cat "$E/source-check.exit")" = 0
capture synthetic python3 -B "$H/self-test-verifier.py"
test "$(cat "$E/synthetic.exit")" = 0
mkdir "$E/prior"
cp -a "$PRIOR/." "$E/prior/"
capture prior-guard python3 -B "$H/replay-old.py" --prior "$E/prior" --old-source "$OLD" --out "$E/prior-replayed.json"
test "$(cat "$E/prior-guard.exit")" = 0
: "${RUNNER_TEMP:?missing hosted runner temp}"
: "${CARGO_TARGET_DIR:?missing isolated target directory}"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1 && test -f "${icds[0]}"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r69-baked-lightmap-corrected-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/icd-path.txt"
sha256sum "$VK_ICD_FILENAMES" > "$E/icd.sha256"
cp "$VK_ICD_FILENAMES" "$E/icd.json"
rustc +1.101.0 -Vv > "$E/rustc.txt"
cargo +1.101.0 -V > "$E/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture pure "${P[@]}" --lib r69_baked_ -- --nocapture --test-threads=1
capture cpu env -u TRIA_R69_EXPECT_OLD_RED TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE="$E/cpu-raw" \
    "${P[@]}" --test r69_gpu_baked_lightmap_desired r69_baked_lightmap_cpu_reference_desired -- --exact --nocapture --test-threads=1
capture gpu env -u TRIA_R69_EXPECT_OLD_RED TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE="$E/gpu-raw" \
    "${P[@]}" --test r69_gpu_baked_lightmap_desired r69_gpu_baked_lightmap_desired -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$H/verify-r69-gpu-baked-lightmap.py" --phase corrected \
    --cpu-exit "$(cat "$E/cpu.exit")" --gpu-exit "$(cat "$E/gpu.exit")" \
    --cpu-log "$E/cpu.log" --gpu-log "$E/gpu.log" --cpu-raw "$E/cpu-raw" --gpu-raw "$E/gpu-raw" \
    --prior-cpu-raw "$E/prior/cpu-raw" --prior-gpu-raw "$E/prior/gpu-raw" \
    --prior-receipt "$E/prior/verified.json" --out "$E/verified.json"
capture supplement env TRIA_R69_GPU_BAKED_LIGHTMAP_SUPPLEMENT="$E/supplement-raw" \
    "${P[@]}" --test r69_gpu_baked_lightmap_supplement r69_gpu_baked_lightmap_order_and_admission -- --ignored --exact --nocapture --test-threads=1
capture supplement-guard python3 -B "$H/verify-r69-baked-supplement.py" --log "$E/supplement.log" \
    --exit-code "$(cat "$E/supplement.exit")" --raw "$E/supplement-raw" --out "$E/supplement-verified.json"
# No duplicate legacy raw output: the current desired fixture already captures
# all ordinary/reference buffers. Retain the explicit old API selector too.
capture legacy env -u TRIA_R69_EXPECT_OLD_RED -u TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE \
    "${P[@]}" --test r69_gpu_baked_lightmap_legacy r69_gpu_baked_lightmap_legacy -- --ignored --exact --nocapture --test-threads=1
printf 'R69_BAKED_CORRECTED pure=%s cpu=%s gpu=%s guard=%s supplement=%s supplement-guard=%s legacy=%s\n' \
    "$(cat "$E/pure.exit")" "$(cat "$E/cpu.exit")" "$(cat "$E/gpu.exit")" "$(cat "$E/guard.exit")" \
    "$(cat "$E/supplement.exit")" "$(cat "$E/supplement-guard.exit")" "$(cat "$E/legacy.exit")" | tee "$E/terminal.txt"
for stem in pure cpu gpu guard supplement supplement-guard legacy; do test "$(cat "$E/$stem.exit")" = 0; done
