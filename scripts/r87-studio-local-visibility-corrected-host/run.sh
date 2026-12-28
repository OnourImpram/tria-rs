#!/usr/bin/env bash
set -euo pipefail
ROOT="$(pwd -P)"
E="$RUNNER_TEMP/r87-studio-local-visibility-corrected"
P="$RUNNER_TEMP/r87-studio-local-visibility-pages"
B="$E/studio-pages.build.json"
C="$ROOT/scripts/r87-studio-local-visibility-corrected-host/old-controls.json"
G="$ROOT/scripts/r87-studio-local-visibility/verify-visibility.py"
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
test "$(git rev-parse HEAD^)" = b47e94abbf371909fa4b31fbca0af4d77284ee20
test "$(git rev-parse HEAD^^{tree})" = e139be0191c3f5f675a4f04228cb0d5d604c436a
test "$(git rev-parse HEAD~2)" = 5cdc3cf1ace39147ec1f59d4e9f1fa9665a170c6
test "$(git rev-parse HEAD~2^{tree})" = 9b163aee1fb1d7e9a5399af7c0ddde6c9c80f68f
test "$(git rev-parse HEAD~3)" = 29de6b10a490806515af308d08c1f45a199c6707
test "$(git rev-parse HEAD~3^{tree})" = b8ec40f58e573b6f1b6355322b6727271290923e
test "$(git rev-parse HEAD~4)" = 92d12cbbfe4c77533b3a1467ae7dcac908418f69
test "$(git rev-parse HEAD~4^{tree})" = 713be7e1139f384a3cbd9c2cfbd5a901301d721b
test -z "$(git status --porcelain --untracked-files=no)"
echo '4f9d0a83129d30fc03a48cf3f247a835f5d6b5b79bdccffc2c1b76f041b67f40  scripts/r87-studio-local-visibility-corrected-host/old-controls.json' | sha256sum -c -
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
N='b47e94abbf371909fa4b31fbca0af4d77284ee20';assert g('rev-parse','HEAD^').decode().strip()==N
names=set(g('ls-files','-z').decode().rstrip('\0').split('\0'));inputs=input_snapshot(R,names,'studio')
assert len(inputs['files'])==272 and inputs['sha256']=='2bd0b636a97f31fd1e608c6a61bd6bd7004c20ac25fd576e1a5cfd061c5d4b72'
for n,h in inputs['files'].items():
 p=R/n;assert p.is_file() and not p.is_symlink() and p.resolve()==p
 assert H(p.read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
pins={
 'apps/studio/src/lib.rs':'35d7bf1744996361689d609fae1845fda3f5802293aaa2286f522b0a63331bec',
 'apps/studio/src/browser.rs':'a09b768741c9d3641b7d61b043ce1c9b5da292de0718a838a0769eb7346bd9d6',
 'apps/studio/index.html':'b3102be9d1c05cd0d4934d4eff53ff062a850bd58414d7ee0da2b040d680d469',
 'apps/studio/src/r87_local_visibility_tests.rs':'a2aefaaaf406968a36d08318a875cfb432b58b5d0edce482a503d5aaec909821',
 'scripts/r87-studio-local-visibility/visibility-browser.cjs':'56ca6c7018c9c85af3164a21fcceaceb431569658b90ab50edf3c3980c9cd4c2',
 'scripts/r87-studio-local-visibility/verify-visibility.py':'4d7b5e313720e43a709da888b6539f81ae03e5e8cced7df2064970281b0aff74'
}
for n,h in pins.items():assert H((R/n).read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
# The genuine browser observer and strict guard retain their exact frozen
# canonical old bytes. Native formatting only is separately admitted by root.
for n in ('scripts/r87-studio-local-visibility/visibility-browser.cjs','scripts/r87-studio-local-visibility/verify-visibility.py'):
 assert (R/n).read_bytes()==g('show','29de6b10a490806515af308d08c1f45a199c6707:'+n),n
old=json.loads((E/'old-controls.json').read_bytes());assert old['schema']=='tria-r87-studio-old-controls-v1' and len(old['all192OldOriginalMembers'])==192 and len(old['all172OldRaw'])==172
prior=old['actualOld'];assert prior['independentActualReceipt']=={'bytes':45879,'sha256':'f199d5b7c64143d1c67aec5686a95965e6c59392b9af4d5880ae716deccee20d'}
assert prior['original']=={'bytes':2697288,'sha256':'05f13f9e9c8dc43b6f7426e3a00842737df43edcdf7b8fa6e03a717e62f944ad'} and prior['decodedCompleteLog']=={'bytes':168644,'sha256':'7b4f7d1d4abff309fea4e110e0c7b0b2d916a7df9197603163611fd61ba70f4c'}
assert prior['run']==52329903512 and prior['job']==161845984752 and prior['artifact']==18064367932 and prior['terminal']=='success' and prior['actualTerminalSuccess'] and prior['hardJoinManifestCount']==191
assert (prior['oldObserverExit'],prior['nativeExit'],prior['guardExit'])==(1,0,0) and prior['guardReceipt']=={'bytes':3956,'sha256':'25146dc3b5beb14dc03b8179ad496be56a3a572d230e9fba120ad1c0b762c57c'}
assert old['canonical']['commit']=='29de6b10a490806515af308d08c1f45a199c6707' and old['canonical']['tree']=='b8ec40f58e573b6f1b6355322b6727271290923e' and old['canonical']['parent']=='92d12cbbfe4c77533b3a1467ae7dcac908418f69' and old['canonical']['studioInputCount']==271
assert old['oldSource']['commit']=='758ad1982d4414b66e5e156eab6db813b94ee16b' and old['oldSource']['tree']=='0368508b17db6e0537765396910b6ae8c8bab54b'
assert old['oldGuard']['classification']=='observed_tombstone_only_without_selected_local_visibility' and old['oldGuard']['allExact'] and old['oldGuard']['native']['files']==92 and old['oldGuard']['browserEvidenceFiles']==80
assert {k:v for k,v in old['all192OldOriginalMembers'].items() if k.startswith(('native/','raw/'))}==old['all172OldRaw']
same=set(old['all172OldRaw']);new=set(old['expected230NewOnlyDesiredRawNames']);assert len(same)==172 and len(new)==230 and not same&new and set(old['expected402DesiredRawNames'])==same|new and len(same|new)==402
assert sum(n.startswith('native/') for n in same)==92 and sum(n.startswith('raw/desktop-') for n in same)==sum(n.startswith('raw/mobile-') for n in same)==40 and all(n.startswith('raw/') for n in new)
receipt={'host':host,'normalized':{'commit':N,'tree':'e139be0191c3f5f675a4f04228cb0d5d604c436a'},'preformat':{'commit':'5cdc3cf1ace39147ec1f59d4e9f1fa9665a170c6','tree':'9b163aee1fb1d7e9a5399af7c0ddde6c9c80f68f'},'canonical':{'commit':'29de6b10a490806515af308d08c1f45a199c6707','tree':'b8ec40f58e573b6f1b6355322b6727271290923e'},'accepted':{'commit':'92d12cbbfe4c77533b3a1467ae7dcac908418f69','tree':'713be7e1139f384a3cbd9c2cfbd5a901301d721b'},'studioInputs':inputs,'frozenAndProductPins':pins,'oldControls':pair((E/'old-controls.json').read_bytes())}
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
o={'schema':'tria-r87-studio-build-origin-v1','mode':'fresh_for_observation','source':{k:host[k] for k in ('commit','tree')},'studio':built,'compileOrigin':{k:host[k] for k in ('runId','attempt','job')},'freshBuildExit':0,'all37Pages':{n:pair((P/n).read_bytes()) for n in sorted(set(static)|{'.nojekyll','studio/index.html'})}}
(E/'origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
print(json.dumps(o,sort_keys=True))
PY
node --check scripts/r87-studio-local-visibility/visibility-browser.cjs
python3 -B "$G" --self-test > "$E/pure.log"
cat "$E/pure.log"
set +e
TRIA_R87_VISIBILITY_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r87_local_visibility_tests::r87_native_existing_visibility_and_history_reference -- --exact --nocapture --test-threads=1 > "$E/native.stdout" 2> "$E/native.stderr"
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
rows=('before','hidden','hidden-peer','renamed','shown','undo-show','undo-name','undo-hide','redo-hide','redo-name','redo-show','root-before','all-hidden','root-restored','nested-parent-hidden','nested-child-hidden','nested-parent-shown','nested-restored')
names={f'{k}.{x}' for k in rows for x in ('rgba','json','tree.json','meta.json','glb') if k!='all-hidden' or x!='glb'}|{'oracle.json','r87-local-visibility.glb','r87-local-visibility-animated.glb'}
assert len(names)==92 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
files={n:pair((r/n).read_bytes()) for n in sorted(names)}
assert files['r87-local-visibility.glb']=={'bytes':1592,'sha256':'95c4f65e9a4fb9696d4af4ca3c2965f22ebc51e2c95db3ee6e687fb31487ba58'}
assert files['r87-local-visibility-animated.glb']=={'bytes':2036,'sha256':'a96756cb4edc10c96f207b5f93c6750e8e99b7ec1071b48db34df22ea45b7ae8'}
ls=(E/'native.stdout').read_text().splitlines()
assert [x.split('R87_VISIBILITY_NATIVE ',1)[1] for x in ls if 'R87_VISIBILITY_NATIVE ' in x]==list(rows)
assert [x.split('R87_VISIBILITY_CONTROL ',1)[1].encode() for x in ls if 'R87_VISIBILITY_CONTROL ' in x]==[(r/'oracle.json').read_bytes()]
assert any('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)
o={'schema':'tria-r87-native-visibility-origin-v1','mode':'fresh_for_observation','source':{k:h[k] for k in ('commit','tree')},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':h['commit'],'tree':h['tree'],**{k:h[k] for k in ('runId','attempt','job')}}}
(E/'native-origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
PY
set +e
node scripts/r87-studio-local-visibility/visibility-browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw" > "$E/actual.json" 2> "$E/actual.stderr"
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
assert r['classification']=='observed_non_destructive_reversible_local_visibility' and r['allExact'] and r['actualTargetLanes']==2 and r['browserEvidenceFiles']==310 and r['noJs']==2
n=r['native'];assert n=={'files':92,'completeCpuRgba':18,'completeGlb':17,'nativeReferenceOnly':True,'exactBindingsAndResourceCounts':True,'oneCommandPerToggle':True,'laterRenameRetained':True,'allHiddenRestored':True,'inheritedOwnVisibilityIndependent':True,'legacyDeleteControls':True}
assert [v['view'] for v in r['views']]==['desktop','mobile'] and [v['rawFiles'] for v in r['views']]==[155,155]
assert all(v['actualTarget'] is True and v['retainedLegacyTombstoneRenameUndo'] and v['nativeIdsStable'] and v['allHiddenRestore'] and v['inheritedOwnVisibility'] and v['actualTypedDenials']==13 and v['trustedPointerGuard'] and v['laterNamePreserved'] and v['downloads']==4 for v in r['views'])
assert {k:r['source'][k] for k in h}==h and r['studio']==origin['studio']
assert (E/'source-preflight.json').read_bytes()==(E/'source-postflight.json').read_bytes()
native={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'native').iterdir())}
browser={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'raw').iterdir())}
assert len(native)==92 and len(browser)==310 and all(p.is_file() and not p.is_symlink() for d in ('native','raw') for p in (E/d).iterdir())
current=native|browser;old=o['all172OldRaw'];new=set(o['expected230NewOnlyDesiredRawNames'])
assert len(current)==402 and len(old)==172 and len(new)==230 and set(old)<=set(current) and set(current)-set(old)==new and set(current)==set(o['expected402DesiredRawNames'])
assert all(n.startswith('raw/') for n in new) and sum(n.startswith('native/') for n in old)==92 and sum(n.startswith('raw/desktop-') for n in old)==sum(n.startswith('raw/mobile-') for n in old)==40
differences={k:{'priorActual':v,'currentActual':current[k]} for k,v in old.items() if current[k]!=v}
comparison={'schema':'tria-r87-old-current-comparison-v1','prior':o['actualOld'],'oldAll172SamePathLiteral':not differences,'oldNative92Exact':not any(k.startswith('native/') for k in differences),'oldBrowser80Exact':not any(k.startswith('raw/') for k in differences),'allCurrent402Raw':current,'newOnly230Names':sorted(new),'newOnly230ActualRaw':{k:current[k] for k in sorted(new)},'differences':differences,'nativeRaw':len(native),'browserRaw':len(browser),'currentGuard':pair((E/'receipt.json').read_bytes())}
(E/'old-comparison.json').write_text(json.dumps(comparison,sort_keys=True,indent=2)+'\n')
assert not differences,differences
assert origin['all37Pages']=={n:pair((P/n).read_bytes()) for n in origin['all37Pages']}
j={'schema':'tria-r87-studio-corrected-joined-v1','allExact':True,'newStudioBuild':True,'nativeReferenceOnly':True,'nativeExit':0,'browserExit':0,'guardExit':0,'pagesBuildExit':0,'rawFiles':402,'oldAll172SamePathLiteral':True,'oldNative92Exact':True,'oldBrowser80Exact':True,'newOnly230ExactInventory':True,'actualDesiredLanes':2,'actualStableNativeIds':True,'actualAllHiddenRestore':True,'actualInheritedOwnVisibility':True,'actualTypedDenialsEach':13,'actualTrustedPointerGuard':True,'actualLaterNamePreserved':True,'actualRetainedLegacyTombstoneRenameUndo':True,'downloadsEach':4,'noJs':2,'host':h,'studio':r['studio'],'receipt':pair((E/'receipt.json').read_bytes()),'oldComparison':pair((E/'old-comparison.json').read_bytes())}
(E/'corrected-joined.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n')
assert sum(p.is_file() for p in E.rglob('*'))==430
print(json.dumps(j,sort_keys=True))
PY
