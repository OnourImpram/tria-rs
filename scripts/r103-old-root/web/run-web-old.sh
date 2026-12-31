#!/usr/bin/env bash
# Shared R103 OLD-only public SDK + HDR consumer proof. Root supplies the
# exact already-acquired merged-R102 diagnostic provider ZIP, not an unpacked
# action directory. No source/WASM build, tsc emit, npm pack or product edit.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 CARGO_TERM_COLOR=never NO_COLOR=1
ROOT="$(cd "${1:?exact isolated seven-file lane checkout}" && pwd)"
DIAG="$(realpath "${2:?actual provider diagnostic ZIP}")"
OUT="${3:?new output directory}"
test -f "$DIAG" && test ! -L "$DIAG"
test ! -e "$OUT"
mkdir -p "$OUT/evidence" "$OUT/work/consumer" "$OUT/work/compiler"
OUT="$(cd "$OUT" && pwd)"
EV="$OUT/evidence"; WORK="$OUT/work"; CON="$WORK/consumer"; COMP="$WORK/compiler"
BASE=ac966eebf065259d76d2672d8a2316fd93d3de56
BASE_TREE=45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096
LANE_TREE=2e1437cc2d7e1eb621c1b1ff10f6af7a64b997cf
cd "$ROOT"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse "$BASE^{tree}")" = "$BASE_TREE"
test "$(git rev-parse HEAD^{tree})" = "$LANE_TREE"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
# Verify every frozen path, original archive and exact packed inventory before
# running either module. This also makes certified literal inverse transforms.
python3 -B - "$ROOT" "$DIAG" "$EV" "$CON" "$COMP" <<'PY'
import hashlib,io,json,pathlib,re,runpy,shutil,stat,subprocess,sys,tarfile,zipfile
root,diag,ev,consumer,compiler=map(pathlib.Path,sys.argv[1:])
S=lambda b:hashlib.sha256(b).hexdigest()
G=lambda *a:subprocess.check_output(['git','-C',str(root),*a],text=True).strip()
base='ac966eebf065259d76d2672d8a2316fd93d3de56';bt='45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096';lt='2e1437cc2d7e1eb621c1b1ff10f6af7a64b997cf'
frozen={
 'crates/tria-assets/tests/r103_hdr_legacy_rle.rs':'489b0650a34163a1b8297b3699196f6fb41ea63947dd482901fa65fcb66d121e',
 'crates/tria-wasm/tests/r103_texture_read_region_legacy.rs':'2cf1d99326ab526ca81a2933c6e1a38e36d7f874e5effd0376545ce6af6ac5ab',
 'packages/tria-web/test/r103-hdr-legacy-rle.test.mjs':'32b3962e5028a51ac103396d7b3fd165b1b849be1ff2059de7859c76fbf43b73',
 'packages/tria-web/test/r103-texture-read-region.test.mjs':'e0e632bc08941c51e6c03b528d3cf32d64c1245c702e5dd0fc709bdfc9017297',
 'packages/tria-web/test/r103-texture-read-region.types.ts':'20e30410d475bebc23f1ed3b508c593b589a154c6fe00203ebef02640f92428a',
 'scripts/verify-r103-hdr-legacy-rle.py':'e0ac2e601b1e9fe6e6c99223b7017dee78384362d57136902a3815827b0672a2',
 'scripts/verify-r103-texture-read-region.py':'a6a8413e27c51b1a8f2c4fbd2e945b4ed0b0a055f650341fe9271673171c4205',
}
paths=G('diff','--name-status',base,'HEAD').splitlines();assert paths==['A\t'+n for n in sorted(frozen)],paths
for n,h in frozen.items():
 b=(root/n).read_bytes();assert S(b)==h,n;q=ev/'frozen'/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
