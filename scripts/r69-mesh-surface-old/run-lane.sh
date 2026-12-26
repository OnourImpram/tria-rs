#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?new evidence directory}")
H=$(realpath "${2:?pinned helper directory}")
test ! -e "$E";mkdir -p "$E"
rc=0
bash "$H/source-pin.sh" "$H" >"$E/inputs.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/inputs.exit"
if [[ "$rc" != 0 ]]; then cat "$E/inputs.log"; exit "$rc"; fi
rc=0
{
 rustc -Vv &&
 cargo -V &&
 test "$(rustc -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)" &&
 test "$(cargo -V)" = "cargo 1.101.0 (6b5fa4792 2026-12-16)"
} >"$E/versions.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/versions.exit"
if [[ "$rc" != 0 ]]; then cat "$E/versions.log"; exit "$rc"; fi
rc=0
python3 -B "$H/verify-r69-mesh-fraction.py" --support crates/tria-physics/tests/r69_mesh_surface_support/mod.rs --out "$E/fraction.actual.json" >"$E/fraction.log" 2>&1 || rc=$?
if [[ "$rc" == 0 ]]; then cmp "$H/fraction-receipt.json" "$E/fraction.actual.json" >>"$E/fraction.log" 2>&1 || rc=$?; fi
printf '%s\n' "$rc" >"$E/fraction.exit"
if [[ "$rc" != 0 ]]; then cat "$E/fraction.log"; exit "$rc"; fi
# Retain actual evidence from both lanes even if either old guard fails.
rc=0
bash "$H/run-r69-mesh-surface.sh" baseline "$E/primary" "$H" || rc=$?
printf '%s\n' "$rc" >"$E/primary.exit"
rc=0
bash "$H/run-r69-mesh-scaled-pose.sh" baseline "$E/scale" "$H" "$H/fraction-receipt.json" || rc=$?
printf '%s\n' "$rc" >"$E/scale.exit"
rc=0
python3 -B "$H/verify-r69-mesh-surface-joined.py" --repo "$PWD" --helper "$H" --evidence "$E" --out "$E/joined.json" >"$E/joined.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/joined.exit"
if [[ "$rc" != 0 ]]; then cat "$E/joined.log"; fi
exit "$rc"
