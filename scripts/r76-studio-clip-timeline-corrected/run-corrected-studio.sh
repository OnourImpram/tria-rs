#!/usr/bin/env bash
# One actual fresh Studio Pages build, separate standalone native oracle and exact
# corrected browser witness. Run before Web output mutation, same hosted job only.
set -euo pipefail
E=$(realpath -m "$1")
PRODUCT=$2
PRODUCT_TREE=$3
STUDIO_COUNT=$4
STUDIO_SHA=$5
OLD_SHA=$6
PREFORMAT=$7
PREFORMAT_TREE=$8
[[ "$#" == 8 ]]
T=$(git rev-parse --show-toplevel)
T=$(realpath "$T")
B="$RUNNER_TEMP/r76-studio-product-source"
P="$RUNNER_TEMP/r76-studio-corrected-pages"
[[ "$GITHUB_JOB" == fresh-web && "$GITHUB_SHA" == "$(git -C "$T" rev-parse HEAD)" ]]
test ! -e "$E" && test ! -e "$B" && test ! -e "$P"
mkdir -p "$E"
finish() {
  local rc=$?
  trap - EXIT
  printf '%s\n' "$rc" > "$E/wrapper.exit"
  python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);h=lambda b:hashlib.sha256(b).hexdigest()
files={}
for p in sorted(e.rglob('*')):
 if p.is_dir():continue
 assert p.is_file() and not p.is_symlink()
 n=p.relative_to(e).as_posix();assert n!='manifest.json';b=p.read_bytes();files[n]={'bytes':len(b),'sha256':h(b)}
