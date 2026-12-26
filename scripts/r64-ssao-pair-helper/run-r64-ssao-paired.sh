#!/usr/bin/env bash
# R64 SSAO causal old/new pair: exact integrated product in both arms except two source blobs.
set -euo pipefail
E=$(realpath -m "${1:?fresh evidence directory}")
H=$(realpath "${2:-scripts/r64-ssao-pair-helper}")
repo=$(pwd -P)
product=72003b36bd787e7107dec0ed967811edd67bacb7
newtree=4a5025f4e07c590c831e125bd1fe5a1ebe01196f
oldbase=0ee78676809bbe507e9ff48d6924e01a017a0df1
oldtree=92e6edbe927374164dae5a7b0d96391f720713eb
test "$(git rev-parse "$product^{tree}")" = "$newtree"
test "$(git rev-parse "$oldbase^{tree}")" = f948f958f91e5d276e5efb52dd2dd5108f98a4da
test ! -e "$E"; mkdir -p "$E"
O="${RUNNER_TEMP:?}/r64-ssao-old-src"; N="$RUNNER_TEMP/r64-ssao-new-src"
test ! -e "$O"; test ! -e "$N"
git worktree add --detach "$O" "$product"
git worktree add --detach "$N" "$product"
git -C "$O" checkout "$oldbase" -- crates/tria-render/src/post.rs crates/tria-wgpu/shaders/post_v4.wgsl
test "$(git -C "$O" write-tree)" = "$oldtree"
test "$(git -C "$O" diff --cached --name-only)" = $'crates/tria-render/src/post.rs\ncrates/tria-wgpu/shaders/post_v4.wgsl'
test -z "$(git -C "$O" diff --name-only)"
test "$(git -C "$N" rev-parse HEAD)" = "$product"
test "$(git -C "$N" write-tree)" = "$newtree"
test -z "$(git -C "$N" status --porcelain)"
{
 printf 'accepted_old=%s\nproduct=%s\nold_derived_tree=%s\nnew_tree=%s\n' "$oldbase" "$product" "$oldtree" "$newtree"
 printf 'old_source_delta\n'; git -C "$O" diff --cached --name-status
 for arm in old new; do
   path=$O; [[ $arm == new ]] && path=$N
   for f in Cargo.lock crates/tria-wgpu/Cargo.lock crates/tria-render/src/post.rs crates/tria-wgpu/shaders/post_v4.wgsl crates/tria-render/tests/r64_ssao_absent_depth_support/mod.rs crates/tria-render/tests/r64_ssao_absent_depth.rs crates/tria-wgpu/tests/r64_ssao_absent_depth.rs scripts/verify-r64-ssao-absent-depth.py; do
      printf '%s %s %s\n' "$arm" "$f" "$(git -C "$path" hash-object "$f")"
   done
 done
} > "$E/source-pair.txt"
for f in Cargo.lock crates/tria-wgpu/Cargo.lock crates/tria-render/tests/r64_ssao_absent_depth_support/mod.rs crates/tria-render/tests/r64_ssao_absent_depth.rs crates/tria-wgpu/tests/r64_ssao_absent_depth.rs scripts/verify-r64-ssao-absent-depth.py; do cmp "$O/$f" "$N/$f"; done
test "$(git -C "$O" hash-object crates/tria-render/src/post.rs)" = 98ebbde9356a1a85d7b2fa064c60de90209600ed
test "$(git -C "$O" hash-object crates/tria-wgpu/shaders/post_v4.wgsl)" = 1a3c4967f6b1c4410515262083fa1a03298ac857
test "$(git -C "$N" hash-object crates/tria-render/src/post.rs)" = b6547c6f5169bb287a3c15c1de61fba3b3ac348f
test "$(git -C "$N" hash-object crates/tria-wgpu/shaders/post_v4.wgsl)" = 105dcdf45926106c49c482cb78768c6cbf19d192
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r64-ssao-pair-xdg"; mkdir -m 700 "$XDG_RUNTIME_DIR"
cat "$VK_ICD_FILENAMES" > "$E/vulkan-icd.json"
sha256sum "$VK_ICD_FILENAMES" > "$E/vulkan-icd.sha256"
rustc +1.101.0 -Vv > "$E/rustc.txt"
cargo +1.101.0 -V > "$E/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa.txt"
uname -a > "$E/kernel.txt"
grep -m1 '^model name' /proc/cpuinfo > "$E/cpu-model.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
( cd "$N"; cargo +1.101.0 fetch --locked --manifest-path crates/tria-wgpu/Cargo.toml --target x86_64-unknown-linux-gnu ) > "$E/fetch.log" 2>&1
printf '0\n' > "$E/fetch.exit"
capture(){
   local name=$1 rc; shift
   set +e; "$@" >"$D/$name.log" 2>&1; rc=$?; set -e
   printf '%s\n' "$rc" >"$D/$name.exit"
   printf 'R64_SSAO_PAIRED %s %s exit=%s\n' "$arm" "$name" "$rc"
   tail -4 "$D/$name.log" || true
}
for arm in old new; do
    src=$O; expect=red; [[ $arm == new ]] && { src=$N; expect=green; }
    export CARGO_TARGET_DIR="$RUNNER_TEMP/r64-ssao-$arm-target"; test ! -e "$CARGO_TARGET_DIR"
    D="$E/$arm"; mkdir -p "$D/raw"
    cd "$src"
    P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r64_ssao_absent_depth)
    capture pure "${P[@]}" r64_ssao_absent_depth_analytic -- --exact --nocapture --test-threads=1
    capture actual env TRIA_R64_SSAO_RAW="$D/raw" "${P[@]}" actual_ssao_absent_depth_gpu -- --ignored --exact --nocapture --test-threads=1
    capture guard python3 -B "$repo/scripts/verify-r64-ssao-absent-depth.py" --scope gpu --expect "$expect" --raw "$D/raw" --log "$D/actual.log" --exit-file "$D/actual.exit" --pure-log "$D/pure.log" --pure-exit "$D/pure.exit" --out "$D/verified.json"
done
cd "$repo"
arm=pair; D="$E"
capture paired python3 -B "$H/verify-r64-ssao-paired.py" --root "$E" --historical-old "$H/r64-ssao-baseline-raw.json" --historical-new "$H/r64-ssao-observed-new-raw.json" --out "$E/paired.json"
test "$(cat "$E/paired.exit")" = 0
