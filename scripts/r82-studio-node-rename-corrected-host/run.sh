#!/usr/bin/env bash
set -euo pipefail
ROOT="$(pwd -P)"
E="$RUNNER_TEMP/r82-studio-node-rename-corrected"
P="$RUNNER_TEMP/r82-studio-node-rename-pages"
B="$E/studio-pages.build.json"
C="$ROOT/scripts/r82-studio-node-rename-corrected-host/old-controls.json"
G="$ROOT/scripts/r82-studio-node-rename/verify-rename.py"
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
test "$(git rev-parse HEAD^)" = d8e98d87e031aa6bda0dd77aeb5b15f3f170039d
test "$(git rev-parse HEAD^^{tree})" = 7f6740e95f4bd45ee7795214e17cfb7eaaf7a7fc
test "$(git rev-parse HEAD~2)" = 7a0fe8723a74f066ed576b34a7f74f1d6804ad7d
test "$(git rev-parse HEAD~2^{tree})" = ca6b51c19b653d0a3310e60db9d67b34aff6587a
test "$(git rev-parse HEAD~3)" = 55e59fff3ba7f4875c1a10048be969ee763255d1
test "$(git rev-parse HEAD~3^{tree})" = 89282801b5747fc7c334eddbef9bb63418647cf2
test "$(git rev-parse HEAD~4)" = a837d11f73cedea0d6efe2c257f95d4c05bf04f6
test "$(git rev-parse HEAD~4^{tree})" = 94c52e26b9260dcc0d850b0f1d0b11f0f404cee7
test -z "$(git status --porcelain --untracked-files=no)"
echo '9ecb15e172c1f3bccbe8f3c4f35220c5367d50f89ba491a74c9da8072efb9d08  scripts/r82-studio-node-rename-corrected-host/old-controls.json' | sha256sum -c -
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
N='d8e98d87e031aa6bda0dd77aeb5b15f3f170039d';assert g('rev-parse','HEAD^').decode().strip()==N
names=set(g('ls-files','-z').decode().rstrip('\0').split('\0'));inputs=input_snapshot(R,names,'studio')
assert len(inputs['files'])==252 and inputs['sha256']=='e33bda63b90d554267bbffaed5507318b9e5919ad0c159eaff2440b9dc3087ef'
for n,h in inputs['files'].items():
 p=R/n;assert p.is_file() and not p.is_symlink() and p.resolve()==p
 assert H(p.read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
pins={
 'apps/studio/src/lib.rs':'cc1bcdf485598d3bb1b6097b1779baf62a609ca109be029d5b77e240ad73966b',
 'apps/studio/src/browser.rs':'8423eba4bcc59bcc1db2cf596be4bfddaf1457a146bd1d0ab9fba39b3cc11fab',
 'apps/studio/index.html':'9f1d7b588d93c4c641adf6cc13fd6d4145fadab8d7f6dbd53b626154ad5ca100',
 'apps/studio/src/r82_node_rename_tests.rs':'3af9030d96e6bcdba330ad82c1adde610b596f6ec916f2f52d01ff7c96236d3f',
 'scripts/r82-studio-node-rename/rename-browser.cjs':'694fb7e7fbf222e70017fbdb44e8e4be6edf4eb12de769c43a338d41c2127479',
 'scripts/r82-studio-node-rename/verify-rename.py':'5645dc706c8679f1ef660350321f2fedc81da87ea666ad3417199213c1db3fa9'
}
for n,h in pins.items():assert H((R/n).read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
# The genuine browser observer and strict guard retain their exact frozen
# canonical old bytes. Native formatting only is separately admitted by root.
for n in ('scripts/r82-studio-node-rename/rename-browser.cjs','scripts/r82-studio-node-rename/verify-rename.py'):
 assert (R/n).read_bytes()==g('show','55e59fff3ba7f4875c1a10048be969ee763255d1:'+n),n
old=json.loads((E/'old-controls.json').read_bytes());assert old['schema']=='tria-r82-old-studio-controls-v1' and old['oldAll92Raw'] and old['oldIntendedAbsenceBoth'] and len(old['native24'])==24 and len(old['browser68'])==68
receipt={'host':host,'normalized':{'commit':N,'tree':'7f6740e95f4bd45ee7795214e17cfb7eaaf7a7fc'},'preformat':{'commit':'7a0fe8723a74f066ed576b34a7f74f1d6804ad7d','tree':'ca6b51c19b653d0a3310e60db9d67b34aff6587a'},'canonical':{'commit':'55e59fff3ba7f4875c1a10048be969ee763255d1','tree':'89282801b5747fc7c334eddbef9bb63418647cf2'},'accepted':{'commit':'a837d11f73cedea0d6efe2c257f95d4c05bf04f6','tree':'94c52e26b9260dcc0d850b0f1d0b11f0f404cee7'},'studioInputs':inputs,'frozenAndProductPins':pins,'oldControls':pair((E/'old-controls.json').read_bytes())}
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
o={'schema':'tria-r82-studio-build-origin-v1','mode':'fresh_for_observation','source':{k:host[k] for k in ('commit','tree')},'studio':built,'compileOrigin':{k:host[k] for k in ('runId','attempt','job')},'freshBuildExit':0,'all37Pages':{n:pair((P/n).read_bytes()) for n in sorted(set(static)|{'.nojekyll','studio/index.html'})}}
(E/'origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
print(json.dumps(o,sort_keys=True))
PY
node --check scripts/r82-studio-node-rename/rename-browser.cjs
python3 -B "$G" --self-test > "$E/pure.log"
cat "$E/pure.log"
set +e
TRIA_R82_RENAME_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r82_node_rename_tests::r82_native_duplicate_names_existing_history_reference -- --exact --nocapture --test-threads=1 > "$E/native.stdout" 2> "$E/native.stderr"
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
names={'oracle.json','r82-node-rename.glb','r82-animated.glb'}|{f'{n}.{e}' for n in ('left','right','before','reference-renamed','reference-undo','reference-redo','fresh') for e in ('rgba','json','glb')}
assert len(names)==24 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
rows={n:pair((r/n).read_bytes()) for n in sorted(names)}
lines=(E/'native.stdout').read_bytes().splitlines()
markers=[x for x in lines if b'R82_RENAME_NATIVE ' in x]
expected=[b'R82_RENAME_NATIVE '+n.encode() for n in ('left','right','before','reference-renamed','reference-undo','reference-redo','fresh')]
prefix=b'test r82_node_rename_tests::r82_native_duplicate_names_existing_history_reference ... '
assert len(markers)==7 and markers[0] in (expected[0],prefix+expected[0]) and markers[1:]==expected[1:]
assert [x for x in lines if x.startswith(b'R82_RENAME_CONTROL ')]==[b'R82_RENAME_CONTROL '+(r/'oracle.json').read_bytes()]
assert any(b'1 passed; 0 failed;' in x for x in lines)
o={'schema':'tria-r82-native-rename-origin-v1','mode':'fresh_for_observation','source':{k:h[k] for k in ('commit','tree')},'nativeExit':0,'oracle':rows['oracle.json'],'files':rows,'host':{'checkout':h['commit'],'tree':h['tree'],**{k:h[k] for k in ('runId','attempt','job')}}}
(E/'native-origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
PY
set +e
node scripts/r82-studio-node-rename/rename-browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw" > "$E/actual.json" 2> "$E/actual.stderr"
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
assert r['classification']=='observed_selected_local_name_edit' and r['allExact'] and r['actualTargetLanes']==2 and r['browserEvidenceFiles']==242 and r['noJs']==2
assert r['native']['files']==24 and r['native']['completeCpuRgba']==7 and r['native']['nativeReferenceOnly'] is True and r['native']['nameOnly'] is True and r['native']['duplicateNamesDistinctIds'] is True and r['native']['oneExistingHistoryCommand'] is True and r['native']['completeUndoRedoExact'] is True
assert all(v['actualTarget'] is True and v['retainedHealthy'] is True and v['rawFiles']==121 and v['completeNameOnlyEdit'] is True and v['nativeUndoRedoExact'] is True and v['actualTypedDenials']==17 for v in r['views'])
assert {k:r['source'][k] for k in h}==h and r['studio']==origin['studio']
assert (E/'source-preflight.json').read_bytes()==(E/'source-postflight.json').read_bytes()
native={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'native').iterdir())}
browser={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'raw').iterdir())}
assert len(native)==24 and len(browser)==242
actualOld={n:(native|browser).get(n) for n in o['native24']|o['browser68']}
expectedOld=o['native24']|o['browser68'];differences={n:{'old':v,'current':actualOld[n]} for n,v in expectedOld.items() if actualOld[n]!=v}
comparison={'schema':'tria-r82-old-current-comparison-v1','prior':o['oldProvider'],'priorIndependent':o['independentReceipt'],'oldRawExpected':92,'allOldRawExact':not differences,'actualOldRaw':actualOld,'differences':differences,'newNativeRaw':len(native),'newBrowserRaw':len(browser),'currentGuard':pair((E/'receipt.json').read_bytes())}
(E/'old-comparison.json').write_text(json.dumps(comparison,sort_keys=True,indent=2)+'\n')
assert len(expectedOld)==92 and not differences,differences
assert origin['all37Pages']=={n:pair((P/n).read_bytes()) for n in origin['all37Pages']}
j={'schema':'tria-r82-studio-corrected-joined-v1','allExact':True,'newStudioBuild':True,'nativeReferenceOnly':True,'nativeExit':0,'browserExit':0,'guardExit':0,'pagesBuildExit':0,'rawFiles':266,'oldRaw92Exact':True,'actualDesiredLanes':2,'actualTypedDenials':34,'noJs':2,'host':h,'studio':r['studio'],'receipt':pair((E/'receipt.json').read_bytes()),'oldComparison':pair((E/'old-comparison.json').read_bytes())}
(E/'corrected-joined.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n')
assert sum(p.is_file() for p in E.rglob('*'))==294
print(json.dumps(j,sort_keys=True))
PY
