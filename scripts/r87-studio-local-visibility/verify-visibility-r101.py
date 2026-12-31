"""R101 current R87 gate: retain literal native visibility evidence, guard header during capture.

The original R87 browser and verifier remain the immutable historical source pins.
This current-only verifier binds its own tracked bytes separately and changes only
header availability for the two actual captured rows; the native wire is retained.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite,isclose,sin,cos,tan,radians,hypot,sqrt
import argparse,base64,copy,gzip,io,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual Studio non-destructive selected local GLB visibility, one native history command and inherited visibility, retained legacy tombstone; no GPU/renderer/physics or new SDK claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r87_local_visibility_tests.rs','scripts/r87-studio-local-visibility/visibility-browser.cjs','scripts/r87-studio-local-visibility/verify-visibility.py')
CURRENT='scripts/r87-studio-local-visibility/verify-visibility-r101.py'
HEADER_CONTRACT='r101-captured-header-guard-v1'
HELD_EXPORT_ROWS=frozenset(('gizmo-held','active-drag-deny'))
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
 assert a.expect=='desired'
 current=T/CURRENT;assert current.is_file() and not current.is_symlink() and current.resolve()==Path(__file__).resolve() and current.read_bytes()==G(T,'show','HEAD:'+CURRENT)
 assert set(s['files'])==set(NATIVE+TEST)
 for n in NATIVE+TEST:
  r=B if n in NATIVE else T;b=(r/n).read_bytes()
  assert pair(b)==s['files'][n] and b==G(r,'show','HEAD:'+n),n
 studio=(P/'studio/index.html').read_bytes();bb=a.binding.read_bytes();b=strict(bb)
 assert b['schema']=='tria-build-input-binding-v1' and b['kind']=='studio' and b['mode']=='fresh_build' and len(studio)<=8*1024*1024
 files=b['inputs']['files'];assert H(json.dumps(dict(sorted(files.items())),separators=(',',':')).encode())==b['inputs']['sha256']
 sys.path.insert(0,str(B/'scripts'));from artifact_inputs import input_snapshot
 names=set(G(B,'ls-files','-z').decode().rstrip('\0').split('\0'));assert input_snapshot(B,names,'studio')==b['inputs']
 for n,h in files.items():assert H(G(B,'show','HEAD:'+n))==H((B/n).read_bytes())==h,n
 assert b['outputs']=={'dist/Tria-Studio.html':H(studio)}
 m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",studio);assert m
 with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True))) as f:wasm=f.read(64*1024*1024+1)
 assert len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0' and H(wasm)==b['embedded_wasm_sha256']
 built={**pair(studio),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(files),'inputSha256':b['inputs']['sha256']};assert built==s['built']
 ob=a.origin.read_bytes();assert H(ob)==a.expected_origin_sha and pair(ob)==s['origin'];o=strict(ob)
 assert o['schema']=='tria-r87-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
NAMES=['R87VisibilityRoot','R87VisibilityBranch','R87VisibilityMesh','R87VisibilityPeer'];RENAMED='R87VisibilityPeerEdited'
WIRES={'glb': {'bytes': 1592, 'sha256': '95c4f65e9a4fb9696d4af4ca3c2965f22ebc51e2c95db3ee6e687fb31487ba58'}, 'animated': {'bytes': 2036, 'sha256': 'a96756cb4edc10c96f207b5f93c6750e8e99b7ec1071b48db34df22ea45b7ae8'}}
POS=[(.5,0.,0.),(-.5,0.,0.),(0.,.5,0.),(0.,-.5,0.),(0.,0.,.5),(0.,0.,-.5)]
IND=[4,0,2,4,2,1,4,1,3,4,3,0,5,2,0,5,1,2,5,3,1,5,0,3]
NATIVE_ROWS=['before','hidden','hidden-peer','renamed','shown','undo-show','undo-name','undo-hide','redo-hide','redo-name','redo-show','root-before','all-hidden','root-restored','nested-parent-hidden','nested-child-hidden','nested-parent-shown','nested-restored']
COMMON=['builtin','builtin-selected','animated','animated-selected','local-unselected','legacy-before','legacy-hidden','legacy-peer','legacy-renamed','legacy-undo-name','legacy-undo-hide','legacy-restored','fresh-unselected','fresh-before']
DESIRED=['builtin-deny','animated-deny','no-selection-deny','hidden','wrong-id','stale-id','wrong-expected','no-op','negative-id','fractional-id','oversize-id','nan-id','infinite-id','hidden-peer','renamed','shown','undo-show','undo-name','undo-hide','redo-hide','redo-name','redo-show','root-before','all-hidden','all-hidden-denial','root-restored','nested-parent-hidden','nested-child-hidden','nested-parent-shown','nested-restored','visible-child','gizmo-ready','gizmo-held','active-drag-deny','gizmo-release','gizmo-hidden','hidden-gizmo-parent','hidden-gizmo-child','hidden-gizmo-after']
ALL=[True]*4;HIDE=[True,False,True,True];ROOT_HIDE=[False,True,True,True];CHILD_HIDE=[True,False,False,True];OWN_CHILD_HIDE=[True,True,False,True]
FLAGS={
 'before':(ALL,False,1,0,0),'hidden':(HIDE,False,1,1,0),'hidden-peer':(HIDE,False,3,1,0),
 'renamed':(HIDE,True,3,2,0),'shown':(ALL,True,1,3,0),
 'undo-show':(HIDE,True,1,2,1),'undo-name':(HIDE,False,1,1,2),'undo-hide':(ALL,False,1,0,3),
 'redo-hide':(HIDE,False,1,1,2),'redo-name':(HIDE,True,1,2,1),'redo-show':(ALL,True,1,3,0),
 'root-before':(ALL,True,0,3,0),'all-hidden':(ROOT_HIDE,True,0,4,0),'root-restored':(ALL,True,0,5,0),
 'nested-parent-hidden':(HIDE,True,2,6,0),'nested-child-hidden':(CHILD_HIDE,True,2,7,0),'nested-parent-shown':(OWN_CHILD_HIDE,True,1,8,0),'nested-restored':(ALL,True,2,9,0),
}
def effective(local):return [local[0],local[0] and local[1],local[0] and local[1] and local[2],local[0] and local[3]]
def exact(a,b):assert json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':'))
def ids_ok(ids):assert type(ids) is list and len(ids)==4 and ids==sorted(set(ids)) and all(type(n) is int and 0<n<2**53 for n in ids);return ids
def names(renamed):return NAMES[:3]+[RENAMED if renamed else NAMES[3]]
def glb_chunks(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON' and n%4==0 and 20+n+8<=len(b)
 d=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0' and z%4==0 and 28+n+z==len(b)
 assert d['asset']['version']=='2.0';return d,b[28+n:]
def primitive(d,b,node,idx):
 assert node.get('translation',[0,0,0])==([-0.75,0,0] if idx==2 else [0.75,0,0])
 assert node.get('rotation',[0,0,0,1])==[0,0,0,1] and node.get('scale',[1,1,1])==[1,1,1] and 'skin' not in node
 mesh=d['meshes'][node['mesh']];assert len(mesh['primitives'])==1;pr=mesh['primitives'][0];assert pr.get('mode',4)==4 and not pr.get('targets')
 def get(index,dim,types,count):
  a=d['accessors'][index];assert a['componentType'] in types and a['type']=={1:'SCALAR',3:'VEC3'}[dim] and a['count']==count and not a.get('sparse') and not a.get('normalized')
  v=d['bufferViews'][a['bufferView']];fmt={5126:'f',5123:'H',5125:'I',5121:'B'}[a['componentType']];size=struct.calcsize('<'+fmt*dim)
  off=v.get('byteOffset',0)+a.get('byteOffset',0);stride=v.get('byteStride',size);assert v['buffer']==0 and stride>=size and off>=v.get('byteOffset',0) and off+(count-1)*stride+size<=min(len(b),v.get('byteOffset',0)+v['byteLength'])
  return [struct.unpack_from('<'+fmt*dim,b,off+i*stride) for i in range(count)]
 assert get(pr['attributes']['POSITION'],3,{5126},6)==POS
 assert get(pr['attributes']['NORMAL'],3,{5126},6)==[tuple(x*2 for x in p) for p in POS]
 assert get(pr['indices'],1,{5121,5123,5125},24)==[(x,) for x in IND]
 m=d['materials'][pr['material']];assert m.get('alphaMode','OPAQUE')=='OPAQUE' and 'KHR_materials_unlit' in m.get('extensions',{})
 assert m['pbrMetallicRoughness']['baseColorFactor']==([.875,.25,.125,1] if idx==2 else [.125,.5,.875,1])
def glb_semantic(b,local,renamed,authored=False,animated=False):
 d,bin=glb_chunks(b);eff=effective(local);visible=[i for i in range(4) if eff[i]]
 ns=d['nodes'];assert [n['name'] for n in ns]==[names(renamed)[i] for i in visible]+([] if authored else ['sun'])
 positions={i:j for j,i in enumerate(visible)}
 for i in visible:
  node=ns[positions[i]];kids={0:[1,3],1:[2],2:[],3:[]}[i]
  assert node.get('children',[])==[positions[x] for x in kids if x in positions]
  if i<2:assert 'mesh' not in node
  else:primitive(d,bin,node,i)
 if authored:
  assert d['scenes'][0]['nodes']==[0] and bool(d.get('animations'))==animated
  if animated:
   a=d['animations'];assert len(a)==1 and len(a[0]['channels'])==1 and a[0]['channels'][0]['target']=={'node':2,'path':'translation'}
  assert not d.get('skins')
 else:
  assert not d.get('animations') and not d.get('skins') and not d.get('images')
  assert d['scenes'][d.get('scene',0)]['nodes']==[0,len(visible)]
  sun=ns[-1];assert sun['extensions']['KHR_lights_punctual']['light']==0 and 'mesh' not in sun and not sun.get('children')
  lights=d['extensions']['KHR_lights_punctual']['lights'];assert len(lights)==1 and lights[0]['type']=='directional'
  assert len(sun['rotation'])==4 and all(isfinite(x) for x in sun['rotation']) and abs(sum(x*x for x in sun['rotation'])-1)<1e-5
 return d,bin
def doc_shape(d,local,renamed,*,legacy=False):
 ns=d['nodes'];assert d['version']=='1.0.0' and [n['name'] for n in ns]==names(renamed)
 assert [n['parent'] for n in ns]==[None,0,1,0] and [n['visible'] for n in ns]==local
 for i,n in enumerate(ns):
  assert n['translation']==([-.75,0,0] if i==2 else [.75,0,0] if i==3 else [0,0,0])
  assert n['rotation']==[0,0,0,1] and n['scale']==[1,1,1]
  attached=i>=2 and not (legacy and i==2)
  assert (n.get('material') is not None)==attached and (n.get('mesh') is not None or n.get('primitive') is not None)==attached
def doc_expected(base,local,renamed):
 d=copy.deepcopy(base)
 for i,n in enumerate(d['nodes']):n['visible']=local[i];n['name']=names(renamed)[i]
 return d
def tree_check(tree,ids,local,renamed,selected,*,legacy=False):
 idx=[0,3] if legacy else list(range(4));assert [x['id'] for x in tree]==[ids[i] for i in idx]
 assert [x['name'] for x in tree]==[names(renamed)[i] for i in idx]
 assert [x['depth'] for x in tree]==[[0,1,2,1][i] for i in idx]
 assert [x['visible'] for x in tree]==[local[i] for i in idx]
 assert [x['id'] for x in tree if x['selected']]==([] if selected is None else [ids[selected]])
 assert all(set(x)=={'id','name','depth','visible','selected'} and type(x['visible']) is bool and type(x['selected']) is bool for x in tree)
def pixels(b,w,h,healthy=True):
 assert type(w) is int and type(h) is int and 0<w<=8192 and 0<h<=8192 and len(b)==w*h*4
 if healthy:assert any(b[i:i+4]!=b[:4] for i in range(0,len(b),4))
def raw_equal(a,b,p=True):
 assert a[1:]==b[1:]
 if p:assert a[0]==b[0]
def rename_glb(a,b,name):
 x,xb=glb_chunks(a);y,yb=glb_chunks(b);n=[z for z in x['nodes'] if z['name']==NAMES[3]];assert len(n)==1;n[0]['name']=name;exact(x,y);assert xb==yb
def native(a,d):
 r=a.oracle;raw=(r/'oracle.json').read_bytes();assert pair(raw)==d['oracle'] and H(raw)==a.expected_oracle_sha
 o=strict(raw);ids=ids_ok(o['ids']);lid=ids_ok(o['legacyIds']);assert lid[0]>ids[-1]
 assert o=={'schema':'tria-r87-native-visibility-reference-v1','viewport':[128,96],'ids':ids,'legacyIds':lid,'rows':NATIVE_ROWS,'nativeReferenceOnly':True,'exactBindingRetention':True,'oneCommandPerToggle':True,'laterRenameRetained':True,'allHiddenCanRestoreReference':True,'inheritedOwnVisibilityIndependent':True,'legacyDeleteDetachesAndUndoRestores':True}
 ob=a.native_origin.read_bytes();ori=strict(ob);assert H(ob)==a.expected_native_origin_sha and ori['schema']=='tria-r87-native-visibility-origin-v1' and ori['mode']=='fresh_for_observation' and ori['nativeExit']==0 and ori['oracle']==pair(raw)
 assert ori['source']=={k:d['source'][k] for k in ('commit','tree')} and ori['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 expected={f'{n}.{ex}' for n in NATIVE_ROWS for ex in ('rgba','json','tree.json','meta.json','glb') if n!='all-hidden' or ex!='glb'}|{'oracle.json','r87-local-visibility.glb','r87-local-visibility-animated.glb'}
 assert len(expected)==92 and {x.name for x in r.iterdir()}==expected and all(x.is_file() and not x.is_symlink() for x in r.iterdir())
 allraw={n:(r/n).read_bytes() for n in expected};assert ori['files']=={n:pair(v) for n,v in allraw.items()}
 for k,n in [('glb','r87-local-visibility.glb'),('animated','r87-local-visibility-animated.glb')]:
  b=allraw[n];assert pair(b)==WIRES[k]==d['nativeWires'][k];glb_semantic(b,ALL,False,True,k=='animated')
 base=strict(allraw['before.json']);rows={}
 for n in NATIVE_ROWS:
  local,renamed,sel,undo,redo=FLAGS[n];eff=effective(local);s=allraw[n+'.rgba'];j=allraw[n+'.json'];g=allraw.get(n+'.glb');meta=strict(allraw[n+'.meta.json'])
  pixels(s,128,96,n!='all-hidden');doc=strict(j);doc_shape(doc,local,renamed);exact(doc,doc_expected(base,local,renamed));tree_check(strict(allraw[n+'.tree.json']),ids,local,renamed,sel)
  assert meta=={'ids':ids,'local':local,'effective':eff,'bindingCounts':[0,0,1,1],'drawIds':[ids[i] for i in (2,3) if eff[i]],'selected':ids[sel],'undo':undo,'redo':redo,'noTombstones':True,'exactBindings':True,'exactResourceCounts':True}
  if g is None:assert n=='all-hidden'
  else:glb_semantic(g,local,renamed)
  rows[n]=(s,j,g)
 for x,y in [('hidden','undo-name'),('before','undo-hide'),('hidden','redo-hide'),('undo-show','redo-name'),('shown','redo-show'),('root-before','root-restored')]:raw_equal(rows[x],rows[y])
 assert rows['before'][0]!=rows['hidden'][0] and rows['before'][0]==rows['shown'][0] and rows['before'][2]!=rows['shown'][2]
 assert rows['hidden-peer'][0]==rows['renamed'][0];rename_glb(rows['hidden-peer'][2],rows['renamed'][2],RENAMED)
 assert rows['all-hidden'][0]!=rows['root-before'][0] and rows['all-hidden'][2] is None
 assert rows['nested-parent-hidden'][0]==rows['nested-child-hidden'][0]==rows['nested-parent-shown'][0] and rows['nested-parent-hidden'][2]==rows['nested-child-hidden'][2]
 assert rows['nested-restored'][1:]==rows['shown'][1:]
 return {'files':92,'completeCpuRgba':18,'completeGlb':17,'nativeReferenceOnly':True,'exactBindingsAndResourceCounts':True,'oneCommandPerToggle':True,'laterRenameRetained':True,'allHiddenRestored':True,'inheritedOwnVisibilityIndependent':True,'legacyDeleteControls':True}
def stable(a,b,history=True):
 for k in ('scene','t','yaw','pitch','zoom','playing','busy','backend','engine','address','physical','settings','clips'):exact(a[k],b[k])
 if history:assert (a['undo'],a['redo'])==(b['undo'],b['redo'])
def status(s,want,expected=None):
 c=s['controls'];assert s['nativeRead'] is want and s['nativeApply'] is want and c['group'] is want
 if not want:assert s['visibility'] is None and c['status'] is None and c['button'] is None;return
 assert c['role']=='group' and c['label']=='Local visibility' and c['hidden'] is False and c['status']['role']=='status' and c['status']['live']=='polite'
 exact(s['visibility'],expected);b=c['button'];assert b['id']=='toggle-local-visibility' and b['tag']=='BUTTON' and b['type']=='button' and 'local-visibility-status' in b['describedBy'].split()
 if expected:
  assert b['disabled'] is False and b['tabIndex']==0 and b['ariaDisabled']!='true' and b['text']==('Hide in place' if expected['localVisible'] else 'Show in place')
  if expected['localVisible'] and not expected['effectiveVisible']:assert re.search(r'hidden by (?:an? )?ancestor',c['status']['text'],re.I)
  elif not expected['localVisible']:assert re.search('hidden',c['status']['text'],re.I)
  else:assert re.search('visible',c['status']['text'],re.I)
  if c['visible']:assert min(b['rect']['w'],b['rect']['h'])>=44
 else:assert b['disabled'] or (b['tabIndex']==-1 and b['ariaDisabled']=='true')
def vis(id,local,eff):return {'nodeId':str(id),'localVisible':local,'effectiveVisible':eff}
def trusted(act,id,view):
 ev=act['event'];assert ev['id']==id and ev['trusted'] is True and (ev['detail']==0 if view=='desktop' else ev['detail']>0) and act['activation']==('keyboard' if view=='desktop' else 'touch')
 if 'rect' in act:
  r=act['rect'];w,h=next((w,h) for v,w,h in VIEWS if v==view);assert min(r['width'],r['height'])>=44 and 0<=r['x']+r['width']/2<w and 0<=r['y']+r['height']/2<h
  if view=='desktop':assert act['focus']['id']==id and act['focus']['focusVisible'] and act['focus']['documentHasFocus']
def check_header_export(row,s,asset):
 held=row in HELD_EXPORT_ROWS
 assert s['drag'] is held and type(s['staticExport']) is bool
 assert (asset is not None)==s['staticExport']
 if held:assert s['staticExport'] is True
 assert s['exportDisabled']==str(not s['staticExport'] or held).lower()
def verify(a,d):
 want=a.expect=='desired';assert want and a.runner_exit.read_bytes()==(b'0\n' if want else b'1\n')
 assert d['schema']=='tria-r87-studio-local-visibility-v1' and d['scope']==SCOPE and d['targetPassed'] is want and d['signals']=={'errors':[],'external':[],'http':[]}
 assert d['playwright']=='1.62.1' and re.fullmatch(r'\d+(?:\.\d+){3}',d['browser'])
 built=provenance(a,d);nr=native(a,d);seen=set();views=[]
 def get(desc,name):
  assert desc['file']==name and name not in seen;p=a.evidence/name;assert p.is_file() and not p.is_symlink();b=p.read_bytes();assert pair(b)=={'bytes':desc['bytes'],'sha256':desc['sha256']};seen.add(name);return b
 for lane,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  start=len(seen);assert (lane['view'],lane['w'],lane['h'],lane['want'])==(view,w,h,want)
  ids=ids_ok(lane['ids']);fid=ids_ok(lane['freshIds']);assert fid[0]>ids[-1]
  assert lane['skip']['id']=='studio-skip-viewport' and lane['skip']['focusVisible'] is True and lane['legacyTab']['clear']['id']=='clear-pick' and lane['legacyTab']['next']['tag']=='SUMMARY'
  assert lane['legacyTab']['row']['nodeId']==lane['legacyTab']['ret']['nodeId'] and all(lane['legacyTab'][k]['focusVisible'] for k in ('row','next','ret','clear')) and all(x['id']!='toggle-local-visibility' for x in lane['legacyTab']['enter']['trace'])
  assert lane['file']==lane['freshFile']==[{'name':'r87-local-visibility.glb','bytes':WIRES['glb']['bytes']}] and lane['animatedFile']==[{'name':'r87-local-visibility-animated.glb','bytes':WIRES['animated']['bytes']}]
  caps=lane['caps'];assert set(caps)==set(COMMON)| (set(DESIRED) if want else set());rows={};docs={}
  for n,v in caps.items():
   s=v['state'];stem=view+'-'+n
   p=get(v['pixels'],stem+'.rgba');j=get(v['document'],stem+'.json');g=get(v['asset'],stem+'.glb') if v['asset'] else None
   pw,ph=v['pixels']['w'],v['pixels']['h'];assert [pw,ph]==s['physical'] and v['pixels']['serial']==s['serial'] and type(s['serial']) is int and s['serial']>0 and s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu' and not s['playing'] and not s['busy']
   pixels(p,pw,ph,g is not None or s['scene']!=10);check_header_export(n,s,g)
   docs[n]=strict(j);rows[n]=(p,j,g);assert s['nativeRead'] is want and s['nativeApply'] is want and s['controls']['group'] is want
   if not want:status(s,False)
   assert all(type(x) is dict and set(x)=={'code','path','message'} for x in v['omissions'])
  def s(n):return caps[n]['state']
  def raw(a,b,p=True):raw_equal(rows[a],rows[b],p)
  def same_document(a,b):assert rows[a][1:]==rows[b][1:]
  def check(n,local,renamed,selected,ids=fid,legacy=False):
   doc_shape(docs[n],local,renamed,legacy=legacy);tree_check(s(n)['tree'],ids,local,renamed,selected,legacy=legacy)
   assert [x['id'] for x in s(n)['hierarchy']]==[x['id'] for x in s(n)['tree']] and sum(x['tabIndex']==0 for x in s(n)['hierarchy'])==1
   if selected is not None:assert s(n)['name']==s(n)['picked']==names(renamed)[selected]
   else:assert not s(n)['name']
   if rows[n][2] is not None:glb_semantic(rows[n][2],local,renamed)
   else:assert not any(effective(local)[2:])
   if not legacy:exact(docs[n],doc_expected(docs['fresh-before'],local,renamed))
  def same_history(a,b):assert (s(a)['undo'],s(a)['redo'])==(s(b)['undo'],s(b)['redo'])
  assert not s('builtin')['name'] and not s('builtin')['staticExport'] and not s('animated')['staticExport'] and len(s('animated')['clips'])==1
  same_document('builtin','builtin-selected');same_document('animated','animated-selected')
  for n,sl,ren,sel,ii,le in [
   ('local-unselected',ALL,False,None,ids,False),('legacy-before',ALL,False,1,ids,False),('legacy-hidden',[True,False,False,True],False,None,ids,True),
   ('legacy-peer',[True,False,False,True],False,3,ids,True),('legacy-renamed',[True,False,False,True],True,3,ids,True),('legacy-undo-name',[True,False,False,True],False,3,ids,True),
   ('legacy-undo-hide',ALL,False,3,ids,False),('legacy-restored',ALL,False,1,ids,False),('fresh-unselected',ALL,False,None,fid,False),('fresh-before',ALL,False,1,fid,False)]:check(n,sl,ren,sel,ii,le)
  same_document('legacy-hidden','legacy-peer');assert rows['legacy-peer'][0]==rows['legacy-renamed'][0]
  x=copy.deepcopy(docs['legacy-peer']);x['nodes'][3]['name']=RENAMED;exact(x,docs['legacy-renamed']);rename_glb(rows['legacy-peer'][2],rows['legacy-renamed'][2],RENAMED)
  raw('legacy-peer','legacy-undo-name');same_document('legacy-before','legacy-undo-hide');raw('legacy-before','legacy-restored');raw('legacy-before','fresh-before')
  assert (s('legacy-undo-hide')['undo'],s('legacy-undo-hide')['redo'])==(False,True) and (s('fresh-before')['undo'],s('fresh-before')['redo'])==(False,False)
  for n in COMMON[4:]+(DESIRED[2:] if want else []):stable(s('fresh-before'),s(n),False)
  act=lane['actions'];trusted(act['legacyRename'],'apply-node-name',view)
  assert all(act[k]['activation']==('keyboard' if view=='desktop' else 'touch') for k in ('legacyHide','legacyUndoName','legacyUndoHide'))
  if want:
   root,branch,child,peer=fid
   for n in ('builtin','builtin-selected','animated','animated-selected','local-unselected','legacy-hidden','fresh-unselected'):status(s(n),True)
   status(s('legacy-before'),True,vis(ids[1],True,True));status(s('fresh-before'),True,vis(branch,True,True))
   browserflags={n:FLAGS[n] for n in ('hidden','hidden-peer','renamed','shown','undo-show','undo-name','undo-hide','redo-hide','redo-name','redo-show','root-before','all-hidden','root-restored','nested-parent-hidden','nested-child-hidden','nested-parent-shown')}
   browserflags.update({'nested-restored':(ALL,True,2,9,0),'visible-child':(ALL,True,2,9,0),'gizmo-ready':(ALL,True,2,9,0),'gizmo-held':(ALL,True,2,9,0),'active-drag-deny':(ALL,True,2,9,0),'gizmo-release':(ALL,True,2,9,0),'gizmo-hidden':(ALL,True,2,9,0),'hidden-gizmo-parent':(HIDE,True,1,10,0),'hidden-gizmo-child':(HIDE,True,2,10,0),'hidden-gizmo-after':(HIDE,True,2,10,0),'all-hidden-denial':(ROOT_HIDE,True,0,4,0)})
   for n,(local,ren,sel,u,r) in browserflags.items():
    check(n,local,ren,sel);assert (s(n)['undo'],s(n)['redo'])==(u>0,r>0)
    if n not in ('gizmo-held','active-drag-deny'):status(s(n),True,vis(fid[sel],local[sel],effective(local)[sel]))
   assert rows['hidden'][0]!=rows['fresh-before'][0] and rows['shown'][0]==rows['fresh-before'][0]
   x=copy.deepcopy(docs['hidden-peer']);x['nodes'][3]['name']=RENAMED;exact(x,docs['renamed']);rename_glb(rows['hidden-peer'][2],rows['renamed'][2],RENAMED);assert rows['hidden-peer'][0]==rows['renamed'][0]
   same_document('renamed','undo-show')
   for x,y in [('hidden','undo-name'),('fresh-before','undo-hide'),('hidden','redo-hide'),('undo-show','redo-name'),('shown','redo-show'),('root-before','root-restored'),('all-hidden','all-hidden-denial'),('nested-restored','visible-child'),('visible-child','gizmo-hidden'),('nested-parent-hidden','hidden-gizmo-child'),('hidden-gizmo-child','hidden-gizmo-after')]:raw(x,y)
   assert rows['all-hidden'][2] is None and rows['all-hidden'][0]!=rows['root-before'][0] and s('all-hidden')['exportDisabled']=='true' and s('all-hidden')['serial']==s('all-hidden-denial')['serial'] and act['allHiddenExportDenied']=={'nativeDenied':True,'noDownload':True}
   assert rows['nested-parent-hidden'][0]==rows['nested-child-hidden'][0] and rows['nested-parent-hidden'][2]==rows['nested-child-hidden'][2]
   same_document('shown','nested-restored');same_document('visible-child','gizmo-ready');same_document('visible-child','gizmo-release');assert rows['visible-child'][0]!=rows['gizmo-ready'][0]
   assert s('gizmo-held')['drag'] is True and s('active-drag-deny')['drag'] is True and s('gizmo-release')['drag'] is False and s('hidden-gizmo-child')['drag'] is False and s('hidden-gizmo-after')['drag'] is False
   for k in ('actualVisibleDrag','actualHiddenGizmoMiss'):
    v=act[k];pt=v['pt'];assert pt['hit']=='CANVAS' and all(isfinite(x) and abs(x)<1 for x in pt['ndc']) and 0<=pt['x']<pt['size'][0] and 0<=pt['y']<pt['size'][1]
    assert v['down']['type']=='pointerdown' and v['up']['type']=='pointerup' and v['down']['id']==v['up']['id'] and v['down']['trusted'] is True and v['up']['trusted'] is True and v['down']['target']=='CANVAS' and v['down']['pointerType']==('touch' if view=='mobile' else 'mouse')
   assert act['actualVisibleDrag']['cap'] is True
   for k in ('hide','show','hideRoot','showRoot','nestedParentHide','nestedChildHide','nestedParentShow','nestedChildShow','hiddenGizmoParentHide'):trusted(act[k],'toggle-local-visibility',view)
   trusted(act['rename'],'apply-node-name',view)
   for k in ('undoShow','undoName','undoHide','redoHide','redoName','redoShow'):assert act[k]['activation']==('keyboard' if view=='desktop' else 'touch')
   ds=lane['denials'];expected=[
    ('builtin-deny',act['builtinSelect']['id'],True,False,'semantic','builtin-selected'),('animated-deny',act['animSelect']['id'],True,False,'semantic','animated-selected'),('no-selection-deny',ids[1],True,False,'semantic','local-unselected'),
    ('wrong-id',peer,False,True,'semantic','hidden'),('stale-id',ids[1],False,True,'semantic','hidden'),('wrong-expected',branch,True,True,'semantic','hidden'),('no-op',branch,False,False,'semantic','hidden'),
    ('negative-id',branch,False,True,'negative','hidden'),('fractional-id',branch,False,True,'fractional','hidden'),('oversize-id',branch,False,True,'oversize','hidden'),('nan-id',branch,False,True,'nan','hidden'),('infinite-id',branch,False,True,'infinite','hidden'),('active-drag-deny',child,True,False,'semantic','gizmo-held')]
   assert len(ds)==13
   for v,(n,id,ex,nx,kind,base) in zip(ds,expected,strict=True):
    assert (v['label'],v['id'],v['expected'],v['next'],v['kind'],v['base'])==(n,id,ex,nx,kind,view+'-'+base+'.rgba')
    if kind=='semantic':assert v['result']=={'returned':False,'error':None}
    else:assert v['result']['returned'] is None and re.search(r'non-negative safe integer',v['result']['error'],re.I)
    raw(base,n);stable(s(base),s(n));assert s(base)['serial']==s(n)['serial'];exact(s(base)['tree'],s(n)['tree']);exact(s(base)['visibility'],s(n)['visibility']);exact(s(base)['gizmo'],s(n)['gizmo'])
  else:assert lane['denials']==[]
  expected_dl=['legacy-before']+(['shown'] if want else [])
  assert lane['downloadCount']==2*len(expected_dl) and len(lane['downloads'])==2*len(expected_dl)
  for v,(base,ext,k) in zip(lane['downloads'],[(b,e,i) for b in expected_dl for e,i in [('json',1),('glb',2)]],strict=True):
   assert v['filename']=='Tria-Studio-local-asset.'+ext and v['activation']==('keyboard' if view=='desktop' else 'touch')
   assert get(v,view+'-'+base+'-download.'+ext)==rows[base][k] and v['before']['serial']==v['after']['serial']
  expected_count=155 if want else 40;assert len(seen)-start==expected_count
  views.append({'view':view,'actualTarget':want,'retainedLegacyTombstoneRenameUndo':True,'rawFiles':expected_count,'nativeIdsStable':want,'allHiddenRestore':want,'inheritedOwnVisibility':want,'actualTypedDenials':13 if want else 0,'trustedPointerGuard':want,'laterNamePreserved':want,'downloads':lane['downloadCount']})
 assert len(d['lanes'])==len(d['noJs'])==2
 for x,(view,w,h) in zip(d['noJs'],VIEWS,strict=True):assert x=={'view':view,'w':w,'h':h,'skipHidden':True,'findHidden':True,'visibilityHidden':True,'visibilityCount':int(want),'gizmoHidden':True}
 assert len(seen)==(310 if want else 80) and {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file() and not p.is_symlink() for p in a.evidence.iterdir())
 return {'classification':'observed_non_destructive_reversible_local_visibility' if want else 'observed_tombstone_only_without_selected_local_visibility','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':len(seen),'noJs':2,'headerExportContract':HEADER_CONTRACT,'currentGuard':pair(Path(__file__).read_bytes())}
def self_test():
 for b in [b'',b'glTF'+b'\0'*16]:
  try:glb_chunks(b)
  except (AssertionError,struct.error):pass
  else:raise AssertionError('malformed GLB accepted')
 try:ids_ok([1,1,2,3])
 except AssertionError:pass
 else:raise AssertionError('duplicate ID accepted')
 try:pixels(b'\0'*8,1,1)
 except AssertionError:pass
 else:raise AssertionError('malformed raw accepted')
 assert effective([True,False,True,True])==[True,False,False,True] and effective([False,True,True,True])==[False]*4
 assert len(COMMON)==14 and len(DESIRED)==39 and len(NATIVE_ROWS)==18 and len(set(COMMON+DESIRED))==53
 # Retained raw/native parity and exact two-row captured-header distinction.
 check_header_export('gizmo-ready',dict(drag=False,staticExport=True,exportDisabled='false'),b'wire')
 check_header_export('all-hidden',dict(drag=False,staticExport=False,exportDisabled='true'),None)
 for row in HELD_EXPORT_ROWS:check_header_export(row,dict(drag=True,staticExport=True,exportDisabled='true'),b'wire')
 for row,state,wire in [('gizmo-held',dict(drag=True,staticExport=True,exportDisabled='false'),b'wire'),('active-drag-deny',dict(drag=False,staticExport=True,exportDisabled='true'),b'wire'),('gizmo-release',dict(drag=True,staticExport=True,exportDisabled='true'),b'wire'),('gizmo-held',dict(drag=True,staticExport=False,exportDisabled='true'),None),('gizmo-held',dict(drag=True,staticExport=True,exportDisabled='true'),None),('gizmo-release',dict(drag=False,staticExport=True,exportDisabled='true'),b'wire')]:
  try:check_header_export(row,state,wire)
  except AssertionError:pass
  else:raise AssertionError('incorrect captured header/native parity accepted')
 print('R87 parser-only: malformed buffers, GLBs, duplicate IDs and inheritance denied; exact inventory; no actual runtime claim.')
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=['old','desired'])
 for name in ['raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence']:p.add_argument('--'+name,type=Path)
 for name in ['expected-origin-sha','expected-oracle-sha','expected-native-origin-sha']:p.add_argument('--'+name)
 a=p.parse_args()
 if a.self_test:self_test();return
 assert a.expect and all(getattr(a,n.replace('-','_')) is not None for n in ['raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence','expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'])
 print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
if __name__=='__main__':main()
