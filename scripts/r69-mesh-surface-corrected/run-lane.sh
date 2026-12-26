#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?new evidence directory}")
H=$(realpath "${2:?helper directory}")
O=$(realpath "${3:?materialized old original directory}")
P=$(realpath "${4:?actual formatted product pins}")
: "${GITHUB_SHA:?exact helper checkout}"
test ! -e "$E";mkdir -p "$E"
args=(--repo "$PWD" --helper "$H" --old "$O" --current-pins "$P" --expected-helper "$GITHUB_SHA" --evidence "$E")
rc=0
python3 -B "$H/verify-r69-mesh-surface-corrected.py" --phase inputs "${args[@]}" --out "$E/inputs.json" >"$E/inputs.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/inputs.exit"
if [[ "$rc" != 0 ]]; then cat "$E/inputs.log"; exit "$rc"; fi
rc=0
{ rustc -Vv && cargo -V && test "$(rustc -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)" && test "$(cargo -V)" = "cargo 1.101.0 (6b5fa4792 2026-12-16)"; } >"$E/versions.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/versions.exit"
if [[ "$rc" != 0 ]]; then cat "$E/versions.log"; exit "$rc"; fi
# Actual targeted strict gates; do not edit any formatted source here.
rc=0
cargo fmt --manifest-path crates/tria-physics/Cargo.toml -- --check >"$E/fmt.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/fmt.exit"
rc=0
cargo clippy --locked -p tria-physics --all-features --all-targets -- -D warnings >"$E/clippy.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/clippy.exit"
# Retain both focused actual test lanes even if a strict gate fails.
rc=0
bash "$H/run-r69-mesh-surface.sh" corrected "$E/primary" "$H" || rc=$?
printf '%s\n' "$rc" >"$E/primary.exit"
rc=0
bash "$H/run-r69-mesh-scaled-pose.sh" corrected "$E/scale" "$H" "$H/fraction-receipt.json" || rc=$?
printf '%s\n' "$rc" >"$E/scale.exit"
rc=0
python3 -B "$H/verify-r69-mesh-surface-corrected.py" --phase joined "${args[@]}" --out "$E/joined.json" >"$E/joined.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/joined.exit"
if [[ "$rc" != 0 ]]; then cat "$E/joined.log"; fi
exit "$rc"
