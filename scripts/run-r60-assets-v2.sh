#!/usr/bin/env bash
set -euo pipefail
E=${1:?exact evidence dir}; mkdir -p "$E"; E=$(realpath "$E")
export R60_EVIDENCE="$E"
source scripts/r60-capture.sh
capture official cargo test --locked -p tria-assets --test r60_khr_meshopt_rc r60_official_ -- --nocapture --test-threads=1
python3 scripts/r60-khr-meshopt-guard.py official "$E/official.log" "$(cat "$E/official.exit")" --receipt "$E/official-receipt.json"
