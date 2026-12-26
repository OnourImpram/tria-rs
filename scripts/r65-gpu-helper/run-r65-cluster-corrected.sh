#!/usr/bin/env bash
# Actual corrected frozen R65 fixture. A historical discrepancy remains a
# failed guard even when the current complete same-run corrected test passes.
set -euo pipefail
E=$(realpath -m "${1:?fresh evidence directory}")
H=$(realpath "${2:-scripts/r65-gpu-helper}")
test ! -e "$E"
mkdir -p "$E/raw"
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture(){
  local n=$1 rc;shift
  set +e; "$@" > "$E/$n.log" 2>&1; rc=$?; set -e
  printf '%s\n' "$rc" > "$E/$n.exit"
  printf 'R65_CLUSTER_COMMAND %s exit=%s\n' "$n" "$rc"
  tail -5 "$E/$n.log" || true
}
capture arithmetic python3 -B "$H/verify-r65-stable-tile-arithmetic.py" --out "$E/arithmetic.synthetic.json"
capture analytic "${P[@]}" --test r65_cluster_jitter r65_cluster_jitter_analytic -- --exact --nocapture --test-threads=1
capture gpu env TRIA_R65_JITTER_RAW="$E/raw" "${P[@]}" --test r65_cluster_jitter actual_clustered_jitter_matches_same_vp_all_lights -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$H/verify-r65-cluster-jitter.py" --phase corrected --analytic-log "$E/analytic.log" --gpu-log "$E/gpu.log" --analytic-exit "$(cat "$E/analytic.exit")" --gpu-exit "$(cat "$E/gpu.exit")" --raw "$E/raw" --receipt "$E/guard.json"
capture historical-parity python3 -B "$H/verify-r65-cluster-old-new.py" --baseline "$H/r65-cluster-old-raw-map.json" --corrected "$E/guard.json" --receipt "$E/parity.json"
failures=0
for n in arithmetic analytic gpu guard historical-parity; do
  if [[ "$(cat "$E/$n.exit")" != 0 ]]; then failures=$((failures+1)); fi
done
printf 'R65_CLUSTER_CORRECTED_FAILURES %s\n' "$failures" | tee "$E/terminal.txt"
test "$failures" -eq 0
