#!/usr/bin/env bash
# Root-launched helper only; never a product-source edit, and no provider transfer.
set -euo pipefail
ROOT=$(realpath "$PWD")
E=$(realpath -m "${1:?fresh evidence dir}")
mkdir -p "$E"
SRC="${R61_PRODUCT_SHA:?exact corrected product SHA required}"
TREE="${R61_PRODUCT_TREE:?exact corrected product tree required}"
[[ "$SRC" =~ ^[0-9a-f]{40}$ && "$TREE" =~ ^[0-9a-f]{40}$ ]]
OLD=8c0c4d623ed6c1dd860c270f3580a8ff2d8ce9ea
OLD_TREE=384df5d9c409431109e038df1e5118f3842a5572
OLD_NORMALIZED_TREE=38391c92415325ff74bfc8895ea16973c665891f
CPU=crates/tria-render/tests/r61_hdr_offaxis_cpu.rs
GPU=crates/tria-wgpu/tests/r61_hdr_offaxis_gpu.rs
P_CPU=5f2aea5629a1d55c7aab716025914d988520a6da
P_GPU=75790f53fb6e28cca4dfeff5a89da743e7fd122f
GUARD="$ROOT/scripts/verify-r61-hdr-offaxis-subview.py"
PAIR="$ROOT/scripts/verify-r61-hdr-paired.py"
HIST="$ROOT/scripts/r61-hdr-offaxis-baseline-raw-map.json"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$SRC"
test "$(git rev-parse "$SRC^{tree}")" = "$TREE"
test "$(git rev-parse "$OLD^{tree}")" = "$OLD_TREE"
COMMON=161f3223ac5953c599cbfda7ce8c226588c9cb59
COMMON_TREE=3b927a9158e979641352a4a6bd29a1f8934b0b3a
test "$(git rev-parse "$OLD^")" = "$COMMON"
test "$(git rev-parse "$SRC^")" = "$COMMON"
test "$(git rev-parse "$COMMON^{tree}")" = "$COMMON_TREE"
test "$(git merge-base "$OLD" "$SRC")" = "$COMMON"
test "$(git rev-parse "$SRC:$CPU")" = "$P_CPU"
test "$(git rev-parse "$SRC:$GPU")" = "$P_GPU"
git status --porcelain --untracked-files=no > "$E/helper-status-before.txt"
test ! -s "$E/helper-status-before.txt"
git diff --name-status "$SRC" HEAD > "$E/helper-diff.tsv"
# Helper files only; CI branch exclusion is separately allowed.
python3 - "$E/helper-diff.tsv" <<'PY'
import pathlib,sys
rows={tuple(l.split("\t")) for l in pathlib.Path(sys.argv[1]).read_text().splitlines()}
wanted={
("A",".github/workflows/r61-hdr-paired.yml"),
("A","scripts/run-r61-hdr-paired.sh"),
("A","scripts/verify-r61-hdr-paired.py"),
("A","scripts/verify-r61-hdr-offaxis-subview.py"),
("A","scripts/r61-hdr-offaxis-baseline-raw-map.json"),
}
assert rows in (wanted,wanted|{("M",".github/workflows/ci.yml")}),rows
PY
printf '%s  %s\n%s  %s\n' \
    0a2e6b5b90bec67dc799f4ba51007a3e603e3966901b20bd6349808ab6c7fff9 "$GUARD" \
    46d00d0750658b1f3a1b3864e8da5c4fdd6d4884a15d91209424df8fe824fe78 "$HIST" | sha256sum -c -
sha256sum "$GUARD" "$PAIR" "$HIST" "$0" > "$E/helper-files.sha256"
old_work="${RUNNER_TEMP:?}/r61-hdr-pair-old"
new_work="$RUNNER_TEMP/r61-hdr-pair-new"
old_target="$RUNNER_TEMP/r61-hdr-pair-target-old"
new_target="$RUNNER_TEMP/r61-hdr-pair-target-new"
test ! -e "$old_work" && test ! -e "$new_work"
test ! -e "$old_target" && test ! -e "$new_target"
git worktree add --detach "$old_work" "$OLD"
git worktree add --detach "$new_work" "$SRC"
test "$(git -C "$old_work" rev-parse HEAD)" = "$OLD"
test "$(git -C "$new_work" rev-parse HEAD)" = "$SRC"
test -z "$(git -C "$old_work" status --porcelain)"
test -z "$(git -C "$new_work" status --porcelain)"
# Same exact normalized tests in the two arms; no product source overlay.
for f in "$CPU" "$GPU"; do
  cp "$new_work/$f" "$old_work/$f"
