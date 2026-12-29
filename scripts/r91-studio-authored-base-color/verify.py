"""Strict R91 real authored linear base RGB with retained roughness, temporary override, native history and complete exports."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite,isclose
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys,io,math
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual CPU Studio explicit linear authored RGB for one eligible uniquely owned opaque untextured Standard static local GLB material; one history command; retained roughness, temporary override, complete exports; no sRGB/alpha/shared/animation/GPU claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r91_authored_base_color_tests.rs','scripts/r91-studio-authored-base-color/browser.cjs','scripts/r91-studio-authored-base-color/verify.py')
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
 for n,h in files.items():assert H(G(B,'show','HEAD:'+n))==H((B/n).read_bytes())==h,n
 assert b['outputs']=={'dist/Tria-Studio.html':H(studio)}
 m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",studio);assert m
 with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True))) as z:wasm=z.read(64*1024*1024+1)
 assert len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0' and H(wasm)==b['embedded_wasm_sha256']
 built={**pair(studio),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(files),'inputSha256':b['inputs']['sha256']};assert built==s['built']
 ob=a.origin.read_bytes();assert H(ob)==a.expected_origin_sha and pair(ob)==s['origin'];o=strict(ob)
 assert o['schema']=='tria-r91-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId'] and (bc,bt)==('eee52470ff5aa435c6b93271e918ae0a86987125','81e16a1d91f1b251d0292625295209d85ab0b5db') and o['compileOrigin']=={'runId':52445763157,'attempt':1,'job':'build'}
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'





NAMES=['R91Root','R91Unique','R91SharedA','R91SharedB']
WIRES={'static':'r91-base-color.glb','animated':'r91-animated.glb','unsupported':'r91-unsupported.glb'}
WIRE_PAIRS={'static': {'bytes': 1444, 'sha256': '8e16013fd705ca52dcfa08c3e0e9d347ffec5056db9c15ba60d260032253f741'}, 'animated': {'bytes': 1876, 'sha256': '952c9716f5b3746442087271d8fa92f0f07e5f725dbb06fb5382afa0a771eb7e'}, 'unsupported': {'bytes': 2300, 'sha256': '91a2256440f2f9df8b833581a5d15e40cddf0b09befd90518497279f86a8b3f0'}}
GROUP='authored-base-color-controls';STATUS='authored-base-color-status';APPLY='apply-authored-base-color';IDS=['authored-base-color-r','authored-base-color-g','authored-base-color-b']
BEFORE=[.875,.25,.125,1];AFTER=[.125,.75,.875,1];SHARED=[.25,.5,.875,1]
FROM=.125;TO=.875
NATIVE_ROWS=['before','roughness-edited','roughness-undo','roughness-redo','roughness-restored','temporary','temporary-reset','reference-edited','reference-undo','reference-redo','fresh']
COMMON_ROWS=['builtin', 'builtin-selected', 'animated', 'animated-selected', 'unsupported', 'multi', 'unlit', 'texture', 'local', 'shared-a', 'shared-b', 'selected', 'roughness-draft', 'roughness-edited', 'roughness-undo', 'roughness-redo', 'roughness-restored', 'temporary', 'temporary-reset', 'gizmo-ready', 'gizmo-held', 'gizmo-cancelled', 'gizmo-hidden', 'fresh', 'fresh-selected', 'hidden-root', 'hidden-unique', 'visibility-restored', 'hidden-shared', 'remaining-shared', 'restored-shared']
DESIRED_ROWS=['draft-blank', 'denied-blank', 'draft-stale', 'stale-shared', 'reselected', 'draft-valid', 'draft-enter', 'applied', 'undone', 'redone', 'restored-color']
DENIAL_ROWS=['builtin-denied', 'animated-denied', 'multi-denied', 'unlit-denied', 'texture-denied', 'no-target', 'shared-a-denied', 'shared-b-denied', 'temporary-denied', 'active-drag', 'stale-selection', 'stale-after-apply', 'wrong-id', 'unknown-id', 'wrong-expected', 'rounded-stale-expected', 'no-op', 'rounded-noop', 'negative-id', 'fractional-id', 'oversize-id', 'nan-id', 'infinite-id', 'negative-next', 'over-one-next', 'negative-rounded-zero', 'over-one-rounded', 'nan-next', 'infinite-next', 'negative-expected', 'over-one-expected', 'nan-expected', 'prior-id', 'hidden-ancestor', 'deleted-shared', 'detached-share-denied']

EMPTY_ASSET={'builtin','builtin-selected','animated','animated-selected','builtin-denied','animated-denied'}
UNSUPPORTED_ROWS={'unsupported','multi','unlit','texture','multi-denied','unlit-denied','texture-denied'}
HIDDEN_ANCESTOR={'hidden-root','hidden-unique','hidden-ancestor'}
DELETED={'hidden-shared','remaining-shared','deleted-shared','detached-share-denied'}
COLOR_EDITED={'applied','redone','stale-after-apply'}
ROUGH_EDITED={'roughness-edited','roughness-redo'}
ORACLE={'schema':'tria-r91-native-base-color-reference-v1','viewport':[128,96],'nativeReferenceOnly':True,'uniqueAndSharedHandlesExact':True,'temporaryOverrideNotAuthored':True,'oldRoughnessHistoryExact':True,'oneExistingHistoryCommand':True,'earlierFrameImmutable':True,'completeUndoRedoExact':True,'animatedStaticExportDenied':True,'unsupportedBindingsAdmitted':True,'rows':NATIVE_ROWS}
V=[(1.,0.,0.),(-1.,0.,0.),(0.,1.,0.),(0.,-1.,0.),(0.,0.,1.),(0.,0.,-1.)]
POS=[tuple(x*.5 for x in v) for v in V]
IND=[4,0,2,4,2,1,4,1,3,4,3,0,5,2,0,5,1,2,5,3,1,5,0,3]
UV=[1.,.5,0.,.5,.5,1.,.5,0.,.75,.75,.25,.25]
COLORS=[BEFORE,SHARED,SHARED]
PNG='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGM40ODwHwAGBAKAhQLkFgAAAABJRU5ErkJggg=='
def exact(a,b):assert json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':'))
def idval(a,zero=False):
 assert type(a) is int and (0 if zero else 1)<=a<2**53;return a
def number(x):assert type(x) in (int,float) and isfinite(x);return x
def vec(v,n=3):assert isinstance(v,list) and len(v)==n;return [number(x) for x in v]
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
def geometry(j,data,prim,texture=False):
 assert prim.get('mode',4)==4 and not prim.get('targets')
 attrs=prim['attributes'];assert decode(j,data,attrs['POSITION'],3,{5126})==POS
 assert decode(j,data,attrs['NORMAL'],3,{5126})==V and [x[0] for x in decode(j,data,prim['indices'],1,{5121,5123,5125})]==IND
 if texture:assert decode(j,data,attrs['TEXCOORD_0'],2,{5126})==list(zip(UV[::2],UV[1::2]))
def pbr(j,prim,rough,metal,color,unlit=False,texture=False):
 i=idval(prim['material'],True);m=j['materials'][i];q=m['pbrMetallicRoughness'];assert number(q.get('roughnessFactor',1.))==rough and number(q.get('metallicFactor',1.))==metal and vec(q.get('baseColorFactor',[1.,1.,1.,1.]),4)==color
 assert ('KHR_materials_unlit' in m.get('extensions',{})) is unlit
 assert ('baseColorTexture' in q) is texture and m.get('alphaMode','OPAQUE')=='OPAQUE'
 return i
def authored_glb(b,kind):
 j,data=glb_chunks(b);literal=struct.pack('<36f24H',*[x for v in POS for x in v],*[x for v in V for x in v],*IND)
 if kind=='animated':literal+=struct.pack('<8f',0,1,-1.25,0,0,-1,0,0)
 if kind=='unsupported':literal+=struct.pack('<12f',*UV)
 assert data==literal and j['buffers']==[{'byteLength':len(literal)}] and j['scene']==0 and j['scenes']==[{'nodes':[0,2,3]}]
 assert j['nodes']==[{'name':NAMES[0],'children':[1]},{'name':NAMES[1],'mesh':0,'translation':[-1.25,0,0]},{'name':NAMES[2],'mesh':1},{'name':NAMES[3],'mesh':2 if kind=='unsupported' else 1,'translation':[1.25,0,0]}]
 if kind=='animated':
  assert j['animations']==[{'name':'R91Move','samplers':[{'input':3,'output':4,'interpolation':'LINEAR'}],'channels':[{'sampler':0,'target':{'node':1,'path':'translation'}}]}]
  assert j['bufferViews'][3:]==[{'buffer':0,'byteOffset':192,'byteLength':8},{'buffer':0,'byteOffset':200,'byteLength':24}]
 else:assert not j.get('animations')
 if kind=='unsupported':
  assert j['images']==[{'uri':'data:image/png;base64,'+PNG}] and j['textures']==[{'source':0}] and len(j['meshes'])==3 and len(j['materials'])==4
  assert [len(m['primitives']) for m in j['meshes']]==[2,1,1]
  ps=[x for m in j['meshes'] for x in m['primitives']]
  assert [x['material'] for x in ps]==[0,1,2,3]
  for i,x in enumerate(ps):geometry(j,data,x,i==3)
  assert pbr(j,ps[0],FROM,.75,COLORS[0])==0 and pbr(j,ps[1],.5,.5,COLORS[1])==1
  assert pbr(j,ps[2],.5,0,COLORS[2],True)==2 and pbr(j,ps[3],.5,.5,[1]*4,texture=True)==3
 else:
  assert not j.get('images') and len(j['meshes'])==len(j['materials'])==2
  for i,m in enumerate(j['meshes']):
   assert len(m['primitives'])==1;pr=m['primitives'][0];geometry(j,data,pr);assert pbr(j,pr,[FROM,.5][i],[.75,.5][i],COLORS[i])==i
def exported_glb(b,rough=FROM,color=BEFORE,hidden=False,deleted=False,unsupported=False,held=False):
 j,data=glb_chunks(b);ns=j['nodes'];names=NAMES[2:] if hidden else NAMES[:3] if deleted else NAMES
 count=len(names);assert len(ns)==count+1 and not j.get('animations')
 assert [n['name'] for n in ns[:-1]]==names and j['scene']==0
 roots=list(range(count+1)) if hidden else [0,*range(2,count+1)]
 assert j['scenes']==[{'nodes':roots}]
 sun=ns[-1];assert set(sun)=={'name','rotation','extensions'} and sun['name']=='sun' and sun['extensions']=={'KHR_lights_punctual':{'light':0}}
 assert isclose(sum(x*x for x in vec(sun['rotation'],4)),1.,rel_tol=2e-6,abs_tol=2e-6)
 assert j['extensions']=={'KHR_lights_punctual':{'lights':[{'color':[1.,.95689654,.9051724],'intensity':5.8,'type':'directional'}]}}
 assert 'KHR_lights_punctual' in j['extensionsUsed']
 if not hidden:assert ns[0]['children']==[1] and 'mesh' not in ns[0]
 materials=[]
 for n in ns[:-1]:
  i=NAMES.index(n['name'])
  if i==0:continue
  v=vec(n.get('translation',[0,0,0]))
  if held and i==1:assert v[0]==-1.25 and v[1]!=0 and v[2]==0
  else:assert v==[[-1.25,0,0],[0,0,0],[1.25,0,0]][i-1]
  assert vec(n.get('rotation',[0,0,0,1]),4)==[0,0,0,1] and vec(n.get('scale',[1,1,1]))==[1,1,1]
  ps=j['meshes'][n['mesh']]['primitives'];assert len(ps)==(2 if unsupported and i==1 else 1)
  for k,pr in enumerate(ps):
   geometry(j,data,pr,unsupported and i==3)
   if unsupported:q=pbr(j,pr,FROM if i==1 and k==0 else .5,.75 if i==1 and k==0 else 0 if i==2 else .5,BEFORE if i==1 and k==0 else [1]*4 if i==3 else SHARED,i==2,i==3)
   else:q=pbr(j,pr,rough if i==1 else .5,.75 if i==1 else .5,color if i==1 else SHARED)
   materials.append(q)
 if unsupported:assert len(set(materials))==4 and len(j['images'])==1
 elif hidden:assert len(materials)==2 and materials[0]==materials[1] and not j.get('images')
 else:assert materials[0]!=materials[1] and (deleted or materials[1]==materials[2]) and not j.get('images')
 return j,data,materials[0]
def doc(b,rough=FROM,color=BEFORE,hidden=False,deleted=False,local=True,unsupported=False,held=False):
 d=strict(b);assert d['version']=='1.0.0';c=d['camera'];assert set(c)=={'eye','target','up','fov_y','aspect','near','far'}
 for k in ('eye','target','up'):vec(c[k])
 assert 0<number(c['near'])<number(c['far']) and number(c['aspect'])>0 and number(c['fov_y'])>0
 if not local:return d
 if unsupported:
  # Multi primitive export inserts an explicit authored-part child in the canonical scene document.
  assert [n['name'] for n in d['nodes'] if n['name'] in NAMES]==NAMES
  return d
 ns=d['nodes'];assert len(ns)==4 and [n['name'] for n in ns]==NAMES
 for i,n in enumerate(ns):
  assert n.get('parent')==(0 if i==1 else None) and vec(n['scale'])==[1,1,1] and vec(n['rotation'],4)==[0,0,0,1]
  v=vec(n['translation'])
  if held and i==1:assert v[0]==-1.25 and v[1]!=0 and v[2]==0
  else:assert v==[[0,0,0],[-1.25,0,0],[0,0,0],[1.25,0,0]][i]
  assert n['visible'] is not((hidden and i==0)or(deleted and i==3))
  if i==0 or deleted and i==3:assert all(n.get(k) is None for k in ('material','mesh','primitive'))
  else:assert type(n['material']) is int
 i,j=ns[1]['material'],ns[2]['material'];assert i!=j and (deleted or ns[3]['material']==j)
 for ix,r,m,rgba in ((i,rough,.75,color),(j,.5,.5,SHARED)):
  mat=d['materials'][ix];assert number(mat['roughness'])==r and number(mat['metallic'])==m and vec(mat['base_color'],4)==rgba
 return d
def color_or_rough_delta(a,b,kind):
 assert all(x!=y for x,y in zip(a,b,strict=True))
 r0,r1=(FROM,TO) if kind=='roughness' else (FROM,FROM)
 c0,c1=(BEFORE,AFTER) if kind=='base_color' else (BEFORE,BEFORE)
 d=doc(a[1],r0,c0);e=doc(b[1],r1,c1);i=d['nodes'][1]['material'];assert e['nodes'][1]['material']==i
 e['materials'][i][kind]=copy.deepcopy(d['materials'][i][kind]);exact(d,e)
 j,x,m=exported_glb(a[2],r0,c0);k,y,n=exported_glb(b[2],r1,c1);assert x==y and m==n
 field='baseColorFactor' if kind=='base_color' else 'roughnessFactor'
 k['materials'][n]['pbrMetallicRoughness'][field]=copy.deepcopy(j['materials'][m]['pbrMetallicRoughness'][field]);exact(j,k)
def native(a,d):
 r=a.oracle;raw=(r/'oracle.json').read_bytes();assert H(raw)==a.expected_oracle_sha and pair(raw)==d['oracle'];o=strict(raw)
 ids=[idval(x) for x in o['ids']+o['freshIds']];assert len(ids)==8 and ids==sorted(set(ids));exact({k:v for k,v in o.items() if k not in ('ids','freshIds')},ORACLE)
 ob=a.native_origin.read_bytes();assert H(ob)==a.expected_native_origin_sha;origin=strict(ob)
 assert origin['schema']=='tria-r91-native-base-color-origin-v1' and origin['mode']=='fresh_for_observation' and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and origin['nativeExit']==0 and origin['oracle']==pair(raw)
 assert origin['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 names={'oracle.json',*WIRES.values()}|{f'{n}.{x}' for n in NATIVE_ROWS for x in ('rgba','json','glb')}
 assert len(names)==37 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
 rows={n:(r/n).read_bytes() for n in names};assert origin['files']=={k:pair(v) for k,v in rows.items()}
 assert d['wires']==WIRE_PAIRS=={k:pair(rows[n])for k,n in WIRES.items()}
 for k,n in WIRES.items():authored_glb(rows[n],k)
 ss={}
 for n in NATIVE_ROWS:
  px,j,g=[rows[n+'.'+x] for x in ('rgba','json','glb')];healthy_pixels(px,128,96)
  rough=TO if n in ROUGH_EDITED else FROM;color=AFTER if n in ('reference-edited','reference-redo') else BEFORE
  doc(j,rough,color);exported_glb(g,rough,color);ss[n]=(px,j,g)
 before=ss['before'];temp=ss['temporary'];assert temp[0]!=before[0] and temp[1:]==before[1:]
 assert all(ss[n]==before for n in ('roughness-undo','roughness-restored','temporary-reset','reference-undo','fresh'))
 assert ss['roughness-edited']==ss['roughness-redo'] and ss['reference-edited']==ss['reference-redo']
 color_or_rough_delta(before,ss['roughness-edited'],'roughness');color_or_rough_delta(before,ss['reference-edited'],'base_color')
 return {'files':37,'completeCpuRgba':11,'nativeReferenceOnly':True,'oldRoughnessHistoryExact':True,'completeMaterialOnlyEdit':True,'completeUndoRedoExact':True,'freshNodeIds':ids}
def state(s,scene):
 assert s['scene']==scene and s['t']==0 and s['playing'] is s['busy'] is False and s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu'
 a=s['address'];assert a['path']=='/tria-rs/studio/' and a['search']=='?scene=gltf-pbr-gallery&keep=opaque%20value' and a['hash']=='#cpu' and a['navigation']==1 and number(a['timeOrigin'])>0 and type(a['history']) is int and a['history']>0
 assert type(s['serial']) is int and s['serial']>0 and all(type(x) is int and x>0 for x in s['physical']) and all(type(s[k]) is bool for k in ('undo','redo','staticExport','dragging'))
 assert s['gizmo']['mode']=='Translate' and s['gizmo']['requestedSpace']==s['gizmo']['effectiveSpace']=='World'
 for k in ('yaw','pitch','zoom'):number(s[k])
def target(s,want,node=None,rgb=None,draft=False):
 q=s['controls'];exact(s['nativeMethods'],[want,want])
 if not want:assert q['group'] is False and s['native'] is q['apply'] is None and q['fields']==[None]*3;return
 assert q['group'] is True and q['role']=='group' and q['label']=='Authored base color (linear RGB)' and q['afterRoughness'] is True and q['status']['role']=='status' and q['status']['live']=='polite' and q['status']['text']
 for f,label in zip(q['fields'],('Linear red','Linear green','Linear blue'),strict=True):
  assert f['count']==1 and f['tag']=='INPUT' and f['type']=='number' and f['min']=='0' and f['max']=='1' and f['label']==label and STATUS in f['describedBy'].split() and f['disabled'] is (node is None)
 b=q['apply'];assert b['count']==1 and b['tag']=='BUTTON' and b['type']=='button' and b['text']=='Apply base color' and STATUS in b['describedBy'].split()
 if node is None:assert s['native'] is None and b['ariaDisabled']=='true' and (b['disabled'] is True or b['tabIndex']==-1)
 else:
  assert idval(node)>0 and q['hidden'] is False and b['ariaDisabled']=='false' and b['disabled'] is False and b['tabIndex']==0
  assert s['native']['nodeId']==str(node) and vec(s['native']['rgb'])==rgb
  if not draft:assert [float(f['value'])for f in q['fields']]==rgb and all(f['value']!=''for f in q['fields'])
def identity(s,deleted=False):
 names=NAMES[:3] if deleted else NAMES;ns=s['tree'];assert [n['name']for n in ns]==names and [n['depth']for n in ns]==([0,1,0]if deleted else [0,1,0,0])
 i=[idval(n['id'])for n in ns];assert i==sorted(set(i)) and i==[n['id']for n in s['hierarchy']] and sum(n['tabIndex']==0 for n in s['hierarchy'])==1;return i
def choose(meta,row,node,name,view,builtin=False):
 s=row[0];assert idval(meta['id'],builtin)==node and meta['name']==name and meta['activation']==('touch' if view=='mobile' else 'keyboard')
 assert s['nativeName']==s['picked']==name and [x['id']for x in s['tree']if x['selected']]==[node] and next(n for n in s['hierarchy']if n['id']==node)['tabIndex']==0
 if view=='desktop':assert meta['focus']['nodeId']==node and meta['focus']['focusVisible'] is meta['focus']['documentHasFocus'] is True
def stable(a,b,history=True,native=True,material=True):
 for k in ('scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','clips','gizmo','dragging','tree','nativeName','picked','visibility'):exact(a[k],b[k])
 if history:
  for k in ('undo','redo'):exact(a[k],b[k])
 if material:exact(a['materialOverride'],b['materialOverride'])
 if native:
  for k in ('native','roughness'):exact(a[k],b[k])
def rawfile(a,ref,name,seen):
 assert ref['file']==name and PurePosixPath(name).name==name and name not in seen;seen.add(name)
 p=a.evidence/name;assert p.is_file() and not p.is_symlink();b=p.read_bytes();assert pair(b)=={k:ref[k] for k in ('bytes','sha256')};return b
def capture(a,row,view,n,seen):
 s=row['state'];state(s,0 if n.startswith('builtin') else 10);p=rawfile(a,row['pixels'],view+'-'+n+'.rgba',seen)
 assert [row['pixels']['w'],row['pixels']['h']]==s['physical'] and row['pixels']['serial']==s['serial'];healthy_pixels(p,*s['physical'])
 j=rawfile(a,row['document'],view+'-'+n+'.json',seen);g=None
 color=AFTER if n in COLOR_EDITED else BEFORE;rough=TO if n in ROUGH_EDITED else FROM
 if n in EMPTY_ASSET:assert s['staticExport'] is False and row['asset'] is None;doc(j,local=False)
 else:
  assert s['staticExport'] is True and s['clips']==[];g=rawfile(a,row['asset'],view+'-'+n+'.glb',seen)
  kwargs={'hidden':n in HIDDEN_ANCESTOR,'deleted':n in DELETED,'unsupported':n in UNSUPPORTED_ROWS,'held':n in ('gizmo-held','active-drag')}
  doc(j,rough,color,**kwargs);exported_glb(g,rough,color,**kwargs)
 assert isinstance(row['omissions'],list)
 return s,p,j,g,row['omissions']
def equal(a,b,pixels=True):assert a[1:]==b[1:] if pixels else a[2:]==b[2:]
def no_change(a,b):stable(a[0],b[0]);assert a[0]['serial']==b[0]['serial'];equal(a,b)
def hist(a,u,r):assert a[0]['undo'] is u and a[0]['redo'] is r
def click(q,id,view):
 assert q['id']==q['event']['id']==id and q['event']['kind']=='click' and q['event']['trusted'] is True and q['activation']==('touch'if view=='mobile'else'keyboard') and (q['event']['detail']==0)==(view=='desktop')
 rect=q['rect']; assert number(rect.get('w',rect.get('width')))>=44 and number(rect.get('h',rect.get('height')))>=44
def draft_field(v,id,value,view):
 assert v['id']==id and v['value']==value and v['activation']==('touch+keyboard'if view=='mobile'else'keyboard')
 rect=v['rect'];assert number(rect.get('w',rect.get('width')))>=44 and number(rect.get('h',rect.get('height')))>=44
 for f in (v['before'],v['after']):
  assert f['id']==id and f['documentHasFocus'] is True
  if view=='desktop':assert f['focusVisible'] is True
 assert len(v['keys'])>=3 and all(e['kind']=='keydown'and e['id']==id and e['trusted'] is True for e in v['keys'])
 assert any(e['key']=='Backspace'for e in v['keys'])
def arg_value(v):
 return {'negative':-1,'nan':math.nan,'inf':math.inf,'overone':1+2**-25,'negzero':-(2**-150),'oversize':2**53,'maxsafe':2**53-1,'fraction':1.5,'rounded':.875+2**-30,'negativevalue':-.01,'overvalue':1.01}[v]if isinstance(v,str)else number(v)
def actual_args(res,id,ex,nxt):
 args=[arg_value(v)for v in (id,*ex,*nxt)]
 for rep,v in zip(res['actualArgs'],args,strict=True):
  assert type(rep)is str
  if math.isnan(v):assert rep=='NaN'
  elif math.isinf(v):assert rep==('Infinity'if v>0 else'-Infinity')
  else:assert struct.pack('<d',float(rep))==struct.pack('<d',v)
 for rep,v in zip(res['f32Args'],args[1:],strict=True):
  assert type(rep)is str
  if math.isnan(v):assert rep=='NaN'
  elif math.isinf(v):assert rep==('Infinity'if v>0 else'-Infinity')
  else:assert struct.pack('<d',float(rep))==struct.pack('<d',struct.unpack('<f',struct.pack('<f',v))[0])
def verify(a,d):
 assert d['schema']=='tria-r91-studio-authored-base-color-v1' and d['scope']==SCOPE and d['signals']=={'errors':[],'external':[],'http':[]} and d['playwright']=='1.62.1' and re.fullmatch(r'\d+(?:\.\d+){3}',d['browser'])
 want=a.expect=='desired';assert d['targetPassed'] is want and a.runner_exit.read_text().strip()==('0' if want else '1')
 built=provenance(a,d);nr=native(a,d);seen=set();views=[]
 for l,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert (l['view'],l['w'],l['h'],l['want'],l['downloadCount'])==(view,w,h,want,4 if want else 2)
  names=set(COMMON_ROWS+(DESIRED_ROWS+DENIAL_ROWS if want else []));assert set(l['caps'])==names
  r={n:capture(a,l['caps'][n],view,n,seen)for n in names};q=l['actions']
  bs=r['builtin'][0]['tree'];ix=next(i for i,n in enumerate(bs)if n['visible'] and n['name']);bn=bs[ix];assert type(q['builtin']['index'])is int and q['builtin']['index']==ix
  choose(q['builtin'],r['builtin-selected'],idval(bn['id'],True),bn['name'],view,True);equal(r['builtin'],r['builtin-selected'],False)
  ai=identity(r['animated'][0]);ui=identity(r['unsupported'][0]);ids=identity(r['local'][0]);fresh=identity(r['fresh'][0]);assert ai[-1]<ui[0]<ui[-1]<ids[0]<ids[-1]<fresh[0] and l['ids']==ids and l['freshIds']==fresh
  for k,n,ix,group in [('animated','animated-selected',1,ai),('multi','multi',1,ui),('unlit','unlit',2,ui),('texture','texture',3,ui),('shared-a','shared-a',2,ids),('shared-b','shared-b',3,ids),('selected','selected',1,ids),('freshSelected','fresh-selected',1,fresh),('hiddenUnique','hidden-unique',1,fresh),('remaining','remaining-shared',2,fresh)]:
   assert q[k]['index']==ix;choose(q[k],r[n],group[ix],NAMES[ix],view)
  for k,n in [('animated','animated'),('unsupported','unsupported'),('static','static'),('fresh','static')]:exact(l['files'][k],[{'name':WIRES[n],'bytes':WIRE_PAIRS[n]['bytes']}])
  tab=q['legacyTab'];assert tab['clear']['id']=='clear-pick' and tab['next']['tag']=='SUMMARY' and tab['next']['focusVisible'] is True and tab['ret']['nodeId']==tab['row']['nodeId'] and tab['row']['focusVisible'] is True;assert l['skip']['id']=='studio-skip-viewport' and l['skip']['focusVisible'] is True
  for n in ('builtin','builtin-selected','animated','animated-selected','unsupported','multi','unlit','texture','local','shared-a','shared-b','temporary','gizmo-held','fresh','hidden-root','hidden-unique','hidden-shared','remaining-shared','restored-shared'):target(r[n][0],want)
  for n in ('selected','roughness-draft','roughness-edited','roughness-undo','roughness-redo','roughness-restored','temporary-reset','gizmo-ready','gizmo-cancelled','gizmo-hidden'):target(r[n][0],want,ids[1],BEFORE[:3])
  for n in ('fresh-selected','visibility-restored'):target(r[n][0],want,fresh[1],BEFORE[:3])
  draft_field(q['roughnessField'],'authored-roughness','0.875',view)
  sel=r['selected'];rest=r['roughness-restored'];gh=r['gizmo-hidden']
  for n in ('roughness-draft',):no_change(sel,r[n])
  color_or_rough_delta(sel[1:4],r['roughness-edited'][1:4],'roughness')
  hist(sel,False,False);hist(r['roughness-edited'],True,False);hist(r['roughness-undo'],False,True);hist(r['roughness-redo'],True,False);hist(rest,False,True)
  assert sel[0]['roughness']=={'nodeId':str(ids[1]),'roughness':FROM} and r['roughness-edited'][0]['roughness']=={'nodeId':str(ids[1]),'roughness':TO}
  for n in ('roughness-undo','roughness-restored','temporary-reset','gizmo-hidden','fresh-selected','visibility-restored'):equal(sel,r[n])
  equal(r['roughness-edited'],r['roughness-redo']);temp=r['temporary'];equal(rest,temp,False);assert rest[1]!=temp[1] and temp[0]['materialOverride']['enabled'] is True and float(temp[0]['materialOverride']['rough'])==.88;hist(temp,False,True)
  assert q['temp']['settings']==temp[0]['materialOverride'] and any(e['kind']=='change'and e['id']=='mat-enable'and e['trusted']is True for e in q['temp']['events']) and any(e['kind']=='keydown'and e['id']=='mat-rough'and e['key']=='End'and e['trusted']is True for e in q['temp']['events'])
  assert q['reset']['event']['id']=='mat-reset' and q['reset']['event']['kind']=='click'and q['reset']['event']['trusted'] is True
  equal(r['gizmo-ready'],r['gizmo-cancelled'],False);assert r['gizmo-held'][0]['dragging'] is True and r['gizmo-cancelled'][0]['dragging'] is False
  hist(r['gizmo-held'],False,True);hist(r['gizmo-cancelled'],False,True)
  ge=q['gizmoGesture'];assert type(ge['owner'])is int and ge['owner']>0 and ge['captureAtStart'] is ge['heldCapture'] is True and ge['captureAfter'] is False and ge['pointerType']==('touch'if view=='mobile'else'mouse') and ge['cancel']==('touchCancel'if view=='mobile'else'Escape')
  assert all(e['trusted'] is True for e in ge['events']) and {e['type']for e in ge['events']if e['id']==ge['owner'] and e['pointerType']==ge['pointerType']} >= {'pointerdown','pointermove','pointercancel'if view=='mobile'else'pointerup'}
  assert ge['down']['target']=='CANVAS' and ge['down']['trusted'] is True
  assert r['hidden-root'][0]['visibility']['localVisible'] is False and r['hidden-unique'][0]['visibility']['localVisible'] is True and r['hidden-unique'][0]['visibility']['effectiveVisible'] is False and r['hidden-unique'][0]['gizmo']['hasTarget'] is False
  equal(r['hidden-root'],r['hidden-unique'],False);equal(r['local'],r['fresh']);equal(r['hidden-shared'],r['remaining-shared'],False);equal(r['fresh'],r['restored-shared'],False);assert identity(r['hidden-shared'][0],True)==fresh[:3]
  for k,id in (('roughnessApply','apply-authored-roughness'),('roughnessUndo','undo-edit'),('roughnessRedo','redo-edit'),('roughnessRestore','undo-edit'),('gizmoShow','gizmo-visible'),('gizmoHide','gizmo-visible'),('hideRoot','toggle-local-visibility'),('visibilityUndo','undo-edit'),('deleteShared','hide-selected'),('undoDelete','undo-edit')):click(q[k],id,view)
  labels=['before','edited']if want else['before'];assert len(l['downloads'])==2*len(labels)
  for i,label in enumerate(labels):
   rr=sel if label=='before' else r['applied']
   for k,(ext,id)in enumerate((('json','export-json'),('glb','export-glb'))):
    v=l['downloads'][2*i+k];assert v['id']==id and v['activation']==('touch'if view=='mobile'else'keyboard')and v['filename']=='Tria-Studio-local-asset.'+ext
    assert rawfile(a,v,view+'-'+label+'-download.'+ext,seen)==rr[2+k];stable(v['before'],v['after']);assert v['before']['serial']==v['after']['serial']
  if want:
   for n in ('draft-blank','denied-blank','draft-stale'):no_change(gh,r[n])
   target(r['draft-blank'][0],True,ids[1],BEFORE[:3],True);assert r['draft-blank'][0]['controls']['fields'][0]['value']==''
   target(r['stale-shared'][0],True);equal(gh,r['stale-shared'],False);equal(gh,r['reselected']);target(r['reselected'][0],True,ids[1],BEFORE[:3])
   for n in ('draft-valid','draft-enter'):no_change(r['reselected'],r[n]);target(r[n][0],True,ids[1],BEFORE[:3],True)
   assert [float(f['value'])for f in r['draft-valid'][0]['controls']['fields']]==AFTER[:3]
   assert q['draftEnter']['trusted']is True and q['draftEnter']['kind']=='keydown' and q['draftEnter']['id']==IDS[2]and q['draftEnter']['key']=='Enter'
   ap=r['applied'];color_or_rough_delta(gh[1:4],ap[1:4],'base_color');stable(r['reselected'][0],ap[0],False,False);assert ap[0]['roughness']==gh[0]['roughness'];assert ap[0]['serial']>gh[0]['serial']
   for n,rgb,u,z in [('applied',AFTER,True,False),('undone',BEFORE,False,True),('redone',AFTER,True,False),('restored-color',BEFORE,False,True)]:target(r[n][0],True,ids[1],rgb[:3]);hist(r[n],u,z)
   equal(ap,r['redone']);equal(gh,r['undone']);equal(gh,r['restored-color'])
   for k,id in [('blankApply',APPLY),('apply',APPLY),('undo','undo-edit'),('redo','redo-edit'),('restore','undo-edit')]:click(q[k],id,view)
   draft_field(q['blankField'],IDS[0],'',view)
   for k in ('fields','staleFields'):
    for v,id,num in zip(q[k],IDS,AFTER[:3],strict=True):draft_field(v,id,str(num),view)
   assert [v['name']for v in l['denials']]==DENIAL_ROWS
   B=BEFORE[:3];A=AFTER[:3];S=SHARED[:3]
   expected=[
    ('builtin-selected',bn['id'],B,A,'false'),('animated-selected',ai[1],B,A,'false'),('multi',ui[1],B,A,'false'),('unlit',ui[2],S,A,'false'),('texture',ui[3],[1,1,1],A,'false'),
    ('local',ids[1],B,A,'false'),('shared-a',ids[2],S,A,'false'),('shared-b',ids[3],S,A,'false'),('temporary',ids[1],B,A,'false'),('gizmo-held',ids[1],B,A,'false'),('stale-shared',ids[1],B,A,'false'),('applied',ids[1],B,S,'false'),
    *[('restored-color',id,ex,nxt,kind)for id,ex,nxt,kind in [(ids[2],B,A,'false'),('maxsafe',B,A,'false'),(ids[1],A,S,'false'),(ids[1],['rounded',.25,.125],A,'false'),(ids[1],B,B,'false'),(ids[1],B,['rounded',.25,.125],'false'),('negative',B,A,'id'),('fraction',B,A,'id'),('oversize',B,A,'id'),('nan',B,A,'id'),('inf',B,A,'id'),(ids[1],B,['negativevalue',.75,.875],'numeric'),(ids[1],B,[.125,'overvalue',.875],'numeric'),(ids[1],B,[.125,.75,'negzero'],'numeric'),(ids[1],B,['overone',.75,.875],'numeric'),(ids[1],B,['nan',.75,.875],'numeric'),(ids[1],B,[.125,.75,'inf'],'numeric'),(ids[1],['negativevalue',.25,.125],A,'numeric'),(ids[1],[.875,'overone',.125],A,'numeric'),(ids[1],[.875,.25,'nan'],A,'numeric')]],
    ('fresh-selected',ids[1],B,A,'false'),('hidden-unique',fresh[1],B,A,'false'),('hidden-shared',fresh[3],S,A,'false'),('remaining-shared',fresh[2],S,A,'false')]
   for v,(n,id,e,x,k)in zip(l['denials'],expected,strict=True):
    exact([v['id'],v['expected'],v['next'],v['kind']],[id,e,x,k]);res=v['result']
    actual_args(res,id,e,x)
    if k=='false':assert res['returned'] is res['threw'] is False
    else:assert res['returned'] is None and res['threw'] is True and isinstance(res['message'],str) and re.search('safe|integer|id'if k=='id'else'color|colour|rgb|linear|finite|number|range|0.*1',res['message'],re.I)
    no_change(r[n],r[v['name']])
  else:assert l['denials']==[]
  raw_count=3*len(names)-len(names&EMPTY_ASSET)+2*len(labels);views.append({'view':view,'actualTarget':want,'typedDenials':len(l['denials']),'completeRows':len(names),'rawFiles':raw_count,'retainedHealthy':True,'completeMaterialOnlyEdit':want,'nativeUndoRedoExact':want})
 assert len(d['noJs'])==2
 for l,(v,w,h)in zip(d['noJs'],VIEWS,strict=True):exact(l,{'view':v,'w':w,'h':h,'groupCount':int(want),'fieldCounts':[int(want)]*3,'applyCount':int(want),'hidden':True,'skipHidden':True})
 assert len(seen)==sum(x['rawFiles']for x in views)and {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file()and not p.is_symlink()for p in a.evidence.iterdir())
 return {'classification':'observed_selected_authored_base_color'if want else'observed_missing_selected_authored_base_color','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':len(seen),'noJs':2}
def self_test():
 def denied(fn):
  try:fn()
  except (AssertionError,struct.error,ValueError):return
  raise AssertionError('invalid pure observation admitted')
 for w,h,b in ((2,2,b'\0'*16),(2,2,b'\0'*12),(0,1,b'')):denied(lambda:healthy_pixels(b,w,h))
 for x in (False,0,-1,2**53,.5):denied(lambda:idval(x))
 for x in ([True,0,0],[0,float('inf'),0],[0,0],['0',0,0]):denied(lambda:vec(x))
 for b in (b'',b'glTF'+b'\0'*24,struct.pack('<4sII',b'glTF',2,12)):denied(lambda:glb_chunks(b))
 assert struct.unpack('<f',struct.pack('<f',.875+2**-30))[0]==.875 and struct.pack('<f',-(2**-150))==bytes.fromhex('00000080') and struct.unpack('<f',struct.pack('<f',1+2**-25))[0]==1.
 assert len(COMMON_ROWS)==31 and len(DESIRED_ROWS)==11 and len(DENIAL_ROWS)==36 and len(set(COMMON_ROWS+DESIRED_ROWS+DENIAL_ROWS))==78
 assert 3*len(COMMON_ROWS)-len(set(COMMON_ROWS)&EMPTY_ASSET)+2==91
 assert 3*78-len(EMPTY_ASSET)+4==232
 print('R91 parser-only: strict scalar/vector, raw and IDs; represented boundaries and evidence inventory. No runtime claim.')
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=['old','desired'])
 for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence','oracle','native-origin'):p.add_argument('--'+k,type=Path)
 for k in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+k)
 a=p.parse_args()
 if a.self_test:self_test();return
 assert a.expect and all(getattr(a,k.replace('-','_')) is not None for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence','oracle','native-origin','expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'))
 print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
if __name__=='__main__':main()
