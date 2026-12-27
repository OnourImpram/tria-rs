#!/usr/bin/env bash
set -euo pipefail
ROOT="$(pwd -P)"
E="$RUNNER_TEMP/r83-studio-authored-roughness-corrected"
P="$RUNNER_TEMP/r83-studio-authored-roughness-pages"
B="$E/studio-pages.build.json"
C="$ROOT/scripts/r83-studio-authored-roughness-corrected-host/old-controls.json"
G="$ROOT/scripts/r83-studio-authored-roughness/verify-roughness.py"
mkdir "$E"
finish() {
  local rc=$?
  trap - EXIT
  if ! (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi
  exit "$rc"
}
trap finish EXIT
test "$GITHUB_JOB" = fresh-web
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = 624705c0e96131b8117d25a51feb50e0daea99e0
test "$(git rev-parse HEAD^^{tree})" = b26290c5dead8919cee55ffe2a260fe6dbe3e156
test "$(git rev-parse HEAD~2)" = f3bffa8812890556fa6767a7c21c59142d52a4ad
test "$(git rev-parse HEAD~2^{tree})" = b80e9ff970b28fef8b74b79becd35b1ca447558f
test "$(git rev-parse HEAD~3)" = 058af78723d7b598d5ed876f7de982ce379d6c7d
test "$(git rev-parse HEAD~3^{tree})" = 564061d55ce91c1477032f71eb716df5b9a01478
test "$(git rev-parse HEAD~4)" = db331d60c9483d7e58698197f5a393886e9b0063
test "$(git rev-parse HEAD~4^{tree})" = 29486d0027e82ad7bc3ec615d67f7d008941165d
test -z "$(git status --porcelain --untracked-files=no)"
echo '151ddb22a3d4f220850a97b825d780fc60651cd7d40b7a50d972e75f23f3da48  scripts/r83-studio-authored-roughness-corrected-host/old-controls.json' | sha256sum -c -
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
N='624705c0e96131b8117d25a51feb50e0daea99e0';assert g('rev-parse','HEAD^').decode().strip()==N
names=set(g('ls-files','-z').decode().rstrip('\0').split('\0'));inputs=input_snapshot(R,names,'studio')
assert len(inputs['files'])==256 and inputs['sha256']=='cbc5385828c3e415256783e033cdb77076de9dac419de69c9b73641456a803d4'
for n,h in inputs['files'].items():
 p=R/n;assert p.is_file() and not p.is_symlink() and p.resolve()==p
 assert H(p.read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
pins={
 'apps/studio/src/lib.rs':'bb46eb061874b15c2a6123e406a634efdf574e5adf613e59a21e587e15f68f45',
 'apps/studio/src/browser.rs':'3f371acdd659c713249dee177d4d83fb8aed4e2f2de0737d7f6c5a333a83fe51',
 'apps/studio/index.html':'006ac1b4f04136a64839bd29e021ad4bad01d12b700058882943aafb672d4483',
 'apps/studio/src/r83_authored_roughness_tests.rs':'946071447d4a1e00aceb0d44dde23b7d2081677207565624755d8742aa3f8fe3',
 'scripts/r83-studio-authored-roughness/roughness-browser.cjs':'783b4626b2d8ffc5d1acbf9a6d2ddffb42be145f098d4e39a7a02b0e9c0c816c',
 'scripts/r83-studio-authored-roughness/verify-roughness.py':'df73b53d6c101674515fc930ad4be457a5502f9ef05fd8733ecc7360ff43fa37'
}
for n,h in pins.items():assert H((R/n).read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
# The genuine browser observer and strict guard retain their exact frozen
# canonical old bytes. Native formatting only is separately admitted by root.
for n in ('scripts/r83-studio-authored-roughness/roughness-browser.cjs','scripts/r83-studio-authored-roughness/verify-roughness.py'):
 assert (R/n).read_bytes()==g('show','058af78723d7b598d5ed876f7de982ce379d6c7d:'+n),n
old=json.loads((E/'old-controls.json').read_bytes());assert old['schema']=='tria-r83-old-studio-controls-v1' and old['oldAll135Raw'] and old['oldIntendedAbsenceBoth'] and len(old['native25'])==25 and len(old['browser110'])==110 and old['priorV1ActualFailurePreserved']['actualV1PartialRaw114LiteralInV2']
receipt={'host':host,'normalized':{'commit':N,'tree':'b26290c5dead8919cee55ffe2a260fe6dbe3e156'},'preformat':{'commit':'f3bffa8812890556fa6767a7c21c59142d52a4ad','tree':'b80e9ff970b28fef8b74b79becd35b1ca447558f'},'canonical':{'commit':'058af78723d7b598d5ed876f7de982ce379d6c7d','tree':'564061d55ce91c1477032f71eb716df5b9a01478'},'accepted':{'commit':'db331d60c9483d7e58698197f5a393886e9b0063','tree':'29486d0027e82ad7bc3ec615d67f7d008941165d'},'studioInputs':inputs,'frozenAndProductPins':pins,'oldControls':pair((E/'old-controls.json').read_bytes())}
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
o={'schema':'tria-r83-studio-build-origin-v1','mode':'fresh_for_observation','source':{k:host[k] for k in ('commit','tree')},'studio':built,'compileOrigin':{k:host[k] for k in ('runId','attempt','job')},'freshBuildExit':0,'all37Pages':{n:pair((P/n).read_bytes()) for n in sorted(set(static)|{'.nojekyll','studio/index.html'})}}
(E/'origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
print(json.dumps(o,sort_keys=True))
PY
node --check scripts/r83-studio-authored-roughness/roughness-browser.cjs
python3 -B "$G" --self-test > "$E/pure.log"
cat "$E/pure.log"
set +e
TRIA_R83_ROUGHNESS_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r83_authored_roughness_tests::r83_native_roughness_existing_history_reference -- --exact --nocapture --test-threads=1 > "$E/native.stdout" 2> "$E/native.stderr"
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
names={'oracle.json','r83-roughness.glb','r83-animated.glb','r83-unsupported.glb'}|{f'{n}.{e}' for n in ('before','temporary','temporary-reset','reference-edited','reference-undo','reference-redo','fresh') for e in ('rgba','json','glb')}
assert len(names)==25 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
rows={n:pair((r/n).read_bytes()) for n in sorted(names)}
assert rows['r83-roughness.glb']=={'bytes':1436,'sha256':'a9c8b453d531135d6a6052590f850e0187da86a910752cf2c405b03b48a64527'}
assert rows['r83-animated.glb']=={'bytes':1868,'sha256':'34402e14d81610e809b65d90ffc1478190847f5fc41c99a6af24f81ef76a8eaa'}
assert rows['r83-unsupported.glb']=={'bytes':2288,'sha256':'7b11f710e0aa09fc898742f301755920ab4c08187fd66591eb918b42d0b1e8dd'}
lines=(E/'native.stdout').read_bytes().splitlines()
markers=[x for x in lines if b'R83_ROUGHNESS_NATIVE ' in x]
expected=[b'R83_ROUGHNESS_NATIVE '+n.encode() for n in ('before','temporary','temporary-reset','reference-edited','reference-undo','reference-redo','fresh')]
prefix=b'test r83_authored_roughness_tests::r83_native_roughness_existing_history_reference ... '
assert len(markers)==7 and markers[0] in (expected[0],prefix+expected[0]) and markers[1:]==expected[1:]
assert [x for x in lines if x.startswith(b'R83_ROUGHNESS_CONTROL ')]==[b'R83_ROUGHNESS_CONTROL '+(r/'oracle.json').read_bytes()]
assert any(b'1 passed; 0 failed;' in x for x in lines)
o={'schema':'tria-r83-native-roughness-origin-v1','mode':'fresh_for_observation','source':{k:h[k] for k in ('commit','tree')},'nativeExit':0,'oracle':rows['oracle.json'],'files':rows,'host':{'checkout':h['commit'],'tree':h['tree'],**{k:h[k] for k in ('runId','attempt','job')}}}
(E/'native-origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
PY
set +e
node scripts/r83-studio-authored-roughness/roughness-browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw" > "$E/actual.json" 2> "$E/actual.stderr"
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
assert r['classification']=='observed_selected_authored_roughness' and r['allExact'] and r['actualTargetLanes']==2 and r['browserEvidenceFiles']==338 and r['noJs']==2
assert r['native']['files']==25 and r['native']['completeCpuRgba']==7 and r['native']['nativeReferenceOnly'] is True and r['native']['completeMaterialOnlyEdit'] is True and r['native']['uniqueAndSharedHandlesExact'] is True and r['native']['temporaryOverrideNotAuthored'] is True and r['native']['oneExistingHistoryCommand'] is True and r['native']['completeUndoRedoExact'] is True
assert all(v['actualTarget'] is True and v['retainedHealthy'] is True and v['rawFiles']==169 and v['completeMaterialOnlyEdit'] is True and v['nativeUndoRedoExact'] is True and v['actualTypedDenials']==29 for v in r['views'])
assert {k:r['source'][k] for k in h}==h and r['studio']==origin['studio']
assert (E/'source-preflight.json').read_bytes()==(E/'source-postflight.json').read_bytes()
native={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'native').iterdir())}
browser={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'raw').iterdir())}
assert len(native)==25 and len(browser)==338
actualOld={n:(native|browser).get(n) for n in o['native25']|o['browser110']}
expectedOld=o['native25']|o['browser110'];differences={n:{'old':v,'current':actualOld[n]} for n,v in expectedOld.items() if actualOld[n]!=v}
comparison={'schema':'tria-r83-old-current-comparison-v1','prior':o['oldProvider'],'priorIndependent':o['independentReceipt'],'oldRawExpected':135,'allOldRawExact':not differences,'actualOldRaw':actualOld,'differences':differences,'newNativeRaw':len(native),'newBrowserRaw':len(browser),'currentGuard':pair((E/'receipt.json').read_bytes())}
(E/'old-comparison.json').write_text(json.dumps(comparison,sort_keys=True,indent=2)+'\n')
assert len(expectedOld)==135 and not differences,differences
assert origin['all37Pages']=={n:pair((P/n).read_bytes()) for n in origin['all37Pages']}
j={'schema':'tria-r83-studio-corrected-joined-v1','allExact':True,'newStudioBuild':True,'nativeReferenceOnly':True,'nativeExit':0,'browserExit':0,'guardExit':0,'pagesBuildExit':0,'rawFiles':363,'oldRaw135Exact':True,'actualDesiredLanes':2,'actualTypedDenials':58,'noJs':2,'host':h,'studio':r['studio'],'receipt':pair((E/'receipt.json').read_bytes()),'oldComparison':pair((E/'old-comparison.json').read_bytes())}
(E/'corrected-joined.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n')
assert sum(p.is_file() for p in E.rglob('*'))==391
print(json.dumps(j,sort_keys=True))
PY
