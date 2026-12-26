#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?fresh evidence path}")
test ! -e "$E"
mkdir -p "$(dirname "$E")"; mkdir "$E"
H=$(realpath scripts/r65-ssao-pair)
old=22c2d1e88d75e8ddbb6477cce8add9b3a9d62b3b
old_tree=932a4155d861d4b64e1c8369b5b5869dfced3be6
new=a413028575a6746786b2f58a7a7b0e30997cc143
new_tree=150c20bfe1cd77ff850ffa0acf218b825c47d3b3
test "$(git rev-parse HEAD^)" = "$new"
test "$(git rev-parse "$old^{tree}")" = "$old_tree"
test "$(git rev-parse "$new^{tree}")" = "$new_tree"
test -z "$(git status --porcelain --untracked-files=no)"
git rev-parse HEAD HEAD^{tree} HEAD^ 'HEAD~1^{tree}' > "$E/helper-source.txt"
git diff --name-status "$old" "$new" > "$E/old-new-paths.txt"
# Separate detached, unedited source trees and clean independent target dirs.
base="${RUNNER_TEMP:?}/r65-ssao-pair-old-src"; candidate="$RUNNER_TEMP/r65-ssao-pair-new-src"
test ! -e "$base"; test ! -e "$candidate"
git worktree add --detach "$base" "$old"
git worktree add --detach "$candidate" "$new"
trap 'git worktree remove --force "$base"; git worktree remove --force "$candidate"' EXIT
mapfile -t paths < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#paths[@]}" -eq 1
export WGPU_BACKEND=vulkan VK_ICD_FILENAMES="${paths[0]}" VK_DRIVER_FILES="${paths[0]}" MESA_SHADER_CACHE_DISABLE=true
sha256sum "${paths[0]}" > "$E/vulkan-icd.sha256"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r65-ssao-pair-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
# Both worktrees must have identical checked lockfiles and fixtures.
(cd "$base"; sha256sum -c "$H/source.sha256" > "$E/old-source-check.txt")
(cd "$candidate"; sha256sum -c "$H/source.sha256" > "$E/new-source-check.txt")
cmp "$E/old-source-check.txt" "$E/new-source-check.txt"
# Ordinary locked fetch once; both isolated builds subsequently offline.
(cd "$candidate"; cargo +1.101.0 fetch --locked --manifest-path crates/tria-wgpu/Cargo.toml) > "$E/fetch.log" 2>&1
capture(){
    local d=$1 n=$2 rc;shift 2
    set +e; "$@" > "$d/$n.log" 2>&1; rc=$?; set -e
    printf '%s\n' "$rc" > "$d/$n.exit"
    printf 'R65_SSAO_PAIR_COMMAND %s %s exit=%s\n' "$(basename "$d")" "$n" "$rc"
    tail -5 "$d/$n.log" || true
}
arm(){
    local label=$1 src=$2 d="$E/$1"
    mkdir -p "$d/raw"
    (
      set -euo pipefail
      cd "$src"
      git rev-parse HEAD HEAD^{tree} > "$d/source-pin.txt"
      git status --porcelain --untracked-files=no > "$d/status-before.txt"
      test ! -s "$d/status-before.txt"
      sha256sum -c "$H/source.sha256" > "$d/source-check.txt"
      { rustc -Vv; cargo -V; rustfmt -V; } > "$d/toolchain.txt"
      dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$d/mesa-packages.txt"
      export CARGO_TARGET_DIR="$RUNNER_TEMP/r65-ssao-pair-$label-target"
      test ! -e "$CARGO_TARGET_DIR"
      P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r64_ssao_absent_depth)
      capture "$d" pure "${P[@]}" r64_ssao_absent_depth_analytic -- --exact --nocapture --test-threads=1
      capture "$d" actual env TRIA_R64_SSAO_RAW="$d/raw" "${P[@]}" actual_ssao_absent_depth_gpu -- --ignored --exact --nocapture --test-threads=1
      capture "$d" guard python3 -B scripts/verify-r64-ssao-absent-depth.py --scope gpu --expect green --raw "$d/raw" --log "$d/actual.log" --exit-file "$d/actual.exit" --pure-log "$d/pure.log" --pure-exit "$d/pure.exit" --out "$d/verified.json"
      git status --porcelain --untracked-files=no > "$d/status-after.txt"
      test ! -s "$d/status-after.txt"
      test "$(cat "$d/pure.exit")" = 0 && test "$(cat "$d/actual.exit")" = 0 && test "$(cat "$d/guard.exit")" = 0
    )
}
# Both arms retained even on an unexpected actual failure.
set +e
arm old "$base"; old_rc=$?
arm new "$candidate"; new_rc=$?
set -e
printf '%s\n' "$old_rc" > "$E/old-arm.status"
printf '%s\n' "$new_rc" > "$E/new-arm.status"
capture "$E" pair python3 -B "$H/verify-pair.py" --root "$E" --anchors "$H/exact-accepted-and-observed-anchors.json" --source-check "$H/source.sha256" --out "$E/paired.json"
test "$old_rc" = 0 && test "$new_rc" = 0 && test "$(cat "$E/pair.exit")" = 0
