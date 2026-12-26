#!/usr/bin/env bash
# Temporary R58 native GPU-only proof on the exact checked-out candidate. No source writes.
set -euo pipefail
E=${1:?fresh evidence directory}
mkdir -p "$E"
E=$(realpath "$E")
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="${RUNNER_TEMP:?}/tria-r58-gpu-xdg"
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/vulkan-icd-path.txt"
sha256sum "$VK_ICD_FILENAMES" > "$E/vulkan-icd.sha256"
cat "$VK_ICD_FILENAMES" > "$E/vulkan-icd.json"
rustc +1.101.0 -Vv > "$E/rustc.txt"
cargo +1.101.0 -V > "$E/cargo.txt"
uname -a > "$E/kernel.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TARGET_DIR="${RUNNER_TEMP:?}/tria-r58-gpu-target"
G=crates/tria-wgpu/Cargo.toml
# Fetch the exact lockfile once, then no later Cargo network use.
set +e
cargo +1.101.0 fetch --locked --manifest-path "$G" --target x86_64-unknown-linux-gnu > "$E/fetch.log" 2>&1
rc=$?
set -e
printf '%s\n' "$rc" > "$E/fetch.exit"; test "$rc" -eq 0
P=(cargo +1.101.0 test --locked --offline --manifest-path "$G")
failures=0
capture() {
    local name=$1; shift
    set +e
    "$@" > "$E/$name.log" 2>&1
    local rc=$?
    set -e
    printf '%s\n' "$rc" > "$E/$name.exit"
    if ((rc != 0)); then failures=$((failures+1)); fi
    printf 'R58_GPU_COMMAND %s exit=%s\n' "$name" "$rc"
    tail -5 "$E/$name.log" || true
}
# Existing regular library and actual Naga/ES300 tests are not in the root workspace's native job.
capture gpu-fmt cargo +1.101.0 fmt --manifest-path "$G" -- --check
capture gpu-clippy cargo +1.101.0 clippy --locked --offline --manifest-path "$G" --all-targets -- -D warnings
capture regular-gpu "${P[@]}" --lib --tests -- --test-threads=1
# Native actual scopes separate by selector because primary strict decoders require one selected test and an exact log inventory.
for d in r55 r56 r57 r58-hdr r58-ssr hiz; do test ! -e "$E/$d-raw"; done
capture r55 env TRIA_R55_GLASS_EVIDENCE="$E/r55-raw" "${P[@]}" --test r55_screen_refraction_gpu -- --ignored --nocapture --test-threads=1
capture r56 env TRIA_R56_GPU_EVIDENCE="$E/r56-raw" "${P[@]}" --test r56_environment_background_gpu r56_gpu_ -- --ignored --nocapture --test-threads=1
capture r57 env TRIA_R57_GPU_EVIDENCE="$E/r57-raw" "${P[@]}" --test r56_environment_background_gpu r57_gpu_ -- --ignored --nocapture --test-threads=1
capture r58-hdr env TRIA_R58_GPU_EVIDENCE="$E/r58-hdr-raw" "${P[@]}" --test r56_environment_background_gpu r58_gpu_full4_independent_hdr_background -- --ignored --exact --nocapture --test-threads=1
capture r58-hdr-guard python3 -B scripts/verify-r58-full4-native-v2.py --log "$E/r58-hdr.log" --raw "$E/r58-hdr-raw" --exit-code "$(cat "$E/r58-hdr.exit")" --expect green --out "$E/r58-hdr-verified.json"
capture r58-hdr-fallback "${P[@]}" --test r56_environment_background_gpu r58_gpu_full4_retains_profile_fallbacks -- --ignored --exact --nocapture --test-threads=1
capture r58-ssr env TRIA_R58_ORTHO_SSR_RAW="$E/r58-ssr-raw" "${P[@]}" --test r58_orthographic_ssr actual_orthographic_ssr_parallel_camera_invariance -- --ignored --exact --nocapture --test-threads=1
capture r58-ssr-guard python3 -B scripts/verify-r58-orthographic-ssr.py --raw "$E/r58-ssr-raw" --log "$E/r58-ssr.log" --exit-file "$E/r58-ssr.exit" --expect green --out "$E/r58-ssr-verified.json"
capture private-r55 "${P[@]}" --lib r55_screen_refraction -- --ignored --nocapture --test-threads=1
capture private-r56 "${P[@]}" --lib r56_background -- --ignored --nocapture --test-threads=1
capture private-r57 "${P[@]}" --lib gpu::r54_static_bundle_tests::r57_background_exposure_reuses_source_and_independent_graph -- --ignored --exact --nocapture --test-threads=1
capture private-r58 "${P[@]}" --lib gpu::r54_static_bundle_tests::r58_background_full4_cache_and_graph_lifecycle -- --ignored --exact --nocapture --test-threads=1
capture hiz env TRIA_R42_HIZ_EVIDENCE_DIR="$E/hiz-raw" "${P[@]}" --lib gpu::r42_hiz_tests::actual_product_hiz_normalized_conservative_mips -- --ignored --exact --nocapture --test-threads=1
capture hiz-guard python3 -B scripts/verify-r42-hiz-native.py "$E/hiz-raw" "$E/hiz.log" "$E/hiz.exit" "$E/hiz-verified.json"
capture temporal "${P[@]}" --lib gpu::post_residency_tests::temporal_owner_mask_preserves_history_on_portable_rejection -- --ignored --exact --nocapture --test-threads=1
capture wave-b3 "${P[@]}" --test readback tier0_wave_b3_taa_hiz_ssr_and_volumetric_froxel_fog_on_moving_sequence -- --ignored --exact --nocapture --test-threads=1
capture joined python3 -B scripts/verify-r58-combined-gpu.py --root "$E" --out "$E/combined-verified.json"
printf 'R58_GPU_FAILURES %s\n' "$failures" > "$E/terminal.txt"
cat "$E/terminal.txt"
test "$failures" -eq 0
