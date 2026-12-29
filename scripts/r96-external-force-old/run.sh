#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
here=scripts/r96-external-force-old
out="$(pwd)/dist/r96-external-force-old-proof"
test "$#" = 1
owner="$1"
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
printf '%s  %s\n' "$owner" "$here/helper-pins.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$here/helper-pins.sha256"
capture(){
  local name="$1";shift
  local -a codes
  printf 'R96_COMMAND_START %s\n' "$name"
  set +e
  "$@" 2>&1 | tee "$out/$name.log"
  codes=("${PIPESTATUS[@]}")
  set -e
  printf '%s\n' "${codes[0]}" > "$out/$name.exit"
  printf '%s\n' "${codes[1]}" > "$out/$name.tee.exit"
  printf 'R96_COMMAND_END %s actual=%s tee=%s\n' "$name" "${codes[0]}" "${codes[1]}"
  test "${codes[1]}" = 0
}
versions(){ rustc -Vv; cargo -V; rustfmt -V; cargo clippy -V; python3 --version; }
capture versions versions
test "$(cat "$out/versions.exit")" = 0
capture source python3 -B "$here/verify-source.py"
test "$(cat "$out/source.exit")" = 0
capture oracle python3 -B "$here/oracle.py" --fixture crates/tria-physics/tests/r96_external_force_accumulation.rs
test "$(cat "$out/oracle.exit")" = 0
cmp "$here/expected.json" "$out/oracle.log"
capture fetch cargo fetch --locked
test "$(cat "$out/fetch.exit")" = 0
for profile in debug release; do
  flags=()
  if [ "$profile" = release ]; then flags=(--release); fi
  capture "$profile-compile" cargo test --locked --offline -p tria-physics "${flags[@]}" --test r96_external_force_accumulation --no-run
  test "$(cat "$out/$profile-compile.exit")" = 0
  capture "$profile-forces" cargo test --locked --offline -p tria-physics "${flags[@]}" --test r96_external_force_accumulation -- --show-output --test-threads=1
  test "$(cat "$out/$profile-forces.exit")" = 101
  for target in r73_offcenter_impulse_legacy r73_offcenter_impulse_desired r73_impulse_linear_supplement r26_joint_wake r19_capsule_inertia r16_mass_admission r9_sleep_audit; do
    capture "$profile-$target" cargo test --locked --offline -p tria-physics "${flags[@]}" --test "$target" -- --show-output --test-threads=1
    test "$(cat "$out/$profile-$target.exit")" = 0
  done
done
capture verify python3 -B "$here/verify.py" "$out"
test "$(cat "$out/verify.exit")" = 0
