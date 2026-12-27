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
T=$(git rev-parse --show-toplevel)
T=$(realpath "$T")
B="$RUNNER_TEMP/r75-studio-product-source"
P="$RUNNER_TEMP/r75-studio-corrected-pages"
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
(e/'manifest.json').write_text(json.dumps({'schema':'tria-r75-corrected-local-pair-evidence-v1','files':files},sort_keys=True,indent=2)+'\n')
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
cp "$T/scripts/r75-studio-local-pair-corrected/old-controls.json" "$E/old-controls.json"
printf '%s  %s\n' "$OLD_SHA" "$E/old-controls.json" | sha256sum -c -
python3 -B - "$T" "$B" "$E" "$PRODUCT" "$PRODUCT_TREE" "$STUDIO_COUNT" "$STUDIO_SHA" <<'PY'
import hashlib,json,os,subprocess,sys
from pathlib import Path
t,b,e=map(Path,sys.argv[1:4]);pc,pt=sys.argv[4:6];count=int(sys.argv[6]);digest=sys.argv[7]
h=lambda r:hashlib.sha256(r).hexdigest()
g=lambda r,*a:subprocess.check_output(['git','-C',str(r),*a])
tc,tt=g(t,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert tc==os.environ['GITHUB_SHA'] and g(b,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[pc,pt]
assert g(t,'cat-file','commit',tc).splitlines()[:2]==[b'tree '+tt.encode(),b'parent '+pc.encode()] and not g(t,'cat-file','commit',tc).splitlines()[2].startswith(b'parent ')
assert not g(t,'status','--porcelain','--untracked-files=no') and not g(b,'status','--porcelain','--untracked-files=no')
sys.path.insert(0,str(b/'scripts'))
from artifact_inputs import input_snapshot
names=lambda r:set(g(r,'ls-tree','-r','--name-only','HEAD').decode().splitlines())
bs=input_snapshot(b,names(b),'studio');ts=input_snapshot(t,names(t),'studio')
assert bs==ts and len(bs['files'])==count and bs['sha256']==digest
for n,sha in bs['files'].items():assert h(g(t,'show','HEAD:'+n))==h(g(b,'show','HEAD:'+n))==h((t/n).read_bytes())==h((b/n).read_bytes())==sha,n
fixtures=('apps/studio/src/r75_local_gltf_pair_tests.rs','scripts/r75-studio-local-pair/pair-browser.cjs','scripts/r75-studio-local-pair/verify-pair.py')
fn={n:h(g(t,'show','HEAD:'+n)) for n in fixtures}
assert all(g(t,'show','HEAD:'+n)==g(b,'show','HEAD:'+n)==(b/n).read_bytes()==(t/n).read_bytes() for n in fixtures)
assert fn['scripts/r75-studio-local-pair/pair-browser.cjs']=='c280bec04a33ea40d03149bb18dd08c2748012ad7b5d392c09414dcda9fd2399'
assert fn['scripts/r75-studio-local-pair/verify-pair.py']=='b58365c2cf9234ac7a32f10ba6d1a789f517d284f9c400e823ecfcfcfe885e3b'
assert fn['apps/studio/src/r75_local_gltf_pair_tests.rs']==bs['files']['apps/studio/src/r75_local_gltf_pair_tests.rs']
run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];assert run>0 and attempt>0 and job=='fresh-web'
host={'commit':tc,'tree':tt,'buildCommit':pc,'buildTree':pt,'runId':run,'attempt':attempt,'job':job}
o=(e/'old-controls.json').read_bytes();prior=json.loads(o);assert len(prior['oldNative'])==10 and len(prior['oldBrowser'])==24
assert prior['oldProvider']['artifact']==17942296900 and prior['oldProvider']['original']=={'bytes':2804390,'sha256':'a927640674b9b750a95b1a17b27401949fcff0abe0c519d8a51b8baf66b1e3ae'} and prior['independent']['sha256']=='07d9150b692afe54adc7e5b68b870a91a1cee0c334deccc7e2ab5bfb26c2c56e' and prior['actualOldTargetAbsent']==2
(e/'source-pin.json').write_text(json.dumps({'host':host,'studioInputs':bs,'fixtures':fn,'oldControls':{'bytes':len(o),'sha256':h(o)}},sort_keys=True,indent=2)+'\n')
(e/'expected-host.json').write_text(json.dumps(host,sort_keys=True,indent=2)+'\n')
PY
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"
node --version > "$E/node.txt"; npm --version > "$E/npm.txt"
# Exact fixture requires absent output; never create native dir prematurely.
test ! -e "$E/native"
capture "$E/native.stdout" "$E/native.stderr" "$E/native.exit" env TRIA_R75_LOCAL_PAIR_NATIVE_OUT="$E/native" cargo test --locked --manifest-path "$T/apps/studio/Cargo.toml" --lib r75_local_gltf_pair_tests::r75_native_literal_gltf_dependency_and_standalone_twins -- --exact --nocapture --test-threads=1
test "$(cat "$E/native.exit")" = 0
python3 -B - "$T" "$E" <<'PY'
import hashlib,json,re,subprocess,sys
from pathlib import Path
t,e=map(Path,sys.argv[1:]);pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
n=e/'native';expected={'oracle.json','r75-paired.gltf','R75Geometry.bin','r75-embedded.gltf','r75-embedded.glb'}|{f'native-{s}.rgba' for s in ('resolved-external','embedded-json','embedded-glb','studio-embedded-json','studio-embedded-glb')}
assert set(p.name for p in n.iterdir())==expected and all(p.is_file() and not p.is_symlink() for p in n.iterdir())
files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}
o=json.loads((n/'oracle.json').read_bytes());log=(e/'native.stdout').read_text();m=[json.loads(l.split('R75_PAIR_NATIVE ',1)[1]) for l in log.splitlines() if 'R75_PAIR_NATIVE ' in l]
assert m==o['rows'] and len(m)==5 and log.count('R75_PAIR_CONTROL dependency=R75Geometry.bin missing=true short=true embedded=true')==1 and re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored;',log)
prior=json.loads((e/'old-controls.json').read_bytes());assert {'native/'+k:v for k,v in files.items()}==prior['oldNative']
host=json.loads((e/'expected-host.json').read_bytes());c,tree=subprocess.check_output(['git','-C',str(t),'rev-parse','HEAD','HEAD^{tree}']).decode().splitlines();assert (c,tree)==(host['commit'],host['tree'])
native={'schema':'tria-r75-native-local-pair-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':tree},'nativeExit':0,'oracle':files['oracle.json'],'fixtures':{n:files[n] for n in sorted({'r75-paired.gltf','R75Geometry.bin','r75-embedded.gltf','r75-embedded.glb'})},'files':files,'host':{'checkout':c,'tree':tree,**{k:host[k] for k in ('runId','attempt','job')}}}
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
host=json.loads((e/'expected-host.json').read_bytes());o={'schema':'tria-r75-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['buildCommit'],'tree':host['buildTree']},'compileOrigin':{k:host[k] for k in ('runId','attempt','job')},'studio':built}
(e/'origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
(e/'pages-members.json').write_text(json.dumps({n:pair((p/n).read_bytes()) for n in sorted(expected)},sort_keys=True,indent=2)+'\n')
PY
npm install --no-save --no-package-lock playwright@1.62.1 > "$E/browser-install.log" 2>&1
npx playwright install --with-deps chromium > "$E/browser-binary-install.log" 2>&1
node --check "$T/scripts/r75-studio-local-pair/pair-browser.cjs"
python3 -B "$T/scripts/r75-studio-local-pair/verify-pair.py" --self-test | tee "$E/pure.log"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node "$T/scripts/r75-studio-local-pair/pair-browser.cjs" "$T" "$B" "$P" "$E/studio-pages.build.json" "$E/origin.json" "$E/native" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B "$T/scripts/r75-studio-local-pair/verify-pair.py" --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$T" --build-source "$B" --pages "$P" --binding "$E/studio-pages.build.json" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d ' ' -f1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d ' ' -f1)" --evidence "$E/raw"
cat "$E/receipt.json"
[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
a=json.loads((e/'actual.json').read_bytes());r=json.loads((e/'receipt.json').read_bytes());p=json.loads((e/'old-controls.json').read_bytes())
assert r['classification']=='observed_literal_local_gltf_pair' and r['allExact'] and a['targetPassed'] and a['signals']=={'errors':[],'external':[],'http':[]}
assert (r['actualPairedLoads'],r['actualAtomicDenials'],r['standaloneLoads'],r['retainedSpecializedSingleFile'],r['completeRgba'],r['sceneDocuments'],r['noJsControls'])==(4,14,6,4,46,10,2)
assert len(r['actualRows'])==28 and r['raw']==pair((e/'actual.json').read_bytes())
assert len(list((e/'raw').iterdir()))==56 and len(list((e/'raw').glob('*.rgba')))==46 and len(list((e/'raw').glob('*.json')))==10
for group in ('oldNative','oldBrowser'):
 assert all(pair((e/n).read_bytes())==w for n,w in p[group].items()),group
j={'allExact':True,'scope':'One actual corrected Studio fresh build and targeted native oracle on same exact source, full desired/retained frozen guard. Historical old digests from separately admitted V2 actual; no physical hardware claim.','actual':pair((e/'actual.json').read_bytes()),'receipt':pair((e/'receipt.json').read_bytes()),'nativeFiles':10,'browserRawFiles':56,'exactOldNative':10,'exactOldBrowser':24,'actualPairedLoads':4,'actualAtomicDenials':14,'standaloneLoads':6,'retainedSpecializedSingleFile':4,'completeRgba':46,'sceneDocuments':10,'noJsControls':2,'host':json.loads((e/'expected-host.json').read_bytes()),'oldControls':pair((e/'old-controls.json').read_bytes())}
(e/'corrected-joined.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n')
PY
test -z "$(git -C "$T" status --porcelain --untracked-files=no)"
test -z "$(git -C "$B" status --porcelain --untracked-files=no)"
