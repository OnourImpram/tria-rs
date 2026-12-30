#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1 CARGO_TERM_COLOR=never
test "$#" = 6
R="$1"; B="$2"; D="$3"; P="$4"; E="$5"; A="$6"
cd "$R"; H=scripts/r97-studio-history-preview-old
test ! -e "$E"; test ! -e "$P"; mkdir -p "$E"
finish() {
  local rc=$?
  trap - EXIT
  printf '%s\n' "$rc" > "$E/runner.exit"
  if ! (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then
    rc=1; printf '1\n' > "$E/runner.exit"
  fi
  exit "$rc"
}
trap finish EXIT
common=(--root "$R" --base "$B" --download "$D" --pages "$P" --evidence "$E" --binding-archive "$A")
python3 -B "$H/verify.py" pre "${common[@]}"
node --version > "$E/node.txt"; npm --version > "$E/npm.txt"
grep -Fxq v24.22.3 "$E/node.txt"; grep -Fxq 11.19.1 "$E/npm.txt"
capture() {
  local stdout="$1" stderr="$2" exitfile="$3" rc=0; shift 3
  "$@" > "$stdout" 2> "$stderr" || rc=$?
  printf '%s\n' "$rc" > "$exitfile"
}
node --check scripts/r97-studio-history-preview/browser.cjs
python3 -B scripts/r97-studio-history-preview/verify-history-preview.py --self-test | tee "$E/pure.log"
mkdir "$E/native"; export TRIA_R97_STUDIO_NATIVE_EVIDENCE="$E/native"
export CARGO_TARGET_DIR="$RUNNER_TEMP/r97-studio-native-target"
rc=0
cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r97_history_preview_tests:: -- --nocapture --test-threads=1 > "$E/native.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/native.exit"; cat "$E/native.log"
test ! -e "$E/raw"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r97-studio-history-preview/browser.cjs "$R" "$B" "$P" "$E/studio-pages.build.json" "$E/origin.json" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r97-studio-history-preview/verify-history-preview.py --expect old --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$R" --build-source "$B" --pages "$P" --binding "$E/studio-pages.build.json" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f 1)" --expected-host "$E/expected-host.json" --evidence "$E/raw" --native-evidence "$E/native" --native-log "$E/native.log"
cat "$E/actual.stderr" "$E/guard.stderr" "$E/receipt.json"
[[ "$(cat "$E/native.exit")" = 0 && "$(cat "$E/actual.exit")" = 1 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
python3 -B "$H/verify.py" post "${common[@]}"
