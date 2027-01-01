#!/usr/bin/env bash
# One same-job Pages output, frozen controlled source test and fresh browser.
set -euo pipefail
[[ $# = 4 ]]
R="$(realpath "$1")"; P="$(realpath "$2")"; B="$(realpath "$3")"; E="$(realpath -m "$4")"
S="$(cd "$(dirname "$0")" && pwd -P)"
[[ "$S" == "$R/scripts/r110-studio-tab-ownership" && ! -e "$E" ]]
mkdir -p "$E"
manifest() {
  (cd "$E"; find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1
   test -s SHA256SUMS && sha256sum --strict -c SHA256SUMS >/dev/null)
}
finish() {
  local rc=$?; trap - EXIT
  printf '%s\n' "$rc" > "$E/gate.exit"
  if ! manifest; then rc=1; printf '%s\n' "$rc" > "$E/gate.exit"; manifest || true; fi
  exit "$rc"
}
trap finish EXIT
capture() {
  local tag=$1 rc=0; shift
  printf '%q ' "$@" > "$E/$tag.command"; printf '\n' >> "$E/$tag.command"
  "$@" > "$E/$tag.stdout" 2> "$E/$tag.stderr" || rc=$?
  printf '%s\n' "$rc" > "$E/$tag.exit"
  cat "$E/$tag.stdout"; cat "$E/$tag.stderr" >&2
  [[ "$rc" == 0 && ! -s "$E/$tag.stderr" ]]
}
cd "$R"
node --version > "$E/node.txt"
[[ "$(cat "$E/node.txt")" =~ ^v24\.[0-9]+\.[0-9]+$ ]]
node --check scripts/r110-studio-tab-modifier-ownership.test.cjs
node --check "$S/browser.cjs"
# This is the already-admitted current-source Pages binding verifier, NOT a
# second compiler/build. Keep the previous R109 gate and its historical raw intact.
capture prepare python3 -B scripts/r109-studio-authored-metallic/prepare-ordinary.py "$R" "$P" "$B"
capture current python3 -B "$S/verify.py" current "$R" "$P" "$B" "$E"
capture pure env TRIA_R110_STUDIO_SOURCE="$R/apps/studio/index.html" node --test --test-reporter=tap scripts/r110-studio-tab-modifier-ownership.test.cjs
capture browser node "$S/browser.cjs" "$P" "$E/prepare.stdout" "$E/raw"
capture verify python3 -B "$S/verify.py" verify "$R" "$P" "$B" "$E"
test "$(find "$E/raw" -type f | wc -l)" = 17
# 5 captures × command/stdout/stderr/exit, node.txt, 17 raw and final gate.exit.
test "$(find "$E" -type f | wc -l)" = 38
echo 'R110_PAGES_STUDIO_TAB_OWNERSHIP_HARD_PASS pure_corrected=6 pure_healthy=8 browser_corrected=5 browser_healthy=12 browser_raw=17 altgraph_controlled_only=1 reused_pages_build=1'
