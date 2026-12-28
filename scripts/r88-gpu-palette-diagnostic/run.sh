#!/usr/bin/env bash
# Observation only; no original old gate, new depth route, or retained rerun.
set -euo pipefail
D=scripts/r88-gpu-palette-diagnostic
OUT="${TRIA_R88_GPU_PALETTE_OUT:?absolute evidence path}"
[[ "$OUT" = /* && "$CARGO_TARGET_DIR" = /* && -d "$OUT" ]]
[[ "$OUT" != "$PWD" && "$OUT" != "$PWD/"* && "$CARGO_TARGET_DIR" != "$PWD" && "$CARGO_TARGET_DIR" != "$PWD/"* ]]
[[ "${RUSTUP_TOOLCHAIN:?}" == 1.101.0 ]]
export CARGO_TERM_COLOR=never
unset TRIA_R86_GPU_DEPTH_EXPECT_OLD_RED TRIA_R86_GPU_DEPTH_EVIDENCE TRIA_R88_DEPTH_RESOLVE_EVIDENCE
capture() {
  local name="$1";shift
  local -a codes
  [[ ! -e "$OUT/$name.log" && ! -e "$OUT/$name.exit" && ! -e "$OUT/$name-tee.exit" ]]
  set +e
  "$@" 2>&1 | tee "$OUT/$name.log"
  codes=("${PIPESTATUS[@]}")
  set -e
  printf '%s\n' "${codes[0]}" > "$OUT/$name.exit"
  printf '%s\n' "${codes[1]}" > "$OUT/$name-tee.exit"
}
zero() { [[ "$(cat "$OUT/$1.exit")" == 0 && "$(cat "$OUT/$1-tee.exit")" == 0 ]]; }
capture rustc rustc -Vv
capture cargo cargo -V
capture host uname -a
capture package-versions dpkg-query -W mesa-vulkan-drivers libvulkan1 vulkan-tools
for k in rustc cargo host package-versions;do zero "$k";done
grep -Fq 'rustc 1.101.0' "$OUT/rustc.log"
grep -Fq 'cargo 1.101.0' "$OUT/cargo.log"
capture icd python -B "$D/select-icd.py" "$OUT/icd.json"
zero icd
ICD="$(cat "$OUT/icd.log")"
[[ -f "$ICD" ]]
export VK_ICD_FILENAMES="$ICD" VK_DRIVER_FILES="$ICD" WGPU_BACKEND=vulkan
export XDG_RUNTIME_DIR="${CARGO_TARGET_DIR}-xdg-runtime"
mkdir -m 700 "$XDG_RUNTIME_DIR"
printf 'VK_ICD_FILENAMES=%s\nVK_DRIVER_FILES=%s\nWGPU_BACKEND=%s\n' "$VK_ICD_FILENAMES" "$VK_DRIVER_FILES" "$WGPU_BACKEND" > "$OUT/vulkan-env.txt"
capture vulkaninfo vulkaninfo --summary
zero vulkaninfo
grep -iq llvmpipe "$OUT/vulkaninfo.log"
capture fetch cargo fetch --locked --manifest-path crates/tria-wgpu/Cargo.toml
zero fetch
export TRIA_R88_DEPTH_RESOLVE_EVIDENCE="$OUT/raw"
mkdir "$TRIA_R88_DEPTH_RESOLVE_EVIDENCE"
capture runtime cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r88_gpu_depth_resolve_legacy r88_palette_observe_only -- --ignored --exact --show-output --test-threads=1
unset TRIA_R88_DEPTH_RESOLVE_EVIDENCE
capture diagnostic-guard python -B "$D/verify-observation.py" --raw "$OUT/raw" --runtime-log "$OUT/runtime.log" --runtime-exit "$(cat "$OUT/runtime.exit")"
if zero diagnostic-guard;then cp "$OUT/diagnostic-guard.log" "$OUT/diagnostic-receipt.json";fi
capture source-after python -B "$D/verify-source.py" "$OUT/source-after.json"
zero source-after
cmp "$OUT/source-before.json" "$OUT/source-after.json"
zero runtime
zero diagnostic-guard
printf 'R88_PALETTE_DIAGNOSTIC_ONLY_PASS actual_runtime=0 raw=38 prior_anchors=8 no_new_depth=true old_admission=false software_vulkan_only=true\n' > "$OUT/hard-join.txt"
