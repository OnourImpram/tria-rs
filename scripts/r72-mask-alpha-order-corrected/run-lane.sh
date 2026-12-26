#!/usr/bin/env bash
# Corrected actual R72 with exact original old replay and existing retained alpha/Naga controls.
set -euo pipefail
test "$#" -eq 2
ROOT=$(pwd -P)
H=$(realpath scripts/r72-mask-alpha-order-corrected)
E=$(realpath -m "$1")
PRIOR=$(realpath "$2")
test ! -e "$E" && test -d "$PRIOR"
mkdir -p "$E/cpu-raw" "$E/gpu-raw"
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
    printf 'R72_MASK_ORDER_CORRECTED_COMMAND %s exit=%s\n' "$stem" "$rc"
    tail -5 "$E/$stem.log" || true
}
: "${GITHUB_SHA:?missing helper commit}" "${TRIA_R72_PRODUCT_COMMIT:?missing normalized product}" "${TRIA_R72_PRODUCT_TREE:?missing normalized tree}"
printf 'helper=%s\nproduct=%s\nproductTree=%s\n' "$GITHUB_SHA" "$TRIA_R72_PRODUCT_COMMIT" "$TRIA_R72_PRODUCT_TREE" > "$E/expected-source.txt"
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
capture prior-guard python3 -B "$H/replay-r72-old.py" --prior "$E/prior" --out "$E/prior-replayed.json"
test "$(cat "$E/prior-guard.exit")" = 0
: "${RUNNER_TEMP:?missing actual runner temp}" "${CARGO_TARGET_DIR:?missing target path}"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1 && test -f "${icds[0]}"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r72-mask-alpha-order-corrected-xdg"; mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/icd-path.txt"
sha256sum "$VK_ICD_FILENAMES" > "$E/icd.sha256"
cp "$VK_ICD_FILENAMES" "$E/icd.json"
rustc +1.101.0 -Vv > "$E/rustc.txt"; cargo +1.101.0 -V > "$E/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture cpu env TRIA_R72_MASK_ORDER_EVIDENCE="$E/cpu-raw" "${P[@]}" --test r72_varying_mask_alpha_order r72_cpu_varying_mask_alpha_order -- --exact --nocapture --test-threads=1
capture cpu-guard python3 -B "$H/verify-r72-mask-alpha-order.py" --scope cpu --phase corrected --log "$E/cpu.log" --exit-code "$(cat "$E/cpu.exit")" --raw "$E/cpu-raw" --prior-raw "$E/prior/cpu-raw" --prior-receipt "$E/prior/cpu-verified.json" --out "$E/cpu-verified.json"
capture gpu env TRIA_R72_MASK_ORDER_EVIDENCE="$E/gpu-raw" "${P[@]}" --test r72_varying_mask_alpha_order r72_gpu_varying_mask_alpha_order -- --ignored --exact --nocapture --test-threads=1
capture gpu-guard python3 -B "$H/verify-r72-mask-alpha-order.py" --scope gpu --phase corrected --log "$E/gpu.log" --exit-code "$(cat "$E/gpu.exit")" --raw "$E/gpu-raw" --prior-raw "$E/prior/gpu-raw" --prior-receipt "$E/prior/gpu-verified.json" --out "$E/gpu-verified.json"
capture r19 "${P[@]}" --test r19_exact_alpha_gpu -- --ignored --nocapture --test-threads=1
capture lib "${P[@]}" --lib -- --nocapture --test-threads=1
capture wave0 "${P[@]}" --test wave0_webgl2_spike -- --nocapture --test-threads=1
capture retained-guard python3 -B "$H/verify-retained.py" --root "$E" --source "$ROOT" --out "$E/retained-verified.json"
printf 'R72_MASK_ORDER_CORRECTED cpu=%s cpuguard=%s gpu=%s gpuguard=%s r19=%s lib=%s wave0=%s retainedguard=%s\n' "$(cat "$E/cpu.exit")" "$(cat "$E/cpu-guard.exit")" "$(cat "$E/gpu.exit")" "$(cat "$E/gpu-guard.exit")" "$(cat "$E/r19.exit")" "$(cat "$E/lib.exit")" "$(cat "$E/wave0.exit")" "$(cat "$E/retained-guard.exit")" | tee "$E/terminal.txt"
for stem in cpu cpu-guard gpu gpu-guard r19 lib wave0 retained-guard; do test "$(cat "$E/$stem.exit")" = 0;done