assert G('rev-parse','HEAD^','HEAD^{tree}',base+'^{tree}').splitlines()==[base,lt,bt]
assert len(G('ls-files').splitlines())==6072
source_wasm={
 'wasm/tria_wasm_bg.wasm':'a4af05f654e89d3526113f55ec57182f2e36f35029732a43972c29bd906b8121',
 'wasm/tria_wasm_gpu_bg.wasm':'16c5ebb8739ae0e062f201d37a098d8c677dd1f9fc52d9e7126a118ee73417f6',
}
web=root/'packages/tria-web'
for n,h in source_wasm.items():assert S((web/n).read_bytes())==h,n
# Verify actual original ZIP identity before reading the named canonical member.
b=diag.read_bytes();assert len(b)==49250605 and S(b)=='6b1cd788a3a40e2ce5f31861d9477f5f35d3e1248915b769dbd34c21bb712f82'
with zipfile.ZipFile(io.BytesIO(b)) as z:
 names=z.namelist();assert len(names)==len(set(names))==787 and z.testzip() is None
 assert all(not i.is_dir() and not stat.S_ISLNK(i.external_attr>>16) and not pathlib.PurePosixPath(i.filename).is_absolute() and '..' not in pathlib.PurePosixPath(i.filename).parts for i in z.infolist())
 assert names.count('npm/tria-rs-web-1.0.0.tgz')==names.count('npm/web-package-report.json')==1
 canonical=z.read('npm/tria-rs-web-1.0.0.tgz');report=z.read('npm/web-package-report.json')
assert len(canonical)==3451976 and S(canonical)=='ac68a6440c1e871f45f600f5ed8f6da78a08b9c1ed1b84e09c6b07a6122bd695'
assert S(report)=='7a44f8eb8d4e306268b2e9c5a5b24aa48bf75f48fe561b63420a513cf4764736'
(ev/'canonical.tgz').write_bytes(canonical)
with tarfile.open(fileobj=io.BytesIO(canonical),mode='r:gz') as t:
 m=t.getmembers();assert len(m)==len({x.name for x in m})==70
 assert all(x.isfile() and x.name.startswith('package/') and pathlib.PurePosixPath(x.name).as_posix()==x.name and not any(q in ('','.','..') or q.startswith('.') or '\\' in q for q in pathlib.PurePosixPath(x.name).parts) for x in m)
 packed={i.name.removeprefix('package/'):t.extractfile(i).read() for i in m}
manifest=json.loads((web/'package.json').read_bytes());sys.path.insert(0,str(root/'scripts'))
from npm_package_inventory import expected_members
tracked=[p.removeprefix('packages/tria-web/') for p in G('ls-files','packages/tria-web').splitlines()]
assert set(packed)==expected_members(tracked,manifest)
# Exact existing source/glue/data members and independently received emitted files.
for n,v in packed.items():
 if not n.startswith('dist/'):assert (web/n).read_bytes()==v,n
for n,h in source_wasm.items():assert S(packed[n])==h
inventory=[dict(path=n,bytes=len(v),sha256=S(v)) for n,v in sorted(packed.items())]
rep=json.loads(report);assert rep['archiveBytes']==len(canonical) and rep['archiveSha256']==S(canonical) and rep['files']==inventory
emit={n:S(v) for n,v in packed.items() if n.startswith('dist/')}
emit_digest=S(json.dumps(emit,separators=(',',':'),sort_keys=True).encode());assert len(emit)==30 and emit_digest=='45682e3ed46152b85f28d8e33590b0bfc222f1d070b7f1758d025eb4b15be549'
(ev/'canonical-members.json').write_text(json.dumps(inventory,sort_keys=True,indent=2)+'\n')
# Exactly one locked TypeScript installation is isolated from the lane and consumer.
locks={'package.json':'ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840','package-lock.json':'c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037'}
for n,h in locks.items():
 p=web/n;assert S(p.read_bytes())==h;shutil.copyfile(p,compiler/n)
