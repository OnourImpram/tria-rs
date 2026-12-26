#!/usr/bin/env bash
# R61 corrected native GPU proof on exact source; retain all R58/R59/R60 scopes.
set -euo pipefail
E=${1:?fresh evidence directory}
mkdir -p "$E"
E=$(realpath "$E")
bash scripts/run-r60-combined-gpu.sh "$E/r60-retained"
D="$E/r61-current"; mkdir "$D"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="${RUNNER_TEMP:?}/tria-r58-gpu-xdg"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TARGET_DIR="${RUNNER_TEMP:?}/tria-r58-gpu-target"
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
failures=0
capture() {
  local name=$1; shift
  set +e; "$@" > "$D/$name.log" 2>&1; local rc=$?; set -e
  printf '%s\n' "$rc" > "$D/$name.exit"
  printf 'R61_GPU_COMMAND %s exit=%s\n' "$name" "$rc"
  tail -5 "$D/$name.log" || true
  if ((rc != 0)); then failures=$((failures+1)); fi
}
# Actual corrected skin: same original test and strict guard, no old red allowed.
capture skin-cpu env TRIA_R61_SKIN_RAW="$D/skin-cpu-raw" "${P[@]}" --test r61_reflected_skin_normals cpu_reflected_nonuniform_skin_normals_match_baked_inverse_transpose -- --exact --nocapture --test-threads=1
capture skin-cpu-guard python3 -B scripts/verify-r61-reflected-skin-normals.py --scope cpu --raw "$D/skin-cpu-raw" --log "$D/skin-cpu.log" --exit-file "$D/skin-cpu.exit" --expect green --out "$D/skin-cpu-verified.json"
capture skin-gpu env TRIA_R61_SKIN_RAW="$D/skin-gpu-raw" "${P[@]}" --test r61_reflected_skin_normals gpu_reflected_nonuniform_skin_normals_match_baked_inverse_transpose -- --ignored --exact --nocapture --test-threads=1
capture skin-gpu-guard python3 -B scripts/verify-r61-reflected-skin-normals.py --scope gpu --raw "$D/skin-gpu-raw" --log "$D/skin-gpu.log" --exit-file "$D/skin-gpu.exit" --expect green --out "$D/skin-gpu-verified.json"
capture skin-parity python3 -B scripts/verify-r61-skin-old-new-parity.py --old-cpu scripts/r61-skin-cpu-baseline-verified.json --new-cpu "$D/skin-cpu-verified.json" --old-gpu scripts/r61-skin-gpu-baseline-verified.json --new-gpu "$D/skin-gpu-verified.json" --out "$D/skin-parity.json"
# Retain exact earlier reflected tangent and positive-determinant normal actual tests.
capture r41-skin env TRIA_R41_REQUIRE_SOFTWARE_VULKAN=1 "${P[@]}" --test r41_skin_normal_transform gpu_skinned_nonuniform_normals_match_baked_inverse_transpose -- --ignored --exact --nocapture --test-threads=1
capture r41-skin-guard python3 -B scripts/verify-r41-skin-normal-transform.py gpu "$D/r41-skin.log" "$(cat "$D/r41-skin.exit")" "$D/r41-skin-verified.json"
capture r42-tangent env TRIA_R42_REQUIRE_SOFTWARE_VULKAN=1 "${P[@]}" --test r42_skin_tangent_handedness gpu_reflected_skin_preserves_authored_tangent_handedness -- --ignored --exact --nocapture --test-threads=1
capture r42-tangent-guard python3 -B scripts/verify-r42-skin-tangent-handedness.py gpu "$D/r42-tangent.log" "$(cat "$D/r42-tangent.exit")" "$D/r42-tangent-verified.json"
# Actual off-axis HDR profile uses a separate renderer test and unchanged strict guard.
mkdir "$D/hdr-raw"
capture hdr env TRIA_R61_HDR_SUBVIEW_EVIDENCE="$D/hdr-raw" "${P[@]}" --test r61_hdr_offaxis_gpu r61_gpu_hdr_offaxis_subviews -- --ignored --exact --nocapture --test-threads=1
capture hdr-guard python3 -B scripts/verify-r61-hdr-offaxis-subview.py --backend gpu --phase corrected --log "$D/hdr.log" --exit "$D/hdr.exit" --raw "$D/hdr-raw" --receipt "$D/hdr-verified.json"
capture hdr-parity python3 -B scripts/verify-r61-hdr-retained-corrected.py --baseline scripts/r61-hdr-paired-corrected-raw-map.json --current "$D/hdr-verified.json" --raw "$D/hdr-raw" --receipt "$D/hdr-parity.json"
printf 'R61_GPU_FAILURES %s\n' "$failures" > "$D/terminal.txt"
capture joined python3 -B scripts/verify-r61-combined-gpu.py --root "$E" --out "$E/combined-verified.json"
printf 'R61_COMBINED_GPU_FAILURES %s\n' "$failures" > "$E/terminal.txt"
test "$failures" -eq 0
