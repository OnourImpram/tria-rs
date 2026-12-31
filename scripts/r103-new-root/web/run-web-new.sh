#!/usr/bin/env bash
# One fresh shared R103 SDK + HDR Web producer, exact corrected direct-B lane.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 CARGO_TERM_COLOR=never NO_COLOR=1
ROOT="$(cd "${1:?exact isolated SDK/assets lane}" && pwd)"
OUT="${2:?new output directory}"
test ! -e "$OUT"
mkdir -p "$OUT/evidence" "$OUT/work/consumer" "$OUT/work/compiler"
OUT="$(cd "$OUT" && pwd)"
EV="$OUT/evidence"; WORK="$OUT/work"; CON="$WORK/consumer"; COMP="$WORK/compiler"; WEB="$ROOT/packages/tria-web"
BASE=ac966eebf065259d76d2672d8a2316fd93d3de56
BT=45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096
LT=29010ce0445478c425068b064a96ed9afe061faa
cd "$ROOT"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse "$BASE^{tree}")" = "$BT"
test "$(git rev-parse HEAD^{tree})" = "$LT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
capture(){
 local label="$1" cwd="$2" rc;shift 2
 printf '%q ' "$@" > "$EV/$label.command";printf '\n' >> "$EV/$label.command"
 set +e
 (cd "$cwd" && "$@") > "$EV/$label.stdout" 2> "$EV/$label.stderr"
 rc=$?
 set -e
 printf '%s\n' "$rc" > "$EV/$label.exit"
}
require_success(){ test "$(cat "$EV/$1.exit")" = 0 || { cat "$EV/$1.stdout" "$EV/$1.stderr";return 1; }; }
# Bind every exact current source byte, old generated baseline and current
# compiler input closure before a single actual build.
python3 -B - "$ROOT" "$EV" "$CON" "$COMP" <<'PY'
import hashlib,json,pathlib,runpy,shutil,subprocess,sys
r,ev,con,comp=map(pathlib.Path,sys.argv[1:]);S=lambda b:hashlib.sha256(b).hexdigest();G=lambda *a:subprocess.check_output(['git','-C',str(r),*a],text=True).strip()
expected={
 'crates/tria-assets/src/image_decoders.rs':('M','b12b7c101afd723ef64c989e7748735f771540d458e1a492dcb639e8aaef0bd5'),
 'crates/tria-assets/tests/r103_hdr_legacy_rle.rs':('A','489b0650a34163a1b8297b3699196f6fb41ea63947dd482901fa65fcb66d121e'),
 'crates/tria-wasm/src/textures.rs':('M','f2893793898f57cb151e9549d61e7c16beac075a9a2bde363569db20b5df172b'),
 'crates/tria-wasm/src/textures/r103_texture_read_region_tests.rs':('A','2f5012f2c14b0553c6dd33fa2b023275ad99a35b8d49c37999e310eb33c408d8'),
 'crates/tria-wasm/tests/r103_texture_read_region_legacy.rs':('A','2cf1d99326ab526ca81a2933c6e1a38e36d7f874e5effd0376545ce6af6ac5ab'),
 'packages/tria-web/README.md':('M','40b339bbb6341449a3ef416b46744f7429d0bc8e120bcbdffc02063522e74d9f'),
 'packages/tria-web/src/engine.ts':('M','09aa36ab06106c20af9de04d7109001cf9b86c235dcd5c453c964593e674c66e'),
 'packages/tria-web/src/types.ts':('M','d862d0697d357e8aaedc3bff5afe4a34626300932f15a640fe51a225a76ac5a7'),
 'packages/tria-web/test/r103-hdr-legacy-rle.test.mjs':('A','32b3962e5028a51ac103396d7b3fd165b1b849be1ff2059de7859c76fbf43b73'),
 'packages/tria-web/test/r103-texture-read-region.test.mjs':('A','e0e632bc08941c51e6c03b528d3cf32d64c1245c702e5dd0fc709bdfc9017297'),
 'packages/tria-web/test/r103-texture-read-region.types.ts':('A','20e30410d475bebc23f1ed3b508c593b589a154c6fe00203ebef02640f92428a'),
 'scripts/verify-r103-hdr-legacy-rle.py':('A','e0ac2e601b1e9fe6e6c99223b7017dee78384362d57136902a3815827b0672a2'),
 'scripts/verify-r103-texture-read-region.py':('A','a6a8413e27c51b1a8f2c4fbd2e945b4ed0b0a055f650341fe9271673171c4205'),
}
paths=G('diff','--name-status','HEAD^','HEAD').splitlines();assert paths==[v[0]+'\t'+p for p,v in sorted(expected.items())],paths
for p,(_,h) in expected.items():
 b=(r/p).read_bytes();assert S(b)==h,p;q=ev/'changed-source'/p;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
