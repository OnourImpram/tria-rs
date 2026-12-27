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
B="$RUNNER_TEMP/r77-studio-product-source"
P="$RUNNER_TEMP/r77-studio-corrected-pages"
[[ "$GITHUB_JOB" =~ ^(fresh-web|studio-shader-editor-corrected)$ && "$GITHUB_SHA" == "$(git -C "$T" rev-parse HEAD)" ]]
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
(e/'manifest.json').write_text(json.dumps({'schema':'tria-r77-corrected-shader-editor-evidence-v1','files':files},sort_keys=True,indent=2)+'\n')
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
cp "$T/scripts/r77-studio-shader-editor-corrected/old-controls.json" "$E/old-controls.json"
printf '%s  %s\n' "$OLD_SHA" "$E/old-controls.json" | sha256sum -c -
python3 -B - "$T" "$B" "$E" "$PRODUCT" "$PRODUCT_TREE" "$STUDIO_COUNT" "$STUDIO_SHA" "$PREFORMAT" "$PREFORMAT_TREE" <<'PY'
import hashlib,json,os,subprocess,sys
from pathlib import Path
t,b,e=map(Path,sys.argv[1:4]);pc,pt=sys.argv[4:6];count=int(sys.argv[6]);digest=sys.argv[7];preformat,preformat_tree=sys.argv[8:10]
h=lambda r:hashlib.sha256(r).hexdigest();pair=lambda z:{'bytes':len(z),'sha256':h(z)}
g=lambda r,*a:subprocess.check_output(['git','-C',str(r),*a])
tc,tt=g(t,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert tc==os.environ['GITHUB_SHA'] and g(b,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[pc,pt]
canonical='2e391e6c66dba52570a9d27afa7ab7ee95acef8a';ct='b22202b6c3970cd533a9db6e6d639b03d819b934'
main='e49421299acf045a49c0c4cb439e5ef04e20bbf7';mt='6c0ead82cf1b24d18a8de014d54bfc0d5c090bf6'
prior_norm='564c46d8a54854101d5ba71871e5a97ff385d162';prior_tree='7946872c87bc23b49f4fd1ddeb8403facb224c57'
assert (preformat,preformat_tree)==('c38553d4f697e18642d35cbaf18cdf0d7092df4f','15ddcadb9aaccaf1bfeaabe2f6616b7883bc52fc')
ancestry=[(tc,tt,pc),(pc,pt,prior_norm),(prior_norm,prior_tree,preformat),(preformat,preformat_tree,canonical),(canonical,ct,main),(main,mt,'bc8082719da9b2deb2783336d0fc2f43494197af')]
lineage=[]
for c,tr,parent in ancestry:
 obj=g(t,'cat-file','commit',c)
 assert obj.splitlines()[:2]==[b'tree '+tr.encode(),b'parent '+parent.encode()] and not obj.splitlines()[2].startswith(b'parent ')
 assert hashlib.sha1(b'commit '+str(len(obj)).encode()+b'\0'+obj).hexdigest()==c
 assert g(t,'rev-parse',c+'^{tree}').decode().strip()==tr
 lineage.append({'commit':c,'tree':tr,'parent':parent})
assert len({c['commit'] for c in lineage})==6
assert g(t,'diff','--name-status',prior_norm,pc).decode().splitlines()==['M\tcrates/tria-geometry/src/formats.rs']
assert len(g(t,'diff','--name-status',main,canonical).decode().splitlines())==23
assert not g(t,'status','--porcelain','--untracked-files=no') and not g(b,'status','--porcelain','--untracked-files=no')
sys.path.insert(0,str(b/'scripts'))
from artifact_inputs import input_snapshot
names=lambda r:set(g(r,'ls-tree','-r','--name-only','HEAD').decode().splitlines())
bs=input_snapshot(b,names(b),'studio');ts=input_snapshot(t,names(t),'studio')
assert bs==ts and len(bs['files'])==count and bs['sha256']==digest
for n,sha in bs['files'].items():assert h(g(t,'show','HEAD:'+n))==h(g(b,'show','HEAD:'+n))==h((t/n).read_bytes())==h((b/n).read_bytes())==sha,n
# Prior V1 compiler failure is immutable; prove the relevant closure delta is
# exactly the single repaired product source, not an altered fixture or oracle.
old_files={n:h(g(t,'show',prior_norm+':'+n)) for n in bs['files']}
assert len(old_files)==count==235 and h(json.dumps(old_files,sort_keys=True,separators=(',',':')).encode())=='2007a89e9ba349f563623feff637b1700c3337e9024062c4722586e114ba3557'
changed=[n for n in sorted(old_files) if old_files[n]!=bs['files'][n]]
assert changed==['crates/tria-geometry/src/formats.rs']
assert old_files[changed[0]]=='666237c45212fd2ecd42445bb1381619bb534dd913fd4cf88e83bebcb2b096ca'
assert bs['files'][changed[0]]=='383a5e7039ca6039736c76710191faeada33f517934ece1e21f0c336034178d1'
repair={'priorNormalized':{'commit':prior_norm,'tree':prior_tree,'studioInputsSha256':'2007a89e9ba349f563623feff637b1700c3337e9024062c4722586e114ba3557'},'currentChange':{'path':changed[0],'before':old_files[changed[0]],'after':bs['files'][changed[0]]},'unchangedOtherStudioInputs':234}
fixtures=('apps/studio/src/r77_shader_editor_tests.rs','scripts/r77-studio-shader-editor/shader-editor-browser.cjs','scripts/r77-studio-shader-editor/verify-shader-editor.py')
fn={n:h(g(t,'show','HEAD:'+n)) for n in fixtures}
assert all(g(t,'show','HEAD:'+n)==g(b,'show','HEAD:'+n)==(b/n).read_bytes()==(t/n).read_bytes() for n in fixtures)
assert fn[fixtures[1]]=='6afc66a5f0ee118e2dd561dbb4056c2fbf1fdfc7ea62f052ef8b9ca6aaebbbc7'
assert fn[fixtures[2]]=='daf875d87688ff09cb5a7169bbc790050515e38786cb01f7f608ecbb962906a1'
assert fn[fixtures[0]]==bs['files'][fixtures[0]]=='f2e73b163c2e95c1ff2f2a5da9223ee646849599808851ea456df282577b06cc'
assert bs['files']['apps/studio/node_editor.js']=='69e6dba521fe67ee496794d31a9802f1884ec473dac087cb315aa3cfaa71adf9'
for n in ('apps/studio/index.html','apps/studio/src/browser.rs'):
 assert (b/n).read_bytes()==g(t,'show',main+':'+n)
host={'commit':tc,'tree':tt,'buildCommit':pc,'buildTree':pt,'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']}
assert host['runId']>0 and host['attempt']>0 and host['job'] in ('fresh-web','studio-shader-editor-corrected')
o=(e/'old-controls.json').read_bytes();old=json.loads(o)
assert old['schema']=='tria-r77-admitted-old-shader-editor-controls-v1' and old['priorAcceptedSource']==main and old['priorAcceptedTree']==mt
assert (len(old['oldNative']),len(old['oldBrowserRetained']),len(old['oldBrowserReloadFallback']))==(24,52,2)
assert old['oldProvider']['runId']==52054842275 and old['oldProvider']['jobId']==160954124757 and old['oldProvider']['artifactId']==17954500363
assert old['oldProvider']['artifact']=={'bytes':3950944,'sha256':'7e4d649ea9cbdcd6717a0bbbade3e09ca3ef1e02ad425335665708667942d7cb'}
assert old['independent']=={'bytes':32417,'sha256':'c1d175c4a56bad7e8c239fb87c9bc276274704899e2d8fc0725e2bd62fe46819'}
assert old['oldActualExits']=={'native':0,'browser':1,'guard':0} and old['oldTargets']==old['noJsControls']==2 and old['nativeDenials']==4
(e/'source-pin.json').write_text(json.dumps({'host':host,'studioInputs':bs,'fixtures':fn,'lineage':lineage,'oldControls':pair(o),'compilerRepair':repair},sort_keys=True,indent=2)+'\n')
(e/'expected-host.json').write_text(json.dumps(host,sort_keys=True,indent=2)+'\n')
PY
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"
node --version > "$E/node.txt"; npm --version > "$E/npm.txt"
test ! -e "$E/native"
capture "$E/native.stdout" "$E/native.stderr" "$E/native.exit" env TRIA_R77_SHADER_EDITOR_NATIVE_OUT="$E/native" cargo test --locked --manifest-path "$T/apps/studio/Cargo.toml" --lib r77_shader_editor_tests::r77_native_shader_graph_ordinals_constants_and_transaction -- --exact --nocapture --test-threads=1
test "$(cat "$E/native.exit")" = 0
python3 -B - "$T" "$E" <<'PY'
import hashlib,json,re,subprocess,sys
from pathlib import Path
t,e=map(Path,sys.argv[1:]);pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
n=e/'native';names=('hologram','dissolve','waves','scalar','vector','restored');denied=('id','values','short','overflow')
expected={f'{k}.{x}' for k in names for x in ('json','wgsl','rgba')}|{'oracle.json','rejection-before.rgba'}|{f'rejection-after-{k}.rgba' for k in denied}
assert len(expected)==24 and set(p.name for p in n.iterdir())==expected and all(p.is_file() and not p.is_symlink() for p in n.iterdir())
files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}
o=json.loads((n/'oracle.json').read_bytes());ls=(e/'native.stdout').read_text().splitlines()
assert [x.split('R77_SHADER_NATIVE ',1)[1] for x in ls if 'R77_SHADER_NATIVE ' in x]==list(names)
assert [x.split('R77_SHADER_DENIAL ',1)[1] for x in ls if 'R77_SHADER_DENIAL ' in x]==list(denied)
assert [json.loads(x.split('R77_SHADER_CONTROL ',1)[1]) for x in ls if 'R77_SHADER_CONTROL ' in x]==[o] and any('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)
prior=json.loads((e/'old-controls.json').read_bytes());assert {'native/'+k:v for k,v in files.items()}==prior['oldNative']
host=json.loads((e/'expected-host.json').read_bytes());c,tree=subprocess.check_output(['git','-C',str(t),'rev-parse','HEAD','HEAD^{tree}']).decode().splitlines();assert (c,tree)==(host['commit'],host['tree'])
native={'schema':'tria-r77-native-shader-editor-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':tree},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':c,'tree':tree,**{k:host[k] for k in ('runId','attempt','job')}}}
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
host=json.loads((e/'expected-host.json').read_bytes());o={'schema':'tria-r77-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['buildCommit'],'tree':host['buildTree']},'compileOrigin':{k:host[k] for k in ('runId','attempt','job')},'studio':built}
(e/'origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
(e/'pages-members.json').write_text(json.dumps({n:pair((p/n).read_bytes()) for n in sorted(expected)},sort_keys=True,indent=2)+'\n')
PY
npm install --no-save --no-package-lock playwright@1.62.1 > "$E/browser-install.log" 2>&1
npx playwright install --with-deps chromium > "$E/browser-binary-install.log" 2>&1
node --check "$T/scripts/r77-studio-shader-editor/shader-editor-browser.cjs"
python3 -B "$T/scripts/r77-studio-shader-editor/verify-shader-editor.py" --self-test | tee "$E/pure.log"
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node "$T/scripts/r77-studio-shader-editor/shader-editor-browser.cjs" "$T" "$B" "$P" "$E/studio-pages.build.json" "$E/origin.json" "$E/native" "$E/raw"
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B "$T/scripts/r77-studio-shader-editor/verify-shader-editor.py" --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$T" --build-source "$B" --pages "$P" --binding "$E/studio-pages.build.json" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d ' ' -f1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d ' ' -f1)" --evidence "$E/raw"
cat "$E/receipt.json"
[[ "$(cat "$E/actual.exit")" = 0 && "$(cat "$E/guard.exit")" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
e=Path(sys.argv[1]);pair=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
a=json.loads((e/'actual.json').read_bytes());r=json.loads((e/'receipt.json').read_bytes());p=json.loads((e/'old-controls.json').read_bytes())
assert r['classification']=='observed_canonical_ordinal_editor' and r['allExact'] and a['targetPassed'] and a['signals']=={'errors':[],'external':[],'http':[]}
assert (r['targets'],r['nativeFiles'],r['browserRawFiles'],r['nativeDownloads'],r['nativeClipboardReads'],r['noJsControls'])==(2,24,84,6,6,2)
assert len(r['views'])==2 and r['raw']==pair((e/'actual.json').read_bytes())
assert len(list((e/'raw').iterdir()))==84 and len(list((e/'raw').glob('*.rgba')))==len(list((e/'raw').glob('*.json')))==26 and len(list((e/'raw').glob('*.wgsl')))==32
for group in ('oldNative','oldBrowserRetained'):
 assert all(pair((e/n).read_bytes())==w for n,w in p[group].items()),group
reload={n:pair((e/n).read_bytes()) for n in p['oldBrowserReloadFallback']}
assert set(reload)=={'raw/desktop-end.rgba','raw/mobile-end.rgba'}
views=[]
for v in a['lanes']:
 name=v['view'];assert name in ('desktop','mobile') and v['want'] and len(v['edits'])==5
 b=v['fresh']['state'];end=v['end']['state'];ed=v['edits'];assert end['graph']==b['graph'] and end['wgsl']==b['wgsl']
 assert (e/f'raw/{name}-denied.rgba').read_bytes()==(e/f'raw/{name}-vector.rgba').read_bytes()
 assert (e/f'raw/{name}-end.rgba').read_bytes()==(e/f'raw/{name}-vector-restore.rgba').read_bytes()
 assert reload[f'raw/{name}-end.rgba']!=p['oldBrowserReloadFallback'][f'raw/{name}-end.rgba']
 views.append({'view':name,'layouts':next(x['layouts'] for x in r['views'] if x['view']==name),'nativeClipboardAndDownload':3,'validEdits':4,'overflowDeniedWithoutChange':True,'oldEndPresetCpuFrame':p['oldBrowserReloadFallback'][f'raw/{name}-end.rgba'],'currentEndReloadedCpuFrame':reload[f'raw/{name}-end.rgba']})
j={'allExact':True,'scope':'Actual corrected canonical ordinal editor, native generated WGSL and CPU fallback only; full old held controls retained. Valid shader reload uses established native fallback; no old preset vs reloaded appearance equality or GPU execution claim.','actual':pair((e/'actual.json').read_bytes()),'receipt':pair((e/'receipt.json').read_bytes()),'nativeFiles':24,'browserRawFiles':84,'exactOldNative':24,'exactOldBrowserRetained':52,'expectedChangedReloadFallbackFrames':2,'views':views,'noJsControls':2,'host':json.loads((e/'expected-host.json').read_bytes()),'oldControls':pair((e/'old-controls.json').read_bytes()),'nativeClippyExit':0}
(e/'corrected-joined.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n')
PY
test -z "$(git -C "$T" status --porcelain --untracked-files=no)"
test -z "$(git -C "$B" status --porcelain --untracked-files=no)"
