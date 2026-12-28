"""Strict R85 test-only trusted owner pointer interruption and static-only exact native cancellation controls."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite,isclose,sin,cos,tan,radians,hypot,sqrt
import argparse,base64,copy,gzip,io,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual Studio trusted viewport interruption of selected static local GLB gizmo drag; exact cancellation preserves redo, ordinary release one history, no physics rollback or GPU claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r85_gizmo_cancel_tests.rs','scripts/r85-studio-gizmo-cancel/cancel-browser.cjs','scripts/r85-studio-gizmo-cancel/verify-cancel.py')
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
 with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True))) as f:wasm=f.read(64*1024*1024+1)
 assert len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0' and H(wasm)==b['embedded_wasm_sha256']
 built={**pair(studio),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(files),'inputSha256':b['inputs']['sha256']};assert built==s['built']
 ob=a.origin.read_bytes();assert H(ob)==a.expected_origin_sha and pair(ob)==s['origin'];o=strict(ob)
 assert o['schema']=='tria-r85-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'

PARENT='R85CancelParent';CHILD='R85CancelChild';NAMES=[PARENT,CHILD];ASSET='r85-gizmo-cancel.glb'
BEFORE=[.75,.125,0];AFTER=[.75,.375,0];PARENT_POS=[-.75,0,0]
ROUTES={'desktop':['escape','lostcapture','normal'],'mobile':['cancel','foreign','normal']}
NATIVE_ROWS=['before','history-edited','prior','in-progress','canceled','normal-in-progress','normal-committed','normal-undo','normal-redo']
COMMON_CAPS=['baseline','history-edited','prior','visible','moved','interrupt','terminal','hidden','history-check','history-return']
def exact(a,b):assert json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':'))
def idval(x):assert type(x) is int and 0<x<2**53;return x
def position(v):assert isinstance(v,list) and len(v)==3 and all(type(x) in (int,float) and isfinite(x) for x in v);return v
def glb_chunks(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON' and n%4==0 and 20+n+8<=len(b)
 j=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0' and z%4==0 and 28+n+z==len(b)
 assert j['asset']['version']=='2.0' and not j.get('animations') and not j.get('skins') and not j.get('images')
 return j,b[28+n:]
def authored_glb(b):
 assert pair(b)=={'bytes':1392,'sha256':'826526bea081fbae7cd169a3482e39a9cc4a96c1d93cb72c60d0aede24c42f0b'}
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

def childpos(raw):
 j=strict(raw);c=next(n for n in j['nodes'] if n['name']==CHILD);p=position(c['translation']);doc(raw,p);return p
def glb_delta(before,after):
 aj,ab=glb_chunks(before);bj,bb=glb_chunks(after);assert ab==bb
 a=next(n for n in aj['nodes'] if n['name']==CHILD);b=next(n for n in bj['nodes'] if n['name']==CHILD)
 assert a.get('translation',[0,0,0])!=b.get('translation',[0,0,0])
 b['translation']=copy.deepcopy(a['translation']);exact(aj,bj)
def doc_only(before,after):
 d,e=doc(before,childpos(before)),doc(after,childpos(after))
 original=next(n for n in d['nodes'] if n['name']==CHILD);c=next(n for n in e['nodes'] if n['name']==CHILD)
 assert original['translation']!=c['translation'];c['translation']=copy.deepcopy(original['translation']);exact(d,e)
def delta(a,b):
 doc_only(a[1],b[1]);glb_delta(a[2],b[2])
def displacement(a,b):
 delta(a,b);x,y=childpos(a[1]),childpos(b[1]);assert abs(x[0]-y[0])<=1e-6 and abs(x[2]-y[2])<=1e-6 and abs(x[1]-y[1])>.01
def healthy(raw,w,h):healthy_pixels(raw,w,h)
def tree(s,ids,selected):
 assert len(s)==2 and [x['id'] for x in s]==ids and [x['name'] for x in s]==NAMES and [x['depth'] for x in s]==[0,1]
 assert all(x['visible'] is True for x in s) and [x['id'] for x in s if x['selected'] is True]==([] if selected is None else [selected])
 assert ids[0]<ids[1] and all(idval(x) for x in ids)
def native(a,d):
 r=a.oracle;b=(r/'oracle.json').read_bytes();assert H(b)==a.expected_oracle_sha and pair(b)==d['oracle'];o=strict(b)
 ids=o['ids'];assert len(ids)==2 and ids[0]<ids[1] and all(idval(x) for x in ids)
 assert o=={'schema':'tria-r85-native-gizmo-cancel-reference-v1','viewport':[128,96],'ids':ids,'nativeReferenceOnly':True,'underlyingCpuFramesExcludeOverlay':True,'exactCancelPreservesRedo':True,'normalCommitOneHistory':True,'rows':NATIVE_ROWS}
 ob=a.native_origin.read_bytes();assert H(ob)==a.expected_native_origin_sha;origin=strict(ob)
 assert origin['schema']=='tria-r85-native-gizmo-cancel-origin-v1' and origin['mode']=='fresh_for_observation' and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and origin['nativeExit']==0 and origin['oracle']==pair(b)
 assert origin['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 names={f'{k}.{x}' for k in NATIVE_ROWS for x in ('rgba','json','glb','tree.json')}|{'oracle.json',ASSET}
 assert len(names)==38 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
 data={n:(r/n).read_bytes() for n in names};assert origin['files']=={k:pair(v) for k,v in data.items()}
 authored_glb(data[ASSET]);assert pair(data[ASSET])==d['nativeAsset']
 rows={k:tuple(data[k+'.'+x] for x in ('rgba','json','glb','tree.json')) for k in NATIVE_ROWS}
 for row in rows.values():healthy(row[0],128,96);pos=childpos(row[1]);glb_meshes(row[2],pos);tree(strict(row[3]),ids,ids[1])
 p,ed,m=(rows[n] for n in ('before','history-edited','in-progress'))
 assert childpos(p[1])==BEFORE and childpos(ed[1])==AFTER
 assert p==rows['prior']==rows['canceled']==rows['normal-undo']
 assert m==rows['normal-in-progress']==rows['normal-committed']==rows['normal-redo']
 delta(p,ed);displacement(p,m);assert p[0]!=ed[0] and p[0]!=m[0]
 return {'files':38,'completeCpuRgba':9,'completeNativeTreeJson':9,'nativeReferenceOnly':True,'exactCancelPreservesRedo':True,'normalCommitOneHistory':True,'underlyingCpuFramesExcludeOverlay':True,'ids':ids}
def frame_state(s,ids,selected,visible):
 assert s['scene']==10 and s['staticExport'] is True and not s['playing'] and not s['busy'] and s['clips']==[]
 assert s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu' and type(s['serial']) is int and s['serial']>0
 tree(s['tree'],ids,selected);assert [x['id'] for x in s['hierarchy']]==ids and [x['label'] for x in s['hierarchy']]==NAMES
 assert [x['level'] for x in s['hierarchy']]==['1','2'] and all(x['labelChildren']==0 for x in s['hierarchy']) and sum(x['tabIndex']==0 for x in s['hierarchy'])==1
 assert s['nativeName']==(CHILD if selected else '') and s['picked']==(CHILD if selected else '—')
 assert s['gizmo']=={'mode':'Translate','requestedSpace':'World','effectiveSpace':'World','visible':visible,'hasTarget':selected is not None}
 if selected:assert s['local']['nodeId']==str(selected)
 else:assert s['local'] is None
def steady(a,b,history=False):
 for k in ('scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','settings','clips','tree','nativeName','picked','scope'):
  exact(a[k],b[k])
 if history:assert (a['undo'],a['redo'])==(b['undo'],b['redo'])
def stack(s,u,r):assert (s['undo'],s['redo'])==(u,r)
def evt(rows,t,id,ptype):return any(x['type']==t and x['id']==id and x['pointerType']==ptype and x['trusted'] is True for x in rows)
def control(s,query,count):
 q=s['controls'];assert q['group'] and q['role']=='group' and q['label']=='Find in hierarchy' and not q['hidden']
 assert q['input']['value']==query and q['input']['type']=='search' and q['status']['role']=='status' and q['status']['live']=='polite'
 assert re.search(r'(?:^|\D)'+str(count)+r' match'+('' if count==1 else 'es')+r'(?:$|\W)',q['status']['text'],re.I)
 if count:assert all(not q[n]['disabled'] and q[n]['tabIndex']==0 for n in ('prev','next'))
 else:assert all(q[n]['disabled'] or q[n]['tabIndex']==-1 and q[n]['ariaDisabled']=='true' for n in ('prev','next'))
def verify(a,d):
 want=a.expect=='desired';assert a.runner_exit.read_bytes()==(b'0\n' if want else b'1\n')
 assert d['schema']=='tria-r85-studio-gizmo-cancel-v1' and d['scope']==SCOPE and d['targetPassed'] is want and d['signals']=={'errors':[],'external':[],'http':[]}
 assert d['playwright']=='1.62.1' and re.fullmatch(r'\d+(?:\.\d+){3}',d['browser'])
 built=provenance(a,d);nr=native(a,d);seen=set();views=[]
 def get(desc,name):
  assert desc['file']==name and name not in seen
  p=a.evidence/name;assert p.is_file() and not p.is_symlink();b=p.read_bytes();assert pair(b)=={'bytes':desc['bytes'],'sha256':desc['sha256']};seen.add(name);return b
 def capture(row,prefix,name):
  s=row['state'];b=get(row['pixels'],prefix+'-'+name+'.rgba');j=get(row['document'],prefix+'-'+name+'.json');g=get(row['asset'],prefix+'-'+name+'.glb')
  w,h=row['pixels']['w'],row['pixels']['h'];assert [w,h]==s['physical'] and row['pixels']['serial']==s['serial'];healthy(b,w,h)
  pos=childpos(j);glb_meshes(g,pos)
  if s['local'] is not None:assert pos==s['local']['translation']
  return s,(b,j,g)
 def same(a,b,pixels=True):
  assert a[1][1:]==b[1][1:]
  if pixels:assert a[1][0]==b[1][0]
 def edit(a,b):steady(a[0],b[0]);delta(a[1],b[1])
 assert len(d['lanes'])==2
 for lane,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert (lane['view'],lane['w'],lane['h'],lane['want'])==(view,w,h,want)
  assert lane['skip']['id']=='studio-skip-viewport' and lane['skip']['focusVisible'] is True and lane['downloadCount']==4
  assert [r['kind'] for r in lane['routes']]==ROUTES[view]
  start=len(seen);prior_ids=None
  for i,route in enumerate(lane['routes']):
   kind=route['kind'];prefix=view+'-'+kind;ids=route['ids'];assert len(ids)==2 and all(idval(x) for x in ids) and ids[0]<ids[1]
   if prior_ids:assert ids[0]>prior_ids[1]
   prior_ids=ids;id=ids[1];acts=route['actions'];assert route['file']==[{'name':ASSET,'bytes':d['nativeAsset']['bytes']}]
   expect_names=set(COMMON_CAPS)|({'search-before','search-query','search-jump'} if i==0 else set())|({'foreign'} if kind=='foreign' else set())
   assert set(route['caps'])==expect_names
   rows={n:capture(route['caps'][n],prefix,n) for n in expect_names}
   for n in COMMON_CAPS+(['foreign'] if kind=='foreign' else []):frame_state(rows[n][0],ids,id,n in ('visible','moved','interrupt','terminal','foreign'))
   if i==0:
    for n in ('search-before','search-query','search-jump'):frame_state(rows[n][0],ids,None,False)
    sb,sq,sj=(rows[n] for n in ('search-before','search-query','search-jump'));same(sb,sq);same(sb,sj);steady(sb[0],sq[0],True);steady(sb[0],sj[0],True);assert sb[0]['serial']==sq[0]['serial']==sj[0]['serial']
    control(sq[0],CHILD,1);control(sj[0],CHILD,1);assert sq[0]['active']['id']=='hierarchy-find' and sj[0]['active']['nodeId']==id
    jump=acts['searchJump'];assert jump['expected']==id and jump['event']['trusted'] is True and jump['event']['id']=='hierarchy-find-next'
    assert acts['legacyTab']['next']['tag']=='SUMMARY' and acts['legacyTab']['clear']['id']=='clear-pick'
   baseline,ed,pr,vis,m,inter,term,hid,hc,hr=(rows[n] for n in COMMON_CAPS)
   assert childpos(baseline[1][1])==BEFORE and childpos(ed[1][1])==AFTER
   stack(baseline[0],False,False);stack(ed[0],True,False);stack(pr[0],False,True);stack(vis[0],False,True);stack(m[0],False,True)
   edit(baseline,ed);assert baseline[1][0]!=ed[1][0];same(baseline,pr);same(pr,vis,False);assert vis[1][0]!=pr[1][0]
   steady(pr[0],m[0]);displacement(pr[1],m[1]);assert m[0]['serial']>vis[0]['serial'] and m[1][0]!=vis[1][0]
   owner=route['owner'];ptype='mouse' if view=='desktop' else 'touch';event_rows=acts['pointerEvents']
   assert acts['owner']['id']==owner and acts['owner']['type']==ptype and acts['owner']['captureAtStart'] is True
   assert acts['owner']['down']['target']=='CANVAS' and evt(event_rows,'pointerdown',owner,ptype) and evt(event_rows,'pointermove',owner,ptype)
   assert all(x['trusted'] is True for x in event_rows)
   for key in ('start','end'):
    p=acts['points'][key];assert 0<=p['x']<acts['points']['size'][0] and 0<=p['y']<acts['points']['size'][1] and all(abs(v)<1 for v in p['ndc'])
   assert acts['points']['hits'][:2]==['CANVAS','CANVAS']
   wrong=m
   if kind=='foreign':
    foreign=route['foreign'];assert foreign!=owner and acts['foreign']['id']==foreign and acts['foreign']['ownerCapture'] is True and type(acts['foreign']['foreignCapture']) is bool
    assert evt(event_rows,'pointerdown',foreign,'touch') and evt(acts['foreign']['moves'],'pointermove',foreign,'touch') and evt(event_rows,'pointercancel',foreign,'touch')
    assert acts['points']['hits']==['CANVAS']*4
    for p in (acts['points']['foreign'],acts['points']['foreignEnd']):assert 0<=p['x']<acts['points']['size'][0] and 0<=p['y']<acts['points']['size'][1]
    end=acts['points']['end'];assert all(abs(e['x']-end['x'])<1 and abs(e['y']-end['y'])<1 for e in acts['foreign']['moves'] if e['type']=='pointermove' and e['id']==owner)
    wrong=rows['foreign'];stack(wrong[0],False,True)
    if want:same(m,wrong)
    else:assert acts['foreign']['foreignCapture'] is True;displacement(pr[1],wrong[1]);assert wrong[1][1]!=m[1][1]
   else:assert route['foreign'] is None
   if kind=='escape':
    assert acts['escape']['key']=='Escape' and acts['escape']['trusted'] is True and acts['escape']['target']=='viewport'
    assert evt(event_rows,'pointerup',owner,'mouse')
   elif kind=='lostcapture':
    assert acts['platformRelease']['owner']==owner and evt(acts['platformRelease']['events'],'lostpointercapture',owner,'mouse') and evt(event_rows,'pointerup',owner,'mouse')
   elif kind in ('cancel','foreign'):assert evt(acts['touchCancel'],'pointercancel',owner,'touch')
   else:assert evt(event_rows,'pointerup',owner,ptype)
   assert route['observed'] is (want and kind!='normal')
   if want and kind!='normal':
    same(pr,inter,False);same(pr,term,False);same(pr,hid);stack(inter[0],False,True);stack(term[0],False,True);stack(hid[0],False,True)
    if kind in ('escape','lostcapture'):assert inter[0]['serial']==term[0]['serial'];same(inter,term)
    assert acts['historyCheck']['id']=='redo-edit' and acts['historyReturn']['id']=='undo-edit';same(ed,hc);same(pr,hr);stack(hc[0],True,False);stack(hr[0],False,True)
   else:
    same(wrong,inter,False);same(wrong,term,False);same(wrong,hid,False);stack(term[0],True,False);stack(hid[0],True,False)
    if kind=='escape':stack(inter[0],False,True)
    else:stack(inter[0],True,False)
    displacement(pr[1],hid[1]);assert hid[1][0]!=pr[1][0]
    assert acts['historyCheck']['id']=='undo-edit' and acts['historyReturn']['id']=='redo-edit';same(pr,hc);same(hid,hr);stack(hc[0],False,True);stack(hr[0],True,False)
   for row in (inter,term,hid,hc,hr):steady(pr[0],row[0])
   assert route['downloads']==[] if i else len(route['downloads'])==4
   if i==0:
    for ix,(item,base,ext,gk) in enumerate(zip(route['downloads'],[baseline,baseline,hr,hr],['json','glb']*2,[1,2]*2,strict=True)):
     name=prefix+('-before-download.' if ix<2 else '-after-download.')+ext
     assert item['filename']=='Tria-Studio-local-asset.'+ext and get(item,name)==base[1][gk]
   assert all(x['activation']==('touch' if view=='mobile' else 'keyboard') for x in [acts['preUndo'],acts['historyCheck'],acts['historyReturn']])
  count=len(seen)-start;assert count==(103 if view=='desktop' else 106)
  views.append({'view':view,'actualTarget':want,'rawFiles':count,'retainedNormalSingleHistory':True,'actualTrustedInterrupts':2,'actualOwnerIsolation':want and view=='mobile','redoBranchPreservedOnCancel':want})
 assert len(d['noJs'])==2
 for x,(view,w,h) in zip(d['noJs'],VIEWS,strict=True):assert x=={'view':view,'w':w,'h':h,'skipHidden':True,'findHidden':True,'gizmoHidden':True,'translationHidden':True}
 assert len(seen)==209 and {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file() and not p.is_symlink() for p in a.evidence.iterdir())
 return {'classification':'observed_static_local_transactional_gizmo_cancel' if want else 'observed_static_local_interrupt_commits_partial_drag','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':209,'noJs':2}
def self_test():
 def denied(fn):
  try:fn()
  except (AssertionError,ValueError,struct.error):return
  raise AssertionError('invalid pure observation admitted')
 for w,h,b in ((2,2,b'\0'*16),(2,2,b'\0'*12),(0,1,b'')):denied(lambda:healthy(b,w,h))
 for v in (False,0,2**53,-1):denied(lambda:idval(v))
 for b in (b'',b'glTF'+b'\0'*24):denied(lambda:glb_chunks(b))
 assert 3*sum(len(ROUTES[x])*len(COMMON_CAPS) for x in ROUTES)+3*7+8==209
 print('R85 parser-only: malformed raw, GLB and identity denied; exact route inventory; no actual runtime claim.')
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
