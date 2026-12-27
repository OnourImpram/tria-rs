#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?new evidence directory}")
H=$(realpath "${2:?helper scripts}")
P=$(realpath "${3:?immutable prior actual downloaded members}")
V=$(realpath "${4:?immutable failed strict V1 actual downloaded members}")
W=$(realpath "${5:?immutable failed strict V2 actual downloaded members}")
: "${GITHUB_SHA:?exact helper checkout}"
test ! -e "$E"; mkdir -p "$E"
archive_evidence() {
python3 -B - "$E" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1]);rows={p.name:{"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(root.iterdir()) if p.is_file()}
(root/"manifest.json").write_text(json.dumps(rows,sort_keys=True,indent=2)+"\n")
PY
}
trap archive_evidence EXIT
args=(--repo "$PWD" --evidence "$E" --helper "$GITHUB_SHA" --pins "$H/current-pins.json" --prior "$P" --v1 "$V" --v2 "$W")
rc=0
python3 -B "$H/verify-workspace.py" --phase inputs "${args[@]}" --out "$E/lineage.json" >"$E/lineage.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/lineage.exit"
if [[ "$rc" != 0 ]]; then cat "$E/lineage.log"; exit "$rc"; fi
rc=0
{ rustc -Vv && cargo -V && rustfmt -V && cargo clippy -V && test "$(rustc -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)" && test "$(cargo -V)" = "cargo 1.101.0 (6b5fa4792 2026-12-16)"; } >"$E/versions.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/versions.exit"
if [[ "$rc" != 0 ]]; then cat "$E/versions.log"; exit "$rc"; fi
rc=0
cargo fmt --all -- --check >"$E/fmt.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/fmt.exit"
rc=0
cargo clippy --locked --workspace --all-features --all-targets -- -D warnings >"$E/clippy.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/clippy.exit"
# Preserve the primary strict failure; gather additional diagnostics only on failure.
if [[ "$rc" != 0 ]]; then
 diagnostic_rc=0
 cargo clippy --locked --workspace --all-features --all-targets --keep-going -- -D warnings >"$E/clippy-keep-going.log" 2>&1 || diagnostic_rc=$?
 printf '%s\n' "$diagnostic_rc" >"$E/clippy-keep-going.exit"
fi
# Preserve both real profile logs even if a strict command fails.
for profile in debug release; do
 flags=(); [[ "$profile" == release ]] && flags=(--release)
 rc=0
 cargo test --locked --workspace --all-features --no-fail-fast "${flags[@]}" >"$E/$profile.log" 2>&1 || rc=$?
 printf '%s\n' "$rc" >"$E/$profile.exit"
done
rc=0
python3 -B "$H/verify-workspace.py" --phase joined "${args[@]}" --out "$E/receipt.json" >"$E/guard.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$E/guard.exit"
if [[ "$rc" != 0 ]]; then cat "$E/guard.log"; fi
exit "$rc"