web=r/'packages/tria-web';sys.path.insert(0,str(r/'scripts'))
from artifact_inputs import input_snapshot,WEB_REBUILD_FILES
from package import project
inputs=input_snapshot(r,{n for n,_ in project(rebuilding_web=True)},'web')
assert len(inputs['files'])==450 and inputs['sha256']=='e4b5e476d23b3049134b1798f0e1eda64dd84965fea28acd1b3aa3e4550ba122'
old={n:S((r/n).read_bytes()) for n in sorted(WEB_REBUILD_FILES)};assert len(old)==13
assert old['packages/tria-web/wasm/tria_wasm_bg.wasm']=='a4af05f654e89d3526113f55ec57182f2e36f35029732a43972c29bd906b8121'
assert old['packages/tria-web/wasm/tria_wasm_gpu_bg.wasm']=='16c5ebb8739ae0e062f201d37a098d8c677dd1f9fc52d9e7126a118ee73417f6'
locks={'package.json':'ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840','package-lock.json':'c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037'}
for n,h in locks.items():
 p=web/n;assert S(p.read_bytes())==h;shutil.copyfile(p,comp/n)
l=json.loads((comp/'package-lock.json').read_bytes())['packages']['node_modules/typescript'];assert l['version']=='6.0.2' and l['integrity']=='sha512-bGdAIrZ0wiGDo5l8c++HWtbaNCWTS4UTv7RaTH/ThVIgjkveJt83m74bBHMJkuCbslY8ixgLBVZJIOiQlQTjfQ=='
(con/'package.json').write_text('{"name":"r103-new-consumer","private":true,"type":"module"}\n')
sdk=runpy.run_path(str(r/'scripts/verify-r103-texture-read-region.py'));assets=runpy.run_path(str(r/'scripts/verify-r103-hdr-legacy-rle.py'))
converted={}
for name,guard,kinds,types in [('r103-texture-read-region.test.mjs',sdk['installed'],6,False),('r103-texture-read-region.types.ts',sdk['installed'],2,True),('r103-hdr-legacy-rle.test.mjs',assets['installed_fixture'],4,False)]:
 orig=(web/'test'/name).read_bytes();out=guard(orig,types) if name.startswith('r103-texture') else guard(orig);(con/name).write_bytes(out);q=ev/'installed'/name;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(out);converted[name]=dict(sourceSHA256=S(orig),installedSHA256=S(out),literalReplacements=kinds,inverseExact=True)
p={'base':G('rev-parse','HEAD^'),'baseTree':G('rev-parse','HEAD^^{tree}'),'laneCommit':G('rev-parse','HEAD'),'laneTree':G('rev-parse','HEAD^{tree}'),'changedPaths':paths,'sourceHashes':expected,'compilerInputs':inputs,'previousGenerated':old,'compilerInputHashes':locks,'compilerLockedVersion':l['version'],'compilerIntegrity':l['integrity'],'converted':converted,
   'patches':{'sdkFrozen':'db0370816c5f87edccee1f96d8f1ca2c8f8012fbc7f674bdf3ef9feddb51a01c','sdkProduct':'ba15f26ad04e618cd00ca6f01debbfb1b36c57d3794792cf0edbfd115e49a639','assetsFrozen':'5cbe4d247e393793c1b8da4b0594036967d9b70e09e319d0eb8d68a1a07a0a7a','assetsProduct':'0e8abe2d754ce242ef8171766c9661771fec4697a7a23b3b895d49edc3e7ca68'},'oldProof':{'run':52951459175,'job':163941880858,'artifact':18324870888,'outerSHA256':'0c8a83e397a97bb8bb9345653b092401448285ca0f96f823a5928c892e99a4f7','sdkRawSHA256':'95a3cd484c06e073b3f70da51b9f625406e0f2d41b03a475f7642a7d00f9620c','assetsRawSHA256':'3f4805add2d14c29bb1014fad96e674785d7bab10839b84fc3646b7feb1388b7'}}