l=json.loads((compiler/'package-lock.json').read_bytes())['packages']['node_modules/typescript'];assert l['version']=='6.0.2' and l['integrity']=='sha512-bGdAIrZ0wiGDo5l8c++HWtbaNCWTS4UTv7RaTH/ThVIgjkveJt83m74bBHMJkuCbslY8ixgLBVZJIOiQlQTjfQ=='
(consumer/'package.json').write_text('{"name":"r103-old-consumer","private":true,"type":"module"}\n')
sdk=runpy.run_path(str(root/'scripts/verify-r103-texture-read-region.py'));assets=runpy.run_path(str(root/'scripts/verify-r103-hdr-legacy-rle.py'));assert sdk['BASE']==assets['BASE']==base and sdk['TREE']==assets['TREE']==bt
assert sdk['CANONICAL_BYTES']==len(canonical) and sdk['CANONICAL_SHA']==S(canonical)
converted={}
for name,guard,kinds,types in [
 ('r103-texture-read-region.test.mjs',sdk['installed'],6,False),
 ('r103-texture-read-region.types.ts',sdk['installed'],2,True),
 ('r103-hdr-legacy-rle.test.mjs',assets['installed_fixture'],4,False),
]:
 orig=(web/'test'/name).read_bytes();out=guard(orig,types) if name.startswith('r103-texture') else guard(orig)
 (consumer/name).write_bytes(out);q=ev/'installed'/name;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(out)
 converted[name]=dict(sourceSHA256=S(orig),installedSHA256=S(out),literalReplacements=kinds,inverseExact=True)
provenance={
 'base':base,'baseTree':bt,'laneCommit':G('rev-parse','HEAD'),'laneTree':lt,'changedPaths':paths,'frozen':frozen,
 'sdkPatchSHA256':'db0370816c5f87edccee1f96d8f1ca2c8f8012fbc7f674bdf3ef9feddb51a01c',
 'assetsPatchSHA256':'5cbe4d247e393793c1b8da4b0594036967d9b70e09e319d0eb8d68a1a07a0a7a',
 'canonicalOrigin':{'run':52941451078,'job':163908429291,'artifact':18322152561,'head':base,'zipBytes':len(b),'zipSHA256':S(b),'member':'npm/tria-rs-web-1.0.0.tgz','reportSHA256':S(report)},
 'canonical':{'bytes':len(canonical),'sha256':S(canonical),'members':70,'emittedFiles':30,'emittedDigest':emit_digest},
 'checkedInWasm':source_wasm,'compilerInputHashes':locks,'compilerLockedVersion':l['version'],'compilerIntegrity':l['integrity'],
 'converted':converted,'noWasmBuild':True,'noNpmPack':True,'noTsEmit':True,
}
(ev/'provenance.json').write_text(json.dumps(provenance,sort_keys=True,indent=2)+'\n')
print('R103_OLD_WEB_PREFLIGHT exact frozen lane',lt,'canonical',S(canonical),'70 members/30 emitted files')
PY

capture(){
 local label="$1" cwd="$2" rc;shift 2
 set +e
 (cd "$cwd" && "$@") > "$EV/$label.stdout" 2> "$EV/$label.stderr"
 rc=$?
 set -e
 printf '%s\n' "$rc" > "$EV/$label.exit"
}
# A real offline npm installation of the exact prior public tarball, with all
# package lifecycle scripts disabled. Verify every installed member afterwards.
capture npm-install-canonical "$CON" npm install --offline --ignore-scripts --no-audit --no-fund --no-package-lock --no-save --omit=dev "$EV/canonical.tgz"
test "$(cat "$EV/npm-install-canonical.exit")" = 0
python3 -B - "$EV" "$CON" <<'PY'
import hashlib,json,pathlib,sys
p,c=map(pathlib.Path,sys.argv[1:]);root=c/'node_modules/@tria-rs/web';expected=json.loads((p/'canonical-members.json').read_bytes());files=[]
for n in sorted(root.rglob('*')):
 assert not n.is_symlink(),n
 if n.is_file():
  b=n.read_bytes();files.append(dict(path=n.relative_to(root).as_posix(),bytes=len(b),sha256=hashlib.sha256(b).hexdigest()))
assert files==expected,(len(files),len(expected))
(p/'installed-canonical-members.json').write_text(json.dumps(files,sort_keys=True,indent=2)+'\n')
assert (p/'canonical-members.json').read_bytes()==(p/'installed-canonical-members.json').read_bytes()
print('R103_OLD_WEB_INSTALL all 70 installed members exact')
PY

