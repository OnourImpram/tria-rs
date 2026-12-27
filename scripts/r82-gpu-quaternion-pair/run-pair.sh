#!/usr/bin/env bash
# R82 diagnostic same-host native pair only. Root dispatches.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
root="$PWD"
here="$root/scripts/r82-gpu-quaternion-pair"
out="${R82_PAIR_PROOF_DIR:?missing proof path}"
prior_old="${R82_PAIR_PRIOR_OLD:?missing exact historical old artifact}"
prior_failed="${R82_PAIR_PRIOR_FAILED:?missing exact historical failed artifact}"
test ! -e "$out"
mkdir -p "$out/old/raw" "$out/old/r80-raw" "$out/current/raw" "$out/current/r80-raw"
finish() {
    status=$?
    trap - EXIT
    printf '%s\n' "$status" > "$out/runner.exit"
    python3 - "$out" <<'PY'
import hashlib,sys
from pathlib import Path
root=Path(sys.argv[1])
paths=sorted(root.rglob('*'))
assert all(not p.is_symlink() and (p.is_dir() or p.is_file()) for p in paths)
with (root/'MANIFEST.sha256').open('x') as f:
    for p in paths:
        if not p.is_file(): continue
        with p.open('rb') as inp: h=hashlib.file_digest(inp,'sha256').hexdigest()
        f.write(f'{h}  {p.relative_to(root).as_posix()}\n')
PY
    exit "$status"
}
trap finish EXIT
accepted=a837d11f73cedea0d6efe2c257f95d4c05bf04f6
accepted_tree=94c52e26b9260dcc0d850b0f1d0b11f0f404cee7
old=55e59fff3ba7f4875c1a10048be969ee763255d1
old_tree=89282801b5747fc7c334eddbef9bb63418647cf2
preformat=7a0fe8723a74f066ed576b34a7f74f1d6804ad7d
preformat_tree=ca6b51c19b653d0a3310e60db9d67b34aff6587a
current=d8e98d87e031aa6bda0dd77aeb5b15f3f170039d
current_tree=7f6740e95f4bd45ee7795214e17cfb7eaaf7a7fc
head="$(git rev-parse HEAD)"
python3 - "$out" "$head" "$current" "$current_tree" "$preformat" "$preformat_tree" "$old" "$old_tree" "$accepted" "$accepted_tree" <<'PY'
import subprocess,sys
from pathlib import Path
out=Path(sys.argv[1]);head,current,ct,pre,pt,old,ot,accepted,at=sys.argv[2:]
for label,commit,tree,parent in [('helper',head,None,current),('current',current,ct,pre),('preformat',pre,pt,old),('old',old,ot,accepted),('accepted',accepted,at,None)]:
    b=subprocess.check_output(['git','cat-file','-p',commit])
    (out/f'{label}-object.txt').write_bytes(b)
    (out/f'{label}.commit').write_text(commit+'\n')
    headers=b.decode().split('\n\n',1)[0].splitlines()
    if tree is not None: assert [v[5:] for v in headers if v.startswith('tree ')]==[tree]
    if parent is not None: assert [v[7:] for v in headers if v.startswith('parent ')]==[parent]
PY
git diff --name-status "$current" HEAD > "$out/helper-delta.txt"
python3 - "$out/helper-delta.txt" <<'PY'
import sys
from pathlib import Path
rows=Path(sys.argv[1]).read_text().splitlines()
assert rows and len(rows)==len(set(rows))
for line in rows:
    kind,path=line.split('\t')
    assert kind in ('A','M') and (path=='.github/workflows/ci.yml' or path.startswith('scripts/r82-gpu-quaternion-pair/')),line
PY
git diff --exit-code
git diff --cached --exit-code
sha256sum --strict --check "$here/helper-pins.sha256" | tee "$out/helper-check.log"
cp "$here/helper-pins.sha256" "$out/helper-pins.sha256"
# Revalidate every prior original member and its exact immutable failed state.
python3 -I "$here/verify-pair.py" historical "$prior_old" "$prior_failed" > "$out/historical-replay.json"
python3 -I "$here/verify.py" --phase legacy --root "$prior_old" --historical-r80 "$here/historical-r80.json" > "$out/old-original-replay.json"
cmp "$out/old-original-replay.json" "$prior_old/verified.json"
rustc --version --verbose | tee "$out/rustc.txt"
cargo --version | tee "$out/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 > "$out/dpkg.txt"
lscpu > "$out/lscpu.txt"
uname -a > "$out/uname.txt"
icds=()
for f in /usr/share/vulkan/icd.d/lvp_icd*.json; do
    [[ -f "$f" ]] && icds+=("$f")
