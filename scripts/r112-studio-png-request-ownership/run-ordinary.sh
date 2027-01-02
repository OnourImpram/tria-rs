#!/usr/bin/env bash
# Exact current Pages output, frozen controlled test and actual browser. No build.
set -euo pipefail
[[ $# = 4 ]]
R="$(realpath "$1")"; P="$(realpath "$2")"; B="$(realpath "$3")"; E="$(realpath -m "$4")"
S="$(cd "$(dirname "$0")" && pwd -P)"
[[ "$S" == "$R/scripts/r112-studio-png-request-ownership" && ! -e "$E" ]]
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
node --check scripts/r112-studio-png-request-ownership.test.cjs
node --check "$S/browser.cjs"
capture prepare python3 -B scripts/r109-studio-authored-metallic/prepare-ordinary.py "$R" "$P" "$B"
capture current python3 -B "$S/prepare-ordinary.py" "$R" "$P" "$B" "$E/prepare.stdout"
capture source env TRIA_R112_STUDIO_SOURCE="$R/apps/studio/index.html" node --test --test-reporter=tap scripts/r112-studio-png-request-ownership.test.cjs
capture source-guard python3 -B "$S/verify-source.py" new "$R/apps/studio/index.html" "$E/source.stdout" "$E/source.stderr" "$E/source.exit"
capture browser node "$S/browser.cjs" "$R" "$P/studio/index.html" "$E/raw" new
capture verify python3 -B "$S/verify-browser.py" "$R" "$P/studio/index.html" "$B" "$E/raw" new
capture pair python3 -B "$S/verify-pair.py" "$S/old-pair-pin.json" "$E/source.stdout" "$E/raw"
test "$(find "$E/raw" -type f | wc -l)" = 5
# 7 captures × 4 files, node.txt, 5 raw. Final gate.exit and manifest follow.
test "$(find "$E" -type f | wc -l)" = 34
echo 'R112_PAGES_STUDIO_PNG_OWNERSHIP_HARD_PASS controlled_fixed=1 controlled_healthy=4 browser_fixed=1 browser_healthy=1 raw_browser=5 paired_healthy_exact=1 reused_pages_build=1'
