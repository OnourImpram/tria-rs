#!/usr/bin/env bash
# Focused R64 corrected SSAO and actual prior post/parity support. Root launch only.
set -euo pipefail
scope=${1:?cpu or gpu}
E=$(realpath -m "${2:?fresh evidence directory}")
H=${3:-scripts/r64-ssao-helper}
[[ ! -e "$E" ]]
mkdir -p "$E/raw"
if [[ "$scope" == cpu ]]; then
    C=(cargo +1.101.0 test --locked -p tria-render)
    selector=actual_ssao_absent_depth_cpu; args=()
else
    [[ "$scope" == gpu ]]
    C=(cargo +1.101.0 test --locked --manifest-path crates/tria-wgpu/Cargo.toml)
    selector=actual_ssao_absent_depth_gpu; args=(--ignored)
    # Genuine native Vulkan software adapter only, with all profiles from the test.
    mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
    [[ "${#icds[@]}" == 1 ]]
    export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
    export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
    export XDG_RUNTIME_DIR="${RUNNER_TEMP:?}/r64-ssao-corrected-xdg"
    mkdir -m 700 "$XDG_RUNTIME_DIR"
fi
export CARGO_BUILD_JOBS=2 CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
capture(){
    local name=$1 rc; shift
    set +e
    "$@" >"$E/$name.log" 2>&1; rc=$?
    set -e
    printf '%s\n' "$rc" >"$E/$name.exit"
    printf 'R64_SSAO_CORRECTED_COMMAND %s exit=%s\n' "$name" "$rc"
    tail -4 "$E/$name.log" || true
}
capture pure "${C[@]}" --test r64_ssao_absent_depth r64_ssao_absent_depth_analytic -- --exact --nocapture --test-threads=1
capture actual env TRIA_R64_SSAO_RAW="$E/raw" "${C[@]}" --test r64_ssao_absent_depth "$selector" -- "${args[@]}" --exact --nocapture --test-threads=1
capture guard python3 -B scripts/verify-r64-ssao-absent-depth.py --scope "$scope" --expect green --raw "$E/raw" --log "$E/actual.log" --exit-file "$E/actual.exit" --pure-log "$E/pure.log" --pure-exit "$E/pure.exit" --out "$E/verified.json"
capture old-new python3 -B "$H/verify-r64-ssao-old-new.py" --scope "$scope" --baseline "$H/r64-ssao-baseline-raw.json" --raw "$E/raw" --current "$E/verified.json" --out "$E/old-new.json"
if [[ "$scope" == gpu ]]; then
    mkdir "$E/post-png" "$E/parity-png"
    capture prior-post env TRIA_POST_OUT="$E/post-png" "${C[@]}" --test post -- --ignored --nocapture --test-threads=1
    capture prior-parity env TRIA_IMAGES="$E/parity-png" "${C[@]}" --test parity cpu_and_gpu_draw_the_same_picture -- --ignored --exact --nocapture --test-threads=1
    capture naga-webgl2 "${C[@]}" --test wave0_webgl2_spike -- --nocapture --test-threads=1
    capture prior-guard python3 -B "$H/verify-r64-ssao-prior-gpu.py" --root "$E" --out "$E/prior-verified.json"
    extra=(prior-post prior-parity naga-webgl2 prior-guard)
else
    extra=()
fi
failures=0
for name in pure actual guard old-new "${extra[@]}"; do
    rc=$(cat "$E/$name.exit")
    if [[ "$rc" != 0 ]]; then failures=$((failures+1)); fi
done
printf 'R64_SSAO_CORRECTED_FAILURES scope=%s count=%s\n' "$scope" "$failures" | tee "$E/terminal.txt"
test "$failures" = 0
