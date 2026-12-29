#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
test "$#" = 5
R="$1"; B="$2"; D="$3"; P="$4"; E="$5"
cd "$R"; H=scripts/r96-studio-import-recovery-old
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
common=(--root "$R" --base "$B" --download "$D" --pages "$P" --evidence "$E")
python3 -B "$H/verify.py" pre "${common[@]}"
node --version > "$E/node.txt"; npm --version > "$E/npm.txt"
grep -Fxq v24.22.3 "$E/node.txt"; grep -Fxq 11.19.1 "$E/npm.txt"
capture() {
  local stdout="$1" stderr="$2" exitfile="$3" rc=0; shift 3
  "$@" > "$stdout" 2> "$stderr" || rc=$?
  printf '%s\n' "$rc" > "$exitfile"
}
node --check scripts/r96-studio-import-recovery/browser.cjs
python3 -B scripts/r96-studio-import-recovery/verify-recovery.py --self-test | tee "$E/pure.log"
test ! -e "$E/raw"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r96-studio-import-recovery/browser.cjs "$R" "$B" "$P" "$E/studio-pages.build.json" "$E/origin.json" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r96-studio-import-recovery/verify-recovery.py --expect old --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$R" --build-source "$B" --pages "$P" --binding "$E/studio-pages.build.json" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f 1)" --expected-host "$E/expected-host.json" --evidence "$E/raw"
cat "$E/actual.stderr" "$E/guard.stderr" "$E/receipt.json"
[[ "$(cat "$E/actual.exit")" = 1 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
python3 -B "$H/verify.py" post "${common[@]}"
