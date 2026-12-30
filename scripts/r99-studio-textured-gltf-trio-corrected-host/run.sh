#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1 CARGO_TERM_COLOR=never
test "$#" = 3
R="$1"; E="$2"; P="$3"; cd "$R"
H=scripts/r99-studio-textured-gltf-trio-corrected-host
B="$E/studio-pages.build.json"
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
sourceargs=(--root "$R" --evidence "$E")
python3 -B "$H/verify.py" pre "${sourceargs[@]}"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"; node --version > "$E/node.txt"; npm --version > "$E/npm.txt"; wasm-bindgen --version > "$E/wasm-bindgen.txt"
grep -Fxq 'release: 1.101.0' "$E/rustc.txt"
grep -Fxq v24.22.3 "$E/node.txt"; grep -Fxq 11.19.1 "$E/npm.txt"; grep -Fxq 'wasm-bindgen 0.2.105' "$E/wasm-bindgen.txt"
capture() {
  local stdout="$1" stderr="$2" exitfile="$3" rc=0; shift 3
  "$@" > "$stdout" 2> "$stderr" || rc=$?
  printf '%s\n' "$rc" > "$exitfile"
}
capture "$E/pages.build.stdout" "$E/pages.build.stderr" "$E/pages.build.exit" python3 -B scripts/build_pages.py --output "$P" --report "$B"
cat "$E/pages.build.stdout" "$E/pages.build.stderr"; test "$(cat "$E/pages.build.exit")" = 0
python3 -B "$H/verify.py" binding "${sourceargs[@]}" --pages "$P"
mkdir "$E/native"
export TRIA_R99_STUDIO_NATIVE_EVIDENCE="$E/native" CARGO_TARGET_DIR="$RUNNER_TEMP/r99-studio-native-target"
rc=0
cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r99_textured_gltf_trio_tests:: -- --nocapture --test-threads=1 > "$E/native.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/native.exit"; cat "$E/native.log"; test "$rc" = 0
rc=0
cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r99_textured_gltf_trio_desired_tests::r99_native_textured_trio_desired_complete_scope -- --exact --nocapture --test-threads=1 > "$E/native-desired.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/native-desired.exit"; cat "$E/native-desired.log"; test "$rc" = 0
python3 -B "$H/verify.py" native "${sourceargs[@]}"
node --check scripts/r99-studio-textured-gltf-trio/browser.cjs
python3 -B scripts/r99-studio-textured-gltf-trio/verify.py --self-test --test-source "$R" | tee "$E/pure.log"
test ! -e "$E/raw"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r99-studio-textured-gltf-trio/browser.cjs "$R" "$R" "$P" "$B" "$E/origin.json" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r99-studio-textured-gltf-trio/verify.py --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$R" --build-source "$R" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f 1)" --expected-host "$E/expected-host.json" --evidence "$E/raw" --native "$E/native" --native-log "$E/native.log" --native-exit "$E/native.exit" --desired-native-log "$E/native-desired.log" --desired-native-exit "$E/native-desired.exit"
cat "$E/actual.stderr" "$E/guard.stderr" "$E/receipt.json"
[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
python3 -B "$H/verify.py" post "${sourceargs[@]}"
