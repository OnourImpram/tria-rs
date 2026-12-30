"""R97 current-only R100 retired-selection contract, preserving the complete original raw evidence gate. No runtime in verifier."""
from pathlib import Path
from hashlib import sha256
from math import isfinite,sin,cos,pi
import argparse,base64,gzip,json,re,struct,subprocess,sys,io
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual read-only history preview of native next Undo/Redo category and bounded counts; real previous edit, scene, camera and export controls'
REDO_SELECTION_CONTRACT='r100-retired-selection-cleared-v1'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria-extras/src/history.rs')
TEST=('apps/studio/src/r97_history_preview_tests.rs','scripts/r97-studio-history-preview/browser.cjs','scripts/r97-studio-history-preview/verify-history-preview.py','scripts/r97-studio-history-preview/fixtures.json','scripts/r97-studio-history-preview/browser-r100.cjs','scripts/r97-studio-history-preview/verify-history-preview-r100.py')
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
 for r in(T,B):assert H(G(r,'show','HEAD:'+'scripts/r96-studio-import-recovery/browser.cjs'))==H(safe(r/'scripts/r96-studio-import-recovery/browser.cjs'))=='60538680d57506ae8b035198285ef61e4b0d86509c6227b8577f4778407165b5'
 for r in(T,B):assert H(G(r,'show','HEAD:'+'scripts/r96-studio-import-recovery/verify-recovery.py'))==H(safe(r/'scripts/r96-studio-import-recovery/verify-recovery.py'))=='5b4407ce7f907f0ea3b0f4974f43d60b56c44f0bcf6a985e175b513862a6f3be'
 for r in(T,B):assert H(G(r,'show','HEAD:'+'scripts/r96-studio-import-recovery/fixtures.json'))==H(safe(r/'scripts/r96-studio-import-recovery/fixtures.json'))=='519dc019cf78967dde6b6c77798138fae91778a81b4595e8306093e3edabcf48'
 for r in(T,B):assert H(G(r,'show','HEAD:'+'scripts/r71-studio-edit-actions/edit-actions-browser.cjs'))==H(safe(r/'scripts/r71-studio-edit-actions/edit-actions-browser.cjs'))=='2b5e2c4229fe719ed3f87e3db25e0a6f8c608997537ea08202a6cd9f6c09afd1'
 for r in(T,B):assert H(G(r,'show','HEAD:'+'scripts/r71-studio-edit-actions/verify-edit-actions.py'))==H(safe(r/'scripts/r71-studio-edit-actions/verify-edit-actions.py'))=='c3493076718187499739cac397ce6ab8e11a7feecc1e5e4593d56cddc49b506f'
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
 assert o['schema']=='tria-r97-studio-build-origin-v1'and o['source']=={'commit':bc,'tree':bt}and o['studio']==built
 assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k]for k in ('runId','attempt','job')}
 assert (tc,tt)==(bc,bt) and s['job']=='build'
 assert strict(a.expected_host.read_bytes())=={k:s[k]for k in('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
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
def healthy_pixels(b,w,h):
 assert type(w)is type(h)is int and w>0 and h>0 and len(b)==w*h*4 and any(b[i:i+4]!=b[:4]for i in range(0,len(b),4))
def data_ref(e,x,filename,seen,pixels=False):
 assert x is not None and x['file']==filename and filename not in seen
 b=safe(e/filename);seen.add(filename);assert pair(b)=={k:x[k]for k in ('bytes','sha256')}
 assert set(x)==({'file','bytes','sha256','w','h','serial'}if pixels else {'file','bytes','sha256'})
 return b
STATUS='scene-edit-history-preview'
LEFT,RIGHT,RENAMED='R97Left','R97Right','R97LeftEdited'
ASSET='r97-history-preview.glb'
WIRE={'bytes':1312,'sha256':'23576a53471003330b7c8d57830d3fe0e49e18f5887b1cea3c8fce298e26c70f'}
BIN=struct.pack('<18f3H',-.375,-.375,0,.375,-.375,0,0,.5,0,0,0,1,0,0,1,0,0,1,0,1,2)
LABELS={'transform':'Edit transform','rename':'Rename node','visibility':'Change visibility','material':'Edit material','hide_subtree':'Hide subtree','batch':'Grouped edit'}
# Independent expected committed stacks. A top is not a reconstruction from observed actions.
BROWSER=[
 ('builtin',0,0,None,None),('local',0,0,None,None),('selected',0,0,None,None),('draft',0,0,None,None),
 ('translated',1,0,'transform',None),('renamed',2,0,'rename',None),('right-selected',2,0,'rename',None),
 ('hidden',3,0,'visibility',None),('left-again',3,0,'visibility',None),('material',4,0,'material',None),
 ('undo-material',3,1,'visibility','material'),('undo-visibility',2,2,'rename','visibility'),
 ('redo-visibility',3,1,'visibility','material'),('undo-before-branch',2,2,'rename','visibility'),
 ('framed',2,2,'rename','visibility'),('returned',2,2,'rename','visibility'),('override-on',2,2,'rename','visibility'),('override-off',2,2,'rename','visibility'),('readback',2,2,'rename','visibility'),('tab-only',2,2,'rename','visibility'),('exported',2,2,'rename','visibility'),
 ('cancelled',2,2,'rename','visibility'),('rejected',2,2,'rename','visibility'),('denied',2,2,'rename','visibility'),
 ('unchanged-draft',2,2,'rename','visibility'),('unchanged-apply',2,2,'rename','visibility'),
 ('branch',3,0,'transform',None),('empty-redo',3,0,'transform',None),('tombstone',4,0,'hide_subtree',None),
 ('undo-tombstone-cleared',3,1,'transform','hide_subtree'),('undo-tombstone',3,1,'transform','hide_subtree'),
 ('undo-branch',2,2,'rename','transform'),('undo-name',1,3,'transform','rename'),('undo-all',0,4,None,'transform'),
 ('empty-undo',0,4,None,'transform'),('redo-translate',1,3,'transform','rename'),('redo-name',2,2,'rename','transform'),
 ('redo-branch',3,1,'transform','hide_subtree'),('redo-tombstone',4,0,'hide_subtree',None),
 ('fresh',0,0,None,None),('fresh-selected',0,0,None,None),('gizmo-ready',0,0,None,None),
 ('gizmo-held',0,0,None,None),('gizmo-cancelled',0,0,None,None),('gizmo-hidden',0,0,None,None),
 ('gizmo-ready2',0,0,None,None),('gizmo-held2',0,0,None,None),('gizmo-committed',1,0,'transform',None),
 ('gizmo-hidden2',1,0,'transform',None),('gizmo-undone',0,1,None,'transform'),('switched',0,0,None,None)]
NATIVE_ROWS=[
 ('initial',0,0),('translated',1,0),('named',2,0),('hidden',3,0),('material',4,0),('undo-material',3,1),
 ('undo-visibility',2,2),('redo-visibility',3,1),('undo-before-branch',2,2),('read-only',2,2),
 ('branch',3,0),('empty-redo',3,0),('tombstone',4,0),('undo-tombstone',3,1),('undo-branch',2,2),
 ('undo-name',1,3),('undo-all',0,4),('empty-undo',0,4),('redo-translate',1,3),('redo-name',2,2),
 ('redo-branch',3,1),('redo-tombstone',4,0),('fresh',0,0)]
NO_GLB={'builtin','switched'}
NO_BRANCH=NO_GLB|{'local','hidden','tombstone','undo-tombstone-cleared','redo-tombstone','fresh','gizmo-held','gizmo-held2'}
FRESH={'fresh','fresh-selected','gizmo-ready','gizmo-held','gizmo-cancelled','gizmo-hidden','gizmo-ready2','gizmo-held2','gizmo-committed','gizmo-hidden2','gizmo-undone'}
TOMBS={'tombstone','redo-tombstone'}
HIDDEN_RIGHT={'hidden','left-again','material','undo-material','redo-visibility'}
BRANCH={'branch','empty-redo','undo-tombstone-cleared','undo-tombstone','redo-branch'}
ANCHOR={'renamed','right-selected','hidden','left-again','material','undo-material','undo-visibility','redo-visibility','undo-before-branch','framed','returned','override-on','override-off','readback','tab-only','exported','cancelled','rejected','denied','unchanged-draft','unchanged-apply','undo-branch','redo-name'}
ORIGINAL={'local','selected','draft','undo-all','empty-undo','fresh','fresh-selected','gizmo-ready','gizmo-cancelled','gizmo-hidden','gizmo-ready2','gizmo-undone'}
RAW_KEYS=('pixels','document','hierarchy','asset','branch')
PIXELS={'bytes','sha256','file','w','h','serial'}
EDITS={'translated':'apply-local-translation','renamed':'apply-node-name','hidden':'toggle-local-visibility','material':'apply-authored-roughness',
 'branch':'apply-local-translation','frame':'frame-selected','returned':'return-previous-view','tombstone':'hide-selected','show':'gizmo-visible','hide':'gizmo-visible','show2':'gizmo-visible','hide2':'gizmo-visible','noop':'apply-local-translation','emptyRedo':'redo-edit','emptyUndo':'undo-edit'}
UNDO=['undo-material','undo-visibility','undo-before-branch','undo-tombstone-cleared','undo-branch','undo-name','undo-all','gizmo-undone']
REDO=['redo-visibility','redo-translate','redo-name','redo-branch','redo-tombstone']
PASSIVE=['readback','tab-only','exported','cancelled','rejected','denied','unchanged-draft','unchanged-apply']
STABLE=('scene','t','yaw','pitch','zoom','playing','busy','dragging','backend','engine','physical','staticExport','address','settings','materialOverride','undo','redo','tree','parents','nativeName','picked','legacy','gizmo')
def check_preview(x):
 assert set(x)=={'undoCount','redoCount','nextUndo','nextRedo'}
 for count,next_ in (('undoCount','nextUndo'),('redoCount','nextRedo')):
  assert type(x[count])is int and 0<=x[count]<=256
  assert (x[next_]is None)if x[count]==0 else (type(x[next_])is str and x[next_]in LABELS)
 return x
def expected(u,r,nu,nr):return check_preview(dict(undoCount=u,redoCount=r,nextUndo=nu,nextRedo=nr))
def preview_text(x):return f"Undo ({x['undoCount']}): {LABELS.get(x['nextUndo'],'None')}. Redo ({x['redoCount']}): {LABELS.get(x['nextRedo'],'None')}."
def status(s,want,x):
 assert s['undo']is (x['undoCount']>0)and s['redo']is (x['redoCount']>0)and s['notice']['role']=='status'
 assert len(s['buttons'])==3
 for b,i,txt in zip(s['buttons'],('hide-selected','undo-edit','redo-edit'),('Hide selected (undoable)','Undo','Redo'),strict=True):
  assert set(b)=={'id','text','describedBy','ariaDisabled','disabled','tabIndex'}
  exact({k:b[k]for k in ('id','text','describedBy','disabled','tabIndex')},{'id':i,'text':txt,'describedBy':'scene-edit-help','disabled':False,'tabIndex':0})
 assert s['buttons'][0]['ariaDisabled']==str(not any(n['selected']for n in s['tree'])).lower()
 assert s['buttons'][1]['ariaDisabled']==str(x['undoCount']==0).lower()and s['buttons'][2]['ariaDisabled']==str(x['redoCount']==0).lower()
 q=s['target']
 if not want:exact(q,dict(count=0,method=False,preview=None,allReadbacks=None,region=None));return
 assert set(q)=={'count','method','preview','allReadbacks','region'};assert type(q['count'])is int and q['count']==1 and q['method']is True
 exact(check_preview(q['preview']),x)
 reads=q['allReadbacks'];assert len(reads)==4 and all(type(v)is str and v==reads[0]for v in reads)
 for v in reads:exact(check_preview(strict(v)),x)
 exact(q['region'],dict(tag='P',role='status',live='polite',atomic='true',hidden=False,visible=s['tab']=='tab-tree',tabIndex=-1,containsInteractive=0,parent='scene-edit-actions',afterButtons=True,text=preview_text(x)))
 assert s['active']['id']!=STATUS
def authored(root,d):
 f=safe(root/'scripts/r97-studio-history-preview/fixtures.json');q=strict(f);assert pair(f)==d['fixtureSource']and q['schema']=='tria-r97-history-preview-authored-wire-v1'
 assert q['triangleBinary']==pair(BIN)=={'bytes':78,'sha256':'e876dec40fd7f3b7991064d737a04605e414b5dc89869dfded688db4242fd22a'}
 wire=base64.b64decode(q['wire']['base64'],validate=True);assert pair(wire)==d['wire']==WIRE=={k:q['wire'][k]for k in ('bytes','sha256')}
 rust=safe(root/TEST[0]).decode();j=re.search(r'const JSON: &str = r#"(.*?)"#;',rust).group(1).encode();j+=b' '*((-len(j))%4);buf=BIN+b'\0'*((-len(BIN))%4)
 assert wire==struct.pack('<4sIII4s',b'glTF',2,28+len(j)+len(buf),len(j),b'JSON')+j+struct.pack('<I4s',len(buf),b'BIN\0')+buf
 assert glb_chunks(wire)==(strict(j),buf);return wire
def tree(s,ns,tx,visible=True,tomb=False,selected=0):
 # raw hierarchy ID / selection is authoritative; a re-tombstoned chosen node can remain a legacy name but has no visible row or branch.
 rows=[] if tomb else [{'id':ns[0],'name':tx,'depth':0,'visible':True,'selected':selected==0}]
 rows.append({'id':ns[1],'name':RIGHT,'depth':0,'visible':visible,'selected':selected==1})
 exact(s['tree'],rows);exact(s['parents'],[{'nodeId':str(n['id']),'parentId':None}for n in rows])
 return rows
def doc_author(b,label,tx,visible=True,roughness=.5,tomb=False,right=True):
 d=strict(b);assert d['version']=='1.0.0'and len(d['nodes'])==2
 assert [n['name']for n in d['nodes']]==[label,RIGHT];a,z=d['nodes']
 for n,t in ((a,tx),(z,[.625,0,0])):
  assert vec(n['translation'],3)==t;assert vec(n['rotation'],4)==[0,0,0,1]and vec(n['scale'],3)==[1,1,1]and n['parent']is None
 assert a['visible']is (not tomb)and z['visible']is visible
 for n,col,r,omitted in ((a,[.75,.25,.125,1],roughness,tomb),(z,[.125,.25,.75,1],.5,not right)):
  if omitted:assert n['material']is None;continue
  i=n['material'];assert type(i)is int and 0<=i<len(d['materials']);m=d['materials'][i]
  assert m['unlit']is False and vec(m['base_color'],4)==col and num(m['metallic'])==0 and num(m['roughness'])==r
 for k in ('eye','target','up'):vec(d['camera'][k],3)
 return d
def glb_author(b,label,tx,visible=True,roughness=.5,tomb=False,branch=None):
 j,data=glb_chunks(b);wanted=[(label,tx,[.75,.25,.125,1],roughness)]if not tomb and branch!=1 else []
 if visible and branch!=0:wanted.append((RIGHT,[.625,0,0],[.125,.25,.75,1],.5))
 assert [n.get('name')for n in j['nodes']if 'mesh'in n]==[v[0]for v in wanted]
 for name,t,col,r in wanted:
  n=next(n for n in j['nodes']if n.get('name')==name);assert vec(n['translation'],3)==t
  assert vec(n.get('rotation',[0,0,0,1]),4)==[0,0,0,1]and vec(n.get('scale',[1,1,1]),3)==[1,1,1]
  ps=j['meshes'][n['mesh']]['primitives'];assert len(ps)==1;p=ps[0]
  assert decode(j,data,p['attributes']['POSITION'],3,{5126})==[(-.375,-.375,0),(.375,-.375,0),(0,.5,0)]
  assert decode(j,data,p['attributes']['NORMAL'],3,{5126})==[(0,0,1)]*3 and decode(j,data,p['indices'],1,{5121,5123,5125})==[(0,),(1,),(2,)]
  m=j['materials'][p['material']];assert m.get('doubleSided',False)is False and 'KHR_materials_unlit'not in m.get('extensions',{})
  pbr=m['pbrMetallicRoughness'];assert vec(pbr['baseColorFactor'],4)==col and num(pbr['metallicFactor'])==0 and num(pbr['roughnessFactor'])==r
 if branch is not None:assert len(j['nodes'])==1 and not j.get('extensions',{}).get('KHR_lights_punctual')
 else:assert len(j['nodes'])==len(wanted)+1 and j['nodes'][-1]['name']=='sun'
 return j,data
def pose(n,raw,native=False):
 if native:
  ren=n not in ('initial','translated','undo-name','undo-all','empty-undo','redo-translate','fresh')
  x=-.25 if n in ('branch','empty-redo','tombstone','undo-tombstone','redo-branch','redo-tombstone') else -.625 if n in ('initial','undo-all','empty-undo','fresh') else -.375
  hid=n in ('hidden','material','undo-material','redo-visibility');tomb=n in TOMBS
 else:
  ren=n in ANCHOR|BRANCH|TOMBS
  x=-.25 if n in BRANCH|TOMBS else -.625 if n in ORIGINAL else -.375
  hid=n in HIDDEN_RIGHT;tomb=n in TOMBS
 if not native and n in ('gizmo-held','gizmo-held2','gizmo-committed','gizmo-hidden2'):
  t=vec(strict(raw['document'])['nodes'][0]['translation'],3);assert t[0]==-.625 and t[2]==0 and t[1]!=0
 else:t=[x,0,0]
 return (RENAMED if ren else LEFT,t,not hid,.75 if n=='material'else .5,tomb)
def equal_rows(a,b,keys=RAW_KEYS):
 for k in keys:assert a[k]==b[k],k
def same_doc_edit(a,b,key,old,new,material=False):
 x,y=strict(a),strict(b)
 if material:
  i=x['nodes'][0]['material'];assert type(i)is int and y['nodes'][0]['material']==i
  p,q=x['materials'][i],y['materials'][i]
 else:p,q=x['nodes'][0],y['nodes'][0]
 if isinstance(old,list):assert vec(p[key],len(old))==old and vec(q[key],len(new))==new
 elif type(old)in(int,float):assert num(p[key])==old and num(q[key])==new
 else:exact(p[key],old);exact(q[key],new)
 q[key]=p[key];exact(x,y)
def same_glb_edit(a,b,key,old,new,material=False):
 x,xb=glb_chunks(a);y,yb=glb_chunks(b);assert xb==yb
 if material:
  p,q=x['materials'][x['meshes'][x['nodes'][0]['mesh']]['primitives'][0]['material']]['pbrMetallicRoughness'],y['materials'][y['meshes'][y['nodes'][0]['mesh']]['primitives'][0]['material']]['pbrMetallicRoughness']
 else:p,q=x['nodes'][0],y['nodes'][0]
 if isinstance(old,list):assert vec(p[key],len(old))==old and vec(q[key],len(new))==new
 elif type(old)in(int,float):assert num(p[key])==old and num(q[key])==new
 else:exact(p[key],old);exact(q[key],new)
 q[key]=p[key];exact(x,y)
def typed_ids(values):
 assert isinstance(values,list)and len(values)==2 and all(type(n)is int and 0<n<2**53 for n in values)and values[0]<values[1]
 return values
def native(a,wire):
 E=a.native_evidence.resolve();log=a.native_log.read_text();rows={};inventory={'authored.glb'};assert safe(E/'authored.glb')==wire
 # Cargo can print a literal announced test prefix before its first nocapture marker.
 records=[]
 for line in log.splitlines():
  marker=re.search(r'R97_HISTORY_NATIVE ([a-z-]+) (\d+) (\d+)$',line)
  if marker:
   prefix=line[:marker.start()];assert not prefix or (not records and prefix=='test r97_history_preview_tests::r97_native_existing_history_reference_exact_scene_and_undo_redo ... '),prefix
   records.append((marker[1],int(marker[2]),int(marker[3])))
 assert records==NATIVE_ROWS
 assert log.count('R97_HISTORY_NATIVE_CAP coalesced=1 batch=1 cap=2 rejected=1 reset=0')==1
 assert re.search(r'test result: ok\. 2 passed; 0 failed;',log)
 m=re.findall(r'R97_HISTORY_NATIVE_IDS (\d+) (\d+) (\d+) (\d+)$',log,re.M);assert len(m)==1
 i=list(map(int,m[0]));orig=typed_ids(i[:2]);fresh=typed_ids(i[2:]);assert orig[1]<fresh[0]
 for n,*_ in NATIVE_ROWS:
  r={k:safe(E/(n+'.'+ext)) for k,ext in zip(RAW_KEYS[:4],('rgba','json','tree.json','glb'),strict=True)}
  inventory|={n+'.'+ext for ext in ('rgba','json','tree.json','glb')};healthy_pixels(r['pixels'],128,96)
  label,tx,vis,rough,tomb=pose(n,r,True);doc_author(r['document'],label,tx,vis,rough,tomb);glb_author(r['asset'],label,tx,vis,rough,tomb)
  tree(strict(r['hierarchy']),fresh if n=='fresh'else orig,label,vis,tomb,None if tomb else 0);rows[n]=r
 assert {p.name for p in E.iterdir()}==inventory
 pairs={'undo-material':'hidden','undo-visibility':'named','redo-visibility':'hidden','undo-before-branch':'named','read-only':'named','empty-redo':'branch','undo-tombstone':'branch','undo-branch':'named','undo-name':'translated','undo-all':'initial','empty-undo':'initial','redo-translate':'translated','redo-name':'named','redo-branch':'branch','redo-tombstone':'tombstone'}
 for n,p in pairs.items():equal_rows(rows[n],rows[p],RAW_KEYS[:4])
 equal_rows(rows['fresh'],rows['initial'],('pixels','document','asset'))
 for r,s,k,old,new,m in (('initial','translated','translation',[-.625,0,0],[-.375,0,0],False),('translated','named','name',LEFT,RENAMED,False),('hidden','material','roughness',.5,.75,True),('named','branch','translation',[-.375,0,0],[-.25,0,0],False)):
  same_doc_edit(rows[r]['document'],rows[s]['document'],k,old,new,m);same_glb_edit(rows[r]['asset'],rows[s]['asset'],'roughnessFactor'if m else k,old,new,m)
 assert rows['initial']['pixels']!=rows['translated']['pixels']and rows['translated']['pixels']==rows['named']['pixels']and rows['named']['pixels']!=rows['hidden']['pixels']
 return {'rows':len(rows),'rawFiles':len(inventory),'ids':orig,'freshIds':fresh,'boundedBatchCoalesceAndFailure':True,'raw':{n:pair(safe(E/n))for n in sorted(inventory)}}

def focus_target(a,id,w,h):
 assert a['id']==id and a['focusVisible']is a['documentHasFocus']is True and a['outlineStyle']!='none'and num(a['outlineWidth'])>=2
 assert a['viewport']==[w,h]and num(a['scrollWidth'])<=w+1
def rect(v,w,h):
 x,y,dx,dy=[num(v[k])for k in ('x','y','w','h')];assert dx>=44 and dy>=44 and x>=-1 and y>=-1 and x+dx<=w+1 and y+dy<=h+1
def button(a,view,w,h,id,render=True):
 assert a['id']==id and a['activation']==('keyboard'if view=='desktop'else'touch')and a['centerHit']is True
 e=a['event'];assert e['id']==id and e['trusted']is True and type(e['detail'])is int and (e['detail']==0)==(view=='desktop')
 rect(a['rect'],w,h)
 if view=='desktop':focus_target(a['beforeFocus'],id,w,h);exact(a['beforeFocus']['rect'],a['rect'])
 assert type(a['serialBefore'])is type(a['serialAfter'])is int and (a['serialAfter']>a['serialBefore']if render else a['serialAfter']==a['serialBefore'])
def draft(ds,fields,vals):
 assert len(ds)==len(fields)==len(vals)
 for q,id,v in zip(ds,fields,vals,strict=True):
  assert q['id']==id and q['value']==v and type(q['serial'])is int
  assert num(q['rect']['w'])>=44 and num(q['rect']['h'])>=44 and q['events'] and all(e['id']==id and e['trusted']is True for e in q['events'])and q['events'][-1]['value']==v
def action_map(acts,view,w,h,ids_,fresh,rows,states):
 assert set(acts)=={'load','left','draft','translated','renamed','right','hidden','leftAgain','material',*UNDO,*REDO,'frame','returned','overrideOn','overrideOff','tabOrder','cancelled','rejected','deny','noopDraft','noop','branch','emptyRedo','tombstone','reselected','emptyUndo','fresh','freshLeft','show','cancelGesture','hide','show2','commitGesture','hide2'}
 for n,id in EDITS.items():
  q=acts[n];button(q['action']if 'action'in q else q,view,w,h,id,n not in ('renamed','noop','emptyRedo','emptyUndo'))
 for n in UNDO:button(acts[n],view,w,h,'undo-edit')
 for n in REDO:button(acts[n],view,w,h,'redo-edit')
 fields=['local-position-x','local-position-y','local-position-z']
 draft(acts['draft'],fields,['-0.375','0','0']);draft(acts['noopDraft'],fields,['-0.375','0','0']);draft(acts['branch']['draft'],fields,['-0.25','0','0'])
 draft(acts['renamed']['draft'],['node-name'],[RENAMED]);draft(acts['material']['draft'],['authored-roughness'],['0.75'])
 for n,index,name,ns in [('left',0,LEFT,ids_),('right',1,RIGHT,ids_),('leftAgain',0,RENAMED,ids_),('reselected',0,RENAMED,ids_),('freshLeft',0,LEFT,fresh)]:
  q=acts[n];assert type(q['id'])is int and q['id']==ns[index]and q['index']==index and q['name']==name and q['activation']==('keyboard'if view=='desktop'else'touch')
  if view=='desktop':assert q['focus']['nodeId']==ns[index]and q['focus']['documentHasFocus']is q['focus']['focusVisible']is True
 for n,files in [('load',[{'name':ASSET,'bytes':WIRE['bytes']}]),('fresh',[{'name':ASSET,'bytes':WIRE['bytes']}]),('cancelled',[]),('rejected',[{'name':'r97-invalid.glb','bytes':11}])]:
  q=acts[n];exact(q['files'],files);assert q['event']['id']=='open'and q['event']['trusted']is True and type(q['event']['detail'])is int and (q['event']['detail']==0)==(view=='desktop')
 assert acts['deny']['result']is False;exact(acts['deny']['before'],states['cancelled']['legacy']['translation'])
 for n,enabled in (('overrideOn',True),('overrideOff',False)):
  q=acts[n];assert q['enabled']is enabled and q['activation']==('keyboard'if view=='desktop'else'touch') and len(q['events'])==1 and q['events'][0]['id']=='mat-enable'and q['events'][0]['trusted']is True and type(q['beforeSerial'])is type(q['afterSerial'])is int and q['afterSerial']>q['beforeSerial']
 focus_target(acts['tabOrder']['next'],'redo-edit',w,h);focus_target(acts['tabOrder']['find'],'hierarchy-find',w,h)
 for n,held,end,ready,commit in [('cancelGesture','gizmo-held','gizmo-cancelled','gizmo-ready',False),('commitGesture','gizmo-held2','gizmo-committed','gizmo-ready2',True)]:
  q=acts[n];ptr='mouse'if view=='desktop'else'touch';owner=idval(q['owner'])
  assert q['captureAtStart']is q['heldCapture']is True and q['captureAfter']is False and q['pointerType']==ptr and q['end']==('commit'if commit else 'Escape'if view=='desktop'else'touchCancel')
  assert q['points']['hits']==['CANVAS','CANVAS']and q['points']['viewport']==[w,h]
  events=q['events'];assert all(e['trusted']is True and e['pointerType']==ptr and e['id']==owner for e in events)
  for kind in ('pointerdown','pointermove','gotpointercapture','lostpointercapture','pointerup'if commit or view=='desktop'else'pointercancel'):
   assert any(e['type']==kind for e in events),kind
  assert q['down']in events and q['down']['type']=='pointerdown'and q['down']['target']=='CANVAS'
  assert states[held]['dragging']is True and states[end]['dragging']is states[ready]['dragging']is False
  assert rows[held]['asset']!=rows[ready]['asset']
  if commit:assert rows[end]['asset']!=rows[ready]['asset']
  else:equal_rows(rows[end],rows[ready],('document','hierarchy','asset','branch'))
def stable(a,b):
 for k in STABLE:exact(a[k],b[k])
 exact([{k:v for k,v in r.items()if k!='tabIndex'}for r in a['hierarchy']],[{k:v for k,v in r.items()if k!='tabIndex'}for r in b['hierarchy']])
 assert a['serial']==b['serial']
def browser_lane(l,view,w,h,want,E,seen):
 assert l['view']==view and l['w']==w and l['h']==h and l['want']is want
 assert l['skip']['id']=='studio-skip-viewport'and l['skip']['focusVisible']is l['skip']['documentHasFocus']is True
 ids_=typed_ids(l['ids']);fresh=typed_ids(l['freshIds']);assert ids_[1]<fresh[0]
 rows={};states={};start=len(seen)
 assert list(l['caps'])==[n for n,*_ in BROWSER]
 for n,u,r,nu,nr in BROWSER:
  q=l['caps'][n];assert set(q)=={'state',*RAW_KEYS};s=q['state'];status(s,want,expected(u,r,nu,nr));states[n]=s
  assert s['backend']=='CPU · Rust/WASM'and s['engine']=='cpu'and s['busy']is s['playing']is False
  assert s['physical']==[q['pixels']['w'],q['pixels']['h']]and s['serial']==q['pixels']['serial']and type(s['serial'])is int and s['serial']>0
  assert s['dragging']is (n in ('gizmo-held','gizmo-held2'))
  assert s['staticExport']is (n not in NO_GLB)
  raw={};stem=view+'-'+n
  for k,ext in zip(RAW_KEYS,('rgba','json','tree.json','glb','branch.glb'),strict=True):
   if (k=='asset'and n in NO_GLB)or(k=='branch'and n in NO_BRANCH):assert q[k]is None;raw[k]=None
   else:raw[k]=data_ref(E,q[k],stem+'.'+ext,seen,k=='pixels')
  rows[n]=raw;healthy_pixels(raw['pixels'],*s['physical']);exact(strict(raw['hierarchy']),dict(tree=s['tree'],parents=s['parents']))
  assert len(s['hierarchy'])==len(s['tree'])and sum(x['tabIndex']==0 for x in s['hierarchy'])==1
  for x,t in zip(s['hierarchy'],s['tree'],strict=True):
   assert type(x['id'])is int and x['id']==t['id']and x['hidden']is False and x['selected']==str(t['selected']).lower()
  if n in NO_GLB:
   assert s['scene']==0 and s['legacy']['branch']['nodeId']is None and strict(raw['document'])['version']=='1.0.0';continue
  assert s['scene']==10 and s['address']==states['local']['address']
  ns=fresh if n in FRESH else ids_;label,tx,vis,rough,tomb=pose(n,raw)
  selected=(None if n in ('local','tombstone','undo-tombstone-cleared','redo-tombstone','fresh')else 1 if n in ('right-selected','hidden')else 0)
  tree(s,ns,label,vis,tomb,selected);doc_author(raw['document'],label,tx,vis,rough,tomb);glb_author(raw['asset'],label,tx,vis,rough,tomb)
  selected_name=label if selected==0 else RIGHT if selected==1 else ''
  if n=='redo-tombstone':assert all(not q['selected']for q in s['tree'])and not s['gizmo']['hasTarget']
  assert s['nativeName']==selected_name and s['picked']==(selected_name or '—')
  branch=None if n in NO_BRANCH else selected
  assert s['legacy']['branch']['nodeId']==(None if branch is None else str(ns[branch]))
  if branch is not None:glb_author(raw['branch'],label,tx,vis,rough,tomb,branch)
  assert s['materialOverride']is (n=='override-on')
  if n!='framed':exact(strict(raw['document'])['camera'],strict(rows['local']['document'])['camera'])
 for n in PASSIVE:stable(states['override-off'],states[n]);equal_rows(rows['undo-before-branch'],rows[n])
 stable(states['selected'],states['draft']);equal_rows(rows['selected'],rows['draft'])
 stable(states['branch'],states['empty-redo']);equal_rows(rows['branch'],rows['empty-redo'])
 stable(states['undo-all'],states['empty-undo']);equal_rows(rows['undo-all'],rows['empty-undo'])
 anchor=rows['undo-before-branch'];framed=rows['framed'];old_doc=strict(anchor['document']);new_doc=strict(framed['document']);assert new_doc['camera']!=old_doc['camera'];new_doc['camera']=old_doc['camera'];exact(new_doc,old_doc);equal_rows(anchor,framed,('hierarchy','asset','branch'));assert framed['pixels']!=anchor['pixels']
 equal_rows(anchor,rows['returned']);equal_rows(anchor,rows['override-on'],('document','hierarchy','asset','branch'));assert anchor['pixels']!=rows['override-on']['pixels'];equal_rows(anchor,rows['override-off'])
 pairs={'undo-material':'left-again','undo-visibility':'renamed','redo-visibility':'left-again','undo-before-branch':'renamed','undo-tombstone':'branch','undo-branch':'renamed','undo-name':'translated','undo-all':'selected','redo-translate':'translated','redo-name':'renamed','redo-branch':'branch','redo-tombstone':'tombstone','gizmo-hidden':'fresh-selected','gizmo-undone':'fresh-selected'}
 for n,p in pairs.items():equal_rows(rows[n],rows[p])
 equal_rows(rows['fresh'],rows['local'],('pixels','document','asset'));equal_rows(rows['fresh-selected'],rows['selected'],('pixels','document','asset','branch'))
 equal_rows(rows['renamed'],rows['translated'],('pixels',));assert states['renamed']['serial']==states['translated']['serial']
 for a,b,k,old,new,m in (('selected','translated','translation',[-.625,0,0],[-.375,0,0],False),('translated','renamed','name',LEFT,RENAMED,False),('left-again','material','roughness',.5,.75,True),('renamed','branch','translation',[-.375,0,0],[-.25,0,0],False)):
  same_doc_edit(rows[a]['document'],rows[b]['document'],k,old,new,m)
  for scope in ('asset','branch'):same_glb_edit(rows[a][scope],rows[b][scope],'roughnessFactor'if m else k,old,new,m)
 assert rows['selected']['pixels']!=rows['translated']['pixels']and rows['right-selected']['pixels']!=rows['hidden']['pixels']
 action_map(l['actions'],view,w,h,ids_,fresh,rows,states)
 assert len(l['downloads'])==1;d=l['downloads'][0];df={k:d[k]for k in ('file','bytes','sha256')};dl=data_ref(E,df,view+'-whole.download.glb',seen);assert dl==rows['undo-before-branch']['asset']and d['filename']=='Tria-Studio-local-asset.glb'and d['event']['id']=='export-glb'and d['event']['trusted']is True
 count=sum(5-(n in NO_GLB)-(n in NO_BRANCH)for n,*_ in BROWSER)+1
 assert len(seen)-start==count
 return dict(view=view,rows=len(rows),rawFiles=count,ids=ids_,freshIds=fresh,allCommittedCounts=True,actualPreview=want,legacyAndNonmutation=True)
def verify(a,d):
 want=a.expect=='desired';assert want and d['redoSelectionContract']==REDO_SELECTION_CONTRACT and d['schema']=='tria-r97-studio-history-preview-v1'and d['scope']==SCOPE and d['targetPassed']is want and d['playwright']=='1.62.1'and isinstance(d['browser'],str)and d['browser']
 exact(d['signals'],{'errors':[],'external':[],'http':[]});built=provenance(a,d);wire=authored(a.test_source.resolve(),d);n=native(a,wire)
 assert a.runner_exit.read_bytes()==(b'0\n'if want else b'1\n');E=a.evidence.resolve();seen=set()
 lanes=[browser_lane(l,view,w,h,want,E,seen)for l,(view,w,h)in zip(d['lanes'],VIEWS,strict=True)]
 for r,(view,w,h)in zip(d['noJs'],VIEWS,strict=True):exact(r,dict(view=view,w=w,h=h,count=int(want),hidden=True,treeHidden=True,skipHidden=True))
 assert {p.name for p in E.iterdir()}==seen and len(seen)==2*lanes[0]['rawFiles']
 return dict(schema='tria-r97-history-preview-independent-v1',redoSelectionContract=REDO_SELECTION_CONTRACT,result=a.expect,actualTargetPassed=want,source=d['source'],built=built,wire=pair(wire),native=n,lanes=lanes,rawBrowserFiles=len(seen),rawBrowser={f:pair(safe(E/f))for f in sorted(seen)},rawFiles=n['rawFiles']+len(seen),noJs=2,signals=d['signals'])
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('desired',))
 for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence','native-evidence','native-log'):p.add_argument('--'+k,type=Path)
 p.add_argument('--expected-origin-sha');a=p.parse_args()
 if a.self_test:
  assert len(BIN)==78 and pair(BIN)['sha256']=='e876dec40fd7f3b7991064d737a04605e414b5dc89869dfded688db4242fd22a'
  for _,u,r,nu,nr in BROWSER:check_preview(expected(u,r,nu,nr))
  for q in [dict(undoCount=True,redoCount=0,nextUndo='transform',nextRedo=None),dict(undoCount=0,redoCount=0,nextUndo='transform',nextRedo=None),dict(undoCount=257,redoCount=0,nextUndo='transform',nextRedo=None),dict(undoCount=1,redoCount=0,nextUndo='arbitrary imported label',nextRedo=None),dict(undoCount=1,redoCount=0,nextUndo=None,nextRedo=None)]:
   try:check_preview(q)
   except AssertionError:pass
   else:raise AssertionError(q)
  print('R97 parser-only: exact fixture binary, bounded typed preview, five invalid previews rejected; no browser/native/product claim.');return
 assert a.expect and all(getattr(a,k)for k in ('raw','runner_exit','test_source','build_source','pages','binding','origin','expected_origin_sha','expected_host','evidence','native_evidence','native_log'))
 print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
if __name__=='__main__':main()
