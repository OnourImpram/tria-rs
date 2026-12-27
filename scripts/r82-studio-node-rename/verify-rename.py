"""Strict R82 test-only selected node name, native reference and existing controls."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite,isclose,sin,cos,tan,radians,hypot,sqrt
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual Studio exact selected visible static local GLB node name edit and native undo/redo; name-only exports and retained complete paused CPU pixels'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r82_node_rename_tests.rs','scripts/r82-studio-node-rename/rename-browser.cjs','scripts/r82-studio-node-rename/verify-rename.py')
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
 assert o['schema']=='tria-r82-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'



ROOT='R82Root';SAME='R82Duplicate';RENAMED='  Gövde "R82" <mesh> \\ 🧿  ';LIMIT='é'*128
ASSET='r82-node-rename.glb';ANIMATED='r82-animated.glb';GROUP='node-name-controls';STATUS='node-name-status';INPUT='node-name';APPLY='apply-node-name'
NATIVE_ROWS=['left','right','before','reference-renamed','reference-undo','reference-redo','fresh']
COMMON_ROWS=['builtin','builtin-selected','animated','animated-selected','local','left','right','selected','fresh','fresh-selected','hidden','restored']
EDIT_ROWS=['draft-blank','blank-ui-denied','draft-keys','draft-rename','renamed','undone','redone','restore-name','same-ui-denied','draft-limit','limit-renamed','limit-undo']
DENIALS=['builtin-denied','animated-denied','no-target-denied','wrong-id','unknown-id','negative-id','fractional-id','nan-id','same-name','empty-name','blank-name','control-name','c1-name','over-limit','drag-denied','prior-id-denied','hidden-denied']
ORACLE={'schema':'tria-r82-native-rename-reference-v1','viewport':[128,96],'nativeReferenceOnly':True,'duplicateNamesDistinctIds':True,'oneExistingHistoryCommand':True,'completeUndoRedoExact':True,'nameOnly':True,'animatedStaticExportDenied':True,'rows':NATIVE_ROWS}
def exact(a,b):assert json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':'))
def idval(a,zero=False):
 assert type(a) is int and (0 if zero else 1)<=a<2**53;return a
def number(x):assert type(x) in (int,float) and isfinite(x);return x
def glb_chunks(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON' and n%4==0 and 20+n+8<=len(b)
 j=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0' and z%4==0 and 28+n+z==len(b)
 assert j['asset']['version']=='2.0' and not j.get('skins') and not j.get('images')
 return j,b[28+n:]
def authored_glb(b,animated=False):
 j,data=glb_chunks(b);literal=struct.pack('<18f3H',-.5,-.5,0,.5,-.5,0,0,.5,0,*([0,0,1]*3),0,1,2)+b'\0\0'
 if animated:literal+=struct.pack('<8f',0,1,-.75,0,0,-.5,0,0)
 assert data==literal
 assert j['scene']==0 and j['scenes']==[{'nodes':[0]}]
 assert j['nodes']==[{'name':ROOT,'children':[1,2]},{'name':SAME,'mesh':0,'translation':[-.75,0,0]},{'name':SAME,'mesh':1,'translation':[.75,0,0]}]
 assert j['buffers']==[{'byteLength':112 if animated else 78}]
 if animated:
  assert j['animations']==[{'name':'R82Move','samplers':[{'input':3,'output':4,'interpolation':'LINEAR'}],'channels':[{'sampler':0,'target':{'node':1,'path':'translation'}}]}]
  assert j['bufferViews'][3:]==[{'buffer':0,'byteOffset':80,'byteLength':8},{'buffer':0,'byteOffset':88,'byteLength':24}]
  assert j['accessors'][3:]==[{'bufferView':3,'componentType':5126,'count':2,'type':'SCALAR','min':[0],'max':[1]},{'bufferView':4,'componentType':5126,'count':2,'type':'VEC3'}]
 else:assert not j.get('animations')
 meshes(j,data,SAME,False)
def meshes(j,data,left,hidden,exported=False):
 authored_count=2 if hidden else 3;ns=j['nodes'];assert len(ns)==authored_count+int(exported)
 if exported:
  # Current admitted source and actual R81 native/browser artist snapshots
  # show precisely one appended standalone sun. Keep this checked, not erased
  # from the full object comparison (including its actual pose and intensity).
  sun=ns[-1];assert set(sun)=={'name','rotation','extensions'} and sun['name']=='sun'
  assert sun['extensions']=={'KHR_lights_punctual':{'light':0}}
  v=sun['rotation'];assert len(v)==4 and isclose(sum(number(x)**2 for x in v),1.,rel_tol=2e-6,abs_tol=2e-6)
  assert j['extensions']=={'KHR_lights_punctual':{'lights':[{'color':[1.,.95689654,.9051724],'intensity':5.8,'type':'directional'}]}}
  assert 'KHR_lights_punctual' in j['extensionsUsed'] and j['scene']==0 and j['scenes']==[{'nodes':[0,authored_count]}]
  ns=ns[:authored_count]
 else:
  assert not j.get('extensions') and 'KHR_lights_punctual' not in j['extensionsUsed'] and j['scene']==0 and j['scenes']==[{'nodes':[0]}]
 assert [n['name'] for n in ns]==([ROOT,SAME] if hidden else [ROOT,left,SAME])
 assert ns[0].get('children')==([1] if hidden else [1,2]) and 'mesh' not in ns[0]
 assert ns[0].get('translation',[0,0,0])==[0,0,0]
 def decode(idx,width,types):
  ac=j['accessors'][idx];assert ac['componentType'] in types and ac['type']=={1:'SCALAR',3:'VEC3'}[width] and ac['count']==3 and not ac.get('sparse') and not ac.get('normalized')
  bv=j['bufferViews'][ac['bufferView']];assert bv['buffer']==0
  fmt={5126:'f',5121:'B',5123:'H',5125:'I'}[ac['componentType']];elem=struct.calcsize('<'+fmt*width);stride=bv.get('byteStride',elem);off=bv.get('byteOffset',0)+ac.get('byteOffset',0)
  assert stride>=elem and 0<=off and off+2*stride+elem<=len(data) and off+2*stride+elem<=bv.get('byteOffset',0)+bv['byteLength']
  return [struct.unpack_from('<'+fmt*width,data,off+i*stride) for i in range(3)]
 for n,x,c in zip(ns[1:],[.75] if hidden else [-.75,.75],[[0,0,1,1]] if hidden else [[1,0,0,1],[0,0,1,1]],strict=True):
  assert n.get('translation',[0,0,0])==[x,0,0] and n.get('scale',[1,1,1])==[1,1,1] and n.get('rotation',[0,0,0,1])==[0,0,0,1]
  assert not n.get('skin') and not n.get('weights')
  mesh=j['meshes'][n['mesh']];assert len(mesh['primitives'])==1 and not mesh.get('weights')
  prim=mesh['primitives'][0];assert prim.get('mode',4)==4 and not prim.get('targets')
  assert decode(prim['attributes']['POSITION'],3,{5126})==[(-.5,-.5,0.),(.5,-.5,0.),(0,.5,0.)]
  assert decode(prim['attributes']['NORMAL'],3,{5126})==[(0,0,1)]*3 and decode(prim['indices'],1,{5121,5123,5125})==[(0,),(1,),(2,)]
  mat=j['materials'][prim['material']];assert mat.get('extensions',{}).get('KHR_materials_unlit')=={} and mat['pbrMetallicRoughness']['baseColorFactor']==c
def glb(b,left=SAME,hidden=False):
 j,data=glb_chunks(b);assert not j.get('animations');meshes(j,data,left,hidden,True);return j,data
def doc(raw,left=SAME,hidden=False,local=True):
 d=strict(raw);assert d['version']=='1.0.0'
 c=d['camera'];assert set(c)=={'eye','target','up','fov_y','aspect','near','far'}
 for k in ('eye','target','up'):assert isinstance(c[k],list) and len(c[k])==3;[number(x) for x in c[k]]
 assert 0<number(c['near'])<number(c['far']) and number(c['aspect'])>0 and number(c['fov_y'])>0
 if not local:return d
 ns=d['nodes'];assert len(ns)==3 and [n['name'] for n in ns]==[ROOT,left,SAME]
 for i,n in enumerate(ns):
  assert n.get('parent')==(None if i==0 else 0) and n['translation']==[[0,0,0],[-.75,0,0],[.75,0,0]][i]
  assert n['scale']==[1,1,1] and n['rotation']==[0,0,0,1] and n['visible'] is (not(hidden and i==1))
  if i==0 or hidden and i==1:assert all(n.get(x) is None for x in ('material','mesh','primitive'))
  else:assert type(n['material']) is int and (type(n.get('mesh')) is int or isinstance(n.get('primitive'),str))
 return d
def renamed(a,b,name):
 # Independent complete canonical object comparison; no field wildcard.
 assert a[0]==b[0] and a[1]!=b[1] and a[2]!=b[2]
 d,e=doc(a[1]),doc(b[1],name);e['nodes'][1]['name']=SAME;exact(d,e)
 d,bin1=glb(a[2]);e,bin2=glb(b[2],name);assert bin1==bin2;e['nodes'][1]['name']=SAME;exact(d,e)
def native(a,d):
 r=a.oracle;raw=(r/'oracle.json').read_bytes();assert H(raw)==a.expected_oracle_sha and pair(raw)==d['oracle'];o=strict(raw)
 ids=[idval(x) for x in o['ids']+o['freshIds']];assert len(ids)==6 and ids==sorted(set(ids))
 assert {k:v for k,v in o.items() if k not in ('ids','freshIds')}==ORACLE
 no=a.native_origin.read_bytes();assert H(no)==a.expected_native_origin_sha;origin=strict(no)
 assert origin['schema']=='tria-r82-native-rename-origin-v1' and origin['mode']=='fresh_for_observation' and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and origin['nativeExit']==0 and origin['oracle']==pair(raw)
 assert origin['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 names={'oracle.json',ASSET,ANIMATED}|{f'{n}.{x}' for n in NATIVE_ROWS for x in ('rgba','json','glb')}
 assert len(names)==24 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
 rows={n:(r/n).read_bytes() for n in names};assert origin['files']=={k:pair(v) for k,v in rows.items()}
 for n,k,animated in ((ASSET,'nativeAsset',False),(ANIMATED,'nativeAnimated',True)):
  assert pair(rows[n])==d[k];authored_glb(rows[n],animated)
 snapshots={}
 for n in NATIVE_ROWS:
  p,j,g=[rows[n+'.'+x] for x in ('rgba','json','glb')];healthy_pixels(p,128,96)
  left=RENAMED if n in ('reference-renamed','reference-redo') else SAME;doc(j,left);glb(g,left);snapshots[n]=(p,j,g)
 assert snapshots['left'][1:]==snapshots['right'][1:] and snapshots['left']==snapshots['before']==snapshots['reference-undo']==snapshots['fresh']
 assert snapshots['reference-renamed']==snapshots['reference-redo'];renamed(snapshots['before'],snapshots['reference-renamed'],RENAMED)
 return {'files':24,'completeCpuRgba':7,'nativeReferenceOnly':True,'nameOnly':True,'duplicateNamesDistinctIds':True,'oneExistingHistoryCommand':True,'completeUndoRedoExact':True,'freshNodeIds':ids}
def state(s,scene):
 assert s['scene']==scene and s['t']==0 and s['playing'] is s['busy'] is False and s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu'
 address=s['address'];assert address['path']=='/tria-rs/studio/' and address['search']=='?scene=gltf-pbr-gallery&keep=opaque%20value' and address['hash']=='#cpu' and address['navigation']==1 and number(address['timeOrigin'])>0 and type(address['history']) is int and address['history']>0
 assert type(s['serial']) is int and s['serial']>0 and all(type(x) is int and x>0 for x in s['physical'])
 assert all(type(s[k]) is bool for k in ('undo','redo','staticExport'))
 assert s['gizmo']['mode']=='Translate' and s['gizmo']['requestedSpace']==s['gizmo']['effectiveSpace']=='World' and s['gizmo']['visible'] is False and s['gizmo']['hasTarget'] is bool(s['nativeName'])
 assert float(s['settings']['scrub'])==0
 for k in ('yaw','pitch','zoom'):number(s[k])
def target(s,want,node=None,name=None,draft=None):
 q=s['controls'];assert s['nativeMethods']==[want]*2
 if not want:
  assert q['group'] is False and s['native'] is q['input'] is q['apply'] is None;return
 assert q['group'] is True and q['role']=='group' and q['label']=='Rename selected node' and q['hidden'] is False and q['status']['role']=='status' and q['status']['text']
 b=q['apply'];i=q['input']
 assert b['count']==1 and b['tag']=='BUTTON' and b['type']=='button' and b['text']=='Apply name' and b['disabled'] is False and STATUS in b['describedBy'].split()
 assert i['count']==1 and i['tag']=='INPUT' and i['type']=='text' and STATUS in i['describedBy'].split() and q['inputLabels']==['Node name']
 if node is not None:idval(node)
 assert s['native']==(None if node is None else {'nodeId':str(node),'name':name})
 assert i['disabled'] is (node is None) and b['ariaDisabled']==str(node is None).lower()
 if draft is None:draft=name if name is not None else ''
 assert i['value']==draft
def identity(s,left=SAME,hidden=False):
 ns=s['tree'];names=[ROOT,SAME] if hidden else [ROOT,left,SAME]
 assert [n['name'] for n in ns]==names and [n['depth'] for n in ns]==([0,1] if hidden else [0,1,1]) and all(n['visible'] is True for n in ns)
 ids=[idval(n['id']) for n in ns];assert ids==sorted(set(ids)) and ids==[n['id'] for n in s['hierarchy']]
 assert sum(n['tabIndex']==0 for n in s['hierarchy'])==1
 for n,h in zip(ns,s['hierarchy'],strict=True):assert h['selected']==str(n['selected']).lower() and h['label']==n['name'] and h['children']==['SPAN','SPAN'] and h['labelChildren']==0
 return {'root':ids[0],'left':None if hidden else ids[1],'right':ids[-1]}
def focus_target(a,id):
 assert a['id']==id and a['focusVisible'] is a['documentHasFocus'] is True
 r=a['rect'];w,h=a['viewport'];assert r['w']>=44 and r['h']>=44 and r['x']>=-1 and r['y']>=-1 and r['x']+r['w']<=w+1 and r['y']+r['h']<=h+1 and a['scrollWidth']<=w+1
def choose(meta,row,node,name,view):
 s=row[0];assert meta['id']==node and meta['activation']==('touch' if view=='mobile' else 'keyboard')
 assert s['nativeName']==s['picked']==name and [x['id'] for x in s['tree'] if x['selected']]==[node] and next(n for n in s['hierarchy'] if n['id']==node)['tabIndex']==0
 assert s['scope'].startswith('Selected node: '+name+'. ')
 if view=='desktop':assert meta['focus']['nodeId']==node and meta['focus']['focusVisible'] is meta['focus']['documentHasFocus'] is True
def stable(a,b,selection=True,history=True,name=True):
 for k in ('scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','settings','clips'):exact(a[k],b[k])
 if history:
  for k in ('undo','redo'):exact(a[k],b[k])
 if selection:
  exact(a['gizmo'],b['gizmo']);exact([[n[k] for k in ('id','depth','visible','selected')] for n in a['tree']],[[n[k] for k in ('id','depth','visible','selected')] for n in b['tree']])
  if name:
   for k in ('tree','nativeName','picked','scope','native','hierarchy'):exact(a[k],b[k])
def rawfile(a,ref,name,seen):
 assert ref['file']==name and PurePosixPath(name).name==name and name not in seen;seen.add(name)
 p=a.evidence/name;assert p.is_file() and not p.is_symlink();b=p.read_bytes();assert pair(b)=={k:ref[k] for k in ('bytes','sha256')};return b
def capture(a,row,prefix,name,seen):
 s=row['state'];scene=0 if name.startswith('builtin') else 10;state(s,scene)
 f=row['pixels'];n=prefix+'-'+name;p=rawfile(a,f,n+'.rgba',seen);assert [f['w'],f['h']]==s['physical'] and f['serial']==s['serial'];healthy_pixels(p,f['w'],f['h'])
 raw=rawfile(a,row['document'],n+'.json',seen)
 if scene==0 or name.startswith('animated'):
  assert s['staticExport'] is False and row['asset'] is None;doc(raw,local=False);asset=None
  if name.startswith('animated'):assert s['clips']==[{'index':0,'name':'R82Move','duration':1}]
 else:
  assert s['staticExport'] is True and s['clips']==[];asset=rawfile(a,row['asset'],n+'.glb',seen)
  left=RENAMED if name in ('renamed','redone') else LIMIT if name=='limit-renamed' else SAME;hidden=name in ('hidden','hidden-denied')
  doc(raw,left,hidden);glb(asset,left,hidden)
 return s,p,raw,asset
def equal(a,b,pixels=True):assert a[1:]==b[1:] if pixels else a[2:]==b[2:]
def no_change(a,b):stable(a[0],b[0]);assert a[0]['serial']==b[0]['serial'];equal(a,b)
def action(q,view):
 assert q['activation']==('touch' if view=='mobile' else 'keyboard') and q['event']['id']==APPLY and q['event']['trusted'] is True and (q['event']['detail']==0)==(view=='desktop')
 assert number(q['rect']['width'])>=44 and number(q['rect']['height'])>=44
 if view=='desktop':focus_target(q['focus'],APPLY)
def draft_action(q,view):
 assert number(q['rect']['width'])>=44 and number(q['rect']['height'])>=44 and q['focus']['id']==INPUT
 if view=='desktop':focus_target(q['focus'],INPUT)
def history_action(q,id,view):
 assert q['id']==id and q['activation']==('touch' if view=='mobile' else 'keyboard')
 if view=='desktop':assert q['focus']['id']==id and q['focus']['focusVisible'] is True
def verify(a,d):
 assert d['schema']=='tria-r82-studio-node-rename-v1' and d['scope']==SCOPE and d['signals']=={'errors':[],'external':[],'http':[]} and d['playwright']=='1.62.1' and re.fullmatch(r'\d+(?:\.\d+){3}',d['browser'])
 want=a.expect=='desired';assert d['targetPassed'] is want and a.runner_exit.read_text().strip()==('0' if want else '1')
 built=provenance(a,d);nr=native(a,d);seen=set();views=[]
 for l,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert (l['view'],l['w'],l['h'],l['want'],l['downloadCount'])==(view,w,h,want,4 if want else 2)
  names=set(COMMON_ROWS+(EDIT_ROWS+DENIALS if want else []));assert set(l['caps'])==names
  rows={n:capture(a,l['caps'][n],view,n,seen) for n in names}
  builtin,bs,anim,asel,local,left,right,selected,fresh,fs,hidden,restored=[rows[n] for n in COMMON_ROWS]
  bsel=l['builtinSelection'];index=bsel['index'];assert type(index) is int and 0<=index<len(builtin[0]['tree'])
  bnode=builtin[0]['tree'][index];assert bnode['visible'] is True and bnode['name'] and idval(bnode['id'],True)==bsel['nodeId'] and bnode['name']==bsel['name']
  assert index==next(i for i,n in enumerate(builtin[0]['tree']) if n['visible'] and n['name'])
  choose({**bsel,'id':bnode['id']},bs,bnode['id'],bnode['name'],view);equal(builtin,bs,False)
  ani=identity(anim[0]);assert l['animSelection']['index']==1;choose(l['animSelection'],asel,ani['left'],SAME,view);equal(anim,asel,False)
  first=identity(local[0]);second=identity(fresh[0]);assert ani['right']<first['root'] and first['right']<second['root'] and l['first']==first and l['second']==second
  for k,row,id,name,ix in (('leftPick',left,first['left'],SAME,1),('rightPick',right,first['right'],SAME,2),('pick',selected,first['left'],SAME,1),('freshPick',fs,second['left'],SAME,1)):
   assert l[k]['index']==ix;choose(l[k],row,id,name,view)
  for k,name,r in (('animatedFile',ANIMATED,'nativeAnimated'),('file',ASSET,'nativeAsset'),('refile',ASSET,'nativeAsset')):assert l[k]==[{'name':name,'bytes':d[r]['bytes']}]
  assert l['skip']['id']=='studio-skip-viewport' and l['skip']['focusVisible'] is True
  for row in (builtin,bs,anim,asel,local,fresh,hidden,restored):target(row[0],want)
  for row,id in ((left,first['left']),(right,first['right']),(selected,first['left']),(fs,second['left'])):target(row[0],want,id,SAME)
  equal(local,left,False);equal(left,right,False);equal(left,selected);equal(local,fresh);equal(selected,fs);equal(fresh,restored)
  assert identity(hidden[0],hidden=True)=={'root':second['root'],'left':None,'right':second['right']} and identity(restored[0])==second
  assert hidden[1]!=fresh[1] and hidden[3]!=fresh[3]
  for row in (local,left,right,selected,fresh,fs):assert row[0]['undo'] is row[0]['redo'] is False
  assert [hidden[0]['undo'],hidden[0]['redo'],restored[0]['undo'],restored[0]['redo']]==[True,False,False,True]
  history_action(l['hide'],'hide-selected',view);history_action(l['undoHide'],'undo-edit',view)
  labels=['before','renamed'] if want else ['before']
  assert len(l['downloads'])==2*len(labels)
  for i,label in enumerate(labels):
   row=selected if label=='before' else rows['renamed']
   for k,(ext,id) in enumerate((('json','export-json'),('glb','export-glb'))):
    q=l['downloads'][2*i+k];assert q['id']==id and q['activation']==('touch' if view=='mobile' else 'keyboard') and q['filename']=='Tria-Studio-local-asset.'+ext
    b=rawfile(a,q,view+'-'+label+'-download.'+ext,seen);assert b==row[2+k];stable(q['before'],q['after']);assert q['before']['serial']==q['after']['serial']
  if want:
   q=l['desired'];assert set(q)=={'blankDraft','blankApply','keys','draft','apply','undo','redo','restore','sameApply','limitDraft','limitApply','limitUndo','reimportDraft'}
   for k in ('blankDraft','draft','limitDraft','reimportDraft'):draft_action(q[k],view)
   for k in ('blankApply','apply','sameApply','limitApply'):action(q[k],view)
   for k,id in (('undo','undo-edit'),('redo','redo-edit'),('restore','undo-edit'),('limitUndo','undo-edit')):history_action(q[k],id,view)
   keys=q['keys'];assert all(x['trusted'] is True for x in keys) and [x['key'] for x in keys if x['key']!='Control']==['ArrowLeft','Delete','z','z'] and any(x['key']=='z' and x['ctrl'] is True for x in keys)
   for n in ('draft-blank','blank-ui-denied','draft-keys','draft-rename'):no_change(selected,rows[n])
   target(rows['draft-blank'][0],True,first['left'],SAME,'');target(rows['draft-rename'][0],True,first['left'],SAME,RENAMED)
   assert re.search('name|enter|blank',rows['blank-ui-denied'][0]['controls']['status']['text'],re.I)
   rn,un,re_,restore,same,ld,lr,lu=[rows[n] for n in ('renamed','undone','redone','restore-name','same-ui-denied','draft-limit','limit-renamed','limit-undo')]
   for row,name,history in ((rn,RENAMED,[True,False]),(un,SAME,[False,True]),(re_,RENAMED,[True,False]),(restore,SAME,[False,True]),(lr,LIMIT,[True,False]),(lu,SAME,[False,True])):
    target(row[0],True,first['left'],name);assert identity(row[0],name)==first and [row[0]['undo'],row[0]['redo']]==history
    assert row[0]['nativeName']==row[0]['picked']==name and row[0]['scope'].startswith('Selected node: '+name+'. ')
    assert [n['id'] for n in row[0]['tree'] if n['selected']]==[first['left']]
    stable(selected[0],row[0],history=False,name=False)
   renamed(selected[1:],rn[1:],RENAMED);renamed(selected[1:],lr[1:],LIMIT);equal(rn,re_);equal(selected,un);equal(selected,restore);equal(selected,lu)
   no_change(restore,same);no_change(restore,ld);target(ld[0],True,first['left'],SAME,LIMIT)
   assert [x['name'] for x in l['denials']]==DENIALS
   controls=[(bs,bnode['id'],'valid',RENAMED),(asel,ani['left'],'valid',RENAMED),(local,first['left'],'valid',RENAMED),
    (restore,first['right'],'valid',RENAMED),(restore,2**53-1,'valid',RENAMED),(restore,-1,'valid',RENAMED),(restore,first['left']+.5,'valid',RENAMED),(restore,None,'nan',RENAMED),
    (restore,first['left'],'same',SAME),(restore,first['left'],'blank',''),(restore,first['left'],'space',' \t '),(restore,first['left'],'control','x\n\0y'),(restore,first['left'],'c1','x\u0085y'),(restore,first['left'],'over',LIMIT+'é'),
    (restore,first['left'],'drag',RENAMED),(fs,first['left'],'valid',RENAMED),(hidden,second['left'],'valid',RENAMED)]
   for q,(before,node,kind,name) in zip(l['denials'],controls,strict=True):
    assert (q['node'],q['kind'],q['text'])==(node,kind,name);v=q['result'];assert v['threw'] is True or v['returned'] is False
    if v['threw']:assert v['returned'] is None and isinstance(v['message'],str)
    else:assert v['threw'] is False and v['returned'] is False
    if kind=='drag':assert v['started'] is v['ended'] is True and len(v['ndc'])==2 and all(abs(number(x))<1 for x in v['ndc'])
    no_change(before,rows[q['name']])
  else:assert l['desired']=={} and l['denials']==[]
  views.append({'view':view,'actualTarget':want,'nativeSelectedId':first['left'],'distinctSiblingId':first['right'],'freshSelectedId':second['left'],'retainedHealthy':True,'completeNameOnlyEdit':want,'nativeUndoRedoExact':want,'actualTypedDenials':len(l['denials']),'rawFiles':121 if want else 34})
 assert len(d['noJs'])==2
 for l,(v,w,h) in zip(d['noJs'],VIEWS,strict=True):
  assert (l['view'],l['w'],l['h'],l['groupCount'],l['inputCount'],l['applyCount'],l['hidden'],l['skipHidden'])==(v,w,h,int(want),int(want),int(want),True,True)
 assert len(seen)==(242 if want else 68) and {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file() and not p.is_symlink() for p in a.evidence.iterdir())
 return {'classification':'observed_selected_local_name_edit' if want else 'observed_missing_selected_local_name_edit','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':len(seen),'noJs':2}
def self_test():
 assert len(LIMIT.encode())==256 and len((LIMIT+'é').encode())==258
 for w,h,b in ((2,2,b'\0'*16),(2,2,b'\0'*12),(0,1,b'')):
  try:healthy_pixels(b,w,h)
  except AssertionError:continue
  raise AssertionError('invalid complete CPU buffer admitted')
 for x in (False,0,-1,2**53,.5):
  try:idval(x)
  except AssertionError:continue
  raise AssertionError('invalid actual process-local identity admitted')
 for b in (b'',b'glTF'+b'\0'*24,struct.pack('<4sII',b'glTF',2,12)):
  try:glb_chunks(b)
  except (AssertionError,struct.error):continue
  raise AssertionError('malformed GLB admitted')
 print('R82 parser-only: malformed raw buffers, IDs and GLBs rejected; UTF-8 cap reference. No runtime claim.')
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
