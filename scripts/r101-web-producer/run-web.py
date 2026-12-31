#!/usr/bin/env python3
"""Build the current Web binding once, emit/pack once, run frozen targeted tests."""
import hashlib,json,os,pathlib,runpy,shutil,subprocess,sys,tarfile
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=False)
H=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def g(*a):return subprocess.check_output(['git','-C',str(root),*a],text=True).strip()
source=g('rev-parse','HEAD');tree=g('rev-parse','HEAD^{tree}')
assert not g('status','--porcelain','--untracked-files=no')
host=os.environ['GITHUB_SHA'];assert host!=source and g('rev-parse',host)==host and g('rev-list','--parents','-n','1',host).split()==[host,source]
host_tree=g('rev-parse',host+'^{tree}')
web=root/'packages/tria-web'
def call(label,argv,cwd,expect=0):
 p=subprocess.run([str(a) for a in argv],cwd=cwd,capture_output=True);(out/(label+'.stdout')).write_bytes(p.stdout);(out/(label+'.stderr')).write_bytes(p.stderr);(out/(label+'.exit')).write_text(str(p.returncode)+'\n');print(label,'exit',p.returncode,flush=True)
 if p.returncode!=expect:
  print(p.stdout.decode(errors='replace')[-2500:]);print(p.stderr.decode(errors='replace')[-2500:]);raise SystemExit(f"{label}: actual exit {p.returncode}, expected {expect}")
 return p
assert call('node-version',['node','--version'],root).stdout.strip()==b'v24.24.0'
call('fresh-web-build',[sys.executable,'-B','scripts/web_sources.py','--build'],root)
call('fresh-web-binding-check',[sys.executable,'-B','scripts/web_sources.py'],root)
sys.path.insert(0,str(root/'scripts'))
from artifact_inputs import WEB_OUTPUT_NAMES,WEB_STAMP,WEB_REPORT,input_snapshot
from npm_package_inventory import expected_members,verify_tarball
allowed=set(WEB_OUTPUT_NAMES)|{WEB_STAMP,WEB_REPORT}
assert len(allowed)==13 and set(g('diff','--name-only','HEAD').splitlines())<=allowed
generated=out/'generated'
for n in sorted(allowed):
 p=generated/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/n,p)
