#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
here=scripts/r89-quaternion-corrected
out="$(pwd)/dist/r89-quaternion-corrected-proof"
test "$#" = 3
official="$1"
old="$2"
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
  printf 'R89_COMMAND_START %s\n' "$name"
  set +e
  "$@" 2>&1 | tee "$out/$name.log"
  codes=("${PIPESTATUS[@]}")
  set -e
  printf '%s\n' "${codes[0]}" > "$out/$name.exit"
  printf '%s\n' "${codes[1]}" > "$out/$name.tee.exit"
  printf 'R89_COMMAND_END %s actual=%s tee=%s\n' "$name" "${codes[0]}" "${codes[1]}"
  test "${codes[1]}" = 0
}
versions(){ rustc -Vv; cargo -V; rustfmt -V; cargo clippy -V; node --version; python3 --version; }
capture versions versions
test "$(cat "$out/versions.exit")" = 0
capture source python3 -B "$here/verify-current-source.py"
test "$(cat "$out/source.exit")" = 0
capture old-replay python3 -B "$here/verify-old-replay.py" "$old"
test "$(cat "$out/old-replay.exit")" = 0
capture oracle python3 -B "$here/previous/oracle.py"
test "$(cat "$out/oracle.exit")" = 0
cmp "$here/previous/expected.json" "$out/oracle.log"
test -f "$official"
test "$(wc -c < "$official" | tr -d '[:space:]')" = 4490394
printf '%s  %s\n' 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9 "$official" | sha256sum -c -
tmp="$(mktemp -d "${RUNNER_TEMP:-/tmp}/r89-quaternion-official.XXXXXX")"
tar -xzf "$official" -C "$tmp"
cp "$here/previous/official.mjs" "$tmp/official.mjs"
python3 -B "$here/previous/official-source.py" "$official" "$tmp" > "$out/official-source.json"
set +e
node "$tmp/official.mjs" > "$out/official.stdout" 2> "$out/official.stderr"
status=$?
set -e
printf '%s\n' "$status" > "$out/official.exit"
cat "$out/official.stdout" "$out/official.stderr"
capture fetch cargo fetch --locked
test "$(cat "$out/fetch.exit")" = 0
tests=(r89_z_half r89_x_half r89_negative_subnormal_y_half r89_cycle r89_negative_scaled_cycle r89_quarterish_x r89_quarterish_z r89_retained_finite_rotation_words r89_retained_overflow_unresolved_and_invalid_denials)
for profile in debug release; do
  flags=()
  if [ "$profile" = release ]; then flags=(--release); fi
  capture "$profile-compile" cargo test --locked --offline --all-features -p tria "${flags[@]}" --test r89_quaternion_rotation --no-run
  test "$(cat "$out/$profile-compile.exit")" = 0
  for name in "${tests[@]}"; do
    capture "$profile-$name" cargo test --locked --offline --all-features -p tria "${flags[@]}" --test r89_quaternion_rotation "$name" -- --exact --show-output --test-threads=1
  done
  capture "$profile-numerics" cargo test --locked --offline -p tria-math "${flags[@]}" --test numerics -- --show-output --test-threads=1
  capture "$profile-quat" cargo test --locked --offline -p tria-math "${flags[@]}" --lib quat::tests:: -- --show-output --test-threads=1
  capture "$profile-r88-homogeneous" cargo test --locked --offline --all-features -p tria "${flags[@]}" --test r88_homogeneous_point -- --show-output --test-threads=1
done
capture verify python3 -B "$here/verify-current.py" "$out"
test "$(cat "$out/verify.exit")" = 0
