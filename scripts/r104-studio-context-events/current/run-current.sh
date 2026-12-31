#!/usr/bin/env bash
# One ordinary controlled pure witness and actual browser witness, using the
# existing bound fresh Pages build. No second compilation or browser run.
set -euo pipefail
[[ $# = 4 ]] || { echo "usage: $0 ROOT PAGES BINDING EVIDENCE" >&2; exit 2; }
R="$(realpath "$1")"; P="$(realpath "$2")"; B="$(realpath "$3")"; E="$(realpath -m "$4")"
S="$R/scripts/r104-studio-context-events"; C="$S/current"
[[ ! -e "$E" ]]; mkdir -p "$E"
manifest(){ (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
finish(){ local rc=$?;trap - EXIT;manifest || rc=1;exit "$rc"; }
trap finish EXIT
capture(){
 local k="$1" rc=0;shift
 "$@" > "$E/browser/$k.json" 2> "$E/browser/$k.stderr" || rc=$?
 printf '%s\n' "$rc" > "$E/browser/$k.exit"
 [[ "$rc" == 0 ]]
}
cd "$R"
[[ "$(git rev-parse HEAD)" == "$GITHUB_SHA" ]]
test -z "$(git status --porcelain --untracked-files=no)"
rc=0
bash "$S/run-pure.sh" green "$R" "$(git rev-parse HEAD)" "$(git rev-parse 'HEAD^{tree}')" "$E/pure" || rc=$?
# Retain the complete verified nested ledger as a data member rather than
# overlapping ordinary Pages evidence manifests; root manifest covers it.
if [[ -f "$E/pure/SHA256SUMS" ]]; then
 mv "$E/pure/SHA256SUMS" "$E/pure/verified-SHA256SUMS"
fi
[[ "$rc" == 0 ]]
mkdir "$E/browser"
node --check "$C/browser.cjs"
capture prepare python3 -B "$C/prepare-current.py" "$R" "$R" "$P" "$B"
[[ ! -s "$E/browser/prepare.stderr" ]]
capture browser node "$C/browser.cjs" "$R" "$R" "$P" "$E/browser/prepare.json" "$E/browser/raw"
[[ ! -s "$E/browser/browser.stderr" ]]
capture verify python3 -B "$C/verify-current.py" "$R" "$R" "$P" "$B" "$E/browser"
[[ ! -s "$E/browser/verify.stderr" ]]
python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);load=lambda n:json.loads((e/n).read_bytes())
a,b=load('pure/original.receipt.json'),load('pure/supplemental.receipt.json')
p=load('browser/prepare.json');r=load('browser/verify.json');actual=load('browser/browser.json')
assert a['source']==b['source'] and (a['healthy'],b['healthy'])==(3,1)
assert (a['requiredPassed'],b['requiredPassed'],a['requiredRed'],b['requiredRed'])==(3,3,0,0)
assert a['source']['commit']==p['source']['commit'] and a['source']['tree']==p['source']['tree'] and a['source']['htmlSha256']==p['template']['sha256']
assert r['schema']=='tria-r104-studio-context-browser-independent-ordinary-v1'
assert r['source']==actual['source'] and r['source']['host']==r['source']['source']==p['host']==p['source']
assert r['source']['currentRunner']==r['source']['compileOrigin']==p['compileOrigin'] and r['source']['currentBuildReused'] is True
assert r['source']['studio']==p['studio'] and p['pagesFiles']==37
assert (r['fixed'],r['healthy'],r['oldRed'],r['rawFiles'],r['pngs'])==(2,1,0,10,7)
assert all((e/'pure'/f'{n}.exit').read_bytes()==b'0\n'and (e/'pure'/f'{n}.stderr').read_bytes()==b''for n in ('original','supplemental'))
assert all((e/'browser'/f'{n}.exit').read_bytes()==b'0\n'and (e/'browser'/f'{n}.stderr').read_bytes()==b''for n in ('prepare','browser','verify'))
h=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
ledger=e/'pure/verified-SHA256SUMS';rows={}
for line in ledger.read_text().splitlines():
 digest,name=line.split('  ',1);name=name.removeprefix('./')
 assert name not in rows and '/' not in name and h(e/'pure'/name)==digest
 rows[name]=digest
assert len(rows)==10 and set(rows)=={q.name for q in (e/'pure').iterdir()if q!=ledger}
assert len([q for q in e.rglob('*')if q.is_file()])==30
PY
manifest
test "$(wc -l < "$E/SHA256SUMS")" = 30
test -z "$(git status --porcelain --untracked-files=no)"
trap - EXIT
echo 'R104_PAGES_STUDIO_CONTEXT_OWNERSHIP_HARD_PASS fixed=2 healthy=1 old_red=0 pure_corrected=6 pure_healthy=4 genuine_native_control=1 ignored_untrusted_detached=2 actual_png=7 raw=10 manifest=30 archive=31 reused_pages_build=1'
