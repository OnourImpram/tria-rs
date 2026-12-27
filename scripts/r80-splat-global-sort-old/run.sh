#!/usr/bin/env bash
# Exact source-locked legacy-only actual runner. Root owns hosted dispatch.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
: "${RUNNER_TEMP:?}"
: "${R80_GPU_CANONICAL:?}"
: "${R80_GPU_CANONICAL_TREE:?}"
accepted=aee7c37ea6ec578dee799097fe0ab5b569d3ded1
accepted_tree=d8b9a8181076afda566c9b29bdca7289424b5d82
out="$RUNNER_TEMP/r80-old-gpu-splat-sort-proof"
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
git cat-file -p "$R80_GPU_CANONICAL" > "$out/canonical.commit"
git cat-file -p "$accepted" > "$out/accepted.commit"
test "$(sed -n '/^parent /p' "$out/helper.commit")" = "parent $R80_GPU_CANONICAL"
test "$(sed -n '/^tree /p' "$out/canonical.commit")" = "tree $R80_GPU_CANONICAL_TREE"
test "$(sed -n '/^parent /p' "$out/canonical.commit")" = "parent $accepted"
test "$(sed -n '/^tree /p' "$out/accepted.commit")" = "tree $accepted_tree"
git diff --name-only "$R80_GPU_CANONICAL" HEAD > "$out/helper-paths.txt"
while IFS= read -r path; do
    case "$path" in
        .github/workflows/ci.yml|.github/workflows/r80-*|scripts/r80-*) ;;
        *) echo "unexpected helper source path: $path" >&2; exit 1;;
    esac
done < "$out/helper-paths.txt"
pin=scripts/r80-splat-global-sort-old/source.sha256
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
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r80-splat-sort-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$out/icd.path"
cp "$VK_ICD_FILENAMES" "$out/icd.json"
sha256sum "$VK_ICD_FILENAMES" | tee "$out/icd.source.sha256"
vulkaninfo --summary > "$out/vulkaninfo.txt" 2>&1
python3 scripts/r80-splat-global-sort/verify.py --selftest | tee "$out/pure.log"
export TRIA_R80_SPLAT_SORT_PHASE=legacy
export TRIA_R80_SPLAT_SORT_EVIDENCE="$out/raw"
test_name=scene::r80_splat_sort_tests::r80_actual_single_perspective_splat_global_sort
set +e
cargo test --locked --all-features --manifest-path crates/tria-wgpu/Cargo.toml --lib "$test_name" -- --ignored --exact --test-threads=1 --nocapture > "$out/test.log" 2>&1
test_rc=$?
set -e
printf '%s\n' "$test_rc" > "$out/test.exit"
cat "$out/test.log"
python3 scripts/r80-splat-global-sort/verify.py --phase legacy --log "$out/test.log" --exit-file "$out/test.exit" --raw-dir "$out/raw" --out "$out/verified.json" | tee "$out/guard.log"
