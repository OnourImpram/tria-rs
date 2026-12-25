#!/usr/bin/env bash
# Temporary R59 candidate evidence. Retain the complete R58 GPU suite unchanged in a separate evidence subdir.
set -euo pipefail
E=${1:?fresh evidence directory}
mkdir -p "$E"
E=$(realpath "$E")
bash scripts/run-r58-combined-gpu.sh "$E/r58-retained"
D="$E/r59-custom"; mkdir "$D"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="${RUNNER_TEMP:?}/tria-r58-gpu-xdg"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TARGET_DIR="${RUNNER_TEMP:?}/tria-r58-gpu-target"
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture() {
  local name=$1; shift
  set +e; "$@" > "$D/$name.log" 2>&1; local rc=$?; set -e
  printf '%s\n' "$rc" > "$D/$name.exit"
  printf 'R59_GPU_COMMAND %s exit=%s\n' "$name" "$rc"
  tail -5 "$D/$name.log" || true
  test "$rc" -eq 0
}
capture r59-custom env TRIA_R59_CUSTOM_RAW="$D/raw" "${P[@]}" --lib gpu::r59_custom_pipeline_retention_tests::r59_actual_custom_pipeline_inactive_history_is_bounded -- --ignored --exact --nocapture --test-threads=1
capture r59-custom-guard python3 scripts/verify-r59-custom-pipeline-retention.py --raw "$D/raw" --log "$D/r59-custom.log" --exit-file "$D/r59-custom.exit" --expect green --out "$D/verified.json"
# Exact prior custom shader identity and state controls supplied after owner's source map.
capture r23-identity "${P[@]}" --test r23_custom_shader_cache exact_custom_shader_source_identity_survives_hot_reload_and_collision -- --ignored --exact --nocapture --test-threads=1
capture r28-stage "${P[@]}" --test r28_custom_shader_stage custom_shader_comments_and_spaced_vertex_stage_preserve_exact_images -- --ignored --exact --nocapture --test-threads=1
capture four-state "${P[@]}" --lib cache::residency_tests::custom_pipeline_source_is_retained_once_across_state_variants -- --ignored --exact --nocapture --test-threads=1
capture preset-cache "${P[@]}" --test v1_multipass_rtx pass4_all_seven_tria_shader_presets_live_gpu_pipeline_cache -- --ignored --exact --nocapture --test-threads=1
for name in r23-identity r28-stage four-state preset-cache; do
  test "$(grep -Ec '^test result: ok\. 1 passed; 0 failed;' "$D/$name.log")" -eq 1
done
printf 'R59_GPU_ALL_CONTROLS_PASS\n' > "$D/terminal.txt"