done
git -C "$old_work" add -- "$CPU" "$GPU"
test "$(git -C "$old_work" rev-parse ":$CPU")" = "$P_CPU"
test "$(git -C "$old_work" rev-parse ":$GPU")" = "$P_GPU"
test "$(git -C "$old_work" write-tree)" = "$OLD_NORMALIZED_TREE"
test "$(git -C "$new_work" write-tree)" = "$TREE"
git -C "$old_work" diff --cached --name-status > "$E/old-fixture-overlay.tsv"
printf 'M\t%s\nM\t%s\n' "$CPU" "$GPU" | sort | cmp - <(sort "$E/old-fixture-overlay.tsv")
git -C "$old_work" diff --exit-code
git -C "$new_work" diff --exit-code
cmp "$old_work/Cargo.lock" "$new_work/Cargo.lock"
cmp "$old_work/crates/tria-wgpu/Cargo.lock" "$new_work/crates/tria-wgpu/Cargo.lock"
{
 printf 'helper=%s\nhelper_tree=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})"
 printf 'old_source=%s\nold_source_tree=%s\nold_normalized_fixture_tree=%s\n' "$OLD" "$OLD_TREE" "$OLD_NORMALIZED_TREE"
 printf 'new_source=%s\nnew_source_tree=%s\ncpu_fixture_blob=%s\ngpu_fixture_blob=%s\n' "$SRC" "$TREE" "$P_CPU" "$P_GPU"
 printf 'old_target_dir=%s\nnew_target_dir=%s\n' "$old_target" "$new_target"
} > "$E/source-pins.txt"
sha256sum "$old_work/$CPU" "$old_work/$GPU" "$new_work/$CPU" "$new_work/$GPU" > "$E/fixture-files.sha256"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r61-hdr-pair-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
{
 uname -a
 lscpu
 rustc +1.101.0 -Vv
 cargo +1.101.0 -V
 dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri
 sha256sum "$VK_ICD_FILENAMES"
} > "$E/same-runner-environment.txt"
# Identical checked-in locks; fetch once, then independent offline clean targets.
cargo +1.101.0 fetch --locked --manifest-path "$new_work/crates/tria-wgpu/Cargo.toml" > "$E/fetch.log" 2>&1
run_arm() {
  local label=$1 phase=$2 work=$3 target=$4 expected=$5
  local D="$E/$label" rc guard
  mkdir -p "$D/raw"
  set +e
  (
    cd "$work"
    env CARGO_TARGET_DIR="$target" TRIA_R61_HDR_SUBVIEW_EVIDENCE="$D/raw" \
      cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
      --test r61_hdr_offaxis_gpu r61_gpu_hdr_offaxis_subviews -- --ignored --exact --nocapture --test-threads=1
  ) > "$D/actual.log" 2>&1
  rc=$?
  printf '%s\n' "$rc" > "$D/actual.exit"
  python3 -B "$GUARD" --backend gpu --phase "$phase" --log "$D/actual.log" --exit "$D/actual.exit" \
      --raw "$D/raw" --receipt "$D/primary.json" > "$D/primary.log" 2>&1
  guard=$?
  printf '%s\n' "$guard" > "$D/primary.exit"
  set -e
  printf 'R61_HDR_ARM %s actual=%s guard=%s expected=%s\n' "$label" "$rc" "$guard" "$expected"
  tail -5 "$D/actual.log" || true
  test "$rc" -eq "$expected" && test "$guard" -eq 0
}
run_arm old baseline "$old_work" "$old_target" 101
run_arm new corrected "$new_work" "$new_target" 0
set +e
python3 -B "$PAIR" --old "$E/old" --new "$E/new" --historical "$HIST" --receipt "$E/pair.json" > "$E/pair.log" 2>&1
rc=$?
set -e
printf '%s\n' "$rc" > "$E/pair.exit"
cat "$E/pair.log"
# Only if a complete primary pair fails historical-independent exact parity:
# A/A run on the exact same old binary, diagnostic only, never a waiver.
if ((rc != 0)) && test -f "$E/pair.json"; then
  if run_arm old-repeat baseline "$old_work" "$old_target" 101; then
    set +e
    python3 -B "$PAIR" --old "$E/old" --new "$E/new" --repeat "$E/old-repeat" \
      --historical "$HIST" --receipt "$E/pair-with-aa.json" > "$E/pair-with-aa.log" 2>&1
    aa_rc=$?
    set -e
    printf '%s\n' "$aa_rc" > "$E/pair-with-aa.exit"
  fi
fi
test "$(git -C "$old_work" write-tree)" = "$OLD_NORMALIZED_TREE"
test "$(git -C "$new_work" write-tree)" = "$TREE"
git -C "$old_work" diff --exit-code
git -C "$new_work" diff --exit-code
git -C "$new_work" status --porcelain --untracked-files=no > "$E/new-status-after.txt"
test ! -s "$E/new-status-after.txt"
git status --porcelain --untracked-files=no > "$E/helper-status-after.txt"
test ! -s "$E/helper-status-after.txt"
exit "$rc"
