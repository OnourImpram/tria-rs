#!/usr/bin/env bash
# Temporary R60 candidate evidence. Retain exact R59/R58 GPU gates first.
set -euo pipefail
E=${1:?fresh evidence directory}
mkdir -p "$E"
E=$(realpath "$E")
bash scripts/run-r59-combined-gpu.sh "$E/r59-retained"
D="$E/r60-custom"; mkdir "$D"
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
  printf 'R60_GPU_COMMAND %s exit=%s\n' "$name" "$rc"
  tail -5 "$D/$name.log" || true
  test "$rc" -eq 0
}
# The corrected gate accepts only actual green, never the old 101.
capture r60-custom env TRIA_R60_CUSTOM_RAW="$D/raw" "${P[@]}" --lib gpu::r59_custom_pipeline_retention_tests::r60_actual_failed_custom_programs_do_not_accumulate -- --ignored --exact --nocapture --test-threads=1
capture r60-custom-guard python3 -B scripts/verify-r60-custom-failed-retention.py --raw "$D/raw" --log "$D/r60-custom.log" --exit-file "$D/r60-custom.exit" --expect green --out "$D/verified.json"
capture r60-old-new-parity python3 -B scripts/verify-r60-old-new-parity.py --old scripts/r60-custom-failed-baseline-verified.json --new "$D/verified.json" --out "$D/parity.json"
printf 'R60_GPU_ALL_CONTROLS_PASS\n' > "$D/terminal.txt"
capture joined python3 -B scripts/verify-r60-combined-gpu.py --root "$E" --out "$E/combined-verified.json"
printf 'R60_COMBINED_GPU_ALL_PASS\n' > "$E/terminal.txt"
