#!/usr/bin/env bash
# R64 SSAO is retained, not corrected anew. Exact previous accepted CURRENT
# map is the required retention gate. Historical old-new classification is
# preserved separately, never presented as passed if it differs by host.
set -euo pipefail
E=$(realpath -m "${1:?fresh evidence directory}")
H=$(realpath "${2:-scripts/r65-gpu-helper}")
test ! -e "$E";mkdir -p "$E/raw" "$E/post-png" "$E/parity-png"
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture(){
    local n=$1 rc;shift
    set +e; "$@" > "$E/$n.log" 2>&1; rc=$?; set -e
    printf '%s\n' "$rc" > "$E/$n.exit"
    printf 'R65_R64_RETAINED_COMMAND %s exit=%s\n' "$n" "$rc"
    tail -5 "$E/$n.log" || true
}
capture pure "${P[@]}" --test r64_ssao_absent_depth r64_ssao_absent_depth_analytic -- --exact --nocapture --test-threads=1
capture actual env TRIA_R64_SSAO_RAW="$E/raw" "${P[@]}" --test r64_ssao_absent_depth actual_ssao_absent_depth_gpu -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B scripts/verify-r64-ssao-absent-depth.py --scope gpu --expect green --raw "$E/raw" --log "$E/actual.log" --exit-file "$E/actual.exit" --pure-log "$E/pure.log" --pure-exit "$E/pure.exit" --out "$E/verified.json"
capture retain-current python3 -B "$H/verify-r65-retained-current-raw.py" --scope ssao --anchor "$H/r64-accepted-current-ssao-map.json" --root "$E" --guard "$E/verified.json" --receipt "$E/current-parity.json"
capture historical-old-new-diagnostic python3 -B scripts/r64-ssao-helper/verify-r64-ssao-old-new.py --scope gpu --baseline scripts/r64-ssao-helper/r64-ssao-baseline-raw.json --raw "$E/raw" --current "$E/verified.json" --out "$E/old-new-diagnostic.json"
capture prior-post env TRIA_POST_OUT="$E/post-png" "${P[@]}" --test post -- --ignored --nocapture --test-threads=1
capture prior-parity env TRIA_IMAGES="$E/parity-png" "${P[@]}" --test parity cpu_and_gpu_draw_the_same_picture -- --ignored --exact --nocapture --test-threads=1
capture naga-webgl2 "${P[@]}" --test wave0_webgl2_spike -- --nocapture --test-threads=1
capture prior-guard python3 -B scripts/r64-ssao-helper/verify-r64-ssao-prior-gpu.py --root "$E" --out "$E/prior-verified.json"
failures=0
for n in pure actual guard retain-current prior-post prior-parity naga-webgl2 prior-guard; do
  if [[ "$(cat "$E/$n.exit")" != 0 ]]; then failures=$((failures+1)); fi
done
printf 'R65_R64_RETAINED_FAILURES %s historical_old_new_diagnostic_exit=%s\n' "$failures" "$(cat "$E/historical-old-new-diagnostic.exit")" | tee "$E/terminal.txt"
test "$failures" -eq 0
