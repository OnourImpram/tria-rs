#!/usr/bin/env bash
set -euo pipefail
test "$#" = 2
W="$(realpath "$1")"; E="$(realpath -m "$2")"
mkdir -p "$E"; cd "$W"
test "$(git rev-parse HEAD^)" = e962137a1b61ae4a4b923966d8e082dcef0f54ac
test "$(git rev-parse HEAD^{tree})" = d9555f24da29cefa544f2b869571f62200c984c7
test -z "$(git status --porcelain)"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"
test "$(rustc -V | cut -d' ' -f2)" = 1.101.0
for profile in debug release; do
  P="$E/$profile"; mkdir -p "$P"
  args=(cargo test -p tria-math --test r105_mat3_quat_scale --locked)
  if [[ "$profile" == release ]]; then args+=(--release); fi
  args+=(-- --nocapture --test-threads=1)
  printf '%q ' "${args[@]}" > "$P/command.txt"; printf '\n' >> "$P/command.txt"
  rc=0; "${args[@]}" > "$P/stdout.txt" 2> "$P/stderr.txt" || rc=$?
  printf '%s\n' "$rc" > "$P/exit.txt"
  cat "$P/stdout.txt"; cat "$P/stderr.txt" >&2
  test "$rc" = 101
  test "$(grep -c 'panicked at' "$P/stderr.txt")" = 4
  test "$(grep -c 'R105_MAT3 valid finite nonzero rotation rejected' "$P/stderr.txt")" = 2
  test "$(grep -Fc 'm * axis - expect' "$P/stderr.txt")" = 2
  ! grep -Eq '^error\[E[0-9]+\]|^error: could not compile' "$P/stderr.txt"
  python3 -B scripts/verify-r105-mat3-quat-scale.py old "$P/stdout.txt" "$P/exit.txt" "$P/receipt.json"
  cat "$P/receipt.json"
done
test -z "$(git status --porcelain)"
