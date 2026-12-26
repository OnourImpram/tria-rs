#!/usr/bin/env bash
# R64 tail-only genuine GPU actual continuation. Root launch only.
set -euo pipefail
E=$(realpath -m "${1:?fresh evidence directory}")
H=$(realpath "${2:-scripts/r64-gpu-continuation}")
test ! -e "$E"; mkdir -p "$E/continuation-status"
S="$E/continuation-status"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="${RUNNER_TEMP:?}/tria-r58-gpu-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$S/vulkan-icd-path.txt"
sha256sum "$VK_ICD_FILENAMES" > "$S/vulkan-icd.sha256"
cat "$VK_ICD_FILENAMES" > "$S/vulkan-icd.json"
rustc +1.101.0 -Vv > "$S/rustc.txt"
cargo +1.101.0 -V > "$S/cargo.txt"
uname -a > "$S/kernel.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$S/mesa.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TARGET_DIR="$RUNNER_TEMP/tria-r58-gpu-target"; test ! -e "$CARGO_TARGET_DIR"
cargo +1.101.0 fetch --locked --manifest-path crates/tria-wgpu/Cargo.toml --target x86_64-unknown-linux-gnu > "$S/fetch.log" 2>&1
printf '0\n' > "$S/fetch.exit"
T="$RUNNER_TEMP/r64-gpu-tail-wrappers"
python3 -B "$H/prepare-r64-tail-wrappers.py" scripts "$T" > "$S/derived-wrapper-map.json"
for f in "$T"/*.sh; do bash -n "$f"; done
E62="$E/r62-retained"; E61="$E62/r61-retained"; E60="$E61/r60-retained"; E59="$E60/r59-retained"
# Every tail is independent. A historical comparison failure does not suppress
# unrelated later actual evidence; all failures are preserved and fail terminal.
capture(){
    local n=$1 rc; shift
    set +e; "$@" > "$S/$n.log" 2>&1; rc=$?; set -e
    printf '%s\n' "$rc" > "$S/$n.exit"
    printf 'R64_TAIL_SCOPE %s exit=%s\n' "$n" "$rc"
    tail -6 "$S/$n.log" || true
}
capture r59 bash "$T/run-r59-tail.sh" "$E59"
capture r60 bash "$T/run-r60-tail.sh" "$E60"
capture r61 bash "$T/run-r61-tail.sh" "$E61"
export TRIA_R62_FROXEL_PARITY_GUARD="$(realpath scripts/verify-r62-froxel-retained-corrected.py)"
export TRIA_R62_FROXEL_ACCEPTED_MAP="$(realpath scripts/r62-froxel-accepted-corrected-raw-maps.json)"
capture r62 bash scripts/run-r62-froxel-corrected.sh "$E62/r62-current"
capture r63 bash "$T/run-r63-tail.sh" "$E"
failures=0
for n in r59 r60 r61 r62 r63; do
    if [[ $(cat "$S/$n.exit") != 0 ]]; then failures=$((failures+1)); fi
done
printf 'R64_TAIL_ACTUAL_SCOPE_FAILURES %s\n' "$failures" | tee "$S/terminal.txt"
# This is tail-only evidence, never a claim of cumulative join success.
test "$failures" -eq 0
