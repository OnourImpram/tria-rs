"""Strict R81 test-only selected view framing, native reference and existing controls."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite,isclose,sin,cos,tan,radians,hypot,sqrt
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual CPU Studio camera-only framing of visible selected direct static local GLB mesh draws and exact paused prior view restoration; no scene edit or GPU claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r81_frame_selected_tests.rs','scripts/r81-studio-frame-selected/frame-browser.cjs','scripts/r81-studio-frame-selected/verify-frame.py')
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
 assert o['schema']=='tria-r81-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'



PARENT='R81FrameParent';CHILD='R81FrameChild';EMPTY='R81FrameEmpty';ASSET='r81-frame-selected.glb'
PARENT_POS=[-4,0,0];WHOLE=[1,0,0];CENTER=[6,0,0];VERTICES=[[5,-.5,0],[7,-.5,0],[6,.5,0]]
GROUP='frame-selection-controls';STATUS='frame-selection-status';FRAME='frame-selected';RETURN='return-previous-view'
NATIVE_ROWS=['whole','selected-whole','zoom-orbit','reference-framed','reference-restored','empty-selected','fresh']
COMMON_ROWS=['builtin','builtin-selected','local','empty','child','zoomed','reset','prepared','fresh','fresh-child','hidden','restored']
DESIRED_ROWS=['builtin-denied','no-target-denied','empty-denied','stale-denied','unknown-denied','invalid-denied','inactive-return-denied','framed','repeat-denied','center-picked','active-zoom','returned','return-again-denied','framed-for-reset','reset-after-frame','framed-for-reimport','hidden-denied']
DENIALS=['builtin-denied','no-target-denied','empty-denied','stale-denied','unknown-denied','invalid-denied','inactive-return-denied','repeat-denied','return-again-denied','hidden-denied']
FRAMED={'framed','repeat-denied','center-picked','active-zoom','framed-for-reset','framed-for-reimport'}
ORACLE={'schema':'tria-r81-native-frame-reference-v1','viewport':[128,96],'wholeBounds':[[-5,-.5,0],[7,.5,0]],'selectedBounds':[[5,-.5,0],[7,.5,0]],'wholeTarget':WHOLE,'selectedTarget':CENTER,'nativeReferenceOnly':True,'centerRayOwnsChild':True,'selectedVerticesInside':True,'fullReferenceRestoreExact':True,'emptyHasNoDraw':True,'rows':NATIVE_ROWS}
def exact(a,b):assert json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':'))
def idval(a):assert type(a) is int and 0<a<2**53;return a
def number(x):assert type(x) in (int,float) and isfinite(x);return x
def position(v):assert isinstance(v,list) and len(v)==3;return [number(x) for x in v]
def near(a,b):assert isclose(number(a),number(b),rel_tol=5e-6,abs_tol=5e-6),(a,b)
def vecnear(a,b):
 for x,y in zip(position(a),position(b),strict=True):near(x,y)
def glb_chunks(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON' and n%4==0 and 20+n+8<=len(b)
 j=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0' and z%4==0 and 28+n+z==len(b)
 assert j['asset']['version']=='2.0' and not j.get('animations') and not j.get('skins') and not j.get('images')
 return j,b[28+n:]
def authored_glb(b):
 j,data=glb_chunks(b);assert data==struct.pack('<18f3H',-.5,-.5,0,.5,-.5,0,0,.5,0,*([0,0,1]*3),0,1,2)+b'\0\0'
 assert j['scene']==0 and j['scenes']==[{'nodes':[0]}] and j['nodes']==[{'name':PARENT,'mesh':0,'children':[1,2],'translation':PARENT_POS,'scale':[2,1,1]},{'name':CHILD,'mesh':1,'translation':[5,0,0]},{'name':EMPTY,'translation':[0,2,0]}]
 assert j['buffers']==[{'byteLength':78}] and len(j['meshes'])==2
 glb_meshes(b)
def glb_meshes(b,hidden=False):
 j,data=glb_chunks(b);nodes=j['nodes'];mesh_nodes=[(i,n) for i,n in enumerate(nodes) if 'mesh' in n]
 assert [n['name'] for _,n in mesh_nodes]==([PARENT] if hidden else [PARENT,CHILD])
 assert all('skin' not in n and not n.get('weights') for _,n in mesh_nodes)
 pi,p=mesh_nodes[0];assert p.get('translation',[0,0,0])==PARENT_POS and p.get('scale',[1,1,1])==[2,1,1] and p.get('rotation',[0,0,0,1])==[0,0,0,1]
 if not hidden:
  ci,c=mesh_nodes[1];assert ci in p.get('children',[]) and c.get('translation',[0,0,0])==[5,0,0] and c.get('scale',[1,1,1])==[1,1,1] and c.get('rotation',[0,0,0,1])==[0,0,0,1]
 def decode(idx,width,types):
  ac=j['accessors'][idx];assert ac['componentType'] in types and ac['type']=={1:'SCALAR',3:'VEC3'}[width] and ac['count']==3 and not ac.get('sparse') and not ac.get('normalized')
  bv=j['bufferViews'][ac['bufferView']];assert bv['buffer']==0
  fmt={5126:'f',5121:'B',5123:'H',5125:'I'}[ac['componentType']];elem=struct.calcsize('<'+fmt*width);stride=bv.get('byteStride',elem);off=bv.get('byteOffset',0)+ac.get('byteOffset',0)
  assert stride>=elem and 0<=off and off+2*stride+elem<=len(data) and off+2*stride+elem<=bv.get('byteOffset',0)+bv['byteLength']
  return [struct.unpack_from('<'+fmt*width,data,off+i*stride) for i in range(3)]
 for _,n in mesh_nodes:
  mesh=j['meshes'][n['mesh']];assert len(mesh['primitives'])==1 and not mesh.get('weights')
  prim=mesh['primitives'][0];assert prim.get('mode',4)==4 and not prim.get('targets')
  assert decode(prim['attributes']['POSITION'],3,{5126})==[(-.5,-.5,0.),(.5,-.5,0.),(0.,.5,0.)]
  assert decode(prim['attributes']['NORMAL'],3,{5126})==[(0.,0.,1.)]*3 and decode(prim['indices'],1,{5121,5123,5125})==[(0,),(1,),(2,)]
  mat=j['materials'][prim['material']];assert mat.get('extensions',{}).get('KHR_materials_unlit')=={}
  assert mat['pbrMetallicRoughness']['baseColorFactor']==([1,0,0,1] if n['name']==PARENT else [0,0,1,1])
 return pair(b)
def doc(b,local=True,hidden=False):
 d=strict(b);assert d['version']=='1.0.0'
 cam=d['camera'];assert set(cam)=={'eye','target','up','fov_y','aspect','near','far'}
 for k in ('eye','target','up'):position(cam[k])
 for k in ('fov_y','aspect','near','far'):assert number(cam[k])>0
 assert cam['far']>cam['near'];near(cam['fov_y'],radians(34));assert cam['up']==[0,1,0]
 if not local:return d
 nodes=d['nodes'];pp=[(i,n) for i,n in enumerate(nodes) if n['name']==PARENT];cc=[n for n in nodes if n['name']==CHILD];gg=[n for n in nodes if n['name']==EMPTY]
 assert len(pp)==len(cc)==len(gg)==1
 i,p=pp[0];c=cc[0];g=gg[0]
 assert p['translation']==PARENT_POS and p['scale']==[2,1,1] and p['rotation']==[0,0,0,1] and p['visible'] is True
 assert c['parent']==g['parent']==i and c['translation']==[5,0,0] and c['scale']==[1,1,1] and c['rotation']==[0,0,0,1]
 assert g['translation']==[0,2,0] and g['scale']==[1,1,1] and g['rotation']==[0,0,0,1] and g['visible'] is True
 assert all(g.get(k) is None for k in ('material','primitive','mesh'))
 assert c['visible'] is (not hidden)
 if hidden:assert all(c.get(k) is None for k in ('material','primitive','mesh'))
 return d
def camera_pose(d,target,w,h,time,yaw,pitch,zoom,browser):
 c=d['camera'];assert c['target']==target;near(d['time'],time);near(c['aspect'],w/h)
 radius=hypot(1,.5) if target==CENTER else hypot(6,.5)
 distance=radius*3.8*zoom*max(1,h/w);angle=yaw+(time*.22 if browser else 0)
 vecnear(c['eye'],[target[0]+sin(angle)*cos(pitch)*distance,target[1]+sin(pitch)*distance,target[2]+cos(angle)*cos(pitch)*distance])
 near(c['near'],max(.05,distance*.004));near(c['far'],max(80,distance*24))
def sub(a,b):return [x-y for x,y in zip(a,b,strict=True)]
def dot(a,b):return sum(x*y for x,y in zip(a,b,strict=True))
def cross(a,b):return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def unit(a):
 l=sqrt(dot(a,a));assert l>0;return [x/l for x in a]
def projected(d):
 c=d['camera'];f=unit(sub(c['target'],c['eye']));right=unit(cross(f,c['up']));up=cross(right,f);t=tan(c['fov_y']/2)
 for v in VERTICES:
  q=sub(v,c['eye']);z=dot(q,f);assert c['near']<z<c['far']
  assert abs(dot(q,right)/(z*t*c['aspect']))<1 and abs(dot(q,up)/(z*t))<1
def camera_delta(a,b):
 aa=doc(a);bb=doc(b);assert aa['camera']!=bb['camera'];bb['camera']=aa['camera'];exact(aa,bb)
def native(a,d):
 r=a.oracle;raw=(r/'oracle.json').read_bytes();assert H(raw)==a.expected_oracle_sha and pair(raw)==d['oracle'];o=strict(raw)
 ids=list(map(idval,o['ids']+o['freshIds']));assert len(ids)==6 and ids==sorted(set(ids))
 assert {k:v for k,v in o.items() if k not in ('ids','freshIds')}==ORACLE
 no=a.native_origin.read_bytes();assert H(no)==a.expected_native_origin_sha;origin=strict(no)
 assert origin['schema']=='tria-r81-native-frame-origin-v1' and origin['mode']=='fresh_for_observation' and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and origin['nativeExit']==0 and origin['oracle']==pair(raw)
 assert origin['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 names={'oracle.json',ASSET}|{f'{n}.{x}' for n in NATIVE_ROWS for x in ('rgba','json','glb')}
 assert len(names)==23 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
 rows={n:(r/n).read_bytes() for n in names};assert origin['files']=={k:pair(v) for k,v in rows.items()}
 assert pair(rows[ASSET])==d['nativeAsset'];authored_glb(rows[ASSET])
 for n in NATIVE_ROWS:
  fresh=n in ('whole','selected-whole','fresh');target=CENTER if n=='reference-framed' else WHOLE
  z=1 if fresh or n=='reference-framed' else .8
  healthy_pixels(rows[n+'.rgba'],128,96);dd=doc(rows[n+'.json']);glb_meshes(rows[n+'.glb'])
  camera_pose(dd,target,128,96,0 if fresh else .4,.45 if fresh else .54,.24,z,False)
  assert rows[n+'.glb']==rows['whole.glb']
  if n=='reference-framed':projected(dd)
 for ext in ('rgba','json','glb'):
  assert rows['fresh.'+ext]==rows['whole.'+ext] and rows['reference-restored.'+ext]==rows['zoom-orbit.'+ext]
 assert rows['whole.json']==rows['selected-whole.json'] and rows['empty-selected.json']==rows['zoom-orbit.json']
 assert rows['selected-whole.rgba']!=rows['zoom-orbit.rgba']!=rows['reference-framed.rgba']
 camera_delta(rows['zoom-orbit.json'],rows['reference-framed.json'])
 return {'files':23,'completeCpuRgba':7,'nativeReferenceOnly':True,'centerRayOwnsChild':True,'selectedVerticesInside':True,'fullReferenceRestoreExact':True,'emptyHasNoDraw':True,'freshNodeIds':ids}
def target(s,want,node=None,active=False):
 q=s['controls'];assert s['nativeMethods']==[want]*3
 if not want:
  assert q['group'] is False and s['native'] is None and q['frame'] is q['back'] is None;return
 assert q['group'] is True and q['role']=='group' and q['label']=='Frame selection' and q['hidden'] is False and q['status']['role']=='status'
 assert isinstance(q['status']['text'],str) and re.search('frame|view|select|mesh',q['status']['text'],re.I)
 for b,text in ((q['frame'],'Frame selected'),(q['back'],'Return to previous view')):
  assert b['count']==1 and b['tag']=='BUTTON' and b['type']=='button' and b['text']==text and STATUS in b['describedBy'].split() and b['disabled'] is False
 if node is not None:idval(node)
 assert s['native']=={'nodeId':None if node is None else str(node),'active':active}
 assert q['frame']['ariaDisabled']==str(node is None or active).lower() and q['back']['ariaDisabled']==str(not active).lower()
def identity(s,hidden=False):
 ns=s['tree'];names=[PARENT,EMPTY] if hidden else [PARENT,CHILD,EMPTY]
 assert [n['name'] for n in ns]==names and [n['depth'] for n in ns]==([0,1] if hidden else [0,1,1]) and all(n['visible'] is True for n in ns)
 ids=[idval(n['id']) for n in ns];assert ids==sorted(set(ids)) and ids==[n['id'] for n in s['hierarchy']]
 assert sum(n['tabIndex']==0 for n in s['hierarchy'])==1
 for n,h in zip(ns,s['hierarchy'],strict=True):assert h['selected']==str(n['selected']).lower()
 return dict(zip(names,ids,strict=True))
def focus_target(a,id):
 assert a['id']==id and a['focusVisible'] is a['documentHasFocus'] is True
 r=a['rect'];w,h=a['viewport'];assert r['w']>=44 and r['h']>=44 and r['x']>=-1 and r['y']>=-1 and r['x']+r['w']<=w+1 and r['y']+r['h']<=h+1 and a['scrollWidth']<=w+1
def state(s,scene):
 assert s['scene']==scene and s['t'] in (0,.4) and s['playing'] is s['busy'] is False and s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu'
 address=s['address'];assert address['path']=='/tria-rs/studio/' and address['search']=='?scene=gltf-pbr-gallery&keep=opaque%20value' and address['hash']=='#cpu' and address['navigation']==1 and number(address['timeOrigin'])>0
 assert type(s['serial']) is int and s['serial']>0 and all(type(x) is int and x>0 for x in s['physical'])
 assert all(type(s[k]) is bool for k in ('undo','redo','staticExport'))
 assert s['gizmo']['mode']=='Translate' and s['gizmo']['requestedSpace']==s['gizmo']['effectiveSpace']=='World' and s['gizmo']['visible'] is False
 assert s['gizmo']['hasTarget'] is bool(s['nativeName'])
 assert float(s['settings']['scrub'])==s['t'] and s['settings']['timeval']==f"{s['t']:.2f}s"
 for k in ('yaw','pitch','zoom'):number(s[k])
 assert .22<=s['zoom']<=3.6
def stable(a,b,selection=True,view=True,history=True,framing=True,settings=True):
 for k in ('scene','t','playing','busy','backend','engine','staticExport','address','physical'):exact(a[k],b[k])
 if view:
  for k in ('yaw','pitch','zoom'):exact(a[k],b[k])
 if selection:
  for k in ('tree','nativeName','picked','gizmo'):exact(a[k],b[k])
 if history:
  for k in ('undo','redo'):exact(a[k],b[k])
 if framing:exact(a['native'],b['native'])
 if settings:exact(a['settings'],b['settings'])
def rawfile(a,ref,name,seen):
 assert ref['file']==name and PurePosixPath(name).name==name and name not in seen;seen.add(name)
 p=a.evidence/name;assert p.is_file() and not p.is_symlink();b=p.read_bytes();assert pair(b)=={k:ref[k] for k in ('bytes','sha256')};return b
def capture(a,row,prefix,name,seen):
 s=row['state'];scene=0 if name.startswith('builtin') else 10;state(s,scene)
 n=prefix+'-'+name;f=row['pixels'];p=rawfile(a,f,n+'.rgba',seen);assert [f['w'],f['h']]==s['physical'] and f['serial']==s['serial'];healthy_pixels(p,f['w'],f['h'])
 raw=rawfile(a,row['document'],n+'.json',seen)
 if scene==0:assert s['staticExport'] is False and row['asset'] is None;doc(raw,False);glb=None
 else:
  assert s['staticExport'] is True;glb=rawfile(a,row['asset'],n+'.glb',seen)
  hidden=name in ('hidden','hidden-denied');dd=doc(raw,True,hidden);glb_meshes(glb,hidden)
  camera_pose(dd,CENTER if name in FRAMED else WHOLE,f['w'],f['h'],s['t'],s['yaw'],s['pitch'],s['zoom'],True)
  if name in ('framed','repeat-denied','center-picked','framed-for-reset','framed-for-reimport'):projected(dd)
 return s,p,raw,glb
def equal(a,b,pixels=True):assert a[1:]==b[1:] if pixels else a[2:]==b[2:]
def no_change(a,b):
 stable(a[0],b[0]);assert a[0]['serial']==b[0]['serial'];equal(a,b)
def choose(meta,row,node,name,view):
 s=row[0];assert meta['id']==node and meta['activation']==('touch' if view=='mobile' else 'keyboard')
 assert s['nativeName']==s['picked']==name and [x['id'] for x in s['tree'] if x['selected']]==[node] and next(n for n in s['hierarchy'] if n['id']==node)['tabIndex']==0
 if view=='desktop':assert meta['focus']['nodeId']==node and meta['focus']['focusVisible'] is meta['focus']['documentHasFocus'] is True
def action(q,id,view):
 assert q['id']==id and q['activation']==('touch' if view=='mobile' else 'keyboard')
 assert q['event']['id']==id and q['event']['trusted'] is True and (q['event']['detail']==0)==(view=='desktop')
 r=q['rect'];assert number(r['w'])>=44 and number(r['h'])>=44 and all(isfinite(number(r[k])) for k in ('x','y'))
 if view=='desktop':focus_target(q['focus'],id)
def transport(q,id,view):
 assert q['id']==id and q['activation']==('touch' if view=='mobile' else 'pointer') and q['serialBefore']<q['serialAfter']
def verify(a,d):
 assert d['schema']=='tria-r81-studio-frame-selected-v1' and d['scope']==SCOPE and d['signals']=={'errors':[],'external':[],'http':[]} and d['playwright']=='1.62.1' and re.fullmatch(r'\d+(?:\.\d+){3}',d['browser'])
 want=a.expect=='desired';assert d['targetPassed'] is want and a.runner_exit.read_text().strip()==('0' if want else '1')
 built=provenance(a,d);nr=native(a,d);seen=set();views=[]
 for l,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert (l['view'],l['w'],l['h'],l['want'],l['downloads'])==(view,w,h,want,0)
  names=set(COMMON_ROWS+(DESIRED_ROWS if want else []));caps=l['caps'];assert set(caps)==names
  rows={n:capture(a,caps[n],view,n,seen) for n in names}
  builtin,bs,local,empty,child,zoomed,reset,prepared,fresh,fresh_child,hidden,restored=[rows[n] for n in COMMON_ROWS]
  bsel=l['builtinSelection'];assert type(bsel['index']) is int and 0<=bsel['index']<len(builtin[0]['tree'])
  bnode=builtin[0]['tree'][bsel['index']];assert bnode['visible'] is True and bnode['name'] and type(bnode['id']) is int and 0<=bnode['id']<2**53
  assert bsel['index']==next(i for i,n in enumerate(builtin[0]['tree']) if n['visible'] and n['name']) and (bsel['nodeId'],bsel['name'])==(bnode['id'],bnode['name'])
  choose({**bsel,'id':bnode['id']},bs,bnode['id'],bnode['name'],view);equal(builtin,bs,False)
  first=identity(local[0]);second=identity(fresh[0]);assert first[EMPTY]<second[PARENT] and l['first']==first and l['second']==second
  choose(l['emptySelection'],empty,first[EMPTY],EMPTY,view);choose(l['selection'],child,first[CHILD],CHILD,view);choose(l['freshSelect'],fresh_child,second[CHILD],CHILD,view)
  for file in ('file','refile'):assert l[file]==[{'name':ASSET,'bytes':d['nativeAsset']['bytes']}]
  assert l['skip']['id']=='studio-skip-viewport' and l['skip']['focusVisible'] is True
  for n,row in (('local',local),('fresh',fresh),('hidden',hidden),('restored',restored)):assert row[0]['nativeName']=='';target(row[0],want)
  for row in (builtin,bs,empty):target(row[0],want)
  for row in (child,zoomed,reset,prepared):target(row[0],want,first[CHILD])
  target(fresh_child[0],want,second[CHILD])
  equal(local,empty,False);equal(local,child,False);equal(child,reset);equal(zoomed,prepared);equal(local,fresh);equal(child,fresh_child);equal(fresh,restored)
  assert zoomed[1]!=child[1] and zoomed[3]==child[3] and zoomed[0]['t']==prepared[0]['t']==.4 and .22<prepared[0]['zoom']<1
  assert local[0]['t']==child[0]['t']==reset[0]['t']==fresh[0]['t']==0 and reset[0]['zoom']==child[0]['zoom']==1
  for n in ('prep1','prep2'):
   q=l[n];transport(q['zoom'],'in',view);assert q['clock']['focus']['id']=='scrub' and q['clock']['keys']==20 and q['clock']['value']==.4
  transport(l['reset'],'reset',view)
  assert identity(hidden[0],True)=={PARENT:second[PARENT],EMPTY:second[EMPTY]} and identity(restored[0])==second and hidden[1]!=fresh[1] and hidden[3]!=fresh[3]
  assert [local[0]['undo'],local[0]['redo'],prepared[0]['undo'],prepared[0]['redo'],fresh[0]['undo'],fresh[0]['redo']]==[False]*6
  assert [hidden[0]['undo'],hidden[0]['redo'],restored[0]['undo'],restored[0]['redo']]==[True,False,False,True]
  assert l['hide']['id']=='hide-selected' and l['undoHide']['id']=='undo-edit' and l['hide']['activation']==l['undoHide']['activation']==('touch' if view=='mobile' else 'keyboard')
  if want:
   f,center,z,ret,fr,rr,ri=[rows[n] for n in ('framed','center-picked','active-zoom','returned','framed-for-reset','reset-after-frame','framed-for-reimport')]
   for q in (f,center,z,fr,ri):target(q[0],True,first[CHILD],True)
   for q in (ret,rr):target(q[0],True,first[CHILD])
   stable(prepared[0],f[0],view=False,framing=False);assert f[0]['yaw']==prepared[0]['yaw'] and f[0]['pitch']==prepared[0]['pitch'] and f[0]['zoom']==1
   camera_delta(prepared[2],f[2]);assert prepared[1]!=f[1] and prepared[3]==f[3] and f[0]['serial']>prepared[0]['serial']
   equal(f,center);stable(f[0],center[0]);assert center[0]['serial']>f[0]['serial']
   camera_delta(f[2],z[2]);assert f[1]!=z[1] and f[3]==z[3];stable(f[0],z[0],view=False)
   equal(prepared,ret);stable(prepared[0],ret[0]);assert ret[0]['serial']>z[0]['serial']
   equal(f,fr);equal(child,rr);camera_delta(child[2],ri[2]);assert child[3]==ri[3]
   q=l['desired'];assert set(q)=={'frame','center','activeZoom','back','frameReset','reset','frameReimport'}
   for k,id in (('frame',FRAME),('back',RETURN),('frameReset',FRAME),('frameReimport',FRAME)):action(q[k],id,view)
   transport(q['activeZoom'],'out',view);transport(q['reset'],'reset',view)
   v=q['center']['viewport'];assert q['center']['activation']==('touch' if view=='mobile' else 'pointer') and q['center']['selected']==first[CHILD]
   near(q['center']['x'],v['x']+v['width']/2);near(q['center']['y'],v['y']+v['height']/2)
   assert [q['name'] for q in l['denials']]==DENIALS
   controls=[(bs,bnode['id'],'frame'),(local,first[CHILD],'frame'),(empty,first[EMPTY],'frame'),(prepared,first[PARENT],'frame'),(prepared,2**53-1,'frame'),(prepared,None,'nan'),(prepared,None,'return'),(f,first[CHILD],'frame'),(ret,None,'return'),(hidden,second[CHILD],'frame')]
   for q,(before,node,kind) in zip(l['denials'],controls,strict=True):
    assert q['node']==node and q['kind']==kind;res=q['result'];assert res['threw'] is True or res['returned'] is False
    if res['threw']:assert res['returned'] is None and isinstance(res['message'],str)
    else:assert res['threw'] is False and res['returned'] is False
    no_change(before,rows[q['name']])
  else:assert l['desired']=={} and l['denials']==[]
  views.append({'view':view,'actualTarget':want,'nativeSelectedId':first[CHILD],'freshSelectedId':second[CHILD],'retainedHealthy':True,'centerPickSelectedMesh':want,'pausedReturnFullExact':want,'cameraOnly':want,'actualTypedDenials':len(l['denials']),'rawFiles':84 if want else 34})
 assert len(d['noJs'])==2
 for l,(v,w,h) in zip(d['noJs'],VIEWS,strict=True):
  assert (l['view'],l['w'],l['h'],l['groupCount'],l['frameCount'],l['returnCount'],l['hidden'],l['skipHidden'])==(v,w,h,int(want),int(want),int(want),True,True)
 assert len(seen)==(168 if want else 68) and {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file() and not p.is_symlink() for p in a.evidence.iterdir())
 return {'classification':'observed_native_selected_camera_frame' if want else 'observed_missing_selected_camera_frame','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':len(seen),'noJs':2}
def self_test():
 for w,h,b in ((2,2,b'\0'*16),(2,2,b'\0'*12),(0,1,b'')):
  try:healthy_pixels(b,w,h)
  except AssertionError:continue
  raise AssertionError('invalid complete CPU buffer admitted')
 for x in (False,0,-1,2**53):
  try:idval(x)
  except AssertionError:continue
  raise AssertionError('invalid actual process-local identity admitted')
 for b in (b'',b'glTF'+b'\0'*24,struct.pack('<4sII',b'glTF',2,12)):
  try:glb_chunks(b)
  except (AssertionError,struct.error):continue
  raise AssertionError('malformed GLB admitted')
 # Mathematical reference only: one exact centered camera and a target drift,
 # incorrect distance and nonfinite eye rejection. No browser or native claim.
 r=hypot(1,.5)*3.8;d={'time':0,'camera':{'eye':[6,0,r],'target':CENTER,'up':[0,1,0],'fov_y':radians(34),'aspect':4/3,'near':.05,'far':r*24}}
 camera_pose(d,CENTER,128,96,0,0,0,1,False);projected(d)
 for mutate in (lambda c:c.update(target=[5,0,0]),lambda c:c.update(eye=[6,0,2*r]),lambda c:c.update(eye=[float('inf'),0,r])):
  e=copy.deepcopy(d);mutate(e['camera'])
  try:camera_pose(e,CENTER,128,96,0,0,0,1,False)
  except AssertionError:continue
  raise AssertionError('malformed selected camera admitted')
 print('R81 parser-only: three bad CPU buffers, four bad IDs, three malformed GLBs and three wrong camera poses rejected; no runtime claim.')
def main():
 p=argparse.ArgumentParser()
 p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
 for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence'):p.add_argument('--'+n,type=Path)
 for n in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+n)
 a=p.parse_args()
 if a.self_test:self_test();return
 assert a.expect and all(getattr(a,n.replace('-','_')) is not None for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence','expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'))
 print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
if __name__=='__main__':main()
