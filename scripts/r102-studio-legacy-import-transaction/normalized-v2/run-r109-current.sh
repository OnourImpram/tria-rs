#!/usr/bin/env bash
# Current-only, same-job proof on sole already-bound fresh Pages Studio.
set -euo pipefail
[[ $# = 4 ]] || { echo "usage: $0 ROOT PAGES BINDING EVIDENCE" >&2; exit 2; }
R="$(realpath "$1")"; P="$(realpath "$2")"; B="$(realpath "$3")"; E="$(realpath -m "$4")"
[[ ! -e "$E" ]]; mkdir -p "$E"
S="$R/scripts/r102-studio-legacy-import-transaction/normalized-v2"
cd "$R"
manifest() {
  ( cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null )
}
finish() { local rc=$?; trap - EXIT; manifest || rc=1; exit "$rc"; }
trap finish EXIT
capture() {
  local stdout="$1" stderr="$2" status="$3"; shift 3
  local rc=0
  "$@" >"$stdout" 2>"$stderr" || rc=$?
  printf '%s\n' "$rc" >"$status"; [[ "$rc" = 0 ]]
}
capture "$E/prepare.stdout" "$E/prepare.stderr" "$E/prepare.exit" python3 -B "$S/prepare-current.py" --test-source "$R" --build-source "$R" --pages "$P" --binding "$B" --out "$E"
[[ ! -s "$E/prepare.stderr" ]]
capture "$E/source-check.actual.json" "$E/source-check.stderr" "$E/source-check.exit" node "$S/source-check-r109.cjs" "$R/apps/studio/index.html"
[[ ! -s "$E/source-check.stderr" ]]
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node "$S/browser.cjs" "$R" "$R" "$P" "$B" "$E/origin.json" "$E/raw"
[[ ! -s "$E/actual.stderr" ]]
origin_sha="$(sha256sum "$E/origin.json" | cut -d' ' -f1)"
capture "$E/receipt.json" "$E/verify.stderr" "$E/verify.exit" python3 -B "$S/verify.py" --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$R" --build-source "$R" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$origin_sha" --expected-host "$E/expected-host.json" --evidence "$E/raw"
[[ ! -s "$E/verify.stderr" ]]
python3 -B - "$E" "$S" <<'PY'
import hashlib,json,subprocess,sys
from pathlib import Path
e=Path(sys.argv[1]);read=lambda n:json.loads((e/n).read_bytes())
r=read('receipt.json');a=read('actual.json');o=read('origin.json');h=read('expected-host.json');p=read('source-check.actual.json')
assert r['schema']=='tria-r102-studio-legacy-import-transaction-receipt-v2' and r['classification']=='confirmed_stale_legacy_replacement_discard' and r['result']=='desired' and r['actualTargetPassed'] is a['targetPassed'] is True and r['actualRunnerExit']==0
assert a['schema']=='tria-r102-studio-legacy-import-transaction-v2' and a['browser']=='151.0.7922.34' and a['playwright']=='1.62.1' and a['signals']==dict(errors=[],external=[],http=[])
s=r['source'];assert s==a['source'] and s['isOld'] is False and s['normalization']==o['normalization']=='gizmo-overlay-paired-hidden-full-frame-v2'
assert dict(commit=s['commit'],tree=s['tree'])==dict(commit=s['buildCommit'],tree=s['buildTree'])==h['host']==h['build']==o['source']
assert dict(runId=s['runId'],attempt=s['attempt'],job=s['job'])==s['compileOrigin']==h['runner']==o['compileOrigin']
raw=(e/'actual.json').read_bytes();assert s['built']==o['studio'] and r['raw']==dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
assert p['scope'].startswith('exact candidate JavaScript handler extracted from source; controlled stubs') and p['sourceSha256']==s['files']['apps/studio/index.html']['sha256'] and p['total']==len(p['passes'])==23 and all(x['pass'] is True for x in p['passes'])
# Bind the current-only controlled fixture and wrapper separately from the
# unchanged historical browser/verifier provenance contract.
folder=Path(sys.argv[2]);root=folder.parents[2]
for name in ('source-check-r109.cjs','run-r109-current.sh'):
    f=folder/name;assert f.read_bytes()==subprocess.check_output(['git','-C',str(root),'show','HEAD:'+str(f.relative_to(root))])
assert p['currentObserver']==dict(schema='r109-authored-metallic-sync-v1',sha256=hashlib.sha256((folder/'source-check-r109.cjs').read_bytes()).hexdigest(),loadHooks=2,pointerHooks=1)
assert r['rawFiles']==498 and r['rowsPerLane']==43 and r['noJs']==2 and r['hdrPolicy']=='in_place_extension_and_magic_retained'
assert [x['view'] for x in r['lanes']]==['desktop','mobile']
for x in r['lanes']:
    assert x['rows']==43 and x['actualChooserCount']==19 and x['oldRedCount']==0 and x['fixedCount']==4 and x['cases']==['retained']*4
    assert x['healthyRetained']==['single','pair','wrong','cancel','rehabilitate','hdr-extension','hdr-magic-during-redo','overlay-only-held-read']
assert all((e/n).read_bytes()==b'0\n' for n in ('prepare.exit','source-check.exit','actual.exit','verify.exit'))
assert all((e/n).read_bytes()==b'' for n in ('prepare.stderr','source-check.stderr','actual.stderr','verify.stderr'))
meta={'origin.json','expected-host.json','prepare.stdout','prepare.stderr','prepare.exit','source-check.actual.json','source-check.stderr','source-check.exit','actual.json','actual.stderr','actual.exit','receipt.json','verify.stderr','verify.exit'}
assert len(meta)==14 and {x.name for x in e.iterdir()if x.is_file()}==meta
assert len(list((e/'raw').iterdir()))==498 and sum(x.is_file()for x in e.rglob('*'))==512
PY
manifest
test "$(wc -l < "$E/SHA256SUMS")" = 512
test -z "$(git status --porcelain --untracked-files=no)"
trap - EXIT
echo 'R102_PAGES_LEGACY_IMPORT_TRANSACTION_HARD_PASS browser=498 rows_per_lane=43 choosers_per_lane=19 fixed=8 healthy=16 nojs=2 pure=23 manifest=512 archive=513'
