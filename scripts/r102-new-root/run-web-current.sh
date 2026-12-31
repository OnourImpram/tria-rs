#!/usr/bin/env bash
set -euo pipefail
W="$(realpath "$1")"; E="$(realpath -m "$2")"; C="$(realpath -m "$3")"
H="$(cd -- "$(dirname -- "$0")" && pwd)"
test ! -e "$E"; test ! -e "$C"; mkdir -p "$E" "$C/node_modules/@tria-rs/web"
cd "$W"
test "$(git rev-parse HEAD^)" = b81ccdda7a5fadb7279e458c78d9221f6ff46bf8
test "$(git rev-parse HEAD^{tree})" = 4b3e1020d55b2320dc97ec3c49c06a499c318f15
test -z "$(git status --porcelain --untracked-files=no)"
node --version > "$E/node-version.txt"; rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"; wasm-bindgen --version > "$E/bindgen.txt"
# tria-wasm is explicitly excluded from the root workspace and independently locked.
# Prove the intended selector and exact lock inputs before compiling.
printf '%s  %s\n' '36256d4d88645833f0e04a5d42f78e5417b765abd29438d139760ccddf45dfe6' 'crates/tria-wasm/Cargo.lock' 'c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037' 'packages/tria-web/package-lock.json' > "$E/current-locks.sha256"
sha256sum --strict -c "$E/current-locks.sha256"
metadata=(cargo metadata --locked --manifest-path crates/tria-wasm/Cargo.toml --all-features --format-version 1 --no-deps)
printf '%s\n' "${metadata[*]}" > "$E/sdk-native-metadata.command"
code=0; "${metadata[@]}" > "$E/sdk-native-metadata.stdout" 2> "$E/sdk-native-metadata.stderr" || code=$?
printf '%s\n' "$code" > "$E/sdk-native-metadata.exit"; test "$code" = 0
python3 - "$E/sdk-native-metadata.stdout" "$W" <<'PYMETA'
import pathlib,json,sys
m=json.loads(pathlib.Path(sys.argv[1]).read_text());w=pathlib.Path(sys.argv[2])
assert pathlib.Path(m['workspace_root'])==w/'crates/tria-wasm'
ps=m['packages'];assert len(ps)==1
p=ps[0];assert p['name']=='tria-wasm' and p['version']=='1.0.0'
assert pathlib.Path(p['manifest_path'])==w/'crates/tria-wasm/Cargo.toml'
assert m['workspace_members']==[p['id']] and m['workspace_default_members']==[p['id']]
assert set(p['features'])=={'assets','default','gpu'}
assert len([t for t in p['targets'] if t['name']=='tria_wasm' and 'rlib' in t['crate_types'] and pathlib.Path(t['src_path'])==w/'crates/tria-wasm/src/lib.rs'])==1
print('R102 exact standalone tria-wasm native workspace and two pinned lockfiles admitted')
PYMETA
for profile in debug release; do
 flags=(); [[ "$profile" != release ]] || flags+=(--release)
 p="$E/sdk-native-$profile"; code=0
 cmd=(cargo test --locked --manifest-path crates/tria-wasm/Cargo.toml --all-features --lib "${flags[@]}" r102_index_range_update_native_ -- --test-threads=1 --nocapture)
 printf '%s\n' "${cmd[*]}" > "$p.command"
 "${cmd[@]}" > "$p.stdout" 2> "$p.stderr" || code=$?
 printf '%s\n' "$code" > "$p.exit"
