#!/usr/bin/env bash
# R85 explicitly scoped old canonical proof, hosted disposable checkout only.
set -euo pipefail
: "${R85_ACCEPTED_SHA:?}" "${R85_ACCEPTED_TREE:?}" "${R85_CANONICAL_SHA:?}" "${R85_CANONICAL_TREE:?}"
: "${RUSTUP_TOOLCHAIN:?}"
test "${RUSTUP_TOOLCHAIN}" = 1.101.0
export WGPU_BACKEND=vulkan
export VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.x86_64.json
export XDG_RUNTIME_DIR="${RUNNER_TEMP:?}/r85-xdg"
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"
out="${GITHUB_WORKSPACE:?}/dist/r85-old-gpu-ibl-yaw-proof"
mkdir -p "$out/raw"
script_dir=scripts/r85-gpu-ibl-yaw-old
gpu=crates/tria-wgpu/src/gpu.rs
test -f "$VK_ICD_FILENAMES"
root_before="$(git rev-parse HEAD)"
test "$(git rev-parse HEAD^)" = "$R85_CANONICAL_SHA"
test "$(git show -s --format=%T "$R85_CANONICAL_SHA")" = "$R85_CANONICAL_TREE"
test "$(git cat-file -p "$R85_CANONICAL_SHA" | sed -n 's/^parent //p')" = "$R85_ACCEPTED_SHA"
test "$(git show -s --format=%T "$R85_ACCEPTED_SHA")" = "$R85_ACCEPTED_TREE"
test -z "$(git status --porcelain --untracked-files=no)"
sha256sum -c "$script_dir/source.sha256" | tee "$out/source-check.log"
python3 "$script_dir/verify-closure.py" --manifest "$script_dir/closure.sha256" --canonical "$R85_CANONICAL_SHA" --canonical-tree "$R85_CANONICAL_TREE" --helper "$root_before" > "$out/closure-check.json"
{
  printf 'helper=%s\ncanonical=%s\ncanonical_tree=%s\naccepted=%s\naccepted_tree=%s\n' "$root_before" "$R85_CANONICAL_SHA" "$R85_CANONICAL_TREE" "$R85_ACCEPTED_SHA" "$R85_ACCEPTED_TREE"
  git show -s --format='%H %T %P' HEAD
  git show -s --format='%H %T %P' "$R85_CANONICAL_SHA"
  rustc -Vv
  cargo -V
  uname -a
  printf 'ICD=%s\n' "$VK_ICD_FILENAMES"
  sha256sum "$VK_ICD_FILENAMES"
  dpkg-query -W mesa-vulkan-drivers libvulkan1 vulkan-tools
  vulkaninfo --summary
} >"$out/environment.log" 2>&1
restore_source() {
  git show "$R85_CANONICAL_SHA:$gpu" > "$gpu"
  sha256sum -c "$script_dir/source.sha256" > "$out/restored-source-check.log"
  python3 "$script_dir/verify-closure.py" --manifest "$script_dir/closure.sha256" --canonical "$R85_CANONICAL_SHA" --canonical-tree "$R85_CANONICAL_TREE" --helper "$root_before" > "$out/restored-closure-check.json"
}
finish() {
  local s=$?
  trap - EXIT
  restore_source || s=1
  printf '%s\n' "$s" > "$out/runner.status"
  (cd "$out" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
  exit "$s"
}
trap finish EXIT
cargo_args=(test --locked --manifest-path crates/tria-wgpu/Cargo.toml --lib)
set +e
cargo "${cargo_args[@]}" --no-run > "$out/compile.log" 2>&1
compile=$?
set -e
printf '%s\n' "$compile" > "$out/compile.status"
test "$compile" = 101
# Exact narrow old runtime overlay ONLY for the desired test registration.
# The missing API compile above used the immutable canonical source; neither the
# old ordinary body, upload observer nor desired source file is altered.
python3 - "$gpu" <<'PY'
import hashlib,sys
from pathlib import Path
p=Path(sys.argv[1]); b=p.read_bytes()
def sha(x): return hashlib.sha256(x).hexdigest()
assert sha(b)=="fec9875bfc1f29d5c176b02452d0bbdbf4027125465832b3478fe4a746fb12ec"
block=b'\n#[cfg(all(test, not(target_arch = "wasm32")))]\n#[path = "r85_ibl_yaw_desired.rs"]\nmod r85_ibl_yaw_desired;\n'
assert b.endswith(block) and b.count(block)==1
o=b.removesuffix(block)
assert sha(o)=="73e1e7de5771f6bb434773a980f3a9f858dc7131d729d4580268f5fb068f0a43"
p.write_bytes(o)
print("R85_OLD_RUNTIME_OVERLAY only desired registration removed",sha(o))
PY
sha256sum "$gpu" > "$out/overlay.sha256"
set +e
TRIA_R85_EXPECT_OLD_RED=1 TRIA_R85_GPU_IBL_EVIDENCE="$out/raw" cargo "${cargo_args[@]}" gpu::r85_ibl_yaw_legacy::r85_actual_ibl_yaw_legacy -- --ignored --exact --test-threads=1 --nocapture > "$out/runtime.log" 2>&1
runtime=$?
set -e
printf '%s\n' "$runtime" > "$out/runtime.status"
test "$runtime" = 101
restore_source
set +e
python3 "$script_dir/verify.py" --lane old-red --raw "$out/raw" --log "$out/runtime.log" --compile "$out/compile.log" --out "$out/verified.json" > "$out/guard.log" 2>&1
guard=$?
set -e
printf '%s\n' "$guard" > "$out/guard.status"
test "$guard" = 0
echo "R85 old expected red and healthy complete native proof admitted by guard"