names=set(g('ls-files').splitlines())
binding=json.loads((root/WEB_REPORT).read_bytes())
assert binding['inputs']==input_snapshot(root,names,'web')
(out/'source.json').write_text(json.dumps(dict(commit=source,tree=tree,host=host,hostTree=host_tree,hostParent=source,runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'],inputCount=len(binding['inputs']['files']),inputSha256=binding['inputs']['sha256'],outputs={n:H(generated/n) for n in sorted(allowed)}),sort_keys=True,indent=2)+'\n')
call('npm-ci',['npm','ci','--ignore-scripts','--no-audit','--no-fund'],web)
assert not (web/'dist').exists()
packed=call('npm-pack',['npm','pack','--ignore-scripts=false','--foreground-scripts','--pack-destination',out],web)
pack_lines=packed.stdout.decode().splitlines()
for literal in ('> @tria-rs/web@1.0.0 prepack','> node check-wasm-binding.mjs && npm run build','> @tria-rs/web@1.0.0 build','> tsc'):assert pack_lines.count(literal)==1,(literal,pack_lines)
archive=out/'tria-rs-web-1.0.0.tgz';assert archive.is_file()
manifest=json.loads((web/'package.json').read_bytes());package_names={n.removeprefix('packages/tria-web/') for n in names if n.startswith('packages/tria-web/')}
expected=expected_members(package_names,manifest)
report=verify_tarball(archive,web,expected)
(out/'package-report.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
emitted=web/'dist'; emission={p.relative_to(emitted).as_posix():H(p) for p in emitted.rglob('*') if p.is_file()}
assert len(emission)==len([n for n in expected if n.startswith('dist/')])
(out/'emission.json').write_text(json.dumps(emission,sort_keys=True,indent=2)+'\n')
consumer=pathlib.Path(os.environ['RUNNER_TEMP'])/'r101-green-consumer';consumer.mkdir()
(consumer/'package.json').write_text('{"name":"r101-green-consumer","private":true,"type":"module"}\n')
call('npm-install',['npm','install','--offline','--ignore-scripts','--no-audit','--no-fund','--no-package-lock',archive],consumer)
package=consumer/'node_modules/@tria-rs/web';assert package.is_dir() and not package.is_symlink()
with tarfile.open(archive,'r:gz') as tf:
 members=tf.getmembers(); assert len(members)==len(expected) and all(x.isfile() for x in members)
 for f in members:
  p=package/f.name.removeprefix('package/');assert p.is_file() and not p.is_symlink() and p.read_bytes()==tf.extractfile(f).read(),f.name
 assert {p.relative_to(package).as_posix() for p in package.rglob('*') if p.is_file()}==expected
sdk=runpy.run_path(str(root/'scripts/verify-r101-index-range.py'),run_name='r101sdk')
asset=runpy.run_path(str(root/'scripts/verify-r101-ply-face-ushort.py'),run_name='r101asset')
assert H(root/'scripts/verify-r101-index-range.py')=='45cc1682a750ebc993b44229ca0f16393e91d66939b8e5981be070f71bdde0db'
assert H(root/'scripts/verify-r101-ply-face-ushort.py')=='8ac7beba0dab52f1a3e399c0f3f6fd986671694b2b79f15092db22175d7fb4b5'
for name,types in [('r101-index-range.test.mjs',False),('r101-index-range.types.ts',True)]:
 (consumer/name).write_bytes(sdk['installed']((web/'test'/name).read_bytes(),types))
aname='r101-ply-face-ushort.test.mjs'
(consumer/aname).write_bytes(asset['installed_fixture']((web/'test'/aname).read_bytes()))
iname='r101-index-range-intrinsics.test.mjs';orig=(web/'test'/iname).read_bytes()
assert H(web/'test'/iname)=='0ca33ffb5d99f0388f2658e25836f47d0ea83848f39d6da6e4a46ea2aa6dca4a'
old=orig
pairs=((b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'))
for a,b in pairs:
 assert old.count(a)==1 and b not in old;old=old.replace(a,b)
(consumer/iname).write_bytes(old);assert H(consumer/iname)=='41736f78279a12283aa9056c180d674c1c06c5dc9d4189ca19cbda18ed7b9aee'
for a,b in reversed(pairs):assert old.count(b)==1;old=old.replace(b,a)
assert old==orig
for name,label in [('r101-index-range.test.mjs','sdk'),(aname,'asset'),(iname,'intrinsics')]:
 for side,path in [('source',web/'test'/name),('installed',consumer/name)]:
  p=call(label+'-'+side,['node','--test','--test-reporter=tap',path],root if side=='source' else consumer)
  assert not p.stderr
  if label=='sdk':receipt=sdk['validate'](p.stdout.decode(),'green',p.returncode,p.stderr.decode())
  elif label=='asset':receipt=asset['web_guard']('green',p.stdout.decode(),p.stderr.decode(),p.returncode)
  else:
   lines=p.stdout.decode().splitlines();assert lines.count('TAP version 13')==lines.count('1..2')==1
   for key,want in [('tests',2),('suites',0),('pass',2),('fail',0),('cancelled',0),('skipped',0),('todo',0)]:assert lines.count(f'# {key} {want}')==1
   receipt=dict(tests=2,passes=2)
  (out/(label+'-'+side+'.receipt.json')).write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
compiler=web/'node_modules/typescript/bin/tsc';assert call('tsc-version',['node',compiler,'--version'],web).stdout.strip()==b'Version 6.0.2'
for side,path in [('source',web/'test/r101-index-range.types.ts'),('installed',consumer/'r101-index-range.types.ts')]:
 for mod,res in [('ESNext','Bundler'),('NodeNext','NodeNext')]:
  cfg=out/(side+'-'+res+'.tsconfig.json');opts={'target':'ES2022','module':mod,'moduleResolution':res,'allowImportingTsExtensions':True,'lib':['ES2022','DOM'],'strict':True,'skipLibCheck':False,'noEmit':True,'types':[],'pretty':False}
  cfg.write_text(json.dumps({'compilerOptions':opts,'files':[str(path)]}));p=call('types-'+side+'-'+res,['node',compiler,'--project',cfg],root if side=='source' else consumer)
  receipt=sdk['validate_types'](p.stdout.decode(),p.stderr.decode(),p.returncode,'green')
  (out/('types-'+side+'-'+res+'.receipt.json')).write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
assert set(g('diff','--name-only','HEAD').splitlines())<=allowed
assert all(H(root/n)==H(generated/n) for n in allowed) and binding['inputs']==input_snapshot(root,names,'web')
print('R101 current Web fresh binding and targeted actual package gates passed')
