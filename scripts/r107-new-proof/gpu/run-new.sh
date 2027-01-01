#!/usr/bin/env bash
# R107 actual NEW isolated native Full cluster-cell proof plus retained R87 control.
set -euo pipefail
[[ $# = 4 ]] || { echo "usage: $0 LANE R107_ORACLE R87_COMPAT_ORACLE EVIDENCE" >&2; exit 2; }
R="$(realpath "$1")"; O="$(realpath "$2")"; C="$(realpath "$3")"; E="$(realpath -m "$4")"
[[ ! -e "$E" ]];mkdir -p "$E/raw" "$E/r87/raw"
manifest(){ (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
finish(){ local rc=$?;trap - EXIT;manifest || rc=1;exit "$rc"; }
trap finish EXIT
B=0e579d037f6efdcce8376e1d4838f16261943333
test "$(git -C "$R" rev-parse 'HEAD^{tree}')" = 1abfb84b593c9e1bfa472cfe307695945287f041
test "$(git -C "$R" rev-list --parents -n1 HEAD | cut -d' ' -f2-)" = "$B"
test -z "$(git -C "$R" status --porcelain --untracked-files=no)"
{ git -C "$R" rev-parse HEAD 'HEAD^{tree}'; git -C "$R" rev-list --parents -n1 HEAD; } > "$E/lane-origin.txt"
test "$(sha256sum "$O" | cut -d' ' -f1)" = 47f9e7e24798dec044e5a48129d7edc21ede4be4065ce6907115483173199bf9
test "$(sha256sum "$C" | cut -d' ' -f1)" = 312c54194074e5f2bf57ef329571fc5021d5196cee0f1ad524bbab741c10a3c8
test "$(sha256sum "$R/crates/tria-wgpu/src/r107_cluster_cell_upload_tests.rs" | cut -d' ' -f1)" = 572e89e8cb989b95387b03273443989e12db5360bd281d04fb7ca2dda04f8332
test "$(sha256sum "$R/crates/tria-wgpu/src/cache.rs" | cut -d' ' -f1)" = 0390ec00e8279903b5bc4c4366b63f4a8a075446db0f2d701a6ce93cabc0044c
test "$(sha256sum "$R/crates/tria-wgpu/src/gpu.rs" | cut -d' ' -f1)" = b7d99766d26fdd4d6576f88b79dac597a973ef83ec7e9329190ed3495e5786f7
test "$(sha256sum "$R/crates/tria-wgpu/src/r87_cluster_index_upload_tests.rs" | cut -d' ' -f1)" = 5622dd9c4ba21176c0024ad42a05695a6a8acfac7236127332c42e4f3ac97ba1
icd="$(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print -quit)"
test -f "$icd";printf '%s\n' "$icd" > "$E/icd.txt"
export VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd" WGPU_BACKEND=vulkan CARGO_TERM_COLOR=never
unset TRIA_R107_EXPECT_OLD_RED TRIA_R87_CLUSTER_EXPECT_OLD_RED
export TRIA_R107_CLUSTER_CELL_RAW="$E/raw"
cd "$R"
rc=0
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib gpu::r107_cluster_cell_upload_tests::r107_actual_cluster_cell_uploads -- --ignored --exact --nocapture --test-threads=1 > "$E/test.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/exit.txt"; cat "$E/test.log"
verified=0
python3 -B "$O" --raw "$E/raw" --log "$E/test.log" --exit "$E/exit.txt" > "$E/independent-receipt.json" 2> "$E/oracle.stderr" || verified=$?
printf '%s\n' "$verified" > "$E/oracle.exit"
cat "$E/independent-receipt.json";cat "$E/oracle.stderr" >&2
test "$rc" = 0 && test "$verified" = 0 && test ! -s "$E/oracle.stderr"
test "$(find "$E/raw" -type f | wc -l)" = 450
for mode in full1 full4; do
 test "$(grep -Fxc "R107_CELL_MODE mode=$mode phases=25 calls=14 bytes=221344 reference_bytes=387344 red=0 raw=201" "$E/test.log")" = 1
done
test "$(grep -Fxc 'R107_CELL_DONE phase=desired targets=22 red=0 raw=450' "$E/test.log")" = 1
# R87 retained compatibility is an additional focused actual test, not a second R107 run.
unset TRIA_R107_CLUSTER_CELL_RAW
export TRIA_R87_CLUSTER_RAW="$E/r87/raw"
rc=0
cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --all-features --lib gpu::r87_cluster_index_upload_tests::r87_actual_cluster_index_upload_reuse -- --ignored --exact --nocapture --test-threads=1 > "$E/r87/test.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/r87/exit.txt";cat "$E/r87/test.log"
verified=0
python3 -B "$C" --historical "$R/scripts/r87-gpu-cluster-index/verify.py" --raw "$E/r87/raw" --log "$E/r87/test.log" --exit "$E/r87/exit.txt" > "$E/r87/independent-receipt.json" 2> "$E/r87/oracle.stderr" || verified=$?
printf '%s\n' "$verified" > "$E/r87/oracle.exit"
cat "$E/r87/independent-receipt.json";cat "$E/r87/oracle.stderr" >&2
test "$rc" = 0 && test "$verified" = 0 && test ! -s "$E/r87/oracle.stderr"
test "$(find "$E/r87/raw" -type f | wc -l)" = 156
for mode in full1 full4; do
 test "$(grep -Fxc "R107_R87_CELL_MODE mode=$mode cell_calls=8 cell_bytes=129080 active_cell_packets_exact=true" "$E/r87/test.log")" = 1
done
test "$(grep -Fxc 'R107_R87_CELL_MODE mode=tier1 cell_calls=13 cell_bytes=221248 active_cell_packets_exact=true' "$E/r87/test.log")" = 1
manifest
trap - EXIT
