#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_TOOLCHAIN=1.101.0 WGPU_BACKEND=vulkan LIBGL_ALWAYS_SOFTWARE=1
: "${R84_BASE:?}" "${R84_BASE_TREE:?}" "${R84_CANONICAL:?}" "${R84_CANONICAL_TREE:?}"
: "${R84_PREFORMAT:?}" "${R84_PREFORMAT_TREE:?}" "${R84_PRODUCT:?}" "${R84_PRODUCT_TREE:?}"
p=scripts/r84-gpu-additive-blend-corrected
proof="$(pwd)/dist/r84-gpu-additive-blend-corrected"
prior="${RUNNER_TEMP:?}/r84-gpu-additive-old"
test ! -e "$proof"
mkdir -p "$proof"/{raw,legacy,r70,r78,r83}
trap 'code=$?; trap - EXIT; printf "%s\n" "$code" > "$proof/runner.exit"; (cd "$proof" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS); exit "$code"' EXIT
test "$(git rev-parse HEAD^)" = "$R84_PRODUCT"
test "$(git rev-parse "$R84_PRODUCT^{tree}")" = "$R84_PRODUCT_TREE"
test "$(git rev-parse "$R84_PRODUCT^")" = "$R84_PREFORMAT"
test "$(git rev-parse "$R84_PREFORMAT^{tree}")" = "$R84_PREFORMAT_TREE"
test "$(git rev-parse "$R84_PREFORMAT^")" = "$R84_CANONICAL"
test "$(git rev-parse "$R84_CANONICAL^{tree}")" = "$R84_CANONICAL_TREE"
test "$(git rev-parse "$R84_CANONICAL^")" = "$R84_BASE"
test "$(git rev-parse "$R84_BASE^{tree}")" = "$R84_BASE_TREE"
printf '%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$R84_PRODUCT" "$R84_PRODUCT_TREE" "$R84_PREFORMAT" "$R84_PREFORMAT_TREE" "$R84_CANONICAL" "$R84_CANONICAL_TREE" "$R84_BASE" "$R84_BASE_TREE" > "$proof/source.txt"
sha256sum -c "$p/source.sha256" | tee "$proof/source-check.txt"
# Exact old provider artifact, previously independently audited. Pin the
# immutable manifest, then every listed byte and exact file inventory.
test -d "$prior"
printf '%s  %s\n' 'ee14ec44d47c8cba82493ce86d797728a6120a86fbf15dc6bfe7e5463552b15b' "$prior/SHA256SUMS" | sha256sum -c -
(cd "$prior" && sha256sum -c SHA256SUMS) | tee "$proof/prior-check.txt"
test "$(find "$prior" -type f | wc -l)" = 253
test "$(find "$prior" -type l | wc -l)" = 0
printf '%s  %s\n' '3850f17a7eced7e77d8033bf1b8c3c253a4c4629ec89c7dc650d6ab8c455b2a6' "$prior/verified.json" | sha256sum -c -
printf '%s\n' '52246424708' '161567438136' '18030436293' '9e1e1ec8fa4fd7c903a8ebcc859080806c3d24617875e41e8652b09c7e4a6938' > "$proof/prior-source.txt"
cp "$prior/SHA256SUMS" "$proof/prior-SHA256SUMS"
cp "$prior/verified.json" "$proof/prior-verified.json"
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print -quit)"
test -f "$icd"; export VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd"
export XDG_RUNTIME_DIR="${RUNNER_TEMP}/r84-additive-corrected-xdg"
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
rustc --version --verbose > "$proof/rustc.txt"
cargo --version --verbose > "$proof/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 vulkan-tools > "$proof/software-packages.txt"
sha256sum "$icd" > "$proof/icd.sha256"
vulkaninfo --summary > "$proof/vulkan.txt" 2>&1
cargo_gpu=(cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml)
run() {
  local name="$1"; shift
  local code=0
  "$@" > "$proof/$name.log" 2>&1 || code=$?
  printf '%s\n' "$code" > "$proof/$name.exit"
  cat "$proof/$name.log"
}
run runtime env TRIA_R84_GPU_ADDITIVE_EVIDENCE="$proof/raw" "${cargo_gpu[@]}" --test r84_gpu_additive_blend_desired -- --ignored --exact r84_gpu_additive_blend_desired --nocapture --test-threads=1
# The retained legacy test must succeed under its ordinary (non-red) mode,
# retaining all independent old controls in this same actual environment.
run legacy env -u TRIA_R84_GPU_ADDITIVE_EXPECT_OLD_RED TRIA_R84_GPU_ADDITIVE_EVIDENCE="$proof/legacy" "${cargo_gpu[@]}" --test r84_gpu_additive_blend_legacy -- --ignored --exact r84_gpu_additive_blend_legacy --nocapture --test-threads=1
run r70 env TRIA_R70_TRANSPARENCY_RAW_DIR="$proof/r70" "${cargo_gpu[@]}" --test r70_perspective_transparency_desired -- --ignored --exact r70_requested_perspective_transparency_gpu --nocapture --test-threads=1
run r78 env TRIA_R78_GPU_DEPTH_EVIDENCE="$proof/r78" "${cargo_gpu[@]}" --test r78_gpu_depth_only_desired -- --ignored --exact r78_gpu_depth_only_desired --nocapture --test-threads=1
run r83 env TRIA_R83_GPU_YAW_EVIDENCE="$proof/r83" "${cargo_gpu[@]}" --lib gpu::r83_background_yaw_tests::r83_actual_environment_background_yaw -- --ignored --exact --nocapture --test-threads=1
run guard python3 "$p/verify.py" --mode corrected --raw "$proof/raw" --runtime "$proof/runtime.log" --exit "$(cat "$proof/runtime.exit")" --prior-raw "$prior/raw" --out "$proof/verified.json"
run retained python3 "$p/verify-retained.py" --proof "$proof" --prior "$prior"
for lane in runtime legacy r70 r78 r83 guard retained; do test "$(cat "$proof/$lane.exit")" = 0; done
echo 'R84_GPU_ADDITIVE_CORRECTED_PASS raw=237 changed=18 retained=219 typed=37 legacy=237 adjacent=1005'
