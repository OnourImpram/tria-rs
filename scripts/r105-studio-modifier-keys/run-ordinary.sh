#!/usr/bin/env bash
# One ordinary controlled witness and real browser witness using the existing same-job Pages build.
set -euo pipefail
[[ $# = 4 ]] || { echo "usage: $0 ROOT PAGES BINDING EVIDENCE" >&2; exit 2; }
R="$(realpath "$1")"; P="$(realpath "$2")"; B="$(realpath "$3")"; E="$(realpath -m "$4")"
S="$(cd "$(dirname "$0")" && pwd -P)"; T="$(git -C "$S" rev-parse --show-toplevel)"
[[ ! -e "$E" ]];mkdir -p "$E"
manifest(){ (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
finish(){ local rc=$?;trap - EXIT;manifest || rc=1;exit "$rc"; }
trap finish EXIT
capture(){
 local k="$1" out="$2" rc=0;shift 2
 "$@" > "$E/$out" 2> "$E/$k.stderr" || rc=$?
 printf '%s\n' "$rc" > "$E/$k.exit"
 [[ "$rc" == 0 ]]
}
[[ "$T" == "$R" && "$(git -C "$R" rev-parse HEAD)" == "$GITHUB_SHA" ]]
[[ "$GITHUB_JOB" == build ]]
node --version > "$E/node.txt"
[[ "$(cat "$E/node.txt")" =~ ^v24\.[0-9]+\.[0-9]+$ ]]
{ git -C "$T" rev-parse HEAD 'HEAD^{tree}';git -C "$R" rev-parse HEAD 'HEAD^{tree}'; } > "$E/source-origin.txt"
# The ordinary Pages output and binding are uploaded by their existing job steps. Do not duplicate them.
node --check "$S/modifier-routing.test.cjs"
node --check "$S/ordinary-browser.cjs"
capture pure pure.tap env TRIA_R105_STUDIO_SOURCE="$R/apps/studio/index.html" node --test --test-reporter=tap "$S/modifier-routing.test.cjs"
[[ ! -s "$E/pure.stderr" ]]
capture pure-verify pure.receipt.json python3 -B "$S/verify-pure.py" --host "$T" --source "$R" --mode green --tap "$E/pure.tap" --stderr "$E/pure.stderr" --exit "$E/pure.exit"
[[ ! -s "$E/pure-verify.stderr" ]]
capture prepare prepare.json python3 -B "$S/prepare-ordinary.py" "$T" "$R" "$P" "$B"
[[ ! -s "$E/prepare.stderr" ]]
capture browser browser.json node "$S/ordinary-browser.cjs" "$T" "$R" "$P" "$E/prepare.json" "$E/raw"
[[ ! -s "$E/browser.stderr" ]]
capture verify verify.json python3 -B "$S/verify-ordinary.py" "$T" "$R" "$P" "$B" "$E"
[[ ! -s "$E/verify.stderr" ]]
python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);load=lambda n:json.loads((e/n).read_bytes())
a,p,b,r=map(load,('pure.receipt.json','prepare.json','browser.json','verify.json'))
assert (a['requiredPassed'],a['requiredRed'],a['healthy'])==(14,0,21)
assert a['source']['commit']==p['source']['commit'] and a['source']['tree']==p['source']['tree'] and a['source']['htmlSha256']==p['template']['sha256'] and a['source']['blockSha256']==p['handlerBlockSha256']
assert r['source']==b['source'] and r['source']['source']==p['source'] and r['source']['host']==p['host'] and r['source']['runner']==r['source']['compileOrigin']==p['runner']==p['compileOrigin']
assert r['source']['studio']==p['studio'] and r['source']['acceptedOld']==p['acceptedOld'] and p['reusedAcceptedMain'] is r['source']['reusedAcceptedMain'] is False and p['reusedCurrentPagesBuild'] is r['source']['reusedCurrentPagesBuild'] is True
assert (r['oldRed'],r['fixed'],r['healthy'],r['rawFiles'],r['rgbaFrames'])==(0,5,4,30,21)
assert (r['oldJoin']['sameNameFrames'],r['oldJoin']['correctedToOldBaseline'],len(r['trustedTransport']))==(16,5,2)
assert len(p['files'])==37 and len([q for q in e.rglob('*')if q.is_file()])==47
PY
manifest
test "$(wc -l < "$E/SHA256SUMS")" = 47
trap - EXIT
echo 'R105_PAGES_STUDIO_MODIFIER_OWNERSHIP_HARD_PASS pure_corrected=14 pure_healthy=21 browser_fixed=5 browser_healthy=4 rgba=21 traces=9 raw=30 old_same_name=16 old_baseline=5 trusted_native_file=2 reused_pages_build=1 manifest=47 archive=48'