done
[[ "${#icds[@]}" == 1 ]]
export VK_ICD_FILENAMES="${icds[0]}"
export WGPU_BACKEND=vulkan CARGO_TERM_COLOR=never RUST_BACKTRACE=0
export XDG_RUNTIME_DIR="${RUNNER_TEMP:?}/tria-r82-pair-xdg"
mkdir -p -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$out/icd-path.txt"
cp "$VK_ICD_FILENAMES" "$out/lavapipe-icd.json"
sha256sum "$out/lavapipe-icd.json" > "$out/icd-sha256.txt"
sha256sum /usr/lib/x86_64-linux-gnu/libvulkan_lvp.so > "$out/driver-sha256.txt"
for f in rustc.txt cargo.txt dpkg.txt icd-path.txt lavapipe-icd.json; do
    cmp "$out/$f" "$prior_old/$f"
    cmp "$out/$f" "$prior_failed/$f"
done
# Independent worktrees/build outputs, same machine, same actual software ICD.
wo="$RUNNER_TEMP/r82-quaternion-old-source"
wc="$RUNNER_TEMP/r82-quaternion-current-source"
git worktree add --detach "$wo" "$old"
git worktree add --detach "$wc" "$current"
run_side() {
    local label="$1" phase="$2" source="$3" commit="$4" tree="$5" expected="$6"
    local side="$out/$label"
    (
        cd "$source"
        [[ "$(git rev-parse HEAD)" == "$commit" && "$(git rev-parse HEAD^{tree})" == "$tree" ]]
        [[ -z "$(git status --porcelain=v1)" ]]
        cp "$here/source-$label.sha256" "$side/source-pins.sha256"
        sha256sum --strict --check "$side/source-pins.sha256" | tee "$side/source-check.log"
        export CARGO_TARGET_DIR="$RUNNER_TEMP/r82-quaternion-$label-target"
        test ! -e "$CARGO_TARGET_DIR"
        printf '%s\n' "$CARGO_TARGET_DIR" > "$side/target-dir.txt"
        manifest=crates/tria-wgpu/Cargo.toml
        set +e
        TRIA_R82_SPLAT_QUAT_PHASE="$phase" TRIA_R82_SPLAT_QUAT_EVIDENCE="$side/raw" \
          cargo test --manifest-path "$manifest" --locked --lib \
          scene::r82_raw_splat_quaternion_tests::r82_actual_raw_splat_xyzw_quaternion \
          -- --exact --ignored --nocapture --test-threads=1 > "$side/primary.log" 2>&1
        primary=$?
        TRIA_R80_SPLAT_SORT_PHASE=desired TRIA_R80_SPLAT_SORT_EVIDENCE="$side/r80-raw" \
          cargo test --manifest-path "$manifest" --locked --lib \
          scene::r80_splat_sort_tests::r80_actual_single_perspective_splat_global_sort \
          -- --exact --ignored --nocapture --test-threads=1 > "$side/r80.log" 2>&1
        r80=$?
        cargo test --manifest-path "$manifest" --locked --test r14_mixed_splats_gpu \
          mixed_raw_projected_splats_use_the_same_depth_order_on_gpu \
          -- --exact --ignored --nocapture --test-threads=1 > "$side/r14.log" 2>&1
        r14=$?
        set -e
        printf '%s\n' "$primary" > "$side/primary.exit"
        printf '%s\n' "$r80" > "$side/r80.exit"
        printf '%s\n' "$r14" > "$side/r14.exit"
        cat "$side/primary.log" "$side/r80.log" "$side/r14.log"
        [[ "$primary" == "$expected" && "$r80" == 0 && "$r14" == 0 ]]
        git diff --exit-code
        git diff --cached --exit-code
    )
}
run_side old legacy "$wo" "$old" "$old_tree" 101
run_side current desired "$wc" "$current" "$current_tree" 0
# Unchanged frozen guard compares old/current on the SAME host without
# pretending either is a literal replay of pixels from the historical host.
# Historical originals were strictly validated above and separately compared.
set +e
python3 -I "$here/verify.py" --phase desired --root "$out/current" --prior "$out/old" > "$out/frozen-pair.json" 2> "$out/frozen-pair.log"
guard=$?
python3 -I "$here/verify-pair.py" pair "$out/old" "$out/current" "$prior_old" "$prior_failed" > "$out/verified-pair.json" 2> "$out/guard.log"
independent=$?
set -e
printf '%s\n' "$guard" > "$out/frozen-pair.exit"
printf '%s\n' "$independent" > "$out/guard.exit"
cat "$out/frozen-pair.log" "$out/guard.log"
[[ "$guard" == 0 && "$independent" == 0 ]]
