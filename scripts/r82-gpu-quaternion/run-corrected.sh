#!/usr/bin/env bash
# R82 corrected native quaternion proof; root alone dispatches.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
here=scripts/r82-gpu-quaternion
accepted=a837d11f73cedea0d6efe2c257f95d4c05bf04f6
accepted_tree=94c52e26b9260dcc0d850b0f1d0b11f0f404cee7
canonical="55e59fff3ba7f4875c1a10048be969ee763255d1"
canonical_tree="89282801b5747fc7c334eddbef9bb63418647cf2"
preformat="7a0fe8723a74f066ed576b34a7f74f1d6804ad7d"
preformat_tree="ca6b51c19b653d0a3310e60db9d67b34aff6587a"
normalized="d8e98d87e031aa6bda0dd77aeb5b15f3f170039d"
normalized_tree="7f6740e95f4bd45ee7795214e17cfb7eaaf7a7fc"
old="${R82_OLD_PROOF_DIR:?missing exact prior old proof destination}"
test -d "$old"
out="${R82_PROOF_DIR:?missing exact proof destination}"
test ! -e "$out"
mkdir -p "$out/raw" "$out/r80-raw"
finish() {
    status=$?
    trap - EXIT
    printf '%s\n' "$status" > "$out/runner.exit"
    python3 - "$out" <<'PY'
import hashlib,sys
from pathlib import Path
root=Path(sys.argv[1])
files=sorted(p for p in root.rglob('*') if p.is_file())
assert all(not p.is_symlink() for p in files)
with (root/'MANIFEST.sha256').open('x') as f:
    for p in files:
        with p.open('rb') as inp:
            h=hashlib.file_digest(inp,'sha256').hexdigest()
        f.write(f'{h}  {p.relative_to(root).as_posix()}\n')
PY
    exit "$status"
}
trap finish EXIT

head="$(git rev-parse HEAD)"
printf '%s\n' "$head" > "$out/helper.commit"
printf '%s\n' "$canonical" > "$out/canonical.commit"
printf '%s\n' "$preformat" > "$out/preformat.commit"
printf '%s\n' "$normalized" > "$out/normalized.commit"
printf '%s\n' "$accepted" > "$out/accepted.commit"
git cat-file -p "$head" > "$out/helper-object.txt"
git cat-file -p "$canonical" > "$out/canonical-object.txt"
git cat-file -p "$preformat" > "$out/preformat-object.txt"
git cat-file -p "$normalized" > "$out/normalized-object.txt"
git cat-file -p "$accepted" > "$out/accepted-object.txt"
python3 - "$out" "$canonical" "$canonical_tree" "$accepted" "$accepted_tree" "$preformat" "$preformat_tree" "$normalized" "$normalized_tree" <<'PY'
import sys
from pathlib import Path
p=Path(sys.argv[1]); canonical,ctree,base,btree,preformat,ptree,normalized,ntree=sys.argv[2:]
def headers(n):
    h=(p/n).read_text().split('\n\n',1)[0].splitlines()
    return [v[5:] for v in h if v.startswith('tree ')],[v[7:] for v in h if v.startswith('parent ')]
assert headers('helper-object.txt')[1]==[normalized]
assert headers('normalized-object.txt')==([ntree],[preformat])
assert headers('preformat-object.txt')==([ptree],[canonical])
assert headers('canonical-object.txt')==([ctree],[base])
assert headers('accepted-object.txt')[0]==[btree]
PY
git diff --name-status "$normalized" "$head" > "$out/helper-delta.txt"
python3 - "$out/helper-delta.txt" <<'PY'
import sys
from pathlib import Path
rows=Path(sys.argv[1]).read_text().splitlines()
assert rows and len(rows)==len(set(rows))
for line in rows:
    kind,path=line.split('\t')
    assert kind in ('A','M')
    assert path=='.github/workflows/ci.yml' or path.startswith('scripts/r82-'),line
