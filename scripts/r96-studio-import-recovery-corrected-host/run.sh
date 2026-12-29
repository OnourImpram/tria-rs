#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1 PYTHONDONTWRITEBYTECODE=1
test "$#" = 4
R="$1"; E="$2"; P="$3"; PW="$4"; cd "$R"
H=scripts/r96-studio-import-recovery-corrected-host
T=scripts/r96-studio-import-recovery
B="$E/studio-pages.build.json"
test "$NODE_PATH" = "$PW/node_modules"
test ! -e "$E"; test ! -e "$P"; test ! -e "$PW"; mkdir -p "$E"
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
common=(--root "$R" --evidence "$E" --pages "$P")
capture() {
  local stdout="$1" stderr="$2" exitfile="$3" rc=0; shift 3
  "$@" > "$stdout" 2> "$stderr" || rc=$?
  printf '%s\n' "$rc" > "$exitfile"
}
python3 -B "$H/verify.py" pre "${common[@]}"
rustc -vV > "$E/rustc.txt"; cargo --version > "$E/cargo.txt"; node --version > "$E/node.txt"; npm --version > "$E/npm.txt"; wasm-bindgen --version > "$E/wasm-bindgen.txt"
grep -Fxq 'release: 1.101.0' "$E/rustc.txt"; grep -Fxq v24.22.3 "$E/node.txt"; grep -Fxq 11.19.1 "$E/npm.txt"; grep -Fxq 'wasm-bindgen 0.2.105' "$E/wasm-bindgen.txt"
# The dedicated job's single actual fresh Studio/Pages producer. No Web package or native test.
capture "$E/pages.build.stdout" "$E/pages.build.stderr" "$E/pages.build.exit" python3 -B scripts/build_pages.py --output "$P" --report "$B"
cat "$E/pages.build.stdout" "$E/pages.build.stderr"
test "$(cat "$E/pages.build.exit")" = 0
python3 -B "$H/verify.py" binding "${common[@]}"
# Only after that actual builder, install the isolated pinned observer once.
mkdir -p "$PW"
capture "$E/playwright-package.stdout" "$E/playwright-package.stderr" "$E/playwright-package.exit" npm install --prefix "$PW" --no-save --no-package-lock --ignore-scripts --no-audit --no-fund playwright@1.62.1
cat "$E/playwright-package.stdout" "$E/playwright-package.stderr"
test "$(cat "$E/playwright-package.exit")" = 0
node -p 'require(process.env.NODE_PATH+"/playwright/package.json").version' > "$E/playwright-version.txt"
grep -Fxq 1.62.1 "$E/playwright-version.txt"
capture "$E/playwright-browser.stdout" "$E/playwright-browser.stderr" "$E/playwright-browser.exit" node "$PW/node_modules/playwright/cli.js" install --with-deps chromium
cat "$E/playwright-browser.stdout" "$E/playwright-browser.stderr"
test "$(cat "$E/playwright-browser.exit")" = 0
node --check "$T/browser.cjs"
python3 -B "$T/verify-recovery.py" --self-test | tee "$E/pure.log"
test ! -e "$E/raw"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node "$T/browser.cjs" "$R" "$R" "$P" "$B" "$E/origin.json" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B "$T/verify-recovery.py" --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$R" --build-source "$R" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f 1)" --expected-host "$E/expected-host.json" --evidence "$E/raw"
cat "$E/actual.stderr" "$E/guard.stderr" "$E/receipt.json"
[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
python3 -B "$H/verify.py" post "${common[@]}"
