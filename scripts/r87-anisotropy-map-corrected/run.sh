#!/usr/bin/env bash
# Recipe only; owner/root must bind exact source and historical receipts.
set -euo pipefail
phase="$1"; out="$2"; helper="$3"
case "$phase" in old|corrected) ;; *) exit 2;; esac
test ! -e "$out";mkdir -p "$out"
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TERM_COLOR=never RUST_BACKTRACE=0
rustc -Vv > "$out/rustc.txt";cargo -Vv > "$out/cargo.txt"
git rev-parse HEAD HEAD^{tree} > "$out/checkout.txt"
git status --short --untracked-files=no > "$out/status-before.txt"
test ! -s "$out/status-before.txt"
capture(){
 local p="$1";shift;local rc=0
 "$@" > "$p.stdout" 2> "$p.stderr" || rc=$?
 printf '%s\n' "$rc" > "$p.exit"
 cat "$p.stdout";cat "$p.stderr" >&2
}
for profile in debug release; do
 p="$out/$profile";mkdir -p "$p/anisotropy" "$p/r86"
 args=();if [[ "$profile" == release ]];then args=(--release);fi
 export TRIA_R87_ANISOTROPY_MAP_RAW="$p/anisotropy"
 capture "$p/legacy" cargo test --locked --offline -p tria-render --test r87_anisotropy_map_legacy "${args[@]}" -- --nocapture
 capture "$p/api" cargo check --locked --offline -p tria-render --test r87_anisotropy_map_api "${args[@]}"
 if [[ "$phase" == corrected ]];then
  capture "$p/desired" cargo test --locked --offline -p tria-render --test r87_anisotropy_map_desired "${args[@]}" -- --nocapture
 fi
 capture "$p/scalar-anisotropy" cargo test --locked --offline -p tria-render --lib "${args[@]}" surface::tests::anisotropy_stretches_the_highlight_along_one_direction -- --nocapture
 export TRIA_R86_SHEEN_MAP_RAW="$p/r86"
 capture "$p/r86-legacy" cargo test --locked --offline -p tria-render --test r86_sheen_map_legacy "${args[@]}" -- --nocapture
 capture "$p/r86-desired" cargo test --locked --offline -p tria-render --test r86_sheen_map_desired "${args[@]}" -- --nocapture
done
git status --short --untracked-files=no > "$out/status-after.txt"
extra=();if [[ "$phase" == corrected ]];then extra=(--old-pins "$helper/admitted-old-raw.json");fi
rc=0
python3 -B "$helper/verify.py" --phase "$phase" --root "$out" --retained-pins "$helper/admitted-r86-raw.json" "${extra[@]}" > "$out/verified.json" 2> "$out/verify.stderr" || rc=$?
printf '%s\n' "$rc" > "$out/verify.exit";cat "$out/verify.stderr" >&2;cat "$out/verified.json"
(cd "$out" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS)
exit "$rc"
