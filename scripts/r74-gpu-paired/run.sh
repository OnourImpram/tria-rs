#!/usr/bin/env bash
set -euo pipefail
test "$#" -eq 1
ROOT=$(git rev-parse --show-toplevel);cd "$ROOT";H="$ROOT/scripts/r74-gpu-paired";E=$(realpath -m "$1")
: "${GITHUB_SHA:?actual helper}" "${RUNNER_TEMP:?isolated hosted paths}"
OLD=e07e609f5d0769758332790dd75338ede0c32d44; NEW=a1af536bb0e7460c4c549290f3ada5e76ba1eecd
OS="$RUNNER_TEMP/r74-pair-old-source";NS="$RUNNER_TEMP/r74-pair-new-source";OT="$RUNNER_TEMP/r74-pair-old-target";NT="$RUNNER_TEMP/r74-pair-new-target"
for p in "$E" "$OS" "$NS" "$OT" "$NT"; do test ! -e "$p";done
mkdir -p "$E";mkdir "$E/old-lut-raw" "$E/new-lut-raw" "$E/old-r69-raw" "$E/new-r69-raw"
manifest(){ (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS); }
trap manifest EXIT
capture(){ local n=$1 rc;shift;set +e; "$@" > "$E/$n.log" 2>&1;rc=$?;set -e;printf '%s\n' "$rc" > "$E/$n.exit";printf 'R74_PAIRED_COMMAND %s exit=%s\n' "$n" "$rc";tail -5 "$E/$n.log" || true; }
{
 test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
 test "$(git show -s --format=%P HEAD)" = "$NEW"
 test "$(git rev-parse "$NEW^{tree}")" = fd0145f132777c4c2d24d4f420025b2bc54166bb
 test "$(git show -s --format=%P "$NEW")" = 6f15e4dea7ad8d608b6935cd8d6244b173b7b95a
 test "$(git show -s --format=%P 6f15e4dea7ad8d608b6935cd8d6244b173b7b95a)" = "$OLD"
 test "$(git rev-parse "$OLD^{tree}")" = 32a0ee4ea8d6f250cf54d039f27f6b65032ab0e5
 test "$(git show -s --format=%P "$OLD")" = 5e122ade9efb7abe5ef9bd2a938e724250654223
 git show -s --format='%H %T %P' HEAD "$NEW" 6f15e4dea7ad8d608b6935cd8d6244b173b7b95a "$OLD" 5e122ade9efb7abe5ef9bd2a938e724250654223
 git diff --name-only "$NEW" HEAD | while IFS= read -r f;do case "$f" in .github/workflows/*|scripts/r74-*) ;; *) echo "unexpected helper path $f" >&2;exit 1;;esac;done
 test -z "$(git status --porcelain)"
 sha256sum -c "$H/helper-pins.sha256"
 test "${RUSTUP_TOOLCHAIN:-}" = 1.101.0 && test "${WGPU_BACKEND:-}" = vulkan
 rustc --version --verbose;cargo --version;uname -m
 test -f "${VK_ICD_FILENAMES:?actual lvp ICD required}"
 case "${VK_ICD_FILENAMES##*/}" in lvp_icd*.json) ;; *) exit 1;; esac
 printf 'ICD_SHA256=';sha256sum "$VK_ICD_FILENAMES"
 dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri
 git worktree add --detach "$OS" "$OLD"
 git worktree add --detach "$NS" "$NEW"
} > "$E/source-and-tools.log" 2>&1
cp "$H/helper-pins.sha256" "$E/helper-pins.sha256"
capture source-check python3 -B "$H/verify-source.py" --old "$OS" --new "$NS" --out "$E/source-verified.json"
test "$(cat "$E/source-check.exit")" = 0
export CARGO_TERM_COLOR=never CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 MESA_SHADER_CACHE_DISABLE=true
# Separate source, fresh build targets and separate actual processes. Same
# runner, Rust, ICD and settings; sequential and no competing GPU process.
oldrun(){ (cd "$OS";export CARGO_TARGET_DIR="$OT"; "$@"); }
newrun(){ (cd "$NS";export CARGO_TARGET_DIR="$NT"; "$@"); }
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture old-lut oldrun env TRIA_R74_GPU_DISPLAY_LUT_EVIDENCE="$E/old-lut-raw" "${P[@]}" --test r74_gpu_display_lut_legacy r74_gpu_display_lut_legacy -- --ignored --exact --nocapture --test-threads=1
capture old-r69 oldrun env TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE="$E/old-r69-raw" "${P[@]}" --test r69_gpu_baked_lightmap_desired r69_gpu_baked_lightmap_desired -- --ignored --exact --nocapture --test-threads=1
capture new-lut newrun env TRIA_R74_GPU_DISPLAY_LUT_EVIDENCE="$E/new-lut-raw" "${P[@]}" --test r74_gpu_display_lut_desired r74_gpu_display_lut_desired -- --ignored --exact --nocapture --test-threads=1
capture new-r69 newrun env TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE="$E/new-r69-raw" "${P[@]}" --test r69_gpu_baked_lightmap_desired r69_gpu_baked_lightmap_desired -- --ignored --exact --nocapture --test-threads=1
capture pair-guard python3 -B "$H/verify-pair.py" --root "$E" --out "$E/paired-verified.json"
for n in source-check old-lut old-r69 new-lut new-r69 pair-guard;do printf '%s=%s\n' "$n" "$(cat "$E/$n.exit")";done | tee "$E/terminal.txt"
test "$(cat "$E/old-lut.exit")" = 101
for n in source-check old-r69 new-lut new-r69 pair-guard;do test "$(cat "$E/$n.exit")" = 0;done
