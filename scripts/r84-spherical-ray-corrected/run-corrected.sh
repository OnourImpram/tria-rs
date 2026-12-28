#!/usr/bin/env bash
# Isolated corrected actual. Reuse admitted immutable old raw bytes, keep
# all previous tests and exact raw controls, never rerun the old engine.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
E=$(realpath -m "${1:?fresh evidence directory}")
H=$(realpath "${2:?bound exact helper directory}")
T=$(realpath "${3:?same-run official r188 tgz}")
O=$(realpath "${4:?actual original old member directory}")
: "${GITHUB_SHA:?exact helper checkout}"
: "${RUNNER_TEMP:?runner temporary directory}"
test ! -e "$E"; mkdir -p "$E"
manifest() {
  rc=$?
  trap - EXIT
  printf '%s\n' "$rc" > "$E/runner.exit"
  python3 -B - "$E" <<'PY'
import hashlib,json,pathlib,sys
p=pathlib.Path(sys.argv[1]);rows=sorted(p.iterdir())
assert all(x.is_file() and not x.is_symlink() for x in rows)
m={x.name:{'bytes':x.stat().st_size,'sha256':hashlib.sha256(x.read_bytes()).hexdigest()} for x in rows}
(p/'manifest.json').write_text(json.dumps(m,sort_keys=True,indent=2)+'\n')
with (p/'MANIFEST.sha256').open('x') as f:
 for x in sorted(p.iterdir()):
  if x.name!='MANIFEST.sha256':f.write(f'{hashlib.sha256(x.read_bytes()).hexdigest()}  {x.name}\n')
PY
  exit "$rc"
}
trap manifest EXIT
export CARGO_TERM_COLOR=never RUST_BACKTRACE=0 LC_ALL=C
capture() {
  local n=$1; shift; local rc=0
  printf '%s\n' "$*" > "$E/$n.command"
  "$@" > "$E/$n.log" 2>&1 || rc=$?
  printf '%s\n' "$rc" > "$E/$n.exit"
  printf '%s exit=%s\n' "$n" "$rc"
}
capture helper sha256sum --check --strict "$H/helper-pins.sha256"
test "$(cat "$E/helper.exit")" = 0
capture source python3 -I "$H/verify-source.py" --phase check --repo "$PWD" --helper "$GITHUB_SHA" --pins "$H/source-pins.json" --out "$E/lineage.json"
test "$(cat "$E/source.exit")" = 0
capture old-replay python3 -I "$H/verify-old.py" --root "$O"
test "$(cat "$E/old-replay.exit")" = 0
cp "$E/old-replay.log" "$E/old-replay.json"
capture versions bash -c 'rustc -Vv && cargo -V && node -v && test "$(rustc -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)" && test "$(cargo -V)" = "cargo 1.101.0 (6b5fa4792 2026-12-16)"'
test "$(cat "$E/versions.exit")" = 0
capture oracle python3 -I "$H/oracle.py"
test "$(cat "$E/oracle.exit")" = 0
cmp "$H/oracle.json" "$E/oracle.log"
cp "$E/oracle.log" "$E/oracle.json"
test "$(wc -c < "$T")" = 4490394
printf '%s  %s\n' 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9 "$T" | sha256sum -c -
D="$RUNNER_TEMP/r84-spherical-ray-corrected-official-source"; test ! -e "$D"; mkdir -p "$D"
tar -xzf "$T" -C "$D" package/package.json package/build/three.module.js package/build/three.core.js package/src/math/Ray.js package/src/math/Sphere.js
printf '%s  %s\n' d0589d022b101700ba453f854eae6c82acc17af4e6bd0ab9c1f51b5d70f06b92 "$D/package/src/math/Ray.js" | sha256sum -c -
printf '%s  %s\n' b0437ba0912b27106d23b8aa7657993dff5214cdbc6dd40a0c070dd21388ffad "$D/package/src/math/Sphere.js" | sha256sum -c -
capture official node "$H/official-r188.mjs" "$D/package/build/three.module.js" "$E/oracle.json"
test "$(cat "$E/official.exit")" = 0
cp "$E/official.log" "$E/official.json"
mapfile -t new_tests < <(python3 -I -c 'import json,sys;print("\n".join(json.load(open(sys.argv[1]))["tests"]))' "$H/oracle.json")
mapfile -t retained_tests < <(python3 -I -c 'import json,sys;print("\n".join(json.load(open(sys.argv[1]))))' "$H/retained-tests.json")
test "${#new_tests[@]}" = 11; test "${#retained_tests[@]}" = 15
for profile in debug release; do
  flags=(); [[ $profile = release ]] && flags=(--release)
  common=(cargo test --locked -p tria-physics --all-features "${flags[@]}")
  for test_name in "${new_tests[@]}"; do
    capture "$profile-$test_name" "${common[@]}" --test r84_spherical_ray_origin -- "$test_name" --exact --nocapture --test-threads=1
  done
  for target in "${retained_tests[@]}"; do
    capture "$profile-retained-$target" "${common[@]}" --test "$target" -- --nocapture --test-threads=1
  done
done
capture verified python3 -I "$H/verify-raw.py" --phase corrected --root "$E" --prior "$O"
test "$(cat "$E/verified.exit")" = 0
cp "$E/verified.log" "$E/verified.json"
git diff --exit-code
git diff --cached --exit-code
