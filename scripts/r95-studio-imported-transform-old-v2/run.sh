#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
test "$#" = 6
R="$1"; B="$2"; D="$3"; P="$4"; V="$5"; E="$6"
cd "$R"
H=scripts/r95-studio-imported-transform-old-v2
F="$R/$H/prior-studio-pages.build.json"
test ! -e "$E"; test ! -e "$P"; mkdir -p "$E"
finish() {
  local rc=$?
  trap - EXIT
  printf '%s\n' "$rc" > "$E/runner.exit"
  if ! (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then
    rc=1
    printf '1\n' > "$E/runner.exit"
  fi
  exit "$rc"
}
trap finish EXIT
common=(--root "$R" --base "$B" --download "$D" --pages "$P" --prior-v1 "$V" --evidence "$E")
python3 -B "$H/verify.py" pre "${common[@]}"
# Native rustc/cargo stdout, selected reference files and native-origin are the literal prior actual bytes.
# No Rust install, compiler, test or Studio/WASM producer in this targeted browser-only job.
grep -Fxq 'release: 1.101.0' "$E/rustc.txt"
node --version > "$E/node.txt"; npm --version > "$E/npm.txt"
grep -Fxq 'v24.22.3' "$E/node.txt"; grep -Fxq '11.19.1' "$E/npm.txt"
capture() {
  local stdout="$1" stderr="$2" exitfile="$3" rc=0; shift 3
  "$@" > "$stdout" 2> "$stderr" || rc=$?
  printf '%s\n' "$rc" > "$exitfile"
}
node --check scripts/r95-studio-imported-transform/browser.cjs
python3 -B scripts/r95-studio-imported-transform/verify-imported-transform.py --self-test | tee "$E/pure.log"
test ! -e "$E/raw"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r95-studio-imported-transform/browser.cjs "$R" "$B" "$P" "$F" "$E/origin.json" "$E/native" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B "$H/verify.py" browser "${common[@]}"
cat "$E/actual.stderr" "$E/guard.stderr" "$E/receipt.json"
[[ "$(cat "$E/actual.exit")" = 1 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
