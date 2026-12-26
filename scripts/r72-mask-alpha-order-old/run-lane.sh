#!/usr/bin/env bash
# R72 test-only old varying decoded alpha MASK arithmetic; CPU and GPU actual, one build.
set -euo pipefail
test "$#" -eq 1
ROOT=$(pwd -P)
H=$(realpath scripts/r72-mask-alpha-order-old)
E=$(realpath -m "$1")
test ! -e "$E"
mkdir -p "$E/cpu-raw" "$E/gpu-raw"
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
    printf 'R72_MASK_ORDER_OLD_COMMAND %s exit=%s\n' "$stem" "$rc"
    tail -5 "$E/$stem.log" || true
}
: "${GITHUB_SHA:?missing exact hosted helper SHA}"
: "${TRIA_R72_TEST_SOURCE_COMMIT:?missing exact test-only commit}"
: "${TRIA_R72_TEST_SOURCE_TREE:?missing exact test-only tree}"
: "${TRIA_R72_BASE_COMMIT:?missing exact accepted main}"
: "${TRIA_R72_BASE_TREE:?missing exact accepted tree}"
printf 'helper=%s\ntest=%s\ntestTree=%s\nbase=%s\nbaseTree=%s\n' "$GITHUB_SHA" \
    "$TRIA_R72_TEST_SOURCE_COMMIT" "$TRIA_R72_TEST_SOURCE_TREE" "$TRIA_R72_BASE_COMMIT" "$TRIA_R72_BASE_TREE" > "$E/expected-source.txt"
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
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r72-mask-alpha-order-old-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/icd-path.txt"
sha256sum "$VK_ICD_FILENAMES" > "$E/icd.sha256"
cp "$VK_ICD_FILENAMES" "$E/icd.json"
rustc +1.101.0 -Vv > "$E/rustc.txt"
cargo +1.101.0 -V > "$E/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r72_varying_mask_alpha_order)
capture cpu env TRIA_R72_MASK_ORDER_EVIDENCE="$E/cpu-raw" "${P[@]}" r72_cpu_varying_mask_alpha_order -- --exact --nocapture --test-threads=1
capture cpu-guard python3 -B "$H/verify-r72-mask-alpha-order.py" --scope cpu --phase old --log "$E/cpu.log" --exit-code "$(cat "$E/cpu.exit")" --raw "$E/cpu-raw" --out "$E/cpu-verified.json"
capture gpu env TRIA_R72_MASK_ORDER_EVIDENCE="$E/gpu-raw" "${P[@]}" r72_gpu_varying_mask_alpha_order -- --ignored --exact --nocapture --test-threads=1
capture gpu-guard python3 -B "$H/verify-r72-mask-alpha-order.py" --scope gpu --phase old --log "$E/gpu.log" --exit-code "$(cat "$E/gpu.exit")" --raw "$E/gpu-raw" --out "$E/gpu-verified.json"
printf 'R72_MASK_ORDER_OLD cpu=%s cpuguard=%s gpu=%s gpuguard=%s\n' "$(cat "$E/cpu.exit")" "$(cat "$E/cpu-guard.exit")" "$(cat "$E/gpu.exit")" "$(cat "$E/gpu-guard.exit")" | tee "$E/terminal.txt"
test "$(cat "$E/cpu.exit")" = 0 && test "$(cat "$E/cpu-guard.exit")" = 0 && test "$(cat "$E/gpu.exit")" = 101 && test "$(cat "$E/gpu-guard.exit")" = 0
