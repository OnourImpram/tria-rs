#!/usr/bin/env bash
# One isolated native GPU target; actual retained scopes then R64 and R65.
# Always collect the new actual evidence even if a retained anchor fails.
set -euo pipefail
E=$(realpath -m "${1:?fresh evidence directory}")
mkdir -p "$E"
H=$(realpath scripts/r65-gpu-helper)
set +e
bash scripts/run-r63-combined-gpu.sh "$E/r63-retained"
prior=$?
set -e
printf '%s\n' "$prior" > "$E/r63-wrapper.status"

mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="${RUNNER_TEMP:?}/r65-native-gpu-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TARGET_DIR="$RUNNER_TEMP/tria-r58-gpu-target"
# R58 fetched exact locked native dependencies once. Reuse same target and
# offline registry, no second build profile or timing in this correctness job.
set +e
bash "$H/run-r65-r64-retained.sh" "$E/r64-retained" "$H"
ssao=$?
bash "$H/run-r65-cluster-corrected.sh" "$E/r65-current" "$H"
cluster=$?
# Independent exact accepted current map diagnostic, not a waiver of any
# prior historical guard. If prior wrapper failed, report separate status.
python3 -B "$H/verify-r65-retained-current-raw.py" --scope r63-diagnostic --anchor "$H/r63-accepted-current-raw-maps.json" --root "$E/r63-retained" --receipt "$E/r63-accepted-current-diagnostic.json" > "$E/r63-accepted-current-diagnostic.log" 2>&1
diag=$?
set -e
printf '%s\n' "$ssao" > "$E/r64-wrapper.status"
printf '%s\n' "$cluster" > "$E/r65-wrapper.status"
printf '%s\n' "$diag" > "$E/r63-accepted-current-diagnostic.status"
printf 'R65_COMBINED_GPU prior=%s r64=%s r65=%s accepted_prior_diagnostic=%s\n' "$prior" "$ssao" "$cluster" "$diag" | tee "$E/terminal.txt"
# Historical wrapper statuses retain their original meaning. A current
# exact prior-map diagnostic alone does not turn a failed prior gate green.
test "$prior" -eq 0 && test "$ssao" -eq 0 && test "$cluster" -eq 0
