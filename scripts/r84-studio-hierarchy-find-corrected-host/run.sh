#!/usr/bin/env bash
set -euo pipefail
ROOT="$(pwd -P)"
E="$RUNNER_TEMP/r84-studio-hierarchy-find-corrected"
P="$RUNNER_TEMP/r84-studio-hierarchy-find-pages"
B="$E/studio-pages.build.json"
C="$ROOT/scripts/r84-studio-hierarchy-find-corrected-host/old-controls.json"
G="$ROOT/scripts/r84-studio-hierarchy-find/verify-find.py"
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
test "$(git rev-parse HEAD^)" = 482d53d408cb14264d4c13002472ff3fbb190a06
test "$(git rev-parse HEAD^^{tree})" = e81ebc4cdd71357f87b2dcc2f0272f2741d2d6d3
test "$(git rev-parse HEAD~2)" = f4789ffef19ba399c284bdb5b9143784939ddf5e
test "$(git rev-parse HEAD~2^{tree})" = 4d604e0eba06780f1c06c055c326da1ab82c2b73
test "$(git rev-parse HEAD~3)" = 57328d9d104373bf53cea3f48830eca9db2cde8d
test "$(git rev-parse HEAD~3^{tree})" = ae159b9e72c07061b1be49dc5975a87134db42ee
test "$(git rev-parse HEAD~4)" = d47f6d9bacf63c297c522d0e72d538dd67d7a82f
test "$(git rev-parse HEAD~4^{tree})" = 3275c691c041c48e3860846cf98175831ffd4ded
test -z "$(git status --porcelain --untracked-files=no)"
echo '342332d18e84ad5028d845ea61fbd1760c639a71e551e221419878cb9dc4f497  scripts/r84-studio-hierarchy-find-corrected-host/old-controls.json' | sha256sum -c -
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
N='482d53d408cb14264d4c13002472ff3fbb190a06';assert g('rev-parse','HEAD^').decode().strip()==N
names=set(g('ls-files','-z').decode().rstrip('\0').split('\0'));inputs=input_snapshot(R,names,'studio')
assert len(inputs['files'])==259 and inputs['sha256']=='59ac2ac6bac4983c8292e1fff31682f43959b6d55aa0ddd5a865cfc47eb6c0cf'
for n,h in inputs['files'].items():
 p=R/n;assert p.is_file() and not p.is_symlink() and p.resolve()==p
 assert H(p.read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
pins={
 'apps/studio/src/lib.rs':'d21bf296fd5e35b4d9403e9107a94e00a3695ba8ac4bfe4bcf4aa1c3e334d8a1',
 'apps/studio/src/browser.rs':'3f371acdd659c713249dee177d4d83fb8aed4e2f2de0737d7f6c5a333a83fe51',
 'apps/studio/index.html':'f41b996b68d900c24bb06eaea85aef3ff657295ca076a8ddd88d774f65fce785',
 'apps/studio/src/r84_hierarchy_find_tests.rs':'6e4e4d1dd4582403ca7f7ded2f10563a9f6e37cb9c91aff31e59df08a2aaa37e',
 'scripts/r84-studio-hierarchy-find/find-browser.cjs':'114a43b99af863c2979f081a67a3b5cc07b6febcbee8ed09ac9b96f937689913',
 'scripts/r84-studio-hierarchy-find/verify-find.py':'53f13ddfa45c14765a62401edde6d5787405aa37b714ddbb850f185ab17f03eb'
}
for n,h in pins.items():assert H((R/n).read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
# The genuine browser observer and strict guard retain their exact frozen
# canonical old bytes. Native formatting only is separately admitted by root.
for n in ('scripts/r84-studio-hierarchy-find/find-browser.cjs','scripts/r84-studio-hierarchy-find/verify-find.py'):
 assert (R/n).read_bytes()==g('show','57328d9d104373bf53cea3f48830eca9db2cde8d:'+n),n
old=json.loads((E/'old-controls.json').read_bytes());assert old['schema']=='tria-r84-old-studio-controls-v1' and old['oldAll96Raw'] and old['oldIntendedAbsenceBoth'] and len(old['native30'])==30 and len(old['browser66'])==66
receipt={'host':host,'normalized':{'commit':N,'tree':'e81ebc4cdd71357f87b2dcc2f0272f2741d2d6d3'},'preformat':{'commit':'f4789ffef19ba399c284bdb5b9143784939ddf5e','tree':'4d604e0eba06780f1c06c055c326da1ab82c2b73'},'canonical':{'commit':'57328d9d104373bf53cea3f48830eca9db2cde8d','tree':'ae159b9e72c07061b1be49dc5975a87134db42ee'},'accepted':{'commit':'d47f6d9bacf63c297c522d0e72d538dd67d7a82f','tree':'3275c691c041c48e3860846cf98175831ffd4ded'},'studioInputs':inputs,'frozenAndProductPins':pins,'oldControls':pair((E/'old-controls.json').read_bytes())}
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
o={'schema':'tria-r84-studio-build-origin-v1','mode':'fresh_for_observation','source':{k:host[k] for k in ('commit','tree')},'studio':built,'compileOrigin':{k:host[k] for k in ('runId','attempt','job')},'freshBuildExit':0,'all37Pages':{n:pair((P/n).read_bytes()) for n in sorted(set(static)|{'.nojekyll','studio/index.html'})}}
(E/'origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
print(json.dumps(o,sort_keys=True))
PY
node --check scripts/r84-studio-hierarchy-find/find-browser.cjs
python3 -B "$G" --self-test > "$E/pure.log"
cat "$E/pure.log"
set +e
TRIA_R84_HIERARCHY_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r84_hierarchy_find_tests::r84_native_original_hierarchy_selection_history_reference -- --exact --nocapture --test-threads=1 > "$E/native.stdout" 2> "$E/native.stderr"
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
rows=('local','left','right','clear','hidden','restored','fresh')
names={f'{k}.{x}' for k in rows for x in ('rgba','json','glb','tree.json')}|{'oracle.json','r84-hierarchy.glb'}
assert len(names)==30 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
files={n:pair((r/n).read_bytes()) for n in sorted(names)}
assert files['r84-hierarchy.glb']=={'bytes':1532,'sha256':'eda616649c37b3ce94b9a84f8caee8938dbc13e2dfa125f536d88719a00dd1ff'}
ls=(E/'native.stdout').read_text().splitlines()
assert [x.split('R84_HIERARCHY_NATIVE ',1)[1] for x in ls if 'R84_HIERARCHY_NATIVE ' in x]==list(rows)
assert [x.split('R84_HIERARCHY_CONTROL ',1)[1].encode() for x in ls if 'R84_HIERARCHY_CONTROL ' in x]==[(r/'oracle.json').read_bytes()]
assert any('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)
o={'schema':'tria-r84-native-hierarchy-origin-v1','mode':'fresh_for_observation','source':{k:h[k] for k in ('commit','tree')},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':h['commit'],'tree':h['tree'],**{k:h[k] for k in ('runId','attempt','job')}}}
(E/'native-origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
PY
set +e
node scripts/r84-studio-hierarchy-find/find-browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw" > "$E/actual.json" 2> "$E/actual.stderr"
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
assert r['classification']=='observed_accessible_hierarchy_find' and r['allExact'] and r['actualTargetLanes']==2 and r['browserEvidenceFiles']==150 and r['noJs']==2
assert r['native']['files']==30 and r['native']['completeCpuRgba']==7 and r['native']['completeNativeTreeJson']==7 and r['native']['nativeReferenceOnly'] is True and r['native']['duplicateNamesDistinctIds'] is True and r['native']['completeSelectionExportExact'] is True and r['native']['completeHideUndoExact'] is True
assert all(v['actualTarget'] is True and v['retainedHealthy'] is True and v['rawFiles']==75 and v['focusOnlyJumpCount']==6 and v['nativeSelectionOnlyOnActivation'] is True and v['zeroMatchSequentialSkip'] is True and v['retainedTombstoneUndoCount'] is True for v in r['views'])
assert {k:r['source'][k] for k in h}==h and r['studio']==origin['studio']
assert (E/'source-preflight.json').read_bytes()==(E/'source-postflight.json').read_bytes()
native={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'native').iterdir())}
browser={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'raw').iterdir())}
assert len(native)==30 and len(browser)==150
actualOld={n:(native|browser).get(n) for n in o['native30']|o['browser66']}
expectedOld=o['native30']|o['browser66'];differences={n:{'old':v,'current':actualOld[n]} for n,v in expectedOld.items() if actualOld[n]!=v}
comparison={'schema':'tria-r84-old-current-comparison-v1','prior':o['oldProvider'],'priorIndependent':o['independentReceipt'],'oldRawExpected':96,'allOldRawExact':not differences,'actualOldRaw':actualOld,'differences':differences,'newNativeRaw':len(native),'newBrowserRaw':len(browser),'currentGuard':pair((E/'receipt.json').read_bytes())}
(E/'old-comparison.json').write_text(json.dumps(comparison,sort_keys=True,indent=2)+'\n')
assert len(expectedOld)==96 and not differences,differences
assert origin['all37Pages']=={n:pair((P/n).read_bytes()) for n in origin['all37Pages']}
j={'schema':'tria-r84-studio-corrected-joined-v1','allExact':True,'newStudioBuild':True,'nativeReferenceOnly':True,'nativeExit':0,'browserExit':0,'guardExit':0,'pagesBuildExit':0,'rawFiles':180,'oldRaw96Exact':True,'actualDesiredLanes':2,'actualFocusOnlyJumps':12,'noJs':2,'host':h,'studio':r['studio'],'receipt':pair((E/'receipt.json').read_bytes()),'oldComparison':pair((E/'old-comparison.json').read_bytes())}
(E/'corrected-joined.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n')
assert sum(p.is_file() for p in E.rglob('*'))==208
print(json.dumps(j,sort_keys=True))
PY
