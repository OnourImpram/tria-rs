#!/usr/bin/env bash
# Isolated old control only. Actual accepted previous main Pages bytes, no build.
set -euo pipefail
[[ $# = 4 ]] || { echo "usage: $0 BASE PAGES BINDING EVIDENCE" >&2; exit 2; }
R="$(realpath "$1")"; P="$(realpath "$2")"; B="$(realpath "$3")"; E="$(realpath -m "$4")"
S="$(cd "$(dirname "$0")" && pwd -P)"; T="$(git -C "$S" rev-parse --show-toplevel)"
[[ ! -e "$E" ]];mkdir -p "$E"
manifest(){ (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
finish(){ local rc=$?;trap - EXIT;manifest || rc=1;exit "$rc"; }
trap finish EXIT
capture(){
 local want="$1" k="$2" out="$3" rc=0;shift 3
 "$@" > "$E/$out" 2> "$E/$k.stderr" || rc=$?
 printf '%s\n' "$rc" > "$E/$k.exit"
 [[ "$rc" == "$want" ]]
}
[[ "$(git -C "$T" rev-parse HEAD)" == "$GITHUB_SHA" ]]
[[ "$(git -C "$R" rev-parse HEAD)" == e962137a1b61ae4a4b923966d8e082dcef0f54ac ]]
[[ "$(git -C "$R" rev-parse 'HEAD^{tree}')" == 5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0 ]]
node --version > "$E/node.txt"
{ git -C "$T" rev-parse HEAD 'HEAD^{tree}';git -C "$R" rev-parse HEAD 'HEAD^{tree}'; } > "$E/source-origin.txt"
node --check "$S/modifier-routing.test.cjs"
node --check "$S/browser.cjs"
capture 1 pure pure.tap env TRIA_R105_STUDIO_SOURCE="$R/apps/studio/index.html" node --test --test-reporter=tap "$S/modifier-routing.test.cjs"
[[ ! -s "$E/pure.stderr" ]]
capture 0 pure-verify pure.receipt.json python3 -B "$S/verify-pure.py" --host "$T" --source "$R" --mode old --tap "$E/pure.tap" --stderr "$E/pure.stderr" --exit "$E/pure.exit"
[[ ! -s "$E/pure-verify.stderr" ]]
capture 0 prepare prepare.json python3 -B "$S/prepare-old.py" "$T" "$R" "$P" "$B"
[[ ! -s "$E/prepare.stderr" ]]
capture 1 browser browser.json node "$S/browser.cjs" "$T" "$R" "$P" "$E/prepare.json" "$E/raw"
[[ ! -s "$E/browser.stderr" ]]
capture 0 verify verify.json python3 -B "$S/verify-browser.py" "$T" "$R" "$P" "$B" "$E"
[[ ! -s "$E/verify.stderr" ]]
manifest
test "$(wc -l < "$E/SHA256SUMS")" = 47
trap - EXIT
echo 'R105_STUDIO_MODIFIER_OLD_HARD_PASS pure_red=14 pure_healthy=21 browser_old_red=5 browser_healthy=4 rgba=21 traces=9 raw=30 manifest=47 archive=48 reused_accepted_main=1'
