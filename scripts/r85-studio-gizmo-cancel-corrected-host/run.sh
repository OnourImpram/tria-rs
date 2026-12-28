#!/usr/bin/env bash
set -euo pipefail
ROOT="$(pwd -P)"
E="$RUNNER_TEMP/r85-studio-gizmo-cancel-corrected"
P="$RUNNER_TEMP/r85-studio-gizmo-cancel-pages"
B="$E/studio-pages.build.json"
C="$ROOT/scripts/r85-studio-gizmo-cancel-corrected-host/old-controls.json"
G="$ROOT/scripts/r85-studio-gizmo-cancel/verify-cancel.py"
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
test "$(git rev-parse HEAD^)" = 80863cc3e589a73a95315fab0b5e708a4095ed23
test "$(git rev-parse HEAD^^{tree})" = a7bc42b0de77e129a7faee25ae201b96f87d50ab
test "$(git rev-parse HEAD~2)" = e9b6f91d554ab22b00fb6ad5c50f388f8f7a118c
test "$(git rev-parse HEAD~2^{tree})" = e707d4afac9db2af8e5086febde669b8e310994c
test "$(git rev-parse HEAD~3)" = e00dd0023de51a1d83e3312cd6192a28834837be
test "$(git rev-parse HEAD~3^{tree})" = 417aad37655f39eddec0a234da9860e6936208c7
test "$(git rev-parse HEAD~4)" = 457442ffcc8a72b912d4af3f8e7e06dae65bce15
test "$(git rev-parse HEAD~4^{tree})" = 1655d5948d62fb8326de259f311009637efb0588
test -z "$(git status --porcelain --untracked-files=no)"
echo '5f574a177002fa8cb10926835cc7b4bb77a48311e614662d4edbce4567846d24  scripts/r85-studio-gizmo-cancel-corrected-host/old-controls.json' | sha256sum -c -
cp "$C" "$E/old-controls.json"
rustc -vV > "$E/rustc.txt"
cargo --version > "$E/cargo.txt"
node --version > "$E/node.txt"
npm --version > "$E/npm.txt"
wasm-bindgen --version > "$E/wasm-bindgen.txt"
grep -Fx 'release: 1.101.0' "$E/rustc.txt"
grep -Fx 'v24.22.3' "$E/node.txt"
grep -Fx '11.19.1' "$E/npm.txt"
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
N='80863cc3e589a73a95315fab0b5e708a4095ed23';assert g('rev-parse','HEAD^').decode().strip()==N
names=set(g('ls-files','-z').decode().rstrip('\0').split('\0'));inputs=input_snapshot(R,names,'studio')
assert len(inputs['files'])==265 and inputs['sha256']=='de0fe46a1085d9e47754c067cd0a19faf84fb6234ceeb0381b0d7520b7ec1462'
for n,h in inputs['files'].items():
 p=R/n;assert p.is_file() and not p.is_symlink() and p.resolve()==p
 assert H(p.read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
pins={
 'apps/studio/src/lib.rs':'62e203d6c012b39cd0f75652c5c1be2ac65419b7440100bf394b799e031866b0',
 'apps/studio/src/browser.rs':'ef88363e5f1d691fd6cd830ad4953dae9fda550f6c0d17198a01dbba2923ab15',
 'apps/studio/index.html':'6b47bacfb6c4a8199938d7a695e0769e80ed85c3f05df4d605d017f2c2195bd3',
 'apps/studio/src/r85_gizmo_cancel_tests.rs':'48b66293f2083eea0984d621efa748e71b4030161c5cc4559a6e5369f4940f0a',
 'scripts/r85-studio-gizmo-cancel/cancel-browser.cjs':'62d4d45789adf67e21fa7dd08138b1ab59ea48942414d7b71ce2a495e3d2c9b9',
 'scripts/r85-studio-gizmo-cancel/verify-cancel.py':'415e2e3f067ceef4796850f062bd1efb4bfbfac1fb3306f570a1bba6b88cd4c2',
 'docs/STUDIO_GIZMO_POINTER_CANCEL.md':'2812e986f8ce0f8d3de562ef14b744efe8f9e4668fd6ebee1dd9adf26fe7f4a4'
}
for n,h in pins.items():assert H((R/n).read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
# The genuine browser observer and strict guard retain their exact frozen
# canonical old bytes. Native formatting only is separately admitted by root.
for n in ('scripts/r85-studio-gizmo-cancel/cancel-browser.cjs','scripts/r85-studio-gizmo-cancel/verify-cancel.py'):
 assert (R/n).read_bytes()==g('show','e00dd0023de51a1d83e3312cd6192a28834837be:'+n),n
old=json.loads((E/'old-controls.json').read_bytes());assert old['schema']=='tria-r85-studio-old-controls-v1' and len(old['all247OldRaw'])==247 and len(old['samePath180'])==180 and len(old['desiredCrossRole59'])==59 and len(old['desiredActualVisible8'])==8
assert old['actualOld']['independentActualReceipt']=={'bytes':64056,'sha256':'ddd179da4158205f381b36913059b0b0c64093ccc3c816cc27dc8672fe159aea'}
assert old['currentCanonicalV2']=={'commit':'e00dd0023de51a1d83e3312cd6192a28834837be','tree':'417aad37655f39eddec0a234da9860e6936208c7'} and old['actualOld']['original']=={'bytes':859826,'sha256':'811b17ce85f0347f3fb54d16e8e8263c6de917062369adfe1140babd67149404'}
receipt={'host':host,'normalized':{'commit':N,'tree':'a7bc42b0de77e129a7faee25ae201b96f87d50ab'},'preformat':{'commit':'e9b6f91d554ab22b00fb6ad5c50f388f8f7a118c','tree':'e707d4afac9db2af8e5086febde669b8e310994c'},'canonical':{'commit':'e00dd0023de51a1d83e3312cd6192a28834837be','tree':'417aad37655f39eddec0a234da9860e6936208c7'},'accepted':{'commit':'457442ffcc8a72b912d4af3f8e7e06dae65bce15','tree':'1655d5948d62fb8326de259f311009637efb0588'},'studioInputs':inputs,'frozenAndProductPins':pins,'oldControls':pair((E/'old-controls.json').read_bytes())}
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
o={'schema':'tria-r85-studio-build-origin-v1','mode':'fresh_for_observation','source':{k:host[k] for k in ('commit','tree')},'studio':built,'compileOrigin':{k:host[k] for k in ('runId','attempt','job')},'freshBuildExit':0,'all37Pages':{n:pair((P/n).read_bytes()) for n in sorted(set(static)|{'.nojekyll','studio/index.html'})}}
(E/'origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
print(json.dumps(o,sort_keys=True))
PY
node --check scripts/r85-studio-gizmo-cancel/cancel-browser.cjs
python3 -B "$G" --self-test > "$E/pure.log"
cat "$E/pure.log"
set +e
TRIA_R85_GIZMO_CANCEL_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r85_gizmo_cancel_tests::r85_native_existing_gizmo_cancel_and_history_reference -- --exact --nocapture --test-threads=1 > "$E/native.stdout" 2> "$E/native.stderr"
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
rows=('before','history-edited','prior','in-progress','canceled','normal-in-progress','normal-committed','normal-undo','normal-redo')
names={f'{k}.{x}' for k in rows for x in ('rgba','json','glb','tree.json')}|{'oracle.json','r85-gizmo-cancel.glb'}
assert len(names)==38 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
files={n:pair((r/n).read_bytes()) for n in sorted(names)}
assert files['r85-gizmo-cancel.glb']=={'bytes':1392,'sha256':'826526bea081fbae7cd169a3482e39a9cc4a96c1d93cb72c60d0aede24c42f0b'}
ls=(E/'native.stdout').read_text().splitlines()
assert [x.split('R85_CANCEL_NATIVE ',1)[1] for x in ls if 'R85_CANCEL_NATIVE ' in x]==list(rows)
assert [x.split('R85_CANCEL_CONTROL ',1)[1].encode() for x in ls if 'R85_CANCEL_CONTROL ' in x]==[(r/'oracle.json').read_bytes()]
assert any('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)
o={'schema':'tria-r85-native-gizmo-cancel-origin-v1','mode':'fresh_for_observation','source':{k:h[k] for k in ('commit','tree')},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':h['commit'],'tree':h['tree'],**{k:h[k] for k in ('runId','attempt','job')}}}
(E/'native-origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
PY
set +e
node scripts/r85-studio-gizmo-cancel/cancel-browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw" > "$E/actual.json" 2> "$E/actual.stderr"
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
assert r['classification']=='observed_static_local_transactional_gizmo_cancel' and r['allExact'] and r['actualTargetLanes']==2 and r['browserEvidenceFiles']==209 and r['noJs']==2
n=r['native'];assert n['files']==38 and n['completeCpuRgba']==9 and n['completeNativeTreeJson']==9 and n['nativeReferenceOnly'] and n['exactCancelPreservesRedo'] and n['normalCommitOneHistory'] and n['underlyingCpuFramesExcludeOverlay']
assert [v['view'] for v in r['views']]==['desktop','mobile'] and [v['rawFiles'] for v in r['views']]==[103,106]
assert all(v['actualTarget'] is True and v['retainedNormalSingleHistory'] is True and v['actualTrustedInterrupts']==2 and v['redoBranchPreservedOnCancel'] is True and v['actualOwnerIsolation']==(v['view']=='mobile') for v in r['views'])
assert {k:r['source'][k] for k in h}==h and r['studio']==origin['studio']
assert (E/'source-preflight.json').read_bytes()==(E/'source-postflight.json').read_bytes()
native={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'native').iterdir())}
browser={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'raw').iterdir())}
assert len(native)==38 and len(browser)==209 and all(p.is_file() and not p.is_symlink() for d in ('native','raw') for p in (E/d).iterdir())
current=native|browser
literal=o['samePath180'];anchored=o['desiredCrossRole59'];visible={x['path']:x for x in o['desiredActualVisible8']}
assert not (set(literal)&set(anchored) or set(literal)&set(visible) or set(anchored)&set(visible))
assert set(current)==set(o['all247OldRaw'])==set(literal)|set(anchored)|set(visible)
assert (len(literal),len(anchored),len(visible))==(180,59,8)
assert sum(n.startswith('native/') for n in literal)==38 and sum(n.startswith('raw/') for n in literal)==142
for k,v in literal.items():assert k==v['oldPath']
for k,v in anchored.items():assert k!=v['oldPath'] and k.startswith('raw/')
want={k:{'bytes':v['bytes'],'sha256':v['sha256']} for k,v in (literal|anchored).items()}
for k,v in (literal|anchored).items():assert want[k]==o['all247OldRaw'][v['oldPath']]
differences={k:{'oldReferencePath':(literal|anchored)[k]['oldPath'],'expected':v,'current':current[k]} for k,v in want.items() if current[k]!=v}
comparison={'schema':'tria-r85-old-current-comparison-v1','prior':o['actualOld'],'oldSamePath180Exact':not (set(differences)&set(literal)),'oldCrossRole59Exact':not (set(differences)&set(anchored)),'samePathCount':len(literal),'crossRoleCount':len(anchored),'currentDesiredVisible8':{n:{'actual':current[n],'priorSameName':o['all247OldRaw'][n]} for n in visible},'allCurrent247Raw':current,'differences':differences,'nativeRaw':len(native),'browserRaw':len(browser),'currentGuard':pair((E/'receipt.json').read_bytes())}
(E/'old-comparison.json').write_text(json.dumps(comparison,sort_keys=True,indent=2)+'\n')
assert not differences,differences
assert origin['all37Pages']=={n:pair((P/n).read_bytes()) for n in origin['all37Pages']}
j={'schema':'tria-r85-studio-corrected-joined-v1','allExact':True,'newStudioBuild':True,'nativeReferenceOnly':True,'nativeExit':0,'browserExit':0,'guardExit':0,'pagesBuildExit':0,'rawFiles':247,'oldSamePath180Exact':True,'oldCrossRole59Exact':True,'actualVisibleOverlay8Guarded':True,'actualDesiredLanes':2,'actualTrustedInterrupts':4,'actualOwnerIsolationMobile':True,'retainedNormalTwo':True,'noJs':2,'host':h,'studio':r['studio'],'receipt':pair((E/'receipt.json').read_bytes()),'oldComparison':pair((E/'old-comparison.json').read_bytes())}
(E/'corrected-joined.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n')
assert sum(p.is_file() for p in E.rglob('*'))==275
print(json.dumps(j,sort_keys=True))
PY
