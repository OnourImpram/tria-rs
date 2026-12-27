#!/usr/bin/env bash
# Actual corrected native scope only; exact admitted old artifact replay first.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
: "${RUNNER_TEMP:?}"
: "${R81_GPU_PRODUCT:?}"
: "${R81_GPU_PRODUCT_TREE:?}"
: "${R81_GPU_PREFORMAT:?}"
: "${R81_GPU_PREFORMAT_TREE:?}"
accepted=32835f0edf17eb1a71c06105e9f91d9aaa6988f6
accepted_tree=aa8c62c586e302ab0bf677187e331edd0d0d49ce
canonical=3c6b96eb204e0041b2ae92e89238d4cfae2fe370
canonical_tree=a4bc06de49527b4c6703930db4d67ff8a77d046b
legacy_helper=591544dec5ef0c00e8217c8f23aa8aef2d254480
legacy_helper_tree=bcac9cb614e3e101e07f66f4b85f2afd801afd9b
here=scripts/r81-point-shadow-face-batches-corrected
out="$RUNNER_TEMP/r81-gpu-point-shadow-face-corrected-proof"
prior="$RUNNER_TEMP/r81-gpu-point-shadow-face-old"
test ! -e "$out"
mkdir -p "$out/raw" "$out/adjacent/r51-raw" "$out/adjacent/images"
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
for entry in "helper:HEAD" "product:$R81_GPU_PRODUCT" "preformat:$R81_GPU_PREFORMAT" "canonical:$canonical" "accepted:$accepted"; do
    name=${entry%%:*}
    commit=${entry#*:}
    git cat-file -p "$commit" > "$out/$name.commit"
done
test "$(sed -n '/^parent /p' "$out/helper.commit")" = "parent $R81_GPU_PRODUCT"
test "$(sed -n '/^tree /p' "$out/product.commit")" = "tree $R81_GPU_PRODUCT_TREE"
test "$(sed -n '/^parent /p' "$out/product.commit")" = "parent $R81_GPU_PREFORMAT"
test "$(sed -n '/^tree /p' "$out/preformat.commit")" = "tree $R81_GPU_PREFORMAT_TREE"
test "$(sed -n '/^parent /p' "$out/preformat.commit")" = "parent $canonical"
test "$(sed -n '/^tree /p' "$out/canonical.commit")" = "tree $canonical_tree"
test "$(sed -n '/^parent /p' "$out/canonical.commit")" = "parent $accepted"
test "$(sed -n '/^tree /p' "$out/accepted.commit")" = "tree $accepted_tree"
git diff --name-only "$R81_GPU_PRODUCT" HEAD > "$out/helper-paths.txt"
while IFS= read -r path; do
    case "$path" in
        .github/workflows/ci.yml|.github/workflows/r81-*|scripts/r81-*) ;;
        *) echo "unexpected helper source path: $path" >&2; exit 1;;
    esac
done < "$out/helper-paths.txt"
cp "$here/source.sha256" "$out/source.sha256"
sha256sum -c "$here/source.sha256" | tee "$out/source-pins.log"
rustc -Vv | tee "$out/rustc.txt"
grep -Fx 'release: 1.101.0' "$out/rustc.txt"
cargo -V | tee "$out/cargo.txt"
uname -a | tee "$out/uname.txt"
dpkg-query -W -f='${binary:Package}\t${Version}\n' libvulkan1 mesa-vulkan-drivers vulkan-tools | tee "$out/dpkg.txt"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' | sort)
test "${#icds[@]}" -eq 1
export VK_ICD_FILENAMES="${icds[0]}"
export VK_DRIVER_FILES="${icds[0]}"
export WGPU_BACKEND=vulkan
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r81-point-shadow-corrected-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$out/icd.path"
cp "$VK_ICD_FILENAMES" "$out/icd.json"
sha256sum "$VK_ICD_FILENAMES" | tee "$out/icd.source.sha256"
vulkaninfo --summary > "$out/vulkaninfo.txt" 2>&1