(ev/'provenance.json').write_text(json.dumps(p,sort_keys=True,indent=2)+'\n')
print('R103_NEW_WEB_PREFLIGHT tree',p['laneTree'],'inputs',len(inputs['files']),inputs['sha256'])
PY
rustc -Vv > "$EV/rustc.txt"; cargo -V > "$EV/cargo.txt"; wasm-bindgen --version > "$EV/wasm-bindgen.txt"
grep -q '^rustc 1\.101\.0 ' "$EV/rustc.txt";grep -q '^cargo 1\.101\.0 ' "$EV/cargo.txt"
test "$(cat "$EV/wasm-bindgen.txt")" = 'wasm-bindgen 0.2.105'
test "$(node --version)" = v24.24.0
# The only Web compilation; generates CPU/GPU together and binds actual bytes.
capture web-build "$ROOT" python3 -B scripts/web_sources.py --build
cat "$EV/web-build.stdout" "$EV/web-build.stderr"
require_success web-build
capture web-verify "$ROOT" python3 -B scripts/web_sources.py
cat "$EV/web-verify.stdout" "$EV/web-verify.stderr"
require_success web-verify
capture web-package-binding "$WEB" node check-wasm-binding.mjs
require_success web-package-binding
python3 -B - "$ROOT" "$EV" <<'PY'
import hashlib,json,pathlib,subprocess,sys
r,ev=map(pathlib.Path,sys.argv[1:]);S=lambda b:hashlib.sha256(b).hexdigest();G=lambda *a:subprocess.check_output(['git','-C',str(r),*a],text=True).strip()
sys.path.insert(0,str(r/'scripts'))
from artifact_inputs import WEB_REBUILD_FILES,WEB_OUTPUT_NAMES,WEB_REPORT,WEB_STAMP
from package import project
from web_sources import verify_current
p=json.loads((ev/'provenance.json').read_bytes());names={n for n,_ in project()}
b=verify_current(r,names,require_tracked=True);assert b['mode']=='fresh_build' and b['inputs']==p['compilerInputs'] and set(b['outputs'])==WEB_OUTPUT_NAMES and len(b['outputs'])==11
assert b['tools']['rustc'].startswith('rustc 1.101.0 ') and b['tools']['cargo'].startswith('cargo 1.101.0 ') and b['tools']['wasm-bindgen']=='wasm-bindgen 0.2.105'
files={n:S((r/n).read_bytes()) for n in sorted(WEB_REBUILD_FILES)};assert len(files)==13
for n,h in b['outputs'].items():assert files[n]==h
changed=set(G('diff','--name-only').splitlines());assert changed=={n for n,h in files.items() if p['previousGenerated'][n]!=h}
for name in ('tria_wasm','tria_wasm_gpu'):
 n=f'packages/tria-web/wasm/{name}_bg.wasm';assert files[n]!=p['previousGenerated'][n] and (r/n).read_bytes().startswith(b'\0asm')
 n=f'packages/tria-web/wasm/{name}.d.ts';assert (r/n).read_text().count('texture_pixel_region(')==1
 n=f'packages/tria-web/wasm/{name}.js';assert (r/n).read_text().count('texture_pixel_region(')>=1
assert {WEB_REPORT,WEB_STAMP}<=changed
for n,h in files.items():
 q=ev/'generated'/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((r/n).read_bytes())
