#!/usr/bin/env bash
# Helper only. One official clean B Pages build, one actual native oracle, one
# browser observation. Separate from canonical SDK package; no second pack.
set -euo pipefail
test "$#" -eq 6
T="$(realpath "$1")"
E="$2"
SOURCE="$3"; TREE="$4"; INPUT_COUNT="$5"; INPUT_SHA="$6"
S="$T/scripts/r73-studio-json-export-corrected"
test ! -e "$E"; mkdir -p "$E"
finish() {
  local rc=$?
  trap - EXIT
  printf '%s\n' "$rc" > "$E/wrapper.exit"
  python3 -B "$S/observe-corrected.py" seal --evidence "$E" || exit $?
  exit "$rc"
}
trap finish EXIT
B="$RUNNER_TEMP/r73-corrected-product-source"
P="$RUNNER_TEMP/r73-corrected-pages"
test ! -e "$B"; test ! -e "$P"
git -C "$T" worktree add --detach "$B" "$SOURCE"
OLD_SHA="$(sha256sum "$S/old-controls.json" | cut -d' ' -f1)"
ARGS=(--test-source "$T" --build-source "$B" --evidence "$E" --pages "$P" --old-controls "$S/old-controls.json" --old-controls-sha "$OLD_SHA" --product-commit "$SOURCE" --product-tree "$TREE" --input-count "$INPUT_COUNT" --input-sha "$INPUT_SHA")
cd "$T"
python3 -B "$S/observe-corrected.py" pre "${ARGS[@]}"
rustc +1.101.0 -Vv > "$E/rustc.txt"
cargo +1.101.0 -V > "$E/cargo.txt"
node --version > "$E/node.txt"; npm --version > "$E/npm.txt"
export TRIA_R73_JSON_EXPORT_NATIVE_OUT="$E/native"
rc=0
cargo +1.101.0 test --locked --manifest-path apps/studio/Cargo.toml --lib r73_scene_json_export_tests::r73_native_export_document_and_omission_oracle -- --exact --nocapture --test-threads=1 > "$E/native.stdout" 2> "$E/native.stderr" || rc=$?
printf '%s\n' "$rc" > "$E/native.exit"
cat "$E/native.stdout" "$E/native.stderr"
test "$rc" -eq 0
python3 -B "$S/observe-corrected.py" native "${ARGS[@]}"
unset TRIA_R73_JSON_EXPORT_NATIVE_OUT
# Only official current Pages/Studio build. Native and wasm tool setup already
# performed by the parent fresh Web producer before this same-host step.
(cd "$B"; python3 -B scripts/build_pages.py --output "$P" --report "$E/studio-pages.build.json") > "$E/build.log" 2> "$E/build.stderr" || { cat "$E/build.log" "$E/build.stderr"; exit 1; }
cat "$E/build.log"
python3 -B "$S/observe-corrected.py" fresh "${ARGS[@]}"
npm install --no-save --no-package-lock playwright@1.62.1 > "$E/browser-install.log" 2>&1
npx playwright install --with-deps chromium > "$E/browser-binary-install.log" 2>&1
node --check scripts/r73-studio-json-export/json-export-browser.cjs
python3 -B scripts/r73-studio-json-export/verify-json-export.py --self-test > "$E/pure.log"
rc=0
node scripts/r73-studio-json-export/json-export-browser.cjs "$T" "$B" "$P" "$E/studio-pages.build.json" "$E/origin.json" "$E/native" "$E/raw" > "$E/actual.json" 2> "$E/actual.stderr" || rc=$?
printf '%s\n' "$rc" > "$E/actual.exit"
guard=0
python3 -B scripts/r73-studio-json-export/verify-json-export.py --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$T" --build-source "$B" --pages "$P" --binding "$E/studio-pages.build.json" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d' ' -f1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d' ' -f1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d' ' -f1)" --evidence "$E/raw" > "$E/receipt.json" 2> "$E/guard.stderr" || guard=$?
printf '%s\n' "$guard" > "$E/guard.exit"
cat "$E/actual.stderr" "$E/guard.stderr" "$E/receipt.json"
test "$rc" -eq 0; test "$guard" -eq 0
python3 -B "$S/observe-corrected.py" join "${ARGS[@]}"
test -z "$(git -C "$T" status --porcelain --untracked-files=no)"
test -z "$(git -C "$B" status --porcelain --untracked-files=no)"