# Exact prior hosted payload, including its original manifest, logs and all
# complete raw members. No rebuild of the old source and no tolerance.
test -d "$prior"
cp "$here/old-members.sha256" "$out/old-members.sha256"
python3 - "$prior" "$out/old-members.sha256" <<'PY'
from pathlib import Path
import hashlib,sys
r=Path(sys.argv[1])
p=Path(sys.argv[2])
rows=[s.split("  ") for s in p.read_text().splitlines()]
paths=[x.relative_to(r).as_posix() for x in r.rglob("*") if x.is_file()]
assert len(rows)==len(paths)==213 and len(set(paths))==213
assert all(not x.is_symlink() for x in r.rglob("*"))
assert set(paths)=={n for h,n in rows}
assert all(hashlib.sha256((r/n).read_bytes()).hexdigest()==h for h,n in rows)
PY
cp -a "$prior" "$out/old"
test "$(git hash-object -t commit --stdin < "$out/old/helper.commit")" = "$legacy_helper"
test "$(sed -n '/^tree /p' "$out/old/helper.commit")" = "tree $legacy_helper_tree"
test "$(sed -n '/^parent /p' "$out/old/helper.commit")" = "parent $canonical"
cmp "$out/old/canonical.commit" "$out/canonical.commit"
cmp "$out/old/accepted.commit" "$out/accepted.commit"
cmp "$out/old/rustc.txt" "$out/rustc.txt"
cmp "$out/old/cargo.txt" "$out/cargo.txt"
cmp "$out/old/dpkg.txt" "$out/dpkg.txt"
cmp "$out/old/icd.json" "$out/icd.json"
test "$(cat "$out/old/test.exit")" = 101
test "$(cat "$out/old/runner.exit")" = 0
guard=scripts/r81-point-shadow-face-batches/verify.py
python3 "$guard" --self-test | tee "$out/pure.log"
python3 "$guard" --phase legacy --log "$out/old/test.log" --exit 101 --raw "$out/old/raw" --out "$out/old-replayed.json" | tee "$out/old-replay.log"
cmp "$out/old/verified.json" "$out/old-replayed.json"

# Both actual native test selectors and adjacent source-retained suites.
run_test() {
    local path=$1 rc=0
    shift
    printf '%q ' "$@" > "$path.cmd"
    printf '\n' >> "$path.cmd"
    "$@" > "$path.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$path.exit"
    cat "$path.log"
    test "$rc" -eq 0
}
cargo_test=(cargo test --locked --all-features --manifest-path crates/tria-wgpu/Cargo.toml)
numeric=scene::point_shadow_faces::tests::represented_bounds_keep_touching_uncertain_and_overflowing_faces
run_test "$out/adjacent/numeric" "${cargo_test[@]}" --lib "$numeric" -- --exact --test-threads=1 --nocapture
export TRIA_R81_POINT_SHADOW_PHASE=desired
export TRIA_R81_POINT_SHADOW_EVIDENCE="$out/raw"
primary=gpu::r81_point_shadow_face_tests::r81_actual_point_shadow_face_batches
run_test "$out/test" "${cargo_test[@]}" --lib "$primary" -- --ignored --exact --test-threads=1 --nocapture
python3 "$guard" --phase desired --log "$out/test.log" --exit 0 --raw "$out/raw" --prior-raw "$out/old/raw" --out "$out/verified.json" | tee "$out/guard.log"
unset TRIA_R81_POINT_SHADOW_PHASE TRIA_R81_POINT_SHADOW_EVIDENCE
export TRIA_R51_SHADOW_EVIDENCE="$out/adjacent/r51-raw"
run_test "$out/adjacent/r51" "${cargo_test[@]}" --lib gpu::r51_empty_shadow_tests::no_admitted_caster_needs_no_shadow_pass_or_array -- --ignored --exact --test-threads=1 --nocapture
unset TRIA_R51_SHADOW_EVIDENCE
run_test "$out/adjacent/r28" "${cargo_test[@]}" --test r28_point_shadow_seam_gpu biased_point_shadow_receiver_uses_the_face_that_covers_it -- --ignored --exact --test-threads=1 --nocapture
export TRIA_IMAGES="$out/adjacent/images"
run_test "$out/adjacent/lights" "${cargo_test[@]}" --test lights local_shadows_and_area_lights_agree_with_cpu -- --ignored --exact --test-threads=1 --nocapture
run_test "$out/adjacent/draw" "${cargo_test[@]}" --test draw shadow_switches_match -- --ignored --exact --test-threads=1 --nocapture
unset TRIA_IMAGES
python3 "$here/verify-adjacent.py" --root "$out/adjacent" --primary "$out/verified.json" --out "$out/adjacent-verified.json" | tee "$out/adjacent-guard.log"