(ev/'generated-inventory.json').write_text(json.dumps({'files':files,'changedPaths':sorted(changed),'binding':b},sort_keys=True,indent=2)+'\n')
print('R103_NEW_WEB_BOUND 450 inputs 11 outputs 13 generated files; dual new ABI')
PY
# One pinned compiler installation and exactly one actual TypeScript emit.
capture compiler-install "$COMP" npm ci --ignore-scripts --no-audit --no-fund --include=dev
require_success compiler-install
TSC="$COMP/node_modules/typescript/bin/tsc"
capture compiler-version "$COMP" node "$TSC" --version
require_success compiler-version
test "$(cat "$EV/compiler-version.stdout")" = 'Version 6.0.2';test ! -s "$EV/compiler-version.stderr"
test ! -e "$WEB/dist"
capture ts-emit "$WEB" node "$TSC" --project "$WEB/tsconfig.json" --pretty false
require_success ts-emit;test ! -s "$EV/ts-emit.stdout";test ! -s "$EV/ts-emit.stderr"
# One actual npm pack; lifecycle/prepack disabled so neither emit nor WASM build repeats.
capture npm-pack "$WEB" npm pack --ignore-scripts --json --pack-destination "$EV"
require_success npm-pack
TAR="$EV/tria-rs-web-1.0.0.tgz";test -f "$TAR"
python3 -B - "$ROOT" "$EV" "$COMP" <<'PY'
import hashlib,json,pathlib,subprocess,sys
r,ev,comp=map(pathlib.Path,sys.argv[1:]);S=lambda b:hashlib.sha256(b).hexdigest();G=lambda *a:subprocess.check_output(['git','-C',str(r),*a],text=True).strip()
web=r/'packages/tria-web';sys.path.insert(0,str(r/'scripts'))
from npm_package_inventory import expected_members,verify_tarball
manifest=json.loads((web/'package.json').read_bytes());tracked=[n.removeprefix('packages/tria-web/') for n in G('ls-files','packages/tria-web').splitlines()]
expected=expected_members(tracked,manifest);assert len(expected)==70
tar=ev/'tria-rs-web-1.0.0.tgz';report=verify_tarball(tar,web,expected);assert len(report['files'])==70
pack=json.loads((ev/'npm-pack.stdout').read_bytes());assert len(pack)==1 and pack[0]['filename']==tar.name and set(x['path'] for x in pack[0]['files'])==expected
emit={n:S((web/n).read_bytes()) for n in sorted(expected) if n.startswith('dist/')};actual={f.relative_to(web).as_posix() for f in (web/'dist').rglob('*') if f.is_file()};assert set(emit)==actual and len(emit)==30
for n,h in emit.items():
 q=ev/'emitted'/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((web/n).read_bytes())