PY
git diff --exit-code
git diff --cached --exit-code
cp "$here/source-pins.sha256" "$out/source-pins.sha256"
sha256sum --strict --check "$here/source-pins.sha256" | tee "$out/source-check.log"
rustc --version --verbose | tee "$out/rustc.txt"
cargo --version | tee "$out/cargo.txt"
grep -F 'rustc 1.101.0 ' "$out/rustc.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 > "$out/dpkg.txt"
icds=()
for f in /usr/share/vulkan/icd.d/lvp_icd*.json; do
    [[ -f "$f" ]] && icds+=("$f")
done
[[ "${#icds[@]}" == 1 ]]
export VK_ICD_FILENAMES="${icds[0]}"
export WGPU_BACKEND=vulkan
export CARGO_TERM_COLOR=never
export RUST_BACKTRACE=0
export XDG_RUNTIME_DIR="${RUNNER_TEMP:?}/tria-r82-quaternion-xdg"
mkdir -p -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$out/icd-path.txt"
cp "$VK_ICD_FILENAMES" "$out/lavapipe-icd.json"
sha256sum "$out/lavapipe-icd.json" > "$out/icd-sha256.txt"
# Reconstitute the exact independently admitted original, not merely a
# subset of its rows. A prior mismatch must stop before any current test.
python3 -I "$here/verify-old.py" "$old" "$here/old-members.json" > "$out/old-member-check.json"
cp "$old/MANIFEST.sha256" "$out/old-manifest.sha256"
python3 -I "$here/verify.py" --phase legacy --root "$old" \
    --historical-r80 "$here/historical-r80.json" > "$out/old-guard-replayed.json"
cmp "$out/old-guard-replayed.json" "$old/verified.json"
manifest=crates/tria-wgpu/Cargo.toml
set +e
TRIA_R82_SPLAT_QUAT_PHASE=desired TRIA_R82_SPLAT_QUAT_EVIDENCE="$out/raw" \
cargo test --manifest-path "$manifest" --locked --lib \
    scene::r82_raw_splat_quaternion_tests::r82_actual_raw_splat_xyzw_quaternion \
    -- --exact --ignored --nocapture --test-threads=1 > "$out/primary.log" 2>&1
primary=$?
set -e
printf '%s\n' "$primary" > "$out/primary.exit"
cat "$out/primary.log"
# Current actual corrected terminal, no tolerance or fixture change.
[[ "$primary" == 0 ]]
grep -Fx 'R82_SPLAT_QUAT_DONE phase=desired targets=15 unresolved=0 healthy=42 denials=9 rgba=57 packed=57 raw=114' "$out/primary.log"

set +e
TRIA_R80_SPLAT_SORT_PHASE=desired TRIA_R80_SPLAT_SORT_EVIDENCE="$out/r80-raw" \
cargo test --manifest-path "$manifest" --locked --lib \
    scene::r80_splat_sort_tests::r80_actual_single_perspective_splat_global_sort \
    -- --exact --ignored --nocapture --test-threads=1 > "$out/r80.log" 2>&1
r80=$?
cargo test --manifest-path "$manifest" --locked --test r14_mixed_splats_gpu \
    mixed_raw_projected_splats_use_the_same_depth_order_on_gpu \
    -- --exact --ignored --nocapture --test-threads=1 > "$out/r14.log" 2>&1
r14=$?
set -e
printf '%s\n' "$r80" > "$out/r80.exit"
printf '%s\n' "$r14" > "$out/r14.exit"
cat "$out/r80.log" "$out/r14.log"
set +e
python3 -I "$here/verify.py" --phase desired --root "$out" --prior "$old" \
    --historical-r80 "$here/historical-r80.json" > "$out/verified.json" 2> "$out/guard.log"
guard=$?
set -e
printf '%s\n' "$guard" > "$out/guard.exit"
cat "$out/guard.log"
[[ "$r80" == 0 && "$r14" == 0 && "$guard" == 0 ]]
