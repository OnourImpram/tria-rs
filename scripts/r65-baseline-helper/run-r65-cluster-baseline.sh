#!/usr/bin/env bash
# Frozen test-only diagnostic; no production mutation.
set -euo pipefail
E=$(realpath -m "${1:?evidence directory}")
H=$(realpath "${2:?helper directory}")
[[ ! -e "$E/raw" ]]
mkdir -p "$E/raw"
set +e
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r65_cluster_jitter r65_cluster_jitter_analytic -- --exact --nocapture --test-threads=1 > "$E/analytic.log" 2>&1
a=$?
TRIA_R65_JITTER_RAW="$E/raw" cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r65_cluster_jitter actual_clustered_jitter_matches_same_vp_all_lights -- --ignored --exact --nocapture --test-threads=1 > "$E/gpu.log" 2>&1
g=$?
set -e
printf '%s\n' "$a" > "$E/analytic.exit"
printf '%s\n' "$g" > "$E/gpu.exit"
python3 -B "$H/verify-r65-cluster-jitter.py" --phase old --analytic-log "$E/analytic.log" --gpu-log "$E/gpu.log" --analytic-exit "$a" --gpu-exit "$g" --raw "$E/raw" --receipt "$E/guard.json"
