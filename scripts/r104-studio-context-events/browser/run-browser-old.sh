#!/usr/bin/env bash
# One actual hosted old browser using already accepted main Pages TAR; no WASM
# or product rebuild, no external network in browser, no provider download here.
set -euo pipefail
[[ $# = 3 ]] || { echo "usage: $0 BASE_SOURCE ACCEPTED_ARTIFACT_TAR EVIDENCE" >&2; exit 2; }
R="$(realpath "$1")"; TAR="$(realpath "$2")"; E="$(realpath -m "$3")"
S="$(cd "$(dirname "$0")" && pwd -P)"; T="$(git -C "$S" rev-parse --show-toplevel)"
[[ ! -e "$E" ]]; mkdir -p "$E"
TMP="$(mktemp -d)"
manifest(){ (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
finish(){ local rc=$?;trap - EXIT;manifest || rc=1;rm -rf "$TMP";exit "$rc"; }
trap finish EXIT
capture(){
 local k="$1" expect="$2" rc=0;shift 2
 "$@" > "$E/$k.json" 2> "$E/$k.stderr" || rc=$?
 printf '%s\n' "$rc" > "$E/$k.exit"
 [[ "$rc" == "$expect" ]]
}
[[ "$(git -C "$T" rev-parse HEAD)" == "$GITHUB_SHA" ]]
[[ "$(git -C "$T" rev-list --parents -n 1 HEAD | cut -d' ' -f2-)" == af32491d0322505f51a4ea17528c97a077cb59b8 ]]
node --check "$S/browser.cjs"
capture prepare 0 python3 -B "$S/prepare-browser.py" "$R" "$TAR" "$TMP/pages"
[[ ! -s "$E/prepare.stderr" ]]
capture browser 1 node "$S/browser.cjs" "$T" "$R" "$TMP/pages" "$E/prepare.json" "$E/raw"
[[ ! -s "$E/browser.stderr" ]]
capture verify 0 python3 -B "$S/verify-browser.py" "$T" "$R" "$E"
[[ ! -s "$E/verify.stderr" ]]
manifest
test "$(wc -l < "$E/SHA256SUMS")" = 19
trap - EXIT
rm -rf "$TMP"
echo 'R104_STUDIO_CONTEXT_BROWSER_OLD_HARD_PASS old_red=2 healthy=1 genuine_native_control=1 untrusted_detached=2 actual_png=7 raw=10 manifest=19 archive=20 reused_accepted_main_build=1'
