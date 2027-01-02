#!/usr/bin/env bash
# Exact current Pages build, one controlled source and one genuine browser; no build.
set -euo pipefail
[[ $# = 4 ]]
R="$(realpath "$1")"; P="$(realpath "$2")"; B="$(realpath "$3")"; E="$(realpath -m "$4")"
S="$(cd "$(dirname "$0")" && pwd -P)"
[[ "$S" == "$R/scripts/r113-studio-timeline-gizmo" && ! -e "$E" ]]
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
node --check scripts/r113-studio-timeline-gizmo.test.cjs
node --check "$S/browser.cjs"
capture prepare python3 -B scripts/r109-studio-authored-metallic/prepare-ordinary.py "$R" "$P" "$B"
capture current python3 -B "$S/prepare-ordinary.py" "$R" "$P" "$B" "$E/prepare.stdout"
N="$(python3 -B -c 'import json,sys; print(json.load(open(sys.argv[1]))["inputCount"])' "$E/current.stdout")"
[[ "$N" =~ ^[1-9][0-9]*$ ]]
capture source env TRIA_R113_STUDIO_SOURCE="$R/apps/studio/index.html" node --test --test-reporter=tap scripts/r113-studio-timeline-gizmo.test.cjs
capture browser node "$S/browser.cjs" new "$R" "$P/studio/index.html" "$B" "$E/raw"
capture verify python3 -B "$S/verify-current.py" new "$R" "$P/studio/index.html" "$B" "$E/raw" "$E/source.stdout" "$E/source.stderr" "$E/source.exit" "$E/browser.stdout" "$E/browser.stderr" "$E/browser.exit" --expected-template-sha256 a9833d4e48fb903188ca649fb4c84b0db4d52f7b9845faa0a6b447acd7703246 --expected-compiler-count "$N" --chromium-version 151.0.7922.34
capture pair python3 -B "$S/verify-pair.py" "$S/old-pair-pin.json" "$E/source.stdout" "$E/raw"
test "$(find "$E/raw" -type f | wc -l)" = 59
# 6 captures × 4 files, node.txt and 59 raw. Final gate.exit and manifest follow.
test "$(find "$E" -type f | wc -l)" = 84
echo 'R113_PAGES_STUDIO_TIMELINE_GIZMO_HARD_PASS controlled_fixed=2 controlled_healthy=3 browser_fixed=2 browser_healthy=2 raw_browser=59 paired_native_camera_pose=13 reused_pages_build=1'
