#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
here=scripts/r95-uniform-catmull-rom-corrected
out="$(pwd)/dist/r95-uniform-catmull-rom-corrected-proof"
test "$#" = 3
official="$1"
prior="$2"
owner="$3"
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
  printf 'R95_COMMAND_START %s\n' "$name"
  set +e
  "$@" 2>&1 | tee "$out/$name.log"
  codes=("${PIPESTATUS[@]}")
  set -e
  printf '%s\n' "${codes[0]}" > "$out/$name.exit"
  printf '%s\n' "${codes[1]}" > "$out/$name.tee.exit"
  printf 'R95_COMMAND_END %s actual=%s tee=%s\n' "$name" "${codes[0]}" "${codes[1]}"
  test "${codes[1]}" = 0
}
versions(){ rustc -Vv; cargo -V; rustfmt -V; cargo clippy -V; node --version; python3 --version; }
capture versions versions
test "$(cat "$out/versions.exit")" = 0
capture source python3 -B "$here/verify-source.py" "$prior"
test "$(cat "$out/source.exit")" = 0
capture oracle python3 -B "$here/historical/oracle.py" --fixture crates/tria/tests/r95_uniform_catmull_rom.rs
test "$(cat "$out/oracle.exit")" = 0
cmp "$here/historical/expected.json" "$out/oracle.log"
test -f "$official"
test "$(wc -c < "$official" | tr -d '[:space:]')" = 4490394
printf '%s  %s\n' 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9 "$official" | sha256sum --strict -c -
tmp="$(mktemp -d "${RUNNER_TEMP:-/tmp}/r95-uniform-curve-official.XXXXXX")"
tar -xzf "$official" -C "$tmp"
cp "$here/historical/official.mjs" "$tmp/official.mjs"
python3 -B "$here/historical/official-source.py" "$official" "$tmp" > "$out/official-source.json"
set +e
node "$tmp/official.mjs" > "$out/official.stdout" 2> "$out/official.stderr"
status=$?
set -e
printf '%s\n' "$status" > "$out/official.exit"
cat "$out/official.stdout" "$out/official.stderr"
test "$status" = 0
capture fetch cargo fetch --locked
test "$(cat "$out/fetch.exit")" = 0
for profile in debug release; do
  flags=()
  if [ "$profile" = release ]; then flags=(--release); fi
  capture "$profile-compile" cargo test --locked --offline --all-features -p tria "${flags[@]}" --test r95_uniform_catmull_rom --no-run
  test "$(cat "$out/$profile-compile.exit")" = 0
  capture "$profile-curve" cargo test --locked --offline --all-features -p tria "${flags[@]}" --test r95_uniform_catmull_rom -- --show-output --test-threads=1
  capture "$profile-plane" cargo test --locked --offline --all-features -p tria "${flags[@]}" --test r94_plane_finite -- --show-output --test-threads=1
  capture "$profile-mat4" cargo test --locked --offline --all-features -p tria "${flags[@]}" --test r93_mat4_product -- --show-output --test-threads=1
  capture "$profile-mat3" cargo test --locked --offline --all-features -p tria "${flags[@]}" --test r92_mat3_inverse -- --show-output --test-threads=1
  capture "$profile-look-at" cargo test --locked --offline --all-features -p tria "${flags[@]}" --test r91_look_at -- --show-output --test-threads=1
  capture "$profile-r90_bounding_sphere" cargo test --locked --offline --all-features -p tria "${flags[@]}" --test r90_bounding_sphere -- --show-output --test-threads=1
  capture "$profile-r89-quaternion" cargo test --locked --offline --all-features -p tria "${flags[@]}" --test r89_quaternion_rotation -- --show-output --test-threads=1
  capture "$profile-r88-homogeneous" cargo test --locked --offline --all-features -p tria "${flags[@]}" --test r88_homogeneous_point -- --show-output --test-threads=1
  capture "$profile-numerics" cargo test --locked --offline -p tria-math "${flags[@]}" --test numerics -- --show-output --test-threads=1
  capture "$profile-quat" cargo test --locked --offline -p tria-math "${flags[@]}" --lib quat::tests:: -- --show-output --test-threads=1
  capture "$profile-camera-lib" cargo test --locked --offline -p tria-camera "${flags[@]}" --lib -- --show-output --test-threads=1
  capture "$profile-camera-picking" cargo test --locked --offline -p tria-camera "${flags[@]}" --test picking -- --show-output --test-threads=1
  capture "$profile-camera-multiview" cargo test --locked --offline -p tria-camera "${flags[@]}" --test multiview -- --show-output --test-threads=1
  capture "$profile-v04" cargo test --locked --offline --all-features -p tria "${flags[@]}" --test v04_integration -- --show-output --test-threads=1
  for scene_test in hierarchy r54_duplicate_subtree r56_batch_reparent r56_batch_reparent_legacy; do
    capture "$profile-$scene_test" cargo test --locked --offline -p tria-scene "${flags[@]}" --test "$scene_test" -- --show-output --test-threads=1
  done
  for geometry_test in r80_sampled_tube_transport r82_path_extrusion_transport; do
    capture "$profile-$geometry_test" cargo test --locked --offline -p tria-geometry "${flags[@]}" --test "$geometry_test" -- --show-output --test-threads=1
  done
done
capture verify python3 -B "$here/verify.py" "$out" "$prior"
test "$(cat "$out/verify.exit")" = 0
