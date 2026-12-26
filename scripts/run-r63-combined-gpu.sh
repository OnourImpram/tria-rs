#!/usr/bin/env bash
# R63 retained actual native GPU and corrected scoped TAA. Root launch only.
set -euo pipefail
E=$(realpath -m "${1:?fresh evidence directory}")
mkdir -p "$E"
set +e
bash scripts/run-r62-combined-gpu.sh "$E/r62-retained"
prior_rc=$?
set -e
printf '%s\n' "$prior_rc" > "$E/r62-retained-command.status"
D="$E/r63-current"
test ! -e "$D"
mkdir -p "$D/raw"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="${RUNNER_TEMP:?}/r63-taa-corrected-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TARGET_DIR="$RUNNER_TEMP/tria-r58-gpu-target"
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture(){
    local name=$1 rc;shift
    set +e
    "$@" > "$D/$name.log" 2>&1;rc=$?
    set -e
    printf '%s\n' "$rc" > "$D/$name.exit"
    printf 'R63_GPU_COMMAND %s exit=%s\n' "$name" "$rc"
    tail -5 "$D/$name.log" || true
}
capture pure "${P[@]}" --test r63_taa_previous_clip taa_previous_clip_depth_and_projected_stripe_oracle -- --exact --nocapture --test-threads=1
capture actual env TRIA_R63_TAA_RAW="$D/raw" "${P[@]}" --test r63_taa_previous_clip actual_taa_rejects_static_points_outside_previous_depth_clip -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B scripts/verify-r63-taa-previous-clip.py --raw "$D/raw" --log "$D/actual.log" --exit-file "$D/actual.exit" --pure-log "$D/pure.log" --pure-exit "$D/pure.exit" --expect green --out "$D/verified.json"
capture parity python3 -B scripts/verify-r63-taa-old-new-parity.py --old scripts/r63-taa-baseline-verified.json --current "$D/verified.json" --raw "$D/raw" --out "$D/parity.json"
capture r8-temporal-lifecycle "${P[@]}" --test red_r8_post_control post_pixels_survive_graph_switch_resize_clear_and_temporal_invalidation -- --ignored --exact --nocapture --test-threads=1
capture joined python3 -B scripts/verify-r63-combined-gpu.py --root "$E" --out "$E/combined-verified.json"
rc=$(cat "$D/joined.exit")
printf 'R63_COMBINED_GPU_FAILURES %s\n' "$((rc != 0))" > "$E/terminal.txt"
test "$rc" -eq 0 && test "$prior_rc" -eq 0
