#!/usr/bin/env bash
# Helper-only cumulative native GPU correctness. Single target/registry fetch.
# Every new lane runs even after an earlier required guard fails; preserve logs.
set -euo pipefail
E=$(realpath -m "${1:?fresh evidence directory}")
mkdir -p "$E"
H=$(realpath scripts/r66-gpu-helper)
OLD=$(realpath scripts/r65-gpu-helper)
test ! -e "$E/r63-retained" && test ! -e "$E/r64-retained" && test ! -e "$E/r65-retained" && test ! -e "$E/r66-current"
# Workflow separately verifies exact helper parent/product tree.
set +e
sha256sum -c "$H/source-and-helper.sha256" > "$E/source-check.log" 2>&1
src=$?
set -e
printf '%s\n' "$src" > "$E/source-check.status"
test "$src" -eq 0
set +e
bash scripts/run-r63-combined-gpu.sh "$E/r63-retained"
prior=$?
set -e
printf '%s\n' "$prior" > "$E/r63-wrapper.status"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="${RUNNER_TEMP:?}/r66-native-gpu-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TARGET_DIR="$RUNNER_TEMP/tria-r58-gpu-target"
set +e
bash "$H/run-r66-r64-retained.sh" "$E/r64-retained" "$H"
ssao=$?
bash "$OLD/run-r65-cluster-corrected.sh" "$E/r65-retained" "$OLD"
cluster=$?
bash "$H/run-r66-range-corrected.sh" "$E/r66-current" "$H"
range=$?
python3 -B "$OLD/verify-r65-retained-current-raw.py" --scope r63-diagnostic --anchor "$OLD/r63-accepted-current-raw-maps.json" --root "$E/r63-retained" --receipt "$E/r63-accepted-current-diagnostic.json" > "$E/r63-accepted-current-diagnostic.log" 2>&1
diag=$?
set -e
printf '%s\n' "$ssao" > "$E/r64-wrapper.status"
printf '%s\n' "$cluster" > "$E/r65-wrapper.status"
printf '%s\n' "$range" > "$E/r66-wrapper.status"
printf '%s\n' "$diag" > "$E/r63-accepted-current-diagnostic.status"
set +e
python3 -B "$H/verify-r66-combined-gpu.py" --root "$E" --out "$E/combined-verified.json" > "$E/combined.log" 2>&1
join=$?
set -e
printf '%s\n' "$join" > "$E/combined.exit"
printf 'R66_COMBINED_GPU prior=%s r64=%s r65=%s r66=%s prior_historical_diagnostic=%s joined=%s\n' "$prior" "$ssao" "$cluster" "$range" "$diag" "$join" | tee "$E/terminal.txt"
# Workflow may add exact source pin/setup evidence and reseal manifest on
# failure. This runner emits the complete manifest when its end is reached.
(cd "$E"; find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS)
test "$prior" -eq 0 && test "$ssao" -eq 0 && test "$cluster" -eq 0 && test "$range" -eq 0 && test "$join" -eq 0
