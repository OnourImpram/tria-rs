"""Strict R80 test-only local translation and existing native edit history evidence."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual CPU Studio selected static local GLB numeric translation and atomic native history; no world-space, animation, physics or GPU claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r80_local_translation_tests.rs','scripts/r80-studio-local-translation/translation-browser.cjs','scripts/r80-studio-local-translation/verify-translation.py')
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
 assert o['schema']=='tria-r80-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'



PARENT='R80TranslationParent';CHILD='R80TranslationChild';ASSET='r80-local-translation.glb'
BEFORE=[.75,.125,0];AFTER=[.375,-.25,0];PARENT_POS=[-.75,0,0]
GROUP='local-translation-controls';STATUS='local-translation-status';APPLY='apply-local-translation';IDS=['local-position-x','local-position-y','local-position-z']
NATIVE_ROWS=['before','applied','undo','redo','restore','clear','fresh']
COMMON_ROWS=['builtin','builtin-selected','local','child','parent','child-again','fresh','fresh-child','hidden','restored']
DESIRED_ROWS=['draft-invalid','denied-blank','draft-valid','applied','undone','redone','restored-translation','stale-other','unknown-id','nan','infinity','overflow','unchanged','no-target','builtin-denied']
DENIAL_ROWS=['stale-other','unknown-id','nan','infinity','overflow','unchanged','no-target']
ORACLE={'schema':'tria-r80-native-local-translation-v1','viewport':[128,96],'parentLocal':PARENT_POS,'parentScale':[2,1,1],'childBefore':BEFORE,'childAfter':AFTER,'worldBefore':[.75,.125,0],'worldAfter':[0,-.25,0],'rows':NATIVE_ROWS,'oneExistingHistoryCommand':True,'rotationScaleRetained':True,'fullRestoreExact':True}
def exact(a,b):assert json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':'))
def idval(a):assert type(a) is int and 0<a<2**53;return a
def position(v):assert isinstance(v,list) and len(v)==3 and all(type(x) in (int,float) and isfinite(x) for x in v);return v
def glb_chunks(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON' and n%4==0 and 20+n+8<=len(b)
 j=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0' and z%4==0 and 28+n+z==len(b)
 assert j['asset']['version']=='2.0' and not j.get('animations') and not j.get('skins') and not j.get('images')
 return j,b[28+n:]
def authored_glb(b):
 j,data=glb_chunks(b);assert data==struct.pack('<18f3H',-.25,-.25,0,.25,-.25,0,0,.375,0,*([0,0,1]*3),0,1,2)+b'\0\0'
 assert j['scene']==0 and j['scenes']==[{'nodes':[0]}] and j['nodes']==[{'name':PARENT,'mesh':0,'children':[1],'translation':PARENT_POS,'scale':[2,1,1]},{'name':CHILD,'mesh':1,'translation':BEFORE,'rotation':[0,0,1,0],'scale':[.75,1,1]}]
 assert j['buffers']==[{'byteLength':78}] and len(j['meshes'])==2
 glb_meshes(b,BEFORE)
def glb_meshes(b,translation,hidden=False):
 j,data=glb_chunks(b);nodes=j['nodes'];mesh_nodes=[(i,n) for i,n in enumerate(nodes) if 'mesh' in n]
 assert [n['name'] for _,n in mesh_nodes]==([PARENT] if hidden else [PARENT,CHILD])
 assert all('skin' not in n and not n.get('weights') for _,n in mesh_nodes)
 pi,p=mesh_nodes[0];assert p.get('translation',[0,0,0])==PARENT_POS and p.get('scale',[1,1,1])==[2,1,1] and p.get('rotation',[0,0,0,1])==[0,0,0,1]
 if not hidden:
  ci,c=mesh_nodes[1];assert ci in p.get('children',[]) and c.get('translation',[0,0,0])==position(translation) and c.get('scale',[1,1,1])==[.75,1,1] and c.get('rotation',[0,0,0,1])==[0,0,1,0]
 def decode(idx,width,types):
  ac=j['accessors'][idx];assert ac['componentType'] in types and ac['type']=={1:'SCALAR',3:'VEC3'}[width] and ac['count']==3 and not ac.get('sparse') and not ac.get('normalized')
  bv=j['bufferViews'][ac['bufferView']];assert bv['buffer']==0
  fmt={5126:'f',5121:'B',5123:'H',5125:'I'}[ac['componentType']];elem=struct.calcsize('<'+fmt*width);stride=bv.get('byteStride',elem);off=bv.get('byteOffset',0)+ac.get('byteOffset',0)
  assert stride>=elem and 0<=off and off+2*stride+elem<=len(data) and off+2*stride+elem<=bv.get('byteOffset',0)+bv['byteLength']
  return [struct.unpack_from('<'+fmt*width,data,off+i*stride) for i in range(3)]
 for _,n in mesh_nodes:
  mesh=j['meshes'][n['mesh']];assert len(mesh['primitives'])==1 and not mesh.get('weights')
  prim=mesh['primitives'][0];assert prim.get('mode',4)==4 and not prim.get('targets')
  assert decode(prim['attributes']['POSITION'],3,{5126})==[(-.25,-.25,0.),(.25,-.25,0.),(0.,.375,0.)]
  assert decode(prim['attributes']['NORMAL'],3,{5126})==[(0.,0.,1.)]*3 and decode(prim['indices'],1,{5121,5123,5125})==[(0,),(1,),(2,)]
  mat=j['materials'][prim['material']];assert mat.get('extensions',{}).get('KHR_materials_unlit')=={}
  assert mat['pbrMetallicRoughness']['baseColorFactor']==([1,0,0,1] if n['name']==PARENT else [0,0,1,1])
 return pair(b)
def doc(b,translation=None,hidden=False):
 d=strict(b);assert d['version']=='1.0.0'
 if translation is None:return d # unsupported built-in healthy native canonical export, not same local asset
 nodes=d['nodes'];pp=[(i,n) for i,n in enumerate(nodes) if n['name']==PARENT];cc=[n for n in nodes if n['name']==CHILD]
 assert len(pp)==1
 i,p=pp[0];assert p['translation']==PARENT_POS and p['scale']==[2,1,1] and p['rotation']==[0,0,0,1] and p['visible'] is True
 assert len(cc)==1;c=cc[0]
 assert c['parent']==i and c['translation']==position(translation) and c['scale']==[.75,1,1] and c['rotation']==[0,0,1,0]
 assert c['visible'] is (not hidden)
 if hidden:
  # EditHistory tombstones retain a hidden Scene node but detach all its bindings.
  assert all(c.get(k) is None for k in ('material','primitive','mesh'))
 return d
def doc_delta(before,after):
 d=doc(before,BEFORE);e=doc(after,AFTER);original=next(x for x in d['nodes'] if x['name']==CHILD);c=next(x for x in e['nodes'] if x['name']==CHILD)
 c['translation']=copy.deepcopy(original['translation']);exact(d,e)
def native(a,d):
 r=a.oracle;raw=(r/'oracle.json').read_bytes();assert H(raw)==a.expected_oracle_sha and pair(raw)==d['oracle'];o=strict(raw)
 k1,k2,k3,k4=[idval(o[k]) for k in ('parent','child','freshParent','freshChild')];assert k1<k2<k3<k4
 assert {k:v for k,v in o.items() if k not in ('parent','child','freshParent','freshChild')}==ORACLE
 no=a.native_origin.read_bytes();assert H(no)==a.expected_native_origin_sha;origin=strict(no)
 assert origin['schema']=='tria-r80-native-local-translation-origin-v1' and origin['mode']=='fresh_for_observation' and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and origin['nativeExit']==0 and origin['oracle']==pair(raw)
 assert origin['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 names={'oracle.json',ASSET}|{f'{n}.{x}' for n in NATIVE_ROWS for x in ('rgba','json','glb')}
 assert len(names)==23 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
 rows={n:(r/n).read_bytes() for n in names};assert origin['files']=={k:pair(v) for k,v in rows.items()}
 assert pair(rows[ASSET])==d['nativeAsset'];authored_glb(rows[ASSET])
 for n in NATIVE_ROWS:
  t=AFTER if n in ('applied','redo') else BEFORE
  healthy_pixels(rows[n+'.rgba'],128,96);doc(rows[n+'.json'],t);glb_meshes(rows[n+'.glb'],t)
  if n in ('undo','restore','fresh'):
   for x in ('rgba','json','glb'):assert rows[n+'.'+x]==rows['before.'+x]
  if n=='redo':
   for x in ('rgba','json','glb'):assert rows[n+'.'+x]==rows['applied.'+x]
 for x in ('json','glb'):assert rows['clear.'+x]==rows['before.'+x]
 for x in ('rgba','json','glb'):assert rows['before.'+x]!=rows['applied.'+x]
 doc_delta(rows['before.json'],rows['applied.json'])
 return {'files':23,'completeCpuRgba':7,'historyOneCommand':True,'fullUndoRedoExact':True,'localPositionOnly':True,'freshNodeIds':[k1,k2,k3,k4]}
def target(s,want,node=None,translation=None,draft=False):
 q=s['controls'];assert s['nativeMethods']==[want,want]
 if not want:
  assert q['group'] is False and s['native'] is None and q['fields']==[None]*3 and q['apply'] is None;return
 assert q['group'] is True and q['role']=='group' and q['label']=='Local translation' and q['hidden'] is False and q['status']['role']=='status'
 assert isinstance(q['status']['text'],str) and re.search('local|select|static',q['status']['text'],re.I)
 assert len(q['fields'])==3
 for i,f in enumerate(q['fields']):
  assert f['count']==1 and f['tag']=='INPUT' and f['type']=='number' and f['label']==['Local X','Local Y','Local Z'][i] and STATUS in f['describedBy'].split()
  assert f['disabled'] is (node is None)
 b=q['apply'];assert b['count']==1 and b['tag']=='BUTTON' and b['type']=='button' and b['text']=='Apply local translation' and STATUS in b['describedBy'].split() and b['disabled'] is False
 if node is None:assert s['native'] is None and b['ariaDisabled']=='true'
 else:
  idval(node);position(translation);assert s['native']=={'nodeId':str(node),'translation':translation}
  if not draft:assert b['ariaDisabled']=='false' and [float(f['value']) for f in q['fields']]==translation
def identity(s,hidden=False):
 ns=s['tree'];assert [n['name'] for n in ns]==([PARENT] if hidden else [PARENT,CHILD])
 assert [n['depth'] for n in ns]==([0] if hidden else [0,1]) and all(n['visible'] is True for n in ns)
 ids=[idval(n['id']) for n in ns];assert len(set(ids))==len(ids) and ids==[n['id'] for n in s['hierarchy']]
 assert sum(n['tabIndex']==0 for n in s['hierarchy'])==1
 assert all(n['selected'] in ('true','false') for n in s['hierarchy'])
 for n,h in zip(ns,s['hierarchy'],strict=True):assert h['selected']==str(n['selected']).lower()
 if not hidden:assert ids[0]<ids[1]
 return ids
def focus_target(a,id):
 assert a['id']==id and a['focusVisible'] is a['documentHasFocus'] is True
 rect=a['rect'];w,h=a['viewport'];assert rect['w']>=44 and rect['h']>=44 and rect['x']>=-1 and rect['y']>=-1 and rect['x']+rect['w']<=w+1 and rect['y']+rect['h']<=h+1 and a['scrollWidth']<=w+1
def bounds(rect):
 assert all(type(v) in (int,float) and isfinite(v) for v in rect.values())
 assert rect.get('w',rect.get('width',0))>=44 and rect.get('h',rect.get('height',0))>=44
def state(s,scene):
 assert s['scene']==scene and s['t']==0 and s['playing'] is s['busy'] is False and s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu'
 address=s['address'];assert address['path']=='/tria-rs/studio/' and address['search']=='?scene=gltf-pbr-gallery&keep=opaque%20value' and address['hash']=='#cpu' and address['navigation']==1 and type(address['timeOrigin']) in (int,float) and isfinite(address['timeOrigin']) and address['timeOrigin']>0
 assert type(s['serial']) is int and s['serial']>0 and all(type(x) is int and x>0 for x in s['physical'])
 assert all(type(s[k]) is bool for k in ('undo','redo','staticExport'))
 assert s['gizmo']['mode']=='Translate' and s['gizmo']['requestedSpace']==s['gizmo']['effectiveSpace']=='World' and s['gizmo']['visible'] is False
 assert s['gizmo']['hasTarget'] is bool(s['nativeName'])
def stable(a,b,selection=True,history=True):
 for k in ('scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical'):exact(a[k],b[k])
 if selection:
  for k in ('tree','nativeName','picked','gizmo'):exact(a[k],b[k])
 if history:
  for k in ('undo','redo'):exact(a[k],b[k])
def rawfile(a,ref,name,seen):
 assert ref['file']==name and PurePosixPath(name).name==name and name not in seen;seen.add(name)
 p=a.evidence/name;assert p.is_file() and not p.is_symlink();b=p.read_bytes();assert pair(b)=={k:ref[k] for k in ('bytes','sha256')}
 return b
def capture(a,row,prefix,name,seen):
 s=row['state'];scene=0 if name in ('builtin','builtin-selected','builtin-denied') else 10;state(s,scene)
 n=prefix+'-'+name;f=row['pixels'];p=rawfile(a,f,n+'.rgba',seen);assert [f['w'],f['h']]==s['physical'] and f['serial']==s['serial'];healthy_pixels(p,f['w'],f['h'])
 raw=rawfile(a,row['document'],n+'.json',seen)
 if scene==0:assert s['staticExport'] is False and row['asset'] is None;doc(raw);glb=None
 else:
  assert s['staticExport'] is True;glb=rawfile(a,row['asset'],n+'.glb',seen)
  trans=AFTER if name in ('applied','redone') else BEFORE
  doc(raw,trans,name=='hidden');glb_meshes(glb,trans,name=='hidden')
 return s,p,raw,glb
def equal(a,b,pixels=True):assert a[1:]==b[1:] if pixels else a[2:]==b[2:]
def no_scene_change(a,b):stable(a[0],b[0]);assert a[0]['serial']==b[0]['serial'];equal(a,b)
def lane_caps(l,want,names):
 # The browser's seven ordinary direct-denial captures are recorded literally
 # under denials[].capture (not duplicated in caps). Require the exact existing
 # split before joining a local copy; every raw/typed/state assertion below
 # still consumes the original genuine capture and unchanged complete file set.
 assert isinstance(l['caps'],dict)
 caps=dict(l['caps'])
 if want:
  denials=l['denials']
  assert isinstance(denials,list) and all(isinstance(x,dict) for x in denials)
  assert [x['name'] for x in denials]==DENIAL_ROWS
  assert set(caps)==names-set(DENIAL_ROWS)
  for x in denials:
   assert x['name'] not in caps and isinstance(x['capture'],dict)
   caps[x['name']]=x['capture']
 assert set(caps)==names
 return caps
def verify(a,d):
 assert d['schema']=='tria-r80-studio-local-translation-v1' and d['scope']==SCOPE and d['signals']=={'errors':[],'external':[],'http':[]} and d['playwright']=='1.62.1' and re.fullmatch(r'\d+(?:\.\d+){3}',d['browser'])
 want=a.expect=='desired';assert d['targetPassed'] is want and a.runner_exit.read_text().strip()==('0' if want else '1')
 built=provenance(a,d);nr=native(a,d);seen=set();views=[]
 for l,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert (l['view'],l['w'],l['h'],l['want'],l['downloads'])==(view,w,h,want,0)
  names=set(COMMON_ROWS+(DESIRED_ROWS if want else []));caps=lane_caps(l,want,names)
  rows={n:capture(a,caps[n],view,n,seen) for n in names}
  builtin,builtin_selected,local,child,parent,again,fresh,fresh_child,hidden,restored=[rows[n] for n in COMMON_ROWS]
  bsel=l['builtinSelection'];assert type(bsel['index']) is int and 0<=bsel['index']<len(builtin[0]['tree'])
  bnode=builtin[0]['tree'][bsel['index']];assert bnode['visible'] is True and bnode['name'] and type(bnode['id']) is int and 0<=bnode['id']<2**53
  assert bsel['index']==next(i for i,n in enumerate(builtin[0]['tree']) if n['visible'] and n['name']) and (bsel['nodeId'],bsel['name'])==(bnode['id'],bnode['name'])
  bs=builtin_selected[0];assert bs['nativeName']==bs['picked']==bnode['name'] and [n['id'] for n in bs['tree'] if n['selected']]==[bnode['id']]
  assert next(n for n in bs['hierarchy'] if n['id']==bnode['id'])['tabIndex']==0 and bsel['activation']==('touch' if view=='mobile' else 'keyboard')
  if view=='desktop':assert bsel['focus']['nodeId']==bnode['id'] and bsel['focus']['focusVisible'] is bsel['focus']['documentHasFocus'] is True
  stable(builtin[0],bs,False);assert not bs['undo'] and not bs['redo'] and bs['serial']>builtin[0]['serial'];equal(builtin,builtin_selected,False);target(bs,want)
  if want:
   bd=l['builtinDenial'];assert bd['name']=='builtin-denied' and bd['capture']==caps['builtin-denied'] and bd['node']==bnode['id'] and bd['action']=='unsupported'
   res=bd['result'];assert res['threw'] is True or res['returned'] is False
   if res['threw']:assert res['returned'] is None and isinstance(res['message'],str)
   no_scene_change(builtin_selected,rows['builtin-denied']);target(rows['builtin-denied'][0],True)
  else:assert l['builtinDenial'] is None
  first=identity(local[0]);second=identity(fresh[0]);assert first[1]<second[0]<second[1]
  assert l['first']=={'parent':first[0],'child':first[1]} and l['second']=={'parent':second[0],'child':second[1]}
  assert l['skip']['id']=='studio-skip-viewport' and l['skip']['focusVisible'] is True
  for k,pick,which,ix in [('selection',child,CHILD,first[1]),('parentPick',parent,PARENT,first[0]),('again',again,CHILD,first[1]),('freshSelect',fresh_child,CHILD,second[1])]:
   p=l[k];assert p['id']==ix and p['activation']==('touch' if view=='mobile' else 'keyboard')
   assert pick[0]['nativeName']==pick[0]['picked']==which and [x['id'] for x in pick[0]['tree'] if x['selected']]==[ix]
   assert next(x for x in pick[0]['hierarchy'] if x['id']==ix)['tabIndex']==0
   if view=='desktop':assert p['focus']['nodeId']==ix and p['focus']['focusVisible'] is True and p['focus']['documentHasFocus'] is True
  for f in ('file','refile'):assert l[f]==[{'name':ASSET,'bytes':d['nativeAsset']['bytes']}]
  target(builtin[0],want);target(local[0],want);target(child[0],want,first[1],BEFORE);target(parent[0],want,first[0],PARENT_POS);target(again[0],want,first[1],BEFORE);target(fresh[0],want);target(fresh_child[0],want,second[1],BEFORE);target(hidden[0],want);target(restored[0],want)
  for v in (builtin,local,fresh,hidden,restored):assert v[0]['nativeName']==''
  assert [local[0]['undo'],local[0]['redo'],fresh[0]['undo'],fresh[0]['redo']]==[False]*4
  assert identity(hidden[0],True)==[second[0]] and identity(restored[0])==second
  assert hidden[0]['undo'] is True and hidden[0]['redo'] is False and restored[0]['undo'] is False and restored[0]['redo'] is True
  assert l['hide']['id']=='hide-selected' and l['undoHide']['id']=='undo-edit'
  assert l['hide']['activation']==l['undoHide']['activation']==('touch' if view=='mobile' else 'keyboard')
  equal(child,parent,False);equal(child,again);equal(local,fresh);equal(child,fresh_child);equal(fresh,restored);assert hidden[1]!=fresh[1] and hidden[3]!=fresh[3]
  for v in (child,parent,again,fresh,fresh_child):stable(local[0],v[0],False,True)
  if want:
   invalid,denied,draft,moved,undone,redone,restore=[rows[n] for n in DESIRED_ROWS[:7]]
   for q in (invalid,denied,draft):no_scene_change(again,q);target(q[0],True,first[1],BEFORE,True)
   assert invalid[0]['controls']['fields'][0]['value']=='' and re.search('invalid|finite|number|enter',denied[0]['controls']['status']['text'],re.I)
   assert [float(f['value']) for f in draft[0]['controls']['fields']]==AFTER
   stable(again[0],moved[0],True,False);assert moved[0]['undo'] is True and moved[0]['redo'] is False and moved[0]['serial']>draft[0]['serial']
   target(moved[0],True,first[1],AFTER);assert moved[1]!=again[1] and moved[3]!=again[3];doc_delta(again[2],moved[2])
   for q,t,history in ((undone,BEFORE,[False,True]),(redone,AFTER,[True,False]),(restore,BEFORE,[False,True])):
    stable(again[0],q[0],True,False);target(q[0],True,first[1],t);assert [q[0]['undo'],q[0]['redo']]==history
   assert moved[0]['serial']<undone[0]['serial']<redone[0]['serial']<restore[0]['serial']
   equal(undone,again);equal(redone,moved);equal(restore,again)
   assert set(l['desired'])=={'blank','fieldRects','apply','undo','redo','restore'}
   assert len(l['desired']['fieldRects'])==3
   for rect in l['desired']['fieldRects']:bounds(rect)
   for k in ('blank','apply'):
    x=l['desired'][k];bounds(x['rect']);assert x['activation']==('touch' if view=='mobile' else 'keyboard') and x['event']['trusted'] is True and (x['event']['detail']==0)==(view=='desktop')
   for k,id in [('undo','undo-edit'),('redo','redo-edit'),('restore','undo-edit')]:
    x=l['desired'][k];assert x['id']==id and x['activation']==('touch' if view=='mobile' else 'keyboard')
   assert [x['name'] for x in l['denials']]==DENIAL_ROWS
   for i,(x,name) in enumerate(zip(l['denials'],DENIAL_ROWS,strict=True)):
    assert x['capture']==caps[name];assert x['result']['threw'] is True or x['result']['returned'] is False
    if x['result']['threw']:assert x['result']['returned'] is None and isinstance(x['result']['message'],str)
    expect_node=[first[0],2**53-1,first[1],first[1],first[1],first[1],first[1]][i]
    assert x['node']==expect_node and x['action']==['stale','unknown','nan','infinity','overflow','unchanged','stale'][i]
    q=rows[name];no_scene_change(fresh if name=='no-target' else restore,q)
  else:assert l['desired']=={} and l['denials']==[]
  views.append({'view':view,'actualTarget':want,'nativeSelectedId':first[1],'freshSelectedId':second[1],'retainedHealthy':True,'oneExplicitApply':want,'actualTypedDenials':len(l['denials'])+int(want),'builtinSelectedUnsupported':True,'rawFiles':72 if want else 28})
 assert len(d['noJs'])==2
 for l,(v,w,h) in zip(d['noJs'],VIEWS,strict=True):
  assert (l['view'],l['w'],l['h'],l['groupCount'],l['fieldCounts'],l['applyCount'],l['hidden'],l['skipHidden'])==(v,w,h,int(want),[int(want)]*3,int(want),True,True)
 assert len(seen)==(144 if want else 56) and {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file() and not p.is_symlink() for p in a.evidence.iterdir())
 return {'classification':'observed_native_numeric_local_translation' if want else 'observed_missing_numeric_local_translation','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':len(seen),'noJs':2}
def self_test():
 for w,h,b in ((2,2,b'\0'*16),(2,2,b'\0'*12),(0,1,b'')):
  try:healthy_pixels(b,w,h)
  except AssertionError:continue
  raise AssertionError('invalid CPU buffer admitted')
 for pos in ([True,0,0],[0,0],[0,0,float('inf')],['0',0,0]):
  try:position(pos)
  except AssertionError:continue
  raise AssertionError('invalid typed local position admitted')
 for x in (False,0,-1,2**53):
  try:idval(x)
  except AssertionError:continue
  raise AssertionError('invalid actual process-local identity admitted')
 for b in (b'',b'glTF'+b'\0'*24,struct.pack('<4sII',b'glTF',2,12)):
  try:glb_chunks(b)
  except (AssertionError,struct.error):continue
  raise AssertionError('malformed GLB admitted')
 print('R80 parser-only: three malformed CPU buffers, four invalid typed local positions, four invalid process-local IDs and three malformed GLBs rejected; no actual runtime claim.')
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
