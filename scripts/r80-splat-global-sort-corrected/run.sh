#!/usr/bin/env bash
# Source-locked corrected native proof. Root owns actual hosted execution.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
: "${RUNNER_TEMP:?}"
: "${R80_GPU_NORMALIZED:?}"
: "${R80_GPU_NORMALIZED_TREE:?}"
: "${R80_GPU_PREFORMAT:?}"
: "${R80_GPU_PREFORMAT_TREE:?}"
canonical=945b3df848d97765d74be01420bf1ff7710e8a65
canonical_tree=97136e91257989af5ece48be139bc3da79e54884
accepted=aee7c37ea6ec578dee799097fe0ab5b569d3ded1
accepted_tree=d8b9a8181076afda566c9b29bdca7289424b5d82
out="$RUNNER_TEMP/r80-gpu-splat-sort-corrected-proof"
prior="$RUNNER_TEMP/r80-gpu-splat-prior-original"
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
    for p in files if p != root / "MANIFEST.sha256"))
PY
    exit "$rc"
}
trap finish EXIT
git cat-file -p HEAD > "$out/helper.commit"
git cat-file -p "$R80_GPU_NORMALIZED" > "$out/normalized.commit"
git cat-file -p "$R80_GPU_PREFORMAT" > "$out/preformat.commit"
git cat-file -p "$canonical" > "$out/canonical.commit"
git cat-file -p "$accepted" > "$out/accepted.commit"
test "$(sed -n '/^parent /p' "$out/helper.commit")" = "parent $R80_GPU_NORMALIZED"
test "$(sed -n '/^tree /p' "$out/normalized.commit")" = "tree $R80_GPU_NORMALIZED_TREE"
test "$(sed -n '/^parent /p' "$out/normalized.commit")" = "parent $R80_GPU_PREFORMAT"
test "$(sed -n '/^tree /p' "$out/preformat.commit")" = "tree $R80_GPU_PREFORMAT_TREE"
test "$(sed -n '/^parent /p' "$out/preformat.commit")" = "parent $canonical"
test "$(sed -n '/^tree /p' "$out/canonical.commit")" = "tree $canonical_tree"
test "$(sed -n '/^parent /p' "$out/canonical.commit")" = "parent $accepted"
test "$(sed -n '/^tree /p' "$out/accepted.commit")" = "tree $accepted_tree"
git diff --name-only "$R80_GPU_NORMALIZED" HEAD > "$out/helper-paths.txt"
while IFS= read -r path; do
    case "$path" in
        .github/workflows/ci.yml|.github/workflows/r80-*|scripts/r80-*) ;;
        *) echo "unexpected helper source path: $path" >&2; exit 1;;
    esac
done < "$out/helper-paths.txt"
pin=scripts/r80-splat-global-sort-corrected/source.sha256
cp "$pin" "$out/source.sha256"
sha256sum -c "$pin" | tee "$out/source-pins.log"
# Adjacent retained controls are the unchanged previously tracked sources.
for path in crates/tria-wgpu/tests/r14_mixed_splats_gpu.rs crates/tria-wgpu/tests/r34_raw_splat_orthographic_zoom.rs crates/tria-wgpu/tests/r34_raw_splat_orthographic_boundaries.rs; do
    test "$(git rev-parse "$accepted:$path")" = "$(git rev-parse "HEAD:$path")"
done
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
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r80-splat-sort-corrected-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$out/icd.path"
cp "$VK_ICD_FILENAMES" "$out/icd.json"
sha256sum "$VK_ICD_FILENAMES" | tee "$out/icd.source.sha256"
vulkaninfo --summary > "$out/vulkaninfo.txt" 2>&1
# Archive complete downloaded prior members with the current proof, after
# verification of the exact old manifest; no re-execution of old native code.
test -d "$prior"
cp -a "$prior" "$out/old"
python3 scripts/r80-splat-global-sort-corrected/verify-old.py "$out/old" "$out/prior-verified.json" | tee "$out/prior-guard.log"
python3 scripts/r80-splat-global-sort/verify.py --selftest | tee "$out/pure.log"
python3 scripts/r80-splat-global-sort/verify.py --phase legacy --log "$out/old/test.log" --exit-file "$out/old/test.exit" --raw-dir "$out/old/raw" --out "$out/old-replayed.json" | tee "$out/old-replay.log"
cmp "$out/old/verified.json" "$out/old-replayed.json"
# Current actual legacy comparison depends on exactly the same software
# adapter/driver; the frozen guard independently checks actual three IDs.
cmp "$out/old/rustc.txt" "$out/rustc.txt"
cmp "$out/old/cargo.txt" "$out/cargo.txt"
cmp "$out/old/icd.json" "$out/icd.json"
cmp "$out/old/dpkg.txt" "$out/dpkg.txt"
export TRIA_R80_SPLAT_SORT_PHASE=desired
export TRIA_R80_SPLAT_SORT_EVIDENCE="$out/raw"
test_name=scene::r80_splat_sort_tests::r80_actual_single_perspective_splat_global_sort
set +e
cargo test --locked --all-features --manifest-path crates/tria-wgpu/Cargo.toml --lib "$test_name" -- --ignored --exact --test-threads=1 --nocapture > "$out/test.log" 2>&1
test_rc=$?
set -e
printf '%s\n' "$test_rc" > "$out/test.exit"
cat "$out/test.log"
python3 scripts/r80-splat-global-sort/verify.py --phase desired --log "$out/test.log" --exit-file "$out/test.exit" --raw-dir "$out/raw" --out "$out/verified.json" --prior "$out/old/verified.json" --prior-raw-dir "$out/old/raw" | tee "$out/guard.log"
unset TRIA_R80_SPLAT_SORT_EVIDENCE TRIA_R80_SPLAT_SORT_PHASE
export TRIA_R34_REQUIRE_SOFTWARE_VULKAN=1
run_adjacent() {
    local tag="$1" target="$2" name="$3" rc
    set +e
    cargo test --locked --all-features --manifest-path crates/tria-wgpu/Cargo.toml --test "$target" "$name" -- --ignored --exact --test-threads=1 --nocapture > "$out/$tag.log" 2>&1
    rc=$?
    set -e
    printf '%s\n' "$rc" > "$out/$tag.exit"
    cat "$out/$tag.log"
    test "$rc" -eq 0
}
run_adjacent r14-mixed r14_mixed_splats_gpu mixed_raw_projected_splats_use_the_same_depth_order_on_gpu
run_adjacent r34-zoom r34_raw_splat_orthographic_zoom gpu_raw_isotropic_splat_obeys_orthographic_zoom
run_adjacent r34-boundary r34_raw_splat_orthographic_boundaries gpu_orthographic_raw_splat_finite_and_flipped_bounds
python3 scripts/r80-splat-global-sort-corrected/verify-adjacent.py "$out" "$out/adjacent-verified.json" | tee "$out/adjacent-guard.log"
