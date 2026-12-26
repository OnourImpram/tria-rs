#!/usr/bin/env bash
# Focused actual corrected scope. No prior full native repeat or WASM generation.
set -euo pipefail
test "$#" -eq 4
OLD=$(realpath "$1")
E=$(realpath -m "$2")
PRODUCT="$3"
TREE="$4"
R=$(pwd)
H=$(realpath scripts/r67-radiance-corrected)
PINS="$H/current-source-helper.sha256"
OLD_HEAD=0ee8abadf1f18e93047dfa9b28106f545c653a8e
test -d "$OLD" && test ! -e "$E"
mkdir -p "$E/cpu-raw" "$E/gpu-raw"
finish() {
    local status=$?
    trap - EXIT
    set +e
    python3 -B "$H/verify-r67-radiance-paired.py" finish --repo "$R" --old "$OLD" --new "$E" --pins "$PINS" --product "$PRODUCT" --tree "$TREE"
    local proof=$?
    if [[ "$status" != 0 ]]; then exit "$status"; fi
    exit "$proof"
}
trap finish EXIT
capture() {
    local stem=$1 rc
    shift
    set +e
    "$@" > "$E/$stem.log" 2>&1
    rc=$?
    set -e
    printf '%s\n' "$rc" > "$E/$stem.exit"
    printf 'R67_RADIANCE_COMMAND %s exit=%s\n' "$stem" "$rc"
    tail -5 "$E/$stem.log" || true
}
require_green() { test "$(cat "$E/$1.exit")" = 0; }
test "$(git rev-parse HEAD^)" = "$PRODUCT"
test "$(git rev-parse HEAD^^{tree})" = "$TREE"
capture source-check python3 -B "$H/verify-r67-radiance-paired.py" source --repo "$R" --pins "$PINS" --product "$PRODUCT" --tree "$TREE"
require_green source-check
capture old-proof python3 -B "$H/verify-r67-radiance-paired.py" old --repo "$R" --old "$OLD" --out "$E/old-replay.json"
require_green old-proof
test -n "$RUNNER_TEMP" && test -n "$CARGO_TARGET_DIR"
OLD_GUARD="$RUNNER_TEMP/r67-radiance-immutable-guard.py"
test ! -e "$OLD_GUARD"
git show "$OLD_HEAD:scripts/r67-radiance-old/verify-r67-punctual-radiance-factorization.py" > "$OLD_GUARD"
test "$(sha256sum "$OLD_GUARD" | cut -d' ' -f1)" = d14075a48d795c12a4ac0e3cf02279c10d4d9db9627f9229721c77a8947814cb
capture synthetic python3 -B "$OLD_GUARD" --self-test; require_green synthetic
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
test -f "${icds[0]}"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r67-radiance-corrected-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/icd-path.txt"
sha256sum "$VK_ICD_FILENAMES" > "$E/icd.sha256"
cp "$VK_ICD_FILENAMES" "$E/icd.json"
rustc +1.101.0 -Vv > "$E/rustc.txt"
cargo +1.101.0 -V > "$E/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r67_punctual_radiance_factorization)
capture analytic "${P[@]}" r67_punctual_radiance_analytic -- --exact --nocapture --test-threads=1
capture cpu env TRIA_R67_RADIANCE_RAW="$E/cpu-raw" "${P[@]}" r67_cpu_punctual_radiance_factorization -- --exact --nocapture --test-threads=1
capture gpu env TRIA_R67_RADIANCE_RAW="$E/gpu-raw" "${P[@]}" r67_gpu_punctual_radiance_factorization -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$OLD_GUARD" --phase corrected \
    --analytic-log "$E/analytic.log" --analytic-exit "$(cat "$E/analytic.exit")" \
    --cpu-log "$E/cpu.log" --cpu-exit "$(cat "$E/cpu.exit")" --cpu-raw "$E/cpu-raw" \
    --gpu-log "$E/gpu.log" --gpu-exit "$(cat "$E/gpu.exit")" --gpu-raw "$E/gpu-raw" \
    --receipt "$E/verified.json"
W=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test wave0_webgl2_spike)
capture naga "${W[@]}" validate_all_six_live_wgsl_shaders_with_naga -- --exact --nocapture --test-threads=1
capture glsl "${W[@]}" wave_a_all_tier1_composed_shaders_lower_to_es300_and_meet_webgl2_budgets -- --exact --nocapture --test-threads=1
printf 'R67_RADIANCE_CORRECTED' > "$E/terminal.txt"
for stem in source-check old-proof synthetic analytic cpu gpu guard naga glsl; do
    printf ' %s=%s' "$stem" "$(cat "$E/$stem.exit")" >> "$E/terminal.txt"
done
printf '\n' >> "$E/terminal.txt"
cat "$E/terminal.txt"
for stem in source-check old-proof synthetic analytic cpu gpu guard naga glsl; do require_green "$stem"; done
