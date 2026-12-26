"""Strict test-only R74 native static GLB writer and genuine browser guard."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual CPU Studio visible supported static local GLB export, existing native controls and bounded denial; not a project save or lossless source claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
LEFT="R74StaticLeft";RIGHT="R74StaticRight"
IDS=('export-glb','scene-glb-export-scope')
SCOPE_TEXT='Visible supported static local meshes only. Hidden nodes are omitted. This is not a full project or a lossless source export; animation, skinning, camera, environment and runtime effects are not preserved.'
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html','crates/tria-assets/fixtures/ribbon.glb')
TEST=('apps/studio/src/r74_static_glb_export_tests.rs','scripts/r74-studio-static-glb/static-glb-browser.cjs','scripts/r74-studio-static-glb/verify-static-glb.py')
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
 assert o['schema']=='tria-r74-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'


def glb_meshes(data,expected):
 # Independent binary decode, not just filename or glTF header.
 assert len(data)>=28 and data[:4]==b'glTF'
 ver,total,js,kind=struct.unpack_from('<4I',data,4)
 assert ver==2 and total==len(data) and js%4==0 and kind==0x4e4f534a
 doc=strict(data[20:20+js]);blen,bkind=struct.unpack_from('<2I',data,20+js);binary=data[28+js:]
 assert bkind==0x004e4942 and blen==len(binary) and blen%4==0
 assert doc['asset']['version']=='2.0' and len(doc['buffers'])==1 and 'uri' not in doc['buffers'][0]
 size=doc['buffers'][0]['byteLength'];assert type(size) is int and 0<size<=blen<=size+3 and binary[size:]==bytes(blen-size)
 assert not doc.get('animations') and not doc.get('skins') and not doc.get('cameras') and not doc.get('images')
 views=doc['bufferViews'];access=doc['accessors']
 for v in views:
  off=v.get('byteOffset',0);ln=v['byteLength'];assert v['buffer']==0 and type(off) is int and type(ln) is int and off>=0 and ln>0 and off+ln<=size
 def decode(ix,arity,kind):
  a=access[ix];assert type(a['count']) is int and a['count']==3 and 'sparse' not in a and not a.get('normalized',False)
  types={'VEC3':3,'SCALAR':1};assert types[a['type']]==arity and a['componentType'] in kind
  formats={5126:'f',5121:'B',5123:'H',5125:'I'};f=formats[a['componentType']]
  step=struct.calcsize('<'+f*arity);v=views[a['bufferView']];stride=v.get('byteStride',step);off=a.get('byteOffset',0)
  assert type(off) is int and type(stride) is int and off>=0 and stride>=step and off+stride*2+step<=v['byteLength']
  start=v.get('byteOffset',0)+off
  return [struct.unpack_from('<'+f*arity,binary,start+i*stride) for i in range(3)]
 nodes=[n for n in doc['nodes'] if 'mesh' in n];assert [n['name'] for n in nodes]==expected and len(doc['meshes'])==len(expected)
 assert len({n['mesh'] for n in nodes})==len(expected)
 for n in nodes:
  x=-0.625 if n['name']==LEFT else 0.625
  if 'matrix' in n:assert n['matrix']==[1,0,0,0,0,1,0,0,0,0,1,0,x,0,0,1]
  else:
   assert n.get('translation',[0,0,0])==[x,0,0] and n.get('rotation',[0,0,0,1])==[0,0,0,1] and n.get('scale',[1,1,1])==[1,1,1]
  assert 'skin' not in n and 'camera' not in n and not n.get('weights')
  m=doc['meshes'][n['mesh']];assert len(m['primitives'])==1 and not m.get('weights')
  p=m['primitives'][0];assert p.get('mode',4)==4 and not p.get('targets')
  assert decode(p['attributes']['POSITION'],3,{5126})==[(-.375,-.375,0.),(.375,-.375,0.),(0.,.5,0.)]
  assert decode(p['attributes']['NORMAL'],3,{5126})==[(0.,0.,1.)]*3
  assert decode(p['indices'],1,{5121,5123,5125})==[(0,),(1,),(2,)]
  material=doc['materials'][p['material']];assert material.get('extensions',{}).get('KHR_materials_unlit')=={}
  color=[1,0,0,1] if n['name']==LEFT else [0,0,1,1]
  assert material['pbrMetallicRoughness']['baseColorFactor']==color and 'baseColorTexture' not in material['pbrMetallicRoughness']
 return {'nodes':expected,'bytes':len(data),'sha256':H(data),'fullAuthoredStaticStreams':True}
def native(a,d):
 r=a.oracle.resolve();raw=(r/'oracle.json').read_bytes();assert H(raw)==a.expected_oracle_sha and pair(raw)==d['oracle'];o=strict(raw)
 no=a.native_origin.read_bytes();assert H(no)==a.expected_native_origin_sha;origin=strict(no)
 assert origin['schema']=='tria-r74-native-static-glb-origin-v1' and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and origin['nativeExit']==0 and origin['oracle']==pair(raw) and origin['fixture']==d['fixture']
 host=origin['host'];assert host['checkout']==d['source']['commit'] and host['tree']==d['source']['tree']
 assert origin['mode']=='fresh_for_observation' and {k:host[k] for k in ('runId','attempt','job')}=={k:d['source'][k] for k in ('runId','attempt','job')}
 expected={'oracle.json','r74-static-pair.glb'}|{f'native-{n}{suffix}' for n in ('full','hidden','restored') for suffix in ('.glb','.rgba','-reopened.rgba')}
 assert {p.name for p in r.iterdir()}==expected and origin['files']=={p.name:pair(p.read_bytes()) for p in r.iterdir()}
 f=(r/'r74-static-pair.glb').read_bytes();assert len(f)==o['fixtureBytes'] and pair(f)==d['fixture']
 assert o['schema']=='tria-r74-native-static-glb-oracle-v1' and o['viewport']==[96,72] and o['animatedControl'] and o['shaderControl']
 glb_meshes(f,[LEFT,RIGHT])
 result={}
 for row,n,names in zip(o['rows'],('full','hidden','restored'),([LEFT,RIGHT],[LEFT],[LEFT,RIGHT]),strict=True):
  g=(r/f'native-{n}.glb').read_bytes();p=(r/f'native-{n}.rgba').read_bytes();q=(r/f'native-{n}-reopened.rgba').read_bytes()
  assert row=={'name':n,'meshNames':names,'glbBytes':len(g),'rgbaBytes':len(p),'leftHit':True,'rightHit':n!='hidden','fullReopenRgbaEqual':True}
  healthy_pixels(p,96,72);assert p==q
  result[n]={'glb':glb_meshes(g,names),'rgba':pair(p)}
 assert (r/'native-full.glb').read_bytes()==(r/'native-restored.glb').read_bytes()!=(r/'native-hidden.glb').read_bytes()
 assert (r/'native-full.rgba').read_bytes()==(r/'native-restored.rgba').read_bytes()!=(r/'native-hidden.rgba').read_bytes()
 ribbon=(a.build_source/'crates/tria-assets/fixtures/ribbon.glb').read_bytes();assert pair(ribbon)==d['animated'] and len(ribbon)==2664 and H(ribbon)=='c142cc4b0112792ed5278516504d102ffe0d2b42089a681681bca1824c127cc0'
 return result

def target(s,want,supported):
 t=s['target']
 if not want:
  assert t=={'counts':[0,0],'tag':None,'text':None,'label':None,'describedBy':None,'disabled':None,'ariaDisabled':None,'scope':None,'scopeVisible':False}
  return
 assert t['counts']==[1,1] and t['tag']=='BUTTON' and t['text']=='GLB' and t['label']=='Download visible static GLB'
 assert t['describedBy']==IDS[1] and t['disabled'] is False and t['ariaDisabled']==str(not supported).lower() and t['scope']==SCOPE_TEXT
 if s['selectedTab']=='tab-scenes':assert t['scopeVisible']
def focus_ok(f,id,keyboard=True):
 assert f['id']==id and f['documentHasFocus']
 if keyboard:assert f['focusVisible'] and f['outlineStyle']=='solid' and f['outlineWidth']>=2
 q=f['rect'];w,h=f['viewport'];assert all(type(q[k]) in (int,float) and isfinite(q[k]) for k in ('x','y','w','h'))
 assert q['x']>=-1 and q['y']>=-1 and q['x']+q['w']<=w+1 and q['y']+q['h']<=h+1 and q['w']>0 and q['h']>0
 if id==IDS[0] and w<500:assert q['h']>=44
def state_exact(a,b,*,png=False):
 for k in ('scene','name','nativeName','tree','picked','clips','history','camera','engine','backend','address','selectedTab','skipCount','jsonControl','serial','sceneSerial'):
  if k=='serial' and png:
   assert type(a[k]) is int and type(b[k]) is int and b[k]==a[k]+1,k
  else:assert a[k]==b[k],k
 assert not a['camera']['playing'] and a['backend']=='CPU · Rust/WASM' and a['skipCount']==1
 assert a['jsonControl']=={'count':1,'tag':'BUTTON','ariaLabel':'Download static SceneDocument JSON','describedBy':'scene-json-export-scope'}
def mesh_names(s):
 return [n['name'] for n in s['tree'] if n['name'] in (LEFT,RIGHT)]
def check_files(a,d):
 want=a.expect=='desired';assert d['targetPassed'] is want and d['scope']==SCOPE and d['schema']=='tria-r74-studio-static-glb-v1' and d['playwright']=='1.62.1'
 assert d['signals']=={'errors':[],'external':[],'http':[]} and [(x['view'],x['w'],x['h']) for x in d['lanes']]==VIEWS and [(x['view'],x['w'],x['h']) for x in d['noJs']]==VIEWS
 names=set();rows=[]
 def evidence(n,p):
  assert PurePosixPath(n).as_posix()==n and '/' not in n and n not in names
  b=(a.evidence/n).read_bytes();assert pair(b)==p,n;names.add(n);return b
 def pix(p):
  b=evidence(p['file'],{k:p[k] for k in ('bytes','sha256')});healthy_pixels(b,p['w'],p['h']);return b
 for l,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert l['desired'] is want and l['downloadCount']==(8 if want else 2)
  cold=l['cold'];assert cold['scene']==0 and cold['active']['tag']=='BODY' and not cold['camera']['playing']
  assert cold['address']['search']=='?scene=gltf-pbr-gallery&keep=opaque%20value' and cold['address']['hash']=='#cpu'
  target(cold,want,False);focus_ok(l['first'],'studio-skip-viewport');focus_ok(l['viewport'],'viewport',False)
  local=l['local'];assert local['scene']==10 and mesh_names(local)==[LEFT,RIGHT] and local['clips']==[];target(local,want,True)
  assert l['selected']['selectedTab']=='tab-tree' and l['selected']['nativeName']==RIGHT and any(n['name']==RIGHT and n['selected'] for n in l['selected']['tree'])
  previous={}
  events=l['denied']+l['exports']
  assert [(x['kind'],x['run'],x['supported']) for x in events]==[('gallery',1,False),('shader',2,False),('animated',1,False)]+[(n,i,True) for n in ('full','hidden','restored') for i in (1,2)]
  for x in events:
   kind=x['kind'];supported=x['supported'];before,after=x['before'],x['after'];target(before,want,supported);target(after,want,supported);state_exact(before,after)
   if supported:
    assert before['scene']==10 and before['clips']==[] and before['selectedTab']=='tab-tree'
    assert mesh_names(before)==([LEFT] if kind=='hidden' else [LEFT,RIGHT])
    if kind=='full':assert before['nativeName']==RIGHT
    elif kind=='hidden':assert before['history']=={'undo':True,'redo':False} and not before['nativeName']
    else:assert before['history']=={'undo':False,'redo':True} and not before['nativeName']
   else:
    assert before['scene']=={'gallery':0,'shader':7,'animated':10}[kind]
    if kind=='animated':assert before['clips']
   if want:
    focus_ok(before['active'],IDS[0]);focus_ok(after['active'],IDS[0],view=='desktop')
    assert x['activation']==(('Enter' if x['run']==1 else 'Space') if view=='desktop' else 'touch')
   else:assert x['activation']=='absent'
   q0,q1=x['beforePixels'],x['afterPixels'];p0,p1=pix(q0),pix(q1)
   assert (q0['w'],q0['h'],q0['scene'],q0['serial'])==(q1['w'],q1['h'],q1['scene'],q1['serial']) and p0==p1
   assert q0['scene']==before['scene'] and q0['serial']==before['serial']==after['serial']
   if want and supported:
    g=x['downloaded'];assert g['filename']=='Tria-Studio-local-asset.glb' and x['delta']==1
    gd=evidence(g['file'],{k:g[k] for k in ('bytes','sha256')})
    glb_meshes(gd,[LEFT] if kind=='hidden' else [LEFT,RIGHT])
   else:assert x['downloaded'] is None and x['delta']==0;gd=None
   if kind in previous:assert previous[kind]==(gd,p0)
   previous[kind]=(gd,p0)
   rows.append({'view':view,'kind':kind,'run':x['run'],'supported':supported,'delta':x['delta'],'fullSameFrame':True,'exactSameState':True,'actualGlb':pair(gd) if gd else None})
  if want:assert previous['full'][0]==previous['restored'][0]!=previous['hidden'][0]
  assert previous['hidden'][1]!=previous['restored'][1]
  for label,ext in (('json','.json'),('png','.png')):
   q=l[label];assert q['delta']==1 and q['filename']=='Tria-Studio-local-asset'+ext
   b=evidence(q['file'],{k:q[k] for k in ('bytes','sha256')});state_exact(q['before'],q['after'],png=label=='png')
   if label=='json':
    j=strict(b);assert j['version']=='1.0.0' and set([LEFT,RIGHT])<=set(n['name'] for n in j['nodes'])
   else:
    assert b[:8]==b'\x89PNG\r\n\x1a\n' and list(struct.unpack_from('>2I',b,16))==q['dimensions'] and min(q['dimensions'])>=128
  rep=l['reopened'];assert rep['scene']==10 and mesh_names(rep)==[LEFT,RIGHT] and not rep['nativeName'] and rep['history']=={'undo':False,'redo':False}
  assert l['reopenedFrom']==('actual-native-download' if want else 'original-fixture')
  assert pix(l['reopenedPixels'])==previous['restored'][1]
 for q in d['noJs']:
  assert q['skipHidden'] and 'Enable JavaScript and WebAssembly' in q['noscript']
  if want:assert q['counts']==[1,1] and q['scope']==SCOPE_TEXT and q['ariaDisabled']=='true'
  else:assert q['counts']==[0,0] and q['scope'] is None and q['ariaDisabled'] is None
 assert len(rows)==18 and len(names)==(54 if want else 42) and names=={p.name for p in a.evidence.iterdir() if p.is_file()}
 return rows
def pure():
 old={'selectedTab':'tab-scenes','target':{'counts':[0,0],'tag':None,'text':None,'label':None,'describedBy':None,'disabled':None,'ariaDisabled':None,'scope':None,'scopeVisible':False}}
 good={'selectedTab':'tab-scenes','target':{'counts':[1,1],'tag':'BUTTON','text':'GLB','label':'Download visible static GLB','describedBy':IDS[1],'disabled':False,'ariaDisabled':'false','scope':SCOPE_TEXT,'scopeVisible':True}}
 target(old,False,False);target(good,True,True)
 denied=copy.deepcopy(good);denied['target']['ariaDisabled']='true';target(denied,True,False)
 bad=[]
 for key,val in [('counts',[2,1]),('ariaDisabled','true'),('scope','Full project'),('scopeVisible',False),('disabled',True),('tag','A'),('describedBy','other')]:
  x=copy.deepcopy(good);x['target'][key]=val;bad.append(x)
 for x in bad:
  try:target(x,True,True)
  except AssertionError:pass
  else:raise AssertionError('incorrect static export UI admitted')
 for b,w,h in ((bytes(8),2,1),(bytes(7),2,1)):
  try:healthy_pixels(b,w,h)
  except AssertionError:pass
  else:raise AssertionError('unhealthy frame admitted')
 # Independent analytic single-triangle document with full typed binary.
 bin0=struct.pack('<18f3H',-.375,-.375,0,.375,-.375,0,0,.5,0,*([0,0,1]*3),0,1,2)
 doc={'asset':{'version':'2.0'},'nodes':[{'name':LEFT,'mesh':0,'translation':[-.625,0,0]}],'meshes':[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1},'indices':2,'material':0}]}],'materials':[{'extensions':{'KHR_materials_unlit':{}},'pbrMetallicRoughness':{'baseColorFactor':[1,0,0,1]}}],'buffers':[{'byteLength':78}],'bufferViews':[{'buffer':0,'byteOffset':0,'byteLength':36},{'buffer':0,'byteOffset':36,'byteLength':36},{'buffer':0,'byteOffset':72,'byteLength':6}],'accessors':[{'bufferView':0,'componentType':5126,'count':3,'type':'VEC3'},{'bufferView':1,'componentType':5126,'count':3,'type':'VEC3'},{'bufferView':2,'componentType':5123,'count':3,'type':'SCALAR'}]}
 def pack(j,b):
  raw=json.dumps(j,separators=(',',':')).encode();raw+=b' '*(-len(raw)%4);b+=bytes(-len(b)%4)
  return b'glTF'+struct.pack('<4I',2,28+len(raw)+len(b),len(raw),0x4e4f534a)+raw+struct.pack('<2I',len(b),0x004e4942)+b
 valid=pack(doc,bin0);glb_meshes(valid,[LEFT])
 badb=[valid[:-1],pack(doc,struct.pack('<f',.125)+bin0[4:])]
 for key,val in [('uri','file.bin'),('byteLength',1)]:
  x=copy.deepcopy(doc);x['buffers'][0][key]=val;badb.append(pack(x,bin0))
 x=copy.deepcopy(doc);x['animations']=[{}];badb.append(pack(x,bin0))
 for x in badb:
  try:glb_meshes(x,[LEFT])
  except (AssertionError,ValueError,struct.error,KeyError,IndexError):pass
  else:raise AssertionError('incorrect GLB admitted')
 # The existing paused PNG click is the sole deliberate dirty/shot render;
 # GLB and JSON exports must not advance the serial.
 a={k:None for k in ('scene','name','nativeName','tree','picked','clips','history','camera','engine','backend','address','selectedTab','skipCount','jsonControl','serial','sceneSerial')}
 a.update(camera={'playing':False},backend='CPU · Rust/WASM',skipCount=1,jsonControl={'count':1,'tag':'BUTTON','ariaLabel':'Download static SceneDocument JSON','describedBy':'scene-json-export-scope'},serial=7)
 state_exact(a,a);state_exact(a,{**a,'serial':8},png=True)
 for b,png in (({**a,'serial':7},True),({**a,'serial':9},True),({**a,'serial':8},False)):
  try:state_exact(a,b,png=png)
  except AssertionError:pass
  else:raise AssertionError('incorrect PNG or unexpected GLB/JSON redraw admitted')
 print('Pure R74 static GLB controls: 7 incorrect UI, 2 unhealthy frames, 5 malformed/unsupported binary and 3 incorrect render serial controls rejected; no runtime claim.')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
 for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence'):p.add_argument('--'+n,type=Path)
 p.add_argument('--expected-origin-sha');p.add_argument('--expected-oracle-sha');p.add_argument('--expected-native-origin-sha');a=p.parse_args()
 if a.self_test:pure();return
 assert a.expect and all(getattr(a,n) for n in ('raw','runner_exit','test_source','build_source','pages','binding','origin','expected_host','oracle','native_origin','evidence','expected_origin_sha','expected_oracle_sha','expected_native_origin_sha'))
 raw=a.raw.read_bytes();d=strict(raw);assert a.runner_exit.read_bytes()==(b'0\n' if a.expect=='desired' else b'1\n')
 built=provenance(a,d);native_rows=native(a,d);rows=check_files(a,d);want=a.expect=='desired'
 print(json.dumps({'scope':SCOPE,'classification':'observed_visible_static_local_glb_export' if want else 'confirmed_static_glb_export_discovery_gap','allExact':True,'raw':pair(raw),'source':d['source'],'studio':built,'nativeOracle':d['oracle'],'nativeOrigin':pair(a.native_origin.read_bytes()),'nativeRows':native_rows,'nativeGlbDownloads':12 if want else 0,'deniedOrAbsent':6,'healthyJson':2,'healthyPng':2,'fullBeforeAfterRgba':36,'reopenedRgba':2,'noJsControls':2,'actualRows':rows},indent=2))
if __name__=='__main__':main()
