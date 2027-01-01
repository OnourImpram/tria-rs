#!/usr/bin/env bash
# R107 actual old clustered-light cell packet witness, software Vulkan only.
set -euo pipefail
[[ $# = 3 ]] || { echo "usage: $0 LANE ORACLE EVIDENCE" >&2; exit 2; }
R="$(realpath "$1")"; O="$(realpath "$2")"; E="$(realpath -m "$3")"
[[ ! -e "$E" ]];mkdir -p "$E/raw"
manifest(){ (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
finish(){ local rc=$?;trap - EXIT;manifest || rc=1;exit "$rc"; }
trap finish EXIT
B=0e579d037f6efdcce8376e1d4838f16261943333
test "$(git -C "$R" rev-parse 'HEAD^{tree}')" = 0c7a11bb33c3b8aabf0d6e134706d066107c9e2f
test "$(git -C "$R" rev-list --parents -n1 HEAD | cut -d' ' -f2-)" = "$B"
test -z "$(git -C "$R" status --porcelain --untracked-files=no)"
{ git -C "$R" rev-parse HEAD 'HEAD^{tree}'; git -C "$R" rev-list --parents -n1 HEAD; } > "$E/lane-origin.txt"
test "$(sha256sum "$O" | cut -d' ' -f1)" = 47f9e7e24798dec044e5a48129d7edc21ede4be4065ce6907115483173199bf9
test "$(sha256sum "$R/crates/tria-wgpu/src/r107_cluster_cell_upload_tests.rs" | cut -d' ' -f1)" = 572e89e8cb989b95387b03273443989e12db5360bd281d04fb7ca2dda04f8332
test "$(sha256sum "$R/crates/tria-wgpu/src/gpu.rs" | cut -d' ' -f1)" = b5f5f21cce1456aadba5011e4a5cabf5c0b98fcb0c46501ee8bb9b1657be8986
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print -quit)"
test -f "$icd"
printf '%s\n' "$icd" > "$E/icd.txt"
export VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd" WGPU_BACKEND=vulkan CARGO_TERM_COLOR=never
export TRIA_R107_EXPECT_OLD_RED=1 TRIA_R107_CLUSTER_CELL_RAW="$E/raw"
cd "$R"
rc=0
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib gpu::r107_cluster_cell_upload_tests::r107_actual_cluster_cell_uploads -- --ignored --exact --nocapture --test-threads=1 > "$E/test.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/exit.txt"; cat "$E/test.log"
verified=0
python3 -B "$O" --old --raw "$E/raw" --log "$E/test.log" --exit "$E/exit.txt" > "$E/independent-receipt.json" 2> "$E/oracle.stderr" || verified=$?
printf '%s\n' "$verified" > "$E/oracle.exit"
cat "$E/independent-receipt.json";cat "$E/oracle.stderr" >&2
test "$rc" = 0
test "$verified" = 0
test ! -s "$E/oracle.stderr"
test "$(find "$E/raw" -type f | wc -l)" = 450
for mode in full1 full4; do
  test "$(grep -Fxc "R107_CELL_MODE mode=$mode phases=25 calls=25 bytes=387344 reference_bytes=387344 red=11 raw=201" "$E/test.log")" = 1
done
test "$(grep -Fxc 'R107_CELL_DONE phase=legacy targets=22 red=22 raw=450' "$E/test.log")" = 1
manifest
trap - EXIT
