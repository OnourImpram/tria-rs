#!/usr/bin/env bash
# Actual current browser against fresh exact product-only lane Pages build
# already produced in this same hosted job; no additional build or archive fetch.
set -euo pipefail
[[ $# = 4 ]] || { echo "usage: $0 SOURCE PAGES BINDING EVIDENCE" >&2; exit 2; }
R="$(realpath "$1")"; P="$(realpath "$2")"; B="$(realpath "$3")"; E="$(realpath -m "$4")"
S="$(cd "$(dirname "$0")" && pwd -P)"; T="$(git -C "$S" rev-parse --show-toplevel)"
[[ ! -e "$E" ]]; mkdir -p "$E"
manifest(){ (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
finish(){ local rc=$?;trap - EXIT;manifest || rc=1;exit "$rc"; }
trap finish EXIT
capture(){
 local k="$1" rc=0;shift
 "$@" > "$E/$k.json" 2> "$E/$k.stderr" || rc=$?
 printf '%s\n' "$rc" > "$E/$k.exit"
 [[ "$rc" == 0 ]]
}
[[ "$(git -C "$T" rev-parse HEAD)" == "$GITHUB_SHA" ]]
[[ "$(git -C "$T" rev-list --parents -n1 HEAD | cut -d' ' -f2-)" == af32491d0322505f51a4ea17528c97a077cb59b8 ]]
[[ "$(git -C "$R" rev-parse 'HEAD^{tree}')" == 7f15a79fa41e59fdce1823d85d1fd04a2085d09b ]]
node --check "$S/browser.cjs"
capture prepare python3 -B "$S/prepare-current.py" "$T" "$R" "$P" "$B"
[[ ! -s "$E/prepare.stderr" ]]
capture browser node "$S/browser.cjs" "$T" "$R" "$P" "$E/prepare.json" "$E/raw"
[[ ! -s "$E/browser.stderr" ]]
capture verify python3 -B "$S/verify-current.py" "$T" "$R" "$P" "$B" "$E"
[[ ! -s "$E/verify.stderr" ]]
manifest
test "$(wc -l < "$E/SHA256SUMS")" = 19
trap - EXIT
echo 'R104_STUDIO_CONTEXT_BROWSER_NEW_HARD_PASS old_red=0 fixed=2 healthy=1 genuine_native_control=1 ignored_untrusted_detached=2 actual_png=7 raw=10 manifest=19 archive=20 reused_current_lane_build=1'
