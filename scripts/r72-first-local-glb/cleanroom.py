"""R72 test-only clean-room local GLB adoption guard. No product implementation.
Use one independently admitted canonical local tar/report, exact direct Git
checkout and fresh consumer. Source-only and parser-only modes make no runtime
claim. Old expected red is intentional route absence, not an engine failure.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from tempfile import TemporaryDirectory
from io import BytesIO
import argparse,copy,json,os,re,shutil,stat,struct,subprocess,sys,tarfile,zlib
H=lambda b:sha256(b).hexdigest();pair=lambda b:{'bytes':len(b),'sha256':H(b)}
STRICT='scripts/three-glb-bridge/bridge-import.mjs';STRICT_SHA='a9ca96415db4c9ab39c70efd697d716a4d39229374f506e07909a4d59e67d622'
KNOWN='docs/evidence/three-glb-bridge/bridge.glb';KNOWN_SHA='61fe03bc0e2e1c2eb8ffba19ca88da71079175c234980015c7c779d80c0f1579'
PROBE='scripts/r72-first-local-glb/native-reference.mjs';GUIDE='docs/FIRST_LOCAL_GLB.md';PREVIEW='scripts/three-glb-bridge/preview-glb.mjs'
VIEW=[192,144];WITNESS='tria-local-glb-preview-v1';MAX=64*1024*1024

def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d,k;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))

def png_rgba(b):
 # Independent PNG byte validation (8 bit RGB/RGBA, noninterlaced, all filters).
 assert b[:8]==b'\x89PNG\r\n\x1a\n';i=8;chunks=[];shape=None;ended=False
 while i<len(b):
  assert i+12<=len(b);n=struct.unpack_from('>I',b,i)[0];tag=b[i+4:i+8];assert i+12+n<=len(b);data=b[i+8:i+8+n]
  assert zlib.crc32(tag+data)&0xffffffff==struct.unpack_from('>I',b,i+8+n)[0];i+=n+12
  if tag==b'IHDR':
   assert shape is None and n==13;w,h,depth,kind,co,fi,inter=struct.unpack('>IIBBBBB',data);assert depth==8 and kind in (2,6) and (co,fi,inter)==(0,0,0) and 0<w<=1024 and 0<h<=1024;shape=(w,h,3 if kind==2 else 4)
  elif tag==b'IDAT':assert shape is not None and not ended;chunks.append(data)
  elif tag==b'IEND':assert n==0 and not ended and i==len(b);ended=True
  elif tag in (b'PLTE',b'tRNS'):raise AssertionError('unexpected palette or transparency map')
  else:assert tag[0]&32,'unknown critical chunk'
 assert ended and chunks and shape is not None;w,h,c=shape;stride=w*c;limit=h*(stride+1)
 decomp=zlib.decompressobj();raw=decomp.decompress(b''.join(chunks),limit+1);assert len(raw)==limit and decomp.eof and not decomp.unused_data and not decomp.unconsumed_tail
 previous=bytearray(stride);out=bytearray();p=0
 for _ in range(h):
  f=raw[p];p+=1;assert 0<=f<=4;line=bytearray(raw[p:p+stride]);p+=stride
  for j in range(stride):
   left=line[j-c] if j>=c else 0;up=previous[j];ul=previous[j-c] if j>=c else 0
   if f==1:adj=left
   elif f==2:adj=up
   elif f==3:adj=(left+up)//2
   elif f==4:
    q=left+up-ul;pa,pb,pc=abs(q-left),abs(q-up),abs(q-ul);adj=left if pa<=pb and pa<=pc else up if pb<=pc else ul
   else:adj=0
   line[j]=(line[j]+adj)&255
  if c==4:out+=line
  else:
   for j in range(0,stride,3):out+=line[j:j+3]+b'\xff'
  previous=line
 return [w,h],bytes(out)

def pure():
 def chunk(k,v):return struct.pack('>I',len(v))+k+v+struct.pack('>I',zlib.crc32(k+v)&0xffffffff)
 pix=b'\xff\0\0\xff\0\0\xff\xff';p=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',2,1,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b'\0'+pix))+chunk(b'IEND',b'')
 assert png_rgba(p)==([2,1],pix)
 first=bytes((8,12,16,255,40,44,48,255));twice=bytes((10,15,20,255,44,49,54,255));sub=first[:4]+bytes((first[i]-first[i-4])&255 for i in range(4,8));up=bytes((v-u)&255 for v,u in zip(twice,first,strict=True));q=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',2,2,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b'\1'+sub+b'\2'+up))+chunk(b'IEND',b'')
 assert png_rgba(q)==([2,2],first+twice)
 for bad in (p[:-1],p[:18]+bytes((p[18]^1,))+p[19:],p+b'garbage'):
  try:png_rgba(bad)
  except (AssertionError,zlib.error):pass
  else:raise AssertionError('corrupt PNG accepted')
 print('Pure R72 independent PNG decoder positive filters and three exact negatives; no actual package claim.')

def source_route(root):
 G=lambda *x:subprocess.check_output(['git','-C',str(root),*x]);names=set(G('ls-files','-z').decode().split('\0'))-{''}
 for path,sha in ((STRICT,STRICT_SHA),(KNOWN,KNOWN_SHA)):
  assert path in names and H((root/path).read_bytes())==H(G('show','HEAD:'+path))==sha,path
 readme=(root/'README.md').read_text();run=readme.split('## Run it',1)[1].split('## Use it from Rust',1)[0]
 link=bool(re.search(r'\]\(docs/FIRST_LOCAL_GLB\.md(?:#[^)]+)?\)',run));guide=GUIDE in names and (root/GUIDE).is_file();preview=PREVIEW in names and (root/PREVIEW).is_file()
 if guide:
  s=(root/GUIDE).read_text();assert all(x in s for x in ('python3 scripts/npm_consumer.py --out dist/npm','npm install --offline --ignore-scripts --no-audit --no-fund','node bridge-import.mjs ./bridge.glb bridge-output','node preview-glb.mjs your-model.glb preview-output','@tria-rs/web/gpu'))
  assert not re.search(r'npm install\s+@tria-rs/web\b',s)
 return {'readmeRunItLink':link,'compactGuide':guide,'completeGenericPreview':preview,'strictBridge':{'script':STRICT_SHA,'fixture':KNOWN_SHA},'targetPassed':link and guide and preview}

def package_inventory(archive,report):
 r=strict(report.read_bytes());b=archive.read_bytes();assert r['archive']==archive.name=='tria-rs-web-1.0.0.tgz' and r['name']=='@tria-rs/web' and r['version']=='1.0.0'
 assert (r['archiveBytes'],r['archiveSha256'])==(len(b),H(b));expected={x['path']:{k:x[k] for k in ('bytes','sha256')} for x in r['files']};assert len(expected)==len(r['files'])==70
 with tarfile.open(fileobj=BytesIO(b),mode='r:gz') as t:
  found={}
  for m in t:
   p=PurePosixPath(m.name);assert m.isfile() and not m.issym() and not m.islnk() and not p.is_absolute() and '..' not in p.parts and p.parts[0]=='package' and len(p.parts)>1
   n=PurePosixPath(*p.parts[1:]).as_posix();assert n not in found;v=t.extractfile(m).read();assert len(v)==m.size;found[n]=pair(v)
 assert expected==found and r['unpackedBytes']==sum(x['bytes'] for x in found.values())
 wasm=found['wasm/tria_wasm_gpu_bg.wasm'];assert wasm=={k:r['wasm']['gpu'][k] for k in ('bytes','sha256')}
 assert found['wasm/tria_wasm_bg.wasm']=={k:r['wasm']['cpu'][k] for k in ('bytes','sha256')}
 assert 'firstCpuWitness' in r and 'ribbonWitness' in r
 return found,wasm

def installed(root,expected):
 assert root.resolve()==root and root.is_dir();rows={}
 for p in root.rglob('*'):
  s=p.lstat();assert not stat.S_ISLNK(s.st_mode)
  if stat.S_ISDIR(s.st_mode):continue
  assert stat.S_ISREG(s.st_mode);rows[p.relative_to(root).as_posix()]=pair(p.read_bytes())
 assert rows==expected
 return H(json.dumps(rows,sort_keys=True,separators=(',',':')).encode())

def invoke(cmd,cwd,env,logs,name):
 q=subprocess.run(cmd,cwd=cwd,env=env,capture_output=True,timeout=240)
 for suffix,b in [('stdout',q.stdout),('stderr',q.stderr),('exit',f'{q.returncode}\n'.encode())]:
  p=logs/f'{name}.{suffix}';assert not p.exists();p.write_bytes(b)
 return q

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--self-test',action='store_true');p.add_argument('--source-only',action='store_true');p.add_argument('--expect',choices=('old','desired'));p.add_argument('--repo',type=Path);p.add_argument('--archive',type=Path);p.add_argument('--report',type=Path);p.add_argument('--archive-sha');p.add_argument('--report-sha');p.add_argument('--source-commit');p.add_argument('--source-tree');p.add_argument('--out',type=Path);a=p.parse_args()
 if a.self_test:pure();return 0
 assert a.repo and a.expect;root=a.repo.resolve();route=source_route(root);want=a.expect=='desired'
 assert (route['readmeRunItLink'],route['compactGuide'],route['completeGenericPreview'])==(want,want,want)
 if a.source_only:print(json.dumps({'scope':'Pure source discovery only, not native proof',**route},indent=2));return 0 if want else 1
 assert all(x is not None for x in (a.archive,a.report,a.archive_sha,a.report_sha,a.source_commit,a.source_tree,a.out))
 G=lambda *x:subprocess.check_output(['git','-C',str(root),*x]);assert G('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[a.source_commit,a.source_tree] and not G('status','--porcelain','--untracked-files=no')
 assert re.fullmatch('[0-9a-f]{40}',a.source_commit) and re.fullmatch('[0-9a-f]{40}',a.source_tree)
 for path in ('README.md',STRICT,KNOWN,PROBE,*(('docs/FIRST_LOCAL_GLB.md',PREVIEW) if want else ())):assert (root/path).read_bytes()==G('show','HEAD:'+path),path
 archive,report,out=a.archive.resolve(),a.report.resolve(),a.out.resolve();assert archive.is_file() and report.is_file() and not out.exists()
 assert H(archive.read_bytes())==a.archive_sha and H(report.read_bytes())==a.report_sha
 expected,wasm=package_inventory(archive,report);out.mkdir();logs=out/'logs';logs.mkdir();reference=out/'reference'
 env=os.environ.copy();env['NODE_PATH']='';env['npm_config_offline']='true';env['npm_config_audit']='false';env['npm_config_fund']='false';env.pop('NODE_OPTIONS',None)
 try:
  with TemporaryDirectory(dir=out,prefix='cleanroom-') as temp:
   consumer=Path(temp).resolve();(consumer/'package.json').write_text('{"name":"tria-r72-cleanroom","version":"1.0.0","private":true,"type":"module"}\n')
   q=invoke(['npm','install','--offline','--ignore-scripts','--no-audit','--no-fund','--no-package-lock',str(archive)],consumer,env,logs,'install');assert q.returncode==0,(q.stdout,q.stderr)
   pkg=consumer/'node_modules/@tria-rs/web';pre=installed(pkg,expected)
   # Deliberately fail if ordinary Node network entry points are called.
   # This is an actual process-level preload, not an OS-level firewall claim.
   deny=consumer/'deny-network.mjs';deny.write_text("import net from 'node:net';import dns from 'node:dns';import {syncBuiltinESMExports} from 'node:module';const deny=()=>{throw new Error('R72_UNEXPECTED_NETWORK')};globalThis.fetch=deny;net.Socket.prototype.connect=deny;dns.lookup=deny;syncBuiltinESMExports();\n")
   node=['node','--import',str(deny)]
   for src,dest in ((STRICT,'bridge-import.mjs'),(KNOWN,'bridge.glb'),(PROBE,'native-reference.mjs')):shutil.copyfile(root/src,consumer/dest);assert (consumer/dest).read_bytes()==(root/src).read_bytes()
   seed=out/'strict-bridge';q=invoke(node+['bridge-import.mjs','bridge.glb',str(seed)],consumer,env,logs,'strict-bridge');assert q.returncode==0 and not q.stderr
   b=strict((seed/'witness.json').read_bytes());assert b['backend']=='cpu' and b['viewport']==VIEW and b['glbSha256']==KNOWN_SHA and b['wasmSha256']==wasm['sha256'] and b['pixelRgba']==[0,0,255,255] and b['hit']=={'node':'BridgeTriangle','primitive':{'kind':'triangle','index':0}}
   assert b['bounds']=={'min':[-.5,-.75,0],'max':[1.5,.75,0],'center':[.5,0,0],'size':[2,1.5,0]}
   png=(seed/'bridge.png').read_bytes();dims,rgba=png_rgba(png);assert dims==VIEW and H(png)==b['pngSha256'] and H(rgba)==b['rgbaSha256']
   q=invoke(node+['native-reference.mjs','bridge.glb',str(reference)],consumer,env,logs,'native-reference');assert q.returncode==0 and not q.stderr,(q.stdout,q.stderr)
   native=strict((reference/'reference.json').read_bytes());assert native['backend']=='cpu' and native['wasm']==wasm and native['viewport']==VIEW and len(native['rows'])==4
   assert [x['name'] for x in native['rows']]==['bridge','bridge','own','own'] and [x['run'] for x in native['rows']]==[1,2,1,2]
   for r in native['rows']:
    png=(reference/f"{r['name']}-{r['run']}.png").read_bytes();raw=(reference/f"{r['name']}-{r['run']}.rgba").read_bytes();assert pair(png)==r['png'] and pair(raw)==r['rgba'] and png_rgba(png)==(VIEW,raw)
   own=reference/'fixtures/own.glb';assert H(own.read_bytes())=='28dfd25d41de12287b731203f607d08f12c6f43cc1a5d0dda8f6378f6f76208f'
   bad_output=out/'strict-reject-own';q=invoke(node+['bridge-import.mjs',str(own),str(bad_output)],consumer,env,logs,'strict-reject-own');assert q.returncode!=0 and not bad_output.exists() and not q.stdout and b'THREE.GLTFExporter r188' in q.stderr and b'Tria R72 independently authored analytic quad fixture' in q.stderr
   # Existing strict bridge's rejection is a healthy fixture boundary, not
   # the engine's lack of generic GLB support; native reference proved generic.
   success=[];denied=[]
   if want:
    shutil.copyfile(root/PREVIEW,consumer/'preview-glb.mjs')
    for n,path in [('bridge',consumer/'bridge.glb'),('own',own)]:
     for run in (1,2):
      target=out/f'preview-{n}-{run}';q=invoke(node+['preview-glb.mjs',str(path),str(target)],consumer,env,logs,f'preview-{n}-{run}');assert q.returncode==0 and not q.stderr,(q.stdout,q.stderr)
      assert {x.name for x in target.iterdir()}=={'preview.png','witness.json'}
      w=strict((target/'witness.json').read_bytes());r=next(x for x in native['rows'] if x['name']==n and x['run']==run)
      png=(target/'preview.png').read_bytes();dims,rgba=png_rgba(png);assert dims==VIEW and pair(png)==r['png'] and pair(rgba)==r['rgba'] and png==(reference/f'{n}-{run}.png').read_bytes() and rgba==(reference/f'{n}-{run}.rgba').read_bytes()
      assert w['schema']==WITNESS and w['backend']=='cpu' and w['wasmSha256']==wasm['sha256'] and w['viewport']==VIEW and w['input']==r['input'] and w['bounds']==r['bounds'] and w['warnings']==r['warnings'] and w['clips']==r['clips'] and w['changedPixels']==r['changedPixels'] and w['rgbaSha256']==r['rgba']['sha256'] and w['pngSha256']==r['png']['sha256']
      success.append({'name':n,'run':run,'witness':pair((target/'witness.json').read_bytes()),'png':pair(png),'rgba':pair(rgba),'fullIndependentBytesExact':True})
    for n,inp,code in [('missing',reference/'fixtures/missing.glb','GLB_READ'),('malformed',reference/'fixtures/bad.glb','GLB_FORMAT'),('truncated',reference/'fixtures/truncated.glb','GLB_FORMAT'),('oversize',reference/'fixtures/oversize.glb','GLB_SIZE'),('external',reference/'fixtures/external.glb','GLB_IMPORT'),('empty',reference/'fixtures/empty.glb','GLB_EMPTY'),('blank',reference/'fixtures/blank.glb','GLB_BLANK')]:
     dst=out/f'denied-{n}';q=invoke(node+['preview-glb.mjs',str(inp),str(dst)],consumer,env,logs,f'denied-{n}');assert q.returncode!=0 and not dst.exists() and not q.stdout and code.encode() in q.stderr and b'R72_UNEXPECTED_NETWORK' not in q.stderr,(n,q.stdout,q.stderr)
     denied.append({'case':n,'code':code,'exit':q.returncode,'noOutput':True,'diagnostic':q.stderr.decode(errors='replace').strip()})
    dst=out/'denied-existing';dst.mkdir();sentinels={'preview.png':b'original PNG sentinel','witness.json':b'original JSON sentinel','keep.me':b'keep unchanged'}
    for n,x in sentinels.items():(dst/n).write_bytes(x)
    q=invoke(node+['preview-glb.mjs',str(own),str(dst)],consumer,env,logs,'denied-existing');assert q.returncode!=0 and not q.stdout and b'OUTPUT_EXISTS' in q.stderr and {f.name:f.read_bytes() for f in dst.iterdir()}==sentinels
    denied.append({'case':'existing','code':'OUTPUT_EXISTS','exit':q.returncode,'sentinelsExact':True,'diagnostic':q.stderr.decode(errors='replace').strip()})
   else:assert not (consumer/'preview-glb.mjs').exists()
   post=installed(pkg,expected);assert pre==post;assert all(b'R72_UNEXPECTED_NETWORK' not in f.read_bytes() for f in logs.glob('*.stderr'))
  result={'scope':'Actual clean-room installed CPU GLB adoption; strict blue bridge unchanged, independent analytic user quad capability, no registry or hardware claim','source':{'commit':a.source_commit,'tree':a.source_tree},'archive':pair(archive.read_bytes()),'report':pair(report.read_bytes()),'installedMembers':70,'inventoryBefore':pre,'inventoryAfter':post,'sourceDiscovery':route,'knownStrictBridge':b,'nativeReference':native,'healthyStrictRejectedDifferentFixture':True,'previewSuccess':success,'denials':denied,'targetPassed':want,'classification':'observed_complete_local_glb_journey' if want else 'confirmed_guarded_old_local_glb_route_absence'}
  raw=json.dumps(result,indent=2)+'\n';(out/'receipt.json').write_text(raw);print(raw,end='');return 0 if want else 1
 except BaseException as exc:
  (out/'failure.json').write_text(json.dumps({'scope':'setup or guard failure, not admitted','type':type(exc).__name__,'message':str(exc)},indent=2)+'\n');raise
if __name__=='__main__':sys.exit(main())
