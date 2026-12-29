"""Strict R89 current real Studio positive local scale and preserved native/legacy controls."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys,io,math
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual CPU Studio explicit positive parent-local scale for selected static local GLB, complete affected subtree and existing atomic history; no world scale, animation, physics or GPU claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r89_local_scale_tests.rs','scripts/r89-studio-local-scale/scale-browser.cjs','scripts/r89-studio-local-scale/verify-scale.py')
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
 for n,h in files.items():assert H(G(B,'show','HEAD:'+n))==H((B/n).read_bytes())==h,n
 assert b['outputs']=={'dist/Tria-Studio.html':H(studio)}
 m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",studio);assert m
 with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True))) as z:wasm=z.read(64*1024*1024+1)
 assert len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0' and H(wasm)==b['embedded_wasm_sha256']
 built={**pair(studio),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(files),'inputSha256':b['inputs']['sha256']};assert built==s['built']
 ob=a.origin.read_bytes();assert H(ob)==a.expected_origin_sha and pair(ob)==s['origin'];o=strict(ob)
 assert o['schema']=='tria-r89-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId'] and (bc,bt)==('6ed7ff8397fcfb49ac061867947e83d28545a8fa','44542958b40ee8b7e568b28ce1d5b079bb2ef201') and o['compileOrigin']=={'runId':52392274963,'attempt':1,'job':'build'}
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'




NAMES=['R89ScaleParent','R89ScaleChild','R89ScaleGrandchild','R89ScalePeer']
WIRES={k:'r89-local-scale-'+k+'.glb' for k in ('static','negative','zero','animated')}
WIRE_PAIRS={"static":{"bytes":2324,"sha256":"15e2326f997f4a290c3a500221feb710a1108c02ce42357bac0cfa103df4239f"},"zero":{"bytes":2324,"sha256":"7f1513c1c02a6424b4efb648e8719d0fa77f2b9375fb1f390d7c94f8e1000d0f"},"negative":{"bytes":2328,"sha256":"84dc69f14af74ef339078a38ca403387364f67a69be6fe9999b58715eee0deb5"},"animated":{"bytes":2768,"sha256":"395077a7ccc2d834aaba826fea4b20b65ec52cd3c7d25d4d58fb669d802dc820"}}
BEFORE=[.75,1,1];AFTER=[1.25,.5,1.5];POS=[.75,.125,0];TRANSLATED=[.75,.375,0];E1=[1,1,1]
GROUP='local-scale-controls';STATUS='local-scale-status';APPLY='apply-local-scale';IDS=['local-scale-x','local-scale-y','local-scale-z']
NATIVE_ROWS=['before','scaled','undo','redo','restore','translated','translation-undo','translation-redo','translation-restore','clear','fresh']
COMMON_ROWS=['builtin','builtin-selected','animated','animated-selected','negative-selected','zero-selected','local','child','parent','child-again','legacy-draft','legacy-translated','legacy-undo','legacy-redo','legacy-restore','legacy-scale-mode','legacy-translate-mode','gizmo-ready','gizmo-held','gizmo-cancelled','gizmo-hidden','fresh','fresh-child','grand-selected','grand-hidden','grand-hidden-parent','grand-restored','hidden-parent','hidden-child','visibility-restored','final-child']
DESIRED_ROWS=['draft-blank','denied-blank','draft-stale','stale-parent','reselected','draft-valid','draft-enter','applied','undone','redone','restored-scale']
DENIAL_ROWS=['builtin-denied','animated-denied','negative-source','zero-source','active-drag','stale-selection','stale-after-apply','wrong-id','unknown-id','wrong-expected','no-op','rounded-no-op','negative-id','fractional-id','oversize-id','nan-id','infinite-id','zero-next','negative-next','negative-zero-next','nan-next','infinite-next','underflow-next','overflow-next','tiny-inverse','descendant-overflow','zero-expected','nan-expected','no-target','old-id-after-reimport','hidden-descendant-overflow','hidden-ancestor']
BASE_POS=[[-.75,0,0],POS,[.25,.125,0],[-.25,.875,.125]]
BASE_SCALE=[[2,1,1],BEFORE,[3,1,1],[1,1,1]]
ROTATIONS=[[0,0,0,1],[0,0,1,0],[0,0,0,1],[0,0,0,1]]
PARENTS=[None,0,1,0]
POINTS=[(.25,0.,0.),(-.25,0.,0.),(0.,.25,0.),(0.,-.25,0.),(0.,0.,.25),(0.,0.,-.25)]
INDICES=[4,0,2,4,2,1,4,1,3,4,3,0,5,2,0,5,1,2,5,3,1,5,0,3]
COLORS=[[1,.125,.125,1],[.125,.25,1,1],[.125,1,.25,1],[1,.75,.125,1]]
ORACLE={'schema':'tria-r89-native-local-scale-v1','viewport':[128,96],'scaleBefore':BEFORE,'scaleAfter':AFTER,'childLocal':POS,'childWorld':[.75,.125,0],'childWorldAxesBefore':[[-1.5,0,0],[0,-1,0],[0,0,1]],'childWorldAxesAfter':[[-2.5,0,0],[0,-.5,0],[0,0,1.5]],'grandchildWorldBefore':[.375,0,0],'grandchildWorldAfter':[.125,.0625,0],'peerWorld':[-1.25,.875,.125],'rows':NATIVE_ROWS,'oneExistingHistoryCommand':True,'nativeReferenceOnly':True,'completeSubtreeEdgeWitnesses':True,'allFourSourceVariantsAdmitted':True,'exactUnrelatedDocumentAndBindings':True,'fullRestoreExact':True}
def exact(a,b):assert json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':'))
def idval(a):assert type(a) is int and 0<a<2**53;return a
def vec(v):assert isinstance(v,list) and len(v)==3 and all(type(x) in (int,float) and isfinite(x) for x in v);return v
def glb_chunks(b,animated=False):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON' and n%4==0 and 20+n+8<=len(b)
 j=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0' and z%4==0 and 28+n+z==len(b)
 assert j['asset']['version']=='2.0' and bool(j.get('animations')) is animated and not j.get('skins') and not j.get('images')
 return j,b[28+n:]
def decode(j,data,idx,count,width,types):
 ac=j['accessors'][idx];assert ac['componentType'] in types and ac['type']=={1:'SCALAR',3:'VEC3'}[width] and ac['count']==count and not ac.get('sparse') and not ac.get('normalized')
 bv=j['bufferViews'][ac['bufferView']];assert bv['buffer']==0
 fmt={5126:'f',5121:'B',5123:'H',5125:'I'}[ac['componentType']];size=struct.calcsize('<'+fmt*width);stride=bv.get('byteStride',size);off=bv.get('byteOffset',0)+ac.get('byteOffset',0)
 assert stride>=size and 0<=off and off+(count-1)*stride+size<=len(data) and off+(count-1)*stride+size<=bv.get('byteOffset',0)+bv['byteLength']
 return [struct.unpack_from('<'+fmt*width,data,off+i*stride) for i in range(count)]
def expected_pose(scale,translation):
 p=copy.deepcopy(BASE_POS);s=copy.deepcopy(BASE_SCALE);p[1]=vec(translation);s[1]=vec(scale);return p,s
def geometry(j,data,n,i):
 assert 'skin' not in n and not n.get('weights')
 mesh=j['meshes'][n['mesh']];assert len(mesh['primitives'])==1 and not mesh.get('weights')
 prim=mesh['primitives'][0];assert prim.get('mode',4)==4 and not prim.get('targets')
 assert decode(j,data,prim['attributes']['POSITION'],6,3,{5126})==POINTS
 assert decode(j,data,prim['attributes']['NORMAL'],6,3,{5126})==[tuple(4*x for x in v) for v in POINTS]
 assert decode(j,data,prim['indices'],24,1,{5121,5123,5125})==[(x,) for x in INDICES]
 mat=j['materials'][prim['material']];assert mat.get('extensions',{}).get('KHR_materials_unlit')=={}
 assert mat['pbrMetallicRoughness']['baseColorFactor']==COLORS[i]
def authored_glb(b,kind):
 assert pair(b)==WIRE_PAIRS[kind]
 animated=kind=='animated';j,data=glb_chunks(b,animated);s=BEFORE if kind in ('static','animated') else [0 if kind=='zero' else -.75,1,1]
 p,sc=expected_pose(s,POS)
 literal=struct.pack('<36f24H',*[x for v in POINTS for x in v],*[4*x for v in POINTS for x in v],*INDICES)
 if animated:literal+=struct.pack('<8f',0,1,.75,.125,0,.75,.375,0)
 assert data==literal and j['scene']==0 and j['scenes']==[{'nodes':[0]}] and len(j['nodes'])==len(j['meshes'])==4
 assert j['buffers']==[{'byteLength':224 if animated else 192}]
 for i,n in enumerate(j['nodes']):
  assert n['name']==NAMES[i] and n['mesh']==i and n.get('children',[])==([1,3] if i==0 else [2] if i==1 else [])
  assert n.get('translation',[0,0,0])==p[i] and n.get('rotation',[0,0,0,1])==ROTATIONS[i] and n.get('scale',[1,1,1])==sc[i]
  geometry(j,data,n,i)
 if animated:
  assert j['animations']==[{'name':'R89ScaleAnimated','samplers':[{'input':3,'output':4,'interpolation':'LINEAR'}],'channels':[{'sampler':0,'target':{'node':1,'path':'translation'}}]}]
  assert decode(j,data,3,2,1,{5126})==[(0.,),(1.,)] and decode(j,data,4,2,3,{5126})==[(.75,.125,0.),(.75,.375,0.)]
 return pair(b)
def glb_meshes(b,scale=BEFORE,translation=POS,hidden=()):
 j,data=glb_chunks(b);p,sc=expected_pose(scale,translation)
 missing=set(hidden)
 if 1 in missing:missing.add(2)
 expected=[i for i in range(4) if i not in missing];nodes=j['nodes']
 assert [n['name'] for n in nodes]==[NAMES[i] for i in expected]+['sun']
 assert len([n for n in nodes if 'mesh' in n])==len(expected)
 index={i:k for k,i in enumerate(expected)}
 for k,i in enumerate(expected):
  n=nodes[k];ch=[x for x in expected if PARENTS[x]==i]
  assert n.get('children',[])==[index[x] for x in ch] and n.get('translation',[0,0,0])==p[i] and n.get('rotation',[0,0,0,1])==ROTATIONS[i] and n.get('scale',[1,1,1])==sc[i]
  geometry(j,data,n,i)
 sun=nodes[-1];assert set(sun)=={'name','rotation','extensions'} and sun['extensions']=={'KHR_lights_punctual':{'light':0}}
 assert len(sun['rotation'])==4 and all(type(x) in (int,float) and isfinite(x) for x in sun['rotation']) and abs(sum(x*x for x in sun['rotation'])-1)<1e-6
 assert j['extensions']['KHR_lights_punctual']['lights']==[{'color':[1.0,.95689654,.9051724],'intensity':5.8,'type':'directional'}]
 assert j['scenes'][j['scene']]['nodes']==[0,len(nodes)-1]
 return j,data
def scene_doc(b,scale=None,translation=POS,hidden=()):
 d=strict(b);assert d['version']=='1.0.0'
 if scale is None:return d
 p,sc=expected_pose(scale,translation);ns=d['nodes'];assert [n['name'] for n in ns]==NAMES and [n['parent'] for n in ns]==PARENTS
 for i,n in enumerate(ns):
  assert n['translation']==p[i] and n['rotation']==ROTATIONS[i] and n['scale']==sc[i] and n['visible'] is (i not in hidden)
  assert n['mesh'] is not None and n['material'] is not None
 return d
def delta_doc_glb(before,after,field,old,new,oldscale=BEFORE,oldpos=POS,newscale=AFTER,newpos=POS):
 d=scene_doc(before[2],oldscale,oldpos);e=scene_doc(after[2],newscale,newpos)
 assert vec(d['nodes'][1][field])==old and vec(e['nodes'][1][field])==new;e['nodes'][1][field]=copy.deepcopy(d['nodes'][1][field]);exact(d,e)
 u,ub=glb_meshes(before[3],oldscale,oldpos);v,vb=glb_meshes(after[3],newscale,newpos)
 assert vec(u['nodes'][1][field])==old and vec(v['nodes'][1][field])==new;v['nodes'][1][field]=copy.deepcopy(u['nodes'][1][field]);exact(u,v);assert ub==vb
def native(a,d):
 r=a.oracle;raw=(r/'oracle.json').read_bytes();assert H(raw)==a.expected_oracle_sha and pair(raw)==d['oracle'];o=strict(raw)
 ids=[idval(x) for x in o['nodes']];fresh=[idval(x) for x in o['freshNodes']];assert len(ids)==len(fresh)==4 and ids+fresh==sorted(set(ids+fresh))
 assert {k:v for k,v in o.items() if k not in ('nodes','freshNodes')}==ORACLE
 no=a.native_origin.read_bytes();assert H(no)==a.expected_native_origin_sha;origin=strict(no)
 assert origin['schema']=='tria-r89-native-local-scale-origin-v1' and origin['mode']=='fresh_for_observation' and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and origin['nativeExit']==0 and origin['oracle']==pair(raw)
 assert origin['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 names={'oracle.json',*WIRES.values()}|{f'{n}.{x}' for n in NATIVE_ROWS for x in ('rgba','json','glb')}
 assert len(names)==38 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
 rows={n:(r/n).read_bytes() for n in names};assert origin['files']=={k:pair(v) for k,v in rows.items()}
 assert d['wires']==WIRE_PAIRS
 for k,n in WIRES.items():assert authored_glb(rows[n],k)==d['wires'][k]
 cap={}
 for n in NATIVE_ROWS:
  scale=AFTER if n in ('scaled','redo') else BEFORE;translation=TRANSLATED if n in ('translated','translation-redo') else POS
  p,b,g=(rows[n+'.'+x] for x in ('rgba','json','glb'));healthy_pixels(p,128,96);scene_doc(b,scale,translation);glb_meshes(g,scale,translation);cap[n]=(None,p,b,g)
 for n in ('undo','restore','translation-undo','translation-restore','fresh'):assert cap[n][1:]==cap['before'][1:]
 assert cap['redo'][1:]==cap['scaled'][1:] and cap['translation-redo'][1:]==cap['translated'][1:]
 assert cap['clear'][2:]==cap['before'][2:] and cap['before'][1]!=cap['scaled'][1] and cap['before'][1]!=cap['translated'][1]
 delta_doc_glb(cap['before'],cap['scaled'],'scale',BEFORE,AFTER)
 delta_doc_glb(cap['before'],cap['translated'],'translation',POS,TRANSLATED,newscale=BEFORE,newpos=TRANSLATED)
 return {'files':38,'completeCpuRgba':11,'completeSceneJson':11,'completeGlb':11,'exactAuthoredWires':4,'nativeReferenceOnly':True,'oneExistingHistoryCommand':True,'completeSubtreeEdgeWitnesses':True,'translationRetained':True,'completeUndoRedoExact':True,'exactUnrelatedDocumentAndBindings':True,'freshNodeIds':ids+fresh}
def focus_target(a,id):
 assert a['id']==id and a['focusVisible'] is a['documentHasFocus'] is True
 rect=a['rect'];w,h=a['viewport'];assert rect['w']>=44 and rect['h']>=44 and rect['x']>=-1 and rect['y']>=-1 and rect['x']+rect['w']<=w+1 and rect['y']+rect['h']<=h+1 and a['scrollWidth']<=w+1
def bounds(r):
 assert all(type(v) in (int,float) and isfinite(v) for v in r.values())
 assert r.get('w',r.get('width',0))>=44 and r.get('h',r.get('height',0))>=44
def target(s,want,node=None,scale=None,draft=False,drag=False):
 q=s['controls'];assert s['nativeMethods']==[want,want]
 if not want:assert q['group'] is False and s['native'] is None and q['fields']==[None]*3 and q['apply'] is None;return
 assert q['group'] is True and q['role']=='group' and q['label']=='Local scale' and q['afterFrame'] is True and q['status']['role']=='status' and q['status']['live']=='polite' and re.search('local|scale|select|static',q['status']['text'],re.I)
 assert len(q['fields'])==3
 for i,f in enumerate(q['fields']):
  assert f['count']==1 and f['tag']=='INPUT' and f['type']=='number' and f['label']==['Local scale X','Local scale Y','Local scale Z'][i] and STATUS in f['describedBy'].split()
  assert f['disabled'] is (node is None or drag)
 b=q['apply'];assert b['count']==1 and b['tag']=='BUTTON' and b['type']=='button' and b['text']=='Apply local scale' and STATUS in b['describedBy'].split()
 if node is None or drag:
  assert b['ariaDisabled']=='true' and (b['disabled'] or b['tabIndex']==-1)
  if node is None:assert s['native'] is None
  else:assert s['native'] is None or s['native']['nodeId']==str(node)
 else:
  assert q['hidden'] is False and b['ariaDisabled']=='false' and b['disabled'] is False and b['tabIndex']==0 and s['native']=={'nodeId':str(idval(node)),'scale':vec(scale)}
  if not draft:assert [float(f['value']) for f in q['fields']]==scale
def identity(s):
 ns=s['tree'];assert [n['name'] for n in ns]==NAMES and [n['depth'] for n in ns]==[0,1,2,1]
 ids=[idval(n['id']) for n in ns];assert ids==sorted(set(ids)) and ids==[n['id'] for n in s['hierarchy']]
 assert sum(n['tabIndex']==0 for n in s['hierarchy'])==1
 for n,h in zip(ns,s['hierarchy'],strict=True):assert h['selected']==str(n['selected']).lower()
 return ids
def state(s,scene):
 assert s['scene']==scene and s['t']==0 and s['playing'] is s['busy'] is False and s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu'
 address=s['address'];assert address['path']=='/tria-rs/studio/' and address['search']=='?scene=gltf-pbr-gallery&keep=opaque%20value' and address['hash']=='#cpu' and address['navigation']==1 and type(address['timeOrigin']) in (int,float) and isfinite(address['timeOrigin']) and address['timeOrigin']>0
 assert type(s['serial']) is int and s['serial']>0 and all(type(x) is int and x>0 for x in s['physical'])
 assert all(type(s[k]) is bool for k in ('undo','redo','staticExport','dragging'))
def stable(a,b,selection=True,history=True,gizmo=True,native=True):
 for k in ('scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','clips'):exact(a[k],b[k])
 if selection:
  for k in ('tree','nativeName','picked','visibility'):exact(a[k],b[k])
 if history:
  for k in ('undo','redo'):exact(a[k],b[k])
 if gizmo:
  for k in ('gizmo','dragging'):exact(a[k],b[k])
 if native:
  for k in ('legacy','native'):exact(a[k],b[k])
def rawfile(a,ref,name,seen):
 assert ref['file']==name and PurePosixPath(name).name==name and name not in seen;seen.add(name)
 p=a.evidence/name;assert p.is_file() and not p.is_symlink();b=p.read_bytes();assert pair(b)=={k:ref[k] for k in ('bytes','sha256')}
 return b
def capture(a,row,prefix,name,seen):
 s=row['state'];builtin=name in ('builtin','builtin-selected','builtin-denied');animated=name in ('animated','animated-selected','animated-denied');state(s,0 if builtin else 10)
 n=prefix+'-'+name;f=row['pixels'];p=rawfile(a,f,n+'.rgba',seen);assert [f['w'],f['h']]==s['physical'] and f['serial']==s['serial'];healthy_pixels(p,f['w'],f['h'])
 raw=rawfile(a,row['document'],n+'.json',seen);assert isinstance(row['omissions'],list)
 if builtin or animated:
  assert s['staticExport'] is False and row['asset'] is None
  if builtin:scene_doc(raw)
  else:scene_doc(raw,BEFORE);assert len(s['clips'])==1
  glb=None
 else:
  assert s['staticExport'] is True and s['clips']==[]
  hidden=([1] if name in ('hidden-parent','hidden-child','hidden-ancestor') else [2] if name in ('grand-hidden','grand-hidden-parent','hidden-descendant-overflow') else [])
  scale=AFTER if name in ('applied','redone','stale-after-apply') else [-.75,1,1] if name in ('negative-selected','negative-source') else [0,1,1] if name in ('zero-selected','zero-source') else BEFORE
  pos=TRANSLATED if name in ('legacy-translated','legacy-redo') else vec(s['legacy']['translation']) if name in ('gizmo-held','active-drag') else POS
  scene_doc(raw,scale,pos,hidden);glb=rawfile(a,row['asset'],n+'.glb',seen);glb_meshes(glb,scale,pos,hidden)
 return s,p,raw,glb,row['omissions']
def equal(a,b,pixels=True):assert a[1:]==b[1:] if pixels else a[2:]==b[2:]
def no_change(a,b):stable(a[0],b[0]);assert a[0]['serial']==b[0]['serial'];equal(a,b)
def history_at(a,u,r):assert a[0]['undo'] is u and a[0]['redo'] is r
def picked(p,row,node,view,index):
 s=row[0];assert p['index']==index and p['id']==node and p['name']==s['nativeName']==s['picked'] and [n['id'] for n in s['tree'] if n['selected']]==[node]
 assert next(x for x in s['hierarchy'] if x['id']==node)['tabIndex']==0 and p['activation']==('touch' if view=='mobile' else 'keyboard')
 if view=='desktop':assert p['focus']['nodeId']==node and p['focus']['focusVisible'] is p['focus']['documentHasFocus'] is True
def button(x,id,view):
 assert x['id']==id and x['activation']==('touch' if view=='mobile' else 'keyboard');bounds(x['rect'])
 ev=x['event'];assert ev['kind']=='click' and ev['id']==id and ev['trusted'] is True and (ev['detail']==0)==(view=='desktop')
def actual_value(x):
 if type(x) in (int,float):return x
 return {'zero':0.,'negative':-1.,'negzero':-0.,'nan':float('nan'),'inf':float('inf'),'underflow':2.**-150,'overflow':2.**128,'tiny':2.**-149,'desc':2.**126,'rounded':.75+2.**-27,'oversize':2**53,'maxsafe':2**53-1,'fraction':1.5}[x]
def f32(x):
 try:return struct.unpack('<f',struct.pack('<f',x))[0]
 except OverflowError:return math.copysign(float('inf'),x)
def check_repr(s,x):
 assert type(s) is str
 if math.isnan(x):assert s=='NaN'
 elif math.isinf(x):assert s==('Infinity' if x>0 else '-Infinity')
 elif x==0. and math.copysign(1.,x)<0:assert s=='-0'
 else:assert float(s)==x and not(s=='-0')
def check_denial(w,row,base,id,expected,next_,kind):
 assert (w['id'],w['expected'],w['next'],w['kind'])==(id,expected,next_,kind)
 res=w['result'];assert type(res['threw']) is bool;args=[actual_value(x) for x in [id,*expected,*next_]]
 assert len(res['actualArgs'])==7 and len(res['f32Args'])==6
 for s,v in zip(res['actualArgs'],args,strict=True):check_repr(s,v)
 for s,v in zip(res['f32Args'],[f32(x) for x in args[1:]],strict=True):check_repr(s,v)
 if kind=='false':assert res['threw'] is False and res['returned'] is False and 'message' not in res
 else:
  assert res['threw'] is True and res['returned'] is None and isinstance(res['message'],str) and res['message']
  assert re.search('safe|integer|id' if kind=='id' else 'world|subtree|invert|finite|represent|singular' if kind=='world' else 'scale|positive|finite|f32|number',res['message'],re.I)
 no_change(base,row);exact(base[0]['controls'],row[0]['controls']);assert base[0]['active']['id']==row[0]['active']['id']
def expected_denials(l,ids,fresh):
 d=[
 ('builtin-denied','builtin-selected',l['actions']['builtin']['id'],BEFORE,AFTER,'false'),
 ('animated-denied','animated-selected',l['actions']['animated']['id'],BEFORE,AFTER,'false'),
 ('negative-source','negative-selected',l['actions']['negative']['id'],BEFORE,AFTER,'false'),
 ('zero-source','zero-selected',l['actions']['zero']['id'],BEFORE,AFTER,'false'),
 ('active-drag','gizmo-held',ids[1],BEFORE,AFTER,'false'),
 ('stale-selection','stale-parent',ids[1],BEFORE,AFTER,'false'),
 ('stale-after-apply','applied',ids[1],BEFORE,E1,'false'),
 ]
 for n,i,e,v,k in [
  ('wrong-id',ids[0],BEFORE,AFTER,'false'),('unknown-id','maxsafe',BEFORE,AFTER,'false'),('wrong-expected',ids[1],AFTER,E1,'false'),('no-op',ids[1],BEFORE,BEFORE,'false'),('rounded-no-op',ids[1],BEFORE,['rounded',1,1],'false'),
  ('negative-id','negative',BEFORE,AFTER,'id'),('fractional-id','fraction',BEFORE,AFTER,'id'),('oversize-id','oversize',BEFORE,AFTER,'id'),('nan-id','nan',BEFORE,AFTER,'id'),('infinite-id','inf',BEFORE,AFTER,'id'),
  ('zero-next',ids[1],BEFORE,['zero',1,1],'numeric'),('negative-next',ids[1],BEFORE,['negative',1,1],'numeric'),('negative-zero-next',ids[1],BEFORE,['negzero',1,1],'numeric'),('nan-next',ids[1],BEFORE,['nan',1,1],'numeric'),('infinite-next',ids[1],BEFORE,['inf',1,1],'numeric'),
  ('underflow-next',ids[1],BEFORE,['underflow',1,1],'numeric'),('overflow-next',ids[1],BEFORE,['overflow',1,1],'numeric'),('tiny-inverse',ids[1],BEFORE,['tiny',1,1],'world'),('descendant-overflow',ids[1],BEFORE,['desc',1,1],'world'),
  ('zero-expected',ids[1],['zero',1,1],AFTER,'numeric'),('nan-expected',ids[1],['nan',1,1],AFTER,'numeric')]:
  d.append((n,'restored-scale',i,e,v,k))
 d.extend([('no-target','fresh',ids[1],BEFORE,AFTER,'false'),('old-id-after-reimport','fresh-child',ids[1],BEFORE,AFTER,'false'),('hidden-descendant-overflow','grand-hidden-parent',fresh[1],BEFORE,['desc',1,1],'world'),('hidden-ancestor','hidden-child',fresh[2],[3,1,1],AFTER,'false')])
 assert [v[0] for v in d]==DENIAL_ROWS
 return d
def verify(a,d):
 assert d['schema']=='tria-r89-studio-local-scale-v1' and d['scope']==SCOPE and d['signals']=={'errors':[],'external':[],'http':[]} and d['playwright']=='1.62.1' and re.fullmatch(r'\d+(?:\.\d+){3}',d['browser'])
 want=a.expect=='desired';assert d['targetPassed'] is want and a.runner_exit.read_text().strip()==('0' if want else '1')
 built=provenance(a,d);nr=native(a,d);seen=set();views=[]
 for l,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert (l['view'],l['w'],l['h'],l['want'],l['downloads'])==(view,w,h,want,0)
  names=set(COMMON_ROWS+(DESIRED_ROWS+DENIAL_ROWS if want else []));assert set(l['caps'])==names
  start=len(seen);rows={n:capture(a,l['caps'][n],view,n,seen) for n in names};A=l['actions']
  builtin,bs,anim,as_,neg,zero,local,child,parent,again=[rows[n] for n in COMMON_ROWS[:10]]
  assert l['skip']['id']=='studio-skip-viewport' and l['skip']['focusVisible'] is True
  bidx=next(i for i,x in enumerate(builtin[0]['tree']) if x['visible'] and x['name'])
  picked(A['builtin'],bs,builtin[0]['tree'][bidx]['id'],view,bidx)
  for k,base in [('animated',as_),('negative',neg),('zero',zero)]:
   identity(base[0]);picked(A[k],base,base[0]['tree'][1]['id'],view,1);target(base[0],want);history_at(base,False,False)
  for v in (builtin,bs,anim):target(v[0],want)
  equal(builtin,bs,False);equal(anim,as_,False)
  ids=identity(local[0]);fresh=identity(rows['fresh'][0]);assert l['ids']==ids and l['freshIds']==fresh and fresh[0]>ids[-1]
  for k in ('animated','negative','zero','static','fresh'):
   kind='static' if k=='fresh' else k;assert l['files'][k]==[{'name':WIRES[kind],'bytes':WIRE_PAIRS[kind]['bytes']}]
  target(local[0],want);history_at(local,False,False)
  for k,n,i,s in [('child','child',1,BEFORE),('parent','parent',0,[2,1,1]),('again','child-again',1,BEFORE)]:
   picked(A[k],rows[n],ids[i],view,i);target(rows[n][0],want,ids[i],s);history_at(rows[n],False,False)
  equal(child,parent,False);equal(child,again)
  tab=A['legacyTab'];assert tab['row']['nodeId'] in ids and tab['next']['tag']=='SUMMARY' and tab['ret']['nodeId']==tab['row']['nodeId'] and tab['clear']['id']=='clear-pick' and all(x['id'] not in [*IDS,APPLY] for x in tab['enter']['trace'])
  t=A['legacyInspectorTab'];assert t['legacyFocus']['active']['id']=='apply-local-translation' and t['frameNext']['id']=='frame-selected' and t['frameNext']['focusVisible'] is True and t['frameBack']['id']=='apply-local-translation'
  ld,lt,lu,lr,lrest,sm,tm,gr,held,gc,gh=[rows[n] for n in ('legacy-draft','legacy-translated','legacy-undo','legacy-redo','legacy-restore','legacy-scale-mode','legacy-translate-mode','gizmo-ready','gizmo-held','gizmo-cancelled','gizmo-hidden')]
  no_change(again,ld);bounds(A['legacyField']);button(A['legacyApply'],'apply-local-translation',view)
  history_at(lt,True,False);assert lt[0]['legacy']=={'nodeId':str(ids[1]),'translation':TRANSLATED};target(lt[0],want,ids[1],BEFORE)
  delta_doc_glb(again,lt,'translation',POS,TRANSLATED,newscale=BEFORE,newpos=TRANSLATED);assert again[1]!=lt[1] and again[3]!=lt[3]
  for k,n,ref,u,r in [('legacyUndo','legacy-undo',again,False,True),('legacyRedo','legacy-redo',lt,True,False),('legacyRestore','legacy-restore',again,False,True)]:
   button(A[k],'redo-edit' if u else 'undo-edit',view);history_at(rows[n],u,r);equal(ref,rows[n])
  assert sm[0]['gizmo']=={'mode':'Scale','requestedSpace':'World','effectiveSpace':'Local','visible':False,'hasTarget':True}
  assert tm[0]['gizmo']=={'mode':'Translate','requestedSpace':'World','effectiveSpace':'World','visible':False,'hasTarget':True}
  for k,v in [('scaleMode','2'),('translateMode','0')]:
   e=A[k];assert e['activation']=='keyboard' and e['focus']['id']=='gizmo-mode' and e['focus']['focusVisible'] is True and e['event']['trusted'] is True and e['event']['kind']=='change' and e['event']['id']=='gizmo-mode' and e['event']['value']==v
  equal(lrest,sm);equal(lrest,tm);history_at(sm,False,True);button(A['gizmoShow'],'gizmo-visible',view);equal(lrest,gr,False)
  assert gr[0]['gizmo']['visible'] is True and held[0]['dragging'] is True and gc[0]['dragging'] is False
  history_at(gr,False,True);history_at(held,False,True);history_at(gc,False,True);assert held[0]['legacy']['translation']!=POS
  pos=vec(held[0]['legacy']['translation']);delta_doc_glb(gr,held,'translation',POS,pos,newscale=BEFORE,newpos=pos)
  assert held[0]['serial']>gr[0]['serial'];target(held[0],want,ids[1],BEFORE,drag=True)
  gesture=A['gizmoGesture'];owner=gesture['owner'];ptype='touch' if view=='mobile' else 'mouse';assert type(owner) is int and gesture['pointerType']==ptype and gesture['captureAtStart'] is gesture['heldCapture'] is True and gesture['captureAfter'] is False and gesture['cancel']==('touchCancel' if view=='mobile' else 'Escape')
  assert gesture['down']['type']=='pointerdown' and gesture['down']['id']==owner and gesture['down']['trusted'] is True and gesture['down']['target']=='CANVAS'
  events=gesture['events'];assert all(x['trusted'] is True for x in events)
  for typ in ('pointerdown','pointermove','pointercancel' if view=='mobile' else 'pointerup'):assert any(x['type']==typ and x['id']==owner and x['pointerType']==ptype for x in events)
  points=A['pointerPoints'];assert points['hits']==['CANVAS','CANVAS']
  for k in ('start','end'):
   pt=points[k];vw,vh=points['viewport'];assert 0<=pt['x']<vw and 0<=pt['y']<vh and all(isfinite(x) and abs(x)<1 for x in pt['ndc'])
  assert math.hypot(points['start']['x']-points['end']['x'],points['start']['y']-points['end']['y'])>4
  equal(gr,gc,False);button(A['gizmoHide'],'gizmo-visible',view);equal(lrest,gh);history_at(gh,False,True);target(gh[0],want,ids[1],BEFORE)
  if want:
   blank,bd,st,sp,reselected,dr,en,ap,un,rd,rs=[rows[n] for n in DESIRED_ROWS]
   for v in (blank,bd,st):no_change(gh,v);target(v[0],True,ids[1],BEFORE,draft=True)
   assert blank[0]['controls']['fields'][0]['value']=='' and re_search_invalid(bd[0]['controls']['status']['text'])
   bounds(A['blankField']);button(A['blankApply'],APPLY,view)
   for k in ('staleDraftFields','fields'):
    assert len(A[k])==3
    for r in A[k]:bounds(r)
   assert [float(f['value']) for f in st[0]['controls']['fields']]==AFTER
   picked(A['staleParent'],sp,ids[0],view,0);target(sp[0],True,ids[0],[2,1,1]);equal(gh,sp,False);history_at(sp,False,True)
   picked(A['reselected'],reselected,ids[1],view,1);target(reselected[0],True,ids[1],BEFORE);equal(gh,reselected);history_at(reselected,False,True)
   for q in (dr,en):no_change(reselected,q);target(q[0],True,ids[1],BEFORE,draft=True);assert [float(f['value']) for f in q[0]['controls']['fields']]==AFTER
   assert A['draftEnter']['kind']=='keydown' and A['draftEnter']['id']==IDS[2] and A['draftEnter']['trusted'] is True and A['draftEnter']['key']=='Enter'
   button(A['apply'],APPLY,view);target(ap[0],True,ids[1],AFTER);stable(reselected[0],ap[0],history=False,native=False);assert ap[0]['legacy']==reselected[0]['legacy'];history_at(ap,True,False);assert ap[0]['serial']>en[0]['serial'] and ap[1]!=reselected[1] and ap[3]!=reselected[3]
   delta_doc_glb(reselected,ap,'scale',BEFORE,AFTER)
   for k,row,ref,scale,u,r in [('undo',un,reselected,BEFORE,False,True),('redo',rd,ap,AFTER,True,False),('restore',rs,reselected,BEFORE,False,True)]:
    button(A[k],'redo-edit' if u else 'undo-edit',view);target(row[0],True,ids[1],scale);history_at(row,u,r);equal(ref,row)
  fr,fc,gs,gd,gp,gdr,hp,hc,vr,final=[rows[n] for n in ('fresh','fresh-child','grand-selected','grand-hidden','grand-hidden-parent','grand-restored','hidden-parent','hidden-child','visibility-restored','final-child')]
  target(fr[0],want);history_at(fr,False,False);equal(local,fr)
  picked(A['freshChild'],fc,fresh[1],view,1);target(fc[0],want,fresh[1],BEFORE);equal(child,fc)
  picked(A['grandSelected'],gs,fresh[2],view,2);target(gs[0],want,fresh[2],[3,1,1]);equal(fc,gs,False)
  button(A['hideGrand'],'toggle-local-visibility',view);target(gd[0],want);history_at(gd,True,False);assert gd[0]['visibility']['localVisible'] is gd[0]['visibility']['effectiveVisible'] is False
  picked(A['grandHiddenParent'],gp,fresh[1],view,1);target(gp[0],want,fresh[1],BEFORE);equal(gd,gp,False)
  button(A['grandRestore'],'undo-edit',view);target(gdr[0],want,fresh[1],BEFORE);history_at(gdr,False,True);equal(fc,gdr)
  button(A['hideParent'],'toggle-local-visibility',view);target(hp[0],want);history_at(hp,True,False);assert hp[0]['visibility']['localVisible'] is hp[0]['visibility']['effectiveVisible'] is False
  picked(A['hiddenChild'],hc,fresh[2],view,2);target(hc[0],want);assert hc[0]['visibility']['localVisible'] is True and hc[0]['visibility']['effectiveVisible'] is False and hc[0]['gizmo']['hasTarget'] is False;equal(hp,hc,False)
  button(A['visibilityUndo'],'undo-edit',view);history_at(vr,False,True);target(vr[0],want,fresh[2],[3,1,1]);assert vr[0]['visibility']['effectiveVisible'] is True;equal(fc,vr,False)
  picked(A['finalChild'],final,fresh[1],view,1);target(final[0],want,fresh[1],BEFORE);history_at(final,False,True);equal(fc,final)
  if want:
   assert [x['name'] for x in l['denials']]==DENIAL_ROWS
   for v,(n,old,id,e,next_,kind) in zip(l['denials'],expected_denials(l,ids,fresh),strict=True):check_denial(v,rows[n],rows[old],id,e,next_,kind)
  else:assert l['denials']==[] and not ({'blankApply','apply','draftEnter','staleParent'}&set(A))
  expected_raw=3*len(names)-(6 if want else 4);assert len(seen)-start==expected_raw
  views.append({'view':view,'actualTarget':want,'nativeIds':ids,'freshIds':fresh,'completeRows':len(names),'rawFiles':expected_raw,'actualTypedDenials':len(DENIAL_ROWS) if want else 0,'nativeHistoryExact':True,'legacyTranslationGizmoHistoryRetained':True,'actualPointerOwnerCancellationRetained':True,'scaleOnlyFullJsonBinExact':want,'subtreeAndHiddenDescendantDenials':want,'staleDraftReset':want,'inactiveTabOrderRetained':True})
 assert {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file() and not p.is_symlink() for p in a.evidence.iterdir())
 nojs=d['noJs'];assert len(nojs)==2
 for r,(view,w,h) in zip(nojs,VIEWS,strict=True):assert (r['view'],r['w'],r['h'])==(view,w,h) and r['groupCount']==int(want) and r['hidden'] is True and r['fieldCounts']==[int(want)]*3 and r['applyCount']==int(want) and r['skipHidden'] is True
 assert len(seen)==(432 if want else 178),len(seen)
 return {'schema':'tria-r89-studio-local-scale-receipt-v1','classification':'observed_positive_parent_local_scale' if want else 'observed_missing_precise_scale_controls_retained_healthy','allExact':True,'actualTargetLanes':2 if want else 0,'views':views,'native':nr,'browserEvidenceFiles':len(seen),'noJs':2,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes())}
def re_search_invalid(s):return isinstance(s,str) and re.search('positive|finite|invalid|number|enter',s,re.I)
def self_test():
 assert len(COMMON_ROWS)==31 and len(DESIRED_ROWS)==11 and len(DENIAL_ROWS)==32 and len(set(COMMON_ROWS+DESIRED_ROWS+DENIAL_ROWS))==74
 assert 2*(3*len(COMMON_ROWS)-4)==178 and 2*(3*(len(COMMON_ROWS)+len(DESIRED_ROWS)+len(DENIAL_ROWS))-6)==432
 assert f32(2.**-150)==0 and f32(2.**-149)>0 and f32(2.**128)==float('inf') and f32(.75+2.**-27)==.75
 assert math.isfinite(f32(2.**126*2)) and not math.isfinite(f32(2.**126*2*3))
 print('R89 local scale pure fixture edges and fixed evidence inventory: PASS')
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=['old','desired'])
 for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence','oracle','native-origin'):p.add_argument('--'+k,type=Path)
 for k in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+k)
 a=p.parse_args()
 if a.self_test:self_test();return
 assert a.expect and all(getattr(a,k.replace('-','_')) is not None for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence','oracle','native-origin','expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'))
 print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
if __name__=='__main__':main()