done
python3 - "$E" <<'PY'
import pathlib,re,sys,json
p=pathlib.Path(sys.argv[1]); markers=[
'R102_INDEX_UPDATE_NATIVE identity=true smooth_reference=true complete_cap=true clone=true shared_bindings=true noop_arc=true',
'R102_INDEX_UPDATE_NATIVE authored_bits=true hidden_uv0_cap=true literal_nonindex_packet=true full_reference=true',
'R102_INDEX_UPDATE_NATIVE line_crossing=true point=true wide_u32=true exact_cap=true primitive_noop=true changed_cache_only=true',
'R102_INDEX_UPDATE_NATIVE denials=17 no_partial=true stale_missing=true skin_morph=true arcs_retained=true ids_unconsumed=true']
for profile in ('debug','release'):
 b=p/('sdk-native-'+profile); s=b.with_suffix('.stdout').read_text(); e=b.with_suffix('.stderr').read_text()
 assert b.with_suffix('.exit').read_text().strip()=='0'
 assert re.findall(r'test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored;',s+'\n'+e)==[('ok','4','0','0')]
 for m in markers: assert s.count(m)==1,m
 assert s.count('R102_INDEX_UPDATE_NATIVE ')==4
 expected={'r102_index_range_update_native_identity_and_smooth_reference','r102_index_range_update_native_authored_bits_and_hidden_uv0','r102_index_range_update_native_line_point_width_and_primitive_cache','r102_index_range_update_native_atomic_denials'}
 assert set(re.findall(r"(?m)^test (?:[A-Za-z0-9_]+::)*(r102_index_range_update_native_[A-Za-z0-9_]+) \.\.\.",s))==expected

 print('R102 SDK native actual',profile,'4/4')
PY
python3 scripts/web_sources.py --build > "$E/web-build.stdout" 2> "$E/web-build.stderr"
python3 scripts/web_sources.py > "$E/web-binding-check.stdout" 2> "$E/web-binding-check.stderr"
cp packages/tria-web/wasm/{BUILD_BINDING.json,SOURCES.sha256} "$E/"
cd packages/tria-web
npm ci --ignore-scripts > "$E/npm-install.stdout" 2> "$E/npm-install.stderr"
npm run build > "$E/npm-build.stdout" 2> "$E/npm-build.stderr"
node check-wasm-binding.mjs > "$E/npm-binding.stdout" 2> "$E/npm-binding.stderr"
TSC="$PWD/node_modules/typescript/bin/tsc"
node "$TSC" --version | tee "$E/ts-version.txt"
grep -Fx 'Version 6.0.2' "$E/ts-version.txt"
npm pack --ignore-scripts --pack-destination "$E" --json > "$E/npm-pack.json" 2> "$E/npm-pack.stderr"
NPM="$E/tria-rs-web-1.0.0.tgz"
test -f "$NPM"
python3 -B - "$W" "$NPM" "$E/npm-inventory.json" <<'PY'
import json,pathlib,subprocess,sys
w,n,o=map(pathlib.Path,sys.argv[1:]);sys.path.insert(0,str(w/'scripts'))
from npm_package_inventory import expected_members,verify_tarball
prefix='packages/tria-web/'; names=[v.decode().removeprefix(prefix)for v in subprocess.check_output(['git','-C',str(w),'ls-tree','-r','--name-only','-z','HEAD',prefix]).split(b'\0')if v]
p=w/'packages/tria-web'; manifest=json.loads((p/'package.json').read_text())
r=verify_tarball(n,p,expected_members(names,manifest));o.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
PY
tar --strip-components=1 -xzf "$NPM" -C "$C/node_modules/@tria-rs/web"
printf '{"type":"module"}\n' > "$C/package.json"
cd "$W"
python3 -B - "$W" "$C" "$H/assets/verify-r102-pcd-rgba-v2.py" "$E" <<'PY'
import importlib.util,pathlib,sys,hashlib
w,c,g,out=map(pathlib.Path,sys.argv[1:])
def module(path,name):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
assets=module(g,'assets'); sdk=module(w/'scripts/verify-r102-index-range-update.py','sdk')
src=w/'packages/tria-web/test'
for name,fn in [('r102-pcd-rgba.test.mjs',assets.installed_fixture),('r102-index-range-update.test.mjs',sdk.installed),('r102-index-range-update.types.ts',lambda b:sdk.installed(b,types=True))]:
 data=(src/name).read_bytes(); installed=fn(data);(c/name).write_bytes(installed)
 (out/('source-'+name)).write_bytes(data);(out/('installed-'+name)).write_bytes(installed)
