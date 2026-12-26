#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?fresh evidence directory}")
H=$(realpath "${2:-scripts/r66-gpu-helper}")
test ! -e "$E"; mkdir -p "$E/cpu-raw" "$E/gpu-raw"
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r66_punctual_authored_range)
capture(){
    local n=$1 rc; shift
    set +e; "$@" > "$E/$n.log" 2>&1; rc=$?; set -e
    printf '%s\n' "$rc" > "$E/$n.exit"
    printf 'R66_RANGE_COMMAND %s exit=%s\n' "$n" "$rc"
    tail -5 "$E/$n.log" || true
}
capture analytic "${P[@]}" r66_finite_punctual_range_analytic -- --exact --nocapture --test-threads=1
capture cpu env TRIA_R66_RANGE_RAW="$E/cpu-raw" "${P[@]}" r66_cpu_finite_punctual_range -- --exact --nocapture --test-threads=1
capture gpu env TRIA_R66_RANGE_RAW="$E/gpu-raw" "${P[@]}" r66_gpu_finite_punctual_range -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$H/verify-r66-punctual-authored-range-v3.py" --phase corrected --analytic-log "$E/analytic.log" --analytic-exit "$(cat "$E/analytic.exit")" --cpu-log "$E/cpu.log" --cpu-exit "$(cat "$E/cpu.exit")" --cpu-raw "$E/cpu-raw" --gpu-log "$E/gpu.log" --gpu-exit "$(cat "$E/gpu.exit")" --gpu-raw "$E/gpu-raw" --receipt "$E/verified.json"
capture parity python3 -B "$H/verify-r66-range-old-new.py" --baseline "$H/r66-accepted-old-raw-map.json" --provenance "$H/r66-accepted-old-provenance.json" --corrected "$E/verified.json" --cpu-raw "$E/cpu-raw" --gpu-raw "$E/gpu-raw" --receipt "$E/parity.json"
failures=0
for n in analytic cpu gpu guard parity; do
    if [[ "$(cat "$E/$n.exit")" != 0 ]]; then failures=$((failures+1)); fi
done
printf 'R66_RANGE_CORRECTED_FAILURES %s\n' "$failures" | tee "$E/terminal.txt"
test "$failures" -eq 0
