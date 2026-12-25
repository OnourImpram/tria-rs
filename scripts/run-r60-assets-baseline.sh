#!/usr/bin/env bash
set -euo pipefail
E=${1:?evidence directory}; mkdir -p "$E"; E=$(realpath "$E")
export R60_EVIDENCE="$E"
source scripts/r60-capture.sh
result=0
capture tiny cargo test --locked -p tria-assets --test r60_khr_meshopt_rc -- --nocapture --test-threads=1 --skip r60_official_
if python3 scripts/r60-khr-meshopt-guard.py tiny "$E/tiny.log" "$(cat "$E/tiny.exit")" --receipt "$E/tiny-receipt.json"; then :; else result=1; fi
capture official cargo test --locked -p tria-assets --test r60_khr_meshopt_rc r60_official_ -- --nocapture --test-threads=1
if python3 scripts/r60-khr-meshopt-guard.py official "$E/official.log" "$(cat "$E/official.exit")" --receipt "$E/official-receipt.json"; then :; else result=1; fi
exit "$result"
