#!/usr/bin/env bash
# One actual fresh Studio Pages build, separate selected native oracle.
# Run with clean tracked source before any Web outputs change; no GPU claim.
set -euo pipefail
[[ "$#" == 8 ]]
E=$(realpath -m "$1")
PRODUCT=$2
PRODUCT_TREE=$3
STUDIO_COUNT=$4
STUDIO_SHA=$5
OLD_SHA=$6
PREFORMAT=$7
PREFORMAT_TREE=$8
T=$(realpath "$(git rev-parse --show-toplevel)")
B="$RUNNER_TEMP/r78-studio-product-source"
P="$RUNNER_TEMP/r78-studio-corrected-pages"
[[ "$GITHUB_JOB" =~ ^(fresh-web|studio-gizmo-corrected)$ && "$GITHUB_SHA" == "$(git -C "$T" rev-parse HEAD)" ]]
test ! -e "$E" && test ! -e "$B" && test ! -e "$P"
mkdir -p "$E"
finish() {
  local rc=$?
  trap - EXIT
  printf '%s\n' "$rc" > "$E/wrapper.exit"
  python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);files={}
for p in sorted(e.rglob('*')):
 if p.is_dir():continue
 assert p.is_file() and not p.is_symlink()
 n=p.relative_to(e).as_posix();assert n!='manifest.json';b=p.read_bytes();files[n]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
