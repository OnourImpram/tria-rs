#!/usr/bin/env bash
# One current controlled witness and real browser witness using the one already-produced fresh isolated Pages build.
set -euo pipefail
[[ $# = 4 ]] || { echo "usage: $0 SOURCE PAGES BINDING EVIDENCE" >&2; exit 2; }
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
[[ "$(git -C "$T" rev-parse HEAD)" == "$GITHUB_SHA" ]]
[[ "$(git -C "$R" rev-parse 'HEAD^{tree}')" == 4365a220c75166e19f65375b0b0345500288260a ]]
[[ "$(git -C "$R" rev-parse 'HEAD^')" == e962137a1b61ae4a4b923966d8e082dcef0f54ac ]]
node --version > "$E/node.txt"
[[ "$(cat "$E/node.txt")" == v24.24.0 ]]
{ git -C "$T" rev-parse HEAD 'HEAD^{tree}';git -C "$R" rev-parse HEAD 'HEAD^{tree}'; } > "$E/source-origin.txt"
# Preserve the exact same-job Pages bytes (including .nojekyll) and current compiler binding.
cp -a "$P" "$E/pages"
cp "$B" "$E/studio-pages.build.json"
P="$E/pages";B="$E/studio-pages.build.json"
node --check "$S/modifier-routing.test.cjs"
node --check "$S/current-browser.cjs"
capture pure pure.tap env TRIA_R105_STUDIO_SOURCE="$R/apps/studio/index.html" node --test --test-reporter=tap "$S/modifier-routing.test.cjs"
[[ ! -s "$E/pure.stderr" ]]
capture pure-verify pure.receipt.json python3 -B "$S/verify-pure.py" --host "$T" --source "$R" --mode green --tap "$E/pure.tap" --stderr "$E/pure.stderr" --exit "$E/pure.exit"
[[ ! -s "$E/pure-verify.stderr" ]]
capture prepare prepare.json python3 -B "$S/prepare-current.py" "$T" "$R" "$P" "$B"
[[ ! -s "$E/prepare.stderr" ]]
capture browser browser.json node "$S/current-browser.cjs" "$T" "$R" "$P" "$E/prepare.json" "$E/raw"
[[ ! -s "$E/browser.stderr" ]]
capture verify verify.json python3 -B "$S/verify-current.py" "$T" "$R" "$P" "$B" "$E"
[[ ! -s "$E/verify.stderr" ]]
python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);load=lambda n:json.loads((e/n).read_bytes())
a,p,b,r=map(load,('pure.receipt.json','prepare.json','browser.json','verify.json'))
assert (a['requiredPassed'],a['requiredRed'],a['healthy'])==(14,0,21)
assert a['source']['commit']==p['source']['commit'] and a['source']['tree']==p['source']['tree'] and a['source']['htmlSha256']==p['template']['sha256'] and a['source']['blockSha256']==p['handlerBlockSha256']
assert r['source']==b['source'] and r['source']['source']==p['source'] and r['source']['host']==p['host'] and r['source']['runner']==r['source']['compileOrigin']==p['runner']==p['compileOrigin']
assert r['source']['studio']==p['studio'] and r['source']['acceptedOld']==p['acceptedOld'] and p['reusedAcceptedMain'] is r['source']['reusedAcceptedMain'] is False
assert (r['oldRed'],r['fixed'],r['healthy'],r['rawFiles'],r['rgbaFrames'])==(0,5,4,30,21)
assert (r['oldJoin']['sameNameFrames'],r['oldJoin']['correctedToOldBaseline'],len(r['trustedTransport']))==(16,5,2)
assert len(p['files'])==37 and len([q for q in e.rglob('*')if q.is_file()])==85
PY
manifest
test "$(wc -l < "$E/SHA256SUMS")" = 85
trap - EXIT
echo 'R105_STUDIO_MODIFIER_CURRENT_HARD_PASS pure_corrected=14 pure_healthy=21 browser_fixed=5 browser_healthy=4 rgba=21 traces=9 raw=30 old_same_name=16 old_baseline=5 trusted_native_file=2 fresh_pages=37 manifest=85 archive=86'