(e/'manifest.json').write_text(json.dumps({'schema':'tria-r76-corrected-clip-timeline-evidence-v1','files':files},sort_keys=True,indent=2)+'\n')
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
cp "$T/scripts/r76-studio-clip-timeline-corrected/old-controls.json" "$E/old-controls.json"
printf '%s  %s\n' "$OLD_SHA" "$E/old-controls.json" | sha256sum -c -
python3 -B - "$T" "$B" "$E" "$PRODUCT" "$PRODUCT_TREE" "$STUDIO_COUNT" "$STUDIO_SHA" "$PREFORMAT" "$PREFORMAT_TREE" <<'PY'
import hashlib,json,os,subprocess,sys
from pathlib import Path
t,b,e=map(Path,sys.argv[1:4]);pc,pt=sys.argv[4:6];count=int(sys.argv[6]);digest=sys.argv[7];preformat,preformat_tree=sys.argv[8:10]
h=lambda r:hashlib.sha256(r).hexdigest()
g=lambda r,*a:subprocess.check_output(['git','-C',str(r),*a])
tc,tt=g(t,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert tc==os.environ['GITHUB_SHA'] and g(b,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[pc,pt]
# Explicit complete lineage: helper → formatted product → preformat product →
# second supplemental test-only → first supplemental test-only →
# original frozen test-only → accepted main.
supp2='ebee6bd35da863a3934c46448e7513d8cd860882';supp2_tree='3a1a97f45e9cb8a38019ab1c23db727bf7a0e4e9'
supp='a27fc36b393c02395fa652003d565f4d43f61a22';supp_tree='3abb613992eb50de430a0fd84c2bb97e220b6509'
original='a5a865a1052fef64a7c505fbda098dedaf4d0653';original_tree='14c53ff74ad55ea33d7cc46d821b01d5c5a4634a'
main='bc8082719da9b2deb2783336d0fc2f43494197af';main_tree='da3490daade4c8552a3a8308cceedd94adedd483'
ancestry=[(tc,tt,pc),(pc,pt,preformat),(preformat,preformat_tree,supp2),(supp2,supp2_tree,supp),(supp,supp_tree,original),(original,original_tree,main),(main,main_tree,'a36f07a7518b4dc631627225895ff6f54f23f13c')]
lineage=[]
for commit,tree,parent in ancestry:
    obj=g(t,'cat-file','commit',commit)
    assert obj.splitlines()[:2]==[b'tree '+tree.encode(),b'parent '+parent.encode()] and not obj.splitlines()[2].startswith(b'parent ')
    assert hashlib.sha1(b'commit '+str(len(obj)).encode()+b'\0'+obj).hexdigest()==commit
    assert g(t,'rev-parse',commit+'^{tree}').decode().strip()==tree
    lineage.append({'commit':commit,'tree':tree,'parent':parent})
assert len({x['commit'] for x in lineage})==7
assert len(g(t,'diff','--name-status',supp,supp2).decode().splitlines())==3
assert len(g(t,'diff','--name-status',original,supp).decode().splitlines())==3
assert len(g(t,'diff','--name-status',main,original).decode().splitlines())==25
assert not g(t,'status','--porcelain','--untracked-files=no') and not g(b,'status','--porcelain','--untracked-files=no')
sys.path.insert(0,str(b/'scripts'))
from artifact_inputs import input_snapshot
names=lambda r:set(g(r,'ls-tree','-r','--name-only','HEAD').decode().splitlines())
bs=input_snapshot(b,names(b),'studio');ts=input_snapshot(t,names(t),'studio')
assert bs==ts and len(bs['files'])==count and bs['sha256']==digest
for n,sha in bs['files'].items():assert h(g(t,'show','HEAD:'+n))==h(g(b,'show','HEAD:'+n))==h((t/n).read_bytes())==h((b/n).read_bytes())==sha,n
fixtures=('apps/studio/src/r76_clip_timeline_tests.rs','scripts/r76-studio-clip-timeline/clip-timeline-browser.cjs','scripts/r76-studio-clip-timeline/verify-clip-timeline.py')
fn={n:h(g(t,'show','HEAD:'+n)) for n in fixtures}
assert all(g(t,'show','HEAD:'+n)==g(b,'show','HEAD:'+n)==(b/n).read_bytes()==(t/n).read_bytes() for n in fixtures)
assert fn['scripts/r76-studio-clip-timeline/clip-timeline-browser.cjs']=='acd73d6554711ea5fe8fab1bc8a1dca87911828682b660626eb67693648b155c'
assert fn['scripts/r76-studio-clip-timeline/verify-clip-timeline.py']=='136f30b81c399029fdbf793cd82584281e77de610cd473ca8dbaf47e9d1193a3'
assert fn['apps/studio/src/r76_clip_timeline_tests.rs']==bs['files']['apps/studio/src/r76_clip_timeline_tests.rs']
run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];assert run>0 and attempt>0 and job=='fresh-web'
host={'commit':tc,'tree':tt,'buildCommit':pc,'buildTree':pt,'runId':run,'attempt':attempt,'job':job}
o=(e/'old-controls.json').read_bytes();prior=json.loads(o);assert prior['schema']=='tria-r76-admitted-old-clip-controls-v1' and len(prior['oldNative'])==15 and len(prior['oldBrowserRetained'])==20 and len(prior['oldBrowserTarget'])==12
assert prior['oldProvider']['run']==52037667928 and prior['oldProvider']['job']==160898814054 and prior['oldProvider']['artifact']==17947282103 and prior['oldProvider']['original']=={'bytes':2473797,'sha256':'d480231935cf8e5bc130c362cbb32d8a3cac9632a75c94af404b32dca137110e'}
assert prior['independent']=={'bytes':21533,'sha256':'d410e038ac72de0eb148fac6504cc6ecc5196226834c2bdc11864426d1931024'} and prior['actualOldStaleViews']==2 and prior['healthySingleNoClip']==4 and prior['noJsControls']==2
assert bs['files']['apps/studio/index.html']=='def0ff445d587ef6cd92e5340e0eeea85513aa77ba96b79644f06be1473a82ee'
(e/'source-pin.json').write_text(json.dumps({'host':host,'studioInputs':bs,'fixtures':fn,'lineage':lineage,'oldControls':{'bytes':len(o),'sha256':h(o)}},sort_keys=True,indent=2)+'\n')
(e/'expected-host.json').write_text(json.dumps(host,sort_keys=True,indent=2)+'\n')
PY
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"
node --version > "$E/node.txt"; npm --version > "$E/npm.txt"
# Exact fixture requires absent output; never create native dir prematurely.
test ! -e "$E/native"
capture "$E/native.stdout" "$E/native.stderr" "$E/native.exit" env TRIA_R76_CLIP_TIMELINE_NATIVE_OUT="$E/native" cargo test --locked --manifest-path "$T/apps/studio/Cargo.toml" --lib r76_clip_timeline_tests::r76_native_distinct_clip_durations_and_pingpong_poses -- --exact --nocapture --test-threads=1
test "$(cat "$E/native.exit")" = 0
python3 -B - "$T" "$E" <<'PY'
import hashlib,json,re,subprocess,sys
from pathlib import Path
t,e=map(Path,sys.argv[1:]);pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
n=e/'native';expected={'oracle.json','r76-no-clips.glb','r76-one-clip.glb','r76-two-clips.glb'}|{f'native-{s}.rgba' for s in ('none','one','short-zero','short-turn','short-return','long-zero','long-old-reachable','long-turn','long-reverse','long-return','short-again')}
assert set(p.name for p in n.iterdir())==expected and all(p.is_file() and not p.is_symlink() for p in n.iterdir())
files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}
o=json.loads((n/'oracle.json').read_bytes());log=(e/'native.stdout').read_text();m=[json.loads(l.split('R76_CLIP_NATIVE ',1)[1]) for l in log.splitlines() if 'R76_CLIP_NATIVE ' in l]
assert m==o['rows'] and len(m)==9 and log.count('R76_CLIP_CONTROL none=true single=true multi=true pingpong=true')==1 and re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored;',log)
prior=json.loads((e/'old-controls.json').read_bytes());assert {'native/'+k:v for k,v in files.items()}==prior['oldNative']
host=json.loads((e/'expected-host.json').read_bytes());c,tree=subprocess.check_output(['git','-C',str(t),'rev-parse','HEAD','HEAD^{tree}']).decode().splitlines();assert (c,tree)==(host['commit'],host['tree'])
native={'schema':'tria-r76-native-clip-timeline-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':tree},'nativeExit':0,'oracle':files['oracle.json'],'fixtures':{n:files[n] for n in sorted({'r76-no-clips.glb','r76-one-clip.glb','r76-two-clips.glb'})},'files':files,'host':{'checkout':c,'tree':tree,**{k:host[k] for k in ('runId','attempt','job')}}}
(e/'native-origin.json').write_text(json.dumps(native,sort_keys=True,indent=2)+'\n')
PY
# Build official Pages exactly once in separate pristine product source.
capture "$E/build.log" "$E/build.stderr" "$E/build.exit" python3 -B "$B/scripts/build_pages.py" --output "$P" --report "$E/studio-pages.build.json"
test "$(cat "$E/build.exit")" = 0
cp "$P/studio/index.html" "$E/studio-index.html"
python3 -B - "$T" "$B" "$P" "$E" <<'PY'
import hashlib,json,subprocess,sys
from pathlib import Path
t,b,p,e=map(Path,sys.argv[1:]);h=lambda b:hashlib.sha256(b).hexdigest();pair=lambda b:{'bytes':len(b),'sha256':h(b)}
sys.path.insert(0,str(b/'scripts'))
from artifact_inputs import input_snapshot,verify_binding
from build_pages import collect_pages_static,validate_landing,verify_output
from package import validate_studio,STUDIO
g=lambda *a:subprocess.check_output(['git','-C',str(b),*a]);names=set(g('ls-tree','-r','--name-only','HEAD').decode().splitlines())
assert not g('status','--porcelain','--untracked-files=no')
statics=collect_pages_static(b,names);expected=validate_landing(statics);verify_output(statics,p,expected)
assert len(statics)==35 and len(expected)==37
bb=(e/'studio-pages.build.json').read_bytes();record=json.loads(bb);sb=(p/'studio/index.html').read_bytes();embedded=validate_studio(p/'studio/index.html')
verify_binding(b,names,'studio',record,{STUDIO:p/'studio/index.html'});ip=json.loads((e/'source-pin.json').read_bytes());assert record['inputs']==input_snapshot(b,names,'studio')==ip['studioInputs'] and record['mode']=='fresh_build' and record['embedded_wasm_sha256']==embedded
built={**pair(sb),'bindingSha256':h(bb),'bindingBytes':len(bb),'embeddedWasmSha256':embedded,'inputCount':len(record['inputs']['files']),'inputSha256':record['inputs']['sha256']}
host=json.loads((e/'expected-host.json').read_bytes());o={'schema':'tria-r76-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['buildCommit'],'tree':host['buildTree']},'compileOrigin':{k:host[k] for k in ('runId','attempt','job')},'studio':built}
(e/'origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
(e/'pages-members.json').write_text(json.dumps({n:pair((p/n).read_bytes()) for n in sorted(expected)},sort_keys=True,indent=2)+'\n')
PY
npm install --no-save --no-package-lock playwright@1.62.1 > "$E/browser-install.log" 2>&1
npx playwright install --with-deps chromium > "$E/browser-binary-install.log" 2>&1
node --check "$T/scripts/r76-studio-clip-timeline/clip-timeline-browser.cjs"
python3 -B "$T/scripts/r76-studio-clip-timeline/verify-clip-timeline.py" --self-test | tee "$E/pure.log"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node "$T/scripts/r76-studio-clip-timeline/clip-timeline-browser.cjs" "$T" "$B" "$P" "$E/studio-pages.build.json" "$E/origin.json" "$E/native" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B "$T/scripts/r76-studio-clip-timeline/verify-clip-timeline.py" --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$T" --build-source "$B" --pages "$P" --binding "$E/studio-pages.build.json" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d ' ' -f1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d ' ' -f1)" --evidence "$E/raw"
cat "$E/receipt.json"
[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
a=json.loads((e/'actual.json').read_bytes());r=json.loads((e/'receipt.json').read_bytes());p=json.loads((e/'old-controls.json').read_bytes())
assert r['classification']=='observed_selected_clip_cycle' and r['allExact'] and a['targetPassed'] and a['signals']=={'errors':[],'external':[],'http':[]}
assert (r['targetViews'],r['oldStaleViews'],r['retainedSingleNoClip'],r['completeRgba'],r['sceneDocuments'],r['noJsControls'])==(2,0,4,16,16,2)
assert len(r['views'])==2 and r['raw']==pair((e/'actual.json').read_bytes())
assert len(list((e/'raw').iterdir()))==32 and len(list((e/'raw').glob('*.rgba')))==len(list((e/'raw').glob('*.json')))==16
for group in ('oldNative','oldBrowserRetained'):
 assert all(pair((e/n).read_bytes())==w for n,w in p[group].items()),group
target={n:pair((e/n).read_bytes()) for n in p['oldBrowserTarget']};assert len(target)==12
old_views={v['view']:v for v in p['views']};new_views={v['view']:v for v in a['lanes']}
changes=[]
for view in ('desktop','mobile'):
 v=new_views[view];old=old_views[view];assert old['observedRailClockPose'][2]==['end',2,2,2,.125]
 for k,name in (('end','long-end'),('revisit','long-end-repeat')):
  st=v[k]['state'];assert (st['rail']['max'],st['t'],st['rail']['value'],st['node'][0])==(6,6,6,-.375)
  assert all(target[f'raw/{view}-{name}.{ext}']!=p['oldBrowserTarget'][f'raw/{view}-{name}.{ext}'] for ext in ('rgba','json'))
 st=v['short']['state'];assert (st['rail']['max'],st['t'],st['rail']['value'],st['node'][0])==(2,6,0,-.375)
 changes.append({'view':view,'oldLongEnd':[2,2,.125],'desiredLongEnd':[6,6,-.375],'retainedShortGlobalClock':6,'selectedShortRailValue':0})
j={'allExact':True,'scope':'One actual corrected fresh Studio build and targeted native oracle on same exact source; full desired/retained frozen guard. Historical old digests independently admitted; no cross-clock render equality or hardware claim.','actual':pair((e/'actual.json').read_bytes()),'receipt':pair((e/'receipt.json').read_bytes()),'nativeFiles':15,'browserRawFiles':32,'exactOldNative':15,'exactOldBrowserRetained':20,'oldChangedTargetFilesObserved':12,'targetFileCurrent':target,'targetChanges':changes,'retainedSingleNoClip':4,'completeRgba':16,'sceneDocuments':16,'noJsControls':2,'host':json.loads((e/'expected-host.json').read_bytes()),'oldControls':pair((e/'old-controls.json').read_bytes())}
(e/'corrected-joined.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n')
PY
test -z "$(git -C "$T" status --porcelain --untracked-files=no)"
test -z "$(git -C "$B" status --porcelain --untracked-files=no)"