(e/'manifest.json').write_text(json.dumps({'schema':'tria-r78-corrected-gizmo-evidence-v1','files':files},sort_keys=True,indent=2)+'\n')
PY
  exit "$rc"
}
trap finish EXIT
capture() {
  local stdout="$1" stderr="$2" exitfile="$3" rc=0; shift 3
  "$@" > "$stdout" 2> "$stderr" || rc=$?
  printf '%s\n' "$rc" > "$exitfile"
}
test -z "$(git -C "$T" status --porcelain --untracked-files=no)"
test "$(git -C "$T" show -s --format=%P HEAD)" = "$PRODUCT"
test "$(git -C "$T" rev-parse "$PRODUCT^{tree}")" = "$PRODUCT_TREE"
git -C "$T" worktree add --detach "$B" "$PRODUCT"
test -z "$(git -C "$B" status --porcelain --untracked-files=no)"
cp "$T/scripts/r78-studio-gizmo-corrected/old-controls.json" "$E/old-controls.json"
printf '%s  %s\n' "$OLD_SHA" "$E/old-controls.json" | sha256sum -c -
python3 -B - "$T" "$B" "$E" "$PRODUCT" "$PRODUCT_TREE" "$STUDIO_COUNT" "$STUDIO_SHA" "$PREFORMAT" "$PREFORMAT_TREE" <<'PY'
import hashlib,json,os,subprocess,sys
from pathlib import Path
t,b,e=map(Path,sys.argv[1:4]);pc,pt=sys.argv[4:6];count=int(sys.argv[6]);digest=sys.argv[7];preformat,preformat_tree=sys.argv[8:10]
h=lambda r:hashlib.sha256(r).hexdigest();pair=lambda z:{'bytes':len(z),'sha256':h(z)}
g=lambda r,*a:subprocess.check_output(['git','-C',str(r),*a])
tc,tt=g(t,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert tc==os.environ['GITHUB_SHA'] and g(b,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[pc,pt]
canonical='23be97ba7bf73a95b1c237712fbca968f81b9129';ct='3fcac4697ad0be97afe9bbaa6ceca51f7786c8fa'
main='860977d59977eb43b973dde5b2b6e5995aa0b95c';mt='fd949c44a2362553485cae86de718d832626a163'
ancestry=[(tc,tt,pc),(pc,pt,preformat),(preformat,preformat_tree,canonical),(canonical,ct,main),(main,mt,'e49421299acf045a49c0c4cb439e5ef04e20bbf7')]
lineage=[]
for c,tr,parent in ancestry:
 obj=g(t,'cat-file','commit',c)
 assert obj.splitlines()[:2]==[b'tree '+tr.encode(),b'parent '+parent.encode()] and not obj.splitlines()[2].startswith(b'parent ')
 assert hashlib.sha1(b'commit '+str(len(obj)).encode()+b'\0'+obj).hexdigest()==c
 assert g(t,'rev-parse',c+'^{tree}').decode().strip()==tr
 lineage.append({'commit':c,'tree':tr,'parent':parent})
assert len({c['commit'] for c in lineage})==5
assert len(g(t,'diff','--name-status',main,canonical).decode().splitlines())==27
assert not g(t,'status','--porcelain','--untracked-files=no') and not g(b,'status','--porcelain','--untracked-files=no')
sys.path.insert(0,str(b/'scripts'))
from artifact_inputs import input_snapshot
names=lambda r:set(g(r,'ls-tree','-r','--name-only','HEAD').decode().splitlines())
bs=input_snapshot(b,names(b),'studio');ts=input_snapshot(t,names(t),'studio')
assert bs==ts and len(bs['files'])==count and bs['sha256']==digest
for n,sha in bs['files'].items():assert h(g(t,'show','HEAD:'+n))==h(g(b,'show','HEAD:'+n))==h((t/n).read_bytes())==h((b/n).read_bytes())==sha,n
fixtures=('apps/studio/src/r78_gizmo_controls_tests.rs','scripts/r78-studio-gizmo/gizmo-browser.cjs','scripts/r78-studio-gizmo/verify-gizmo.py')
fn={n:h(g(t,'show','HEAD:'+n)) for n in fixtures}
assert all(g(t,'show','HEAD:'+n)==g(b,'show','HEAD:'+n)==(b/n).read_bytes()==(t/n).read_bytes() for n in fixtures)
assert fn[fixtures[1]]=='f6c626e90cf4df0e46e5cbf8b2c04943b9737a44a0c44e519169246d36f4aea4'
assert fn[fixtures[2]]=='3899a9f29504114cb83da7c536ae74377cbfb97e944b3bdda28720af0b7ad324'
assert fn[fixtures[0]]==bs['files'][fixtures[0]]=='8d9b757d989cc79c768c9cb2685d02053faa8eee402b302e5586e67b19c9e0f0'
assert h(g(t,'show',canonical+':'+fixtures[0]))==h(g(t,'show',preformat+':'+fixtures[0]))=='750d3bb4569a4a0000a9f5177951afc422e028d6b7c751b2547d23d322527400'
assert bs['files']['apps/studio/node_editor.js']=='69e6dba521fe67ee496794d31a9802f1884ec473dac087cb315aa3cfaa71adf9'
pins={'apps/studio/index.html':'77ab707dd4e0a5b3607d6129b6df2f1cd9f29646ca2355f479b81bc5822bfc3b','apps/studio/src/browser.rs':'20054ba94bdd5d6b5ea0efeabad4c5af590d7b8b8dbc19b4f7257489479dc909','apps/studio/src/lib.rs':'921bcf3bd150d7550d97268509ed966ffb4d4d006e05310e3faff2e8442ab24a'}
for n,sha in pins.items():assert bs['files'][n]==sha and h(g(b,'show','HEAD:'+n))==sha,n
host={'commit':tc,'tree':tt,'buildCommit':pc,'buildTree':pt,'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']}
assert host['runId']>0 and host['attempt']>0 and host['job'] in ('fresh-web','studio-gizmo-corrected')
o=(e/'old-controls.json').read_bytes();old=json.loads(o)
assert old['schema']=='tria-r78-admitted-old-gizmo-controls-v1' and old['priorAcceptedSource']==main and old['priorAcceptedTree']==mt and old['oldCanonical']==canonical and old['oldCanonicalTree']==ct
assert (len(old['oldNativeRaw']),len(old['oldBrowserRetained']))==(22,48)
assert old['oldProvider']=={'runId':52067770021,'jobId':160995286870,'artifactId':17959755378,'artifact':{'bytes':2740553,'sha256':'72e57a4c6c18b7753a3aeec7a9e0e9691dd80fa6c0d08296793a5c5c34762803'}}
assert old['independent']=={'bytes':9126,'sha256':'aae1e560efd42270b236073ca6b477ceb92311a42b86227121e7bef7c3780096'} and old['oldActualReceipt']=={'bytes':4694,'sha256':'6017a0ef33ad4c1b2911b543e321ca8132f2dc32f79e08b25d8469fc1aab93ec'}
assert old['oldActualExits']=={'native':0,'browser':1,'guard':0} and old['oldTargets']==old['noJsControls']==2 and old['nativeDenials']==3
assert old['priorFixtureFailure']['classification']=='fixture_ID_assumption_failure_not_old_UI_admission'
(e/'source-pin.json').write_text(json.dumps({'host':host,'studioInputs':bs,'fixtures':fn,'lineage':lineage,'oldControls':pair(o)},sort_keys=True,indent=2)+'\n')
(e/'expected-host.json').write_text(json.dumps(host,sort_keys=True,indent=2)+'\n')
PY
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"
node --version > "$E/node.txt"; npm --version > "$E/npm.txt"
test ! -e "$E/native"
capture "$E/native.stdout" "$E/native.stderr" "$E/native.exit" env TRIA_R78_GIZMO_NATIVE_OUT="$E/native" cargo test --locked --manifest-path "$T/apps/studio/Cargo.toml" --lib r78_gizmo_controls_tests::r78_native_transform_gizmo_requested_and_effective_axes -- --exact --nocapture --test-threads=1
test "$(cat "$E/native.exit")" = 0
python3 -B - "$T" "$E" <<'PY'
import hashlib,json,re,subprocess,sys
from pathlib import Path
t,e=map(Path,sys.argv[1:]);pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
n=e/'native';rows=[('initial',0),('selected-hidden',0),('translate-world',30),('translate-local',30),('rotate-local',192),('scale-world',30),('scale-local',30),('hidden-restored',0),('no-target',0),('invalid-target',0)];denied=('hidden','no-target','invalid-target')
expected={f'{k}.{x}' for k,_ in rows for x in ('rgba','lines')}|{'oracle.json','r78-rotated.glb','document.json'}
assert len(expected)==23 and set(p.name for p in n.iterdir())==expected and all(p.is_file() and not p.is_symlink() for p in n.iterdir())
files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}
o=json.loads((n/'oracle.json').read_bytes());ls=(e/'native.stdout').read_text().splitlines()
assert [x.split('R78_GIZMO_NATIVE ',1)[1] for x in ls if 'R78_GIZMO_NATIVE ' in x]==[f'{k} {c}' for k,c in rows]
assert [x.split('R78_GIZMO_DENIAL ',1)[1] for x in ls if 'R78_GIZMO_DENIAL ' in x]==list(denied)
assert [json.loads(x.split('R78_GIZMO_CONTROL ',1)[1]) for x in ls if 'R78_GIZMO_CONTROL ' in x]==[o] and any('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)
prior=json.loads((e/'old-controls.json').read_bytes());assert {'native/'+k:v for k,v in files.items() if k!='oracle.json'}==prior['oldNativeRaw']
# IDs are process-local; every actual native identity is bound within its own fixture instance.
assert type(o['node']) is type(o['freshNode']) is int and 0<o['node']<o['freshNode']<2**64-1
assert {k:v for k,v in o.items() if k not in ('node','freshNode')}=={k:v for k,v in prior['oldNativeOracle'].items() if k not in ('node','freshNode')}
host=json.loads((e/'expected-host.json').read_bytes());c,tree=subprocess.check_output(['git','-C',str(t),'rev-parse','HEAD','HEAD^{tree}']).decode().splitlines();assert (c,tree)==(host['commit'],host['tree'])
native={'schema':'tria-r78-native-gizmo-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':tree},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':c,'tree':tree,**{k:host[k] for k in ('runId','attempt','job')}}}
(e/'native-origin.json').write_text(json.dumps(native,sort_keys=True,indent=2)+'\n')
PY
# Native lint preflight mirrors permanent Studio check.py (R76 initial final lint failure).
# Keep the actual selected native oracle above even if this compiler check fails.
capture "$E/studio-clippy.stdout" "$E/studio-clippy.stderr" "$E/studio-clippy.exit" cargo clippy --manifest-path "$T/apps/studio/Cargo.toml" --locked --workspace --all-features --all-targets -- -D warnings
test "$(cat "$E/studio-clippy.exit")" = 0
# Build official Pages exactly once in the pristine direct normalized product tree.
capture "$E/build.log" "$E/build.stderr" "$E/build.exit" python3 -B "$B/scripts/build_pages.py" --output "$P" --report "$E/studio-pages.build.json"
test "$(cat "$E/build.exit")" = 0
cp "$P/studio/index.html" "$E/studio-index.html"
python3 -B - "$T" "$B" "$P" "$E" <<'PY'
import hashlib,json,subprocess,sys
from pathlib import Path
t,b,p,e=map(Path,sys.argv[1:]);h=lambda z:hashlib.sha256(z).hexdigest();pair=lambda z:{'bytes':len(z),'sha256':h(z)}
sys.path.insert(0,str(b/'scripts'))
from artifact_inputs import input_snapshot,verify_binding
from build_pages import collect_pages_static,validate_landing,verify_output
from package import validate_studio,STUDIO
g=lambda *a:subprocess.check_output(['git','-C',str(b),*a]);names=set(g('ls-tree','-r','--name-only','HEAD').decode().splitlines())
assert not g('status','--porcelain','--untracked-files=no')
statics=collect_pages_static(b,names);expected=validate_landing(statics);verify_output(statics,p,expected)
assert len(statics)==35 and len(expected)==37
bb=(e/'studio-pages.build.json').read_bytes();record=json.loads(bb);sb=(p/'studio/index.html').read_bytes();embedded=validate_studio(p/'studio/index.html')
verify_binding(b,names,'studio',record,{STUDIO:p/'studio/index.html'});ip=json.loads((e/'source-pin.json').read_bytes())
assert record['inputs']==input_snapshot(b,names,'studio')==ip['studioInputs'] and record['mode']=='fresh_build' and record['embedded_wasm_sha256']==embedded
built={**pair(sb),'bindingSha256':h(bb),'bindingBytes':len(bb),'embeddedWasmSha256':embedded,'inputCount':len(record['inputs']['files']),'inputSha256':record['inputs']['sha256']}
host=json.loads((e/'expected-host.json').read_bytes());o={'schema':'tria-r78-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['buildCommit'],'tree':host['buildTree']},'compileOrigin':{k:host[k] for k in ('runId','attempt','job')},'studio':built}
(e/'origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
(e/'pages-members.json').write_text(json.dumps({n:pair((p/n).read_bytes()) for n in sorted(expected)},sort_keys=True,indent=2)+'\n')
PY
npm install --no-save --no-package-lock playwright@1.62.1 > "$E/browser-install.log" 2>&1
npx playwright install --with-deps chromium > "$E/browser-binary-install.log" 2>&1
node --check "$T/scripts/r78-studio-gizmo/gizmo-browser.cjs"
python3 -B "$T/scripts/r78-studio-gizmo/verify-gizmo.py" --self-test | tee "$E/pure.log"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node "$T/scripts/r78-studio-gizmo/gizmo-browser.cjs" "$T" "$B" "$P" "$E/studio-pages.build.json" "$E/origin.json" "$E/native" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B "$T/scripts/r78-studio-gizmo/verify-gizmo.py" --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$T" --build-source "$B" --pages "$P" --binding "$E/studio-pages.build.json" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d ' ' -f1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d ' ' -f1)" --evidence "$E/raw"
cat "$E/receipt.json"
[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
a=json.loads((e/'actual.json').read_bytes());r=json.loads((e/'receipt.json').read_bytes());p=json.loads((e/'old-controls.json').read_bytes())
assert r['classification']=='observed_native_gizmo_controls' and r['allExact'] and a['targetPassed'] and a['signals']=={'errors':[],'external':[],'http':[]}
assert (r['targets'],r['nativeFiles'],r['browserRawFiles'],r['noJsControls'])==(2,23,72,2) and r['nativeDenials']==['hidden','no-target','invalid-target']
assert len(r['views'])==2 and r['raw']==pair((e/'actual.json').read_bytes())
assert len(list((e/'raw').iterdir()))==72 and len(list((e/'raw').glob('*.rgba')))==len(list((e/'raw').glob('*.json')))==36
for group in ('oldNativeRaw','oldBrowserRetained'):
 assert all(pair((e/n).read_bytes())==v for n,v in p[group].items()),group
o=json.loads((e/'native/oracle.json').read_bytes());assert type(o['node']) is type(o['freshNode']) is int and 0<o['node']<o['freshNode']<2**64-1
assert {k:v for k,v in o.items() if k not in ('node','freshNode')}=={k:v for k,v in p['oldNativeOracle'].items() if k not in ('node','freshNode')}
views=[]
for v in a['lanes']:
 name=v['view'];assert name in ('desktop','mobile') and v['want'] and len(v['gui'])==6
 pr=next(x for x in r['views'] if x['view']==name);assert pr['nativeState'] and pr['guiChanges']==6 and pr['scopeTargets']==3 and pr['retainedNativeKeyboardModes']==7 and pr['downloadCount']==0
 assert pr['actualNodeIds'][1]>pr['actualNodeIds'][0]>0 and pr['scaleRequestedToggleFullFrameExact'] and pr['freshTranslateWorldControlExact'] and pr['translateWorldLocalDistinct']
 views.append({'view':name,'actualNodeIds':pr['actualNodeIds'],'effectiveScaleLocal':True,'nativeKeyboardModes':7,'actualGuiChanges':6,'fullOldBrowserRowsRetained':24,'noDownloadOrMutation':True})
j={'allExact':True,'scope':'Actual corrected Studio native transform gizmo controls, truthful effective axes and preserved full CPU/native documents; no GPU or drag mutation claim.','actual':pair((e/'actual.json').read_bytes()),'receipt':pair((e/'receipt.json').read_bytes()),'nativeFiles':23,'browserRawFiles':72,'exactOldNativeRaw':22,'nativeOracleSameExceptProcessLocalIds':True,'nativeOracleFullByteExact':pair((e/'native/oracle.json').read_bytes())==p['oldNativeOracleFile'],'priorNativeIds':[p['oldNativeOracle']['node'],p['oldNativeOracle']['freshNode']],'actualNativeIds':[o['node'],o['freshNode']],'exactOldBrowserRetained':48,'views':views,'noJsControls':2,'host':json.loads((e/'expected-host.json').read_bytes()),'oldControls':pair((e/'old-controls.json').read_bytes()),'nativeClippyExit':0,'priorFixtureFailureRetained':True}
(e/'corrected-joined.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n')
PY
test -z "$(git -C "$T" status --porcelain --untracked-files=no)"
test -z "$(git -C "$B" status --porcelain --untracked-files=no)"
