#!/usr/bin/env bash
# Exact source-locked legacy-only actual runner. Root owns hosted dispatch.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
: "${RUNNER_TEMP:?}"
: "${R81_GPU_CANONICAL:?}"
: "${R81_GPU_CANONICAL_TREE:?}"
accepted=32835f0edf17eb1a71c06105e9f91d9aaa6988f6
accepted_tree=aa8c62c586e302ab0bf677187e331edd0d0d49ce
out="$RUNNER_TEMP/r81-old-gpu-point-shadow-face-proof"
test ! -e "$out"
mkdir -p "$out/raw"
finish() {
    local rc=$?
    trap - EXIT
    printf '%s\n' "$rc" > "$out/runner.exit"
    python3 - "$out" <<'PY'
from pathlib import Path
import hashlib, sys
root = Path(sys.argv[1])
files = sorted(p for p in root.rglob("*") if p.is_file())
assert all(not p.is_symlink() for p in files)
(root / "MANIFEST.sha256").write_text("".join(
    hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.relative_to(root).as_posix() + "\n"
    for p in files if p.name != "MANIFEST.sha256"))
PY
    exit "$rc"
}
trap finish EXIT
git cat-file -p HEAD > "$out/helper.commit"
git cat-file -p "$R81_GPU_CANONICAL" > "$out/canonical.commit"
git cat-file -p "$accepted" > "$out/accepted.commit"
test "$(sed -n '/^parent /p' "$out/helper.commit")" = "parent $R81_GPU_CANONICAL"
test "$(sed -n '/^tree /p' "$out/canonical.commit")" = "tree $R81_GPU_CANONICAL_TREE"
test "$(sed -n '/^parent /p' "$out/canonical.commit")" = "parent $accepted"
test "$(sed -n '/^tree /p' "$out/accepted.commit")" = "tree $accepted_tree"
git diff --name-only "$R81_GPU_CANONICAL" HEAD > "$out/helper-paths.txt"
while IFS= read -r path; do
    case "$path" in
        .github/workflows/ci.yml|.github/workflows/r81-*|scripts/r81-*) ;;
        *) echo "unexpected helper source path: $path" >&2; exit 1;;
    esac
done < "$out/helper-paths.txt"
pin=scripts/r81-point-shadow-face-batches-old/source.sha256
cp "$pin" "$out/source.sha256"
sha256sum -c "$pin" | tee "$out/source-pins.log"
rustc -Vv | tee "$out/rustc.txt"
grep -Fx 'release: 1.101.0' "$out/rustc.txt"
cargo -V | tee "$out/cargo.txt"
uname -a | tee "$out/uname.txt"
dpkg-query -W -f='${binary:Package}\t${Version}\n' libvulkan1 mesa-vulkan-drivers vulkan-tools \
    | tee "$out/dpkg.txt"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' | sort)
test "${#icds[@]}" -eq 1
export VK_ICD_FILENAMES="${icds[0]}"
export VK_DRIVER_FILES="${icds[0]}"
export WGPU_BACKEND=vulkan
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r81-point-shadow-face-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$out/icd.path"
cp "$VK_ICD_FILENAMES" "$out/icd.json"
sha256sum "$VK_ICD_FILENAMES" | tee "$out/icd.source.sha256"
vulkaninfo --summary > "$out/vulkaninfo.txt" 2>&1
python3 scripts/r81-point-shadow-face-batches/verify.py --self-test | tee "$out/pure.log"
export TRIA_R81_POINT_SHADOW_PHASE=legacy
export TRIA_R81_POINT_SHADOW_EVIDENCE="$out/raw"
test_name=gpu::r81_point_shadow_face_tests::r81_actual_point_shadow_face_batches
set +e
cargo test --locked --all-features --manifest-path crates/tria-wgpu/Cargo.toml --lib "$test_name" -- --ignored --exact --test-threads=1 --nocapture > "$out/test.log" 2>&1
test_rc=$?
set -e
printf '%s\n' "$test_rc" > "$out/test.exit"
cat "$out/test.log"
python3 scripts/r81-point-shadow-face-batches/verify.py --phase legacy --log "$out/test.log" --exit "$test_rc" --raw "$out/raw" --out "$out/verified.json" | tee "$out/guard.log"
