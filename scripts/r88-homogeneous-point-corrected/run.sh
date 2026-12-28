#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
here=scripts/r88-homogeneous-point-corrected
out="$(pwd)/dist/r88-corrected-homogeneous-point-proof"
test "$#" = 3
official="$1"
prior="$2"
expected_manifest="$3"
mkdir -p "$(dirname "$out")"
mkdir "$out"
finish(){
  code=$?
  trap - EXIT
  printf '%s\n' "$code" > "$out/runner.exit"
  (cd "$out"; find . -maxdepth 1 -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS)
  exit "$code"
}
trap finish EXIT
printf '%s  %s\n' "$expected_manifest" "$here/helper-pins.sha256" | sha256sum -c -
sha256sum -c "$here/helper-pins.sha256"
capture(){
  local name="$1";shift
  local -a codes
  set +e
  "$@" 2>&1 | tee "$out/$name.log"
  codes=("${PIPESTATUS[@]}")
  set -e
  printf '%s\n' "${codes[0]}" > "$out/$name.exit"
  printf '%s\n' "${codes[1]}" > "$out/$name.tee.exit"
  test "${codes[1]}" = 0
}
versions(){
  rustc -Vv
  cargo -V
  rustfmt -V
  cargo clippy -V
  node --version
  python3 --version
}
capture versions versions
test "$(cat "$out/versions.exit")" = 0
# Source/oracle are output as full JSON, with their exact command/tee statuses.
capture source python3 -B "$here/verify-source.py"
test "$(cat "$out/source.exit")" = 0
capture prior python3 -B "$here/replay-prior.py" "$prior"
test "$(cat "$out/prior.exit")" = 0
capture oracle python3 -B "$here/oracle.py" "$here/cases.json"
test "$(cat "$out/oracle.exit")" = 0
cmp "$here/expected.json" "$out/oracle.log"
test -f "$official"
test "$(wc -c < "$official" | tr -d '[:space:]')" = 4490394
printf '%s  %s\n' 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9 "$official" | sha256sum -c -
tmp="$(mktemp -d "${RUNNER_TEMP:-/tmp}/r88-homogeneous-official.XXXXXX")"
tar -xzf "$official" -C "$tmp"
cp "$here/official.mjs" "$tmp/official.mjs"
python3 -B - "$tmp/package/package.json" "$official" <<'PY' > "$out/official-source.json"
import pathlib,json,sys,hashlib
b=pathlib.Path(sys.argv[2]).read_bytes();p=json.loads(pathlib.Path(sys.argv[1]).read_bytes())
assert p["name"]=="three" and p["version"]=="0.188.0"
print(json.dumps(dict(version=p["version"],tar=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())),sort_keys=True))
PY
set +e
node "$tmp/official.mjs" > "$out/official.stdout" 2> "$out/official.stderr"
status=$?
set -e
printf '%s\n' "$status" > "$out/official.exit"
cat "$out/official.stdout" "$out/official.stderr"
# Complete actual runtime, even when any corrected command is nonzero.
tests=(r88_scale_identity_overflow r88_scale_identity_negative_w r88_projective_w_overflow r88_projective_w_underflow r88_affine_cancel_overflow r88_projective_w_lost_one r88_retained_ordinary_and_signed_zero_values r88_retained_true_zero_unresolved_and_invalid_denials)
for profile in debug release; do
  flags=()
  if [ "$profile" = release ]; then flags=(--release); fi
  for name in "${tests[@]}"; do
    capture "$profile-$name" cargo test --locked --all-features -p tria "${flags[@]}" --test r88_homogeneous_point "$name" -- --exact --nocapture --test-threads=1
  done
  capture "$profile-numerics" cargo test --locked -p tria-math "${flags[@]}" --test numerics -- --nocapture --test-threads=1
  capture "$profile-mat4" cargo test --locked -p tria-math "${flags[@]}" --lib mat4::tests:: -- --nocapture --test-threads=1
  capture "$profile-aabb" cargo test --locked -p tria-geometry "${flags[@]}" --lib aabb::tests:: -- --nocapture --test-threads=1
done
capture verify python3 -B "$here/verify.py" "$out" "$prior"
test "$(cat "$out/verify.exit")" = 0