name='r102-index-range-update-intrinsics.test.mjs';original=(src/name).read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(original)=='441e7cfef3d0df76dd93812240b33daa46444eb5d724589f5fee28b41d5fc2b8'
pairs=((b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'))
installed=original
for a,b in pairs:
 assert installed.count(a)==1 and b not in installed
 installed=installed.replace(a,b)
assert sha(installed)=='6d982a013a85693b6cbb70809bb8ef0e8ff8d8bdb0c44977ae124055a7a6dd59'
restored=installed
for a,b in reversed(pairs):restored=restored.replace(b,a)
assert restored==original
(c/name).write_bytes(installed); (out/('source-'+name)).write_bytes(original); (out/('installed-'+name)).write_bytes(installed)
PY
code=0
for entry in source installed; do
 dir="$W/packages/tria-web/test"; [[ "$entry" != installed ]] || dir="$C"
 for scope in sdk assets intrinsic; do
  case "$scope" in sdk) file=r102-index-range-update.test.mjs;; assets) file=r102-pcd-rgba.test.mjs;; intrinsic) file=r102-index-range-update-intrinsics.test.mjs;; esac
  p="$E/$scope-$entry"; code=0
  node --test --test-reporter=tap "$dir/$file" > "$p.stdout" 2> "$p.stderr" || code=$?
  printf '%s\n' "$code" > "$p.exit"
  case "$scope" in
  sdk) python3 -B scripts/verify-r102-index-range-update.py green "$p.stdout" "$p.stderr" "$code" > "$p.receipt.json";;
  assets) python3 -B "$H/assets/verify-r102-pcd-rgba-v2.py" green web --stdout "$p.stdout" --stderr "$p.stderr" --status "$p.exit" > "$p.receipt.json";;
  intrinsic) python3 - "$p" <<'PY'
import pathlib,re,sys,json
p=pathlib.Path(sys.argv[1]); lines=p.with_suffix('.stdout').read_text().splitlines()
assert p.with_suffix('.exit').read_text().strip()=='0' and not p.with_suffix('.stderr').read_bytes()
assert lines.count('TAP version 13')==lines.count('1..2')==1
for k,n in [('tests',2),('suites',0),('pass',2),('fail',0),('cancelled',0),('skipped',0),('todo',0)]:assert [l for l in lines if l.startswith('# '+k+' ')]==[f'# {k} {n}']
titles=['CPU: R102 index-range input copy invokes no mutable typed-array hooks','GPU-capable CPU: R102 index-range input copy invokes no mutable typed-array hooks']
assert [l.removeprefix('# Subtest: ')for l in lines if l.startswith('# Subtest: ')]==titles
assert [l for l in lines if re.fullmatch(r'ok \d+ - .+',l)]==[f'ok {i} - {t}'for i,t in enumerate(titles,1)]
p.with_suffix('.receipt.json').write_text(json.dumps({'tests':2,'passes':2,'titles':titles},sort_keys=True)+'\n')
PY
  ;;
  esac
 done
 for route in Bundler NodeNext; do
  p="$E/types-$entry-$route"
  python3 - "$p.config.json" "$dir/r102-index-range-update.types.ts" "$route" <<'PY'
import json,pathlib,sys
p,source,route=sys.argv[1:]; conf={'compilerOptions':{'target':'ES2022','module':'ESNext' if route=='Bundler' else 'NodeNext','moduleResolution':route,'lib':['ES2022','DOM'],'strict':True,'skipLibCheck':False,'noEmit':True,'types':[],'allowImportingTsExtensions':True},'files':[source]}
pathlib.Path(p).write_text(json.dumps(conf)+'\n')
PY
  code=0; node "$TSC" --pretty false -p "$p.config.json" > "$p.stdout" 2> "$p.stderr" || code=$?
  printf '%s\n' "$code" > "$p.exit"
  python3 -B scripts/verify-r102-index-range-update.py green "$p.stdout" "$p.stderr" "$code" --types > "$p.receipt.json"
 done
done
python3 - "$E" <<'PY'
import json,pathlib,sys
p=pathlib.Path(sys.argv[1])
for scope,passes,digest in [('sdk',4,None),('assets',52,'18c5e36e41613cf53fb6d5f86fd016008ded48ff6ae2567fcb6a2d8254363666')]:
 a,b=[json.loads((p/f'{scope}-{x}.receipt.json').read_text())for x in ['source','installed']]
 assert a==b and a['passes']==passes
 if digest:assert a['markerSha256']==digest and a['inverseOldMarkerSha256']=='8d97b9930e15fc0d55fcd05b2b04b8e552fe3d15c7561f5cfb681b58aa82184b'
print('R102 actual NEW Web current tests source+installed, strict types and native SDK pass; root original joins remain required')
PY
