#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?fresh evidence directory}")
H=$(realpath "${2:?exact owner helper directory}")
T=$(realpath "${3:?exact shared official r188 tarball}")
O=$(realpath "${4:?exact extracted admitted old native producer}")
: "${GITHUB_SHA:?exact helper checkout}"
: "${RUNNER_TEMP:?runner temporary directory}"
test ! -e "$E"; mkdir -p "$E"
manifest() {
python3 -B - "$E" <<'PY'
import hashlib,json,pathlib,sys
p=pathlib.Path(sys.argv[1]);m={x.name:{'bytes':x.stat().st_size,'sha256':hashlib.sha256(x.read_bytes()).hexdigest()} for x in sorted(p.iterdir()) if x.is_file() and x.name!='manifest.json'}
(p/'manifest.json').write_text(json.dumps(m,sort_keys=True,indent=2)+'\n')
PY
}
trap manifest EXIT
capture() {
  local n=$1; shift; local rc=0
  printf '%s\n' "$*" >"$E/$n.command"
  "$@" >"$E/$n.log" 2>&1 || rc=$?
  printf '%s\n' "$rc" >"$E/$n.exit"
  printf '%s exit=%s\n' "$n" "$rc"
}
capture lineage python3 -B "$H/verify-source.py" --phase check --repo "$PWD" --helper "$GITHUB_SHA" --pins "$H/source-pins.json" --out "$E/lineage.json"
test "$(cat "$E/lineage.exit")" = 0
capture versions bash -c 'rustc -Vv && cargo -V && node -v && test "$(rustc -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)" && test "$(cargo -V)" = "cargo 1.101.0 (6b5fa4792 2026-12-16)"'
test "$(cat "$E/versions.exit")" = 0
test "$(wc -c <"$T")" = 4490394
printf '%s  %s\n' 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9 "$T" | sha256sum -c -
capture old-replay python3 -B "$H/verify-old-artifact.py" --old "$O" --helper "$H" --out "$E/old-replayed-receipt.json"
cat "$E/old-replay.log"; test "$(cat "$E/old-replay.exit")" = 0
D="$RUNNER_TEMP/r82-path-extrusion-corrected-official-source"; test ! -e "$D"; mkdir -p "$D"
tar -xzf "$T" -C "$D" package/package.json package/build/three.module.js package/build/three.core.js
capture official node "$H/official-r188.mjs" "$D/package" "$H/oracle.json" "$E/official-reference.actual.json"
test "$(cat "$E/official.exit")" = 0
for profile in debug release; do
  flags=(); [[ $profile = release ]] && flags=(--release)
  common=(cargo test --locked -p tria-geometry --all-features "${flags[@]}")
  capture "$profile-prior" "${common[@]}" --test r82_path_extrusion_transport r82_prior_ -- --nocapture --test-threads=1
  capture "$profile-desired" "${common[@]}" --test r82_path_extrusion_transport r82_desired_ -- --nocapture --test-threads=1
  capture "$profile-extrude" "${common[@]}" --lib extrude::tests -- --nocapture --test-threads=1
  capture "$profile-facing" "${common[@]}" --test facing -- --nocapture --test-threads=1
  capture "$profile-tube" "${common[@]}" --test r80_sampled_tube_transport -- --nocapture --test-threads=1
  capture "$profile-polygon" "${common[@]}" --test r79_polygon_crossings -- --nocapture --test-threads=1
done
capture joined python3 -B "$H/verify-raw.py" --phase corrected --evidence "$E" --oracle "$H/oracle.json" --official "$E/official-reference.actual.json" --baseline "$E/old-replayed-receipt.json" --baseline-sha256 0e83fd1d7089e750635f9c135a1dbce23eb4d6f80a75bf5caf2d9bb76148e5c1 --out "$E/receipt.json"
cat "$E/joined.log"; test "$(cat "$E/joined.exit")" = 0
