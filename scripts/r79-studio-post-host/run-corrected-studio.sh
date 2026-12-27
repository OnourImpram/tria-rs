#!/usr/bin/env bash
# One existing bound Studio Pages build and one selected native CPU oracle, same host before Web output mutation.
set -euo pipefail
ROOT="$(realpath "${1:?root}")"
E="$(realpath -m "${2:?evidence}")"
SOURCE="${3:?normalized commit}"; TREE="${4:?normalized tree}"
INPUT_COUNT="${5:?Studio input count}"; INPUT_SHA="${6:?Studio input digest}"
TEST_SOURCE="${7:?canonical test commit}"; TEST_TREE="${8:?canonical test tree}"
NATIVE_FIXTURE_SHA="${9:?formatted native fixture sha}"
P="$E/pages"; B="$E/studio-pages.build.json"; O="$E/origin.json"
CTRL="$ROOT/scripts/r79-studio-post-host/old-controls.json"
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
  python3 -B - "$ROOT" "$E" "$SOURCE" "$TREE" "$INPUT_COUNT" "$INPUT_SHA" "$TEST_SOURCE" "$TEST_TREE" "$NATIVE_FIXTURE_SHA" "$1" <<'PY'
import os,re,json,subprocess,hashlib,sys
from pathlib import Path
root,e=map(Path,sys.argv[1:3]);source,tree,count,sha,test,tt,native,phase=sys.argv[3:]
h=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':h(b)}
g=lambda *a:subprocess.check_output(['git','-C',str(root),*a])
assert re.fullmatch('[0-9a-f]{40}',source) and re.fullmatch('[0-9a-f]{40}',tree) and re.fullmatch('[0-9a-f]{64}',sha) and count.isdecimal()
c,t=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert c==os.environ['GITHUB_SHA'] and g('show','-s','--format=%P','HEAD').decode().split()==[source]
assert g('rev-parse','HEAD^^{tree}').decode().strip()==tree
assert test=='6bbf90e7daf049aaf6722d65b7e3dce1604c5016' and tt=='358bb8515c16cc569a09e4571076655c2748f73f'
assert g('rev-parse',test+'^{tree}').decode().strip()==tt and g('show','-s','--format=%P',test).decode().split()==['8fd6b8092151333c07eede2b0e9185e54edaaa2d']
# Root strict global pre pins the exact full normalized lineage, not just ancestry.
assert subprocess.run(['git','-C',str(root),'merge-base','--is-ancestor',test,source]).returncode==0
assert not g('status','--porcelain','--untracked-files=all')
sys.path.insert(0,str(root/'scripts'))
from artifact_inputs import input_snapshot
names=set(g('ls-tree','-r','--name-only','HEAD').decode().splitlines());s=input_snapshot(root,names,'studio')
assert s['sha256']==sha and len(s['files'])==int(count)
for name,digest in s['files'].items():assert h(g('show',source+':'+name))==h(g('show','HEAD:'+name))==h((root/name).read_bytes())==digest,name
frozen={'apps/studio/index.html':'4997c9546edb640772edea96000428ff13c3b3649bf1d39ced20775e9d33e8ff','apps/studio/src/r79_post_capability_tests.rs':native,'scripts/r79-studio-post-capability/post-browser.cjs':'69732fc47024698ba85359e58b0acad638d79b620c9b3e6d0b2985e149ec1bb5','scripts/r79-studio-post-capability/verify-post.py':'9154c3dc71e1d12a2d8f9c4b74b984f73af6ca5be64659c240ba17bd19238c6e'}
for name,digest in frozen.items():assert h((root/name).read_bytes())==h(g('show',source+':'+name))==digest,name
for name in ('scripts/r79-studio-post-capability/post-browser.cjs','scripts/r79-studio-post-capability/verify-post.py','scripts/browser-launch.cjs','scripts/studio-gpu-fence.cjs','scripts/browser-evidence.cjs'):assert g('show',test+':'+name)==(root/name).read_bytes(),name
host={'commit':c,'tree':t,'buildCommit':c,'buildTree':t,'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']}
assert host['runId']>0 and host['attempt']>0 and host['job']=='fresh-web'
f=e/'expected-host.json'
if phase=='pre':assert not f.exists();f.write_text(json.dumps(host,sort_keys=True,indent=2)+'\n')
else:assert json.loads(f.read_bytes())==host
r={'allExact':True,'host':host,'normalized':{'commit':source,'tree':tree},'canonicalTest':{'commit':test,'tree':tt},'studioInputCount':int(count),'studioInputSha256':sha,'allDirectStudioGitBytesExact':True,'frozenSource':frozen,'phase':phase}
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
origin={'schema':'tria-r79-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':t},'compileOrigin':{k:host[k] for k in ('runId','attempt','job')},'studio':built}
(e/'origin.json').write_text(json.dumps(origin,sort_keys=True,indent=2)+'\n')
print(json.dumps(origin,sort_keys=True,indent=2))
PY
test ! -e "$E/native"
capture "$E/native.stdout" "$E/native.stderr" "$E/native.exit" env TRIA_R79_POST_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r79_post_capability_tests::r79_native_cpu_advanced_requests_and_effective_exposure -- --exact --nocapture --test-threads=1
cat "$E/native.stdout" "$E/native.stderr"
test "$(cat "$E/native.exit")" = 0
python3 -B - "$ROOT" "$E" <<'PY'
import hashlib,json,subprocess,sys,os
from pathlib import Path
root,e=map(Path,sys.argv[1:]);host=json.loads((e/'expected-host.json').read_bytes())
g=lambda *a:subprocess.check_output(['git','-C',str(root),*a]);c,t=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert (c,t)==(host['commit'],host['tree']) and c==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=no')
pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
n=e/'native';rows=('before','taa','all-requested','exposure-low','exposure-restored','all-off')
expected={f'{k}.{x}' for k in rows for x in ('rgba','json')}|{'oracle.json'}
assert len(expected)==13 and {p.name for p in n.iterdir()}==expected and all(p.is_file() and not p.is_symlink() for p in n.iterdir())
oracle=json.loads((n/'oracle.json').read_bytes());ls=(e/'native.stdout').read_text().splitlines()
assert [x.split('R79_POST_NATIVE ',1)[1] for x in ls if 'R79_POST_NATIVE ' in x]==['before false false false 1.05','taa true false false 1.05','all-requested true true true 1.05','exposure-low true true true 0.2','exposure-restored true true true 1.05','all-off false false false 1.05']
assert [json.loads(x.split('R79_POST_CONTROL ',1)[1]) for x in ls if 'R79_POST_CONTROL ' in x]==[oracle]
assert any('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)
files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())};ori={'schema':'tria-r79-native-post-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':t},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}}
(e/'native-origin.json').write_text(json.dumps(ori,sort_keys=True,indent=2)+'\n')
PY
node --check scripts/r79-studio-post-capability/post-browser.cjs
python3 -B scripts/r79-studio-post-capability/verify-post.py --self-test | tee "$E/pure.log"
test ! -e "$E/raw"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node scripts/r79-studio-post-capability/post-browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$O" "$E/native" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B scripts/r79-studio-post-capability/verify-post.py --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" --origin "$O" --expected-origin-sha "$(sha256sum "$O" | cut -d ' ' -f 1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d ' ' -f 1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d ' ' -f 1)" --evidence "$E/raw"
cat "$E/actual.stderr" "$E/guard.stderr" "$E/receipt.json"
[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
source_check post | tee "$E/source-postflight.json"
python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
r=json.loads((e/'receipt.json').read_bytes());raw=(e/'actual.json').read_bytes();a=json.loads(raw)
assert r['classification']=='observed_truthful_post_capabilities' and r['allExact'] and r['actualTargetLanes']==3
assert r['raw']==pair(raw) and a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and r['noJs']==2
assert r['native']=={'files':13,'completeCpuRgba':6,'nativeRequestsRetained':True,'exposurePositiveExactRestore':True}
assert len(r['views'])==2 and all(v['completeCpuRgba']==9 and v['actualControls']==6 and v['advancedRequestsUnchangedPixels'] and v['positiveExposureExactRestore'] and v['targetObserved'] is True for v in r['views'])
g=r['gpu'];assert g['backend']=='genuine native-fenced software WebGL2' and g['fencedCompositedPng']==2 and g['completeCpuRgba']==5 and g['targetObserved'] is True and g['sameRequestNativeDocuments'] and g['backendSwitchPreservedRequest'] and g['cpuFallbackExactPixels'] and g['noWebGpuOrPhysicalGpuClaim']
assert 'swiftshader' in g['adapter']['unmaskedRenderer'].lower()
old=json.loads((e/'old-controls.json').read_bytes())
assert old['schema']=='tria-r79-old-post-controls-v1' and old['oldIndependent']=={'bytes':22760,'sha256':'8d8e88d460ffdac514790ca54da7f3cad44c5c38c060b95aa9254517f9945f4c'} and len(old['native'])==13 and len(old['browser'])==50 and len(old['retainedV1FullRaw25'])==25
native={p.relative_to(e).as_posix():pair(p.read_bytes()) for p in (e/'native').iterdir()}
browser={p.relative_to(e).as_posix():pair(p.read_bytes()) for p in (e/'raw').iterdir()}
assert set(native)==set(old['native']) and set(old['browser'])<=set(browser) and len(browser)==r['browserEvidenceFiles'] and 50<=len(browser)<=54
for n in set(browser)-set(old['browser']):assert n.endswith(('-attempt1.png','-attempt2.png'))
retained={n:{'prior':p,'current':current[n],'fullDigestExact':current[n]==p} for oldmap,current in ((old['native'],native),(old['browser'],browser)) for n,p in oldmap.items()}
differences={n:v for n,v in retained.items() if not v['fullDigestExact']}
(e/'old-retained-comparison.json').write_text(json.dumps({'allExact':not differences,'native13':13,'browser50':50,'retainedV1Raw25':25,'retained':retained,'differences':differences,'newRejectedPngs':{n:browser[n] for n in sorted(set(browser)-set(old['browser']))}},sort_keys=True,indent=2)+'\n')
# Do not silently waive a cross-host GPU PNG difference; preserve all complete actual raw and report literal discrepancy.
assert not differences,differences
for n,p in old['retainedV1FullRaw25'].items():assert retained[n]['current']==p
pre=json.loads((e/'source-preflight.json').read_bytes());post=json.loads((e/'source-postflight.json').read_bytes());assert pre.pop('phase')=='pre' and post.pop('phase')=='post' and pre==post and pre['allExact']
joined={'allExact':True,'nativeFiles':13,'browserEvidenceFiles':len(browser),'actualDesiredTargets':3,'nativeCpuRgba':6,'browserCpuRgba':23,'nativeSceneDocuments':25,'actualFencedWebGl2Png':2,'retainedOldNative13':13,'retainedOldBrowser50':50,'retainedOldV1Raw25':25,'strictPriorRawDigestExact':True,'rejectedGpuPngs':len(browser)-50,'noJS':2,'newStudioWasmBuilds':1,'oldIndependent':old['oldIndependent'],'actualSource':pre['host'],'normalized':pre['normalized']}
(e/'corrected-joined.json').write_text(json.dumps(joined,sort_keys=True,indent=2)+'\n');print(json.dumps(joined,sort_keys=True,indent=2))
PY
