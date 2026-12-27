"""Strict R79 actual CPU and genuine native-fenced WebGL2 post-processing request/effect disclosure."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys,zlib
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual Studio CPU and genuine fenced WebGL2 requested/effective post capability; no WebGPU or physical-GPU claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r79_post_capability_tests.rs','scripts/r79-studio-post-capability/post-browser.cjs','scripts/r79-studio-post-capability/verify-post.py','scripts/browser-launch.cjs','scripts/studio-gpu-fence.cjs','scripts/browser-evidence.cjs')
def strict(raw):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d;d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def provenance(a,d):
 T,B,P=(x.resolve() for x in (a.test_source,a.build_source,a.pages))
 G=lambda r,*x:subprocess.check_output(['git','-C',str(r),*x])
 tc,tt=G(T,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();bc,bt=G(B,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 assert not G(T,'status','--porcelain','--untracked-files=no') and not G(B,'status','--porcelain','--untracked-files=no')
 assert all(re.fullmatch('[0-9a-f]{40}',x) for x in (tc,tt,bc,bt))
 s=d['source'];assert (s['commit'],s['tree'],s['buildCommit'],s['buildTree'])==(tc,tt,bc,bt)
 assert type(s['runId']) is int and s['runId']>0 and type(s['attempt']) is int and s['attempt']>0 and re.fullmatch('[A-Za-z0-9_-]+',s['job'])
 assert set(s['files'])==set(NATIVE+TEST)
 for n in NATIVE+TEST:
  r=B if n in NATIVE else T;b=(r/n).read_bytes()
  assert pair(b)==s['files'][n] and b==G(r,'show','HEAD:'+n),n
 studio=(P/'studio/index.html').read_bytes();bb=a.binding.read_bytes();b=strict(bb)
 assert b['schema']=='tria-build-input-binding-v1' and b['kind']=='studio' and b['mode']=='fresh_build' and len(studio)<=8*1024*1024
 files=b['inputs']['files'];assert H(json.dumps(dict(sorted(files.items())),separators=(',',':')).encode())==b['inputs']['sha256']
 for n,h in files.items():assert H(G(B,'show','HEAD:'+n))==H((B/n).read_bytes())==h,n
 assert b['outputs']=={'dist/Tria-Studio.html':H(studio)}
 m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",studio);assert m
 wasm=gzip.decompress(base64.b64decode(m[1],validate=True));assert len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0' and H(wasm)==b['embedded_wasm_sha256']
 built={**pair(studio),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(files),'inputSha256':b['inputs']['sha256']};assert built==s['built']
 ob=a.origin.read_bytes();assert H(ob)==a.expected_origin_sha and pair(ob)==s['origin'];o=strict(ob)
 assert o['schema']=='tria-r79-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'



FLAGS=('taa_enabled','ssr_enabled','volumetric_fog_enabled')
IDS=('pp-taa','pp-ssr','pp-volfog')
NATIVE_ROWS=('before','taa','all-requested','exposure-low','exposure-restored','all-off')
NATIVE_EXPECTED=(([False,False,False],1.05),([True,False,False],1.05),([True,True,True],1.05),([True,True,True],.2),([True,True,True],1.05),([False,False,False],1.05))
NATIVE_ORACLE={'schema':'tria-r79-native-post-capability-v1','scene':'physical-pbr-matrix','viewport':[128,96],'cpuFallbackOnly':True,'rows':list(NATIVE_ROWS),'advancedFlagsStored':True,'advancedFullCpuFramesEqual':True,'exposureChangesFullCpuFrame':True,'exactRestore':True}
CPU_ROWS=('before','request-0','request-1','request-2','exposure-low','exposure-restored','off-2','off-1','off-0')
CPU_EXPECTED=(([False,False,False],1.05),([True,False,False],1.05),([True,True,False],1.05),([True,True,True],1.05),([True,True,True],.2),([True,True,True],1.05),([True,True,False],1.05),([True,False,False],1.05),([False,False,False],1.05))
GPU_ROWS=('gpu-before','cpu-before','request-0','request-1','request-2','gpu-requested','cpu-restored')
GPU_EXPECTED=(([False,False,False],1.05),([False,False,False],1.05),([True,False,False],1.05),([True,True,False],1.05),([True,True,True],1.05),([True,True,True],1.05),([True,True,True],1.05))
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'))
def exact(a,b):assert canonical(a)==canonical(b)
def png_rgba(b):
 # Decode all actual composited pixels (no sample inference; no raw GPU readback claim).
 assert b[:8]==b'\x89PNG\r\n\x1a\n';i=8;shape=None;chunks=[];ended=False
 while i<len(b):
  assert i+12<=len(b);n,k=struct.unpack_from('>I4s',b,i);assert i+12+n<=len(b)
  v=b[i+8:i+8+n];assert struct.unpack_from('>I',b,i+8+n)[0]==zlib.crc32(k+v)&0xffffffff;i+=12+n
  if k==b'IHDR':
   assert shape is None and len(v)==13;w,h,d,c,comp,filt,inter=struct.unpack('>IIBBBBB',v)
   assert 0<w and 0<h and w*h<=16777216 and d==8 and c in (2,6) and comp==filt==inter==0
   shape=(w,h,3 if c==2 else 4)
  elif k==b'IDAT':assert shape is not None;chunks.append(v)
  elif k==b'IEND':assert v==b'' and i==len(b);ended=True;break
 assert ended and chunks and shape is not None
 w,h,c=shape;stride=w*c;limit=h*(stride+1)
 d=zlib.decompressobj();raw=d.decompress(b''.join(chunks),limit+1)
 assert len(raw)==limit and d.eof and not d.unused_data and not d.unconsumed_tail
 prev=bytearray(stride);out=bytearray();p=0
 for _ in range(h):
  f=raw[p];p+=1;assert f in range(5);row=bytearray(raw[p:p+stride]);p+=stride
  if f:
   for j in range(stride):
    l=row[j-c] if j>=c else 0;up=prev[j];ul=prev[j-c] if j>=c else 0
    if f==1:adj=l
    elif f==2:adj=up
    elif f==3:adj=(l+up)//2
    else:
     q=l+up-ul;pa,pb,pc=abs(q-l),abs(q-up),abs(q-ul);adj=l if pa<=pb and pa<=pc else up if pb<=pc else ul
    row[j]=(row[j]+adj)&255
  if c==4:out+=row
  else:
   for j in range(0,stride,3):out+=row[j:j+3]+b'\xff'
  prev=row
 return (w,h),bytes(out)
def doc(raw,flags,exposure,physical):
 d=strict(raw);assert d['version']=='1.0.0' and d['time']==0 and len(d['nodes'])>0
 q=d['post_process'];assert all(type(q[f]) is bool for f in FLAGS);assert [q[f] for f in FLAGS]==flags
 assert type(q['exposure']) in (int,float) and q['exposure']==exposure
 assert type(d['camera']['aspect']) in (int,float) and abs(d['camera']['aspect']-physical[0]/physical[1])<1e-6
 return d
def inverse(d,cross=False):
 x=copy.deepcopy(d)
 for f in FLAGS:x['post_process'][f]=False
 x['post_process']['exposure']=1.05
 if cross:del x['camera']['aspect']
 return x
def native(a,d):
 o=(a.oracle/'oracle.json').read_bytes();assert H(o)==a.expected_oracle_sha and pair(o)==d['oracle'] and strict(o)==NATIVE_ORACLE
 r=a.native_origin.read_bytes();assert H(r)==a.expected_native_origin_sha;n=strict(r)
 assert n['schema']=='tria-r79-native-post-origin-v1' and n['mode']=='fresh_for_observation' and n['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and n['nativeExit']==0 and n['oracle']==pair(o)
 assert n['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 names={f'{name}.{x}' for name in NATIVE_ROWS for x in ('rgba','json')}|{'oracle.json'}
 assert len(names)==13 and {p.name for p in a.oracle.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in a.oracle.iterdir())
 raw={k:(a.oracle/k).read_bytes() for k in names};assert n['files']=={k:pair(v) for k,v in raw.items()}
 base=doc(raw['before.json'],[False]*3,1.05,(128,96))
 for k,(flags,exp) in zip(NATIVE_ROWS,NATIVE_EXPECTED,strict=True):
  b=raw[k+'.rgba'];healthy_pixels(b,128,96);d=doc(raw[k+'.json'],flags,exp,(128,96));exact(inverse(d),base)
  if k=='exposure-low':assert b!=raw['before.rgba']
  else:assert b==raw['before.rgba']
 assert raw['all-requested.json']==raw['exposure-restored.json'] and raw['all-off.json']==raw['before.json']
 return {'files':len(raw),'completeCpuRgba':6,'nativeRequestsRetained':True,'exposurePositiveExactRestore':True}
def status(s,want):
 assert s['scene']==1 and s['t']==0 and s['playing'] is s['busy'] is s['undo'] is s['redo'] is False and s['selected']=='' and len(s['tree'])>0 and s['tab']=='tab-inspector'
 assert s['address']['path']=='/tria-rs/studio/' and s['address']['search']=='?scene=physical-pbr-matrix&keep=opaque%20value' and s['address']['navigation']==1
 assert type(s['address']['timeOrigin']) in (float,int) and isfinite(s['address']['timeOrigin']) and s['address']['timeOrigin']>0
 assert s['active']['scrollWidth']<=s['active']['viewport'][0]+1
 assert [x['id'] for x in s['checks']]==list(IDS)
 for q,label in zip(s['checks'],('TAA','SSR','Froxel'),strict=True):assert q['type']=='checkbox' and type(q['checked']) is bool and q['disabled'] is False and len(q['labels'])==1 and label in q['labels'][0]
 assert s['exposureLabel']==f"{s['exposure']:.2f}"
 route='cpu' if s['canvas']=='cpu' else 'webgl2';assert (s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu') if route=='cpu' else (s['canvas']=='gpu' and s['backend'].startswith('WebGL2') and s['gpuTier']=='webgl2' and s['gpuState']=='Ready' and s['engine']=='auto')
 if not want:
  assert s['group'] is None and all(q['associated'] is None and q['id']+'-support' not in q['describedBy'] for q in s['checks']);return
 grp=s['group'];assert grp and grp['role']=='status' and grp['live']=='polite' and grp['atomic']=='true' and grp['route']==route and grp['hidden'] is False and grp['visible'] is True and grp['text']
 for i,q in enumerate(s['checks']):
  d=q['associated'];assert d and d['id']==q['id']+'-support' and d['id'] in q['describedBy'] and d['text'] and all(type(x) in (int,float) and isfinite(x) and x>0 for x in d['rect'])
  cap='fallback' if route=='webgl2' and i==2 else 'unavailable'
  assert d['capability']==cap and d['requested']==str(q['checked']).lower() and d['effective']==(cap if q['checked'] else 'off')
  assert re.search('CPU' if route=='cpu' else 'WebGL2',d['text'],re.I)
  assert re.search('fallback|approximate' if cap=='fallback' else 'not (rendered|available|supported)|unavailable|bypassed',d['text'],re.I)
  assert re.search('requested' if q['checked'] else 'off|not requested',d['text'],re.I)
  if cap=='fallback':assert re.search('fog',d['text'],re.I)
def stable(a,b,cross=False):
 for k in ('scene','t','yaw','pitch','zoom','playing','busy','tree','selected','undo','redo','address','tone'):exact(a[k],b[k])
 if not cross:
  for k in ('backend','engine','canvas','physical'):exact(a[k],b[k])
def focus(s,id):
 assert s['id']==id and s['focusVisible'] is s['documentHasFocus'] is True
 r=s['rect'];w,h=s['viewport'];assert 0<r['w']<=w and 0<r['h']<=h and r['x']>=-1 and r['y']>=-1 and r['x']+r['w']<=w+1 and r['y']+r['h']<=h+1
def evidence_file(a,ref,name,seen):
 assert ref['file']==name and PurePosixPath(name).name==name and name not in seen;seen.add(name)
 p=a.evidence/name;assert p.is_file() and not p.is_symlink();raw=p.read_bytes();assert pair(raw)=={k:ref[k] for k in ('bytes','sha256')}
 return raw
def retry_records(ev,refs,name):
 assert type(ev['captureAttempts']) is int and 1<=ev['captureAttempts']<=3 and len(ev['rejectedCaptures'])==ev['captureAttempts']-1
 assert len(refs)<=ev['captureAttempts']-1
 indexed={}
 for ref in refs:
  m=re.fullmatch(re.escape(name)+r'-attempt([12])\.png',ref['file']);assert m
  i=int(m[1]);assert i<ev['captureAttempts'] and i not in indexed
  indexed[i]=ref
 for i,row in enumerate(ev['rejectedCaptures'],1):
  assert isinstance(row['reason'],str) and row['reason'].strip()
  if 'sha256' in row:
   assert i in indexed and re.fullmatch('[0-9a-f]{64}',row['sha256']) and indexed[i]['sha256']==row['sha256']

def capture(a,row,prefix,want,req,exp,seen):
 c=row['capture'];s=c['state'];status(s,want);assert [q['checked'] for q in s['checks']]==req and s['exposure']==exp
 name=prefix+'-'+row['name'];px=c['pixels'];raw=evidence_file(a,px,name+('.rgba' if s['canvas']=='cpu' else '.png'),seen)
 assert type(s['serial']) is int and s['serial']>0
 if s['canvas']=='cpu':
  assert s['physical']==[px['w'],px['h']] and s['serial']==px['serial'];healthy_pixels(raw,px['w'],px['h'])
 else:
  (w,h),rgba=png_rgba(raw);healthy_pixels(rgba,w,h)
  ev=px['actual'];f=ev['gpuFence'];assert f['kind']=='webgl2' and f['serial']==ev['renderSerial']==s['serial'] and type(f['ms']) in (int,float) and isfinite(f['ms']) and f['ms']>=0
  st=ev['canvasState'];assert st['id']=='gpu' and st['backend']==s['backend'] and st['scene']=='1' and st['serial']==s['serial'] and st['hidden'] is False and st['physical']==s['physical']
  assert abs(w-st['rect'][0])<=1 and abs(h-st['rect'][1])<=1 and [w,h]==[ev['width'],ev['height']] and ev['sha256']==H(raw)
  retry_records(ev,px['rejected'],name)
  for ref in px['rejected']:
   rejected=evidence_file(a,ref,ref['file'],seen);png_rgba(rejected)
 b=evidence_file(a,c['document'],name+'.json',seen);d=doc(b,req,exp,s['physical'])
 return s,raw,b,d
def verify(a,d):
 assert d['schema']=='tria-r79-studio-post-capability-v1' and d['scope']==SCOPE and d['signals']=={'errors':[],'external':[],'http':[]} and d['playwright']=='1.62.1' and re.fullmatch(r'\d+(?:\.\d+){3}',d['browser'])
 want=a.expect=='desired';assert d['targetPassed'] is want and a.runner_exit.read_text().strip()==('0' if want else '1')
 built=provenance(a,d);nr=native(a,d);seen=set();views=[]
 for l,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert (l['view'],l['w'],l['h'],l['want'],l['downloads'])==(view,w,h,want,0)
  assert [r['name'] for r in l['rows']]==list(CPU_ROWS)
  captures=[capture(a,r,view,want,*v,seen) for r,v in zip(l['rows'],CPU_EXPECTED,strict=True)]
  s0,p0,b0,d0=captures[0];assert s0['address']['hash']=='#cpu'
  for i,(s,p,b,docv) in enumerate(captures):
   stable(s0,s);exact(inverse(docv),d0)
   if i:assert s['serial']>captures[i-1][0]['serial']
   assert p!=p0 if i==4 else p==p0
  for i,j in ((1,0),(2,1),(3,2),(6,2),(7,1),(8,0)):
   q=l['rows'][i]['action'];assert q['id']==IDS[j] and q['activation']==('touch' if view=='mobile' else 'keyboard')
   if view=='desktop':
    focus(q['after'],IDS[j]);focus(captures[i][0]['active'],IDS[j])
  for i in (4,5):focus(captures[i][0]['active'],'pp-exp')
  assert captures[3][2]==captures[5][2] and captures[8][2]==b0
  views.append({'view':view,'completeCpuRgba':9,'advancedRequestsUnchangedPixels':True,'positiveExposureExactRestore':True,'actualControls':6,'targetObserved':want})
 g=d['gpu'];assert (g['view'],g['w'],g['h'],g['want'],g['downloads'])==('webgl2',1280,937,want,0)
 assert g['headless'] is True and g['mode']=='headless' and g['profile']=='default' and '--use-angle=swiftshader' in g['args'] and re.fullmatch(r'\d+(?:\.\d+){3}',g['browser'])
 assert set(g['adapter'])=={'version','renderer','unmaskedRenderer'} and re.search('WebGL 2',g['adapter']['version']) and g['adapter']['renderer'] and re.search('SwiftShader',g['adapter']['unmaskedRenderer'],re.I)
 assert [r['name'] for r in g['rows']]==list(GPU_ROWS)
 c=[capture(a,r,'webgl2',want,*v,seen) for r,v in zip(g['rows'],GPU_EXPECTED,strict=True)]
 assert [x[0]['canvas'] for x in c]==['gpu','cpu','cpu','cpu','cpu','gpu','cpu']
 assert c[0][0]['address']['hash']=='#webgl2'
 for i,(s,p,b,docv) in enumerate(c):
  stable(c[0][0],s,cross=True);exact(inverse(docv,True),inverse(c[0][3],True))
  if i:assert s['serial']>c[i-1][0]['serial']
 for i in (2,3,4,6):
  stable(c[1][0],c[i][0]);assert c[i][1]==c[1][1];exact(inverse(c[i][3]),c[1][3])
 for i,j in ((2,0),(3,1),(4,2)):
  q=g['rows'][i]['action'];assert q['id']==IDS[j] and q['activation']=='keyboard';focus(q['after'],IDS[j]);focus(c[i][0]['active'],IDS[j])
 assert c[4][2]==c[6][2] and c[0][0]['gpuTier']==c[5][0]['gpuTier']=='webgl2';stable(c[0][0],c[5][0]);exact(inverse(c[5][3]),c[0][3])
 for i in (1,5):assert g['rows'][i]['focus']['id']=='engine'
 assert len(d['noJs'])==2
 for no,(view,w,h) in zip(d['noJs'],VIEWS,strict=True):
  assert (no['view'],no['w'],no['h'])==(view,w,h) and no['groupCount']==int(want) and no['scopeIds']==[int(want)]*3 and no['hidden'] is True and no['route'] is None and no['backend']=='Loading Rust/WASM…'
 rejected=sum(len(g['rows'][i]['capture']['pixels']['rejected']) for i in (0,5))
 assert len(seen)==50+rejected and 0<=rejected<=4 and {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file() and not p.is_symlink() for p in a.evidence.iterdir())
 return {'classification':'observed_truthful_post_capabilities' if want else 'observed_missing_requested_effective_disclosure','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'gpu':{'backend':'genuine native-fenced software WebGL2','fencedCompositedPng':2,'adapter':g['adapter'],'completeCpuRgba':5,'sameRequestNativeDocuments':True,'backendSwitchPreservedRequest':True,'cpuFallbackExactPixels':True,'targetObserved':want,'noWebGpuOrPhysicalGpuClaim':True},'noJs':2,'actualTargetLanes':3,'browserEvidenceFiles':len(seen)}
def self_test():
 assert NATIVE_EXPECTED[0]==NATIVE_EXPECTED[-1]
 for w,h,b in ((2,2,b'\0'*16),(2,2,b'\0'*12),(0,1,b'')):
  try:healthy_pixels(b,w,h)
  except AssertionError:continue
  raise AssertionError('bad CPU pixels admitted')
 def chunk(k,v):return struct.pack('>I',len(v))+k+v+struct.pack('>I',zlib.crc32(k+v)&0xffffffff)
 raw=b'\xff\0\0\xff\0\0\xff\xff'
 p=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',2,1,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b'\0'+raw))+chunk(b'IEND',b'')
 assert png_rgba(p)==((2,1),raw)
 for bad in (p[:-1],p[:18]+bytes((p[18]^1,))+p[19:],p+b'garbage'):
  try:png_rgba(bad)
  except (AssertionError,zlib.error):continue
  raise AssertionError('bad PNG admitted')
 sample={'version':'1.0.0','time':0,'nodes':[{}],'camera':{'aspect':1.0},'post_process':{**dict.fromkeys(FLAGS,False),'exposure':1.05}}
 assert doc(json.dumps(sample).encode(),[False]*3,1.05,(1,1))==sample
 for flag in FLAGS:
  d=copy.deepcopy(sample);d['post_process'][flag]=0
  try:doc(json.dumps(d).encode(),[False]*3,1.05,(1,1))
  except AssertionError:continue
  raise AssertionError('numeric requested flag admitted')
 def scope_sample(route,requested):
  cpu=route=='cpu'
  checks=[]
  for i,(ident,label) in enumerate(zip(IDS,('TAA','SSR','Froxel'),strict=True)):
   cap='fallback' if not cpu and i==2 else 'unavailable'
   text=('CPU' if cpu else 'WebGL2')+(': requested ' if requested else ': off ')+('approximate fog fallback' if cap=='fallback' else 'not rendered')
   checks.append({'id':ident,'type':'checkbox','checked':requested,'disabled':False,'labels':[label],'describedBy':[ident+'-support'],'associated':{'id':ident+'-support','text':text,'rect':[20,20],'capability':cap,'requested':str(requested).lower(),'effective':cap if requested else 'off'}})
  return {'scene':1,'t':0,'playing':False,'busy':False,'undo':False,'redo':False,'selected':'','tree':[{}],'tab':'tab-inspector','address':{'path':'/tria-rs/studio/','search':'?scene=physical-pbr-matrix&keep=opaque%20value','navigation':1,'timeOrigin':1.5},'active':{'scrollWidth':390,'viewport':[390,844]},'checks':checks,'exposure':1.05,'exposureLabel':'1.05','canvas':'cpu' if cpu else 'gpu','backend':'CPU · Rust/WASM' if cpu else 'WebGL2 · GLES','engine':'cpu' if cpu else 'auto','gpuTier':None if cpu else 'webgl2','gpuState':'Ready','group':{'role':'status','live':'polite','atomic':'true','route':route,'hidden':False,'visible':True,'text':'scope'}}
 for route in ('cpu','webgl2'):
  for requested in (False,True):status(scope_sample(route,requested),True)
 good=scope_sample('webgl2',True)
 mutations=(('group','route','cpu'),('group','hidden',True),('checks',0,'checked',False),('checks',1,'describedBy',[]),('checks',2,'associated','capability','unavailable'),('checks',0,'associated','effective','active'),('checks',1,'associated','requested','false'))
 for *keys,value in mutations:
  d=copy.deepcopy(good);q=d
  for k in keys[:-1]:q=q[k]
  q[keys[-1]]=value
  try:status(d,True)
  except AssertionError:continue
  raise AssertionError('false requested/effective capability admitted')
 valid_retry={'captureAttempts':3,'rejectedCaptures':[{'reason':'completed screenshot failed score','sha256':'a'*64},{'reason':'pre-screenshot fence failure'}]}
 refs=[{'file':'gpu-attempt1.png','sha256':'a'*64}]
 retry_records(valid_retry,refs,'gpu')
 bads=[({'captureAttempts':3,'rejectedCaptures':[{'reason':'','sha256':'a'*64},{'reason':'pre-screenshot failure'}]},refs),(valid_retry,[{'file':'gpu-attempt1.png','sha256':'b'*64}]),(valid_retry,[])]
 for meta,files in bads:
  try:retry_records(meta,files,'gpu')
  except AssertionError:continue
  raise AssertionError('unbound rejected capture admitted')
 print('R79 parser-only: three invalid CPU buffers, three corrupt PNGs, three wrong typed native flags, seven false capability states and three malformed rejected capture records rejected; no actual runtime claim.')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
 for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence'):p.add_argument('--'+k,type=Path)
 for k in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+k)
 a=p.parse_args()
 if a.self_test:self_test()
 else:
  assert a.expect and all(getattr(a,k.replace('-','_')) is not None for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence','expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'))
  print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
