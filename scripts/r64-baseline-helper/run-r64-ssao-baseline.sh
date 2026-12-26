#!/usr/bin/env bash
set -euo pipefail
scope=${1:?cpu or gpu}
E=$(realpath -m "${2:?evidence directory}")
mkdir -p "$E/raw"
if [[ "$scope" == cpu ]]; then C=(cargo +1.101.0 test --locked -p tria-render --test r64_ssao_absent_depth); sel=actual_ssao_absent_depth_cpu; args=(); else [[ "$scope" == gpu ]]; C=(cargo +1.101.0 test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r64_ssao_absent_depth); sel=actual_ssao_absent_depth_gpu; args=(--ignored); fi
capture(){ local prefix=$1 rc; shift; set +e; "$@" >"$E/$prefix.log" 2>&1; rc=$?; set -e; printf '%s\n' "$rc" >"$E/$prefix.exit"; }
capture pure "${C[@]}" r64_ssao_absent_depth_analytic -- --exact --nocapture --test-threads=1
export TRIA_R64_SSAO_RAW="$E/raw"
capture actual "${C[@]}" "$sel" -- "${args[@]}" --exact --nocapture --test-threads=1
capture guard python3 -B scripts/verify-r64-ssao-absent-depth.py --scope "$scope" --expect red --raw "$E/raw" --log "$E/actual.log" --exit-file "$E/actual.exit" --pure-log "$E/pure.log" --pure-exit "$E/pure.exit" --out "$E/verified.json"
[[ $(cat "$E/guard.exit") = 0 ]] || { cat "$E/guard.log"; exit 1; }
