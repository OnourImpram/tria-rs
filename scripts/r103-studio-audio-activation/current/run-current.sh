#!/usr/bin/env bash
# One actual two-lane R103 browser using the existing Pages build and browser install.
set -euo pipefail
[[ $# = 4 ]] || { echo "usage: $0 ROOT PAGES BINDING EVIDENCE" >&2; exit 2; }
R="$(realpath "$1")"; P="$(realpath "$2")"; B="$(realpath "$3")"; E="$(realpath -m "$4")"
[[ ! -e "$E" ]]; mkdir -p "$E"
S="$R/scripts/r103-studio-audio-activation"; C="$S/current"
cd "$R"
manifest(){ ( cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null ); }
finish(){ local rc=$?; trap - EXIT; manifest || rc=1; exit "$rc"; }
trap finish EXIT
capture(){
 local stdout="$1" stderr="$2" status="$3"; shift 3
 local rc=0; "$@" >"$stdout" 2>"$stderr" || rc=$?
 printf '%s\n' "$rc" > "$status"; [[ "$rc" == 0 ]]
}
capture "$E/prepare.stdout" "$E/prepare.stderr" "$E/prepare.exit" python3 -B "$C/prepare-pages.py" --root "$R" --pages "$P" --binding "$B" --out "$E"
[[ ! -s "$E/prepare.stderr" ]]
capture "$E/source-controls.actual.json" "$E/source-controls.stderr" "$E/source-controls.exit" node "$C/source-controls.cjs" "$R/apps/studio/index.html"
[[ ! -s "$E/source-controls.stderr" ]]
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node "$S/browser.cjs" "$R" "$R" "$P" "$B" "$E/origin.json" "$E/raw"
[[ ! -s "$E/actual.stderr" ]]
origin_sha="$(sha256sum "$E/origin.json" | cut -d' ' -f1)"
capture "$E/receipt.json" "$E/verify.stderr" "$E/verify.exit" python3 -B "$S/verify.py" --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$R" --build-source "$R" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$origin_sha" --expected-host "$E/expected-host.json" --evidence "$E/raw"
[[ ! -s "$E/verify.stderr" ]]
read -r raw_count pcm_count manifest_count < <(python3 -B - "$E" "$R/apps/studio/index.html" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);source=Path(sys.argv[2]).read_bytes();load=lambda n:json.loads((e/n).read_bytes())
H=lambda b:hashlib.sha256(b).hexdigest()
r=load('receipt.json');a=load('actual.json');o=load('origin.json');h=load('expected-host.json');s=load('source-controls.actual.json');p=load('prepare.stdout')
assert r['schema']=='tria-r103-studio-audio-activation-independent-v1' and r['classification']=='confirmed_audio_activation_retry_and_pending_ownership'
assert r['actualTargetPassed']is a['targetPassed']is True and r['actualRunnerExit']==a['oldRedCount']==r['oldRedCount']==0
assert r['fixedCount']==a['fixedCount']==6 and r['healthyCount']==a['healthyCount']==2
assert a['schema']=='tria-r103-studio-audio-activation-v1' and a['playwright']=='1.62.1' and a['browser']=='151.0.7922.34' and a['signals']==dict(errors=[],external=[],http=[])
q=r['source'];assert q==a['source'] and q['isOld']is False and q['built']==o['studio']==p['studio']
assert q['host']==q['source']==o['source']==p['source']==h['host']==h['build']
assert dict(runId=q['runId'],attempt=q['attempt'],job=q['job'])==q['compileOrigin']==o['compileOrigin']==h['runner']==p['compileOrigin']
assert p['result']=='PASS' and p['reusedCurrentPagesBuild']is True and p['pagesFiles']>0
assert s['scope']=='exact corrected source handler with controlled stubs; no browser/audio output claim'
assert s['sourceSha256']==q['files']['apps/studio/index.html']['sha256']==H(source)
start=source.index(b'// A session owns one real context and worklet.');end=source.index(b'// Wave C.1 Web EXT_texture_avif',start)
assert s['blockSha256']==H(source[start:end])
assert s['total']==len(s['passes'])==24 and len(set(s['passes']))==24
assert all(isinstance(x,str) and x for x in s['passes'])
assert all((e/(n+'.exit')).read_bytes()==b'0\n' for n in ('prepare','source-controls','actual','verify'))
assert all((e/(n+'.stderr')).read_bytes()==b'' for n in ('prepare','source-controls','actual','verify'))
assert [(q['view'],q['kind'])for q in r['observations']]==[(v,k)for v in ('desktop','mobile')for k in ('healthy','rejected-module','held-module','no-worklet')]
assert all(q['status']=='healthy' or q['status'].startswith('fixed_') for q in r['observations'])
assert sum(q['status']=='healthy' for q in r['observations'])==2
pcm=sum(q['pcm'] for q in r['observations']);assert pcm>0
names={f"{q['view']}-{q['kind']}.json" for q in r['observations']}
names.update(n for q in r['observations'] for n in q['rawNames'])
assert len(names)==r['rawFiles']==8+pcm
assert set(x.name for x in (e/'raw').iterdir())==names
meta={'origin.json','expected-host.json','prepare.stdout','prepare.stderr','prepare.exit','source-controls.actual.json','source-controls.stderr','source-controls.exit','actual.json','actual.stderr','actual.exit','receipt.json','verify.stderr','verify.exit'}
assert len(meta)==14 and {x.name for x in e.iterdir()if x.is_file()}==meta
assert sum(x.is_file()for x in e.rglob('*'))==len(names)+len(meta)
print(len(names),pcm,len(names)+len(meta))
PY
)
manifest
test "$(wc -l < "$E/SHA256SUMS")" = "$manifest_count"
test -z "$(git status --porcelain --untracked-files=no)"
trap - EXIT
echo "R103_PAGES_SPATIAL_AUDIO_ACTIVATION_HARD_PASS fixed=6 healthy=2 old_red=0 pure_source_controls=24 real_worklet_and_pcm=1 reused_pages_build=1 raw=$raw_count pcm=$pcm_count manifest=$manifest_count archive=$((manifest_count+1))"
