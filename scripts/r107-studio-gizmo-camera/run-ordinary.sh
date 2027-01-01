#!/usr/bin/env bash
# Real current browser once, using the sole existing ordinary Pages build.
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
[[ "$T" == "$R" && "$(git -C "$R" rev-parse HEAD)" == "$GITHUB_SHA" && "$GITHUB_JOB" == build ]]
node --version > "$E/node.txt"
[[ "$(cat "$E/node.txt")" =~ ^v24\.[0-9]+\.[0-9]+$ ]]
{ git -C "$T" rev-parse HEAD 'HEAD^{tree}';git -C "$R" rev-parse HEAD 'HEAD^{tree}'; } > "$E/source-origin.txt"
# Full Pages and actual binding are already retained by the ordinary job.
node --check "$S/ordinary-browser.cjs"
capture prepare prepare.json python3 -B "$S/prepare-ordinary.py" "$T" "$R" "$P" "$B"
[[ ! -s "$E/prepare.stderr" ]]
capture browser browser.json node "$S/ordinary-browser.cjs" "$T" "$R" "$P" "$E/prepare.json" "$E/raw"
[[ ! -s "$E/browser.stderr" ]]
capture verify verify.json python3 -B "$S/verify-ordinary.py" "$T" "$R" "$P" "$B" "$E"
[[ ! -s "$E/verify.stderr" ]]
python3 -B - "$E" <<'PY'
import json,sys
from pathlib import Path
e=Path(sys.argv[1]);load=lambda n:json.loads((e/n).read_bytes());p,b,r=map(load,('prepare.json','browser.json','verify.json'))
assert r['source']==p['source']==p['host']==b['source']['source']==b['source']['host']
assert r['runner']==p['runner']==p['compileOrigin']==b['source']['runner']==b['source']['compileOrigin']
assert p['studio']==b['source']['studio'] and r['acceptedOld']==p['acceptedOld']==b['source']['acceptedOld']
assert p['reusedCurrentPagesBuild'] is b['source']['reusedCurrentPagesBuild'] is r['reusedCurrentPagesBuild'] is True
assert p['reusedAcceptedMain'] is b['source']['reusedAcceptedMain'] is False
assert (r['fixed'],r['oldRed'],r['healthy'],r['rgba'],r['documents'],r['traces'],r['rawFiles'])==(4,0,4,70,70,8,148)
assert tuple(r['oldJoin'][k]for k in ('pixelSame','pixelCorrectedBaseline','documentSame','documentCorrectedBaseline'))==(41,29,41,29)
assert r['actualCurrentDirectCameraInert'] is r['actualCurrentFullMotionPreserved'] is True and r['actualAuthoredDivergenceCount']==0
assert len(p['files'])==37 and len([f for f in e.rglob('*')if f.is_file()])==159
PY
manifest
test "$(wc -l < "$E/SHA256SUMS")" = 159
trap - EXIT
echo 'R107_PAGES_STUDIO_GIZMO_CAMERA_HARD_PASS fixed=4 old_red=0 healthy=4 rgba=70 documents=70 traces=8 raw=148 pixel_same=41 pixel_corrected_old_baseline=29 document_same=41 document_corrected_old_baseline=29 manifest=159 archive=160 actual_pages=37 reused_pages_build=1 direct_camera_inert=1'
