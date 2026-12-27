"""Strict R78 test-only Studio actual transform gizmo and native effective axes oracle."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual CPU Studio transform gizmo controls and requested/effective axes; no GPU or drag mutation claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r78_gizmo_controls_tests.rs','scripts/r78-studio-gizmo/gizmo-browser.cjs','scripts/r78-studio-gizmo/verify-gizmo.py')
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
 assert o['schema']=='tria-r78-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'



NAME='R78RotatedTriangle'
ASSET='r78-rotated.glb'
ROWS=[('initial',0),('selected-hidden',0),('translate-world',30),('translate-local',30),('rotate-local',192),('scale-world',30),('scale-local',30),('hidden-restored',0),('no-target',0),('invalid-target',0)]
DENIED=['hidden','no-target','invalid-target']
ORACLE={'schema':'tria-r78-native-gizmo-v1','name':NAME,'viewport':[128,96],'cpuFallbackOnly':True,'rows':[list(x) for x in ROWS],'denied':DENIED}
MODES=['Translate','Rotate','Scale']
SPACES=['World','Local']

def authored_glb(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON' and n%4==0 and 20+n+8<=len(b)
 j=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0' and z==80 and 28+n+z==len(b)
 data=b[28+n:];assert data==struct.pack('<18f3H',-.75,-.5,0,.75,-.5,0,0,.75,0,*([0,0,1]*3),0,1,2)+b'\0\0'
 assert j['asset']['version']=='2.0' and j['scene']==0 and j['scenes']==[{'nodes':[0]}] and j['nodes']==[{'name':NAME,'mesh':0,'rotation':[0,0,.6,.8]}]
 assert j['meshes']==[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1},'indices':2,'material':0}]}]
 assert j['buffers']==[{'byteLength':78}] and 'animations' not in j and 'skins' not in j and 'images' not in j
 assert j['bufferViews']==[{'buffer':0,'byteOffset':0,'byteLength':36,'target':34962},{'buffer':0,'byteOffset':36,'byteLength':36,'target':34962},{'buffer':0,'byteOffset':72,'byteLength':6,'target':34963}]
 assert [(x['bufferView'],x['componentType'],x['count'],x['type']) for x in j['accessors']]==[(0,5126,3,'VEC3'),(1,5126,3,'VEC3'),(2,5123,3,'SCALAR')]
 assert j['materials']==[{'pbrMetallicRoughness':{'baseColorFactor':[.3,.6,.9,1],'metallicFactor':0,'roughnessFactor':.8},'doubleSided':True}]
 return j

def lines(raw,count):
 assert type(count) is int and count in (0,30,192) and len(raw)==count*28
 v=list(struct.iter_unpack('<7f',raw));assert all(isfinite(x) for row in v for x in row)
 if count:
  seg=count//3
  colors=[struct.unpack('<4f',struct.pack('<4f',*x)) for x in [(0.95,.22,.22,1),(.22,.92,.28,1),(.24,.52,1,1)]]
  assert all(tuple(v[i][3:])==colors[i//seg] for i in range(count))
 return v

def axes(v):
 assert len(v)==30
 origins=[v[i][:3] for i in (0,10,20)];assert origins[0]==origins[1]==origins[2]
 dirs=[]
 for i in (0,10,20):
  d=[v[i+1][j]-v[i][j] for j in range(3)];length=sum(x*x for x in d)**.5;assert length>=.25-1e-6
  dirs.append([x/length for x in d])
 return dirs

def scene_doc(raw):
 d=strict(raw);nodes=d['nodes'];assert d['version']=='1.0.0' and len(nodes)==1
 n=nodes[0];assert n['name']==NAME and n['parent'] is None and n['visible'] is True and n['translation']==[0,0,0] and n['scale']==[1,1,1]
 rot=n['rotation'];assert len(rot)==4 and all(type(x) in (int,float) and isfinite(x) for x in rot)
 assert all(abs(a-b)<1e-6 for a,b in zip(rot,[0,0,.6,.8],strict=True))
 m=d['meshes'][n['mesh']];assert m.get('topology','triangles')=='triangles' and m['positions']==[-.75,-.5,0,.75,-.5,0,0,.75,0] and m['normals']==[0,0,1]*3 and m['indices']==[0,1,2]
 mat=d['materials'][n['material']];assert mat['base_color']==[.3,.6,.9,1] and mat['metallic']==0 and mat['roughness']==.8
 return d

def native(a,d):
 r=a.oracle.resolve();o=(r/'oracle.json').read_bytes();assert H(o)==a.expected_oracle_sha and pair(o)==d['oracle']
 oracle=strict(o);native_id=oracle['node'];fresh_id=oracle['freshNode'];assert type(native_id) is type(fresh_id) is int and 0<native_id<fresh_id<2**64-1 and oracle=={**ORACLE,'node':native_id,'freshNode':fresh_id}
 raw=a.native_origin.read_bytes();assert H(raw)==a.expected_native_origin_sha;n=strict(raw)
 assert n['schema']=='tria-r78-native-gizmo-origin-v1' and n['mode']=='fresh_for_observation' and n['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and n['nativeExit']==0 and n['oracle']==pair(o)
 assert n['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 names={f'{v}.{ext}' for v,_ in ROWS for ext in ('rgba','lines')}|{'oracle.json',ASSET,'document.json'}
 assert len(names)==23 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
 data={k:(r/k).read_bytes() for k in names};assert n['files']=={k:pair(v) for k,v in data.items()}
 assert pair(data[ASSET])==d['nativeAsset'];authored_glb(data[ASSET]);scene_doc(data['document.json'])
 batches={}
 for k,count in ROWS:
  healthy_pixels(data[k+'.rgba'],128,96);batches[k]=lines(data[k+'.lines'],count)
 rawpx=lambda k:data[k+'.rgba']
 assert rawpx('initial')==rawpx('no-target')==rawpx('invalid-target')
 assert rawpx('selected-hidden')==rawpx('hidden-restored')
 assert rawpx('scale-world')==rawpx('scale-local')!=rawpx('selected-hidden')
 assert rawpx('translate-world')!=rawpx('translate-local') and rawpx('rotate-local')!=rawpx('translate-local')
 assert data['scale-world.lines']==data['scale-local.lines']!=data['translate-local.lines']
 world=axes(batches['translate-world']);local=axes(batches['translate-local']);scale=axes(batches['scale-world'])
 assert world==[[1,0,0],[0,1,0],[0,0,1]]
 want=[[.28,.96,0],[-.96,.28,0],[0,0,1]]
 for actual in (local,scale):assert all(abs(x-y)<1e-5 for a,b in zip(actual,want,strict=True) for x,y in zip(a,b,strict=True))
 for i in (0,10,20):assert batches['translate-local'][i:i+2]==batches['scale-world'][i:i+2]
 return data,{'worldAxes':world,'localAxes':local,'scaleAxes':scale,'nativeDenials':DENIED,'nativeNodeIds':[native_id,fresh_id]}

STABLE=('scene','t','yaw','pitch','zoom','playing','busy','backend','engine','undo','redo','staticExport','address')
def stable(a,b,selection=True):
 assert all(type(a[k]) is type(b[k]) and a[k]==b[k] for k in STABLE)
 if selection:assert all(a[k]==b[k] for k in ('tree','nativeName','picked'))

def typed_native(n):
 assert isinstance(n,dict) and set(n)=={'mode','requestedSpace','effectiveSpace','visible','hasTarget'}
 assert n['mode'] in MODES and n['requestedSpace'] in SPACES and type(n['visible']) is bool and type(n['hasTarget']) is bool
 assert n['effectiveSpace']==('Local' if n['mode']=='Scale' else n['requestedSpace'])

def desired(s,mode,space,visible,target):
 n=s['native'];typed_native(n)
 assert n=={'mode':mode,'requestedSpace':space,'effectiveSpace':'Local' if mode=='Scale' else space,'visible':visible,'hasTarget':target}
 c=s['controls'];assert c['group'] is True and c['groupRole']=='group' and c['groupLabel']=='Transform gizmo' and c['ids']==[True]*3
 assert c['mode']==str(MODES.index(mode)) and c['requested']==str(SPACES.index(space)) and c['pressed']==str(visible).lower() and c['showDisabled'] is (not target)
 assert c['modeLabel']=='Transform mode' and c['spaceLabel']=='Requested axes' and c['showLabel']==('Hide gizmo' if visible else 'Show gizmo')
 assert c['modeOptions']==[[str(i),x] for i,x in enumerate(MODES)] and c['spaceOptions']==[[str(i),x] for i,x in enumerate(SPACES)]
 assert c['effectiveRole']=='status' and 'Effective axes: '+n['effectiveSpace'] in c['effective']
 if mode=='Scale':assert 'Scale always uses Local axes' in c['effective']
 if not target:assert re.search('select a node',c['effective'],re.I)

def absent(s):
 c=s['controls'];assert s['native'] is None and c['group'] is False and c['ids']==[False]*3 and c['effective'] is None
 assert c['mode'] is c['requested'] is c['pressed'] is None and c['modeOptions']==c['spaceOptions']==[]

def visible_focus(f,id):
 assert f['id']==id and f['focusVisible'] is f['documentHasFocus'] is True
 rect=f['rect'];w,h=f['viewport'];assert all(type(x) in (int,float) and isfinite(x) for x in rect.values())
 assert rect['w']>=44 and rect['h']>=44 and rect['x']>=-1 and rect['y']>=-1 and rect['x']+rect['w']<=w+1 and rect['y']+rect['h']<=h+1

def authored_root(s):
 assert len(s['tree'])==1;n=s['tree'][0];id=n['id']
 assert type(id) is int and 0<id<2**53 and n['name']==NAME and n['depth']==0 and n['visible'] is True and type(n['selected']) is bool
 return id

def check_capture(a,c,view,stem,selected,node_id,seen):
 s=c['state'];assert s['scene']==10 and s['playing'] is s['busy'] is False and s['t']==0 and s['yaw']==.45 and s['pitch']==.24 and s['zoom']==1
 assert s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu' and s['undo'] is s['redo'] is False and s['staticExport'] is True
 assert s['nativeName']==(NAME if selected else '') and s['picked']==(NAME if selected else '—')
 assert authored_root(s)==node_id and s['tree']==[{'id':node_id,'name':NAME,'depth':0,'visible':True,'selected':selected}]
 ad=s['address'];assert (ad['path'],ad['search'],ad['hash'],ad['navigation'])==('/tria-rs/studio/','?scene=gltf-pbr-gallery&keep=opaque%20value','#cpu',1)
 assert type(ad['history']) is int and ad['history']>=1 and type(ad['timeOrigin']) in (int,float) and isfinite(ad['timeOrigin']) and ad['timeOrigin']>0
 p,q=c['pixels'],c['document'];raw={}
 for ext,x in [('rgba',p),('json',q)]:
  f=f'{view}-{stem}.{ext}';assert x['file']==f and f not in seen;seen.add(f);b=(a.evidence/f).read_bytes();assert pair(b)=={k:x[k] for k in ('bytes','sha256')};raw[ext]=b
 assert type(s['serial']) is int and s['serial']>0 and p['serial']==s['serial'];healthy_pixels(raw['rgba'],p['w'],p['h']);scene_doc(raw['json'])
 return raw

def verify(a,d):
 built=provenance(a,d);data,basis=native(a,d)
 assert d['schema']=='tria-r78-studio-gizmo-v1' and d['scope']==SCOPE and d['playwright']=='1.62.1' and d['signals']=={'errors':[],'external':[],'http':[]}
 assert re.fullmatch(r'\d+\.\d+\.\d+\.\d+',d['browser'])
 want=a.expect=='desired';assert d['targetPassed'] is want and a.runner_exit.read_text().strip()==('0' if want else '1')
 assert len(d['lanes'])==len(d['noJs'])==2;seen=set();out=[]
 captures=[('initial','initial',False),('hidden','selected-hidden',True),('sw','scale-world',True),('sl','scale-local',True),('sw2','scale-world-repeat',True),('tw','translate-world',True),('tl','translate-local',True),('rl','rotate-local',True),('clear','no-target',False),('fresh','fresh-initial',False),('freshHidden','fresh-selected-hidden',True),('ft','fresh-translate',True)]
 for l,no,(view,w,h) in zip(d['lanes'],d['noJs'],VIEWS,strict=True):
  assert (l['view'],l['w'],l['h'],l['want'])==(view,w,h,want) and l['downloads']==0
  assert l['skip']['id']=='studio-skip-viewport' and l['skip']['focusVisible'] is l['skip']['documentHasFocus'] is True
  assert l['file']==l['refiles']==[{'name':ASSET,'bytes':len(data[ASSET])}]
  first_id=authored_root(l['initial']['state']);fresh_id=authored_root(l['fresh']['state']);assert fresh_id>first_id
  for f,id in ((l['selection'],first_id),(l['reselection'],fresh_id)):assert f['nodeId']==id and f['tag']=='BUTTON' and f['focusVisible'] is f['documentHasFocus'] is True
  assert (no['view'],no['w'],no['h'],no['groupCount'],no['skipHidden'])==(view,w,h,int(want),True)
  assert len(no['controls'])==3
  for x,id in zip(no['controls'],('gizmo-mode','gizmo-space','gizmo-visible'),strict=True):assert x['id']==id and x['count']==int(want) and (x['visible'] is False or x['enabled'] is False)
  raw={}
  for k,stem,sel in captures:
   c=l[k];raw[k]=check_capture(a,c,view,stem,sel,fresh_id if k in ('fresh','freshHidden','ft') else first_id,seen);stable(l['initial']['state'],c['state'],False)
   assert raw[k]['json']==raw['initial']['json'];assert (c['pixels']['w'],c['pixels']['h'])==(l['initial']['pixels']['w'],l['initial']['pixels']['h'])
  for k in ('sw','sl','sw2','tw','tl','rl','ft'):
   assert l[k]['state']['active']['id']=='viewport'
  assert raw['sw']==raw['sl']==raw['sw2']!=raw['hidden']
  assert raw['tw']!=raw['tl'] and raw['tw']!=raw['hidden'] and raw['rl']!=raw['tl']
  assert raw['clear']==raw['initial']==raw['fresh'] and raw['freshHidden']==raw['hidden'] and raw['ft']==raw['tw']
  if want:
   for k,m,s,v,t in [('initial','Translate','World',False,False),('hidden','Translate','World',False,True),('sw','Scale','World',True,True),('sl','Scale','Local',True,True),('sw2','Scale','World',True,True),('tw','Translate','World',True,True),('tl','Translate','Local',True,True),('rl','Rotate','Local',True,True),('clear','Scale','Local',True,False),('fresh','Translate','World',False,False),('freshHidden','Translate','World',False,True),('ft','Translate','World',True,True)]:desired(l[k]['state'],m,s,v,t)
   assert re.search('Scale.*Local',l['sw']['state']['notice'],re.I) and re.search('Translate.*World',l['ft']['state']['notice'],re.I)
   gui=[('translate-local','Translate','Local',True,'tl','gizmo-mode'),('translate-world','Translate','World',True,'tw','gizmo-space'),('scale-world','Scale','World',True,'sw','gizmo-mode'),('scale-local','Scale','Local',True,'sl','gizmo-space'),('hide','Scale','Local',False,'hidden',None),('show','Scale','Local',True,'sl',None)]
   assert len(l['gui'])==len(gui)
   for row,(name,m,s,v,ref,focusid) in zip(l['gui'],gui,strict=True):
    assert row['name']==name;c=row['capture'];b=check_capture(a,c,view,'gui-'+name,True,first_id,seen);assert b==raw[ref]
    stable(l['hidden']['state'],c['state']);desired(c['state'],m,s,v,True)
    if focusid:visible_focus(c['state']['active'],focusid)
    else:assert row['activation']==('touch' if view=='mobile' else 'pointer') and row['rect']['width']>=44 and row['rect']['height']>=44
  else:
   assert l['gui']==[]
   for k,_,_ in captures:absent(l[k]['state'])
   assert [l[k]['state']['notice'] for k in ('sw','sl','sw2','tw','tl','rl','ft')]==['Gizmo: Scale (World)','Gizmo space: Local','Gizmo space: World','Gizmo: Translate (World)','Gizmo space: Local','Gizmo: Rotate (Local)','Gizmo: Translate (Local)']
  out.append({'view':view,'actualNodeIds':[first_id,fresh_id],'requestedWorldScaleActuallyLocal':True,'scaleRequestedToggleFullFrameExact':True,'translateWorldLocalDistinct':True,'freshTranslateWorldControlExact':True,'scopeTargets':3 if want else 0,'retainedNativeKeyboardModes':7,'guiChanges':6 if want else 0,'nativeState':want,'downloadCount':0})
 assert len(seen)==(72 if want else 48) and {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file() and not p.is_symlink() for p in a.evidence.iterdir())
 return {'scope':SCOPE,'classification':'observed_native_gizmo_controls' if want else 'observed_missing_controls_misleading_scale_and_stale_axes','allExact':True,'raw':pair(a.raw.read_bytes()),'source':d['source'],'studio':built,'nativeOracle':d['oracle'],'nativeFiles':len(data),'browserRawFiles':len(seen),'targets':2,'nativeDenials':basis['nativeDenials'],'nativeAxes':basis,'noJsControls':2,'views':out}

def self_test():
 good={'mode':'Scale','requestedSpace':'World','effectiveSpace':'Local','visible':True,'hasTarget':True};typed_native(good)
 denials=[{'effectiveSpace':'World'},{'mode':2},{'requestedSpace':'world'},{'visible':1},{'hasTarget':0},{'extra':True},{'mode':'Translate'}]
 for mutation in denials:
  bad={**good,**mutation}
  try:typed_native(bad)
  except AssertionError:continue
  raise AssertionError('bad native typed state admitted')
 for raw,count in [(b'\0'*4,30),(b'\0'*840,30),(b'\0'*8,0)]:
  try:lines(raw,count)
  except AssertionError:continue
  raise AssertionError('bad native line witness admitted')
 try:healthy_pixels(b'\0'*16,2,2)
 except AssertionError:pass
 else:raise AssertionError('blank framebuffer admitted')
 root={'tree':[{'name':NAME,'id':41,'depth':0,'visible':True,'selected':False}]};assert authored_root(root)==41
 for bad_id in (0,True,-1,2**53):
  x=copy.deepcopy(root);x['tree'][0]['id']=bad_id
  try:authored_root(x)
  except AssertionError:continue
  raise AssertionError('invalid process-local root identity admitted')
 print('Parser-only R78 checks: seven malformed typed gizmo states, three malformed line streams, uniform framebuffer and four malformed process-local IDs rejected; no actual runtime claim.')

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
 for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence'):p.add_argument('--'+k,type=Path)
 for k in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+k)
 a=p.parse_args()
 if a.self_test:self_test()
 else:
  assert a.expect and all(getattr(a,k.replace('-','_')) is not None for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence','expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'))
  print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
