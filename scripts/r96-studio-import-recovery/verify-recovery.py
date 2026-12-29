"""R96 strict archived-only local import error recovery proof; no runtime in verifier."""
from pathlib import Path
from hashlib import sha256
from math import isfinite,sin,cos,pi
import argparse,base64,gzip,json,re,struct,subprocess,sys,io
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual persistent local import problem with real retry/cancel/dismiss and unchanged selected scene, history, raw CPU pixels and GLB'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs')
TEST=('apps/studio/src/r75_local_gltf_pair_tests.rs','scripts/r96-studio-import-recovery/browser.cjs','scripts/r96-studio-import-recovery/verify-recovery.py','scripts/r96-studio-import-recovery/fixtures.json')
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
 for n,dig in [('scripts/r89-studio-local-scale/scale-browser.cjs', '39f3d6af9f51795ce606b38ab40031268c88fac3dc288068703ba2ac560f8223'), ('scripts/r89-studio-local-scale/verify-scale.py', 'c356e0dbd13aefdccf7401f9254753bfce68fc4a742cb01de934f3e07b23c28d'), ('scripts/r90-studio-local-rotation/rotation-browser.cjs', 'd806a51c6a5b357948d8332ee6bcde74fc6d5721b92ace096b84f1bdfd888f16'), ('scripts/r90-studio-local-rotation/verify-rotation.py', '1bdf12d971156aafbfb85c62a19fe024eb138bab3bc864d28c0f1837d70a0802'), ('scripts/r91-studio-authored-base-color/browser.cjs', '63d96083c6bb246310bdc4c457bbec6215c094ab7226aff9fe66f025e8b3aa51'), ('scripts/r91-studio-authored-base-color/verify.py', '02ad62faede3254d970df70a50e5ffdd3a2309608ac45f63f01843546b473283'), ('scripts/r92-studio-hierarchy-disclosure/browser.cjs', '04c9515568f59cec0e3d8f091fc694ada86a929df2cdd38eb1a444781932af13'), ('scripts/r92-studio-hierarchy-disclosure/verify.py', '806103e9f98031f2dbaacaadade47ea37a094c45aeac60a4f4f03bea53d9c75b'), ('scripts/r93-studio-frame-group/browser.cjs', 'd0ad4768ec672f2334f23b486a663d9316bf7aa5be2803d53fa74b86fb8e5094'), ('scripts/r93-studio-frame-group/verify-frame-group.py', '30ad9903924536b40c7d5ebed2db671f063b4def16b47687aedf2a570bb798e4'), ('scripts/r94-studio-selected-branch-glb/browser.cjs', 'c2d8cb9877d860da8affb4e004e277fb663806af421a7cf15ab98b7282034845'), ('scripts/r94-studio-selected-branch-glb/verify-selected-branch.py', 'cf6d2333cbc29f6b3ddaa3d50e6f5d159e74207b23df9b8b624365bdb1d6ae7c'), ('apps/studio/src/r90_local_rotation_tests.rs', '7152930b2acfa2028d8b76722a4659943a42e4d9f69d12ba2ec334185b6bc857'), ('apps/studio/src/r91_authored_base_color_tests.rs', 'efb185c3f0e13eb4b42ce1f6abb36f325d30591c892f2cf6cf0ee29837e0a3aa'), ('apps/studio/src/r92_hierarchy_disclosure_tests.rs', '111b2c1f96890c5d3aa24d409d44ff03a7bcae058f0a77ba2383089d4c8f7f33'), ('apps/studio/src/r93_frame_group_tests.rs', '39c2fa92f7de6fac5c4f7b9b124e327303e1b33adf30adaac03b92a291e8aa81'), ('apps/studio/src/r94_selected_branch_glb_tests.rs', '02bf5fd33b2606377492483a5caa8cf266e00a4baa623471976c15f802ccb1dd'), ('apps/studio/src/r89_local_scale_tests.rs', '2c50cdb5bcc2fd367039975063219ac27c921937b8807cdbd808f32a42313b82')]:
  for r in(T,B):assert H(G(r,'show','HEAD:'+n))==H(safe(r/n))==dig,n
 for r in(T,B):assert H(G(r,'show','HEAD:'+'scripts/r75-studio-local-pair/pair-browser.cjs'))==H(safe(r/'scripts/r75-studio-local-pair/pair-browser.cjs'))=='c280bec04a33ea40d03149bb18dd08c2748012ad7b5d392c09414dcda9fd2399'
 for r in(T,B):assert H(G(r,'show','HEAD:'+'scripts/r75-studio-local-pair/verify-pair.py'))==H(safe(r/'scripts/r75-studio-local-pair/verify-pair.py'))=='b58365c2cf9234ac7a32f10ba6d1a789f517d284f9c400e823ecfcfcfe885e3b'
 for r in(T,B):assert H(G(r,'show','HEAD:'+'scripts/r86-studio-local-ibl/ibl-browser.cjs'))==H(safe(r/'scripts/r86-studio-local-ibl/ibl-browser.cjs'))=='26d2c30cc0f5e442745beede9b93817b699b22064ea023414d9a9c2db4753687'
 for r in(T,B):assert H(G(r,'show','HEAD:'+'scripts/r86-studio-local-ibl/verify-ibl.py'))==H(safe(r/'scripts/r86-studio-local-ibl/verify-ibl.py'))=='df0b358d97ee47b9e5d9013dcda3166516ccad596907655fe54391027639b21a'
 for r in(T,B):assert H(G(r,'show','HEAD:'+'apps/studio/src/r75_local_gltf_pair_tests.rs'))==H(safe(r/'apps/studio/src/r75_local_gltf_pair_tests.rs'))=='36b61b74aa93f7f2ec9b526a0ac7a45376ec56ce54a5793a521cc5968225639c'
 for r in(T,B):assert H(G(r,'show','HEAD:'+'scripts/r95-studio-imported-transform/browser.cjs'))==H(safe(r/'scripts/r95-studio-imported-transform/browser.cjs'))=='e2fc437d6183c79638fa9209d53cb2230d718734deb6e31db1aec65790720a61'
 for r in(T,B):assert H(G(r,'show','HEAD:'+'scripts/r95-studio-imported-transform/verify-imported-transform.py'))==H(safe(r/'scripts/r95-studio-imported-transform/verify-imported-transform.py'))=='eac38fbb8894e97001a5a535e4ed6556cc4120fe9b427bf118677a9df79fd3d0'
 for r in(T,B):assert H(G(r,'show','HEAD:'+'apps/studio/src/r95_restore_imported_transform_tests.rs'))==H(safe(r/'apps/studio/src/r95_restore_imported_transform_tests.rs'))=='f2ca813692532d74e6c5e98daf170968a17455185dc745cd87aff59d3ce40a64'
 studio=safe(P/'studio/index.html');bb=a.binding.read_bytes();b=strict(bb)
 assert b['schema']=='tria-build-input-binding-v1'and b['kind']=='studio'and b['mode']=='fresh_build'and len(studio)<=8*1024*1024
 files=b['inputs']['files'];names=set(G(B,'ls-files','-z').decode().rstrip('\0').split('\0'));sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import input_snapshot
 assert input_snapshot(B,names,'studio')==b['inputs']
 for n,h in files.items():assert H(G(B,'show','HEAD:'+n))==H(safe(B/n))==h,n
 assert b['outputs']=={'dist/Tria-Studio.html':H(studio)}
 m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",studio);assert m
 with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as z:wasm=z.read(64*1024*1024+1)
 assert len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0'and H(wasm)==b['embedded_wasm_sha256']
 built={**pair(studio),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(files),'inputSha256':b['inputs']['sha256']};assert built==s['built']
 ob=a.origin.read_bytes();assert H(ob)==a.expected_origin_sha and pair(ob)==s['origin'];o=strict(ob)
 assert o['schema']=='tria-r96-studio-build-origin-v1'and o['source']=={'commit':bc,'tree':bt}and o['studio']==built
 if o['mode']=='reused_verified_main_pages':
  assert a.expect=='old'and o['compileOrigin']['runId']!=s['runId']and (bc,bt)==('d7da43f150bd43a88bb3b0325ce34152840814c6','db55b58e6f302ae1adfcb36ed650deeb72778d31')and o['compileOrigin']=={'runId':int('52600479290'),'attempt':1,'job':'build'}
 else:assert a.expect=='desired'and o['mode']=='fresh_for_observation'and o['compileOrigin']=={k:s[k]for k in('runId','attempt','job')}
 assert strict(a.expected_host.read_bytes())=={k:s[k]for k in('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
REGION='local-import-problem';MESSAGE='local-import-problem-message';RETRY='retry-local-import';DISMISS='dismiss-local-import';LABEL='Last local asset import problem'
LEFT='R75PairRed';RIGHT='R75PairBlue';BIN='R75Geometry.bin';GLB='r75-embedded.glb';EXT='r75-paired.gltf'
SCOPE_TEXT='Open one supported local asset, or a .gltf and its single named .bin companion together. Files stay local. URLs, folders and other sidecars are not supported.'
ACCEPT=['.bin','.exr','.glb','.gltf','.hdr','.obj','.otf','.ply','.ttf']
ERRORS={'missing':'Could not load asset: Choose the .gltf and its named .bin companion "R75Geometry.bin" together.','wrong':'Could not load asset: Choose the named .bin companion "R75Geometry.bin", not "wrong.bin".','short':'Could not load asset: Companion R75Geometry.bin: invalid asset: short external buffer'}
WIRES={BIN:{'bytes':78,'sha256':'e876dec40fd7f3b7991064d737a04605e414b5dc89869dfded688db4242fd22a'},GLB:{'bytes':1264,'sha256':'86056c2dc0245990b4bc6cb02f964f784f6405a10c31bb2eec57a426247c3004'},EXT:{'bytes':1180,'sha256':'030a145c192c96ce65ebbb3e697c10cb05315d543db137998843aa67258a1eb6'}}
ROWS=['local','selected','edited','anchor','missing','timeout','other-tab','export','cancel','wrong','paired','short','short-timeout','dismissed','final']
NO_GLB={'paired','short','short-timeout','dismissed'}
NO_BRANCH=NO_GLB|{'local','final'}
MESSAGES={'missing':ERRORS['missing'],'timeout':ERRORS['missing'],'other-tab':ERRORS['missing'],'export':ERRORS['missing'],'cancel':ERRORS['missing'],'wrong':ERRORS['wrong'],'short':ERRORS['short'],'short-timeout':ERRORS['short']}
STABLE=['scene','name','t','yaw','pitch','zoom','playing','busy','dragging','backend','engine','physical','staticExport','address','settings','direct','groupFrame','undo','redo','tree','parents','nativeName','picked','branch','translation','restoreNative','gizmo']
def num(x):assert type(x)in(int,float)and isfinite(x);return x
def vec(x,n):assert isinstance(x,list)and len(x)==n;return [num(v)for v in x]
def idval(x):assert type(x)is int and 0<x<2**53;return x
def ids(xs):assert len(xs)==2 and [idval(x)for x in xs]==sorted(set(xs));return xs
def glb_chunks(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON'and n%4==0 and 20+n+8<=len(b)
 j=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0'and z%4==0 and 28+n+z==len(b)
 data=b[28+n:];assert j['asset']['version']=='2.0'and not j.get('skins')and not j.get('animations')and len(j['buffers'])==1
 size=j['buffers'][0]['byteLength'];assert type(size)is int and 0<=len(data)-size<4 and not any(data[size:])
 return j,data
def decode(j,b,idx,width,types):
 assert type(idx)is int and 0<=idx<len(j['accessors']);a=j['accessors'][idx];v=j['bufferViews'][a['bufferView']]
 assert v['buffer']==0 and a['componentType']in types and a['type']==('SCALAR'if width==1 else f'VEC{width}')and not a.get('sparse')
 n=a['count'];assert type(n)is int and n>0
 fmt={5126:'f',5121:'B',5123:'H',5125:'I'}[a['componentType']];e=struct.calcsize('<'+fmt*width);stride=v.get('byteStride',e);start=v.get('byteOffset',0);off=start+a.get('byteOffset',0)
 assert stride>=e and 0<=start<=off and off+(n-1)*stride+e<=min(len(b),start+v['byteLength'])
 return [struct.unpack_from('<'+fmt*width,b,off+i*stride)for i in range(n)]
def authored_wires(root,d):
 raw=safe(root/TEST[-1]);q=strict(raw);assert pair(raw)==d['fixtureSource']and q['schema']=='tria-r96-admitted-r75-literal-wires-v1'and q['source']==TEST[0]and set(q['files'])==set(WIRES)
 wires={}
 for n,v in q['files'].items():
  b=base64.b64decode(v['base64'],validate=True);assert pair(b)=={k:v[k]for k in ('bytes','sha256')}==WIRES[n];wires[n]=b
 assert d['wires']==WIRES
 rs=safe(root/TEST[0]).decode();t=re.search(r'let template = r#"(.*?)"#;',rs).group(1)
 b=struct.pack('<18f3H',-.375,-.375,0,.375,-.375,0,0,.5,0,0,0,1,0,0,1,0,0,1,0,1,2)
 ext=t.replace('__URI__',',"uri":"R75Geometry.bin"').encode();j=t.replace('__URI__','').encode();j+=b' '*((-len(j))%4);pad=b+b'\0'*((-len(b))%4)
 glb=struct.pack('<4sIII4s',b'glTF',2,28+len(j)+len(pad),len(j),b'JSON')+j+struct.pack('<I4s',len(pad),b'BIN\0')+pad
 assert wires=={BIN:b,EXT:ext,GLB:glb};doc,data=glb_chunks(glb);assert data==pad and strict(ext)['buffers']==[{'byteLength':78,'uri':BIN}]
 return pair(raw)
def problem(s,want,message=None):
 assert s['notice']['role']=='status'and s['openDescribedBy']=='local-pair-import-scope'and s['scope']==SCOPE_TEXT
 q=s['target']
 if not want:exact(q,{'counts':[0,0,0,0],'group':None,'message':None,'retry':None,'dismiss':None});return
 visible=message is not None;exact(q['counts'],[1,1,1,1]);exact(q['group'],{'hidden':not visible,'visible':visible,'role':'region','label':LABEL,'live':None,'liveDescendants':0})
 exact(q['message'],{'text':message or '','role':None,'live':None})
 for b,label in ((q['retry'],'Choose files again'),(q['dismiss'],'Dismiss')):
  assert set(b)=={'tag','type','text','disabled','tabIndex','ariaDisabled','describedBy','visible'}
  assert b['tag']=='BUTTON'and b['type']=='button'and b['text']==label and b['disabled']is (not visible or s['busy'])and b['visible']is visible
  assert type(b['tabIndex'])is int and b['tabIndex']==(0 if visible and not s['busy']else -1)and b['ariaDisabled']==str(not visible or s['busy']).lower()and MESSAGE in b['describedBy'].split()
 if not visible:assert s['active']['id']not in (RETRY,DISMISS)
def healthy_pixels(b,w,h):
 assert type(w)is type(h)is int and w>0 and h>0 and len(b)==w*h*4 and any(b[i:i+4]!=b[:4]for i in range(0,len(b),4))
def data_ref(e,x,filename,seen,pixels=False):
 assert x is not None and x['file']==filename and filename not in seen
 b=safe(e/filename);seen.add(filename);assert pair(b)=={k:x[k]for k in ('bytes','sha256')}
 assert set(x)==({'file','bytes','sha256','w','h','serial'}if pixels else {'file','bytes','sha256'})
 return b
def treecheck(s,ids_,selected):
 assert s['scene']==10 and s['backend']=='CPU · Rust/WASM'and s['engine']=='cpu'and s['busy']is s['playing']is s['dragging']is False
 exact(s['tree'],[{'id':n,'name':name,'depth':0,'visible':True,'selected':i==selected}for i,(n,name) in enumerate(zip(ids_,(LEFT,RIGHT),strict=True))])
 exact(s['parents'],[{'nodeId':str(n),'parentId':None}for n in ids_]);assert [x['id']for x in s['hierarchy']]==ids_
 assert s['nativeName']==(LEFT if selected==0 else '') and s['picked']==(LEFT if selected==0 else '—')
 assert sum(x['tabIndex']==0 for x in s['hierarchy'])==1
def document(b,x):
 d=strict(b);assert d['version']=='1.0.0'and len(d['nodes'])==len(d['materials'])==len(d['meshes'])==2
 for i,(n,label,tx,col)in enumerate(zip(d['nodes'],(LEFT,RIGHT),(x,.625),([1,0,0,1],[0,0,1,1]),strict=True)):
  assert n['name']==label and vec(n['translation'],3)==[tx,0,0]and n['visible']is True
  m=d['materials'][i];assert m['unlit']is True and vec(m['base_color'],4)==col
 assert all(isfinite(v)for v in vec(d['camera']['eye'],3)+vec(d['camera']['target'],3));return d
def glb_author(b,x,branch=False):
 j,data=glb_chunks(b);expected=[LEFT]if branch else [LEFT,RIGHT];names=[n.get('name')for n in j['nodes']if 'mesh'in n]
 assert names==expected
 for index,label in enumerate(expected):
  n=next(n for n in j['nodes']if n.get('name')==label);assert vec(n['translation'],3)==[x if index==0 else .625,0,0]
  ps=j['meshes'][n['mesh']]['primitives'];assert len(ps)==1;p=ps[0]
  assert decode(j,data,p['attributes']['POSITION'],3,{5126})==[(-.375,-.375,0),(.375,-.375,0),(0,.5,0)]
  assert decode(j,data,p['attributes']['NORMAL'],3,{5126})==[(0,0,1)]*3 and decode(j,data,p['indices'],1,{5121,5123,5125})==[(0,),(1,),(2,)]
  mat=j['materials'][p['material']];assert 'KHR_materials_unlit'in mat.get('extensions',{}) and vec(mat['pbrMetallicRoughness']['baseColorFactor'],4)==([1,0,0,1]if index==0 else [0,0,1,1])
 if branch:assert len(j['nodes'])==1 and not j.get('extensions',{}).get('KHR_lights_punctual')
 return j,data
def compare_edit(a,b):
 x=document(a['document'],-.625);y=document(b['document'],-.25);y['nodes'][0]['translation']=x['nodes'][0]['translation'];exact(x,y)
 for k,branch in (('asset',False),('branch',True)):
  j,data=glb_author(a[k],-.625,branch);l,bb=glb_author(b[k],-.25,branch);assert data==bb
  n1=next(x for x in j['nodes']if x.get('name')==LEFT);n2=next(x for x in l['nodes']if x.get('name')==LEFT);n2['translation']=n1['translation'];exact(j,l)
 assert a['pixels']!=b['pixels']and a['hierarchy']==b['hierarchy']
def button(a,view,id,new=False):
 assert a['event']['activeId']is None or isinstance(a['event']['activeId'],str)
 assert a['id']==id and a['activation']==('keyboard'if view=='desktop'else'touch')and a['event']['id']==id and a['event']['trusted']is True
 assert type(a['event']['detail'])is int and (a['event']['detail']==0)==(view=='desktop')
 r=a['rect'];w,h=a['viewport'];assert type(w)is type(h)is int
 assert num(r['w'])>=44 and num(r['h'])>=(44 if new or view=='mobile'else 38)and r['x']>=-1 and r['y']>=-1 and r['x']+r['w']<=w+1 and r['y']+r['h']<=h+1 and a['scrollWidth']<=w+1 and a['centerHit']is True
 if view=='desktop':
  assert a['event']['activeId']==id
  f=a['focus'];assert f['id']==id and f['focusVisible']is f['documentHasFocus']is True and f['outlineStyle']!='none'and num(f['outlineWidth'])>=2
def chooser(a,view,id,selected):
 button(a['action'],view,id,id==RETRY);exact(a['input'],{'accept':ACCEPT,'multiple':True});exact(a['selected'],[{'name':n,'bytes':b}for n,b in selected]);assert type(a['chooserDelta'])is int and a['chooserDelta']==1
def no_focus_steal(a,s):
 x=a['beforeFilesFocus']['id'];assert s['active']['documentHasFocus']is True and s['active']['id']!='file'
 if x in ('open',RETRY):assert s['active']['id']==x
def stable(a,b):
 for k in STABLE:exact(a[k],b[k])
 exact([{k:v for k,v in x.items()if k!='tabIndex'}for x in a['hierarchy']],[{k:v for k,v in x.items()if k!='tabIndex'}for x in b['hierarchy']]);assert a['serial']==b['serial']
def verify(a,d):
 want=a.expect=='desired';assert d['schema']=='tria-r96-studio-import-recovery-v1'and d['scope']==SCOPE and d['targetPassed']is want and d['playwright']=='1.62.1'and isinstance(d['browser'],str)and d['browser']
 assert d['signals']=={'errors':[],'external':[],'http':[]};built=provenance(a,d);wire=authored_wires(a.test_source.resolve(),d)
 assert a.runner_exit.read_bytes()==(b'0\n'if want else b'1\n');E=a.evidence.resolve();seen=set();views=[]
 for l,(view,w,h)in zip(d['lanes'],VIEWS,strict=True):
  assert l['view']==view and (l['w'],l['h'])==(w,h)and l['want']is want and l['chooserCount']==7 and l['downloadCount']==1
  assert l['skip']['id']=='studio-skip-viewport'and l['skip']['focusVisible']is True
  problem(l['cold'],want);assert l['cold']['scene']==0;old=ids(l['ids']);fresh=ids(l['fresh']);last=ids(l['last']);assert old[-1]<fresh[0]<fresh[-1]<last[0]
  assert list(l['caps'])==ROWS;rows={};states={};lane_start=len(seen)
  for n in ROWS:
   r=l['caps'][n];s=r['state'];states[n]=s;assert s['physical']==[r['pixels']['w'],r['pixels']['h']]and r['pixels']['serial']==s['serial']
   assert s['staticExport']is (n not in NO_GLB);sel=None if n in NO_BRANCH else 0;treecheck(s,last if n=='final'else fresh if n in NO_GLB else old,sel)
   problem(s,want,MESSAGES.get(n));stem=view+'-'+n;raw={}
   for k,ext in [('pixels','rgba'),('document','json'),('hierarchy','tree.json'),('asset','glb'),('branch','branch.glb')]:
    if k=='asset'and n in NO_GLB or k=='branch'and n in NO_BRANCH:assert r[k] is None;raw[k]=None;continue
    raw[k]=data_ref(E,r[k],stem+'.'+ext,seen,k=='pixels')
   healthy_pixels(raw['pixels'],*s['physical']);exact(strict(raw['hierarchy']),{'tree':s['tree'],'parents':s['parents']})
   tx=-.25 if n=='edited'else -.625;document(raw['document'],tx)
   if raw['asset']:glb_author(raw['asset'],tx)
   if raw['branch']:glb_author(raw['branch'],tx,True)
   if sel is not None:
    exact(s['translation'],{'nodeId':str(old[0]),'translation':[tx,0,0]});exact(s['branch'],{'nodeId':str(old[0])})
   else:assert s['translation']is None;exact(s['branch'],{'nodeId':None})
   assert s['undo']is (n=='edited')and s['redo']is (n in ROWS[3:10])
   rows[n]=raw
  compare_edit(rows['selected'],rows['edited']);assert rows['anchor']==rows['selected']
  for n in ROWS[4:10]:stable(states['anchor'],states[n]);assert rows[n]==rows['anchor']
  for n in ('short','short-timeout','dismissed'):stable(states['paired'],states[n]);assert rows[n]==rows['paired']
  for n in ('paired','final'):
   assert all(rows['local'][k]==rows[n][k]for k in ('pixels','document'))
  assert rows['local']['asset']==rows['final']['asset'] and rows['selected']['asset']==rows['local']['asset'] and rows['selected']['document']==rows['local']['document']
  assert all(states[x]['serial']>states[y]['serial']for x,y in [('selected','local'),('edited','selected'),('anchor','edited'),('paired','wrong'),('final','dismissed')])
  for n,k in [('missing','missing'),('wrong','wrong'),('short','short')]:exact(states[n]['notice'],{'text':ERRORS[k],'hidden':False,'role':'status'})
  for n,k in [('timeout','missing'),('other-tab','missing'),('short-timeout','short'),('dismissed','short')]:exact(states[n]['notice'],{'text':ERRORS[k],'hidden':True,'role':'status'})
  assert states['other-tab']['tab']=='tab-inspector'and states['anchor']['tab']=='tab-tree'
  no=states['export']['notice'];assert no['hidden']is False and no['text'].startswith('Exported visible static GLB (')and no['text'].endswith(' B); not a full project.');exact(states['cancel']['notice'],no)
  actions=l['actions'];assert set(actions)=={'local','translate','undo','missing','export','cancel','wrong','paired','short','dismiss','final'}
  for name,ctl,files in [('local','open',[(GLB,1264)]),('missing','open',[(EXT,1180)]),('cancel',RETRY if want else 'open',[]),('wrong',RETRY if want else 'open',[(EXT,1180),('wrong.bin',78)]),('paired',RETRY if want else 'open',[(EXT,1180),(BIN,78)]),('short','open',[(EXT,1180),(BIN,77)]),('final','open',[(GLB,1264)])]:chooser(actions[name],view,ctl,files)
  for name in ('missing','cancel','wrong','short'):no_focus_steal(actions[name],states[name])
  t=actions['translate'];assert t['id']=='local-position-x'and t['events']and all(x['id']==t['id']and x['trusted']is True for x in t['events'])and t['events'][-1]['value']=='-0.25'
  button(t['action'],view,'apply-local-translation',True);button(actions['undo'],view,'undo-edit',True);button(actions['export'],view,'export-glb')
  if want:
   button(actions['dismiss'],view,DISMISS,True)
   if actions['paired']['beforeFilesFocus']['id']==RETRY:assert states['paired']['active']['id']=='open'
   if actions['dismiss']['event']['activeId']==DISMISS:assert states['dismissed']['active']['id']=='open'
  else:assert actions['dismiss']is None
  dl=l['download'];assert dl['filename']=='Tria-Studio-local-asset.glb'and dl['file']==view+'-whole.download.glb'and dl['file']not in seen;seen.add(dl['file']);b=safe(E/dl['file']);assert pair(b)=={k:dl[k]for k in ('bytes','sha256')}and b==rows['anchor']['asset']
  assert len(seen)-lane_start==66
  views.append({'view':view,'actualTarget':want,'nativeIds':old,'freshPairIds':fresh,'freshFinalIds':last,'rawFiles':66,'actualChoosers':7,'actualDownloads':1,'atomicFailedLoads':3,'actualNoticeTimeouts':2,'oldHealthyWholeExportAndHistory':True,'rawAtomicSceneAndBranch':True,'desiredRetryDismiss':want})
 for n,(view,w,h)in zip(d['noJs'],VIEWS,strict=True):
  assert n['view']==view and (n['w'],n['h'])==(w,h)and n['skipHidden']is True and n['noscript']
  exact(n['counts'],[int(want)]*4);exact(n['hidden'],[True]*4)
 assert len(seen)==132 and {p.name for p in E.iterdir() if p.is_file()or p.is_symlink()}==seen and all(p.is_file()and not p.is_symlink()for p in E.iterdir())
 return {'classification':'observed_persistent_local_import_recovery'if want else'observed_missing_persistent_import_recovery','scope':SCOPE,'source':d['source'],'raw':pair(a.raw.read_bytes()),'studio':built,'fixtureSource':wire,'wires':WIRES,'actualTargetLanes':2 if want else 0,'views':views,'browserEvidenceFiles':132,'noJs':2,'allExact':True}
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'));p.add_argument('--raw',type=Path);p.add_argument('--runner-exit',type=Path);p.add_argument('--test-source',type=Path);p.add_argument('--build-source',type=Path);p.add_argument('--pages',type=Path);p.add_argument('--binding',type=Path);p.add_argument('--origin',type=Path);p.add_argument('--expected-origin-sha');p.add_argument('--expected-host',type=Path);p.add_argument('--evidence',type=Path)
 a=p.parse_args()
 if a.self_test:
  b=struct.pack('<18f3H',-.375,-.375,0,.375,-.375,0,0,.5,0,0,0,1,0,0,1,0,0,1,0,1,2);assert pair(b)==WIRES[BIN]
  for x in (False,True,-1,0,2**53):
   try:idval(x)
   except AssertionError:pass
   else:raise AssertionError(x)
  print('R96 parser-only: exact authored paired-wire binary and unsafe IDs; no browser or product claim.');return
 assert a.expect and all(getattr(a,k)for k in ('raw','runner_exit','test_source','build_source','pages','binding','origin','expected_origin_sha','expected_host','evidence'))
 d=strict(a.raw.read_bytes());print(json.dumps(verify(a,d),sort_keys=True,indent=2))
if __name__=='__main__':main()
