#!/usr/bin/env python3
import hashlib,json,os,pathlib,subprocess,sys,runpy,shutil,tarfile
root=pathlib.Path(sys.argv[1]).resolve(); original=pathlib.Path(sys.argv[2]).resolve(); out=pathlib.Path(sys.argv[3]).resolve(); out.mkdir(parents=True,exist_ok=False)
base='04604566bb3818e2dc8721cf27d21734ddabc000'; tree='067aa0537c9001a71e2251ed8ae2c8a498906c2a'
def g(*a):return subprocess.check_output(['git','-C',str(root),*a],text=True).strip()
assert g('rev-parse','HEAD')==os.environ['GITHUB_SHA'] and g('show','-s','--format=%P','HEAD')==base and g('rev-parse',base+'^{tree}')==tree
assert g('diff','--name-only',base,'HEAD','--','packages/tria-web/src','packages/tria-web/wasm','crates','apps/studio/index.html')==''
H=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
assert H(original)=='5bbb8a3ceb93480582bdaf2401aab368acc1d2e58681f7c4222939e4afb0b2fe'
web=root/'packages/tria-web'; sdk=runpy.run_path(str(root/'scripts/verify-r101-index-range.py'),run_name='r101sdk')
assert H(web/'test/r101-index-range.test.mjs')==sdk['SOURCE_SHA']
assert H(web/'test/r101-index-range.types.ts')==sdk['SOURCE_TYPE_SHA']
asset=web/'test/r101-ply-face-ushort.test.mjs';assert H(asset)=='0d3189b5bf739944d6db79588ef372dbae8bfcd168021128a66d22e9aa0190ac'
guard=root/'scripts/r101-old-proof/assets/verify-actual.py';assert H(guard)=='8ac7beba0dab52f1a3e399c0f3f6fd986671694b2b79f15092db22175d7fb4b5'
consumer=pathlib.Path(os.environ['RUNNER_TEMP'])/'r101-old-consumer'; consumer.mkdir(); (consumer/'package.json').write_text('{"name":"r101-old-consumer","private":true,"type":"module"}\n')
def call(label,argv,cwd,expect=None):
 p=subprocess.run([str(a) for a in argv],cwd=cwd,capture_output=True);(out/(label+'.stdout')).write_bytes(p.stdout);(out/(label+'.stderr')).write_bytes(p.stderr);(out/(label+'.exit')).write_text(str(p.returncode)+'\n');print(label,'exit',p.returncode,flush=True)
 if expect is not None:assert p.returncode==expect,(label,p.stderr.decode(errors='replace')[-2000:])
 return p
call('npm-install',['npm','install','--offline','--ignore-scripts','--no-audit','--no-fund','--no-package-lock',original],consumer,0)
package=consumer/'node_modules/@tria-rs/web'; assert package.is_dir() and not package.is_symlink()
with tarfile.open(original,'r:gz') as tf:
 members=tf.getmembers(); assert len(members)==70 and all(x.isfile() for x in members)
 for f in members:
  p=package/f.name.removeprefix('package/'); assert p.is_file() and not p.is_symlink() and p.read_bytes()==tf.extractfile(f).read(),f.name
 assert {p.relative_to(package).as_posix() for p in package.rglob('*') if p.is_file()}=={x.name.removeprefix('package/') for x in members}
(out/'source.json').write_text(json.dumps({'base':base,'tree':tree,'host':g('rev-parse','HEAD'),'canonical':H(original),'installedMembers':70,'node':subprocess.check_output(['node','--version'],text=True).strip()},indent=2)+'\n')
# Reversible exact SDK and asset transforms; no re-emission or repack.
for name,types in [('r101-index-range.test.mjs',False),('r101-index-range.types.ts',True)]:
 (consumer/name).write_bytes(sdk['installed']((web/'test'/name).read_bytes(),types))
subprocess.run([sys.executable,str(guard),'installed-fixture','web',str(asset),str(consumer/asset.name)],check=True)
assert H(consumer/asset.name)=='34e3f330cdb604bbe8a1986c0f7a221f115779dc24a4722cbd0869e688681766'
for name,label in [('r101-index-range.test.mjs','sdk'),(asset.name,'asset')]:
 for side,path in [('source',web/'test'/name),('installed',consumer/name)]:
  p=call(label+'-'+side,['node','--test','--test-reporter=tap',path],root if side=='source' else consumer,1)
  if label=='sdk':
   receipt=sdk['validate'](p.stdout.decode(),'old',p.returncode,p.stderr.decode());(out/(label+'-'+side+'.receipt.json')).write_text(json.dumps(receipt,indent=2)+'\n')
  else:
   assert not p.stderr
   with (out/(label+'-'+side+'.receipt.json')).open('wb') as f:
    subprocess.run([sys.executable,str(guard),'old','web',str(path),str(out/(label+'-'+side+'.stdout')),str(out/(label+'-'+side+'.stderr')),str(p.returncode)]+(['--installed'] if side=='installed' else []),stdout=f,check=True)
# Actual strict noEmit old absence plus positive legacy type fixture in both resolver modes.
compiler=web/'node_modules/typescript/bin/tsc'; assert compiler.is_file(); assert call('tsc-version',['node',compiler,'--version'],web,0).stdout.strip()==b'Version 6.0.2'
legacy=web/'test/r95-vertex-attribute-range.types.ts'; old=legacy.read_text();(consumer/legacy.name).write_text(old)
legacy_source=web/'test/r101-legacy-r95-probe.types.ts'; t=old.replace('"@tria-rs/web"','"../src/index.ts"').replace('"@tria-rs/web/gpu"','"../src/gpu.ts"'); assert t!=old; legacy_source.write_text(t); (out/'legacy-source.types.ts').write_text(t); (out/'legacy-installed.types.ts').write_text(old)
for side,path in [('source',web/'test/r101-index-range.types.ts'),('installed',consumer/'r101-index-range.types.ts')]:
 for mod,res in [('ESNext','Bundler'),('NodeNext','NodeNext')]:
  cfg=out/(side+'-'+res+'.tsconfig.json'); opts={'target':'ES2022','module':mod,'moduleResolution':res,'allowImportingTsExtensions':True,'lib':['ES2022','DOM'],'strict':True,'skipLibCheck':False,'noEmit':True,'types':[],'pretty':False}
  cfg.write_text(json.dumps({'compilerOptions':opts,'files':[str(path)]})); p=call('types-'+side+'-'+res,['node',compiler,'--project',cfg],root if side=='source' else consumer)
  receipt=sdk['validate_types'](p.stdout.decode(),p.stderr.decode(),p.returncode,'old');(out/('types-'+side+'-'+res+'.receipt.json')).write_text(json.dumps(receipt,indent=2)+'\n')
  cfg=out/('legacy-'+side+'-'+res+'.tsconfig.json');cfg.write_text(json.dumps({'compilerOptions':opts,'files':[str(legacy_source if side=='source' else consumer/legacy.name)]}));positive=call('legacy-'+side+'-'+res,['node',compiler,'--project',cfg],root if side=='source' else consumer,0);assert not positive.stdout and not positive.stderr
print('R101 hosted OLD SDK and assets runtime/type controls admitted')
