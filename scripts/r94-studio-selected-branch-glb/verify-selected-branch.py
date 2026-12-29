"""R94 strict archived-only selected branch GLB proof; no runtime in verifier."""
from pathlib import Path
from hashlib import sha256
from math import isfinite
import argparse,base64,gzip,json,re,struct,subprocess,sys,io
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual selected visible static local GLB branch download, transform-only ancestor shells, retained whole export, no scene history camera mutation or GPU claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria-assets/fixtures/ribbon.glb')
TEST=('apps/studio/src/r94_selected_branch_glb_tests.rs','scripts/r94-studio-selected-branch-glb/browser.cjs','scripts/r94-studio-selected-branch-glb/verify-selected-branch.py')
def strict(raw):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d,k;d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def exact(a,b):assert json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':')),(a,b)
def safe(p):assert p.is_file()and not p.is_symlink()and p.resolve()==p,p;return p.read_bytes()
def provenance(a,d):
 T,B,P=(x.resolve()for x in (a.test_source,a.build_source,a.pages))
 G=lambda r,*x:subprocess.check_output(['git','-C',str(r),*x])
 tc,tt=G(T,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();bc,bt=G(B,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 assert not G(T,'status','--porcelain','--untracked-files=no')and not G(B,'status','--porcelain','--untracked-files=no')
 assert all(re.fullmatch('[0-9a-f]{40}',x)for x in(tc,tt,bc,bt))
 s=d['source'];assert (s['commit'],s['tree'],s['buildCommit'],s['buildTree'])==(tc,tt,bc,bt)
 assert type(s['runId'])is int and s['runId']>0 and type(s['attempt'])is int and s['attempt']>0 and re.fullmatch('[A-Za-z0-9_-]+',s['job'])
 assert set(s['files'])==set(NATIVE+TEST)
 for n in NATIVE+TEST:
  r=B if n in NATIVE else T;b=safe(r/n);assert pair(b)==s['files'][n]and b==G(r,'show','HEAD:'+n),n
 for n,dig in [('scripts/r74-studio-static-glb/static-glb-browser.cjs','09c0fb88ec4cba6612f333c8a22d60115b0f440ea21c31e23e4b9716b0a6f8c0'),('scripts/r74-studio-static-glb/verify-static-glb.py','b0c9fe9c1158b79cdb567f72c30abacf4f359b34852e8d3c359f24df05992628'),('apps/studio/src/r92_hierarchy_disclosure_tests.rs','111b2c1f96890c5d3aa24d409d44ff03a7bcae058f0a77ba2383089d4c8f7f33'),('scripts/r92-studio-hierarchy-disclosure/browser.cjs','04c9515568f59cec0e3d8f091fc694ada86a929df2cdd38eb1a444781932af13'),('scripts/r92-studio-hierarchy-disclosure/verify.py','806103e9f98031f2dbaacaadade47ea37a094c45aeac60a4f4f03bea53d9c75b'),('apps/studio/src/r93_frame_group_tests.rs','39c2fa92f7de6fac5c4f7b9b124e327303e1b33adf30adaac03b92a291e8aa81'),('scripts/r93-studio-frame-group/browser.cjs','d0ad4768ec672f2334f23b486a663d9316bf7aa5be2803d53fa74b86fb8e5094'),('scripts/r93-studio-frame-group/verify-frame-group.py','30ad9903924536b40c7d5ebed2db671f063b4def16b47687aedf2a570bb798e4')]:
  for r in(T,B):assert H(G(r,'show','HEAD:'+n))==H(safe(r/n))==dig,n
 assert d['animated']==pair(safe(B/NATIVE[-1]))
 studio=safe(P/'studio/index.html');bb=a.binding.read_bytes();b=strict(bb)
 assert b['schema']=='tria-build-input-binding-v1'and b['kind']=='studio'and b['mode']=='fresh_build'and len(studio)<=8*1024*1024
 files=b['inputs']['files'];names=set(G(B,'ls-files','-z').decode().rstrip('\0').split('\0'));sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import input_snapshot
 assert input_snapshot(B,names,'studio')==b['inputs']
 for n,h in files.items():assert H(G(B,'show','HEAD:'+n))==H(safe(B/n))==h,n
 assert b['outputs']=={'dist/Tria-Studio.html':H(studio)}
 m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)\)",studio);assert m
 with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as z:wasm=z.read(64*1024*1024+1)
 assert len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0'and H(wasm)==b['embedded_wasm_sha256']
 built={**pair(studio),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(files),'inputSha256':b['inputs']['sha256']};assert built==s['built']
 ob=a.origin.read_bytes();assert H(ob)==a.expected_origin_sha and pair(ob)==s['origin'];o=strict(ob)
 assert o['schema']=='tria-r94-studio-build-origin-v1'and o['source']=={'commit':bc,'tree':bt}and o['studio']==built
 if o['mode']=='reused_verified_main_pages':
  assert a.expect=='old'and o['compileOrigin']['runId']!=s['runId']and (bc,bt)==('3b525c95b7b272b73f0997abf4ec4d05ad6b2012','cf855da086c16c0bd4e1155e61cb7d9a460918e1')and o['compileOrigin']=={'runId':int('52522379623'),'attempt':1,'job':'build'}
 else:assert a.expect=='desired'and o['mode']=='fresh_for_observation'and o['compileOrigin']=={k:s[k]for k in('runId','attempt','job')}
 assert strict(a.expected_host.read_bytes())=={k:s[k]for k in('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
NAMES=['R94Carrier','R94Module','R94Left','R94Nested','R94Deep','R94Hidden','R94HiddenLeaf','R94Peer','R94Outside','R94Empty']
PARENTS=[None,0,1,1,3,1,5,0,None,None]
POS=[[4,1,0],[1,.5,0],[-1,0,0],[1,.25,0],[.5,-.25,0],[0,2,0],[0,0,0],[-1,0,0],[-4,0,0],[0,0,0]]
SCALES=[[2,1,1],[.5,2,1],[1,1,1],[.5,1,1]]+[[1,1,1]]*6
ROTS=[[0,0,1,0]]+[[0,0,0,1]]*9
MESH={0:0,2:1,4:2,6:3,7:4,8:5};COLORS=[[1,0,0,1],[0,1,0,1],[0,0,1,1],[1,1,0,1],[1,0,1,1],[0,1,1,1]]
ROUGH=[.25,.5,.75,.5,.5,.5];METAL=[0,.25,.5,0,0,0]
ASSET='r94-selected-branch.glb';WIRE={'bytes':2640,'sha256':'cc5dab5920fbe841de169e7a3ec0b180432e6143e2701fa143086ef5a6700256'}
NATIVE_ROWS=['whole','hidden','module','module-framed','module-returned','deep','empty','module-restored','fresh']
COMMON=['builtin','builtin-selected','local','hidden-selected','hidden','module','whole-download','module-folded','module-unfolded','module-framed','module-returned','gizmo-ready','gizmo-held','gizmo-cancelled','gizmo-hidden','deep','empty','peer-selected','peer-tombstoned','peer-undone','module-restored','module-redo-hidden','fresh','fresh-selected','animated','animated-selected']
DESIRED=['builtin-denied','no-selection-denied','hidden-denied','stale-denied','unknown-denied','negative-denied','fraction-denied','unsafe-denied','nan-denied','infinite-denied','module-download','active-drag-denied','deep-download','empty-denied','tombstone-denied','restored-download','prior-id-denied','animated-denied','reopened','reopened-selected']
DENIALS=['builtin-denied','no-selection-denied','hidden-denied','stale-denied','unknown-denied','negative-denied','fraction-denied','unsafe-denied','nan-denied','infinite-denied','active-drag-denied','empty-denied','tombstone-denied','prior-id-denied','animated-denied']
REFS={'module':([0,1,2,3,4],{2,4},False),'deep':([0,1,3,4],{4},False),'all':([0,1,2,3,4,5,6],{2,4,6},False)}
NO_GLB={'builtin','builtin-selected','builtin-denied','animated','animated-selected','animated-denied'}
def idval(x,zero=False):assert type(x)is int and (0 if zero else 1)<=x<2**53;return x
def ids_from(xs,n):
 r=[idval(x)for x in xs];assert len(r)==n and r==sorted(set(r));return r
def number(x):assert type(x)in(int,float)and isfinite(x);return x
def vec(v,n):assert isinstance(v,list)and len(v)==n;return [number(x)for x in v]
def healthy_pixels(b,w,h):
 assert type(w)is type(h)is int and w>0 and h>0 and len(b)==w*h*4 and any(b[i:i+4]!=b[:4]for i in range(0,len(b),4))
def glb_chunks(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON'and n%4==0 and 20+n+8<=len(b)
 j=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0'and z%4==0 and 28+n+z==len(b)
 data=b[28+n:];assert j['asset']['version']=='2.0'and not j.get('skins')and not j.get('animations')and len(j['buffers'])==1
 size=j['buffers'][0]['byteLength'];assert type(size)is int and 0<=len(data)-size<4 and not any(data[size:])
 return j,data
def decode(j,b,idx,width,types):
 assert type(idx)is int and 0<=idx<len(j['accessors'])
 a=j['accessors'][idx];v=j['bufferViews'][a['bufferView']];assert v['buffer']==0 and a['componentType']in types and a['type']==('SCALAR'if width==1 else f'VEC{width}')and not a.get('sparse')
 n=a['count'];assert type(n)is int and n>0
 fmt={5126:'f',5121:'B',5123:'H',5125:'I'}[a['componentType']];e=struct.calcsize('<'+fmt*width);stride=v.get('byteStride',e);start=v.get('byteOffset',0);off=start+a.get('byteOffset',0)
 assert stride>=e and 0<=start<=off and off+(n-1)*stride+e<=min(len(b),start+v['byteLength'])
 return [struct.unpack_from('<'+fmt*width,b,off+i*stride)for i in range(n)]
def mesh(j,b,i,p):
 assert p.get('mode',4)==4 and not p.get('targets')
 attrs=p['attributes'];pos=decode(j,b,attrs['POSITION'],3,{5126});assert pos==[(-.5,-.5,0.),(.5,-.5,0.),(0.,.5,0.)]
 assert decode(j,b,attrs['NORMAL'],3,{5126})==[(0.,0.,1.)]*3 and decode(j,b,p['indices'],1,{5121,5123,5125})==[(0,),(1,),(2,)]
 m=j['materials'][idval(p['material'],True)];q=m['pbrMetallicRoughness'];k=MESH[i]
 assert vec(q['baseColorFactor'],4)==COLORS[k] and number(q['roughnessFactor'])==ROUGH[k]and number(q['metallicFactor'])==METAL[k]
 assert m.get('doubleSided')is True and m.get('alphaMode','OPAQUE')=='OPAQUE'and not any('Texture'in x for x in q)and not m.get('extensions')
 return pos
def authored_glb(b):
 assert pair(b)==WIRE;j,data=glb_chunks(b);assert data==struct.pack('<18f3H',-.5,-.5,0,.5,-.5,0,0,.5,0,*([0,0,1]*3),0,1,2)+b'\0\0'
 assert j['buffers']==[{'byteLength':78}]and j['scene']==0 and j['scenes']==[{'nodes':[0,8,9]}]and len(j['nodes'])==10
 for i,n in enumerate(j['nodes']):
  assert n['name']==NAMES[i]and vec(n.get('translation',[0,0,0]),3)==POS[i]and vec(n.get('scale',[1,1,1]),3)==SCALES[i]and vec(n.get('rotation',[0,0,0,1]),4)==ROTS[i]
  assert n.get('children',[])==[k for k,p in enumerate(PARENTS)if p==i]and n.get('mesh')==MESH.get(i)
 assert len(j['meshes'])==len(j['materials'])==6
 for i,k in MESH.items():mesh(j,data,i,j['meshes'][k]['primitives'][0])
WORLD_LEFT=[(3.5,1.5,0),(2.5,1.5,0),(3.,-.5,0)]
WORLD_DEEP=[(1.,1.5,0),(.5,1.5,0),(.75,-.5,0)]
def exported(b,order,draws,sun):
 j,data=glb_chunks(b);nodes=j['nodes'];idx={n:i for i,n in enumerate(order)}
 assert [x['name']for x in nodes]==[NAMES[i]for i in order]+(['sun']if sun else[])
 assert j['scene']==0 and j['scenes'][0]['nodes']==[idx[i]for i in order if PARENTS[i]is None]+([len(order)]if sun else[])
 used_mesh=set();used_material=set();world={}
 for i,n in zip(order,nodes,strict=False):
  assert vec(n.get('translation',[0,0,0]),3)==POS[i]and vec(n.get('rotation',[0,0,0,1]),4)==ROTS[i]and vec(n.get('scale',[1,1,1]),3)==SCALES[i]
  assert n.get('children',[])==[idx[k]for k in order if PARENTS[k]==i]
  ta,sa=world[PARENTS[i]]if PARENTS[i]is not None else([0,0,0],[1,1,1])
  t=[ta[k]+sa[k]*POS[i][k]for k in range(3)];s=[sa[k]*SCALES[i][k]*(-1 if i==0 and k<2 else 1)for k in range(3)];world[i]=(t,s)
  if i in draws:
   k=idval(n['mesh'],True);used_mesh.add(k);p=j['meshes'][k]['primitives'];assert len(p)==1
   used_material.add(p[0]['material']);positions=mesh(j,data,i,p[0]);w=[tuple(t[k]+s[k]*x[k]for k in range(3))for x in positions]
   if i in (2,4):assert w==(WORLD_LEFT if i==2 else WORLD_DEEP)
  else:assert 'mesh'not in n
 assert used_mesh==set(range(len(j['meshes'])))and used_material==set(range(len(j['materials'])))and len(used_mesh)==len(draws)
 assert not j.get('cameras')and not j.get('textures')and not j.get('images')
 if sun:assert 'KHR_lights_punctual'in nodes[-1]['extensions']and len(j['extensions']['KHR_lights_punctual']['lights'])==1
 else:assert not j.get('extensions')and 'KHR_lights_punctual'not in j.get('extensionsUsed',[])
 # Every buffer view is regular within the complete raw BIN.
 for v in j['bufferViews']:
  o=v.get('byteOffset',0);n=v['byteLength'];assert type(o)is type(n)is int and v['buffer']==0 and 0<=o<=o+n<=len(data)
 return j,data
def whole_order(hidden=(),deleted=()):
 excluded=set(hidden)|set(deleted)
 def live(i):
  while i is not None:
   if i in excluded:return False
   i=PARENTS[i]
  return True
 order=[i for i in range(10)if live(i)];return order,set(order)&set(MESH),True
def treecheck(raw,ids,order=None,selected=None,local_hidden=()):
 if order is None:order=list(range(10))
 t=strict(raw);assert set(t)=={'tree','parents'}
 rows=t['tree'];assert [(r['name'],idval(r['id']))for r in rows]==[(NAMES[i],ids[i])for i in order]
 exact([r['selected']for r in rows],[i==selected for i in order]);exact([r['visible']for r in rows],[i not in local_hidden for i in order])
 exact(t['parents'],[{'nodeId':str(ids[i]),'parentId':None if PARENTS[i]is None else str(ids[PARENTS[i]])}for i in order]);return t
def native(a,d):
 p=a.oracle.resolve();ob=safe(p/'oracle.json');o=strict(ob);assert H(ob)==a.expected_oracle_sha and pair(ob)==d['oracle']
 ids=ids_from(o['ids'],10);fresh=ids_from(o['freshIds'],10);assert fresh[0]>ids[-1]
 assert {k:v for k,v in o.items()if k not in('ids','freshIds')}=={'schema':'tria-r94-native-branch-glb-reference-v1','rows':NATIVE_ROWS,'viewport':[128,96],'nativeReferenceOnly':True,'actualWholeIncludesOutside':True,'independentReducedModuleAndLeaf':True,'ancestorShellsWorldPlacement':True,'existingGroupFrameReturn':True,'actualUndoFreshWholeExact':True,'animatedWholeDenied':True}
 expected={f'{n}.{x}'for n in NATIVE_ROWS for x in('rgba','json','glb','tree.json')}|{ASSET,'module-reference.glb','deep-reference.glb','module-all-reference.glb','oracle.json'}
 assert len(expected)==41 and {x.name for x in p.iterdir()}==expected;members={n:safe(p/n)for n in expected};assert pair(members[ASSET])==d['nativeAsset'];authored_glb(members[ASSET])
 o0=safe(a.native_origin.resolve());assert H(o0)==a.expected_native_origin_sha;origin=strict(o0);host=d['source']
 exact(origin,{'schema':'tria-r94-native-branch-glb-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'nativeExit':0,'oracle':pair(ob),'files':{n:pair(b)for n,b in members.items()},'host':{'checkout':host['commit'],'tree':host['tree'],**{k:host[k]for k in('runId','attempt','job')}}})
 refs={k:members[n]for k,n in [('module','module-reference.glb'),('deep','deep-reference.glb'),('all','module-all-reference.glb')]}
 for k,b in refs.items():assert pair(b)==d['references'][k];exported(b,*REFS[k])
 rows={n:tuple(members[n+'.'+x]for x in('rgba','json','glb','tree.json'))for n in NATIVE_ROWS}
 for n,row in rows.items():
  healthy_pixels(row[0],128,96);strict(row[1]);hidden=(5,)if n not in('whole','module-restored','fresh')else()
  exported(row[2],*whole_order(hidden));treecheck(row[3],fresh if n=='fresh'else ids,selected={'hidden':5,'module':1,'module-framed':1,'module-returned':1,'deep':4,'empty':9,'module-restored':1}.get(n),local_hidden=hidden)
 assert rows['module']==rows['module-returned'];assert rows['module'][2]==rows['module-framed'][2] and rows['module'][3]==rows['module-framed'][3]and rows['module'][0]!=rows['module-framed'][0]
 a0=strict(rows['module'][1]);b0=strict(rows['module-framed'][1]);assert b0['camera']['target']==[2,.5,0]and a0['camera']!=b0['camera'];b0['camera']=a0['camera'];exact(a0,b0)
 assert rows['hidden'][1:3]==rows['module'][1:3]==rows['deep'][1:3]==rows['empty'][1:3]
 assert rows['whole'][1:3]==rows['module-restored'][1:3]and rows['whole'][:3]==rows['fresh'][:3]
 return {'files':41,'completeCpuRgba':9,'wholeAndReducedReferences':True,'ancestorShellWorldPlacement':True,'freshNodeIds':ids+fresh},refs
def stable(a,b,fold=True,view=True,history=True):
 keys=['scene','t','playing','busy','dragging','backend','engine','staticExport','address','physical','nativeMethods','tree','parents','nativeName','picked','gizmo','branchNative','settings']
 if view:keys+=['yaw','pitch','zoom','direct','groupFrame']
 if history:keys+=['undo','redo']
 for k in keys:exact(a[k],b[k])
 if fold:exact([{k:x[k]for k in('id','hidden','expanded','level')}for x in a['hierarchy']],[{k:x[k]for k in('id','hidden','expanded','level')}for x in b['hierarchy']])
def equal(a,b,pixels=True,tree=True):
 for i in range(1,5):
  if (i!=1 or pixels)and(i!=4 or tree):assert a[i]==b[i]
def no_change(a,b):stable(a[0],b[0]);assert a[0]['serial']==b[0]['serial'];equal(a,b)
def status(s,want,id=None):
 exact(s['nativeMethods'],[want,want]);q=s['controls']
 if not want:assert q['group']is False and q['branch']is q['status']is s['branchNative']is None;return
 assert q['group']and q['role']=='group'and q['label']=='Export selected branch'and q['hidden']is False
 assert q['status']['role']=='status'and q['status']['live']=='polite'and re.search('branch|select|static|export|visible|download',q['status']['text'],re.I)
 b=q['branch'];assert b['count']==1 and b['tag']=='BUTTON'and b['type']=='button'and b['text']=='Download selected branch GLB'and 'selected-branch-export-status'in b['describedBy'].split()
 exact(s['branchNative'],{'nodeId':None if id is None else str(id)})
 disabled=id is None or s['busy']or s['dragging'];assert b['disabled']is disabled and b['ariaDisabled']==str(disabled).lower()and b['tabIndex']==(-1 if disabled else 0)
def action(q,id,view,render=True):
 assert q['id']==id and q['event']['id']==id and q['event']['trusted']is True and q['activation']==('touch'if view=='mobile'else'keyboard')and (q['event']['detail']==0)==(view=='desktop')
 r=q['rect'];w,h=q['beforeFocus']['viewport'];assert number(r['w'])>=44 and number(r['h'])>=44 and number(r['x'])>=-1 and number(r['y'])>=-1 and r['x']+r['w']<=w+1 and r['y']+r['h']<=h+1
 if view=='desktop':assert q['beforeFocus']['id']==id and q['beforeFocus']['focusVisible']is q['beforeFocus']['documentHasFocus']is True and q['beforeFocus']['outlineStyle']!='none'and q['beforeFocus']['outlineWidth']>=2 and q['centerHit']is None
 else:assert q['centerHit']is True
 assert (q['serialAfter']>q['serialBefore'])if render else(q['serialAfter']==q['serialBefore'])
def verify(a,d):
 assert d['schema']=='tria-r94-studio-selected-branch-glb-v1'and d['scope']==SCOPE and d['signals']=={'errors':[],'external':[],'http':[]}and d['playwright']=='1.62.1'and re.fullmatch(r'\d+(?:\.\d+){3}',d['browser'])
 want=a.expect=='desired';assert d['targetPassed']is want and a.runner_exit.read_text().strip()==('0'if want else'1')
 built=provenance(a,d);nr,refs=native(a,d);seen=set();views=[];E=a.evidence.resolve()
 def read(rec,name):
  assert rec['file']==name and name not in seen;seen.add(name);b=safe(E/name);assert pair(b)=={k:rec[k]for k in('bytes','sha256')};return b
 for l,(view,w,h)in zip(d['lanes'],VIEWS,strict=True):
  assert(l['view'],l['w'],l['h'],l['want'])==(view,w,h,want);start=len(seen);ids=ids_from(l['ids'],10);fresh=ids_from(l['freshIds'],10);assert fresh[0]>ids[-1]
  exact(l['file'],[{'name':ASSET,'bytes':WIRE['bytes']}]);exact(l['refile'],l['file']);exact(l['animFile'],[{'name':'r94-animated-ribbon.glb','bytes':d['animated']['bytes']}]);assert l['skip']['id']=='studio-skip-viewport'and l['skip']['focusVisible']is True
  assert set(l['caps'])==set(COMMON+(DESIRED if want else[]))
  rows={}
  for n,c in l['caps'].items():
   s=c['state'];assert s['scene'] in(0,10)and s['backend']=='CPU · Rust/WASM'and not s['playing']and not s['busy']
   pp=c['pixels'];b=read(pp,view+'-'+n+'.rgba');healthy_pixels(b,pp['w'],pp['h']);assert pp['serial']==s['serial']and [pp['w'],pp['h']]==s['physical']
   doc=read(c['document'],view+'-'+n+'.json');strict(doc)
   tree=read(c['hierarchy'],view+'-'+n+'.tree.json');exact(strict(tree),{'tree':s['tree'],'parents':s['parents']})
   if n in NO_GLB:assert c['asset']is None and not s['staticExport'];asset=None
   else:asset=read(c['asset'],view+'-'+n+'.glb');assert s['staticExport']
   rows[n]=(s,b,doc,asset,tree)
  assert len(rows)==len(COMMON)+(len(DESIRED)if want else 0)
  for n in ('local','fresh','fresh-selected','hidden-selected','module-restored'):
   i=fresh if n.startswith('fresh')else ids
   selection=None if n in('local','fresh')else 1 if n in('fresh-selected','module-restored')else 5
   treecheck(rows[n][4],i,selected=selection);exported(rows[n][3],*whole_order())
  for n in ('hidden','module','whole-download','module-folded','module-unfolded','module-framed','module-returned','gizmo-ready','gizmo-cancelled','gizmo-hidden','deep','empty','peer-selected','peer-undone','module-redo-hidden'):
   sel={'hidden':5,'deep':4,'empty':9,'peer-selected':7,'peer-undone':None}.get(n,1)
   treecheck(rows[n][4],ids,selected=sel,local_hidden=(5,));exported(rows[n][3],*whole_order((5,)))
  treecheck(rows['peer-tombstoned'][4],ids,order=[i for i in range(10)if i!=7],local_hidden=(5,));exported(rows['peer-tombstoned'][3],*whole_order((5,),(7,)))
  # Held actual drag changes Module translation, so preserve the full original bytes and require actual cancellation.
  assert rows['gizmo-held'][0]['dragging']is True and rows['gizmo-held'][3]!=rows['gizmo-ready'][3]
  no_change(rows['module'],rows['whole-download']);stable(rows['module'][0],rows['module-folded'][0],fold=False);equal(rows['module'],rows['module-folded']);assert rows['module'][0]['serial']==rows['module-folded'][0]['serial']
  no_change(rows['module'],rows['module-unfolded']);assert rows['module-folded'][0]['hierarchy'][1]['expanded']=='false'and all(x['hidden']for x in rows['module-folded'][0]['hierarchy'][2:7])
  a0=strict(rows['module'][2]);b0=strict(rows['module-framed'][2]);assert b0['camera']['target']==[2,.5,0]and a0['camera']!=b0['camera'];b0['camera']=a0['camera'];exact(a0,b0);assert rows['module'][3:]==rows['module-framed'][3:]and rows['module'][1]!=rows['module-framed'][1]
  stable(rows['module'][0],rows['module-returned'][0]);equal(rows['module'],rows['module-returned']);equal(rows['gizmo-ready'],rows['gizmo-cancelled'],False);equal(rows['module-returned'],rows['gizmo-hidden'])
  equal(rows['peer-selected'],rows['peer-undone'],False,False);assert rows['peer-tombstoned'][3]!=rows['peer-selected'][3]
  assert rows['module-restored'][3]==rows['local'][3]and not rows['module-restored'][0]['undo']and rows['module-restored'][0]['redo']
  equal(rows['module'],rows['module-redo-hidden']);assert rows['module-redo-hidden'][0]['undo']and rows['module-redo-hidden'][0]['redo'];equal(rows['local'],rows['fresh'],True,False)
  A=l['actions']
  for k,bt in [('hide','toggle-local-visibility'),('groupFrame','frame-selected-group'),('groupReturn','return-previous-view'),('gizmoShow','gizmo-visible'),('gizmoHide','gizmo-visible'),('deletePeer','hide-selected'),('undoPeer','undo-edit'),('undoHidden','undo-edit'),('redoHidden','redo-edit')]:action(A[k],bt,view)
  for k in ('fold','unfold'):action(A[k],'toggle-hierarchy-branch',view,False)
  ge=A['gizmoGesture'];owner=ge['owner'];ptr='touch'if view=='mobile'else'mouse';assert type(owner)is int and owner>=0 and ge['pointerType']==ptr and ge['captureAtStart']is ge['heldCapture']is True and ge['captureAfter']is False and ge['cancel']==('touchCancel'if view=='mobile'else'Escape')
  assert ge['down']['id']==owner and ge['down']['trusted']is True and ge['points']['hits']==['CANVAS','CANVAS']and all(x['trusted']is True for x in ge['events'])
  for k in ('pointerdown','pointermove','pointercancel'if view=='mobile'else'pointerup'):assert any(x['type']==k and x['id']==owner and x['pointerType']==ptr for x in ge['events'])
  sel={'hidden-selected':ids[5],'module':ids[1],'whole-download':ids[1],'module-folded':ids[1],'module-unfolded':ids[1],'module-framed':ids[1],'module-returned':ids[1],'gizmo-ready':ids[1],'gizmo-cancelled':ids[1],'gizmo-hidden':ids[1],'deep':ids[4],'peer-selected':ids[7],'module-restored':ids[1],'module-redo-hidden':ids[1],'fresh-selected':fresh[1]}
  for n in COMMON:status(rows[n][0],want,sel.get(n))
  assert l['downloadCount']==len(l['downloads'])==(4 if want else 1)
  dl=l['downloads'][0];b=read(dl,view+'-whole.download.glb');assert b==rows['module'][3]and dl['name']=='whole'and dl['filename']=='Tria-Studio-local-asset.glb'and dl['id']is None and dl['reference']is None and dl['exactRepeatedNative']is False and dl['downloadDelta']==1
  assert dl['action']['id']=='export-glb'and dl['action']['activation']==('touch'if view=='mobile'else'pointer')and dl['action']['event']['trusted']is True and dl['action']['serialBefore']==dl['action']['serialAfter']
  if want:
   for dl,(n,k,before,id)in zip(l['downloads'][1:],[('module-download','module','whole-download',ids[1]),('deep-download','deep','deep',ids[4]),('restored-download','all','module-restored',ids[1])],strict=True):
    b=read(dl,view+'-'+n+'.download.glb');assert b==refs[k]and dl['name']==n and dl['filename']=='Tria-Studio-selected-branch.glb'and dl['id']==id and dl['reference']==pair(refs[k])and dl['exactRepeatedNative']is True and dl['downloadDelta']==1
    action(dl['action'],'export-selected-branch-glb',view,False);no_change(rows[before],rows[n]);status(rows[n][0],True,id)
   assert [x['name']for x in l['denials']]==DENIALS
   specs=[('builtin-selected',l['actions']['builtin']['id']),('local',ids[1]),('hidden',ids[5]),('whole-download',ids[5]),('whole-download','maxsafe'),('whole-download','negative'),('whole-download','fraction'),('whole-download','unsafe'),('whole-download','nan'),('whole-download','infinite'),('gizmo-held',ids[1]),('empty',ids[9]),('peer-tombstoned',ids[7]),('fresh-selected',ids[1]),('animated-selected',l['actions']['animated']['id'])]
   fmt={'maxsafe':str(2**53-1),'negative':'-1','fraction':'1.5','unsafe':str(2**53),'nan':'NaN','infinite':'Infinity'}
   for z,(before,arg)in zip(l['denials'],specs,strict=True):
    exact(z['arg'],arg);k='id'if isinstance(arg,str)and arg!='maxsafe'else'ineligible';assert z['kind']==k and z['downloadDelta']==0
    res=z['result'];assert res['actualArg']==(fmt[arg]if isinstance(arg,str)else str(idval(arg,True)))and res['threw']is True and res['returned']is None and re.search('safe|integer|id'if k=='id'else'selected|branch|static|visible|drag|export',res['message'],re.I)
    no_change(rows[before],rows[z['name']])
   reop=l['reopened'];ri=ids_from(reop['ids'],5);assert ri[0]>fresh[-1]and reop['fromActualDownload']==pair(refs['module'])and reop['reexportExact']is True
   exact(reop['file'],[{'name':'r94-reopen-selected.glb','bytes':len(refs['module'])}])
   for n,select_id in [('reopened',None),('reopened-selected',1)]:
    treecheck(rows[n][4],ri,order=list(range(5)),selected=select_id);exported(rows[n][3],[0,1,2,3,4],{2,4},True);status(rows[n][0],True,None if select_id is None else ri[1])
   equal(rows['reopened'],rows['reopened-selected'],False,False)
  else:assert not l['denials']and l['reopened']is None
  count=len(seen)-start;assert count==(182 if want else 101),count
  views.append({'view':view,'actualTarget':want,'wholeDownloadRetained':True,'selectedBranchDownloadExact':want,'selectedReimportExact':want,'noSceneCameraHistoryMutation':want,'actualTypedDenials':len(l['denials']),'rawFiles':count,'nativeIds':ids,'freshIds':fresh})
 assert len(d['noJs'])==2
 for n,(v,w,h)in zip(d['noJs'],VIEWS,strict=True):exact(n,{'view':v,'w':w,'h':h,'groupCount':int(want),'hidden':True,'buttonCount':int(want),'skipHidden':True})
 assert len(seen)==(364 if want else 202)and {p.name for p in E.iterdir()}==seen and all(p.is_file()and not p.is_symlink()for p in E.iterdir())
 return {'classification':'observed_selected_visible_static_branch_glb'if want else'observed_missing_selected_branch_glb','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':len(seen),'noJs':2}
def self_test():
 for b in (b'',b'glTF'+b'\0'*24,struct.pack('<4sII',b'glTF',2,12)):
  try:glb_chunks(b)
  except (AssertionError,struct.error):continue
  raise AssertionError('invalid GLB admitted')
 for a in (False,-1,0,2**53):
  try:idval(a)
  except AssertionError:continue
  raise AssertionError('invalid imported ID admitted')
 for b,w,h in ((b'\0'*16,2,2),(b'\0'*3,1,1)):
  try:healthy_pixels(b,w,h)
  except AssertionError:continue
  raise AssertionError('invalid CPU buffer admitted')
 assert whole_order((5,))==([0,1,2,3,4,7,8,9],{0,2,4,7,8},True)
 assert REFS['module']==([0,1,2,3,4],{2,4},False)and REFS['deep']==([0,1,3,4],{4},False)
 print('R94 parser-only: malformed GLB, invalid IDs and CPU buffers rejected; scoped ancestor and visibility inventories exact. No runtime claim.')
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
 for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence'):p.add_argument('--'+n,type=Path)
 for n in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+n)
 a=p.parse_args()
 if a.self_test:self_test();return
 assert a.expect and all(getattr(a,n.replace('-','_'))is not None for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence','expected-origin-sha','expected-native-origin-sha'))
 print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
if __name__=='__main__':main()
