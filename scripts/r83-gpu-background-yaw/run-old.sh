#!/usr/bin/env bash
set -euo pipefail
# Root inserts exact accepted/canonical/source/helper guards before dispatch.
# This isolated slice cannot compile all standalone GPU tests on the old
# source: the new private desired test intentionally references a missing API.
: "${R83_CANONICAL:?exact frozen canonical commit required}"
: "${R83_CANONICAL_TREE:?exact frozen canonical tree required}"
: "${R83_ACCEPTED:?exact accepted main required}"
: "${R83_ACCEPTED_TREE:?exact accepted main tree required}"
test "$(git rev-parse HEAD^)" = "$R83_CANONICAL"
test "$(git rev-parse "$R83_CANONICAL^{tree}")" = "$R83_CANONICAL_TREE"
test "$(git rev-parse "$R83_CANONICAL^")" = "$R83_ACCEPTED"
test "$(git rev-parse "$R83_ACCEPTED^{tree}")" = "$R83_ACCEPTED_TREE"
export RUSTUP_TOOLCHAIN=1.101.0
export WGPU_BACKEND=vulkan LIBGL_ALWAYS_SOFTWARE=1
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print -quit)"
test -f "$icd"
export VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd"
export XDG_RUNTIME_DIR="${RUNNER_TEMP:-/tmp}/r83-yaw-xdg"
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
test -f "$VK_ICD_FILENAMES"
artifact="$(pwd)/dist/r83-gpu-background-yaw-old"
test ! -e "$artifact"
mkdir -p "$artifact/raw"
export TRIA_R83_GPU_YAW_EVIDENCE="$artifact/raw" TRIA_R83_GPU_YAW_EXPECT_OLD_RED=1
rustc --version --verbose > "$artifact/rustc.txt"
cargo --version --verbose > "$artifact/cargo.txt"
sha256sum "$VK_ICD_FILENAMES" > "$artifact/icd.sha256"
dpkg-query -W mesa-vulkan-drivers libvulkan1 vulkan-tools > "$artifact/software-packages.txt"
vulkaninfo --summary > "$artifact/vulkan.txt" 2>&1
printf '%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$R83_CANONICAL" "$R83_CANONICAL_TREE" "$R83_ACCEPTED" "$R83_ACCEPTED_TREE" > "$artifact/source.txt"
sha256sum -c scripts/r83-gpu-background-yaw/source.sha256 | tee "$artifact/source-check.txt"
set +e
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r83_gpu_background_yaw_legacy r83_actual_legacy_background_yaw -- --ignored --exact --nocapture --test-threads=1 > "$artifact/runtime.log" 2>&1
runtime=$?
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib --no-run > "$artifact/compile.log" 2>&1
compile=$?
set -e
printf 'runtime=%s\ncompile=%s\n' "$runtime" "$compile" > "$artifact/status.txt"
cat "$artifact/runtime.log" "$artifact/compile.log"
set +e
python3 scripts/r83-gpu-background-yaw/verify.py --mode old --raw "$artifact/raw" --runtime "$artifact/runtime.log" --exit "$runtime" --compile "$artifact/compile.log" --compile-exit "$compile" --out "$artifact/verified.json" > "$artifact/guard.log" 2>&1
guard=$?
set -e
cat "$artifact/guard.log"
printf "guard=%s\n" "$guard" >> "$artifact/status.txt"
(cd "$artifact" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
exit "$guard"
