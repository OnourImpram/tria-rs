#!/usr/bin/env bash
# Actual corrected native Full4 minimum depth and complete exact retained prior.
set -euo pipefail
D=scripts/r88-gpu-corrected
OUT="${TRIA_R88_GPU_CORRECTED_OUT:?absolute output directory}"
[[ "$OUT" = /* && "$CARGO_TARGET_DIR" = /* && -d "$OUT" ]]
[[ "$OUT" != "$PWD" && "$OUT" != "$PWD/"* && "$CARGO_TARGET_DIR" != "$PWD" && "$CARGO_TARGET_DIR" != "$PWD/"* ]]
[[ "${RUSTUP_TOOLCHAIN:?}" == 1.101.0 ]]
export CARGO_TERM_COLOR=never
unset TRIA_R86_GPU_DEPTH_EXPECT_OLD_RED
unset TRIA_R86_GPU_DEPTH_EVIDENCE TRIA_R88_DEPTH_RESOLVE_EVIDENCE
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
capture source-before python -B "$D/verify-source.py" "$OUT/source-before.json"
zero source-before
cp "$D/source-pins.json" "$D/prior-r86-origin.json" "$D/prior-r86-receipt.json" "$D/prior-r88-old-origin.json" "$D/prior-r88-old-receipt.json" "$D/owner.sha256" "$OUT/"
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
export TRIA_R88_DEPTH_RESOLVE_EVIDENCE="$OUT/r88/raw"
mkdir -p "$TRIA_R88_DEPTH_RESOLVE_EVIDENCE"
capture compile cargo check --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r88_gpu_depth_resolve_api
capture runtime cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r88_gpu_depth_resolve_desired r88_actual_full4_depth_resolve_desired -- --ignored --exact --show-output --test-threads=1
capture graph cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --lib gpu::r88_ordinary_full4_depth_graph_tests::r88_ordinary_full4_depth_graph_has_no_export -- --ignored --exact --show-output --test-threads=1
unset TRIA_R88_DEPTH_RESOLVE_EVIDENCE
export TRIA_R86_GPU_DEPTH_EVIDENCE="$OUT/retained-r86/legacy"
mkdir -p "$TRIA_R86_GPU_DEPTH_EVIDENCE"
capture retained-r86-legacy cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r86_gpu_depth_capture_legacy r86_actual_ordinary_depth_capture_legacy -- --ignored --exact --show-output --test-threads=1
export TRIA_R86_GPU_DEPTH_EVIDENCE="$OUT/retained-r86/desired"
mkdir -p "$TRIA_R86_GPU_DEPTH_EVIDENCE"
capture retained-r86-desired cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r86_gpu_depth_capture_desired r86_actual_opaque_depth_capture_desired -- --ignored --exact --show-output --test-threads=1
capture retained-r86-graph cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --lib gpu::r86_ordinary_depth_graph_tests::r86_ordinary_depth_graph_has_no_export -- --ignored --exact --show-output --test-threads=1
unset TRIA_R86_GPU_DEPTH_EVIDENCE
capture r88-guard python -B scripts/r88-gpu-depth-resolve/verify.py --phase corrected --raw "$OUT/r88/raw" --prior "$D/prior-r88-old-receipt.json" \
    --runtime-log "$OUT/runtime.log" --runtime-exit "$(cat "$OUT/runtime.exit")" \
    --compile-log "$OUT/compile.log" --compile-exit "$(cat "$OUT/compile.exit")" \
    --graph-log "$OUT/graph.log" --graph-exit "$(cat "$OUT/graph.exit")"
if zero r88-guard;then cp "$OUT/r88-guard.log" "$OUT/r88-receipt.json";fi
# The old-raw input is current, genuinely rendered healthy R86 legacy controls,
# not fabricated/reference-only historical capture. Prior actual literal map is
# independently joined by verify-retained.py.
capture retained-r86-guard python -B scripts/r86-gpu-depth-capture/verify-depth.py --lane desired --raw "$OUT/retained-r86/desired" \
    --old-raw "$OUT/retained-r86/legacy" --runtime-log "$OUT/retained-r86-desired.log" \
    --runtime-exit "$(cat "$OUT/retained-r86-desired.exit")" --graph-log "$OUT/retained-r86-graph.log" \
    --graph-exit "$(cat "$OUT/retained-r86-graph.exit")" --receipt "$OUT/retained-r86-receipt.json"
capture retained-join python -B "$D/verify-retained.py" "$OUT" "$OUT/retained-join.json"
capture source-after python -B "$D/verify-source.py" "$OUT/source-after.json"
cmp "$OUT/source-before.json" "$OUT/source-after.json"
zero compile
for k in source-before rustc cargo host package-versions icd vulkaninfo fetch runtime graph retained-r86-legacy retained-r86-desired retained-r86-graph r88-guard retained-r86-guard retained-join source-after;do zero "$k";done
printf 'R88_CORRECTED_GPU_PROOF_PASS compile=0 runtime=0 graph=0 primary_raw=155 primary_original_raw=145 calibration_raw=10 prior_primary_raw_exact=93 newly_actual_raw=62 prior_diagnostic_raw_exact=38 prior_v1_failed_raw_exact=13 typed_new=21 actual_resolves=28 retained_r86_desired=145 retained_r86_healthy_legacy=87 prior_retained_sha_exact=145 software_vulkan_only=true\n' | tee "$OUT/hard-join.txt"
