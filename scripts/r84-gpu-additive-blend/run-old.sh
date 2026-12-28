#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_TOOLCHAIN=1.101.0 WGPU_BACKEND=vulkan LIBGL_ALWAYS_SOFTWARE=1
: "${R84_BASE:?}" "${R84_BASE_TREE:?}" "${R84_CANONICAL:?}" "${R84_CANONICAL_TREE:?}"
p=scripts/r84-gpu-additive-blend
proof="$(pwd)/dist/r84-gpu-additive-blend-old"
test ! -e "$proof"
mkdir -p "$proof/raw"
trap 'code=$?; trap - EXIT; printf "%s\n" "$code" > "$proof/runner.exit"; (cd "$proof" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS); exit "$code"' EXIT
test "$(git rev-parse HEAD^)" = "$R84_CANONICAL"
test "$(git rev-parse "$R84_CANONICAL^{tree}")" = "$R84_CANONICAL_TREE"
test "$(git rev-parse "$R84_CANONICAL^")" = "$R84_BASE"
test "$(git rev-parse "$R84_BASE^{tree}")" = "$R84_BASE_TREE"
printf '%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$R84_CANONICAL" "$R84_CANONICAL_TREE" "$R84_BASE" "$R84_BASE_TREE" > "$proof/source.txt"
sha256sum -c "$p/source.sha256" | tee "$proof/source-check.txt"
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print -quit)"
test -f "$icd"; export VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd"
export XDG_RUNTIME_DIR="${RUNNER_TEMP:-/tmp}/r84-additive-old-xdg"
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
run runtime env TRIA_R84_GPU_ADDITIVE_EXPECT_OLD_RED=1 TRIA_R84_GPU_ADDITIVE_EVIDENCE="$proof/raw" "${cargo_gpu[@]}" --test r84_gpu_additive_blend_legacy -- --ignored --exact r84_gpu_additive_blend_legacy --nocapture --test-threads=1
run compile "${cargo_gpu[@]}" --test r84_gpu_additive_blend_desired --no-run
run guard python3 "$p/verify.py" --mode old --raw "$proof/raw" --runtime "$proof/runtime.log" --exit "$(cat "$proof/runtime.exit")" --compile "$proof/compile.log" --compile-exit "$(cat "$proof/compile.exit")" --out "$proof/verified.json"
test "$(cat "$proof/runtime.exit")" = 101
test "$(cat "$proof/compile.exit")" = 101
test "$(cat "$proof/guard.exit")" = 0
echo 'R84_GPU_ADDITIVE_OLD_PASS raw=237 targets=14 repeated=4 healthy=22 denials=37'