report['emittedFiles']=emit;report['emittedDigest']=S(json.dumps(emit,sort_keys=True,separators=(',',':')).encode())
(ev/'package-report.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
cr=comp/'node_modules/typescript';assert json.loads((cr/'package.json').read_bytes())['version']=='6.0.2'
assert S((comp/'package-lock.json').read_bytes())=='c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037'
files=[]
for f in sorted(cr.rglob('*')):
 assert not f.is_symlink()
 if f.is_file():b=f.read_bytes();files.append(dict(path=f.relative_to(cr).as_posix(),bytes=len(b),sha256=S(b)))
assert len(files)==140
meta={'typescript':'6.0.2','node':subprocess.check_output(['node','--version'],text=True).strip(),'npm':subprocess.check_output(['npm','--version'],text=True).strip(),'files':files,'lockSHA256':S((comp/'package-lock.json').read_bytes())}
(ev/'compiler-provenance.json').write_text(json.dumps(meta,sort_keys=True,indent=2)+'\n')
print('R103_NEW_WEB_PACK exact70 members30 emitted',report['archiveSha256'],report['emittedDigest'])
PY
# Actual local tar install, not source aliases or unpacked files.
capture npm-install-canonical "$CON" npm install --offline --ignore-scripts --no-audit --no-fund --no-package-lock --no-save --omit=dev "$TAR"
require_success npm-install-canonical
python3 -B - "$EV" "$CON" <<'PY'
import hashlib,json,pathlib,sys
ev,con=map(pathlib.Path,sys.argv[1:]);root=con/'node_modules/@tria-rs/web';files=[]
for f in sorted(root.rglob('*')):
 assert not f.is_symlink()
 if f.is_file():b=f.read_bytes();files.append(dict(path=f.relative_to(root).as_posix(),bytes=len(b),sha256=hashlib.sha256(b).hexdigest()))
assert files==json.loads((ev/'package-report.json').read_bytes())['files'] and len(files)==70
(ev/'installed-canonical-members.json').write_text(json.dumps(files,sort_keys=True,indent=2)+'\n')
PY
SDK="$ROOT/scripts/verify-r103-texture-read-region.py";HDR="$ROOT/scripts/verify-r103-hdr-legacy-rle.py"
capture sdk-source "$ROOT" node --test --test-reporter=tap "$WEB/test/r103-texture-read-region.test.mjs"
capture sdk-installed "$CON" node --test --test-reporter=tap "$CON/r103-texture-read-region.test.mjs"
capture assets-source "$ROOT" node --test --test-reporter=tap "$WEB/test/r103-hdr-legacy-rle.test.mjs"
capture assets-installed "$CON" node --test --test-reporter=tap "$CON/r103-hdr-legacy-rle.test.mjs"
for route in source installed;do
  cat "$EV/sdk-$route.stdout" "$EV/sdk-$route.stderr" "$EV/assets-$route.stdout" "$EV/assets-$route.stderr"
  python3 -B "$SDK" green "$EV/sdk-$route.stdout" "$EV/sdk-$route.stderr" "$(cat "$EV/sdk-$route.exit")" > "$EV/sdk-$route.receipt.json"
  python3 -B "$HDR" web green "$EV/assets-$route.stdout" "$EV/assets-$route.stderr" "$EV/assets-$route.exit" > "$EV/assets-$route.receipt.json"
done
cmp "$EV/sdk-source.receipt.json" "$EV/sdk-installed.receipt.json"
cmp "$EV/assets-source.receipt.json" "$EV/assets-installed.receipt.json"
python3 -B - "$EV" "$ROOT" "$CON" <<'PY'
import hashlib,json,pathlib,sys
ev,r,con=map(pathlib.Path,sys.argv[1:]);S=lambda b:hashlib.sha256(b).hexdigest()
for lane,prefix,count,digest in [('sdk','# R103_TEXTURE_READ_REGION ',6,'4c1a789baae78ce58e99562f90b48ec5576a68548e245a4050238791a7cae1f8'),('assets','# R103_HDR_WEB ',32,'7bff1efb141973c4a82befb739e5d9fdca798fc942e7bdd9255588c3f84381ee')]:
 allrows=[]
 for route in ('source','installed'):
  raw=[x.removeprefix(prefix) for x in (ev/f'{lane}-{route}.stdout').read_text().splitlines() if x.startswith(prefix)]
  assert len(raw)==count and S('\n'.join(raw).encode())==digest
  (ev/f'{lane}-{route}.raw.jsonl').write_text('\n'.join(raw)+'\n');allrows.append(raw)
 assert allrows[0]==allrows[1]
 print('R103_NEW_WEB_LITERAL',lane,count,digest)
for route,fixture in [('source',r/'packages/tria-web/test/r103-texture-read-region.types.ts'),('installed',con/'r103-texture-read-region.types.ts')]:
 for module,resolution in [('ESNext','Bundler'),('NodeNext','NodeNext')]:
  config={'compilerOptions':{'target':'ES2022','module':module,'moduleResolution':resolution,'allowImportingTsExtensions':True,'lib':['ES2022','DOM'],'strict':True,'skipLibCheck':False,'noEmit':True,'types':[]},'files':[str(fixture.resolve())]}
  (ev/f'types-{route}-{resolution}.json').write_text(json.dumps(config,sort_keys=True,indent=2)+'\n')
PY
for route in source installed;do
 for res in Bundler NodeNext;do
  label="types-$route-$res"
  capture "$label" "$CON" node "$TSC" --project "$EV/$label.json" --pretty false
  python3 -B "$SDK" green "$EV/$label.stdout" "$EV/$label.stderr" "$(cat "$EV/$label.exit")" --types > "$EV/$label.receipt.json"
 done
done
for label in types-source-NodeNext types-installed-Bundler types-installed-NodeNext;do cmp "$EV/types-source-Bundler.receipt.json" "$EV/$label.receipt.json";done
# Postflight verifies every source hash, all 13 generated and 30 emitted
# outputs, and the actual installed package after both modules were used.
python3 -B - "$EV" "$ROOT" "$CON" <<'PY'
import hashlib,json,pathlib,subprocess,sys
ev,r,con=map(pathlib.Path,sys.argv[1:]);S=lambda b:hashlib.sha256(b).hexdigest()
p=json.loads((ev/'provenance.json').read_bytes());gen=json.loads((ev/'generated-inventory.json').read_bytes());report=json.loads((ev/'package-report.json').read_bytes());web=r/'packages/tria-web';sys.path.insert(0,str(r/'scripts'))
from package import project
from web_sources import verify_current
assert verify_current(r,{n for n,_ in project()},require_tracked=True)==gen['binding']
assert set(subprocess.check_output(['git','-C',str(r),'diff','--name-only'],text=True).splitlines())==set(gen['changedPaths'])
for n,(_,h) in p['sourceHashes'].items():assert S((r/n).read_bytes())==S((ev/'changed-source'/n).read_bytes())==h
for n,h in gen['files'].items():assert S((r/n).read_bytes())==S((ev/'generated'/n).read_bytes())==h
for n,h in report['emittedFiles'].items():assert S((web/n).read_bytes())==S((ev/'emitted'/n).read_bytes())==h
for name,v in p['converted'].items():assert S((con/name).read_bytes())==S((ev/'installed'/name).read_bytes())==v['installedSHA256']
tar=ev/'tria-rs-web-1.0.0.tgz';assert S(tar.read_bytes())==report['archiveSha256'] and tar.stat().st_size==report['archiveBytes']
root=con/'node_modules/@tria-rs/web';files=[]
for f in sorted(root.rglob('*')):
 assert not f.is_symlink()
 if f.is_file():b=f.read_bytes();files.append(dict(path=f.relative_to(root).as_posix(),bytes=len(b),sha256=S(b)))
assert files==report['files']==json.loads((ev/'installed-canonical-members.json').read_bytes())
sdk=json.loads((ev/'sdk-source.receipt.json').read_bytes());hdr=json.loads((ev/'assets-source.receipt.json').read_bytes());ty=json.loads((ev/'types-source-Bundler.receipt.json').read_bytes())
assert (sdk['tests'],sdk['passes'],sdk['requiredRed'])==(6,6,0) and (hdr['passed'],hdr['failed'],hdr['markerRows'])==(10,0,32)
assert hdr['inverseOldMarkerSha256']==p['oldProof']['assetsRawSHA256'] and ty['diagnostics']==[]
receipt={'classification':'strict_actual_new_web','source':p,'freshBinding':gen,'package':report,'sdk':{'tests':6,'pass':6,'rawRows':6,'rawSHA256':sdk['markerSha256']},'assets':{'tests':10,'pass':10,'rawRows':32,'rawSHA256':hdr['markerSha256'],'inverseOldSHA256':hdr['inverseOldMarkerSha256']},'strictTypes':['source/Bundler','source/NodeNext','installed/Bundler','installed/NodeNext'],'typescript':'6.0.2','bothLiteralSourceInstalledExact':True,'oneWasmBuild':True,'oneTsEmit':True,'onePackIgnoreScripts':True}
(ev/'new-web-receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
rows=[]
for f in sorted(ev.rglob('*')):
 assert not f.is_symlink()
 if f.is_file():b=f.read_bytes();rows.append(dict(path=f.relative_to(ev).as_posix(),bytes=len(b),sha256=S(b)))
(ev/'SHA256SUMS.json').write_text(json.dumps(rows,sort_keys=True,indent=2)+'\n')
print('R103_NEW_WEB_DONE SDK6/6 twice HDR10/10 twice strict4 canonical70 emitted30 binding450/13')
PY