SDK="$ROOT/scripts/verify-r103-texture-read-region.py"
HDR="$ROOT/scripts/verify-r103-hdr-legacy-rle.py"
S_SRC="$ROOT/packages/tria-web/test/r103-texture-read-region.test.mjs"
H_SRC="$ROOT/packages/tria-web/test/r103-hdr-legacy-rle.test.mjs"
# Only the four frozen OLD fixture invocations. Exit1 is necessary but never
# sufficient; exact names/counts/raw rows and intended sentinel are verified.
capture sdk-source "$ROOT" node --test --test-reporter=tap "$S_SRC"
capture sdk-installed "$CON" node --test --test-reporter=tap "$CON/r103-texture-read-region.test.mjs"
capture assets-source "$ROOT" node --test --test-reporter=tap "$H_SRC"
capture assets-installed "$CON" node --test --test-reporter=tap "$CON/r103-hdr-legacy-rle.test.mjs"
for route in source installed;do
 python3 -B "$SDK" old "$EV/sdk-$route.stdout" "$EV/sdk-$route.stderr" "$(cat "$EV/sdk-$route.exit")" > "$EV/sdk-$route.receipt.json"
 python3 -B "$HDR" web old "$EV/assets-$route.stdout" "$EV/assets-$route.stderr" "$EV/assets-$route.exit" > "$EV/assets-$route.receipt.json"
done
cmp "$EV/sdk-source.receipt.json" "$EV/sdk-installed.receipt.json"
cmp "$EV/assets-source.receipt.json" "$EV/assets-installed.receipt.json"
python3 -B - "$EV" <<'PY'
import hashlib,pathlib,sys
p=pathlib.Path(sys.argv[1]);S=lambda b:hashlib.sha256(b).hexdigest()
for lane,prefix,count,digest in [('sdk','# R103_TEXTURE_READ_REGION ',6,'95a3cd484c06e073b3f70da51b9f625406e0f2d41b03a475f7642a7d00f9620c'),('assets','# R103_HDR_WEB ',32,'3f4805add2d14c29bb1014fad96e674785d7bab10839b84fc3646b7feb1388b7')]:
 all_rows=[]
 for route in ('source','installed'):
  raw=[x.removeprefix(prefix) for x in (p/f'{lane}-{route}.stdout').read_text().splitlines() if x.startswith(prefix)]
  assert len(raw)==count and S('\n'.join(raw).encode())==digest
  (p/f'{lane}-{route}.raw.jsonl').write_text('\n'.join(raw)+'\n');all_rows.append(raw)
 assert all_rows[0]==all_rows[1]
 print('R103_OLD_WEB_LITERAL',lane,count,digest)
PY

# Locked TS6.0.2 installed once, independent of source/consumer. --ignore-scripts
# prevents all lifecycle/build operations. The only compiler commands are --noEmit.
capture compiler-install "$COMP" npm ci --ignore-scripts --no-audit --no-fund --include=dev
test "$(cat "$EV/compiler-install.exit")" = 0
TSC="$COMP/node_modules/typescript/bin/tsc"
capture compiler-version "$COMP" node "$TSC" --version
test "$(cat "$EV/compiler-version.exit")" = 0
test "$(cat "$EV/compiler-version.stdout")" = 'Version 6.0.2'
test ! -s "$EV/compiler-version.stderr"
# Record actual installed compiler package files and exact lock bytes, not a
# guessed compiler version or a different global tsc executable.
python3 -B - "$EV" "$ROOT" "$CON" "$COMP" <<'PY'
import hashlib,json,pathlib,subprocess,sys
p,root,consumer,compiler=map(pathlib.Path,sys.argv[1:]);S=lambda b:hashlib.sha256(b).hexdigest();cr=compiler/'node_modules/typescript';package=json.loads((cr/'package.json').read_bytes());assert package['version']=='6.0.2'
items=[]
for f in sorted(cr.rglob('*')):
 assert not f.is_symlink()
 if f.is_file():
  b=f.read_bytes();items.append(dict(path=f.relative_to(cr).as_posix(),bytes=len(b),sha256=S(b)))
