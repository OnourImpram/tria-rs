#!/usr/bin/env bash
set -euo pipefail
ROOT="$(pwd -P)"
E="$RUNNER_TEMP/r86-studio-local-ibl-corrected"
P="$RUNNER_TEMP/r86-studio-local-ibl-pages"
B="$E/studio-pages.build.json"
C="$ROOT/scripts/r86-studio-local-ibl-corrected-host/old-controls.json"
G="$ROOT/scripts/r86-studio-local-ibl/verify-ibl.py"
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
test "$(git rev-parse HEAD^)" = bc802e78a9ed8dee4db80cac616c31d847eb4355
test "$(git rev-parse HEAD^^{tree})" = abecdbf5c032a81491cd16e432d6b3d6de65e1ce
test "$(git rev-parse HEAD~2)" = cd582de0d97fb8ed2efcf78179603b5876836671
test "$(git rev-parse HEAD~2^{tree})" = be21b23230b4f159e2d31ef2e67f74517d1a2f8d
test "$(git rev-parse HEAD~3)" = d8573f7b834a13e6554901a1245949b29e8a1321
test "$(git rev-parse HEAD~3^{tree})" = becb30780ec7e5c486c7fef65b3529b1d1ad405d
test "$(git rev-parse HEAD~4)" = 3f928c115d7b200ce60cceada805025ab216a18b
test "$(git rev-parse HEAD~4^{tree})" = e3b972e1166dc280f12ffde8afb1cb370a3fd9de
test -z "$(git status --porcelain --untracked-files=no)"
echo '00d588a6141e1f5ea72190db8ad34d9dfeae2343a52fc22a1fad6ecbba64c518  scripts/r86-studio-local-ibl-corrected-host/old-controls.json' | sha256sum -c -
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
N='bc802e78a9ed8dee4db80cac616c31d847eb4355';assert g('rev-parse','HEAD^').decode().strip()==N
names=set(g('ls-files','-z').decode().rstrip('\0').split('\0'));inputs=input_snapshot(R,names,'studio')
assert len(inputs['files'])==269 and inputs['sha256']=='91981bc1ac96ad0caba177a0377976d02c901c1f7989b0544ecfd40fbc7b438c'
for n,h in inputs['files'].items():
 p=R/n;assert p.is_file() and not p.is_symlink() and p.resolve()==p
 assert H(p.read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
pins={
 'apps/studio/src/lib.rs':'d2755f30bba1d0aed0eadb891f41618e202dd79c2f4ecc796437074fb8d63d36',
 'apps/studio/src/browser.rs':'7ff1c0c52a2414df644168b9ca92d81b0feeaa8bca530ef262cbea9b895df498',
 'apps/studio/index.html':'a6f3e8ff558ac4b256fba7d338339f21d7a0d188dd3b8c381111380e23486c97',
 'apps/studio/src/r86_local_ibl_tests.rs':'083ef9abe4267d6c55bd3a5b61811578ac7b630b50b56ee2503a976b57156e81',
 'scripts/r86-studio-local-ibl/ibl-browser.cjs':'26d2c30cc0f5e442745beede9b93817b699b22064ea023414d9a9c2db4753687',
 'scripts/r86-studio-local-ibl/verify-ibl.py':'df0b358d97ee47b9e5d9013dcda3166516ccad596907655fe54391027639b21a'
}
for n,h in pins.items():assert H((R/n).read_bytes())==H(g('show','HEAD:'+n))==H(g('show',N+':'+n))==h,n
# The genuine browser observer and strict guard retain their exact frozen
# canonical old bytes. Native formatting only is separately admitted by root.
for n in ('scripts/r86-studio-local-ibl/ibl-browser.cjs','scripts/r86-studio-local-ibl/verify-ibl.py'):
 assert (R/n).read_bytes()==g('show','d8573f7b834a13e6554901a1245949b29e8a1321:'+n),n
old=json.loads((E/'old-controls.json').read_bytes());assert old['schema']=='tria-r86-studio-old-controls-v2' and len(old['all170OldOriginalMembers'])==170 and len(old['all150OldRaw'])==150
assert (len(old['samePath138']),len(old['desiredCrossRole24']),len(old['intentionalSamePath8']),len(old['oldOnly4']),len(old['newOnly16']),len(old['expected162DesiredRaw']))==(138,24,8,4,16,162)
assert {k:v for k,v in old['all170OldOriginalMembers'].items() if k.startswith(('native/','raw/'))}==old['all150OldRaw']
assert old['actualOld']['independentActualReceipt']=={'bytes':45481,'sha256':'6d75eb49941f18204461e52d15a8a4ab839ee701d311b12fb76d2f999b591d36'}
assert old['currentCanonicalV2']=={'commit':'d8573f7b834a13e6554901a1245949b29e8a1321','tree':'becb30780ec7e5c486c7fef65b3529b1d1ad405d'} and old['actualOld']['original']=={'bytes':1301783,'sha256':'c6aaaeb3c62e762721afa83db3e29a8667a6b1e9ecb9610c07fd0fd914384522'}
assert old['actualOld']['run']==52297946922 and old['actualOld']['job']==161737340983 and old['actualOld']['artifact']==18051247815 and old['actualOld']['actualTerminalSuccess'] is True
assert old['previousV1Failure']['terminal']=='failure' and old['previousV1Failure']['oldProofAdmitted'] is False and old['previousV1Failure']['nativeExit']==101 and old['previousV1Failure']['partialIndependentReceipt']=={'bytes':14652,'sha256':'6daecb409d8f81e0c263c57eb6212953a96cb7e36d026193b97791cdca8ea17b'}
receipt={'host':host,'normalized':{'commit':N,'tree':'abecdbf5c032a81491cd16e432d6b3d6de65e1ce'},'preformat':{'commit':'cd582de0d97fb8ed2efcf78179603b5876836671','tree':'be21b23230b4f159e2d31ef2e67f74517d1a2f8d'},'canonical':{'commit':'d8573f7b834a13e6554901a1245949b29e8a1321','tree':'becb30780ec7e5c486c7fef65b3529b1d1ad405d'},'accepted':{'commit':'3f928c115d7b200ce60cceada805025ab216a18b','tree':'e3b972e1166dc280f12ffde8afb1cb370a3fd9de'},'studioInputs':inputs,'frozenAndProductPins':pins,'oldControls':pair((E/'old-controls.json').read_bytes())}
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
o={'schema':'tria-r86-studio-build-origin-v1','mode':'fresh_for_observation','source':{k:host[k] for k in ('commit','tree')},'studio':built,'compileOrigin':{k:host[k] for k in ('runId','attempt','job')},'freshBuildExit':0,'all37Pages':{n:pair((P/n).read_bytes()) for n in sorted(set(static)|{'.nojekyll','studio/index.html'})}}
(E/'origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
print(json.dumps(o,sort_keys=True))
PY
node --check scripts/r86-studio-local-ibl/ibl-browser.cjs
python3 -B "$G" --self-test > "$E/pure.log"
cat "$E/pure.log"
set +e
TRIA_R86_IBL_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r86_local_ibl_tests::r86_native_adoption_and_manual_restoration_reference -- --exact --nocapture --test-threads=1 > "$E/native.stdout" 2> "$E/native.stderr"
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
rows=('before','edited','prior','hdr-a','a-low','hdr-b-low','b-target','invalid','reference-restored','reference-redo','reference-undo')
names={f'{k}.{x}' for k in rows for x in ('rgba','json','glb','tree.json','env.json')}|{'oracle.json','r86-local-ibl.glb','r86-local-a.hdr','r86-local-b.hdr','r86-local-bad.hdr'}
assert len(names)==60 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
files={n:pair((r/n).read_bytes()) for n in sorted(names)}
assert files['r86-local-ibl.glb']=={'bytes':1416,'sha256':'31ca3dc060e6c6e0712931d8c5ba3f2e9e819941080104c07276f2b6f14a4e2a'}
assert files['r86-local-a.hdr']=={'bytes':77,'sha256':'2ba11f5ea38eb298ecd1aacc29071de88ec3061c3ab1c4e16c1b2d1c31ccd7af'}
assert files['r86-local-b.hdr']=={'bytes':77,'sha256':'ed109ce17734224b15048e2281ef9b8dc1abdd775fae7a436747d13f42ccecf0'}
assert files['r86-local-bad.hdr']=={'bytes':46,'sha256':'0ee4b37076e7886363d47c19d664f11bc1d93dc3c9d7339820d5aa4c3c2d5292'}
ls=(E/'native.stdout').read_text().splitlines()
assert [x.split('R86_IBL_NATIVE ',1)[1] for x in ls if 'R86_IBL_NATIVE ' in x]==list(rows)
assert [x.split('R86_IBL_CONTROL ',1)[1].encode() for x in ls if 'R86_IBL_CONTROL ' in x]==[(r/'oracle.json').read_bytes()]
assert any('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)
o={'schema':'tria-r86-native-local-ibl-origin-v1','mode':'fresh_for_observation','source':{k:h[k] for k in ('commit','tree')},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':h['commit'],'tree':h['tree'],**{k:h[k] for k in ('runId','attempt','job')}}}
(E/'native-origin.json').write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
PY
set +e
node scripts/r86-studio-local-ibl/ibl-browser.cjs "$ROOT" "$ROOT" "$P" "$B" "$E/origin.json" "$E/native" "$E/raw" > "$E/actual.json" 2> "$E/actual.stderr"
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
assert r['classification']=='observed_reversible_local_ibl_and_persistent_source_status' and r['allExact'] and r['actualTargetLanes']==2 and r['browserEvidenceFiles']==102 and r['noJs']==2
n=r['native'];assert n['files']==60 and n['completeCpuRgba']==11 and n['completeNativeEnvironmentJson']==11 and n['nativeReferenceOnly'] and n['manualTwoOptionRestoreExact'] and n['validTwoHdrs'] and n['invalidAtomic'] and n['preservedRedo']
assert [v['view'] for v in r['views']]==['desktop','mobile'] and [v['rawFiles'] for v in r['views']]==[51,51]
assert all(v['actualTarget'] is True and v['nativeOwnedSourceStatus'] is True and v['originalStateAndRedoPreserved'] is True and v['actualHdrLoads']==2 and v['actualMalformedDenials']==1 and v['noticeExpiryObserved'] is True and v['retainedDownloads']==6 for v in r['views'])
assert {k:r['source'][k] for k in h}==h and r['studio']==origin['studio']
assert (E/'source-preflight.json').read_bytes()==(E/'source-postflight.json').read_bytes()
native={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'native').iterdir())}
browser={p.relative_to(E).as_posix():pair(p.read_bytes()) for p in sorted((E/'raw').iterdir())}
assert len(native)==60 and len(browser)==102 and all(p.is_file() and not p.is_symlink() for d in ('native','raw') for p in (E/d).iterdir())
current=native|browser;old=o['all150OldRaw']
literal=o['samePath138'];cross=o['desiredCrossRole24'];intentional=set(o['intentionalSamePath8']);old_only=o['oldOnly4'];new_only=set(o['newOnly16'])
assert not set(literal)&set(cross) and set(current)==set(o['expected162DesiredRaw'])==set(literal)|set(cross)
assert (len(old),len(current),len(literal),len(cross),len(intentional),len(old_only),len(new_only))==(150,162,138,24,8,4,16)
assert set(old)-set(current)==set(old_only) and set(current)-set(old)==new_only==set(cross)-set(old)
assert set(old)&set(current)==set(literal)|intentional and intentional==set(cross)&set(old)
assert sum(n.startswith('native/') for n in literal)==60 and sum(n.startswith('raw/') for n in literal)==78
for k,v in literal.items():assert k==v['oldPath']
for k,v in cross.items():assert k!=v['oldPath'] and k.startswith('raw/')
want={k:{'bytes':v['bytes'],'sha256':v['sha256']} for k,v in (literal|cross).items()}
for k,v in (literal|cross).items():assert want[k]==old[v['oldPath']]
for k in intentional:assert old[k]!=want[k]
differences={k:{'oldReferencePath':(literal|cross)[k]['oldPath'],'expected':v,'current':current[k]} for k,v in want.items() if current[k]!=v}
old_only_differences={}
for k,v in old_only.items():
 ref={'bytes':v['bytes'],'sha256':v['sha256']};assert old[k]==ref and v['currentPath'] in literal and want[v['currentPath']]==ref
 if current[v['currentPath']]!=ref:old_only_differences[k]={'reference':ref,'currentPath':v['currentPath'],'actual':current[v['currentPath']]}
comparison={'schema':'tria-r86-old-v2-current-comparison-v1','prior':o['actualOld'],'previousV1Failure':o['previousV1Failure'],'oldSamePath138Exact':not (set(differences)&set(literal)),'oldCrossRole24Exact':not (set(differences)&set(cross)),'intentionalSamePath8Exact':not (set(differences)&intentional) and all(current[k]!=old[k] for k in intentional),'newOnly16Exact':not (set(differences)&new_only),'oldOnly4Exact':not old_only_differences,'samePathCount':len(literal),'crossRoleCount':len(cross),'intentionalSamePath8':{k:{'actualOldSameName':old[k],'oldRestorationReference':cross[k],'actualCurrent':current[k]} for k in sorted(intentional)},'newOnly16':{k:{'oldReference':cross[k],'actualCurrent':current[k]} for k in sorted(new_only)},'oldOnly4':{k:{'oldActual':old[k],'currentReference':old_only[k],'actualCurrent':current[old_only[k]['currentPath']]} for k in sorted(old_only)},'allCurrent162Raw':current,'differences':differences,'oldOnlyDifferences':old_only_differences,'nativeRaw':len(native),'browserRaw':len(browser),'currentGuard':pair((E/'receipt.json').read_bytes())}
(E/'old-comparison.json').write_text(json.dumps(comparison,sort_keys=True,indent=2)+'\n')
assert not differences and not old_only_differences,(differences,old_only_differences)
assert comparison['intentionalSamePath8Exact'] and comparison['newOnly16Exact'] and comparison['oldOnly4Exact']
assert origin['all37Pages']=={n:pair((P/n).read_bytes()) for n in origin['all37Pages']}
j={'schema':'tria-r86-studio-corrected-joined-v1','allExact':True,'newStudioBuild':True,'nativeReferenceOnly':True,'nativeExit':0,'browserExit':0,'guardExit':0,'pagesBuildExit':0,'rawFiles':162,'oldSamePath138Exact':True,'oldCrossRole24Exact':True,'intentionalSamePath8Exact':True,'newOnly16Exact':True,'oldOnly4Exact':True,'actualDesiredLanes':2,'actualNativeOwnedSourceStatus':True,'actualOriginalStateAndRedoPreserved':True,'actualTwoHdrsEach':True,'actualInvalidAtomicEach':True,'noJs':2,'host':h,'studio':r['studio'],'receipt':pair((E/'receipt.json').read_bytes()),'oldComparison':pair((E/'old-comparison.json').read_bytes())}
(E/'corrected-joined.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n')
assert sum(p.is_file() for p in E.rglob('*'))==190
print(json.dumps(j,sort_keys=True))
PY
