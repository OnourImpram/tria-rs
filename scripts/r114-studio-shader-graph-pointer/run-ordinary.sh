#!/usr/bin/env bash
# Exact current Pages build, one controlled source and one genuine browser; no build.
set -euo pipefail
[[ $# = 4 ]]
R="$(realpath "$1")"; P="$(realpath "$2")"; B="$(realpath "$3")"; E="$(realpath -m "$4")"
S="$(cd "$(dirname "$0")" && pwd -P)"
[[ "$S" == "$R/scripts/r114-studio-shader-graph-pointer" && ! -e "$E" ]]
mkdir -p "$E"
manifest() {
  (cd "$E" || exit 1; find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1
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
node --check scripts/r114-studio-shader-graph-pointer.test.cjs
node --check "$S/browser.cjs"
capture prepare python3 -B scripts/r109-studio-authored-metallic/prepare-ordinary.py "$R" "$P" "$B"
capture current python3 -B "$S/prepare-ordinary.py" "$R" "$P" "$B" "$E/prepare.stdout"
N="$(python3 -B -c 'import json,sys; print(json.load(open(sys.argv[1]))["inputCount"])' "$E/current.stdout")"
[[ "$N" =~ ^[1-9][0-9]*$ ]]
capture source env TRIA_R114_STUDIO_NODE_EDITOR="$R/apps/studio/node_editor.js" node --test --test-reporter=tap scripts/r114-studio-shader-graph-pointer.test.cjs
capture browser timeout 8m node "$S/browser.cjs" new "$R" "$P/studio/index.html" "$B" "$E/raw"
capture verify python3 -B "$S/verify.py" new "$R" "$P/studio/index.html" "$B" "$E/raw" "$E/source.stdout" "$E/source.stderr" "$E/source.exit" "$E/browser.stdout" "$E/browser.stderr" "$E/browser.exit" --expected-editor-sha256 b3ed79fb759c3e3f68b08a3ec5627934453548e0fcff38bdf119e3f76e5f185e --expected-compiler-count "$N" --chromium-version 151.0.7922.34
capture pair python3 -B "$S/verify-pair.py" "$S/old-pair-pin.json" "$E/source.stdout" "$E/raw"
test "$(find "$E/raw" -type f | wc -l)" = 31
# 6 captures × 4 files, node.txt and 31 raw. Final gate.exit and manifest follow.
test "$(find "$E" -type f | wc -l)" = 56
echo 'R114_PAGES_STUDIO_GRAPH_POINTER_HARD_PASS controlled_fixed=4 controlled_healthy=2 browser_fixed=1 browser_healthy=1 raw_browser=31 paired_native=30 paired_layout=10 reused_pages_build=1'
