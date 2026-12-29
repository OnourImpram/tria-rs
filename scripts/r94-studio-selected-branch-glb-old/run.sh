#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_NO_LAZY_FETCH=1
test "$#" = 5
R="$1"; B="$2"; D="$3"; P="$4"; E="$5"
cd "$R"
H=scripts/r94-studio-selected-branch-glb-old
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
common=(--root "$R" --base "$B" --download "$D" --pages "$P" --evidence "$E")
python3 -B "$H/verify.py" pre "${common[@]}"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"
node --version > "$E/node.txt"; npm --version > "$E/npm.txt"
grep -Fxq 'release: 1.101.0' "$E/rustc.txt"
grep -Fxq 'v24.22.3' "$E/node.txt"; grep -Fxq '11.19.1' "$E/npm.txt"
capture() {
  local stdout="$1" stderr="$2" exitfile="$3" rc=0; shift 3
  "$@" > "$stdout" 2> "$stderr" || rc=$?
  printf '%s\n' "$rc" > "$exitfile"
}
test ! -e "$E/native"
capture "$E/native.stdout" "$E/native.stderr" "$E/native.exit" env TRIA_R94_BRANCH_GLB_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r94_selected_branch_glb_tests::r94_native_whole_and_independent_selected_branch_glb_reference -- --exact --nocapture --test-threads=1
cat "$E/native.stdout" "$E/native.stderr"
test "$(cat "$E/native.exit")" = 0
python3 -B "$H/verify.py" native "${common[@]}"
node --check scripts/r94-studio-selected-branch-glb/browser.cjs
python3 -B scripts/r94-studio-selected-branch-glb/verify-selected-branch.py --self-test | tee "$E/pure.log"
test ! -e "$E/raw"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r94-studio-selected-branch-glb/browser.cjs "$R" "$B" "$P" "$F" "$E/origin.json" "$E/native" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r94-studio-selected-branch-glb/verify-selected-branch.py --expect old --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$R" --build-source "$B" --pages "$P" --binding "$F" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f 1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d ' ' -f 1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d ' ' -f 1)" --evidence "$E/raw"
cat "$E/actual.stderr" "$E/guard.stderr" "$E/receipt.json"
[[ "$(cat "$E/actual.exit")" = 1 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
