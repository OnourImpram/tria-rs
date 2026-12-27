#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_TOOLCHAIN=1.101.0 WGPU_BACKEND=vulkan LIBGL_ALWAYS_SOFTWARE=1
: "${R83_PRODUCT:?}" "${R83_PRODUCT_TREE:?}" "${R83_PREFORMAT:?}" "${R83_PREFORMAT_TREE:?}"
base=db331d60c9483d7e58698197f5a393886e9b0063
base_tree=29486d0027e82ad7bc3ec615d67f7d008941165d
v1=16c5be4bb5ec6ef36ccb8675ccd9a4e5926bec9c
v1tree=f4c2fd6d9562c9ee51864cf72d5561f8472cb006
v2=058af78723d7b598d5ed876f7de982ce379d6c7d
v2tree=564061d55ce91c1477032f71eb716df5b9a01478
test "$(git rev-parse HEAD^)" = "$R83_PRODUCT"
test "$(git rev-parse "$R83_PRODUCT^{tree}")" = "$R83_PRODUCT_TREE"
test "$(git rev-parse "$R83_PRODUCT^")" = "$R83_PREFORMAT"
test "$(git rev-parse "$R83_PREFORMAT^{tree}")" = "$R83_PREFORMAT_TREE"
test "$(git rev-parse "$R83_PREFORMAT^")" = "$v2"
test "$(git rev-parse "$v1^{tree}")" = "$v1tree"
test "$(git rev-parse "$v2^{tree}")" = "$v2tree"
test "$(git rev-parse "$v1^")" = "$base"
test "$(git rev-parse "$v2^")" = "$base"
test "$(git rev-parse "$base^{tree}")" = "$base_tree"
diff -u <(printf '%s\n' packages/tria-web/test/r83-part-layer-mask.test.mjs scripts/r83-studio-authored-roughness/roughness-browser.cjs) <(git diff --name-only "$v1" "$v2")
p=scripts/r83-gpu-background-yaw-corrected
proof="$(pwd)/dist/r83-gpu-background-yaw-corrected"
old="$(pwd)/dist/r83-gpu-background-yaw-old-replay"
test ! -e "$proof"; mkdir -p "$proof/raw" "$proof/r56-raw" "$proof/r57-raw" "$proof/r58-raw" "$proof/r82-raw"
trap 'code=$?; trap - EXIT; printf "%s\n" "$code" > "$proof/runner.exit"; (cd "$proof" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS); exit "$code"' EXIT
printf '%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$R83_PRODUCT" "$R83_PRODUCT_TREE" "$R83_PREFORMAT" "$R83_PREFORMAT_TREE" "$v2" "$v2tree" "$v1" "$v1tree" "$base" "$base_tree" > "$proof/source.txt"
sha256sum -c "$p/source.sha256" | tee "$proof/source-check.txt"
python3 "$p/verify-retained.py" old "$old" "$p/old-members.json" "$proof/old-members-verified.json" | tee "$proof/old-members.log"
python3 "$p/verify.py" --mode old --raw "$old/raw" --runtime "$old/runtime.log" --exit 101 --compile "$old/compile.log" --compile-exit 101 --out "$proof/old-frozen-replayed.json" | tee "$proof/old-frozen-replay.log"
cmp "$old/verified.json" "$proof/old-frozen-replayed.json"
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print -quit)"
test -f "$icd"; export VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd"
export XDG_RUNTIME_DIR="${RUNNER_TEMP:-/tmp}/r83-yaw-corrected-xdg"
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
rustc --version --verbose > "$proof/rustc.txt"; cargo --version --verbose > "$proof/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 vulkan-tools > "$proof/software-packages.txt"
sha256sum "$icd" > "$proof/icd.sha256"; vulkaninfo --summary > "$proof/vulkan.txt" 2>&1
unset TRIA_R83_GPU_YAW_EXPECT_OLD_RED
cargo_gpu=(cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml)
run() {
  local name="$1"; shift
  local code=0
  "$@" > "$proof/$name.log" 2>&1 || code=$?
  printf '%s\n' "$code" > "$proof/$name.exit"
  cat "$proof/$name.log"
}
run shader "${cargo_gpu[@]}" --lib background::tests::r56_background_private_wgsl_validates -- --exact --nocapture
run runtime env TRIA_R83_GPU_YAW_EVIDENCE="$proof/raw" "${cargo_gpu[@]}" --lib gpu::r83_background_yaw_tests::r83_actual_environment_background_yaw -- --ignored --exact --nocapture --test-threads=1
run legacy-background env TRIA_R56_GPU_EVIDENCE="$proof/r56-raw" TRIA_R57_GPU_EVIDENCE="$proof/r57-raw" TRIA_R58_GPU_EVIDENCE="$proof/r58-raw" "${cargo_gpu[@]}" --test r56_environment_background_gpu -- --ignored --nocapture --test-threads=1
run r56-lifecycle "${cargo_gpu[@]}" --lib r56_background -- --ignored --nocapture --test-threads=1
run r57-lifecycle "${cargo_gpu[@]}" --lib gpu::r54_static_bundle_tests::r57_background_exposure_reuses_source_and_independent_graph -- --ignored --exact --nocapture --test-threads=1
run r58-lifecycle "${cargo_gpu[@]}" --lib gpu::r54_static_bundle_tests::r58_background_full4_cache_and_graph_lifecycle -- --ignored --exact --nocapture --test-threads=1
run r82-retained env TRIA_R82_SPLAT_QUAT_PHASE=desired TRIA_R82_SPLAT_QUAT_EVIDENCE="$proof/r82-raw" "${cargo_gpu[@]}" --lib scene::r82_raw_splat_quaternion_tests::r82_actual_raw_splat_xyzw_quaternion -- --ignored --exact --nocapture --test-threads=1
run primary-guard python3 "$p/verify.py" --mode corrected --raw "$proof/raw" --runtime "$proof/runtime.log" --exit "$(cat "$proof/runtime.exit")" --prior-raw "$old/raw" --out "$proof/verified.json"
run retained-guard python3 "$p/verify-retained.py" current "$proof" "$p/r82-pair-current-raw.json" "$proof/retained.json"
for name in shader runtime legacy-background r56-lifecycle r57-lifecycle r58-lifecycle r82-retained primary-guard retained-guard; do
 test "$(cat "$proof/$name.exit")" = 0
done
echo 'R83_CORRECTED_ALL_PASS primary=222 intended=34 retained=188 typed=33 adjacent=502'
