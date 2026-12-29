"""Strict R93 actual visible meshless static local group camera framing and retained direct-mesh/history/visibility/disclosure controls."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite,isclose,sin,cos,tan,radians,hypot,sqrt
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys,io,math
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual CPU Studio camera-only framing of visible meshless selected static local GLB group descendants; direct mesh framing retained; no scene edit or GPU claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r93_frame_group_tests.rs','scripts/r93-studio-frame-group/browser.cjs','scripts/r93-studio-frame-group/verify-frame-group.py')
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
 files=b['inputs']['files'];names=set(G(B,'ls-files','-z').decode().rstrip('\0').split('\0'));sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import input_snapshot
 assert input_snapshot(B,names,'studio')==b['inputs']
 for n,dig in [('apps/studio/src/r80_local_translation_tests.rs','01dc426320f50144ed393ab0de97c3aefe6c0f839ee2e6a052d40b9a0355d302'),('scripts/r80-studio-local-translation/translation-browser.cjs','72b1f19df093a350c98ca6f00c3c06933d2b6919226e73ca3ffd1737be6729f9'),('scripts/r80-studio-local-translation/verify-translation.py','a1b01a78517c1cfce6972cf4c6102946bfd725396b7b62a29695a723a7b2ec31')]:
  for r in (T,B):assert H(G(r,'show','HEAD:'+n))==H((r/n).read_bytes())==dig,n
 assert H(json.dumps(dict(sorted(files.items())),separators=(',',':')).encode())==b['inputs']['sha256']
 for n,dig in [('apps/studio/src/r89_local_scale_tests.rs','2c50cdb5bcc2fd367039975063219ac27c921937b8807cdbd808f32a42313b82'),('scripts/r89-studio-local-scale/scale-browser.cjs','39f3d6af9f51795ce606b38ab40031268c88fac3dc288068703ba2ac560f8223'),('scripts/r89-studio-local-scale/verify-scale.py','c356e0dbd13aefdccf7401f9254753bfce68fc4a742cb01de934f3e07b23c28d')]:
  for r in (T,B):assert H(G(r,'show','HEAD:'+n))==H((r/n).read_bytes())==dig,n
 for n,dig in [('apps/studio/src/r83_authored_roughness_tests.rs', '946071447d4a1e00aceb0d44dde23b7d2081677207565624755d8742aa3f8fe3'), ('scripts/r83-studio-authored-roughness/roughness-browser.cjs', '783b4626b2d8ffc5d1acbf9a6d2ddffb42be145f098d4e39a7a02b0e9c0c816c'), ('scripts/r83-studio-authored-roughness/verify-roughness.py', 'df73b53d6c101674515fc930ad4be457a5502f9ef05fd8733ecc7360ff43fa37'), ('apps/studio/src/r90_local_rotation_tests.rs', '7152930b2acfa2028d8b76722a4659943a42e4d9f69d12ba2ec334185b6bc857'), ('scripts/r90-studio-local-rotation/rotation-browser.cjs', 'd806a51c6a5b357948d8332ee6bcde74fc6d5721b92ace096b84f1bdfd888f16'), ('scripts/r90-studio-local-rotation/verify-rotation.py', '1bdf12d971156aafbfb85c62a19fe024eb138bab3bc864d28c0f1837d70a0802')]:
  for r in (T,B):assert H(G(r,'show','HEAD:'+n))==H((r/n).read_bytes())==dig,n
 for n,dig in [('apps/studio/src/r84_hierarchy_find_tests.rs', '6e4e4d1dd4582403ca7f7ded2f10563a9f6e37cb9c91aff31e59df08a2aaa37e'), ('scripts/r84-studio-hierarchy-find/find-browser.cjs', '114a43b99af863c2979f081a67a3b5cc07b6febcbee8ed09ac9b96f937689913'), ('scripts/r84-studio-hierarchy-find/verify-find.py', '53f13ddfa45c14765a62401edde6d5787405aa37b714ddbb850f185ab17f03eb'), ('apps/studio/src/r87_local_visibility_tests.rs', 'a2aefaaaf406968a36d08318a875cfb432b58b5d0edce482a503d5aaec909821'), ('scripts/r87-studio-local-visibility/visibility-browser.cjs', '56ca6c7018c9c85af3164a21fcceaceb431569658b90ab50edf3c3980c9cd4c2'), ('scripts/r87-studio-local-visibility/verify-visibility.py', '4d7b5e313720e43a709da888b6539f81ae03e5e8cced7df2064970281b0aff74'), ('apps/studio/src/r91_authored_base_color_tests.rs', 'efb185c3f0e13eb4b42ce1f6abb36f325d30591c892f2cf6cf0ee29837e0a3aa'), ('scripts/r91-studio-authored-base-color/browser.cjs', '63d96083c6bb246310bdc4c457bbec6215c094ab7226aff9fe66f025e8b3aa51'), ('scripts/r91-studio-authored-base-color/verify.py', '02ad62faede3254d970df70a50e5ffdd3a2309608ac45f63f01843546b473283')]:
  for r in (T,B):assert H(G(r,'show','HEAD:'+n))==H((r/n).read_bytes())==dig,n
 for n,dig in [('apps/studio/src/r81_frame_selected_tests.rs','aa71dd53ee56a630f6bbc0f9817c150b2e3d100cabfabfe78a6335a0cce13aa2'),('scripts/r81-studio-frame-selected/frame-browser.cjs','b0f2826cb3646384d88f6e233d1e48fa2a6ebd160f659a6cebd1a079026e213e'),('scripts/r81-studio-frame-selected/verify-frame.py','3759cf5d2aeafae8a767c3936d94b7bc47af85ad21affea97bb7d62646bcdfce'),('apps/studio/src/r92_hierarchy_disclosure_tests.rs','111b2c1f96890c5d3aa24d409d44ff03a7bcae058f0a77ba2383089d4c8f7f33'),('scripts/r92-studio-hierarchy-disclosure/browser.cjs','04c9515568f59cec0e3d8f091fc694ada86a929df2cdd38eb1a444781932af13'),('scripts/r92-studio-hierarchy-disclosure/verify.py','806103e9f98031f2dbaacaadade47ea37a094c45aeac60a4f4f03bea53d9c75b')]:
  for r in (T,B):assert H(G(r,'show','HEAD:'+n))==H((r/n).read_bytes())==dig,n
 for n,h in files.items():assert H(G(B,'show','HEAD:'+n))==H((B/n).read_bytes())==h,n
 assert b['outputs']=={'dist/Tria-Studio.html':H(studio)}
 m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",studio);assert m
 with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True))) as z:wasm=z.read(64*1024*1024+1)
 assert len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0' and H(wasm)==b['embedded_wasm_sha256']
 built={**pair(studio),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(files),'inputSha256':b['inputs']['sha256']};assert built==s['built']
 ob=a.origin.read_bytes();assert H(ob)==a.expected_origin_sha and pair(ob)==s['origin'];o=strict(ob)
 assert o['schema']=='tria-r93-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId'] and (bc,bt)==('5bfa7b5177bfd65b0f041a8860b88cca199b2974','ba5f3385d6c52e75049a7021a6c65dd2a2d8e965') and o['compileOrigin']=={'runId':int('52494851226'),'attempt':1,'job':'build'}
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'




NAMES=['R93Group','R93Left','R93Nested','R93Deep','R93OutlierGroup','R93Outlier','R93Outside','R93EmptyGroup','R93EmptyLeaf']
PARENTS=[None,0,0,2,0,4,None,None,7]
DEPTH=[0,1,1,2,1,2,0,0,1]
POS=[[1,.5,0],[-2,0,0],[2,1,0],[1,.25,0],[12,0,0],[0,0,0],[-25,0,0],[0,0,0],[0,0,0]]
SCALES=[[2,1,1],[1,1,1],[.5,2,1]]+[[1,1,1]]*6
MESH={1:0,3:1,5:2,6:3};COLORS=[[1,0,0,1],[0,0,1,1],[0,1,0,1],[1,.5,0,1]]
ASSET='r93-frame-group.glb';WIRE={'bytes':2100,'sha256':'d0f0b5bc6e9d81c7e9089e9ea4d06ec5ed6901848f11a0e0874f5c2ada859e1b'}
WHOLE=[.25,1.25,0];CHILD=[-3,.5,0];CENTER=[1.25,1.5,0]
VERTICES=[[-4,0,0],[-2,0,0],[-3,1,0],[5.5,1,0],[6.5,1,0],[6,3,0]]
FRAME='frame-selected';RETURN='return-previous-view';BRANCH='frame-selected-group';STATUS='frame-group-status'
NATIVE_ROWS=['whole','hidden','child-prepared','child-framed','child-returned','group-prepared','reference-framed','reference-restored','empty','group-hidden','group-visible-restored','fresh']
COMMON=['builtin','builtin-selected','local','outlier-selected','outlier-hidden','group-default','child','child-prepared','child-framed','child-returned','group-prepared','group-folded','gizmo-ready','gizmo-held','gizmo-cancelled','gizmo-hidden','group-unfolded','left-hidden','nested-hidden','empty-visible-group','group-visible-restored','empty-selected','group-hide','group-hidden','group-hide-undo','fresh']
DESIRED=['builtin-denied','no-selection-denied','hidden-outlier-denied','leaf-denied','stale-denied','unknown-denied','negative-denied','fraction-denied','unsafe-denied','nan-denied','infinite-denied','active-drag-denied','group-framed','repeat-denied','legacy-active-denied','group-returned','group-framed-reset','reset-after-group','group-reprepared','all-hidden-denied','empty-denied','hidden-group-denied','group-framed-fresh']
DENIALS=['builtin-denied','no-selection-denied','hidden-outlier-denied','leaf-denied','stale-denied','unknown-denied','negative-denied','fraction-denied','unsafe-denied','nan-denied','infinite-denied','active-drag-denied','repeat-denied','legacy-active-denied','all-hidden-denied','empty-denied','hidden-group-denied']
GROUP_FRAMED={'group-framed','repeat-denied','legacy-active-denied','group-framed-reset','group-framed-fresh'}
ORACLE={'schema':'tria-r93-native-frame-group-reference-v1','viewport':[128,96],'wholeBounds':[[-25.5,-.5,0],[26,3,0]],'groupBounds':[[-4,0,0],[6.5,3,0]],'groupTarget':CENTER,'nativeReferenceOnly':True,'actualDirectMeshFrameReturn':True,'meshlessGroupDirectDenied':True,'hiddenAndOutsideExcluded':True,'allGroupVerticesInside':True,'cameraOnlyDocumentGlbTreeExact':True,'fullReferenceRestoreExact':True,'visibilityUndoAndFreshExact':True,'rows':NATIVE_ROWS}
def exact(a,b):assert json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':'))
def idval(a,zero=False):
 assert type(a) is int and (0 if zero else 1)<=a<2**53;return a
def number(x):assert type(x) in (int,float) and isfinite(x);return x
def glb_chunks(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON' and n%4==0 and 20+n+8<=len(b)
 j=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0' and z%4==0 and 28+n+z==len(b)
 assert j['asset']['version']=='2.0' and not j.get('skins')
 return j,b[28+n:]
def decode(j,data,idx,width,types):
 a=j['accessors'][idx];bv=j['bufferViews'][a['bufferView']];assert bv['buffer']==0 and a['componentType'] in types and a['type']==('SCALAR' if width==1 else f'VEC{width}') and not a.get('sparse')
 n=a['count'];assert type(n) is int and n>0
 fmt={5126:'f',5121:'B',5123:'H',5125:'I'}[a['componentType']];e=struct.calcsize('<'+fmt*width);stride=bv.get('byteStride',e);start=bv.get('byteOffset',0);off=start+a.get('byteOffset',0)
 assert stride>=e and 0<=start<=off and off+(n-1)*stride+e<=min(len(data),start+bv['byteLength'])
 return [struct.unpack_from('<'+fmt*width,data,off+i*stride) for i in range(n)]

def pos_normal_indices(j,data,prim):
 assert prim.get('mode',4)==4 and not prim.get('targets')
 attrs=prim['attributes']
 assert decode(j,data,attrs['POSITION'],3,{5126})==[(-.5,-.5,0.),(.5,-.5,0.),(0.,.5,0.)]
 assert decode(j,data,attrs['NORMAL'],3,{5126})==[(0.,0.,1.)]*3
 assert decode(j,data,prim['indices'],1,{5121,5123,5125})==[(0,),(1,),(2,)]
def material(j,p,color):
 m=j['materials'][idval(p['material'],True)];q=m['pbrMetallicRoughness']
 assert 'KHR_materials_unlit' in m.get('extensions',{}) and q['baseColorFactor']==color and m.get('doubleSided') is True and m.get('alphaMode','OPAQUE')=='OPAQUE'
def ids_from(values):
 r=[idval(x)for x in values];assert len(r)==9 and r==sorted(set(r));return r
def vec(v,n):assert isinstance(v,list)and len(v)==n;return [number(x)for x in v]
def near(a,b):assert isclose(number(a),number(b),rel_tol=5e-6,abs_tol=5e-6),(a,b)
def vecnear(a,b):
 for x,y in zip(vec(a,3),vec(b,3),strict=True):near(x,y)
def sub(a,b):return [x-y for x,y in zip(a,b,strict=True)]
def dot(a,b):return sum(x*y for x,y in zip(a,b,strict=True))
def cross(a,b):return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def unit(a):
 l=sqrt(dot(a,a));assert l>0;return [x/l for x in a]
def authored_glb(b):
 assert pair(b)==WIRE;j,data=glb_chunks(b);literal=struct.pack('<18f3H',-.5,-.5,0,.5,-.5,0,0,.5,0,*([0,0,1]*3),0,1,2)+b'\0\0'
 assert data==literal and j['buffers']==[{'byteLength':78}] and j['scene']==0 and j['scenes']==[{'nodes':[0,6,7]}] and len(j['nodes'])==9
 for i,n in enumerate(j['nodes']):
  assert n['name']==NAMES[i] and n.get('translation',[0,0,0])==POS[i] and n.get('scale',[1,1,1])==SCALES[i] and n.get('rotation',[0,0,0,1])==[0,0,0,1]
  assert n.get('children',[])==[k for k,p in enumerate(PARENTS)if p==i]
  assert n.get('mesh')==MESH.get(i)
 assert len(j['meshes'])==len(j['materials'])==4 and not j.get('animations')and not j.get('skins')
 for i,m in enumerate(j['meshes']):
  assert len(m['primitives'])==1;p=m['primitives'][0];assert p['material']==i;pos_normal_indices(j,data,p);material(j,p,COLORS[i])
def effective(i,hidden):
 while i is not None:
  if i in hidden:return False
  i=PARENTS[i]
 return True
def tree(rows,ids,selected,hidden):
 exact(rows,[{'id':ids[i],'name':name,'depth':DEPTH[i],'visible':i not in hidden,'selected':ids[i]==selected}for i,name in enumerate(NAMES)])
def parent_rows(rows,ids):
 exact(rows,[{'nodeId':str(ids[i]),'parentId':None if p is None else str(ids[p])}for i,p in enumerate(PARENTS)])
def scene_doc(b,local=True,hidden=frozenset(),held=False):
 d=strict(b);assert d['version']=='1.0.0' and set(d['camera'])=={'eye','target','up','fov_y','aspect','near','far'}
 c=d['camera']
 for k in ('eye','target','up'):vec(c[k],3)
 assert c['up']==[0,1,0] and 0<number(c['near'])<number(c['far']) and number(c['aspect'])>0
 near(c['fov_y'],radians(34))
 if not local:return d
 ns=d['nodes'];assert len(ns)==9 and [n['name']for n in ns]==NAMES
 for i,n in enumerate(ns):
  exact(n.get('parent'),PARENTS[i]);v=vec(n['translation'],3)
  if held and i==0:near(v[0],1.);near(v[2],0.);assert v[1]!=.5
  else:assert v==POS[i]
  assert vec(n['scale'],3)==SCALES[i] and vec(n['rotation'],4)==[0,0,0,1] and n['visible'] is (i not in hidden)
  if i not in MESH:assert all(n.get(k)is None for k in ('material','mesh','primitive'))
  else:assert type(n['material'])is int and n['material']>=0 and type(n['mesh'])is int and n['mesh']>=0
 return d
def exported_glb(b,hidden=frozenset(),held=False,doc=None):
 j,data=glb_chunks(b);ns=j['nodes'];idx=[i for i in range(9)if effective(i,hidden)];nmap={old:new for new,old in enumerate(idx)}
 assert [n['name']for n in ns[:-1]]==[NAMES[i]for i in idx] and j['scene']==0 and j['scenes']==[{'nodes':[nmap[i]for i in idx if PARENTS[i] is None]+[len(idx)]}] and not j.get('animations')
 sun=ns[-1];assert set(sun)=={'name','rotation','extensions'}and sun['name']=='sun'and sun['extensions']=={'KHR_lights_punctual':{'light':0}}
 assert isclose(sum(x*x for x in vec(sun['rotation'],4)),1.,rel_tol=2e-6,abs_tol=2e-6)
 assert j['extensions']=={'KHR_lights_punctual':{'lights':[{'color':[1.,.95689654,.9051724],'intensity':5.8,'type':'directional'}]}}
 for old,i in nmap.items():
  n=ns[i];v=vec(n.get('translation',[0,0,0]),3)
  if held and old==0:assert doc is not None and v==vec(doc['nodes'][0]['translation'],3)
  else:assert v==POS[old]
  assert vec(n.get('rotation',[0,0,0,1]),4)==[0,0,0,1]and vec(n.get('scale',[1,1,1]),3)==SCALES[old]
  exact(n.get('children',[]),[nmap[k]for k,p in enumerate(PARENTS)if p==old and k in nmap])
  if old not in MESH:assert 'mesh'not in n;continue
  ps=j['meshes'][idval(n['mesh'],True)]['primitives'];assert len(ps)==1;p=ps[0];pos_normal_indices(j,data,p);material(j,p,COLORS[MESH[old]])
 return j,data
def camera_pose(d,target,w,h,time,yaw,pitch,zoom,browser):
 c=d['camera'];assert vec(c['target'],3)==target;near(d['time'],time);near(c['aspect'],w/h)
 radius=hypot(5.25,1.5)if target==CENTER else hypot(1,.5)if target==CHILD else hypot(25.75,1.75)
 distance=radius*3.8*zoom*max(1,h/w);angle=yaw+(time*.22 if browser else 0)
 vecnear(c['eye'],[target[0]+sin(angle)*cos(pitch)*distance,target[1]+sin(pitch)*distance,target[2]+cos(angle)*cos(pitch)*distance])
 near(c['near'],max(.05,distance*.004));near(c['far'],max(80,distance*24))
def projected(d):
 c=d['camera'];f=unit(sub(c['target'],c['eye']));right=unit(cross(f,c['up']));up=cross(right,f);t=tan(c['fov_y']/2)
 for v in VERTICES:
  q=sub(v,c['eye']);z=dot(q,f);assert c['near']<z<c['far']
  assert abs(dot(q,right)/(z*t*c['aspect']))<1 and abs(dot(q,up)/(z*t))<1
def camera_delta(a,b):
 aa=strict(a);bb=strict(b);assert aa['camera']!=bb['camera'];bb['camera']=aa['camera'];exact(aa,bb)
def visibility_delta(a,b,changes):
 aa=strict(a);bb=strict(b)
 for i,pre,after in changes:
  assert aa['nodes'][i]['visible'] is pre and bb['nodes'][i]['visible'] is after;bb['nodes'][i]['visible']=pre
 exact(aa,bb)
def native(a,d):
 r=a.oracle;raw=(r/'oracle.json').read_bytes();assert H(raw)==a.expected_oracle_sha and pair(raw)==d['oracle'];o=strict(raw)
 old,new=ids_from(o['ids']),ids_from(o['freshIds']);assert old[-1]<new[0];exact({k:v for k,v in o.items()if k not in ('ids','freshIds')},ORACLE)
 ob=a.native_origin.read_bytes();assert H(ob)==a.expected_native_origin_sha;origin=strict(ob)
 assert origin['schema']=='tria-r93-native-frame-group-origin-v1'and origin['mode']=='fresh_for_observation'and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']}and origin['nativeExit']==0 and origin['oracle']==pair(raw)
 assert origin['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k]for k in ('runId','attempt','job')}}
 names={'oracle.json',ASSET}|{f'{n}.{x}'for n in NATIVE_ROWS for x in ('rgba','json','glb','tree.json')}
 assert len(names)==50 and {p.name for p in r.iterdir()}==names and all(p.is_file()and not p.is_symlink()for p in r.iterdir())
 rows={n:(r/n).read_bytes()for n in names};assert origin['files']=={k:pair(v)for k,v in rows.items()};assert pair(rows[ASSET])==d['nativeAsset'];authored_glb(rows[ASSET])
 ss={}
 for n in NATIVE_ROWS:
  p,j,g,t=[rows[n+'.'+x]for x in ('rgba','json','glb','tree.json')];hidden=set()if n in ('whole','fresh')else {0,4}if n=='group-hidden'else {4}
  healthy_pixels(p,128,96);dd=scene_doc(j,True,hidden);exported_glb(g,hidden)
  sel=None if n in ('whole','fresh')else old[4]if n=='hidden'else old[1]if n.startswith('child')else old[7]if n=='empty'else old[0]
  tree(strict(t),new if n=='fresh'else old,sel,hidden)
  target=CHILD if n=='child-framed'else CENTER if n=='reference-framed'else WHOLE
  at_default=n in ('whole','hidden','fresh');camera_pose(dd,target,128,96,0.0 if at_default else .4,.45,.24,1. if at_default or n in ('child-framed','reference-framed')else .85,False)
  if n=='reference-framed':projected(dd)
  ss[n]=(p,j,g,t)
 assert ss['whole'][:3]==ss['fresh'][:3] and ss['child-prepared']==ss['child-returned'] and ss['group-prepared']==ss['reference-restored']==ss['group-visible-restored']
 for before,after in [('child-prepared','child-framed'),('group-prepared','reference-framed')]:
  camera_delta(ss[before][1],ss[after][1]);assert ss[before][0]!=ss[after][0] and ss[before][2:]==ss[after][2:]
 visibility_delta(ss['whole'][1],ss['hidden'][1],[(4,True,False)]);assert ss['whole'][2]!=ss['hidden'][2]
 visibility_delta(ss['group-prepared'][1],ss['group-hidden'][1],[(0,True,False)]);assert ss['group-prepared'][2]!=ss['group-hidden'][2]
 assert ss['empty'][1:3]==ss['group-prepared'][1:3]
 return {'files':50,'completeCpuRgba':12,'nativeReferenceOnly':True,'actualDirectMeshFrameReturn':True,'meshlessGroupDirectDenied':True,'hiddenAndOutsideExcluded':True,'allGroupVerticesInside':True,'cameraOnlyDocumentGlbTreeExact':True,'fullReferenceRestoreExact':True,'visibilityUndoAndFreshExact':True,'freshNodeIds':old+new}
def state(s,scene):
 assert s['scene']==scene and s['t']in (0,.4)and s['playing']is s['busy']is False and s['backend']=='CPU · Rust/WASM'and s['engine']=='cpu'
 address=s['address'];assert address['path']=='/tria-rs/studio/'and address['search']=='?scene=gltf-pbr-gallery&keep=opaque%20value'and address['hash']=='#cpu'and address['navigation']==1 and number(address['timeOrigin'])>0
 assert type(s['serial'])is int and s['serial']>0 and all(type(n)is int and n>0 for n in s['physical'])and all(type(s[k])is bool for k in ('undo','redo','staticExport','dragging'))
 assert s['gizmo']['mode']=='Translate'and s['gizmo']['requestedSpace']==s['gizmo']['effectiveSpace']=='World'and type(s['gizmo']['hasTarget'])is bool
 assert float(s['settings']['scrub'])==s['t']and s['settings']['timeval']==f"{s['t']:.2f}s"
 for k in ('yaw','pitch','zoom'):number(s[k])
 assert .22<=s['zoom']<=3.6
def target_state(s,want,direct=None,branch=None,active=False):
 q=s['controls'];assert s['nativeMethods']==[want,want];exact(s['direct'],{'nodeId':None if direct is None else str(direct),'active':active})
 for button,text,available in [(q['direct'],'Frame selected',direct is not None and not active),(q['back'],'Return to previous view',active)]:
  assert button['count']==1 and button['tag']=='BUTTON'and button['type']=='button'and button['text']==text and 'frame-selection-status'in button['describedBy'].split()and button['disabled']is False
  assert button['ariaDisabled']==str(not available or s['busy']or s['dragging']).lower()
 if not want:assert q['group']is False and q['branch']is None and s['branchNative']is None;return
 assert q['group']is True and q['role']=='group'and q['label']=='Frame hierarchy group'and q['hidden']is False and q['status']['role']=='status'and q['status']['live']=='polite'and q['status']['text']
 b=q['branch'];assert b['count']==1 and b['tag']=='BUTTON'and b['type']=='button'and b['text']=='Frame selected group'and STATUS in b['describedBy'].split()
 exact(s['branchNative'],{'nodeId':None if branch is None else str(branch),'active':active})
 disabled=branch is None or active or s['busy']or s['dragging'];assert b['disabled']is disabled and b['ariaDisabled']==str(disabled).lower()and b['tabIndex']==(-1 if disabled else 0)
def identity(s,ids,hidden,sel):
 tree(s['tree'],ids,sel,hidden);parent_rows(s['parents'],ids);assert [x['id']for x in s['hierarchy']]==ids
 assert sum(x['tabIndex']==0 for x in s['hierarchy'])==1 and all(x['tabIndex']==-1 for x in s['hierarchy']if x['hidden'])
 for n,h in zip(s['tree'],s['hierarchy'],strict=True):assert h['selected']==str(n['selected']).lower()
 if sel is not None:assert s['nativeName']==s['picked']==NAMES[ids.index(sel)]
 else:assert not s['nativeName']
def focus_target(f,id):
 assert f['id']==id and f['focusVisible']is f['documentHasFocus']is True and f['outlineStyle']!='none'and number(f['outlineWidth'])>=2
 r=f['rect'];w,h=f['viewport'];assert number(r['w'])>=44 and number(r['h'])>=44 and number(r['x'])>=-1 and number(r['y'])>=-1 and r['x']+r['w']<=w+1 and r['y']+r['h']<=h+1 and f['scrollWidth']<=w+1
def stable(a,b,selection=True,view=True,history=True,framing=True,settings=True,fold=True):
 for k in ('scene','t','playing','busy','dragging','backend','engine','staticExport','address','physical'):exact(a[k],b[k])
 if view:
  for k in ('yaw','pitch','zoom'):exact(a[k],b[k])
 if selection:
  for k in ('tree','parents','nativeName','picked','gizmo'):exact(a[k],b[k])
 if history:
  for k in ('undo','redo'):exact(a[k],b[k])
 if framing:
  for k in ('direct','branchNative'):exact(a[k],b[k])
 if settings:exact(a['settings'],b['settings'])
 if fold:exact([{k:x[k]for k in ('id','hidden','expanded','level')}for x in a['hierarchy']],[{k:x[k]for k in ('id','hidden','expanded','level')}for x in b['hierarchy']])
def rawfile(a,ref,name,seen):
 assert ref['file']==name and PurePosixPath(name).name==name and name not in seen;seen.add(name)
 p=a.evidence/name;assert p.is_file()and not p.is_symlink();b=p.read_bytes();assert pair(b)=={k:ref[k]for k in ('bytes','sha256')};return b
def capture(a,row,view,name,seen,want,ids,fresh):
 s=row['state'];scene=0 if name.startswith('builtin')else 10;state(s,scene);n=view+'-'+name;f=row['pixels'];p=rawfile(a,f,n+'.rgba',seen);assert [f['w'],f['h']]==s['physical']and f['serial']==s['serial'];healthy_pixels(p,f['w'],f['h'])
 raw=rawfile(a,row['document'],n+'.json',seen);tr=rawfile(a,row['hierarchy'],n+'.tree.json',seen);exact(strict(tr),{'tree':s['tree'],'parents':s['parents']})
 if scene==0:
  assert s['gizmo']['hasTarget'] is bool(s['nativeName'])
  assert s['staticExport']is False and row['asset']is None;scene_doc(raw,False);target_state(s,want);return s,p,raw,None,tr
 assert s['staticExport']is True;glb=rawfile(a,row['asset'],n+'.glb',seen)
 hidden=set() if name in ('local','no-selection-denied','outlier-selected','fresh') else {4,1}if name=='left-hidden' else {4,1,2}if name in ('nested-hidden','empty-visible-group','all-hidden-denied') else {4,0}if name in ('group-hidden','hidden-group-denied')else {4}
 held=name in ('gizmo-held','active-drag-denied');dd=scene_doc(raw,True,hidden,held);exported_glb(glb,hidden,held,dd)
 if name in ('local','no-selection-denied','fresh'):sel=None
 elif name in ('outlier-selected','outlier-hidden','hidden-outlier-denied'):sel=ids[4]
 elif name in ('child','leaf-denied','child-prepared','child-framed','child-returned','left-hidden'):sel=ids[1]
 elif name=='nested-hidden':sel=ids[2]
 elif name in ('empty-selected','empty-denied'):sel=ids[7]
 else:sel=ids[0]
 identity(s,fresh if name=='fresh'else ids,hidden,sel)
 assert s['gizmo']['hasTarget'] is (sel is not None and effective(ids.index(sel),hidden))
 active=name=='child-framed'or name in GROUP_FRAMED;d=ids[1]if sel==ids[1]and 1 not in hidden else None
 group=ids[0]if sel==ids[0]and effective(0,hidden)and any(effective(x,hidden)for x in (1,3,5))else ids[4]if sel==ids[4]and effective(5,hidden)else None
 target_state(s,want,d,group,active)
 cam=CHILD if name=='child-framed'else CENTER if name in GROUP_FRAMED else WHOLE
 camera_pose(dd,cam,f['w'],f['h'],s['t'],s['yaw'],s['pitch'],s['zoom'],True)
 if cam==CENTER:projected(dd)
 return s,p,raw,glb,tr
def equal(a,b,pixels=True,tree=True):
 for i in range(1,5):
  if (i!=1 or pixels)and (i!=4 or tree):assert a[i]==b[i],i
def no_change(a,b):stable(a[0],b[0]);assert a[0]['serial']==b[0]['serial'];equal(a,b)
def camera_only(a,b):
 camera_delta(a[2],b[2]);assert a[1]!=b[1]and a[3:]==b[3:];stable(a[0],b[0],view=False,framing=False)
 assert a[0]['yaw']==b[0]['yaw']and a[0]['pitch']==b[0]['pitch']and b[0]['zoom']==1 and b[0]['serial']>a[0]['serial']
def choose(meta,row,id,name,view):
 s=row[0];assert meta['id']==id and meta['name']==name and meta['activation']==('touch'if view=='mobile'else'keyboard')and s['nativeName']==s['picked']==name and [x['id']for x in s['tree']if x['selected']]==[id]and next(x for x in s['hierarchy']if x['id']==id)['tabIndex']==0
 if view=='desktop':assert meta['focus']['nodeId']==id and meta['focus']['focusVisible']is meta['focus']['documentHasFocus']is True
def action(q,id,view,render=True):
 assert q['id']==id and q['activation']==('touch'if view=='mobile'else'keyboard')and q['event']['id']==id and q['event']['trusted']is True and (q['event']['detail']==0)==(view=='desktop')
 r=q['rect'];w,h=q['beforeFocus']['viewport'];assert number(r['w'])>=44 and number(r['h'])>=44 and number(r['x'])>=-1 and number(r['y'])>=-1 and r['x']+r['w']<=w+1 and r['y']+r['h']<=h+1
 if view=='desktop':focus_target(q['beforeFocus'],id);assert q['centerHit']is None
 else:assert q['centerHit']is True
 assert (q['serialAfter']>q['serialBefore'])if render else(q['serialAfter']==q['serialBefore'])
def transportation(q,id,view):assert q['id']==id and q['activation']==('touch'if view=='mobile'else'pointer')and q['serialAfter']>q['serialBefore']
def clock(q,view):
 transportation(q['zoom'],'in',view);assert q['clock']['focus']['id']=='scrub'and q['clock']['keys']==20 and q['clock']['value']==.4
def verify(a,d):
 assert d['schema']=='tria-r93-studio-frame-group-v1'and d['scope']==SCOPE and d['signals']=={'errors':[],'external':[],'http':[]}and d['playwright']=='1.62.1'and re.fullmatch(r'\d+(?:\.\d+){3}',d['browser'])
 want=a.expect=='desired';assert d['targetPassed']is want and a.runner_exit.read_text().strip()==('0'if want else'1')
 built=provenance(a,d);nr=native(a,d);seen=set();views=[]
 for l,(view,w,h)in zip(d['lanes'],VIEWS,strict=True):
  assert (l['view'],l['w'],l['h'],l['want'],l['downloads'])==(view,w,h,want,0)and l['oldDirectGroupDenied']is True
  ids=ids_from(l['ids']);fresh=ids_from(l['freshIds']);assert ids[-1]<fresh[0]
  names=COMMON+(DESIRED if want else []);assert set(l['caps'])==set(names)
  before_count=len(seen);rows={n:capture(a,l['caps'][n],view,n,seen,want,ids,fresh)for n in names};A=l['actions']
  b=rows['builtin'][0];q=A['builtin'];i=q['index'];assert type(i)is int and i==next(i for i,x in enumerate(b['tree'])if x['visible']and x['name']);bn=b['tree'][i];idval(bn['id'],True);choose(q,rows['builtin-selected'],bn['id'],bn['name'],view);equal(rows['builtin'],rows['builtin-selected'],False,False)
  for file in ('file','refile'):assert l[file]==[{'name':ASSET,'bytes':WIRE['bytes']}]
  assert l['skip']['id']=='studio-skip-viewport'and l['skip']['focusVisible']is True
  for key,n,i in [('outlier','outlier-selected',4),('groupDefault','group-default',0),('child','child',1),('group','group-prepared',0),('left','left-hidden',1),('nested','nested-hidden',2),('emptyVisible','empty-visible-group',0),('empty','empty-selected',7),('groupHideSelect','group-hide',0)]:
   choose(A[key],rows[n],ids[i],NAMES[i],view)
  for key,button in [('hideOutlier','toggle-local-visibility'),('legacyFrame',FRAME),('legacyReturn',RETURN),('gizmoShow','gizmo-visible'),('gizmoHide','gizmo-visible'),('hideLeft','toggle-local-visibility'),('hideNested','toggle-local-visibility'),('undoNested','undo-edit'),('undoLeft','undo-edit'),('hideGroup','toggle-local-visibility'),('undoGroup','undo-edit')]:action(A[key],button,view)
  for key in ('fold','unfold'):action(A[key],'toggle-hierarchy-branch',view,False)
  kl=A['legacyInspectorTab'];assert kl['legacyFocus']['active']['id']=='apply-local-translation'and kl['frameNext']['id']==FRAME and kl['frameNext']['focusVisible']is True and kl['frameBack']['id']=='apply-local-translation'and kl['frameBack']['focusVisible']is True
  clock(A['prepareChild'],view)
  visibility_delta(rows['outlier-selected'][2],rows['outlier-hidden'][2],[(4,True,False)]);assert rows['outlier-selected'][3]!=rows['outlier-hidden'][3]
  equal(rows['group-default'],rows['child'],False,False)
  camera_only(rows['child-prepared'],rows['child-framed']);equal(rows['child-prepared'],rows['child-returned']);stable(rows['child-prepared'][0],rows['child-returned'][0])
  gp,folded,gr,held,gc,gh=[rows[n]for n in ('group-prepared','group-folded','gizmo-ready','gizmo-held','gizmo-cancelled','gizmo-hidden')]
  assert folded[0]['hierarchy'][0]['expanded']=='false'and all(x['hidden']for x in folded[0]['hierarchy'][1:6]);equal(gp,folded);stable(gp[0],folded[0],fold=False);assert gp[0]['serial']==folded[0]['serial']
  equal(folded,gr,False);assert gr[0]['gizmo']['visible']is True and held[0]['gizmo']['visible']is True and held[0]['dragging']is True and held[3]!=gr[3] and held[0]['undo']is True and held[0]['redo']is False
  hd=strict(held[2]);gd=strict(gr[2]);assert hd['nodes'][0]['translation']!=gd['nodes'][0]['translation'];hd['nodes'][0]['translation']=gd['nodes'][0]['translation'];exact(hd,gd)
  equal(gr,gc,False);assert gc[0]['dragging']is False;equal(folded,gh);stable(folded[0],gh[0])
  gest=A['gizmoGesture'];pointer='touch'if view=='mobile'else'mouse';owner=gest['owner'];assert type(owner)is int and owner>=0 and gest['pointerType']==pointer and gest['down']['id']==owner and gest['down']['trusted']is True and gest['captureAtStart']is gest['heldCapture']is True and gest['captureAfter']is False
  pts=gest['points'];assert pts['hits']==['CANVAS','CANVAS'];vw,vh=pts['viewport']
  for v in (pts['start'],pts['end']):
   assert 0<=number(v['x'])<vw and 0<=number(v['y'])<vh and all(abs(number(q))<1 for q in v['ndc'])
  assert hypot(pts['start']['x']-pts['end']['x'],pts['start']['y']-pts['end']['y'])>4
  ev=gest['events'];assert all(x['trusted']is True for x in ev)
  for kind in ('pointerdown','pointermove','pointercancel'if view=='mobile'else'pointerup'):assert any(x['type']==kind and x['id']==owner and x['pointerType']==pointer for x in ev)
  assert gest['cancel']==('touchCancel'if view=='mobile'else'Escape')
  if want:
   gf,ret,fr,reset,reprep=[rows[n]for n in ('group-framed','group-returned','group-framed-reset','reset-after-group','group-reprepared')]
   camera_only(gh,gf);projected(strict(gf[2]));equal(gh,ret);stable(gh[0],ret[0]);equal(gf,fr);equal(rows['group-default'],reset);equal(gh,reprep);clock(A['reprepare'],view);transportation(A['reset'],'reset',view)
   for k,id in [('groupFrame',BRANCH),('groupReturn',RETURN),('groupFrameReset',BRANCH),('groupFrameFresh',BRANCH)]:action(A[k],id,view)
   assert [q['name']for q in l['denials']]==DENIALS
   spec=[('builtin-selected',bn['id'],'false','group'),('local',ids[0],'false','group'),('outlier-hidden',ids[4],'false','group'),('child',ids[1],'false','group'),('group-prepared',ids[1],'false','group'),('group-prepared','maxsafe','false','group'),('group-prepared','negative','id','group'),('group-prepared','fraction','id','group'),('group-prepared','unsafe','id','group'),('group-prepared','nan','id','group'),('group-prepared','infinite','id','group'),('gizmo-held',ids[0],'false','group'),('group-framed',ids[0],'false','group'),('group-framed',ids[0],'false','legacy'),('empty-visible-group',ids[0],'false','group'),('empty-selected',ids[7],'false','group'),('group-hidden',ids[0],'false','group')]
   fmt={'maxsafe':str(2**53-1),'negative':'-1','fraction':'1.5','unsafe':str(2**53),'nan':'NaN','infinite':'Infinity'}
   for z,(before,arg,k,method)in zip(l['denials'],spec,strict=True):
    exact(z['arg'],arg);assert (z['kind'],z['method'])==(k,method);res=z['result'];assert res['actualArg']==(fmt[arg]if isinstance(arg,str)else str(arg))
    if k=='false':assert res['returned']is False and res['threw']is False
    else:assert res['returned']is None and res['threw']is True and re.search('safe|integer|id',res['message'],re.I)
    no_change(rows[before],rows[z['name']])
   camera_only(rows['group-hide-undo'],rows['group-framed-fresh']);projected(strict(rows['group-framed-fresh'][2]))
  else:assert l['denials']==[]and not any(k in A for k in ('groupFrame','groupReturn','groupFrameReset','groupFrameFresh'))
  gu,lh,nh,empty,rv,gb,hb,hu,fresh_row=[rows[n]for n in ('group-unfolded','left-hidden','nested-hidden','empty-visible-group','group-visible-restored','group-hide','group-hidden','group-hide-undo','fresh')]
  equal(gp,gu);assert gu[0]['hierarchy'][0]['expanded']=='true'and not any(x['hidden']for x in gu[0]['hierarchy'])
  visibility_delta(gu[2],lh[2],[(1,True,False)]);visibility_delta(lh[2],nh[2],[(2,True,False)]);equal(nh,empty,False,False);assert empty[0]['tree'][0]['visible']is True and empty[0]['tree'][6]['visible']is True
  equal(gp,rv);assert rv[0]['undo']is rv[0]['redo']is True;equal(rv,gb);visibility_delta(gb[2],hb[2],[(0,True,False)]);assert gb[3]!=hb[3];equal(gb,hu);assert hu[0]['undo']is hu[0]['redo']is True
  equal(rows['local'],fresh_row,True,False);assert fresh_row[0]['undo']is fresh_row[0]['redo']is False and not fresh_row[0]['nativeName'] and not any(x['hidden']for x in fresh_row[0]['hierarchy'])and fresh_row[0]['hierarchy'][0]['expanded']=='true'
  rawcount=len(seen)-before_count;assert rawcount==(193 if want else 102)
  views.append({'view':view,'actualTarget':want,'retainedDirectMeshFrameReturn':True,'retainedHierarchyVisibilityGesture':True,'visibleGroupBoundsFit':want,'cameraOnlyFullDocumentGlbTreeExact':want,'pausedReturnFullRawExact':want,'actualTypedDenials':len(l['denials']),'rawFiles':rawcount,'nativeIds':ids,'freshIds':fresh})
 assert len(d['noJs'])==2
 for n,(v,w,h)in zip(d['noJs'],VIEWS,strict=True):
  exact(n,{'view':v,'w':w,'h':h,'groupCount':int(want),'hidden':True,'buttonCount':int(want),'oldFrameHidden':True,'skipHidden':True})
 assert len(seen)==(386 if want else 204)and {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file()and not p.is_symlink()for p in a.evidence.iterdir())
 return {'classification':'observed_meshless_group_camera_frame'if want else'observed_missing_group_camera_frame','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':len(seen),'noJs':2}
def self_test():
 for w,h,b in ((2,2,b'\0'*16),(2,2,b'\0'*12),(0,1,b'')):
  try:healthy_pixels(b,w,h)
  except AssertionError:continue
  raise AssertionError('invalid CPU buffer admitted')
 for x in (False,0,-1,2**53):
  try:idval(x)
  except AssertionError:continue
  raise AssertionError('invalid imported ID admitted')
 for b in (b'',b'glTF'+b'\0'*24,struct.pack('<4sII',b'glTF',2,12)):
  try:glb_chunks(b)
  except (AssertionError,struct.error):continue
  raise AssertionError('malformed GLB admitted')
 r=hypot(5.25,1.5)*3.8;d={'time':0,'camera':{'eye':[CENTER[0],CENTER[1],r],'target':CENTER,'up':[0,1,0],'fov_y':radians(34),'aspect':4/3,'near':max(.05,r*.004),'far':max(80,r*24)}}
 camera_pose(d,CENTER,128,96,0,0,0,1,False);projected(d);assert not effective(5,{4})and effective(3,{4})and not effective(1,{0})
 for mutate in (lambda c:c.update(target=[1,1.5,0]),lambda c:c.update(eye=[CENTER[0],CENTER[1],2*r]),lambda c:c.update(eye=[float('inf'),0,r])):
  e=copy.deepcopy(d);mutate(e['camera'])
  try:camera_pose(e,CENTER,128,96,0,0,0,1,False)
  except AssertionError:continue
  raise AssertionError('wrong group camera admitted')
 print('R93 parser-only: CPU buffers, imported IDs, GLB, hierarchy visibility and wrong group camera rejected. No runtime claim.')
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
 for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence'):p.add_argument('--'+n,type=Path)
 for n in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+n)
 a=p.parse_args()
 if a.self_test:self_test();return
 assert a.expect and all(getattr(a,n.replace('-','_'))is not None for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence','expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'))
 print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
if __name__=='__main__':main()
