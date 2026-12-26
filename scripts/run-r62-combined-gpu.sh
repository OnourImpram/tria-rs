#!/usr/bin/env bash
# Exact candidate helper-only native GPU proof. Keep all R61 and earlier
# scoped actual selectors. No old baseline rerender or product mutation.
set -euo pipefail
E=${1:?fresh evidence directory}
mkdir -p "$E"
E=$(realpath "$E")
set +e
bash scripts/run-r61-combined-gpu.sh "$E/r61-retained"
prior_rc=$?
set -e
printf '%s\n' "$prior_rc" > "$E/r61-retained-command.status"
D="$E/r62-current"
export CARGO_TARGET_DIR="${RUNNER_TEMP:?}/tria-r58-gpu-target"
export TRIA_R62_FROXEL_PARITY_GUARD="$(realpath scripts/verify-r62-froxel-retained-corrected.py)"
export TRIA_R62_FROXEL_ACCEPTED_MAP="$(realpath scripts/r62-froxel-accepted-corrected-raw-maps.json)"
set +e
bash scripts/run-r62-froxel-corrected.sh "$D"
scope_rc=$?
set -e
printf '%s\n' "$scope_rc" > "$E/r62-current-command.status"
set +e
python3 -B scripts/verify-r62-combined-gpu.py --root "$E" --out "$E/combined-verified.json" > "$D/joined.log" 2>&1
rc=$?
set -e
printf '%s\n' "$rc" > "$D/joined.exit"
cat "$D/joined.log"
printf 'R62_COMBINED_GPU_FAILURES %s\n' "$((rc != 0))" > "$E/terminal.txt"
test "$rc" -eq 0 && test "$prior_rc" -eq 0 && test "$scope_rc" -eq 0
