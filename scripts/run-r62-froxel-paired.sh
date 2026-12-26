#!/usr/bin/env bash
# R62 exact focused native same-runner Froxel pair; no product changes.
set -euo pipefail
ROOT=$(git rev-parse --show-toplevel)
E=$(realpath -m "${1:?fresh evidence folder}")
test ! -e "$E"; mkdir -p "$(dirname "$E")"; mkdir "$E"
OLD=5869081a3e00c7a9fe4f89b819024161801bd127
OLD_TREE=ae1bf4342da23f8cc9af70f2772cb6d97d9d07ed
OLD_DERIVED_TREE=9f81d70550c97102d3c39e8c0c5da03750010822
NEW=82f1f52c262b58d1f0eb31b8d57804b1e645d474
NEW_TREE=48da18dac023c55d76b5418e869b3741b6320124
FIXTURE=crates/tria-wgpu/tests/r62_orthographic_froxel.rs
FIXTURE_BLOB=6893901994244a46ceae89f257237ef5cdb7d12c
FIXTURE_SHA=8c532ef4d6f2676d802786b71566ba7862e5befb711a39466c6dcbf587c12ae6
OLD_FIXTURE_BLOB=b188bd7be2aeba8a3582ef7d720da3dc8819ab88
GUARD=scripts/verify-r62-orthographic-froxel.py
GUARD_SHA=89a73c219c29be32c59a4271a99442c0a4ea59f99053bb14eaa5d9512b2ab99e
# The helper is an immutable child of the exact current normalized source.
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git rev-parse HEAD^)" = "$NEW"
test "$(git rev-parse "$NEW^{tree}")" = "$NEW_TREE"
test -z "$(git status --porcelain --untracked-files=no)"
git cat-file -e "$OLD^{commit}" || git fetch --no-tags origin "$OLD"
test "$(git rev-parse "$OLD^{tree}")" = "$OLD_TREE"
test "$(git rev-parse "$OLD:$FIXTURE")" = "$OLD_FIXTURE_BLOB"
test "$(git rev-parse "$NEW:$FIXTURE")" = "$FIXTURE_BLOB"
test "$(git show "$NEW:$FIXTURE" | sha256sum | cut -d' ' -f1)" = "$FIXTURE_SHA"
for source in "$OLD" "$NEW"; do
  test "$(git show "$source:$GUARD" | sha256sum | cut -d' ' -f1)" = "$GUARD_SHA"
done
test -z "$(git diff --name-only "$OLD" "$NEW" -- '*Cargo.lock' '*Cargo.toml')"
W="${RUNNER_TEMP:?}/r62-froxel-paired"
mkdir "$W"
git worktree add --detach "$W/old" "$OLD"
git worktree add --detach "$W/new" "$NEW"
git -C "$W/old" checkout "$NEW" -- "$FIXTURE"
test "$(git -C "$W/old" diff --cached --name-status HEAD)" = "$(printf 'M\t%s' "$FIXTURE")"
git -C "$W/old" diff --quiet
test "$(git -C "$W/old" write-tree)" = "$OLD_DERIVED_TREE"
test "$(git -C "$W/new" rev-parse HEAD)" = "$NEW"
test -z "$(git -C "$W/new" status --porcelain --untracked-files=no)"
for arm in old new; do
  test "$(sha256sum "$W/$arm/$FIXTURE" | cut -d' ' -f1)" = "$FIXTURE_SHA"
  test "$(sha256sum "$W/$arm/$GUARD" | cut -d' ' -f1)" = "$GUARD_SHA"
done
printf 'helper=%s\nhelper_tree=%s\nold=%s\nold_tree=%s\nold_derived_tree=%s\nnew=%s\nnew_tree=%s\nfixture=%s\nfixture_blob=%s\nfixture_sha256=%s\nold_fixture_blob=%s\nguard_sha256=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$OLD" "$OLD_TREE" "$OLD_DERIVED_TREE" "$NEW" "$NEW_TREE" "$FIXTURE" "$FIXTURE_BLOB" "$FIXTURE_SHA" "$OLD_FIXTURE_BLOB" "$GUARD_SHA" > "$E/source-pin.txt"
git -C "$W/old" diff --cached --name-status > "$E/old-overlay.txt"
git -C "$W/new" status --porcelain --untracked-files=no > "$E/new-checkout-before.txt"
rustc +1.101.0 -Vv > "$E/rustc.txt"
cargo +1.101.0 -V > "$E/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa-packages.txt"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$W/xdg";mkdir -m 700 "$XDG_RUNTIME_DIR"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
printf 'WGPU_BACKEND=%s\nMESA_SHADER_CACHE_DISABLE=%s\nVK_ICD_FILENAMES=%s\n' "$WGPU_BACKEND" "$MESA_SHADER_CACHE_DISABLE" "$VK_ICD_FILENAMES" > "$E/adapter-environment.txt"
capture() {
  local path=$1;shift
  local rc
  set +e; "$@" > "$path.log" 2>&1; rc=$?; set -e
  printf '%s\n' "$rc" > "$path.exit"
  printf 'R62_FROXEL_PAIR %s exit=%s\n' "$(basename "$path")" "$rc"
  tail -5 "$path.log" || true
}
capture "$E/fetch" cargo +1.101.0 fetch --locked --manifest-path "$W/new/crates/tria-wgpu/Cargo.toml"
test "$(cat "$E/fetch.exit")" = 0
for arm in old new; do
  D="$E/$arm";mkdir -p "$D/raw"
  export CARGO_TARGET_DIR="$W/target-$arm"
  P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r62_orthographic_froxel)
  if [[ $arm = old ]]; then phase=red; expected=101; else phase=green; expected=0; fi
  pushd "$W/$arm" >/dev/null
  # Separate real compiled trees/targets, shared pinned registry and same Vulkan ICD.
  capture "$D/pure" "${P[@]}" orthographic_froxel_parallel_geometry_and_optical_oracle -- --exact --nocapture --test-threads=1
  test "$(cat "$D/pure.exit")" = 0
  capture "$D/actual" env TRIA_R62_FROXEL_RAW="$D/raw" "${P[@]}" actual_orthographic_froxel_parallel_directions_and_world_origins -- --ignored --exact --nocapture --test-threads=1
  capture "$D/guard" python3 -B "$GUARD" --raw "$D/raw" --log "$D/actual.log" --exit-file "$D/actual.exit" --expect "$phase" --out "$D/verified.json"
  test "$(cat "$D/actual.exit")" = "$expected"; test "$(cat "$D/guard.exit")" = 0
  popd >/dev/null
done
# Exact old overlay and current source preserved after both executions.
test "$(git -C "$W/old" diff --cached --name-status HEAD)" = "$(printf 'M\t%s' "$FIXTURE")"
git -C "$W/old" diff --quiet
test "$(git -C "$W/old" write-tree)" = "$OLD_DERIVED_TREE"
git -C "$W/old" diff --cached --name-status > "$E/old-overlay-after.txt"
git -C "$W/new" status --porcelain --untracked-files=no > "$E/new-checkout-after.txt"
test ! -s "$E/new-checkout-after.txt"
test -z "$(git status --porcelain --untracked-files=no)"
capture "$E/pair" python3 -B "$ROOT/scripts/verify-r62-froxel-paired.py" --old "$E/old" --new "$E/new" --map "$ROOT/scripts/r62-froxel-paired-cross-original-map.json" --out "$E/paired-verified.json"
test "$(cat "$E/pair.exit")" = 0
printf 'R62_FROXEL_SAME_RUNNER_AND_HISTORICAL_REPRODUCTION_EXACT\n' > "$E/terminal.txt"
