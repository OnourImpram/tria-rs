#!/usr/bin/env bash
# Exact scoped old R67 native punctual-radiance proof only. No retained rerun.
# Outer hosted lane installs official Rust/Mesa and fetches locked GPU deps once.
set -euo pipefail
test "$#" -eq 1
E=$(realpath -m "$1")
H=$(realpath scripts/r67-radiance-old)
test ! -e "$E"
mkdir -p "$E/cpu-raw" "$E/gpu-raw"
finish() {
    local status=$?
    trap - EXIT
    set +e
    python3 -B "$H/verify-r67-radiance-old-manifest.py" --root "$E" --pins "$H/source-and-helper.sha256" --out "$E/scope-manifest.json"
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
capture source-check sha256sum -c "$H/source-and-helper.sha256"
test "$(cat "$E/source-check.exit")" = 0
capture synthetic python3 -B "$H/verify-r67-punctual-radiance-factorization.py" --self-test
test "$(cat "$E/synthetic.exit")" = 0
# Same actual ICD and offline target for analytic, CPU reference and native GPU.
test -n "$RUNNER_TEMP" && test -n "$CARGO_TARGET_DIR"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
test -f "${icds[0]}"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r67-radiance-xdg"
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
capture guard python3 -B "$H/verify-r67-punctual-radiance-factorization.py" --phase old \
    --analytic-log "$E/analytic.log" --analytic-exit "$(cat "$E/analytic.exit")" \
    --cpu-log "$E/cpu.log" --cpu-exit "$(cat "$E/cpu.exit")" --cpu-raw "$E/cpu-raw" \
    --gpu-log "$E/gpu.log" --gpu-exit "$(cat "$E/gpu.exit")" --gpu-raw "$E/gpu-raw" \
    --receipt "$E/verified.json"
printf 'R67_RADIANCE_OLD analytic=%s cpu=%s gpu=%s guard=%s\n' \
    "$(cat "$E/analytic.exit")" "$(cat "$E/cpu.exit")" "$(cat "$E/gpu.exit")" "$(cat "$E/guard.exit")" | tee "$E/terminal.txt"
# The exit trap writes a complete-or-partial scoped manifest and requires
# exact admission; failed setup or unexpected runtime still retains its files.
test "$(cat "$E/analytic.exit")" = 0 && test "$(cat "$E/cpu.exit")" = 0 && test "$(cat "$E/gpu.exit")" = 101 && test "$(cat "$E/guard.exit")" = 0
