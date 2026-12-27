#!/usr/bin/env bash
set -euo pipefail
ROOT="$(pwd -P)"
E="$RUNNER_TEMP/r81-studio-frame-selected-corrected"
P="$RUNNER_TEMP/r81-studio-frame-selected-pages"
B="$E/studio-pages.build.json"
C="$ROOT/scripts/r81-studio-frame-selected-corrected-host/old-controls.json"
G="$ROOT/scripts/r81-studio-frame-selected/verify-frame.py"
mkdir "$E"
trap 'cd "$E"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS' EXIT
test "$GITHUB_JOB" = fresh-web
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = 1fe374a18ba13f3590b6e0ca8857a9f15de38d47
test "$(git rev-parse HEAD^^{tree})" = 44bf13489d9e15454b459cf1d1894efe545d73d0
test "$(git rev-parse HEAD~2)" = 78c03de006801007fd8378047c15c28550dc6dbe
test "$(git rev-parse HEAD~2^{tree})" = 9e98fcf779d551fc98b8bb85cc436b2de536c00b
test "$(git rev-parse HEAD~3)" = 3c6b96eb204e0041b2ae92e89238d4cfae2fe370
test "$(git rev-parse HEAD~3^{tree})" = a4bc06de49527b4c6703930db4d67ff8a77d046b
test "$(git rev-parse HEAD~4)" = 32835f0edf17eb1a71c06105e9f91d9aaa6988f6
test "$(git rev-parse HEAD~4^{tree})" = aa8c62c586e302ab0bf677187e331edd0d0d49ce
test -z "$(git status --porcelain --untracked-files=no)"
echo 'dbe25f24d79aa689b83948ca7064e9308db75f50c1b724c379405ffd531412c0  scripts/r81-studio-frame-selected-corrected-host/old-controls.json' | sha256sum -c -
cp "$C" "$E/old-controls.json"
rustc -vV > "$E/rustc.txt"
cargo --version > "$E/cargo.txt"
node --version > "$E/node.txt"
npm --version > "$E/npm.txt"
wasm-bindgen --version > "$E/wasm-bindgen.txt"
grep -Fx 'release: 1.101.0' "$E/rustc.txt"
grep -Fx 'v24.22.3' "$E/node.txt"
grep -Fx 'wasm-bindgen 0.2.105' "$E/wasm-bindgen.txt"
source_receipt() {
  python3 -B - "$ROOT" "$E" "$1" <<'PY'
from pathlib import Path
import hashlib,json,os,re,subprocess,sys
R,E=map(Path,sys.argv[1:3]);phase=sys.argv[3];sys.path.insert(0,str(R/'scripts'))
from artifact_inputs import input_snapshot
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
g=lambda *a:subprocess.check_output(['git','-C',str(R),*a])
c,t=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert c==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=no')
host={'commit':c,'tree':t,'buildCommit':c,'buildTree':t,'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']}
assert host['runId']>0 and host['attempt']>0 and host['job']=='fresh-web'
N='1fe374a18ba13f3590b6e0ca8857a9f15de38d47';assert g('rev-parse','HEAD^').decode().strip()==N
names=set(g('ls-files','-z').decode().rstrip('\0').split('\0'));inputs=input_snapshot(R,names,'studio')
assert len(inputs['files'])==249 and inputs['sha256']=='984a5b06d49ce78a955f6db3b30f4919568f1ffceba45456070d1e47eb2bd5b6'
for n,h in inputs['files'].items():
 p=R/n;assert p.is_file() and not p.is_symlink() and p.resolve()==p
 assert H(p.read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
pins={
 'apps/studio/src/lib.rs':'c422db75f8cdbc89c256d9aaa91d8d6036def3dbfe763559ba464913bba3d5b8',
 'apps/studio/src/browser.rs':'fa6c552650a9f0604cf02be0968c7a67009fb25e946f4f5d85fc8adb67f9cb9a',
 'apps/studio/index.html':'100f20e90f783f10cf7408b79c39df55bffd9a4f3f400facd12db1b7d1a03184',
 'apps/studio/src/r81_frame_selected_tests.rs':'aa71dd53ee56a630f6bbc0f9817c150b2e3d100cabfabfe78a6335a0cce13aa2',
 'scripts/r81-studio-frame-selected/frame-browser.cjs':'b0f2826cb3646384d88f6e233d1e48fa2a6ebd160f659a6cebd1a079026e213e',
 'scripts/r81-studio-frame-selected/verify-frame.py':'3759cf5d2aeafae8a767c3936d94b7bc47af85ad21affea97bb7d62646bcdfce'
}
for n,h in pins.items():assert H((R/n).read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
# The only post-format desired-path correction is physical navigation before
# the genuine center pick. Invert it to the exact admitted old fixture.
browser_path='scripts/r81-studio-frame-selected/frame-browser.cjs'
old_browser=g('show','3c6b96eb204e0041b2ae92e89238d4cfae2fe370:'+browser_path)
new_browser=(R/browser_path).read_bytes()
old_chunk=b"async function centerPick(p,view){\n const b=await state(p),r=await p.locator('#viewport').boundingBox();assert(r&&r.width>0&&r.height>0);\n const x=r.x+r.width/2,y=r.y+r.height/2;\n if(view==='mobile')await p.touchscreen.tap(x,y);else await p.mouse.click(x,y);\n"
new_chunk=b"async function centerPick(p,view){\n const viewport=p.locator('#viewport');await viewport.scrollIntoViewIfNeeded();\n const b=await state(p),r=await viewport.boundingBox();assert(r&&r.width>0&&r.height>0);\n const x=r.x+r.width/2,y=r.y+r.height/2,screen=p.viewportSize();\n assert(screen&&x>=0&&x<screen.width&&y>=0&&y<screen.height,'center pick must be inside the actual browser viewport');\n if(view==='mobile')await p.touchscreen.tap(x,y);else await p.mouse.click(x,y);\n"
assert H(old_browser)=='5836d1a2bee622478567659f089ba5660da2f55a2d97efa9df6e3bc2c245960f'
assert H(new_browser)=='b0f2826cb3646384d88f6e233d1e48fa2a6ebd160f659a6cebd1a079026e213e'
assert new_browser.count(new_chunk)==1 and new_browser.replace(new_chunk,old_chunk)==old_browser
navigation={'priorNormalizedSibling':{'commit':'368cdc1c77489570b4ac3742a7b07db6d23fbf18','tree':'8a84d20944ea35fb6efb56cf5e2c5c3fab2b8f1e'},'path':browser_path,'old':pair(old_browser),'new':pair(new_browser),'inverseToCanonicalOldExact':True,'approvedPatchSha256':'ec2ad12b98321fa5e6517864f1a52a71a7b62f64b86710bbff575fd2f0b4eb97'}
old=json.loads((E/'old-controls.json').read_bytes());assert old['schema']=='tria-r81-old-studio-controls-v1' and old['oldAll91Raw'] and old['oldIntendedAbsenceBoth'] and len(old['native23'])==23 and len(old['browser68'])==68
receipt={'host':host,'normalized':{'commit':N,'tree':'44bf13489d9e15454b459cf1d1894efe545d73d0'},'preformat':{'commit':'78c03de006801007fd8378047c15c28550dc6dbe','tree':'9e98fcf779d551fc98b8bb85cc436b2de536c00b'},'canonical':{'commit':'3c6b96eb204e0041b2ae92e89238d4cfae2fe370','tree':'a4bc06de49527b4c6703930db4d67ff8a77d046b'},'accepted':{'commit':'32835f0edf17eb1a71c06105e9f91d9aaa6988f6','tree':'aa8c62c586e302ab0bf677187e331edd0d0d49ce'},'studioInputs':inputs,'frozenAndProductPins':pins,'browserNavigationFixtureRepair':navigation,'oldControls':pair((E/'old-controls.json').read_bytes())}
out=(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode()
if phase=='pre':
 (E/'expected-host.json').write_text(json.dumps(host,sort_keys=True,indent=2)+'\n')
 (E/'source-preflight.json').write_bytes(out)
else:
 assert (E/'source-preflight.json').read_bytes()==out
 assert json.loads((E/'expected-host.json').read_bytes())==host
 (E/'source-postflight.json').write_bytes(out)
print(json.dumps({'phase':phase,'allExact':True,'host':host,'sourceCount':len(inputs['files']),'inputSha256':inputs['sha256']},sort_keys=True))
PY
}
source_receipt pre
set +e
python3 -B scripts/build_pages.py --output "$P" --report "$B" > "$E/pages.build.stdout" 2> "$E/pages.build.stderr"
PAGER=$?
set -e
printf '%s\n' "$PAGER" > "$E/pages.build.exit"
cat "$E/pages.build.stdout"
if test "$PAGER" != 0; then cat "$E/pages.build.stderr"; exit 1; fi
python3 -B - "$ROOT" "$P" "$E" <<'PY'
from pathlib import Path
import hashlib,json,subprocess,sys
R,P,E=map(Path,sys.argv[1:]);sys.path.insert(0,str(R/'scripts'))
from artifact_inputs import input_snapshot,verify_binding
from build_pages import collect_pages_static,verify_output
from package import validate_studio
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:dict(bytes=len(b),sha256=H(b))
g=lambda *a:subprocess.check_output(['git','-C',str(R),*a])
names=set(g('ls-files','-z').decode().rstrip('\0').split('\0'));inputs=input_snapshot(R,names,'studio')
host=json.loads((E/'expected-host.json').read_bytes());pre=json.loads((E/'source-preflight.json').read_bytes());assert pre['studioInputs']==inputs
static=collect_pages_static(R,names);assert len(static)==35;verify_output(static,P,set(static)|{'.nojekyll','studio/index.html'})
binding=(E/'studio-pages.build.json').read_bytes();b=json.loads(binding);studio=P/'studio/index.html'
verify_binding(R,names,'studio',b,{'dist/Tria-Studio.html':studio})
embedded=validate_studio(studio);assert embedded==b['embedded_wasm_sha256']
built={**pair(studio.read_bytes()),'bindingBytes':len(binding),'bindingSha256':H(binding),'embeddedWasmSha256':embedded,'inputCount':len(inputs['files']),'inputSha256':inputs['sha256']}
out=(E/'pages.build.stdout').read_text();start=out.rfind('{\n  "files":');assert start>=0
assert json.loads(out[start:])=={'files':37,'static_files':35,'studio_bytes':built['bytes'],'studio_sha256':built['sha256'],'studio_embedded_wasm_sha256':embedded,'studio_binding_sha256':H(binding)}
(E/'studio-index.html').write_bytes(studio.read_bytes())
o={'schema':'tria-r81-studio-build-origin-v1','mode':'fresh_for_observation','source':{k:host[k] for k in ('commit','tree')},'studio':built,'compileOrigin':{k:host[k] for k in ('runId','attempt','job')},'freshBuildExit':0,'all37Pages':{n:pair((P/n).read_bytes()) for n in sorted(set(static)|{'.nojekyll','studio/index.html'})}}
(E/'origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
print(json.dumps(o,sort_keys=True))
PY
python3 -B "$G" --self-test > "$E/pure.log"
cat "$E/pure.log"
set +e
TRIA_R81_FRAME_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r81_frame_selected_tests::r81_native_selected_bounds_and_camera_reference -- --exact --nocapture --test-threads=1 > "$E/native.stdout" 2> "$E/native.stderr"
N=$?
set -e
printf '%s\n' "$N" > "$E/native.exit"
cat "$E/native.stdout"
if test "$N" != 0; then cat "$E/native.stderr"; exit 1; fi
python3 -B - "$E" <<'PY'
from pathlib import Path
import hashlib,json,sys
E=Path(sys.argv[1]);r=E/'native';h=json.loads((E/'expected-host.json').read_bytes())
pair=lambda b:dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
names={'oracle.json','r81-frame-selected.glb'}|{f'{n}.{e}' for n in ('whole','selected-whole','zoom-orbit','reference-framed','reference-restored','empty-selected','fresh') for e in ('rgba','json','glb')}
assert len(names)==23 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
rows={n:pair((r/n).read_bytes()) for n in sorted(names)}
lines=(E/'native.stdout').read_bytes().splitlines()
markers=[x for x in lines if b'R81_FRAME_NATIVE ' in x]
expected=[b'R81_FRAME_NATIVE '+n.encode() for n in ('whole','selected-whole','zoom-orbit','reference-framed','reference-restored','empty-selected','fresh')]
prefix=b'test r81_frame_selected_tests::r81_native_selected_bounds_and_camera_reference ... '
assert len(markers)==7 and markers[0] in (expected[0],prefix+expected[0]) and markers[1:]==expected[1:]
assert [x for x in lines if x.startswith(b'R81_FRAME_CONTROL ')]==[b'R81_FRAME_CONTROL '+(r/'oracle.json').read_bytes()]
assert any(b'1 passed; 0 failed;' in x for x in lines)
o={'schema':'tria-r81-native-frame-origin-v1','mode':'fresh_for_observation','source':{k:h[k] for k in ('commit','tree')},'nativeExit':0,'oracle':rows['oracle.json'],'files':rows,'host':{'checkout':h['commit'],'tree':h['tree'],**{k:h[k] for k in ('runId','attempt','job')}}}
(E/'native-origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
PY
set +e
node scripts/r81-studio-frame-selected/frame-browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw" > "$E/actual.json" 2> "$E/actual.stderr"
R=$?
printf '%s\n' "$R" > "$E/actual.exit"
python3 -B "$G" --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$ROOT" --build-source "$ROOT" --pages "$P" --binding "$B" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f 1)" --expected-host "$E/expected-host.json" --oracle "$E/native" --native-origin "$E/native-origin.json" --expected-oracle-sha "$(sha256sum "$E/native/oracle.json" | cut -d ' ' -f 1)" --expected-native-origin-sha "$(sha256sum "$E/native-origin.json" | cut -d ' ' -f 1)" --evidence "$E/raw" > "$E/receipt.json" 2> "$E/guard.stderr"
GATE=$?
printf '%s\n' "$GATE" > "$E/guard.exit"
set -e
cat "$E/receipt.json"
if test "$R" != 0 || test "$GATE" != 0 || test -s "$E/actual.stderr" || test -s "$E/guard.stderr"; then cat "$E/actual.stderr" "$E/guard.stderr"; exit 1; fi
source_receipt post
python3 -B - "$E" "$P" <<'PY'
from pathlib import Path
import hashlib,json,sys
E,P=map(Path,sys.argv[1:]);j=lambda n:json.loads((E/n).read_bytes());pair=lambda b:dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
o=j('old-controls.json');r=j('receipt.json');h=j('expected-host.json');origin=j('origin.json')
assert r['classification']=='observed_native_selected_camera_frame' and r['allExact'] and r['actualTargetLanes']==2 and r['browserEvidenceFiles']==168 and r['noJs']==2
assert r['native']['files']==23 and r['native']['completeCpuRgba']==7 and r['native']['nativeReferenceOnly'] is True
assert all(v['actualTarget'] is True and v['retainedHealthy'] is True and v['rawFiles']==84 and v['cameraOnly'] is True and v['centerPickSelectedMesh'] is True and v['pausedReturnFullExact'] is True and v['actualTypedDenials']==10 for v in r['views'])
assert {k:r['source'][k] for k in h}==h and r['studio']==origin['studio']
assert (E/'source-preflight.json').read_bytes()==(E/'source-postflight.json').read_bytes()
native={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'native').iterdir())}
browser={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'raw').iterdir())}
assert len(native)==23 and len(browser)==168
actualOld={n:(native|browser).get(n) for n in o['native23']|o['browser68']}
expectedOld=o['native23']|o['browser68'];differences={n:{'old':v,'current':actualOld[n]} for n,v in expectedOld.items() if actualOld[n]!=v}
comparison={'schema':'tria-r81-old-current-comparison-v1','prior':o['oldProvider'],'priorIndependent':o['independentReceipt'],'oldRawExpected':91,'allOldRawExact':not differences,'actualOldRaw':actualOld,'differences':differences,'newNativeRaw':len(native),'newBrowserRaw':len(browser),'currentGuard':pair((E/'receipt.json').read_bytes())}
(E/'old-comparison.json').write_text(json.dumps(comparison,sort_keys=True,indent=2)+'\n')
assert len(expectedOld)==91 and not differences,differences
assert origin['all37Pages']=={n:pair((P/n).read_bytes()) for n in origin['all37Pages']}
j={'schema':'tria-r81-studio-corrected-joined-v1','allExact':True,'newStudioBuild':True,'nativeReferenceOnly':True,'nativeExit':0,'browserExit':0,'guardExit':0,'pagesBuildExit':0,'rawFiles':191,'oldRaw91Exact':True,'actualDesiredLanes':2,'actualTypedDenials':20,'noJs':2,'host':h,'studio':r['studio'],'receipt':pair((E/'receipt.json').read_bytes()),'oldComparison':pair((E/'old-comparison.json').read_bytes())}
(E/'corrected-joined.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n')
assert sum(p.is_file() for p in E.rglob('*'))==219
print(json.dumps(j,sort_keys=True))
PY