lock=compiler/'package-lock.json';assert S(lock.read_bytes())=='c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037'
node=subprocess.check_output(['node','--version'],text=True).strip();assert node.startswith('v24.')
meta={'node':node,'npm':subprocess.check_output(['npm','--version'],text=True).strip(),'typescript':'Version 6.0.2','compilerFiles':items,'lockSHA256':S(lock.read_bytes())}
(p/'compiler-provenance.json').write_text(json.dumps(meta,sort_keys=True,indent=2)+'\n')
for route,fixture in [('source',root/'packages/tria-web/test/r103-texture-read-region.types.ts'),('installed',consumer/'r103-texture-read-region.types.ts')]:
 for module,resolution in [('ESNext','Bundler'),('NodeNext','NodeNext')]:
  config={'compilerOptions':{'target':'ES2022','module':module,'moduleResolution':resolution,'allowImportingTsExtensions':True,'lib':['ES2022','DOM'],'strict':True,'skipLibCheck':False,'noEmit':True,'types':[]},'files':[str(fixture.resolve())]}
  (p/f'types-{route}-{resolution}.json').write_text(json.dumps(config,sort_keys=True,indent=2)+'\n')
PY
for route in source installed;do
 for res in Bundler NodeNext;do
  label="types-$route-$res"
  capture "$label" "$CON" node "$TSC" --project "$EV/$label.json" --pretty false
  python3 -B "$SDK" old "$EV/$label.stdout" "$EV/$label.stderr" "$(cat "$EV/$label.exit")" --types > "$EV/$label.receipt.json"
 done
done
for label in types-source-NodeNext types-installed-Bundler types-installed-NodeNext;do cmp "$EV/types-source-Bundler.receipt.json" "$EV/$label.receipt.json";done
# Ensure neither direct source nor checked-in glue nor canonical installed
# archive changed while running OLD proof. Preserve an exhaustive file manifest.
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$EV" "$ROOT" "$CON" <<'PY'
import hashlib,json,pathlib,sys
p,r,c=map(pathlib.Path,sys.argv[1:]);S=lambda b:hashlib.sha256(b).hexdigest();provenance=json.loads((p/'provenance.json').read_bytes())
for k,h in provenance['frozen'].items():assert S((r/k).read_bytes())==h and S((p/'frozen'/k).read_bytes())==h
for name,v in provenance['converted'].items():assert S((c/name).read_bytes())==v['installedSHA256'] and S((p/'installed'/name).read_bytes())==v['installedSHA256']
for n,h in provenance['checkedInWasm'].items():assert S((r/'packages/tria-web'/n).read_bytes())==h
assert S((p/'canonical.tgz').read_bytes())==provenance['canonical']['sha256']
installed=json.loads((p/'installed-canonical-members.json').read_bytes())
for item in installed:
 f=c/'node_modules/@tria-rs/web'/item['path'];b=f.read_bytes();assert not f.is_symlink() and len(b)==item['bytes'] and S(b)==item['sha256']
sdk=json.loads((p/'sdk-source.receipt.json').read_bytes());hdr=json.loads((p/'assets-source.receipt.json').read_bytes());types=json.loads((p/'types-source-Bundler.receipt.json').read_bytes());assert (sdk['passes'],sdk['requiredRed'],sdk['tests'])==(2,4,6);assert (hdr['passed'],hdr['failed'],hdr['markerRows'])==(2,8,32)
receipt={'classification':'strict_actual_old_web','source':provenance,'sdk':{'tests':6,'healthy':2,'intendedReds':4,'literalMarkerRows':6,'markerSHA256':sdk['markerSha256']},'assets':{'tests':10,'healthy':2,'intendedReds':8,'literalMarkerRows':32,'markerSHA256':hdr['markerSha256']},'typeModes':['source/Bundler','source/NodeNext','installed/Bundler','installed/NodeNext'],'typeDiagnostics':types['diagnostics'],'typescript':'6.0.2','bothSourceInstalledLiteralExact':True,'noNewPackOrBuild':True}
(p/'old-web-receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
files=[]
for f in sorted(p.rglob('*')):
 assert not f.is_symlink()
 if f.is_file():
  assert f.name!='SHA256SUMS.json';b=f.read_bytes();files.append({'path':f.relative_to(p).as_posix(),'bytes':len(b),'sha256':S(b)})
(p/'SHA256SUMS.json').write_text(json.dumps(files,sort_keys=True,indent=2)+'\n')
print('R103_OLD_WEB_DONE source+installed SDK2/6+4 exact red; HDR2/10+8 exact red; four strict TypeScript absence proofs; canonical 70 members exact; no build')
PY
