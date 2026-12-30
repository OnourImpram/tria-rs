"""R99 strict archived-only textured local glTF trio proof. No runtime in verifier."""
from pathlib import Path
from hashlib import sha256
from math import isfinite,sin,cos,pi
import argparse,base64,gzip,json,re,struct,subprocess,sys,io,zlib,binascii
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual local textured glTF trio with separate chooser, exact existing local pair and embedded reference, bounded atomic rejection and raw CPU/SceneDocument evidence'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria/src/import.rs','crates/tria-assets/src/lib.rs','crates/tria-assets/src/gltf/mod.rs','crates/tria-assets/src/gltf/raw.rs','crates/tria-assets/src/gltf/material.rs')
TEST=('apps/studio/src/r99_textured_gltf_trio_tests.rs','scripts/r99-studio-textured-gltf-trio/browser.cjs','scripts/r99-studio-textured-gltf-trio/verify.py','scripts/r99-studio-textured-gltf-trio/fixtures.json','scripts/r99-studio-textured-gltf-trio/desired-native.rs.txt','scripts/r96-studio-import-recovery/fixtures.json')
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
 # R96–R98 prior ordinary controls and immediate frozen source, both direct trees.
 for n in ('scripts/r96-studio-import-recovery/browser.cjs','scripts/r96-studio-import-recovery/verify-recovery.py','scripts/r96-studio-import-recovery/fixtures.json','scripts/r97-studio-history-preview/browser.cjs','scripts/r97-studio-history-preview/verify-history-preview.py','apps/studio/src/r97_history_preview_tests.rs','scripts/r98-studio-glb-readiness/browser.cjs','scripts/r98-studio-glb-readiness/verify.py','scripts/r98-studio-glb-readiness/fixtures.json','scripts/r98-studio-glb-readiness/desired-native.rs.txt','apps/studio/src/r98_glb_readiness_tests.rs','apps/studio/src/r98_glb_readiness_desired_tests.rs'):
  assert G(T,'show','HEAD:'+n)==G(B,'show','HEAD:'+n)==safe(T/n)==safe(B/n),n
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
 assert o['schema']=='tria-r99-studio-build-origin-v1'and o['source']=={'commit':bc,'tree':bt}and o['studio']==built
 if o['mode']=='reused_verified_main_pages':
  assert a.expect=='old'and o['compileOrigin']['runId']!=s['runId']and (bc,bt)==('e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6','acf18318eb029c753c62fce635bb7348dee7d4f6')and o['compileOrigin']=={'runId':52704164308,'attempt':1,'job':'build'}
  assert built=={'bytes':3629974,'sha256':'0e6f87347acb4b1c0aeea2c0ad7ff3d7caf64e9c4458a6272241420954f76b58','bindingSha256':'d5705f8286a6301d7e15f4d4140785fd46c28c780cf8623d166168890b0ba4b9','bindingBytes':37892,'embeddedWasmSha256':'ed0bc9378bc73a0c9199e34f5b691cd8f3b41fca55757999502fb0668431dd58','inputCount':318,'inputSha256':'1ed3ca2782dfc32041416685e5e8e18dd59e662420f8511bd48879bceb22f6f9'}
 else:assert a.expect=='desired'and o['mode']=='fresh_for_observation'and o['compileOrigin']=={k:s[k]for k in('runId','attempt','job')}
 assert strict(a.expected_host.read_bytes())=={k:s[k]for k in('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
TROOT='scripts/r99-studio-textured-gltf-trio'
TRIO='r99-textured-trio.gltf';TPAIR='r99-textured-pair.gltf';EMBED='r99-textured-embedded.gltf';TBIN='R99Geometry.bin';PNG='R99Texture.png';TNODE='R99TexturedTile'
LEFT='R75PairRed';RIGHT='R75PairBlue';GLB='r75-embedded.glb'
TOPEN='open-textured-gltf';TSCOPE='textured-gltf-import-scope';TFILE='textured-gltf-file';RETRY='retry-local-import'
TTEXT='Open one .gltf, its named .bin, and one named .png together. Files stay local. URLs, folders and other sidecars are not supported.'
OLD_SCOPE='Open one supported local asset, or a .gltf and its single named .bin companion together. Files stay local. URLs, folders and other sidecars are not supported.'
OLD_TRIPLE='Could not load asset: Choose exactly one .gltf and one .bin companion together.'
OLD_IMAGE='Could not load asset: External images and other sidecars are not supported; choose one .gltf and its named .bin companion.'
PAIR_ERROR='unsupported asset feature: external image dependencies in buffer-only glTF inspection'
LEGACY_ROWS=['local','selected','edited','anchor','legacy-triple','legacy-image','legacy-cancel','legacy-pair','legacy-embedded','legacy-json','legacy-glb-denied','final-static','selected2','edited2','anchor2']
TARGET_DENIALS=['count-two','duplicate-role','oversized','wrong-name','case-name','short-bin','truncated-png','unused-png','mime-conflict','uri-path','uri-percent','uri-url','duplicate-image','malformed-json']
TARGET_ROWS=TARGET_DENIALS+['target-timeout','target-cancel','stale-edited','trio-first','trio-second','trio-json','trio-glb-denied']
TEXTURED={'legacy-pair','legacy-embedded','legacy-json','legacy-glb-denied','trio-first','trio-second','trio-json','trio-glb-denied'}
UNSELECTED={'local','final-static'}|TEXTURED
WIRES={"r99-textured-trio.gltf":{"bytes":1276,"sha256":"6e58a69840a2ca89e6ce9bf3ce9515353d5399b0bc99357929cea56ce6086a59"},"R99Geometry.bin":{"bytes":408,"sha256":"51510ebc51ba50655f61f8abdc1507db53ef9e006adef35f633b2f41b614b0c0"},"R99Texture.png":{"bytes":86,"sha256":"a108791d9edc1d9c37644a45ce29d4a20e479711db97daf85375b82924e8fa22"},"r99-textured-pair.gltf":{"bytes":1400,"sha256":"8b47af02391e8d874f94a5ddbb78fe3044093762f7a157823c5cdd76326f9fb6"},"r99-textured-embedded.gltf":{"bytes":1966,"sha256":"ca1c52c9990b26f0ae8b7dca6509bd3a16a3b674b2ed5c9d771df12cdaf1556c"}}
LEGACY_GLB={'bytes':1264,'sha256':'86056c2dc0245990b4bc6cb02f964f784f6405a10c31bb2eec57a426247c3004'}
POS=[(-1,-1,0),(-.25,-1,0),(-.625,-.25,0),(.25,-1,0),(1,-1,0),(.625,-.25,0),(-1,.25,0),(-.25,.25,0),(-.625,1,0),(.25,.25,0),(1,.25,0),(.625,1,0)]
UV=[(u,v)for u,v in ((.25,.25),(.75,.25),(.25,.75),(.75,.75))for _ in range(3)]
RGBA=bytes([255,0,0,255,0,255,0,255,0,0,255,255,255,255,0,255])
NATIVE_DENIALS=['missing-png','wrong-png','case-png','wrong-bin','case-bin','short-bin','bad-png-magic','magic-valid-truncated','unused-magic-valid-truncated','relative-path','percent-path','url','mime-conflict','duplicate-image-declaration','duplicate-buffer-declaration','extra-external-image','cross-role-alias','role-swapped','alternate-image-source','malformed-json','combined-cap']

def wires(root,d=None):
 raw=safe(root/TROOT/'fixtures.json');q=strict(raw);assert q['schema']=='tria-r99-authored-local-textured-gltf-trio-v1' and set(q['files'])==set(WIRES)
 b={n:base64.b64decode(v['base64'],validate=True)for n,v in q['files'].items()};assert {n:pair(v)for n,v in b.items()}==WIRES
 assert all({k:v[k]for k in ('bytes','sha256')}==WIRES[n] for n,v in q['files'].items())
 assert q['positions']==[list(x)for x in POS] and q['uv']==[list(x)for x in UV] and q['pngRgba']==list(RGBA) and q['pngDimensions']==[2,2] and q['indices']==list(range(12))
 geom=struct.pack('<96f12H',*(v for p in POS for v in p),*([0,0,1]*12),*(v for p in UV for v in p),*range(12));assert b[TBIN]==geom
 png=b[PNG];assert png[:8]==b'\x89PNG\r\n\x1a\n';offset=8;chunks=[]
 while offset<len(png):
  size,kind=struct.unpack_from('>I4s',png,offset);data=png[offset+8:offset+8+size]
  assert len(data)==size and struct.unpack_from('>I',png,offset+8+size)[0]==binascii.crc32(kind+data)&0xffffffff
  chunks.append((kind,data));offset+=12+size
 assert offset==len(png) and [k for k,v in chunks]==[b'IHDR',b'IDAT',b'IEND'] and chunks[0][1]==struct.pack('>IIBBBBB',2,2,8,6,0,0,0) and chunks[2][1]==b''
 assert zlib.decompress(chunks[1][1])==b'\0'+RGBA[:8]+b'\0'+RGBA[8:]
 src=strict(b[TRIO]);assert src['buffers']==[{'byteLength':408,'uri':TBIN}]and src['images']==[{'uri':PNG,'mimeType':'image/png'}]
 assert src['nodes']==[{'name':TNODE,'mesh':0}]and src['scenes']==[{'nodes':[0]}]and src['scene']==0
 assert src['samplers']==[{'magFilter':9728,'minFilter':9728,'wrapS':33071,'wrapT':33071}]and src['textures']==[{'sampler':0,'source':0}]
 assert src['meshes'][0]['primitives']==[{'attributes':{'POSITION':0,'NORMAL':1,'TEXCOORD_0':2},'indices':3,'material':0}]
 assert src['materials'][0]['extensions']=={'KHR_materials_unlit':{}}and src['materials'][0]['pbrMetallicRoughness']=={'baseColorFactor':[1,1,1,1],'baseColorTexture':{'index':0}}
 assert [{k:v[k]for k in ('buffer','byteOffset','byteLength')}for v in src['bufferViews']]==[dict(buffer=0,byteOffset=o,byteLength=n)for o,n in [(0,144),(144,144),(288,96),(384,24)]]
 assert [(x['bufferView'],x['componentType'],x['count'],x['type'])for x in src['accessors']]==[(0,5126,12,'VEC3'),(1,5126,12,'VEC3'),(2,5126,12,'VEC2'),(3,5123,12,'SCALAR')]
 p=b'data:image/png;base64,'+base64.b64encode(b[PNG]);g=b'data:application/octet-stream;base64,'+base64.b64encode(geom)
 assert b[TPAIR]==b[TRIO].replace(PNG.encode(),p)and b[EMBED]==b[TPAIR].replace(TBIN.encode(),g)
 rs=safe(root/TEST[0]).decode();assert re.search(r'const SOURCE: &str = r#"(.*?)"#;',rs).group(1).encode()==b[TRIO]
 assert bytes(int(x.strip())for x in re.search(r'const PNG: \[u8; 86\] = \[(.*?)\];',rs,re.S).group(1).split(',')if x.strip())==b[PNG]
 for name,vals in [('POS',[x for t in POS for x in t]),('UV',[x for t in UV for x in t])]:
  s=re.search(r'const '+name+r': \[f32; \d+\] = \[(.*?)\];',rs,re.S).group(1)
  assert [float(x.strip())for x in s.split(',')if x.strip()]==vals
 oldraw=safe(root/TEST[-1]);old=strict(oldraw);assert old['schema']=='tria-r96-admitted-r75-literal-wires-v1'
 oldglb=base64.b64decode(old['files'][GLB]['base64'],validate=True);assert pair(oldglb)==LEGACY_GLB
 if d is not None:assert d['wires']==WIRES and d['fixtureSource']==pair(raw)and d['legacyFixtureSource']==pair(oldraw)
 return b,oldglb,pair(raw)

def color_count(b):
 counts=[0,0,0,0]
 for r,g,z,a in struct.iter_unpack('4B',b):
  counts[0]+=r>100 and r>2*g and r>2*z;counts[1]+=g>100 and g>2*r and g>2*z
  counts[2]+=z>100 and z>2*r and z>2*g;counts[3]+=r>100 and g>100 and r>2*z and g>2*z
 assert all(x>8 for x in counts),counts
 return counts
def depth_check(b):
 assert len(b)==49152
 z=[v[0]for v in struct.iter_unpack('<f',b)];assert all(isfinite(x)for x in z)and any(x<1 for x in z)
def nid(x):assert type(x)is int and 0<x<2**53;return x
def texture_tree(t,selected=False):
 assert set(t)=={'tree','parents'}and len(t['tree'])==1
 n=t['tree'][0];i=nid(n['id']);assert n==dict(id=i,name=TNODE,depth=0,visible=True,selected=selected)and t['parents']==[dict(nodeId=str(i),parentId=None)]
 return i
def texture_omissions(x):assert any(y['code']=='textures'and y['path']=='materials[0]'and 'not stored'in y['message']for y in x)
def native(a,want,w):
 N=a.native.resolve();seen=set();read=lambda n:safe(N/n)
 def get(n):
  assert n not in seen;seen.add(n);return read(n)
 for n,b in w.items():assert get(n)==b
 vals={}
 for n in ('direct-external','direct-embedded'):
  r=get(n+'.rgba');z=get(n+'.depth');assert len(r)==49152;color_count(r);depth_check(z);vals[n]=(r,z)
 assert vals['direct-external']==vals['direct-embedded']
 shots={};seq=['old-pair','old-embedded','old-before','old-after']+(['desired-reference','desired-trio','desired-before','desired-after']if want else [])
 for n in seq:
  r,z,j,t,o=[get(n+'.'+x)for x in ('rgba','depth','json','tree.json','omissions.txt')]
  assert len(r)==49152;depth_check(z);assert TNODE in j.decode();strict(j);i=texture_tree(strict(t),n.endswith(('-before','-after')))
  om=o.decode().splitlines();assert any(x.startswith('textures|materials[0]|')and 'not stored'in x for x in om)
  if not n.endswith(('-before','-after')):color_count(r)
  shots[n]={'rgba':r,'depth':z,'doc':j,'tree':t,'omissions':o,'id':i}
 for a0,b0 in [('old-pair','old-embedded')]+([('desired-reference','desired-trio')]if want else []):
  x,y=shots[a0],shots[b0];assert all(x[k]==y[k]for k in ('rgba','depth','doc','omissions'))and x['id']<y['id']
 if want:assert all(shots['old-pair'][k]==shots['desired-trio'][k]for k in ('rgba','depth','doc','omissions')) # Different actual test processes: no ID ordering claim.
 for a0,b0 in [('old-before','old-after')]+([('desired-before','desired-after')]if want else []):assert shots[a0]==shots[b0]
 assert get('old-denial.txt')==(PAIR_ERROR+'\n').encode()
 if want:
  den=strict(get('desired-denials.json'));assert [x['name']for x in den]==NATIVE_DENIALS and all(set(x)=={'name','message'}and isinstance(x['message'],str)and 0<len(x['message'])<4096 for x in den)
  wantlog=a.desired_native_log.read_bytes();assert a.desired_native_exit.read_bytes()==b'0\n' and len(re.findall(rb'^test result: ok\. 1 passed; 0 failed;',wantlog,re.M))==1
  assert re.findall(rb'(?m)(?:^| \.\.\. )R99_TRIO_NATIVE_DENIAL ([\w-]+)$',wantlog)==[x.encode()for x in NATIVE_DENIALS]
  assert wantlog.count(b'R99_TRIO_NATIVE_DESIRED positive=1 embedded=1 denied=21 retained_anchor=1')==1
 else:assert not a.desired_native_log and not a.desired_native_exit
 log=a.native_log.read_bytes();assert a.native_exit.read_bytes()==b'0\n'and len(re.findall(rb'^test result: ok\. 2 passed; 0 failed;',log,re.M))==1
 assert log.count(b'R99_TRIO_NATIVE_REFERENCE resolver=2 embedded_resolver=0 triangles=4 texture=2x2 nearest=1 paired=1 embedded=1')==1
 assert log.count(b'R99_TRIO_NATIVE_OLD_GAP pair_denied=1 single_missing=1 retained_anchor=1')==1
 markers=re.findall(rb'(?m)(?:^| \.\.\. )R99_TRIO_NATIVE_SHOT ([\w-]+) (\d+) (\d+) (\d+) (\d+)$',log+(b'\n'+wantlog if want else b''))
 assert len(markers)==len(seq) and {x[0].decode()for x in markers}==set(seq)
 for name,u,r,i,chosen in markers:
  n=name.decode();sel=n.endswith(('-before','-after'));assert (int(u),int(r),int(i),int(chosen))==(0,int(sel),shots[n]['id'],shots[n]['id']if sel else 0)
 assert len(seen)==(51 if want else 30) and {x.name for x in N.iterdir()}==seen and all(x.is_file()and not x.is_symlink()for x in N.iterdir())
 return {'nativeRawFiles':len(seen),'nativeReferenceTests':2,'nativeDesiredTests':int(want),'desiredDenied':21 if want else 0,'oldTrueNegative':True,'raw':{n:pair(read(n))for n in sorted(seen)},'nativeLog':pair(log)}

def problem(s,msg=None):
 assert s['notice']['role']=='status' and s['scope']==OLD_SCOPE and s['openDescribedBy']=='local-pair-import-scope'
 t=s['target'];assert t['counts']==[1,1,1,1];v=msg is not None
 assert t['group']==dict(hidden=not v,visible=v,role='region',label='Last local asset import problem',live=None,liveDescendants=0)
 assert t['message']==dict(text=msg or '',role=None,live=None)
 for b,label in [(t['retry'],'Choose files again'),(t['dismiss'],'Dismiss')]:
  assert b['tag']=='BUTTON'and b['type']=='button'and b['text']==label and b['disabled']==(not v or s['busy'])and b['tabIndex']==(0 if v and not s['busy'] else -1) and b['ariaDisabled']==str(not v or s['busy']).lower() and 'local-import-problem-message'in b['describedBy'].split()and b['visible']==v

def target(s,want):
 a=s['trio']
 if not want:assert a==dict(counts=[0,0,0],method=False,button=None,scope=None,input=None);return
 assert a['counts']==[1,1,1]and a['method']is True
 b=a['button'];assert (b['tag'],b['type'],b['text'],b['describedBy'],b['disabled'],b['ariaDisabled'],b['tabIndex'])==('BUTTON','button','Open textured glTF',TSCOPE,s['busy'],str(s['busy']).lower(),-1 if s['busy']else 0)
 assert (a['scope']['text'],a['scope']['live'],a['scope']['role'])==(TTEXT,None,None)
 if s['tab']=='tab-scenes':assert b['visible']and a['scope']['visible']
 assert a['input']==dict(type='file',hidden=True,accept=['.bin','.gltf','.png'],multiple=True)

STABLE=['scene','name','t','yaw','pitch','zoom','playing','busy','dragging','backend','engine','physical','staticExport','address','settings','direct','groupFrame','undo','redo','tree','parents','nativeName','picked','branch','translation','restoreNative','gizmo','history','readiness']
def stable(a,b,rows,states,serial=True):
 for k in STABLE:exact(states[a][k],states[b][k])
 exact([{k:v for k,v in x.items()if k!='tabIndex'}for x in states[a]['hierarchy']],[{k:v for k,v in x.items()if k!='tabIndex'}for x in states[b]['hierarchy']])
 if serial:assert states[a]['serial']==states[b]['serial']
 assert rows[a]==rows[b]
def raw_equal(a,b,rows,keys):assert all(rows[a][k]==rows[b][k]for k in keys)

def glb(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b));n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON'and n%4==0
 j=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0'and z%4==0 and 28+n+z==len(b) and j['asset']['version']=='2.0'

def action(a,view,id,new=False):
 assert a['id']==a['event']['id']==id and a['event']['trusted']is True and a['activation']==('keyboard'if view=='desktop'else'touch')
 assert (a['event']['detail']==0)==(view=='desktop')
 r=a['rect'];w,h=a['viewport'];assert r['w']>=44 and r['h']>=(44 if new or view=='mobile'else 38)and r['x']>=-1 and r['y']>=-1 and r['x']+r['w']<=w+1 and r['y']+r['h']<=h+1 and a['scrollWidth']<=w+1 and a['centerHit']
 if view=='desktop':assert a['focus']['id']==id and a['focus']['focusVisible']and a['focus']['documentHasFocus']and a['focus']['outlineWidth']>=2
def chooser(a,view,id,route,selected,reads=None):
 action(a['action'],view,id,id in(RETRY,TOPEN));assert a['chooserDelta']==1 and type(a['readStart'])is int and a['readStart']>=0
 assert a['input']==(dict(id=TFILE,accept=['.bin','.gltf','.png'],multiple=True)if route=='trio'else dict(id='file',accept=['.bin','.exr','.glb','.gltf','.hdr','.obj','.otf','.ply','.ttf'],multiple=True))
 assert a['selected']==[dict(name=n,bytes=b if isinstance(b,int)else len(b))for n,b in selected]
 if reads is not None:assert a['reads']==reads
 else:
  assert 1<=len(a['reads'])<=3 and len({x['name']for x in a['reads']})==len(a['reads'])and all(x in a['selected']for x in a['reads'])
def all_reads(a):assert sorted(a['reads'],key=lambda x:x['name'])==sorted(a['selected'],key=lambda x:x['name'])
def focused(a,s):assert s['active']['documentHasFocus']and s['active']['id']not in ('file',TFILE);i=a['beforeFilesFocus']['id'];assert i not in('open',TOPEN,RETRY)or s['active']['id']==i

def browser(a,d,want,w,old):
 E=a.evidence.resolve();seen=set();view_results=[]
 def get(n):
  assert n not in seen;seen.add(n);return safe(E/n)
 for lane,(view,width,height) in zip(d['lanes'],VIEWS,strict=True):
  assert (lane['view'],lane['w'],lane['h'],lane['want'])==(view,width,height,want)
  expected=LEGACY_ROWS+(TARGET_ROWS if want else []);assert list(lane['caps'])==expected
  rows={};states={};before=len(seen)
  target(lane['cold'],want);problem(lane['cold']);assert lane['skip']['id']=='studio-skip-viewport'
  for name in expected:
   q=lane['caps'][name];s=q['state'];states[name]=s;target(s,want)
   assert s['scene']==10 and s['backend']=='CPU · Rust/WASM' and not any(s[k]for k in ('playing','busy','dragging'))and s['nativeName'] in ('',LEFT) and s['picked']==(s['nativeName']or'—')
   assert (s['undo'],s['redo'])==(s['history']['undoCount']>0,s['history']['redoCount']>0)
   assert s['staticExport']==(name not in TEXTURED)and s['readiness']==('unsupported_source'if name in TEXTURED else'ready')
   assert q['asset'] is None if name in TEXTURED else q['asset'] is not None
   assert q['branch'] is None if name in UNSELECTED else q['branch'] is not None
   ext={'pixels':'rgba','document':'json','packet':'packet.json','hierarchy':'tree.json','asset':'glb','branch':'branch.glb'};assert set(q)=={'state',*ext}
   raw={}
   for k,x in ext.items():
    v=q[k]
    if v is None:raw[k]=None;continue
    n=view+'-'+name+'.'+x;assert v['file']==n;b=get(n);assert {i:v[i]for i in ('bytes','sha256')}==pair(b);raw[k]=b
    if k=='pixels':assert v['w']*v['h']*4==len(b) and [v['w'],v['h']]==s['physical']and v['serial']==s['serial']
    if k in ('asset','branch'):glb(b)
   packet=strict(raw['packet']);assert packet['document'].encode()==raw['document'] and isinstance(packet['omissions'],list);strict(raw['document'])
   tree=strict(raw['hierarchy']);assert tree==dict(tree=s['tree'],parents=s['parents']);rows[name]=raw
   if name in TEXTURED:
    texture_tree(tree);texture_omissions(packet['omissions']);assert not s['undo']and not s['redo']and not s['nativeName'];color_count(raw['pixels'])
   else:
    assert len(s['tree'])==2 and [x['name']for x in s['tree']]==[LEFT,RIGHT]and [nid(x['id'])for x in s['tree']]==sorted({x['id']for x in s['tree']})
  act=lane['actions'];dl=lane['downloads'];target(lane['cold'],want)
  for name in ('local','legacy-triple','legacy-image','legacy-cancel','legacy-pair','legacy-embedded','final-static'):
   req={'local':('open',[(GLB,old)]),'legacy-triple':('open',[(TRIO,w[TRIO]),(TBIN,w[TBIN]),(PNG,w[PNG])]),'legacy-image':(RETRY,[(TRIO,w[TRIO]),(TBIN,w[TBIN])]),'legacy-cancel':(RETRY,[]),'legacy-pair':(RETRY,[(TPAIR,w[TPAIR]),(TBIN,w[TBIN])]),'legacy-embedded':('open',[(EMBED,w[EMBED])]),'final-static':('open',[(GLB,old)])}
   id,files=req[name];r=[] if name in ('legacy-triple','legacy-cancel')else [{'name':TRIO,'bytes':len(w[TRIO])}]if name=='legacy-image'else None
   chooser(act[name],view,id,'legacy',files,r)
   if name in ('local','legacy-pair','legacy-embedded','final-static'):all_reads(act[name])
   if name in ('legacy-triple','legacy-image','legacy-cancel'):focused(act[name],states[name])
  for n in ('legacy-triple','legacy-image','legacy-cancel'):
   stable('anchor',n,rows,states);problem(states[n],OLD_TRIPLE if n=='legacy-triple'else OLD_IMAGE)
  for n in ('local','legacy-pair','legacy-embedded','legacy-json','legacy-glb-denied','final-static'):problem(states[n])
  for start,edited,anchor in [('selected','edited','anchor'),('selected2','edited2','anchor2')]:
   assert not states[start]['undo']and not states[start]['redo']and states[edited]['undo']and not states[edited]['redo'] and not states[anchor]['undo']and states[anchor]['redo']
   assert states[edited]['translation']['translation']==[-.25,0,0]and states[start]['serial']<states[edited]['serial']<states[anchor]['serial']
   raw_equal(start,anchor,rows,['pixels','document','packet','hierarchy','asset','branch']);assert rows[start]['pixels']!=rows[edited]['pixels']
  action(act['translate']['action'],view,'apply-local-translation',True);action(act['undo'],view,'undo-edit',True);action(act['translate2']['action'],view,'apply-local-translation',True);action(act['undo2'],view,'undo-edit',True)
  raw_equal('legacy-pair','legacy-embedded',rows,['pixels','document','packet'])
  raw_equal('local','final-static',rows,['pixels','document','packet','asset'])
  stable('legacy-embedded','legacy-json',rows,states);stable('legacy-json','legacy-glb-denied',rows,states)
  action(act['legacy-glb-denied'],view,'export-glb');assert states['legacy-glb-denied']['notice']['text']=='Open a supported unanimated local static triangle-mesh GLB.'
  assert lane['ids']==[n['id']for n in states['local']['tree']]and lane['last']==[n['id']for n in states['final-static']['tree']]
  pid,eid=lane['referenceIds'];assert pid==states['legacy-pair']['tree'][0]['id']and eid==states['legacy-embedded']['tree'][0]['id']and lane['ids'][-1]<pid<eid<lane['last'][0]
  for k,n in [('legacy','legacy-embedded')]+([('trio','trio-second')]if want else []):
   q=dl[k];action(q['action'],view,'export-json');file=view+'-'+k+'.download.json';assert q['file']==file and q['filename']=='Tria-Studio-local-asset.json';b=get(file);assert {x:q[x]for x in('bytes','sha256')}==pair(b)and b==rows[n]['document']and q['omissions']==strict(rows[n]['packet'])['omissions']
  assert lane['witnesses']['pair']==color_count(rows['legacy-pair']['pixels'])==lane['witnesses']['embedded']==color_count(rows['legacy-embedded']['pixels'])
  if want:
   orig=w[TRIO]
   def alt(x,y):
    assert orig.count(x)==1;return orig.replace(x,y)
   plans={
    'count-two':[(TRIO,orig),(TBIN,w[TBIN])],
    'duplicate-role':[(TRIO,orig),(TBIN,w[TBIN]),('Other.bin',w[TBIN])],
    'oversized':[(TRIO,orig),(TBIN,w[TBIN]),(PNG,64*1024*1024)],
    'wrong-name':[(TRIO,orig),(TBIN,w[TBIN]),('wrong.png',w[PNG])],
    'case-name':[(TRIO,orig),(TBIN,w[TBIN]),('r99texture.png',w[PNG])],
    'short-bin':[(TRIO,orig),(TBIN,w[TBIN][:407]),(PNG,w[PNG])],
    'truncated-png':[(TRIO,orig),(TBIN,w[TBIN]),(PNG,w[PNG][:16])],
    'unused-png':[(TRIO,alt(b',"baseColorTexture":{"index":0}',b'')),(TBIN,w[TBIN]),(PNG,w[PNG][:16])],
    'mime-conflict':[(TRIO,alt(b'"mimeType":"image/png"',b'"mimeType":"image/jpeg"')),(TBIN,w[TBIN]),(PNG,w[PNG])],
    'uri-path':[(TRIO,alt(b'"uri":"R99Texture.png"',b'"uri":"textures/R99Texture.png"')),(TBIN,w[TBIN]),(PNG,w[PNG])],
    'uri-percent':[(TRIO,alt(b'"uri":"R99Texture.png"',b'"uri":"textures%2FR99Texture.png"')),(TBIN,w[TBIN]),(PNG,w[PNG])],
    'uri-url':[(TRIO,alt(b'"uri":"R99Texture.png"',b'"uri":"https://example.invalid/R99Texture.png"')),(TBIN,w[TBIN]),(PNG,w[PNG])],
    'duplicate-image':[(TRIO,alt(b'"images":[{"uri":"R99Texture.png","mimeType":"image/png"}]',b'"images":[{"uri":"R99Texture.png","mimeType":"image/png"},{"uri":"R99Texture.png","mimeType":"image/png"}]')),(TBIN,w[TBIN]),(PNG,w[PNG])],
    'malformed-json':[(TRIO,b'{'),(TBIN,w[TBIN]),(PNG,w[PNG])]}
   patterns=[r'exactly one|three',r'exactly one|three|png|role',r'64 MiB|limit',r'name|companion|png',r'name|companion|png',r'short|buffer|length|bin',r'png|image|decode',r'png|image|texture',r'png|mime|image',r'basename|path|local|filename|name',r'basename|path|local|filename|name',r'basename|path|local|filename|name|url',r'image|exactly one|duplicate',r'json|parse|syntax|expected|eof']
   for n,pattern in zip(TARGET_DENIALS,patterns,strict=True):
    chooser(act[n],view,TOPEN,'trio',plans[n],[]if n in TARGET_DENIALS[:3]else None);stable('anchor2',n,rows,states)
    msg=states[n]['notice']['text'];assert msg.startswith('Could not load asset: ')and re.search(pattern,msg,re.I);problem(states[n],msg);focused(act[n],states[n])
   for n in ('target-timeout','target-cancel'):stable('anchor2',n,rows,states);problem(states[n],states['malformed-json']['notice']['text'])
   assert states['target-timeout']['notice']['hidden']
   chooser(act['target-cancel'],view,RETRY,'trio',[],[]);focused(act['target-cancel'],states['target-cancel'])
   chooser(act['stale'],view,TOPEN,'trio',[(TRIO,orig),(TBIN,w[TBIN]),(PNG,w[PNG])]);assert act['stale']['reads'][0]['name']==TRIO
   action(act['busyOpen'],view,'open');action(act['staleRedo'],view,'redo-edit',True)
   z=act['staleEvidence'];assert z['chooserDeltaBusy']==0 and z['during']['busy']and z['during']['history']['redoCount']==1;target(z['during'],True)
   assert z['during']['target']['retry']['disabled']and z['during']['target']['dismiss']['disabled']and z['intervened']['busy']and z['intervened']['history']['undoCount']==1 and z['intervened']['nativeName']==LEFT and z['intervened']['translation']['translation']==[-.25,0,0]
   stable('edited2','stale-edited',rows,states,False);assert states['stale-edited']['serial']>states['anchor2']['serial']and re.search(r'stale|changed|again|superseded',states['stale-edited']['notice']['text'],re.I);problem(states['stale-edited'],states['stale-edited']['notice']['text'])
   if z['intervened']['active']['id']=='redo-edit':assert states['stale-edited']['active']['id']=='redo-edit'
   for n,id,files in [('trio-first',RETRY,[(PNG,w[PNG]),(TBIN,w[TBIN]),(TRIO,orig)]),('trio-second',TOPEN,[(TRIO,orig),(PNG,w[PNG]),(TBIN,w[TBIN])])]:
    chooser(act[n],view,id,'trio',files);all_reads(act[n]);problem(states[n]);raw_equal('legacy-embedded',n,rows,['pixels','document','packet']);assert lane['witnesses']['first'if n.endswith('first')else'second']==color_count(rows[n]['pixels'])==lane['witnesses']['embedded']
   assert lane['last'][-1]<states['trio-first']['tree'][0]['id']<states['trio-second']['tree'][0]['id']
   if act['trio-first']['beforeFilesFocus']['id']==RETRY:assert states['trio-first']['active']['id']==TOPEN
   stable('trio-second','trio-json',rows,states);stable('trio-json','trio-glb-denied',rows,states);action(act['trio-glb-denied'],view,'export-glb');assert states['trio-glb-denied']['notice']['text']=='Open a supported unanimated local static triangle-mesh GLB.'
   assert lane['chooserCount']==25 and lane['downloadCount']==2 and set(dl)=={'legacy','trio'} and len(seen)-before==200
  else:assert lane['chooserCount']==7 and lane['downloadCount']==1 and set(dl)=={'legacy'} and len(seen)-before==81
  view_results.append(dict(view=view,actualTarget=want,rows=len(expected),files=len(seen)-before,actualChoosers=lane['chooserCount'],actualDownloads=lane['downloadCount'],oldLiteralAtomic=True,desiredDenials=len(TARGET_DENIALS)if want else 0,staleRedoRetained=want))
 for q,(v,w0,h0) in zip(d['noJs'],VIEWS,strict=True):
  assert (q['view'],q['w'],q['h'])==(v,w0,h0)and q['skipHidden']and q['noscript']
  assert q['counts']==[int(want)]*3 and q['hidden']==[True]*3 and q['button']==(dict(disabled=True,tabIndex=-1,aria='true')if want else None)
 assert len(seen)==(400 if want else 162) and {q.name for q in E.iterdir()}==seen and all(q.is_file()and not q.is_symlink()for q in E.iterdir())
 return {'rawFiles':len(seen),'views':view_results,'noJs':2,'raw':{n:pair(safe(E/n))for n in sorted(seen)}}

def verify(a,d):
 want=a.expect=='desired';assert d['schema']=='tria-r99-studio-textured-gltf-trio-v1' and d['scope']==SCOPE and d['playwright']=='1.62.1' and d['targetPassed'] is want and d['signals']==dict(errors=[],external=[],http=[])
 assert a.runner_exit.read_bytes()==(b'0\n'if want else b'1\n')
 built=provenance(a,d);w,g,fp=wires(a.test_source.resolve(),d);n=native(a,want,w);b=browser(a,d,want,w,g)
 return {'classification':'observed_textured_gltf_trio'if want else'observed_missing_textured_gltf_trio','scope':SCOPE,'source':d['source'],'studio':built,'fixtureSource':fp,'actualTargetLanes':2 if want else 0,'allExact':True,'raw':pair(a.raw.read_bytes()),'native':n,'browser':b,'rawFiles':n['nativeRawFiles']+b['rawFiles'],'noJs':2}

def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'));p.add_argument('--raw',type=Path);p.add_argument('--runner-exit',type=Path);p.add_argument('--test-source',type=Path);p.add_argument('--build-source',type=Path);p.add_argument('--pages',type=Path);p.add_argument('--binding',type=Path);p.add_argument('--origin',type=Path);p.add_argument('--expected-origin-sha');p.add_argument('--expected-host',type=Path);p.add_argument('--evidence',type=Path);p.add_argument('--native',type=Path);p.add_argument('--native-log',type=Path);p.add_argument('--native-exit',type=Path);p.add_argument('--desired-native-log',type=Path);p.add_argument('--desired-native-exit',type=Path);a=p.parse_args()
 if a.self_test:
  assert a.test_source;wires(a.test_source.resolve());print('R99 parser-only exact authored PNG, typed geometry and literal companion wires; no native/browser claim');return
 assert a.expect and all(getattr(a,k)for k in ('raw','runner_exit','test_source','build_source','pages','binding','origin','expected_origin_sha','expected_host','evidence','native','native_log','native_exit'))
 if a.expect=='desired':assert a.desired_native_log and a.desired_native_exit
 d=strict(a.raw.read_bytes());print(json.dumps(verify(a,d),sort_keys=True,indent=2))
if __name__=='__main__':main()
