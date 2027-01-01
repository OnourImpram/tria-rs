"""R98 strict archived-only static GLB readiness evidence; no runtime in verifier."""
from pathlib import Path
from hashlib import sha256
from math import isfinite,sin,cos,pi
import argparse,base64,gzip,json,re,struct,subprocess,sys,io
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual static GLB export readiness, legacy writer and real desktop/mobile recoverable export controls'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria-extras/src/history.rs')
TEST=('apps/studio/src/r98_glb_readiness_tests.rs','scripts/r98-studio-glb-readiness/browser.cjs','scripts/r98-studio-glb-readiness/verify.py','scripts/r98-studio-glb-readiness/fixtures.json','scripts/r98-studio-glb-readiness/desired-native.rs.txt','scripts/r98-studio-glb-readiness/browser-r109.cjs','scripts/r98-studio-glb-readiness/verify-r109.py')
def strict(raw):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d,k;d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def exact(a,b):assert json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':')),(a,b)
def safe(p):assert p.is_file()and not p.is_symlink()and p.resolve()==p,p;return p.read_bytes()
# The historical R98 guard remains the default, including its old comparison.
# R99 adds bounded static branch export without changing the legacy writer.
# R100 corrects incompatible unlit material extensions without changing the
# historical supported literal controls. Admit each exact reviewed source only
# in an explicitly selected desired run,
# never by accepting a caller-provided digest or changing any raw controls.
EXPORTER_PINS={
 'r98':'e4e6351471d36e9490393bf1e20bb637fa0a0a4932a3bc0283fb57ffe802b479',
 'r99-static-branch':'f38b6e75b51f7a67bd642261bfdd84901d18cf34514f7080615541efe8728083',
 'r100-unlit-glb':'0621920ea38078eeffd0260f45b39d1298ce194f0613f54a0856bb18f9c88446',
}
def require_exporter_pin(origin,expect,direct_sha,checkout_sha):
 assert origin in EXPORTER_PINS and expect in ('old','desired')
 assert origin=='r98' or expect=='desired'
 assert direct_sha==checkout_sha==EXPORTER_PINS[origin],'crates/tria/src/export.rs'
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
 # New status cannot replace the writer, result cap, or previous frozen gates.
 for n,dig in (
  ('scripts/r74-studio-static-glb/static-glb-browser.cjs','09c0fb88ec4cba6612f333c8a22d60115b0f440ea21c31e23e4b9716b0a6f8c0'),
  ('scripts/r74-studio-static-glb/verify-static-glb.py','b0c9fe9c1158b79cdb567f72c30abacf4f359b34852e8d3c359f24df05992628'),
  ('scripts/r97-studio-history-preview/browser.cjs','833b1e9cd6e8fbbc174bb5d4ce47608b6361be08044bc61c14cd0334dd3c9398'),
  ('scripts/r97-studio-history-preview/verify-history-preview.py','1e12851cee9242b3e447be006cdeb8235c9ccfdd4249bb3af55d0ba55912b934'),
  ('scripts/r97-studio-history-preview/fixtures.json','351717b09b0a4a387398d715a833d93d6d5eb269cbfd62ce2c2437744b20f3b8'),
  ('apps/studio/src/r97_history_preview_tests.rs','a6f842b48950fe7a63fd5f888f76f2799b38b8fd79b39925c3db11c8a580522c')):
  for r in(T,B):assert H(G(r,'show','HEAD:'+n))==H(safe(r/n))==dig,n
 for r in(T,B):
  n='crates/tria/src/export.rs';require_exporter_pin(a.exporter_origin,a.expect,H(G(r,'show','HEAD:'+n)),H(safe(r/n)))
  raw=safe(r/'apps/studio/src/lib.rs');start=raw.index(b'    pub fn export_static_glb(&self)');end=raw.index(b'\n\n    /// Resolve the exact live selection',start)
  assert pair(raw[start:end])=={'bytes':569,'sha256':'8504c9b3b62d71a628ea6fef0c2ab4fa8272372e8b8445247510b843c5eaf1d0'}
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
 assert o['schema']=='tria-r98-studio-build-origin-v1'and o['source']=={'commit':bc,'tree':bt}and o['studio']==built
 if o['mode']=='reused_verified_main_pages':
  assert a.expect=='old'and o['compileOrigin']['runId']!=s['runId']and (bc,bt)==('461e4883af1b18bb211d16abf94818899ffabd11','c61b7de3ba830896114483296b9b1de8b1bd1b1b')and o['compileOrigin']=={'runId':int('52670077463'),'attempt':1,'job':'build'}
  assert built=={'bytes':3625881,'sha256':'b0214f90b694bfeba2e4c583a4c5a57193f68dad09a4c9bccc3cb94a2eea8216','bindingBytes':36764,'bindingSha256':'54d6e892ad994b374a37964f240faaee545cfd6dbb8878373478390e88d1afd5','embeddedWasmSha256':'3d9109d590790f3c6f7c0e5d3442d8872c2194b1f126259e75d60bf9b12a982a','inputCount':309,'inputSha256':'dcf43fad577d0fec2ca6a3557a3a53d2f3d856ab395ad582e7e29a76cb44bfe9'}
 else:assert a.expect=='desired'and o['mode']=='fresh_for_observation'and o['compileOrigin']=={k:s[k]for k in('runId','attempt','job')}
 assert strict(a.expected_host.read_bytes())=={k:s[k]for k in('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built

LEFT,RIGHT='R98Left','R98Right'
CONTROL,HINT,SCOPE_ID='export-glb','scene-glb-export-availability','scene-glb-export-scope'
SCOPE_TEXT='Visible supported static local meshes only. Hidden nodes are omitted. This is not a full project or a lossless source export; animation, skinning, camera, environment and runtime effects are not preserved.'
LIVE_IDS=['backend','notice','preset-share-status','shader-copy-status','local-ibl-status','advanced-post-status','mat-override-scope','authored-roughness-status','authored-base-color-status','authored-metallic-status','gizmo-effective','local-translation-status','frame-selection-status','frame-group-status','local-scale-status','local-rotation-status','imported-transform-status','scene-edit-history-preview','hierarchy-find-status','node-name-status','local-visibility-status','hierarchy-disclosure-status','selected-branch-export-status']
REASONS=['unsupported_source','invalid_hierarchy','missing_binding','unsupported_draw','no_visible_meshes','ready']
LEGACY='Open a supported local static triangle-mesh GLB with visible meshes.'
CT=dict(api='static_glb_export_readiness',legacyGeneric=LEGACY,ready='Ready: download the visible supported static triangle meshes. The native writer may also include supported punctual lights.',unsupported_source='Open a supported unanimated local static triangle-mesh GLB.',invalid_hierarchy='The scene hierarchy cannot be evaluated for export. Correct the scene or reopen a supported GLB.',missing_binding='A visible mesh or material binding is missing. Restore the binding or reopen the GLB.',unsupported_draw='A visible draw cannot be exported as a static GLB. Open or restore a supported static triangle-mesh GLB.',no_visible_meshes='No visible exportable meshes. Show a node or undo a hide.',busy='Wait for the local asset to finish loading.',writerBodySha256='8504c9b3b62d71a628ea6fef0c2ab4fa8272372e8b8445247510b843c5eaf1d0')
BIN=struct.pack('<18f3H',-.375,-.375,0,.375,-.375,0,0,.5,0,0,0,1,0,0,1,0,0,1,0,1,2)
WIRES={'static':(1320,'254d81a2b996f5a2ff07a52ad34f7830857863d7cde0cab6f42e7f79b085c005','r98-static.glb'),'animated':(1764,'10e169c2771164819d66a9baa27d68bdcb4cb968ae506218c4999959e37c64ab','r98-animated.glb'),'paired':(1240,'9179ec54ee122188f59133a9a722db80e31994d6569e893d7c32893b764d5de6','r98-paired.gltf'),'companion':(78,'e876dec40fd7f3b7991064d737a04605e414b5dc89869dfded688db4242fd22a','R98Geometry.bin')}
# Independent ordered expectation of original source and precedence. True world
# traversal failures are native-only, not claimed as browser-created corrupt scenes.
CASES=[
 ('builtin','unsupported_source',False,True),('animated','unsupported_source',False,True),('paired','unsupported_source',False,True),
 ('static','ready',True,True),('one-hidden','ready',True,True),('last-hidden','no_visible_meshes',True,True),('undo-last-hidden','ready',True,True),('all-layer-filtered','no_visible_meshes',True,True),
 ('active-layer-ready','ready',True,True),('layer-filtered-stale','ready',True,True),('inherited-hidden-stale','ready',True,True),
 ('empty-first-ready','ready',True,True),('all-empty','no_visible_meshes',True,True),
 ('stale-mesh-after-ready','missing_binding',True,True),('stale-material','missing_binding',True,True),('empty-missing-material','missing_binding',True,True),
 ('unsupported-material-after-ready','unsupported_draw',True,True),('unsupported-topology','unsupported_draw',True,True),
 ('missing-first-unsupported-second','missing_binding',True,True),('unsupported-first-missing-second','unsupported_draw',True,True),
 ('invalid-hidden-after-ready','invalid_hierarchy',True,False),('hierarchy-before-binding','invalid_hierarchy',True,False),('source-before-hierarchy','unsupported_source',False,False)]
CASE_MESHES={'static':[LEFT,RIGHT],'one-hidden':[LEFT],'undo-last-hidden':[LEFT],'active-layer-ready':[LEFT],'layer-filtered-stale':[LEFT],'inherited-hidden-stale':[LEFT],'empty-first-ready':[RIGHT]}
NATIVE_ROWS=[('initial',0,0,2),('right-hidden',1,0,1),('all-hidden',2,0,0),('undo-last',1,1,1),('undo-first',0,2,2),('redo-first',1,1,1),('redo-last',2,0,0),('shown',3,0,1),('fresh',0,0,2)]
# name, reason, counts, node local flags, selected name. Builtin unknown native scene is
# a real unrelated healthy control, not labeled as an imported asset.
BROWSER=[
 ('builtin-before','unsupported_source',0,0,None,''),('builtin-after','unsupported_source',0,0,None,''),
 ('local','ready',0,0,(True,True),''),('whole-before','ready',0,0,(True,True),''),('whole-after','ready',0,0,(True,True),''),
 ('right-selected','ready',0,0,(True,True),RIGHT),('right-hidden','ready',1,0,(True,False),RIGHT),
 ('left-selected','ready',1,0,(True,False),LEFT),('all-hidden','no_visible_meshes',2,0,(False,False),LEFT),
 ('hidden-before','no_visible_meshes',2,0,(False,False),LEFT),('hidden-after','no_visible_meshes',2,0,(False,False),LEFT),
 ('invalid-import','no_visible_meshes',2,0,(False,False),LEFT),('problem-before','no_visible_meshes',2,0,(False,False),LEFT),('problem-after','no_visible_meshes',2,0,(False,False),LEFT),('cancelled','no_visible_meshes',2,0,(False,False),LEFT),
 ('undo-last','ready',1,1,(True,False),LEFT),('undo-first','ready',0,2,(True,True),LEFT),('redo-first','ready',1,1,(True,False),LEFT),('redo-last','no_visible_meshes',2,0,(False,False),LEFT),
 ('shown','ready',3,0,(True,False),LEFT),('shown-before','ready',3,0,(True,False),LEFT),('shown-after','ready',3,0,(True,False),LEFT),
 ('fresh','ready',0,0,(True,True),''),('animated-before','unsupported_source',0,0,(True,True),''),('animated-after','unsupported_source',0,0,(True,True),''),
 ('paired-before','unsupported_source',0,0,(True,True),''),('paired-after','unsupported_source',0,0,(True,True),''),('reopened','ready',0,0,(True,True),'')]
KEYS=('pixels','document','hierarchy','asset','branch')
BRANCH_ROWS={n for n,reason,_,_,vis,selected in BROWSER if reason=='ready' and vis is not None and selected and vis[(LEFT,RIGHT).index(selected)]}
STABLE=('scene','t','yaw','pitch','zoom','playing','busy','dragging','backend','engine','serial','physical','tree','parents','nativeName','picked','undo','redo','history','staticExport','clips','gizmo','visibility','branch','materialOverride','address','settings')

def num(x):assert type(x)in(int,float)and isfinite(x);return x
def vec(x,n):assert isinstance(x,list)and len(x)==n;return [num(v)for v in x]
def idval(x):assert type(x)is int and 0<x<2**53;return x
def ids(xs):assert len(xs)==2 and [idval(x)for x in xs]==sorted(set(xs));return xs
def glb_chunks(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON'and n%4==0 and 20+n+8<=len(b)
 j=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0'and z%4==0 and 28+n+z==len(b)
 data=b[28+n:];assert j['asset']['version']=='2.0'and len(j['buffers'])==1
 size=j['buffers'][0]['byteLength'];assert type(size)is int and 0<=len(data)-size<4 and not any(data[size:])
 return j,data
def decode(j,b,idx,width,types):
 assert type(idx)is int and 0<=idx<len(j['accessors']);a=j['accessors'][idx];v=j['bufferViews'][a['bufferView']]
 assert v['buffer']==0 and a['componentType']in types and a['type']==('SCALAR'if width==1 else f'VEC{width}')and not a.get('sparse')
 n=a['count'];assert type(n)is int and n>0
 fmt={5126:'f',5121:'B',5123:'H',5125:'I'}[a['componentType']];e=struct.calcsize('<'+fmt*width);stride=v.get('byteStride',e);start=v.get('byteOffset',0);off=start+a.get('byteOffset',0)
 assert stride>=e and 0<=start<=off and off+(n-1)*stride+e<=min(len(b),start+v['byteLength'])
 return [struct.unpack_from('<'+fmt*width,b,off+i*stride)for i in range(n)]
def make_glb(j,b):
 j=j.encode();j+=b' '*((-len(j))%4);b+=b'\0'*((-len(b))%4)
 return struct.pack('<4sIII4s',b'glTF',2,28+len(j)+len(b),len(j),b'JSON')+j+struct.pack('<I4s',len(b),b'BIN\0')+b
def authored(root,d=None):
 f=safe(root/TEST[3]);q=strict(f);assert q['schema']=='tria-r98-studio-glb-readiness-authored-fixtures-v1'
 exact(q['contract'],CT);exact(q['position'],[[-.375,-.375,0],[.375,-.375,0],[0,.5,0]]);exact(q['normal'],[0,0,1]);exact(q['indices'],[0,1,2])
 b={'static':make_glb(q['staticJson'],BIN),'animated':make_glb(q['animatedJson'],BIN+b'\0\0'+struct.pack('<8f',0,1,-.625,0,0,-.25,0,0)),'paired':q['pairedJson'].encode(),'companion':BIN}
 for k,(size,dig,name)in WIRES.items():
  assert pair(b[k])=={'bytes':size,'sha256':dig};assert base64.b64decode(q[k]['base64'],validate=True)==b[k]
  exact({u:q[k][u]for u in ('name','bytes','sha256')},{'name':name,'bytes':size,'sha256':dig})
 if d is not None:exact(d['fixtureSource'],pair(f));exact(d['wires'],{k:pair(v)for k,v in b.items()})
 rust=safe(root/TEST[0]).decode()
 for k,n in [('staticJson','STATIC_JSON'),('animatedJson','ANIMATED_JSON'),('pairedJson','PAIRED_JSON')]:
  assert re.search(fr'const {n}: &str = r#"(.*?)"#;',rust).group(1)==q[k]
 j,data=glb_chunks(b['animated']);assert j['animations']==[{'name':'R98ActualClip','samplers':[{'input':3,'output':4,'interpolation':'LINEAR'}],'channels':[{'sampler':0,'target':{'node':0,'path':'translation'}}]}]
 assert decode(j,data,3,1,{5126})==[(0,),(1,)]and decode(j,data,4,3,{5126})==[(-.625,0,0),(-.25,0,0)]
 assert 'animations'not in glb_chunks(b['static'])[0]and strict(b['paired'])['buffers']==[{'byteLength':78,'uri':'R98Geometry.bin'}]
 return b

def glb_author(b,names,branch=False,allow_nonmesh=False):
 j,data=glb_chunks(b);assert not j.get('animations')and not j.get('skins')and not j.get('cameras')
 assert [n.get('name')for n in j['nodes']if 'mesh'in n]==names
 for name in names:
  n=next(n for n in j['nodes']if n.get('name')==name);assert vec(n['translation'],3)==([-.625,0,0]if name==LEFT else [.625,0,0])
  assert vec(n.get('rotation',[0,0,0,1]),4)==[0,0,0,1]and vec(n.get('scale',[1,1,1]),3)==[1,1,1]
  ps=j['meshes'][n['mesh']]['primitives'];assert len(ps)==1;p=ps[0]
  assert p.get('mode',4)==4 and decode(j,data,p['attributes']['POSITION'],3,{5126})==[(-.375,-.375,0),(.375,-.375,0),(0,.5,0)]
  assert decode(j,data,p['attributes']['NORMAL'],3,{5126})==[(0,0,1)]*3 and decode(j,data,p['indices'],1,{5121,5123,5125})==[(0,),(1,),(2,)]
  m=j['materials'][p['material']];assert m.get('doubleSided',False)is False and 'KHR_materials_unlit'not in m.get('extensions',{})
  pbr=m['pbrMetallicRoughness'];assert vec(pbr['baseColorFactor'],4)==([.75,.25,.125,1]if name==LEFT else [.125,.25,.75,1])and num(pbr['metallicFactor'])==0 and num(pbr['roughnessFactor'])==.5
 if branch:assert len(j['nodes'])==1 and not j.get('extensions',{}).get('KHR_lights_punctual')
 elif not allow_nonmesh:assert len(j['nodes'])==len(names)+1 and j['nodes'][-1]['name']=='sun'
 return j,data

def doc_author(raw,flags,allow_extra=False):
 d=strict(raw);assert d['version']=='1.0.0';nodes=[n for n in d['nodes']if n['name']in(LEFT,RIGHT)]
 assert [n['name']for n in nodes]==[LEFT,RIGHT]
 if not allow_extra:assert len(d['nodes'])==2
 for n,vis,name in zip(nodes,flags,(LEFT,RIGHT),strict=True):
  assert n['visible']is vis;assert vec(n['translation'],3)==([-.625,0,0]if name==LEFT else [.625,0,0]);assert vec(n['rotation'],4)==[0,0,0,1]and vec(n['scale'],3)==[1,1,1]and n['parent']is None
  i=n['material'];assert type(i)is int and 0<=i<len(d['materials']);m=d['materials'][i]
  assert m['unlit']is False and vec(m['base_color'],4)==([.75,.25,.125,1]if name==LEFT else [.125,.25,.75,1])and num(m['metallic'])==0 and num(m['roughness'])==.5
 for k in ('eye','target','up'):vec(d['camera'][k],3)
 return d

def tree_author(s,flags,selected,all_ids=None,allow_extra=False):
 rows=[n for n in s['tree']if n['name']in(LEFT,RIGHT)]
 assert [n['name']for n in rows]==[LEFT,RIGHT];ns=ids([n['id']for n in rows])
 if all_ids is not None:exact(ns,all_ids)
 if not allow_extra:assert len(s['tree'])==2
 exact(rows,[{'id':i,'name':name,'depth':0,'visible':v,'selected':selected==name}for i,name,v in zip(ns,(LEFT,RIGHT),flags,strict=True)])
 exact([n for n in s['parents']if n['nodeId']in [str(i)for i in ns]],[{'nodeId':str(i),'parentId':None}for i in ns])
 return ns
def pixels(b,w,h,healthy):
 assert type(w)is type(h)is int and w>0 and h>0 and len(b)==w*h*4
 if healthy:assert any(b[i:i+4]!=b[:4]for i in range(0,len(b),4))
def data_ref(e,x,file,seen,pixels_=False):
 assert isinstance(x,dict)and x['file']==file and file not in seen
 b=safe(e/file);seen.add(file);assert pair(b)=={k:x[k]for k in ('bytes','sha256')}
 assert set(x)==({'file','bytes','sha256','w','h','serial'}if pixels_ else {'file','bytes','sha256'})
 return b
def eqrows(a,b,keys=KEYS):
 for k in keys:assert a[k]==b[k],k

def native(a,wires):
 E=a.native_evidence.resolve();log=a.native_log.read_text();seen=set();raw={};cases=[]
 for n,k in [('authored-static.glb','static'),('authored-animated.glb','animated'),('authored-paired.gltf','paired'),('authored-companion.bin','companion')]:
  raw[n]=safe(E/n);assert raw[n]==wires[k]
 for line in log.splitlines():
  m=re.search(r'R98_GLB_NATIVE_CASE ([a-z-]+) ([a-z_]+) source=(true|false) world=(true|false) ready=(true|false)$',line)
  if m:
   prefix=line[:m.start()];assert not prefix or (not cases and prefix=='test r98_glb_readiness_tests::r98_native_existing_ordered_readiness_reference ... '),prefix
   cases.append((m[1],m[2],m[3]=='true',m[4]=='true',m[5]=='true'))
 exact(cases,[(n,reason,s,w,reason=='ready')for n,reason,s,w in CASES])
 for name,names in CASE_MESHES.items():
  f='case-'+name+'.glb';raw[f]=safe(E/f);glb_author(raw[f],names,allow_nonmesh=True)
 assert raw['case-one-hidden.glb']==raw['case-undo-last-hidden.glb']
 records=[]
 for line in log.splitlines():
  m=re.search(r'R98_GLB_NATIVE_SHOT ([a-z-]+) (\d+) (\d+) (\d+) (true|false)$',line)
  if m:
   prefix=line[:m.start()];assert not prefix or (not records and prefix=='test r98_glb_readiness_tests::r98_native_existing_visibility_writer_reference ... '),prefix
   records.append((m[1],int(m[2]),int(m[3]),int(m[4]),m[5]=='true'))
 exact(records,[(n,u,r,d,d!=0)for n,u,r,d in NATIVE_ROWS])
 assert re.search(r'test result: ok\. 2 passed; 0 failed;',log) and log.count('R98_GLB_NATIVE_IDS ')==1
 i=re.search(r'R98_GLB_NATIVE_IDS (\d+) (\d+) (\d+) (\d+)$',log,re.M);assert i
 ns=ids([int(i[1]),int(i[2])]);fresh=ids([int(i[3]),int(i[4])]);assert ns[1]<fresh[0]
 rows={}
 for n,u,r,d in NATIVE_ROWS:
  row={}
  for k,suffix in zip(KEYS[:4],('rgba','json','tree.json','glb'),strict=True):
   if k=='asset' and d==0:row[k]=None;continue
   f=n+'.'+suffix;row[k]=raw[f]=safe(E/f)
  flags=(True,True)if d==2 else (True,False)if d==1 else (False,False)
  pixels(row['pixels'],128,96,d!=0);doc_author(row['document'],flags);tree_author(strict(row['hierarchy']),flags,LEFT,fresh if n=='fresh'else ns)
  if d:glb_author(row['asset'],[name for name,v in zip((LEFT,RIGHT),flags,strict=True)if v])
  rows[n]=row
 for n,q in [('undo-last','right-hidden'),('undo-first','initial'),('redo-first','right-hidden'),('redo-last','all-hidden'),('shown','right-hidden')]:eqrows(rows[n],rows[q],KEYS[:4])
 eqrows(rows['fresh'],rows['initial'],('pixels','document','asset'));assert rows['fresh']['hierarchy']!=rows['initial']['hierarchy']
 assert rows['initial']['pixels']!=rows['right-hidden']['pixels']!=rows['all-hidden']['pixels']
 assert {v.name for v in E.iterdir()}==set(raw)and len(raw)==45
 return {'cases':len(cases),'rows':len(records),'ids':ns,'freshIds':fresh,'rawFiles':len(raw),'raw':{n:pair(v)for n,v in sorted(raw.items())}}

def header_button(ready):return dict(id=CONTROL,tag='BUTTON',text='GLB',label='Download visible static GLB',describedBy=SCOPE_ID,disabled=False,aria=str(not ready).lower(),tabIndex=0)
def status(s,want,reason):
 assert s['staticExport']is(reason=='ready')and s['busy']is False and s['playing']is False and s['backend']=='CPU · Rust/WASM'
 a=s['target'];assert a['method']is want
 exact(a['readbacks'],[reason]*4 if want else None)
 exact(a['button'],header_button(reason=='ready'))
 hint=dict(id=HINT,tag='P',text=CT['ready']if reason=='ready'else CT[reason]if want else LEGACY,role=None,live=None,tabIndex=-1)
 exact({k:v for k,v in a['hint'].items()if k!='visible'},hint)
 exact({k:v for k,v in a['scope'].items()if k!='visible'},{'id':SCOPE_ID,'text':SCOPE_TEXT})
 if s['tab']=='tab-scenes':assert a['hint']['visible']and a['scope']['visible']
 exact(a['liveIds'],LIVE_IDS);assert s['notice']['role']=='status'
 h=s['history'];assert set(h)=={'undoCount','redoCount','nextUndo','nextRedo'}
 for k,q in [('undoCount','nextUndo'),('redoCount','nextRedo')]:
  assert type(h[k])is int and 0<=h[k]<=256;assert h[q]is None if h[k]==0 else h[q]=='visibility'
 assert s['undo']is(h['undoCount']>0)and s['redo']is(h['redoCount']>0)
def stable(a,b,problem=True):
 exact({k:a[k]for k in STABLE},{k:b[k]for k in STABLE})
 exact([{k:v for k,v in r.items()if k!='tabIndex'}for r in a['hierarchy']],[{k:v for k,v in r.items()if k!='tabIndex'}for r in b['hierarchy']])
 if problem:exact(a['problem'],b['problem'])
def focus_target(f,id,w,h,height):
 assert f['id']==id and f['focusVisible']and f['documentHasFocus']and f['outlineStyle']!='none'and num(f['outlineWidth'])>=2 and f['scrollWidth']<=w+1
 rect(f['rect'],w,h,height)
def rect(r,w,h,height):
 x,y,a,b=[num(r[k])for k in ('x','y','w','h')];assert a>=44 and b>=height and x>=-1 and y>=-1 and x+a<=w+1 and y+b<=h+1
def header_action(z,stem,view,w,h,want,reason,rows,states,E,seen):
 ready=reason=='ready';expected_activation='touch'if view=='mobile'else 'Enter'if stem in ('builtin','problem','shown','paired')else 'Space'
 assert z['activation']==expected_activation and z['centerHit']is True
 rect(z['rect'],w,h,44 if view=='mobile'else 38);focus_target(z['beforeFocus'],CONTROL,w,h,44 if view=='mobile'else 38)
 assert z['afterFocus']['id']==CONTROL and z['afterFocus']['documentHasFocus']
 ev=z['event'];assert ev['id']==CONTROL and ev['trusted']is True and (ev['detail']==0)==(view=='desktop')
 if view=='mobile':assert ev['pointerType']=='touch'
 assert z['delta']==int(ready);a,b=stem+'-before',stem+'-after';stable(states[a],states[b]);eqrows(rows[a],rows[b])
 if ready:
  assert z['nativeDenial']is None and z['download']['filename']=='Tria-Studio-local-asset.glb'
  ref={k:z['download'][k]for k in ('file','bytes','sha256')};dl=data_ref(E,ref,view+'-'+stem+'.download.glb',seen);assert dl==rows[a]['asset']
  exact(states[b]['notice'],{'text':f'Exported visible static GLB ({len(dl):,} B); not a full project.','hidden':False,'role':'status'})
 else:
  assert z['download']is None and z['nativeDenial']==LEGACY
  exact(states[b]['notice'],{'text':CT[reason],'hidden':False,'role':'status'}if want else states[a]['notice'])
def browser_lane(l,view,w,h,want,E,seen):
 assert (l['view'],l['w'],l['h'],l['want'])==(view,w,h,want)and l['want']is want and l['downloadCount']==2
 start=len(seen);ns=ids(l['ids']);fresh=ids(l['freshIds']);assert ns[1]<fresh[0]
 exact(list(l['caps']),[n for n,*_ in BROWSER]);rows={};states={}
 for n,reason,u,r,flags,selected in BROWSER:
  o=l['caps'][n];s=o['state'];states[n]=s;status(s,want,reason)
  assert (s['history']['undoCount'],s['history']['redoCount'])==(u,r)and s['nativeName']==selected and s['picked']==(selected or '—')
  assert s['history']['nextUndo']==('visibility'if u else None)and s['history']['nextRedo']==('visibility'if r else None)
  expected_branch=n in BRANCH_ROWS;row={}
  for k,ext in zip(KEYS,('rgba','json','tree.json','glb','branch.glb'),strict=True):
   present=k not in ('asset','branch')or (reason=='ready'if k=='asset'else expected_branch)
   if not present:assert o[k]is None;row[k]=None;continue
   row[k]=data_ref(E,o[k],view+'-'+n+'.'+ext,seen,k=='pixels')
  pp=o['pixels'];assert (pp['w'],pp['h'])==tuple(s['physical']) and pp['serial']==s['serial']
  pixels(row['pixels'],pp['w'],pp['h'],flags is None or any(flags));exact(strict(row['hierarchy']),dict(tree=s['tree'],parents=s['parents']))
  if flags is not None:
   tree_author(s,flags,selected,ns if n not in ('fresh','animated-before','animated-after','paired-before','paired-after','reopened')else fresh if n=='fresh'else None,n=='reopened')
   # The imported animated scene's current pose is at its zero-clock authored key.
   doc_author(row['document'],flags,n=='reopened')
   if reason=='ready':glb_author(row['asset'],[name for name,v in zip((LEFT,RIGHT),flags,strict=True)if v],allow_nonmesh=n=='reopened')
   if expected_branch:glb_author(row['branch'],[selected],branch=True)
  else:assert s['scene']==0 and isinstance(strict(row['document']),dict)
  rows[n]=row
 for n,q in [('right-hidden','right-selected'),('all-hidden','left-selected')]:assert rows[n]['pixels']!=rows[q]['pixels']
 for n in ('undo-last','redo-first','shown','shown-before','shown-after'):eqrows(rows[n],rows['left-selected'])
 eqrows(rows['redo-last'],rows['all-hidden']);eqrows(rows['undo-first'],rows['local'],('document','asset'))
 eqrows(rows['fresh'],rows['local'],('pixels','document','asset'));assert rows['fresh']['hierarchy']!=rows['local']['hierarchy']
 for n in ('invalid-import','problem-before','problem-after','cancelled'):eqrows(rows[n],rows['all-hidden'])
 stable(states['all-hidden'],states['invalid-import'],False);stable(states['invalid-import'],states['cancelled'])
 assert states['invalid-import']['problem']['hidden']is False and 'Could not load asset:'in states['invalid-import']['problem']['text']
 for n in ('problem-before','problem-after','cancelled','shown','shown-before','shown-after'):exact(states[n]['problem'],states['invalid-import']['problem'])
 assert states['fresh']['problem']['hidden']and states['reopened']['problem']['hidden']
 assert any(x['name']=='R98ActualClip'for x in states['animated-before']['clips']);exact(states['paired-before']['clips'],[])
 a=l['actions']
 focus_target(a['tabFocus']['glb'],CONTROL,w,h,44 if view=='mobile'else 38);assert a['tabFocus']['json']['id']=='export-json'and a['tabFocus']['png']['id']=='shot'
 for stem,reason in [('builtin','unsupported_source'),('whole','ready'),('hidden','no_visible_meshes'),('problem','no_visible_meshes'),('shown','ready'),('animated','unsupported_source'),('paired','unsupported_source')]:
  header_action(a[stem],stem,view,w,h,want,reason,rows,states,E,seen)
 for k,name,i in [('right',RIGHT,1),('left',LEFT,0)]:
  z=a[k];assert z['name']==name and z['id']==ns[i]and z['index']==i and z['activation']==('touch'if view=='mobile'else'keyboard')and z['serialAfter']>z['serialBefore']
  if view=='desktop':assert z['focus']['nodeId']==ns[i]and z['focus']['focusVisible']and z['focus']['documentHasFocus']
 for k,id in [('hideRight','toggle-local-visibility'),('hideLeft','toggle-local-visibility'),('undoLast','undo-edit'),('undoFirst','undo-edit'),('redoFirst','redo-edit'),('redoLast','redo-edit'),('show','toggle-local-visibility')]:
  z=a[k];rect(z['rect'],w,h,44);assert z['id']==id and z['centerHit']is True and z['event']['id']==id and z['event']['trusted']is True and (z['event']['detail']==0)==(view=='desktop')and z['serialAfter']>z['serialBefore']
 def choose(k,files,prior,reason):
  z=a[k];exact(z['files'],files);assert z['event']['id']=='open'and z['event']['trusted']is True
  assert z['priorLegacy']is prior;exact(z['priorReason'],reason if want else None)
  if files:exact(z['busyEvents'],[{'busy':True,'legacy':prior,'reason':reason if want else None,'aria':'true','hint':CT['busy']if want else LEGACY}])
  else:assert all(x['busy']is False for x in z['busyEvents'])
 sf={'name':WIRES['static'][2],'bytes':WIRES['static'][0]};af={'name':WIRES['animated'][2],'bytes':WIRES['animated'][0]};pf={'name':WIRES['paired'][2],'bytes':WIRES['paired'][0]};bf={'name':WIRES['companion'][2],'bytes':WIRES['companion'][0]}
 choose('load',[sf],False,'unsupported_source');choose('invalid',[{'name':'r98-invalid.glb','bytes':11}],False,'no_visible_meshes');choose('cancel',[],False,'no_visible_meshes')
 choose('fresh',[sf],True,'ready');choose('animatedLoad',[af],True,'ready');choose('pairedLoad',[pf,bf],False,'unsupported_source');choose('reopen',[{'name':'r98-reopened.glb','bytes':a['whole']['download']['bytes']}],False,'unsupported_source')
 assert l['skip']['id']=='studio-skip-viewport'and l['skip']['focusVisible']and l['skip']['documentHasFocus']
 count=sum(3+int(reason=='ready')+int(n in BRANCH_ROWS)for n,reason,*_ in BROWSER)+2
 assert len(seen)-start==count
 return {'view':view,'rows':len(rows),'rawFiles':count,'nativeReadiness':want,'busyUIOnly':True,'actualDeniedActivations':5,'actualWholeDownloads':2,'oldLegacyAndNoMutation':True,'ids':ns,'freshIds':fresh}

def verify(a,d):
 want=a.expect=='desired';assert d['schema']=='tria-r98-studio-glb-readiness-r109-v1'and d['scope']==SCOPE and d['targetPassed']is want and d['playwright']=='1.62.1'and isinstance(d['browser'],str)and d['browser']
 exact(d['signals'],{'errors':[],'external':[],'http':[]});built=provenance(a,d);wires=authored(a.test_source.resolve(),d);n=native(a,wires)
 assert a.runner_exit.read_bytes()==(b'0\n'if want else b'1\n');E=a.evidence.resolve();seen=set()
 lanes=[browser_lane(l,view,w,h,want,E,seen)for l,(view,w,h)in zip(d['lanes'],VIEWS,strict=True)]
 for r,(view,w,h)in zip(d['noJs'],VIEWS,strict=True):
  btn=header_button(False);del btn['id'];exact(r,dict(view=view,w=w,h=h,button=btn,hint=LEGACY,scope=SCOPE_TEXT,skipHidden=True,treeHidden=True,noticeRole='status',liveIds=LIVE_IDS))
 assert {p.name for p in E.iterdir()}==seen and len(seen)==2*lanes[0]['rawFiles']
 if a.desired_native_log is not None:
  assert want;log=safe(a.desired_native_log).decode();records=[]
  for line in log.splitlines():
   m=re.search(r'R98_GLB_NATIVE_DESIRED ([a-z-]+) ([a-z_]+)$',line)
   if m:
    prefix=line[:m.start()];assert not prefix or (not records and prefix=='test r98_glb_readiness_desired_tests::r98_native_desired_exact_glb_export_readiness_reasons ... '),prefix
    records.append((m[1],m[2]))
  exact(records,[(n,r)for n,r,_,_ in CASES]);assert re.search(r'test result: ok\. 1 passed; 0 failed;',log)
 else:assert not want
 return dict(schema='tria-r98-studio-glb-readiness-independent-r109-v1',result=a.expect,actualTargetPassed=want,source=d['source'],built=built,wires={k:pair(v)for k,v in wires.items()},native=n,desiredNativeLog=pair(safe(a.desired_native_log))if want else None,lanes=lanes,rawBrowserFiles=len(seen),rawBrowser={f:pair(safe(E/f))for f in sorted(seen)},rawFiles=n['rawFiles']+len(seen),noJs=2,signals=d['signals'])
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
 for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence','native-evidence','native-log','desired-native-log'):p.add_argument('--'+k,type=Path)
 p.add_argument('--expected-origin-sha');p.add_argument('--exporter-origin',choices=tuple(EXPORTER_PINS),default='r98');a=p.parse_args()
 if a.self_test:
  assert len(BIN)==78 and len(CASES)==23 and set(REASONS)=={r for _,r,_,_ in CASES}and len(BROWSER)==28 and len(CASE_MESHES)==7
  authored(Path(__file__).resolve().parents[2]);assert len(BRANCH_ROWS)==8

  legacy=LIVE_IDS[:9]+LIVE_IDS[10:]
  assert len(legacy)==22 and len(LIVE_IDS)==23 and LIVE_IDS[8:11]==['authored-base-color-status','authored-metallic-status','gizmo-effective']
  exact(LIVE_IDS,legacy[:9]+['authored-metallic-status']+legacy[9:])
  for bad in (legacy,LIVE_IDS+['unrelated-status'],LIVE_IDS[:10]+['authored-metallic-status']+LIVE_IDS[10:],LIVE_IDS[:8]+[LIVE_IDS[9],LIVE_IDS[8]]+LIVE_IDS[10:]):
   try:exact(bad,LIVE_IDS)
   except AssertionError:pass
   else:raise AssertionError('incorrect live-region inventory admitted')
  print('R109 exact ordered live-region inventory: 1 positive, 4 negative controls PASS.')
  print('R98 exact authored GLB/animation/paired wires and frozen ordered six-reason browser/native inventory: pure PASS; no product/native/browser execution.')
  return
 assert a.expect=='desired' and a.raw and a.expected_origin_sha
 print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
if __name__=='__main__':main()
