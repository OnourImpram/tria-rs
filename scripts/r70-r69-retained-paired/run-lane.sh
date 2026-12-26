#!/usr/bin/env bash
# Strict same-runner R69 retained software Vulkan pair; no primary R70 or other scopes rerun.
set -euo pipefail
test "$#" -eq 1
ROOT=$(pwd -P); H=$(realpath scripts/r70-r69-retained-paired); E=$(realpath -m "$1")
test ! -e "$E"; mkdir -p "$E/old-raw" "$E/current-raw"
finish() {
    local status=$?; trap - EXIT; set +e
    python3 -B "$H/verify-manifest.py" --root "$E" --source "$ROOT" --out "$E/scope-manifest.json"
    local proof=$?; if [[ "$status" != 0 ]]; then exit "$status"; fi; exit "$proof"
}
trap finish EXIT
capture() {
    local stem=$1 rc; shift; set +e; "$@" > "$E/$stem.log" 2>&1; rc=$?; set -e
    printf '%s\n' "$rc" > "$E/$stem.exit"; printf 'R70_R69_PAIRED_COMMAND %s exit=%s\n' "$stem" "$rc"; tail -4 "$E/$stem.log" || true
}
: "${GITHUB_SHA:?}" "${RUNNER_TEMP:?}"
OLD=042bf7c56f2f27e3ab9621a4dc979e3dc6dccc7f; CURRENT=f184a1015109a2084a1bac33cc34e37d2efdce84; TREE=9cb4c6dbaabda2939f5c74d997570e00cfc91e73
printf 'helper=%s\nhelperTree=%s\nproduct=%s\nproductTree=%s\n' "$GITHUB_SHA" "$(git rev-parse "$GITHUB_SHA^{tree}")" "$CURRENT" "$TREE" > "$E/expected-source.txt"
printf 'helper=%s\nhelperTree=%s\nproduct=%s\nproductTree=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse 'HEAD^{tree}')" "$(git rev-parse HEAD^)" "$(git rev-parse 'HEAD~1^{tree}')" > "$E/source-identity.txt"
cmp "$E/expected-source.txt" "$E/source-identity.txt"; test -z "$(git status --porcelain)"
cp "$H/source-pins.json" "$E/source-pins.json"; sha256sum "$H/anchor-map.json" | cut -d' ' -f1 > "$E/anchor-map.sha256"
python3 -B - "$H" "$ROOT" <<'PY'
import runpy,sys
from pathlib import Path
h,root=map(Path,sys.argv[1:]);r=runpy.run_path(str(h/'verify-paired.py'));r['sources'](root);assert r['sha']((h/'anchor-map.json').read_bytes())==r['ANCHOR_SHA']
PY
WORK="$RUNNER_TEMP/r70-r69-paired-work"; test ! -e "$WORK"; mkdir "$WORK"
git worktree add --detach "$WORK/old" "$OLD"; git worktree add --detach "$WORK/current" "$CURRENT"
for arm in old current; do
    git -C "$WORK/$arm" rev-parse HEAD 'HEAD^{tree}' > "$E/$arm-source.txt"
    git -C "$WORK/$arm" ls-tree -r HEAD > "$E/$arm-inventory.txt"
    git -C "$WORK/$arm" status --porcelain --untracked-files=no > "$E/$arm-status.txt"; test ! -s "$E/$arm-status.txt"
done
cmp "$WORK/old/crates/tria-wgpu/Cargo.lock" "$WORK/current/crates/tria-wgpu/Cargo.lock"
cmp "$WORK/old/crates/tria-wgpu/tests/r69_gpu_baked_lightmap_desired.rs" "$WORK/current/crates/tria-wgpu/tests/r69_gpu_baked_lightmap_desired.rs"
cmp "$WORK/old/crates/tria-wgpu/tests/r69_gpu_baked_lightmap_support/mod.rs" "$WORK/current/crates/tria-wgpu/tests/r69_gpu_baked_lightmap_support/mod.rs"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1 && test -f "${icds[0]}"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/icd-path.txt"; sha256sum "$VK_ICD_FILENAMES" > "$E/icd.sha256"; cp "$VK_ICD_FILENAMES" "$E/icd.json"
rustc +1.101.0 -Vv > "$E/rustc.txt"; cargo +1.101.0 -V > "$E/cargo.txt"; dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa.txt"; lscpu > "$E/cpu.txt"
for arm in old current; do
    export CARGO_TARGET_DIR="$WORK/target-$arm" XDG_RUNTIME_DIR="$WORK/xdg-$arm"; mkdir -m 700 "$XDG_RUNTIME_DIR"
    cd "$WORK/$arm"
    capture "$arm" env -u TRIA_R69_EXPECT_OLD_RED TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE="$E/$arm-raw" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r69_gpu_baked_lightmap_desired r69_gpu_baked_lightmap_desired -- --ignored --exact --nocapture --test-threads=1
    git status --porcelain --untracked-files=no > "$E/$arm-status-after.txt"
done
cd "$ROOT"
capture guard python3 -B "$H/verify-paired.py" --root "$E" --source "$ROOT" --out "$E/paired-verified.json"
printf 'R70_R69_PAIRED old=%s current=%s guard=%s\n' "$(cat "$E/old.exit")" "$(cat "$E/current.exit")" "$(cat "$E/guard.exit")" | tee "$E/terminal.txt"
for n in old current guard; do test "$(cat "$E/$n.exit")" = 0; done
