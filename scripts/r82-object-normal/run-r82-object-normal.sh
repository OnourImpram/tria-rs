#!/usr/bin/env bash
# Exact source lineage/pin validation and dependency fetch belong to the enclosing root gate.
set -eu
phase="$1"
out="$2"
helper="$3"
case "$phase" in old|corrected) ;; *) exit 2 ;; esac
[[ ! -e "$out" ]]
mkdir -p "$out"
export CARGO_TERM_COLOR=never
export RUST_BACKTRACE=0
rustc -Vv > "$out/rustc.txt"
cargo -Vv > "$out/cargo.txt"
git rev-parse HEAD HEAD^{tree} > "$out/checkout.txt"
git status --short --untracked-files=no > "$out/status-before.txt"
[[ ! -s "$out/status-before.txt" ]]
capture() {
  local base="$1"
  shift
  local rc=0
  "$@" >"$base.stdout" 2>"$base.stderr" || rc=$?
  printf '%s\n' "$rc" > "$base.exit"
  cat "$base.stdout"
  cat "$base.stderr" >&2
}
for profile in debug release; do
  p="$out/$profile"
  mkdir -p "$p/object" "$p/r71" "$p/r79"
  profile_args=()
  if [[ "$profile" == release ]]; then profile_args=(--release); fi
  export TRIA_R82_OBJECT_NORMAL_RAW="$p/object"
  capture "$p/legacy" cargo test --locked --offline -p tria-render --test r82_object_normal_legacy "${profile_args[@]}" -- --nocapture
  capture "$p/api" cargo check --locked --offline -p tria-render --test r82_object_normal_api "${profile_args[@]}"
  if [[ "$phase" == corrected ]]; then
    capture "$p/desired" cargo test --locked --offline -p tria-render --test r82_object_normal_desired "${profile_args[@]}" -- --nocapture
  fi
  export TRIA_R71_TANGENT_RAW_DIR="$p/r71"
  capture "$p/r71" cargo test --locked --offline -p tria-render --test r71_authored_tangent_backface "${profile_args[@]}" -- --nocapture
  export TRIA_R79_BUMP_MAP_RAW="$p/r79"
  capture "$p/r79-legacy" cargo test --locked --offline -p tria-render --test r79_bump_map_legacy "${profile_args[@]}" -- --nocapture
  capture "$p/r79-desired" cargo test --locked --offline -p tria-render --test r79_bump_map_desired "${profile_args[@]}" -- --nocapture
done
git status --short --untracked-files=no > "$out/status-after.txt"
[[ ! -s "$out/status-after.txt" ]]
rc=0
python3 "$helper/verify-r82-object-normal.py" --phase "$phase" --root "$out" > "$out/verified.json" 2>"$out/verify.stderr" || rc=$?
printf '%s\n' "$rc" > "$out/verify.exit"
cat "$out/verify.stderr" >&2
cat "$out/verified.json"
(
  cd "$out"
  find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
)
exit "$rc"
