#!/usr/bin/env bash
# One existing bound Studio Pages build and one selected native CPU oracle, same host before Web output mutation.
set -euo pipefail
ROOT="$(realpath "${1:?root}")"
E="$(realpath -m "${2:?evidence}")"
SOURCE="${3:?normalized commit}"; TREE="${4:?normalized tree}"
INPUT_COUNT="${5:?Studio input count}"; INPUT_SHA="${6:?Studio input digest}"
TEST_SOURCE="${7:?canonical test commit}"; TEST_TREE="${8:?canonical test tree}"
NATIVE_FIXTURE_SHA="${9:?formatted native fixture sha}"
PREFORMAT="${10:?preformat product commit}"; PREFORMAT_TREE="${11:?preformat product tree}"
P="$E/pages"; B="$E/studio-pages.build.json"; O="$E/origin.json"
CTRL="$ROOT/scripts/r80-studio-local-translation-host/old-controls.json"
cd "$ROOT"
test "$GITHUB_JOB" = fresh-web
test ! -e "$E"
mkdir -p "$E"
finish() {
  local rc=$?
  trap - EXIT
  if ! (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi
  exit "$rc"
}
trap finish EXIT
capture() {
  local stdout="$1" stderr="$2" exitfile="$3" rc=0; shift 3
  "$@" > "$stdout" 2> "$stderr" || rc=$?
  printf '%s\n' "$rc" > "$exitfile"
}
source_check() {
  python3 -B - "$ROOT" "$E" "$SOURCE" "$TREE" "$INPUT_COUNT" "$INPUT_SHA" "$TEST_SOURCE" "$TEST_TREE" "$NATIVE_FIXTURE_SHA" "$PREFORMAT" "$PREFORMAT_TREE" "$1" <<'PY'
import os,re,json,subprocess,hashlib,sys
from pathlib import Path
root,e=map(Path,sys.argv[1:3]);source,tree,count,sha,test,tt,native,preformat,preformat_tree,phase=sys.argv[3:]
h=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':h(b)}
g=lambda *a:subprocess.check_output(['git','-C',str(root),*a])
assert re.fullmatch('[0-9a-f]{40}',source) and re.fullmatch('[0-9a-f]{40}',tree) and re.fullmatch('[0-9a-f]{64}',sha) and count.isdecimal()
c,t=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert c==os.environ['GITHUB_SHA'] and g('show','-s','--format=%P','HEAD').decode().split()==[source]
assert g('rev-parse','HEAD^^{tree}').decode().strip()==tree
assert test=='945b3df848d97765d74be01420bf1ff7710e8a65' and tt=='97136e91257989af5ece48be139bc3da79e54884'
assert g('rev-parse',test+'^{tree}').decode().strip()==tt and g('show','-s','--format=%P',test).decode().split()==['aee7c37ea6ec578dee799097fe0ab5b569d3ded1']
assert re.fullmatch('[0-9a-f]{40}',preformat) and re.fullmatch('[0-9a-f]{40}',preformat_tree)
assert g('show','-s','--format=%P',source).decode().split()==[preformat] and g('rev-parse',preformat+'^{tree}').decode().strip()==preformat_tree
assert g('show','-s','--format=%P',preformat).decode().split()==[test]
assert not g('status','--porcelain','--untracked-files=all')
sys.path.insert(0,str(root/'scripts'))
from artifact_inputs import input_snapshot
names=set(g('ls-tree','-r','--name-only','HEAD').decode().splitlines());s=input_snapshot(root,names,'studio')
assert s['sha256']==sha and len(s['files'])==int(count)
for name,digest in s['files'].items():assert h(g('show',source+':'+name))==h(g('show','HEAD:'+name))==h((root/name).read_bytes())==digest,name
frozen={'apps/studio/index.html':'4deaa05e6b8dd53f2ad16dca69acea937639fa6050fa399fb1f5f9dc791efa82','apps/studio/src/r80_local_translation_tests.rs':native,'scripts/r80-studio-local-translation/translation-browser.cjs':'72b1f19df093a350c98ca6f00c3c06933d2b6919226e73ca3ffd1737be6729f9','scripts/r80-studio-local-translation/verify-translation.py':'67b6407537556bbe7e9a8a66bb087b890278605ad5c8062a6baee76f6314dfc2'}
for name,digest in frozen.items():assert h((root/name).read_bytes())==h(g('show',source+':'+name))==digest,name
for name in ('scripts/r80-studio-local-translation/translation-browser.cjs','scripts/r80-studio-local-translation/verify-translation.py'):assert g('show',test+':'+name)==(root/name).read_bytes(),name
assert h(g('show',test+':apps/studio/src/r80_local_translation_tests.rs'))=='60d8829ec058608db1573874bfe3486c6ba26e4cda53bbb60f1f07465bfb939b'
host={'commit':c,'tree':t,'buildCommit':c,'buildTree':t,'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']}
assert host['runId']>0 and host['attempt']>0 and host['job']=='fresh-web'
f=e/'expected-host.json'
if phase=='pre':assert not f.exists();f.write_text(json.dumps(host,sort_keys=True,indent=2)+'\n')
else:assert json.loads(f.read_bytes())==host
r={'allExact':True,'host':host,'normalized':{'commit':source,'tree':tree},'canonicalTest':{'commit':test,'tree':tt},'preformat':{'commit':preformat,'tree':preformat_tree},'studioInputCount':int(count),'studioInputSha256':sha,'allDirectStudioGitBytesExact':True,'frozenSource':frozen,'phase':phase}
print(json.dumps(r,sort_keys=True,indent=2))
PY
}
source_check pre | tee "$E/source-preflight.json"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"; wasm-bindgen --version > "$E/wasm-bindgen.txt"
node --version > "$E/node.txt"; npm --version > "$E/npm.txt"
cp "$CTRL" "$E/old-controls.json"
capture "$E/studio-clippy.stdout" "$E/studio-clippy.stderr" "$E/studio-clippy.exit" cargo clippy --locked --manifest-path apps/studio/Cargo.toml --all-targets -- -D warnings
cat "$E/studio-clippy.stdout" "$E/studio-clippy.stderr"
test "$(cat "$E/studio-clippy.exit")" = 0
test ! -e "$P"; test ! -e "$B"
capture "$E/build.log" "$E/build.stderr" "$E/build.exit" python3 -B scripts/build_pages.py --output "$P" --report "$B"
cat "$E/build.log" "$E/build.stderr"
test "$(cat "$E/build.exit")" = 0
python3 -B - "$ROOT" "$E" "$P" "$B" "$INPUT_COUNT" "$INPUT_SHA" <<'PY'
import hashlib,json,os,subprocess,sys
from pathlib import Path
root,e,p,b=map(Path,sys.argv[1:5]);count,sha=sys.argv[5:]
h=lambda b:hashlib.sha256(b).hexdigest()
g=lambda *a:subprocess.check_output(['git','-C',str(root),*a])
host=json.loads((e/'expected-host.json').read_bytes())
c,t=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines();assert (c,t)==(host['commit'],host['tree'])
sys.path.insert(0,str(root/'scripts'))
from artifact_inputs import verify_binding
from package import STUDIO,validate_studio,project
from build_pages import collect_pages_static,validate_landing,verify_output
names={n for n,_ in project(root)}
s=p/'studio/index.html';bb=b.read_bytes();binding=json.loads(bb)
assert binding['kind']=='studio' and binding['mode']=='fresh_build' and binding['inputs']['sha256']==sha and len(binding['inputs']['files'])==int(count)
verify_binding(root,names,'studio',binding,{STUDIO:s})
for n,d in binding['inputs']['files'].items():assert h(g('show','HEAD:'+n))==d
embed=validate_studio(s);assert embed==binding['embedded_wasm_sha256']
static=collect_pages_static(root,names);assert len(static)==35 and len(validate_landing(static))==37;verify_output(static,p,validate_landing(static))
studio=s.read_bytes();built={'bytes':len(studio),'sha256':h(studio),'embeddedWasmSha256':embed,'bindingBytes':len(bb),'bindingSha256':h(bb),'inputCount':int(count),'inputSha256':sha}
origin={'schema':'tria-r80-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':t},'compileOrigin':{k:host[k] for k in ('runId','attempt','job')},'studio':built}
(e/'origin.json').write_text(json.dumps(origin,sort_keys=True,indent=2)+'\n')
print(json.dumps(origin,sort_keys=True,indent=2))
PY
test ! -e "$E/native"
capture "$E/native.stdout" "$E/native.stderr" "$E/native.exit" env TRIA_R80_TRANSLATION_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r80_local_translation_tests::r80_native_local_translation_existing_edit_history -- --exact --nocapture --test-threads=1
cat "$E/native.stdout" "$E/native.stderr"
test "$(cat "$E/native.exit")" = 0
python3 -B - "$ROOT" "$E" <<'PY'
import hashlib,json,subprocess,sys,os
from pathlib import Path
root,e=map(Path,sys.argv[1:]);host=json.loads((e/'expected-host.json').read_bytes())
g=lambda *a:subprocess.check_output(['git','-C',str(root),*a]);c,t=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert (c,t)==(host['commit'],host['tree']) and c==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=no')
pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
n=e/'native';rows=('before','applied','undo','redo','restore','clear','fresh')
expected={f'{k}.{x}' for k in rows for x in ('rgba','json','glb')}|{'oracle.json','r80-local-translation.glb'}
assert len(expected)==23 and {p.name for p in n.iterdir()}==expected and all(p.is_file() and not p.is_symlink() for p in n.iterdir())
oracle=json.loads((n/'oracle.json').read_bytes());ls=(e/'native.stdout').read_text().splitlines()
assert [x.split('R80_TRANSLATION_NATIVE ',1)[1] for x in ls if 'R80_TRANSLATION_NATIVE ' in x]==list(rows)
assert [json.loads(x.split('R80_TRANSLATION_CONTROL ',1)[1]) for x in ls if 'R80_TRANSLATION_CONTROL ' in x]==[oracle]
assert any('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)
files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}
assert files['r80-local-translation.glb']=={'bytes':1400,'sha256':'aa0c611eaf7d63bc7a8e1e8d1eda29a4365f4801119a3e68ce419f7883cf14dc'}
ori={'schema':'tria-r80-native-local-translation-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':t},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}}
(e/'native-origin.json').write_text(json.dumps(ori,sort_keys=True,indent=2)+'\n')
PY
node --check scripts/r80-studio-local-translation/translation-browser.cjs
python3 -B scripts/r80-studio-local-translation/verify-translation.py --self-test | tee "$E/pure.log"
test ! -e "$E/raw"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r80-studio-local-translation/translation-browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$O" "$E/native" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r80-studio-local-translation/verify-translation.py --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" --origin "$O" --expected-origin-sha "$(sha256sum "$O" | cut -d ' ' -f 1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d ' ' -f 1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d ' ' -f 1)" --evidence "$E/raw"
cat "$E/actual.stderr" "$E/guard.stderr" "$E/receipt.json"
[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
source_check post | tee "$E/source-postflight.json"
python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
r=json.loads((e/'receipt.json').read_bytes());raw=(e/'actual.json').read_bytes();a=json.loads(raw)
assert r['classification']=='observed_native_numeric_local_translation' and r['allExact'] and r['actualTargetLanes']==2
assert r['raw']==pair(raw) and a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and r['noJs']==2
n=r['native'];assert n['files']==23 and n['completeCpuRgba']==7 and n['historyOneCommand'] and n['fullUndoRedoExact'] and n['localPositionOnly']
assert len(n['freshNodeIds'])==4 and n['freshNodeIds']==sorted(set(n['freshNodeIds']))
assert len(r['views'])==2 and all(v['actualTarget'] is True and v['retainedHealthy'] and v['oneExplicitApply'] and v['actualTypedDenials']==8 and v['builtinSelectedUnsupported'] and v['rawFiles']==72 for v in r['views'])
old=json.loads((e/'old-controls.json').read_bytes())
assert old['schema']=='tria-r80-old-local-translation-controls-v1' and old['oldIndependent']=={'bytes':28555,'sha256':'b9cdb0cecc2a266e63b3a1833abd1e23184cb7f9edfe5b101fe62ca40bcb6f23'} and len(old['native'])==23 and len(old['browser'])==56
assert old['oldProvider']['runId']==52103142136 and old['oldProvider']['jobId']==161108549530 and old['oldProvider']['artifactId']==17973542381 and old['oldCanonicalTest']=={'commit':'945b3df848d97765d74be01420bf1ff7710e8a65','tree':'97136e91257989af5ece48be139bc3da79e54884'}
native={p.relative_to(e).as_posix():pair(p.read_bytes()) for p in (e/'native').iterdir()}
browser={p.relative_to(e).as_posix():pair(p.read_bytes()) for p in (e/'raw').iterdir()}
assert set(native)==set(old['native']) and set(old['browser'])<=set(browser) and len(browser)==r['browserEvidenceFiles']==144
assert sum(p.endswith('.rgba') for p in browser)==50 and sum(p.endswith('.json') for p in browser)==50 and sum(p.endswith('.glb') for p in browser)==44
retained={n:{'prior':p,'current':current[n],'fullDigestExact':current[n]==p} for oldmap,current in ((old['native'],native),(old['browser'],browser)) for n,p in oldmap.items()}
differences={n:v for n,v in retained.items() if not v['fullDigestExact']}
(e/'old-retained-comparison.json').write_text(json.dumps({'allExact':not differences,'native23':23,'browser56':56,'retained':retained,'differences':differences,'newActualBrowser88':{n:browser[n] for n in sorted(set(browser)-set(old['browser']))}},sort_keys=True,indent=2)+'\n')
# All complete retained native and browser bytes are independently pinned from the admitted old artifact; no tolerance or hidden waiver.
assert not differences,differences
pre=json.loads((e/'source-preflight.json').read_bytes());post=json.loads((e/'source-postflight.json').read_bytes());assert pre.pop('phase')=='pre' and post.pop('phase')=='post' and pre==post and pre['allExact']
joined={'allExact':True,'nativeFiles':23,'browserEvidenceFiles':144,'actualDesiredTargets':2,'nativeCpuRgba':7,'browserCpuRgba':50,'nativeSceneDocuments':50,'nativeGlb':44,'retainedOldNative23':23,'retainedOldBrowser56':56,'newActualBrowser88':88,'strictPriorRawDigestExact':True,'actualDirectTypedDenials':16,'oneExplicitApplyEachView':True,'noJS':2,'newStudioWasmBuilds':1,'oldIndependent':old['oldIndependent'],'actualSource':pre['host'],'normalized':pre['normalized']}
(e/'corrected-joined.json').write_text(json.dumps(joined,sort_keys=True,indent=2)+'\n');print(json.dumps(joined,sort_keys=True,indent=2))
PY
