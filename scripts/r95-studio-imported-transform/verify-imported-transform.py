"""R95 strict archived-only imported transform proof; no runtime in verifier."""
from pathlib import Path
from hashlib import sha256
from math import isfinite,sin,cos,pi
import argparse,base64,gzip,json,re,struct,subprocess,sys,io
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual explicit restore of selected imported local TRS; independent existing edit reference, exact f64 stale checks, undo, camera and export controls'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria-assets/fixtures/ribbon.glb')
TEST=('apps/studio/src/r95_restore_imported_transform_tests.rs','scripts/r95-studio-imported-transform/browser.cjs','scripts/r95-studio-imported-transform/verify-imported-transform.py')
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
 assert d['animated']==pair(safe(B/NATIVE[-1]))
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
 assert o['schema']=='tria-r95-studio-build-origin-v1'and o['source']=={'commit':bc,'tree':bt}and o['studio']==built
 if o['mode']=='reused_verified_main_pages':
  assert a.expect=='old'and o['compileOrigin']['runId']!=s['runId']and (bc,bt)==('0731e1a952ef822f22d5fb06f9b22034133d00d1','fba0c244d55cec7f75e333a726ad1a1f27dfd27b')and o['compileOrigin']=={'runId':int('52562774215'),'attempt':1,'job':'build'}
 else:assert a.expect=='desired'and o['mode']=='fresh_for_observation'and o['compileOrigin']=={k:s[k]for k in('runId','attempt','job')}
 assert strict(a.expected_host.read_bytes())=={k:s[k]for k in('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
NAMES=['R95Parent', 'R95Target', 'R95Leaf', 'R95Hidden', 'R95Peer']
PARENTS=[None,0,1,1,0]
RENAMED="R95TargetEdited"
WIRES={'negative': {'bytes': 2196, 'sha256': '1ca98ff6863718ef5e43ad073d6890c706e9b237f04cb2029dee576f07f0b72d'}, 'singular': {'bytes': 2208, 'sha256': '4bd466e546f00dc843e687372ef04c77bc0a9e54b240d376633929206bd6b9ad'}, 'static': {'bytes': 2196, 'sha256': 'baa65ec92297dbad15665eeed292ed6266dbedbca008d0a5782aeaf3465aa566'}, 'zero': {'bytes': 2192, 'sha256': '1f63177ad5dd8fcb849d36232387c35913f573e68f686b7a498afb1a57d3c48a'}}
NATIVE_ROWS=['selected', 'translated', 'translation-undone', 'translation-redone', 'scaled', 'rotated', 'ready', 'reference-restored', 'reference-undo', 'reference-redo', 'returned', 'fresh', 'singular-edited']
COMMON=['builtin', 'builtin-selected', 'local', 'selected', 'translation-draft', 'translated', 'translation-undone', 'translation-redone', 'scaled', 'rotated', 'hidden-selected', 'hidden', 'renamed', 'material', 'peer-selected', 'peer-edited', 'parent-selected', 'parent-framed', 'ready', 'ready-whole', 'ready-branch', 'gizmo-ready', 'gizmo-held', 'gizmo-cancelled', 'gizmo-hidden', 'manual-restored', 'manual-whole', 'manual-branch', 'manual-undone', 'returned', 'peer-tombstoned', 'peer-undone', 'fresh', 'fresh-selected', 'negative-selected', 'zero-selected', 'singular-selected', 'singular-hidden', 'singular-target', 'singular-gizmo-ready', 'singular-gizmo-held', 'singular-gizmo-committed', 'singular-edited', 'animated', 'animated-selected']
DENIALS=['builtin-denied', 'no-selection-denied', 'unchanged-redo', 'hidden-denied', 'stale-id', 'drag-denied', 'unknown-id', 'negative-id', 'fraction-id', 'unsafe-id', 'nan-id', 'inf-id', 'rounded-translation', 'rounded-scale', 'rounded-quaternion', 'stale-tuple', 'nan-value', 'infinite-value', 'huge-value', 'zero-scale', 'zero-quaternion', 'unchanged-restored', 'antipodal-noop', 'tombstone-denied', 'prior-id-denied', 'negative-source', 'zero-source', 'hidden-singular-denied', 'animated-denied']
EXTRA=['restored', 'restored-whole', 'restored-branch', 'restore-undo', 'restore-redo', 'antipode-other', 'antipode-current', 'antipode-undone', 'restore-undone']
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

def promoted(v):
 x=struct.unpack('<f',struct.pack('<f',number(v)))[0]
 return 0.0 if x==0 else x
def trs(t,q,s):return {'translation':list(map(promoted,t)),'rotation':list(map(promoted,q)),'scale':list(map(promoted,s))}
ORIG=trs([.1,.125,0],[0,0,.6,.8],[.75,1.1,1])
EDIT=trs([1,.2,0],[0,0,.8,.6],[1,.9,1.25])
PEER=[-.5,1,0];RGB=[.125,.625,.875,1]
def flat(t):return t['translation']+t['rotation']+t['scale']
def checked_trs(t,exact_promoted=False):
 assert set(t)=={'translation','rotation','scale'}
 out={k:vec(t[k],n)for k,n in [('translation',3),('rotation',4),('scale',3)]}
 if exact_promoted:
  assert all(x==promoted(x) and not(x==0 and str(x).startswith('-'))for x in flat(out))
 return out
def old_trs(s):
 x=s['legacy'];assert x['translation']and x['scale']and x['rotation']
 return trs(x['translation']['translation'],x['rotation']['rotation'],x['scale']['scale'])
def doc_trs(doc,i=1):
 n=doc['nodes'][i];return trs(vec(n['translation'],3),vec(n['rotation'],4),vec(n['scale'],3))
def glb_trs(node):
 return trs(vec(node.get('translation',[0,0,0]),3),vec(node.get('rotation',[0,0,0,1]),4),vec(node.get('scale',[1,1,1]),3))
def authored_wire(raw,k):
 assert pair(raw)==WIRES[k];j,b=glb_chunks(raw)
 pos=[.25,0,0,-.25,0,0,0,.25,0,0,-.25,0,0,0,.25,0,0,-.25]
 idx=[4,0,2,4,2,1,4,1,3,4,3,0,5,2,0,5,1,2,5,3,1,5,0,3]
 assert b==struct.pack('<36f24H',*pos,*[v*4 for v in pos],*idx)
 assert j['scene']==0 and j['scenes']==[{'nodes':[0]}] and [n['name']for n in j['nodes']]==NAMES and len(j['meshes'])==len(j['materials'])==4
 for i,n in enumerate(j['nodes']):
  assert n.get('children',[])==[q for q,p in enumerate(PARENTS)if p==i]
  assert n.get('mesh')==(None if i==0 else i-1)
 assert glb_trs(j['nodes'][0])==trs([1,.5,0],[0,0,1,0],[2,1,1])
 expected=ORIG
 if k in ('negative','zero'):expected={**ORIG,'scale':list(map(promoted,[-.75 if k=='negative' else 0,1.1,1]))}
 assert glb_trs(j['nodes'][1])==expected
 assert glb_trs(j['nodes'][2])==trs([.25,.125,0],[0,0,0,1],[1.5,1,1])
 assert glb_trs(j['nodes'][3])==trs([.125,.75,0],[0,0,0,1],[0 if k=='singular'else 1,1,1])
 assert glb_trs(j['nodes'][4])==trs([-.25,.875,.125],[0,0,0,1],[1,1,1])
 colors=[[.75,.25,.125,1],[.125,.75,.25,1],[.125,.25,.75,1],[.75,.75,.125,1]]
 for i,m in enumerate(j['meshes']):
  p=m['primitives'][0];assert p['attributes']=={'POSITION':0,'NORMAL':1}and p['indices']==2 and p['material']==i
  a=j['materials'][i];assert a['doubleSided']is (not (k=='static' and i==0)) and a['pbrMetallicRoughness']=={'baseColorFactor':colors[i],'metallicFactor':.25,'roughnessFactor':.5}
def named(j,n):
 rows=[x for x in j['nodes']if x['name']==n];assert len(rows)==1,n;return rows[0]
def target_glb(raw,current,renamed=True,hidden=True,branch=False,peer=True,color=True):
 j,b=glb_chunks(raw);names=[n['name']for n in j['nodes']];target=RENAMED if renamed else NAMES[1]
 order=[NAMES[0],target,NAMES[2]]+([]if hidden else[NAMES[3]])+([]if branch else[NAMES[4],'sun'])
 assert names==order,(names,order)
 assert glb_trs(named(j,target))==current and glb_trs(named(j,NAMES[0]))==trs([1,.5,0],[0,0,1,0],[2,1,1])
 assert glb_trs(named(j,NAMES[2]))==trs([.25,.125,0],[0,0,0,1],[1.5,1,1])
 if not branch:assert glb_trs(named(j,NAMES[4]))==trs(PEER if peer else[-.25,.875,.125],[0,0,0,1],[1,1,1])
 n=named(j,target);p=j['meshes'][n['mesh']]['primitives'][0];mat=j['materials'][p['material']]['pbrMetallicRoughness']
 assert vec(mat['baseColorFactor'],4)==(RGB if color else[.75,.25,.125,1]);assert number(mat['roughnessFactor'])==.5 and number(mat['metallicFactor'])==.25
 pos=decode(j,b,p['attributes']['POSITION'],3,{5126});assert pos==[(.25,0.,0.),(-.25,0.,0.),(0.,.25,0.),(0.,-.25,0.),(0.,0.,.25),(0.,0.,-.25)]
 assert decode(j,b,p['indices'],1,{5121,5123,5125})==[(x,)for x in (4,0,2,4,2,1,4,1,3,4,3,0,5,2,0,5,1,2,5,3,1,5,0,3)]
 if branch:assert 'mesh'not in named(j,NAMES[0]) and not j.get('extensions') and not j.get('cameras')
 return j,b

def sun_direction(j,az,el):
 rows=[n for n in j['nodes']if n['name']=='sun'];assert len(rows)==1 and rows[0]is j['nodes'][-1]
 n=rows[0];assert set(n)=={'name','rotation','extensions'};exact(n['extensions'],{'KHR_lights_punctual':{'light':0}})
 exact(j['extensions']['KHR_lights_punctual'],{'lights':[{'color':[1.0,.95689654,.9051724],'intensity':5.8,'type':'directional'}]})
 q=vec(n['rotation'],4);x,y,z,w=q;assert x<0 and y<0 and z==0 and w>0 and abs(sum(v*v for v in q)-1)<=2e-6
 actual=[-2*(x*z+w*y),-2*(y*z-w*x),-(1-2*(x*x+y*y))]
 expected=[-sin(az)*cos(el),-sin(el),-cos(az)*cos(el)]
 assert all(abs(a-b)<=2e-6 for a,b in zip(actual,expected,strict=True))
 return q
def whole_cross(browser_raw,native_raw,settings):
 assert settings['light']=='-16'and settings['elev']=='49'
 a,ab=glb_chunks(browser_raw);b,bb=glb_chunks(native_raw)
 bs=sun_direction(a,promoted(-16*pi/180),promoted(49*pi/180));ns=sun_direction(b,promoted(-.28),promoted(.85))
 del a['nodes'][-1]['rotation'];del b['nodes'][-1]['rotation'];exact(a,b);assert ab==bb
 return {'browser':pair(browser_raw),'native':pair(native_raw),'browserSun':bs,'nativeSun':ns,'excludedField':'last synthetic sun rotation only','authoredJsonAndCompleteBinExact':True}
def delta_glb(before,after,from_trs,to_trs):
 a,ab=glb_chunks(before);b,bb=glb_chunks(after);x=named(a,RENAMED);y=named(b,RENAMED)
 assert glb_trs(x)==from_trs and glb_trs(y)==to_trs and ab==bb
 for k in ('translation','rotation','scale'):
  assert k in x and k in y;y[k]=x[k]
 exact(a,b)
def delta_doc(before,after,from_trs,to_trs):
 a=strict(before);b=strict(after);assert doc_trs(a)==from_trs and doc_trs(b)==to_trs
 for k in ('translation','rotation','scale'):b['nodes'][1][k]=a['nodes'][1][k]
 exact(a,b)
def treecheck(raw,ids,names=NAMES,selected=None,hidden=()):
 t=strict(raw);assert set(t)=={'tree','parents'}
 exact([(n['name'],idval(n['id']))for n in t['tree']],[(n,i)for n,i in zip(names,ids,strict=True)])
 exact([n['selected']for n in t['tree']],[i==selected for i in range(len(ids))])
 exact([n['visible']for n in t['tree']],[i not in hidden for i in range(len(ids))])
 exact(t['parents'],[{'nodeId':str(ids[i]),'parentId':None if PARENTS[i]is None else str(ids[PARENTS[i]])}for i in range(len(ids))])
def native(a,d):
 p=a.oracle.resolve();ob=safe(p/'oracle.json');o=strict(ob);assert H(ob)==a.expected_oracle_sha and pair(ob)==d['oracle']
 ids=ids_from(o['ids'],5);fresh=ids_from(o['freshIds'],5);sing=ids_from(o['singularIds'],5);assert fresh[0]>ids[-1] and sing[0]>fresh[-1]
 assert {k:v for k,v in o.items()if k not in ('ids','freshIds','singularIds','original','edited')}=={'schema':'tria-r95-native-imported-transform-reference-v1','rows':NATIVE_ROWS,'viewport':[128,96],'nativeReferenceOnly':True,'oneExistingHistoryCommand':True,'unrelatedEditsRetained':True,'cameraSlotRetained':True,'hiddenSingularWitness':True,'freshIdsExact':True}
 exact(o['original'],flat(ORIG));exact(o['edited'],flat(EDIT))
 expected={f'{n}.{x}'for n in NATIVE_ROWS for x in('rgba','json','glb','tree.json')}|{f'r95-restore-{k}.glb'for k in WIRES}|{'ready-branch.glb','restored-branch.glb','oracle.json'}
 assert len(expected)==59 and {x.name for x in p.iterdir()}==expected
 m={n:safe(p/n)for n in expected};assert d['wires']==WIRES
 for k in WIRES:authored_wire(m[f'r95-restore-{k}.glb'],k)
 ori=safe(a.native_origin.resolve());assert H(ori)==a.expected_native_origin_sha;host=d['source']
 exact(strict(ori),{'schema':'tria-r95-native-imported-transform-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'nativeExit':0,'oracle':pair(ob),'files':{n:pair(b)for n,b in m.items()},'host':{'checkout':host['commit'],'tree':host['tree'],**{k:host[k]for k in('runId','attempt','job')}}})
 refs={k:m[n]for k,n in [('readyWhole','ready.glb'),('restoredWhole','reference-restored.glb'),('readyBranch','ready-branch.glb'),('restoredBranch','restored-branch.glb')]}
 assert {k:pair(b)for k,b in refs.items()}==d['references']
 rows={n:tuple(m[n+'.'+x]for x in('rgba','json','glb','tree.json'))for n in NATIVE_ROWS}
 before_names=NAMES;rn=[NAMES[0],RENAMED,*NAMES[2:]]
 expect={'selected':ORIG,'translated':trs([1,.2,0],[0,0,.6,.8],[.75,1.1,1]),'translation-undone':ORIG,'translation-redone':trs([1,.2,0],[0,0,.6,.8],[.75,1.1,1]),'scaled':trs([1,.2,0],[0,0,.6,.8],[1,.9,1.25]),'rotated':EDIT,'ready':EDIT,'reference-restored':ORIG,'reference-undo':EDIT,'reference-redo':ORIG,'returned':ORIG,'fresh':ORIG,'singular-edited':trs([1,.2,0],[0,0,.6,.8],[.75,1.1,1])}
 late={'ready','reference-restored','reference-undo','reference-redo','returned'}
 for n,(rgba,doc,asset,tree) in rows.items():
  healthy_pixels(rgba,128,96);j=strict(doc);assert doc_trs(j)==expect[n];glb_chunks(asset)
  treecheck(tree,fresh if n=='fresh'else sing if n=='singular-edited'else ids,rn if n in late else before_names,1,(3,)if n in late|{'singular-edited'}else())
  if n in late:target_glb(asset,expect[n])
  elif n!='singular-edited':target_glb(asset,expect[n],renamed=False,hidden=False,peer=False,color=False)
  else:assert glb_trs(named(glb_chunks(asset)[0],NAMES[1]))==expect[n]
 assert rows['selected']==rows['translation-undone'];assert rows['translated']==rows['translation-redone']
 assert rows['ready']==rows['reference-undo']and rows['reference-restored']==rows['reference-redo']
 assert rows['ready'][0]!=rows['reference-restored'][0]
 assert rows['ready'][3]==rows['reference-restored'][3]
 delta_doc(rows['ready'][1],rows['reference-restored'][1],EDIT,ORIG)
 delta_glb(rows['ready'][2],rows['reference-restored'][2],EDIT,ORIG)
 for k,t in [('readyBranch',EDIT),('restoredBranch',ORIG)]:target_glb(refs[k],t,branch=True)
 delta_glb(refs['readyBranch'],refs['restoredBranch'],EDIT,ORIG)
 assert rows['returned'][2:]==rows['reference-redo'][2:]
 r=strict(rows['returned'][1]);q=strict(rows['reference-redo'][1]);assert r['camera']!=q['camera'];r['camera']=q['camera'];exact(r,q)
 assert rows['fresh'][:3]==rows['selected'][:3]
 return {'files':59,'completeCpuRgba':13,'oneExistingHistoryCommand':True,'nonDyadicExactPromoted':True,'hiddenSingularReference':True,'freshIds':fresh},refs

def status(s,want):
 exact(s['nativeMethods'],[want,want]);q=s['controls'];n=s['restoreNative']
 if not want:
  assert q['group']is False and q['apply']is q['status']is n is None;return
 assert q['group']is True and q['role']=='group'and q['label']=='Restore imported transform'and q['hidden']is False
 assert q['status']['role']=='status'and q['status']['live']=='polite'and re.search('restore|transform|select|import|drag|original',q['status']['text'],re.I)
 b=q['apply'];assert b['count']==1 and b['tag']=='BUTTON'and b['type']=='button'and b['text']=='Restore imported transform'and 'imported-transform-status'in b['describedBy'].split()
 if n is not None:
  assert set(n)=={'nodeId','original','current','changed'}and type(n['changed'])is bool
  assert isinstance(n['nodeId'],str)and n['nodeId']==str(idval(int(n['nodeId'])))
  a=checked_trs(n['original'],True);c=checked_trs(n['current'],True)
  assert all(x>0 for x in a['scale']+c['scale'])
  unchanged=(a['translation']==c['translation']and a['scale']==c['scale']and(a['rotation']==c['rotation']or a['rotation']==[-x for x in c['rotation']]))
  assert n['changed']is (not unchanged)
 enabled=bool(n is not None and n['changed']and not s['busy']and not s['dragging'])
 assert b['disabled']is(not enabled) and b['ariaDisabled']==str(not enabled).lower()and b['tabIndex']==(0 if enabled else-1)
def state_trs(s,want,id,current,changed,original=ORIG):
 status(s,want);assert old_trs(s)==current
 if want:
  n=s['restoreNative'];assert n and n['nodeId']==str(id) and n['changed']is changed
  assert checked_trs(n['original'],True)==original and checked_trs(n['current'],True)==current
def stable(a,b,selection=True,view=True,history=True,transform=True):
 keys=['scene','t','playing','busy','dragging','backend','engine','staticExport','address','physical','nativeMethods','settings']
 if selection:keys+=['tree','parents','nativeName','picked','gizmo']
 if transform:keys+=['legacy','restoreNative']
 if view:keys+=['yaw','pitch','zoom','direct','groupFrame']
 if history:keys+=['undo','redo']
 for k in keys:exact(a[k],b[k])
 exact([{k:x[k]for k in('id','hidden','expanded','level')}for x in a['hierarchy']],[{k:x[k]for k in('id','hidden','expanded','level')}for x in b['hierarchy']])
def equal(a,b,pixels=True,tree=True):
 for i in range(1,5):
  if (i!=1 or pixels)and(i!=4 or tree):assert a[i]==b[i]
def no_change(a,b):stable(a[0],b[0]);assert a[0]['serial']==b[0]['serial'];equal(a,b)
def history(a,u,r):exact([a[0]['undo'],a[0]['redo']],[u,r])
def action(q,id,view,render=True):
 assert q['id']==id and q['event']['id']==id and q['event']['trusted']is True and q['activation']==('touch'if view=='mobile'else'keyboard')and (q['event']['detail']==0)==(view=='desktop')
 r=q['rect'];w,h=q['beforeFocus']['viewport'];assert number(r['w'])>=44 and number(r['h'])>=44 and number(r['x'])>=-1 and number(r['y'])>=-1 and r['x']+r['w']<=w+1 and r['y']+r['h']<=h+1
 if view=='desktop':assert q['beforeFocus']['id']==id and q['beforeFocus']['focusVisible']is q['beforeFocus']['documentHasFocus']is True and q['beforeFocus']['outlineStyle']!='none'and q['beforeFocus']['outlineWidth']>=2 and q['centerHit']is None
 else:assert q['centerHit']is True
 assert (q['serialAfter']>q['serialBefore'])if render else(q['serialAfter']==q['serialBefore'])

def operation(q,fields,values,apply,view,render=True):
 action(q['action'],apply,view,render)
 assert len(q['draft'])==len(fields)==len(values)
 for v,id,x in zip(q['draft'],fields,values,strict=True):
  assert v['id']==id
  assert (v['value']==x if isinstance(x,str)else float(v['value'])==x)
  assert v['rect']['w']>=44 and v['rect']['h']>=44 and v['events']and all(e['id']==id and e['trusted']is True for e in v['events']) and v['events'][-1]['value']==v['value']
  assert v['serial']==q['action']['serialBefore']
def pointer(q,view,commit):
 ptr='touch'if view=='mobile'else'mouse';owner=q['owner'];assert type(owner)is int and owner>=0 and q['pointerType']==ptr and q['captureAtStart']is q['heldCapture']is True and q['captureAfter']is False
 assert q['end']==('commit'if commit else'touchCancel'if view=='mobile'else'Escape')and q['down']['id']==owner and q['down']['trusted']is True and q['points']['hits']==['CANVAS','CANVAS']and all(x['trusted']is True for x in q['events'])
 for k in ('pointerdown','pointermove','pointercancel'if view=='mobile'and not commit else'pointerup'):assert any(x['type']==k and x['id']==owner and x['pointerType']==ptr for x in q['events'])
def camera_only(a,b):
 x=strict(a[2]);y=strict(b[2]);assert x['camera']!=y['camera'];y['camera']=x['camera'];exact(x,y);assert a[3:]==b[3:]and a[1]!=b[1]
def raw_args(result,id,expected):
 ids={'negative':-1,'fraction':1.5,'unsafe':2**53,'maxsafe':2**53-1,'nan':'NaN','inf':'Infinity'}
 vals={'nan':'NaN','inf':'Infinity','huge':1e300,'negzero':'-0'}
 wanted=[ids.get(id,id)if isinstance(id,str)else id]+[vals.get(v,v)if isinstance(v,str)else v for v in expected]
 assert len(result['actualArgs'])==11 and len(result['f32Args'])==10
 for val,actual in zip(wanted,result['actualArgs'],strict=True):
  assert isinstance(actual,str)
  if isinstance(val,str):assert actual==val
  else:assert float(actual)==number(val)
 for val,actual in zip(wanted[1:],result['f32Args'],strict=True):
  assert isinstance(actual,str)
  if isinstance(val,str):assert actual==val
  else:
   try:fv=promoted(val)
   except OverflowError:assert actual=='Infinity' if val>0 else actual=='-Infinity';continue
   assert float(actual)==fv
def verify(a,d):
 assert d['schema']=='tria-r95-studio-imported-transform-v1'and d['scope']==SCOPE and d['signals']=={'errors':[],'external':[],'http':[]}and d['playwright']=='1.62.1'and re.fullmatch(r'\d+(?:\.\d+){3}',d['browser'])
 want=a.expect=='desired';assert d['targetPassed']is want and a.runner_exit.read_text().strip()==('0'if want else'1')
 built=provenance(a,d);nr,refs=native(a,d);seen=set();views=[];E=a.evidence.resolve()
 def read(rec,name):
  assert rec['file']==name and name not in seen;seen.add(name);b=safe(E/name);assert pair(b)=={k:rec[k]for k in('bytes','sha256')};return b
 for l,(view,w,h)in zip(d['lanes'],VIEWS,strict=True):
  assert(l['view'],l['w'],l['h'],l['want'])==(view,w,h,want);start=len(seen);ids=ids_from(l['ids'],5);fresh=ids_from(l['freshIds'],5);sing=ids_from(l['singularIds'],5);assert fresh[0]>ids[-1]and sing[0]>fresh[-1]
  exact(l['files']['static'],[{'name':'r95-restore-static.glb','bytes':WIRES['static']['bytes']}]);exact(l['files']['fresh'],l['files']['static'])
  for k in ('singular','negative','zero'):exact(l['files'][k],[{'name':f'r95-restore-{k}.glb','bytes':WIRES[k]['bytes']}])
  exact(l['files']['animated'],[{'name':'r95-animated-ribbon.glb','bytes':d['animated']['bytes']}]);assert l['skip']['id']=='studio-skip-viewport'and l['skip']['focusVisible']is True
  assert set(l['caps'])==set(COMMON+(DENIALS+EXTRA if want else[]))
  rows={}
  for n,c in l['caps'].items():
   s=c['state'];assert s['scene'] in(0,10)and s['backend']=='CPU · Rust/WASM'and not s['playing']and not s['busy'];status(s,want)
   pp=c['pixels'];b=read(pp,view+'-'+n+'.rgba');healthy_pixels(b,pp['w'],pp['h']);assert pp['serial']==s['serial']and [pp['w'],pp['h']]==s['physical']
   doc=read(c['document'],view+'-'+n+'.json');strict(doc);tree=read(c['hierarchy'],view+'-'+n+'.tree.json');exact(strict(tree),{'tree':s['tree'],'parents':s['parents']})
   if n in NO_GLB:assert c['asset']is None and not s['staticExport'];asset=None
   else:asset=read(c['asset'],view+'-'+n+'.glb');assert s['staticExport'];glb_chunks(asset)
   rows[n]=(s,b,doc,asset,tree)
  assert len(rows)==len(COMMON)+(len(DENIALS)+len(EXTRA)if want else 0)
  for n in ('builtin','builtin-selected','local','hidden','negative-selected','zero-selected','animated','animated-selected','fresh','peer-tombstoned'):assert rows[n][0]['restoreNative']is None
  for n,t,changed in [('selected',ORIG,False),('translated',trs([1,.2,0],[0,0,.6,.8],[.75,1.1,1]),True),('translation-undone',ORIG,False),('translation-redone',trs([1,.2,0],[0,0,.6,.8],[.75,1.1,1]),True),('scaled',trs([1,.2,0],[0,0,.6,.8],[1,.9,1.25]),True),('rotated',EDIT,True),('ready',EDIT,True),('manual-restored',ORIG,False),('manual-undone',EDIT,True),('fresh-selected',ORIG,False)]:
   state_trs(rows[n][0],want,fresh[1]if n=='fresh-selected'else ids[1],t,changed);assert doc_trs(strict(rows[n][2]))==t
  treecheck(rows['local'][4],ids,selected=None);treecheck(rows['selected'][4],ids,selected=1);treecheck(rows['fresh'][4],fresh);treecheck(rows['fresh-selected'][4],fresh,selected=1)
  rn=[NAMES[0],RENAMED,*NAMES[2:]]
  for k in ('ready','manual-restored','manual-undone'):treecheck(rows[k][4],ids,rn,1,(3,))
  no_change(rows['selected'],rows['translation-draft']);history(rows['selected'],False,False);history(rows['translated'],True,False);history(rows['translation-undone'],False,True)
  equal(rows['selected'],rows['translation-undone']);equal(rows['translated'],rows['translation-redone']);history(rows['translation-redone'],True,False)
  assert rows['selected'][3]!=rows['translated'][3]!=rows['scaled'][3]!=rows['rotated'][3]
  assert rows['renamed'][0]['nativeName']==RENAMED and rows['hidden'][0]['tree'][3]['visible']is False
  assert rows['peer-edited'][0]['nativeName']==NAMES[4]and old_trs(rows['peer-edited'][0])['translation']==PEER
  camera_only(rows['parent-selected'],rows['parent-framed'])
  assert rows['ready'][0]['groupFrame']['active']is True and rows['ready'][0]['t']==.4 and rows['ready'][0]['settings']['timeval']=='0.40s'
  equal(rows['gizmo-ready'],rows['gizmo-cancelled'],False);equal(rows['ready'],rows['gizmo-hidden'])
  delta_doc(rows['ready'][2],rows['manual-restored'][2],EDIT,ORIG);delta_glb(rows['ready'][3],rows['manual-restored'][3],EDIT,ORIG)
  assert rows['ready'][1]!=rows['manual-restored'][1]
  stable(rows['ready'][0],rows['manual-restored'][0],history=False,transform=False)
  equal(rows['ready'],rows['manual-undone']);history(rows['manual-undone'],True,True)
  cross={'ready':whole_cross(rows['ready'][3],refs['readyWhole'],rows['ready'][0]['settings']),'manual':whole_cross(rows['manual-restored'][3],refs['restoredWhole'],rows['manual-restored'][0]['settings'])}
  equal(rows['local'],rows['fresh'],True,False);history(rows['fresh'],False,False)
  A=l['actions'];assert A['view']['clock']['keys']==20 and A['view']['clock']['value']==.4
  assert A['legacyTab']['frame']['id']=='frame-selected'and A['legacyTab']['back']['id']=='apply-local-translation'and A['legacyTab']['frame']['focusVisible']is A['legacyTab']['back']['focusVisible']is True
  T=['local-position-x','local-position-y','local-position-z'];Q=['local-rotation-x','local-rotation-y','local-rotation-z','local-rotation-w'];S=['local-scale-x','local-scale-y','local-scale-z']
  operation({'draft':A['translationFields'],'action':A['translate']},T,[1,.2,0],'apply-local-translation',view)
  for k,ids0,vals,bt in [('scale',S,[1,.9,1.25],'apply-local-scale'),('rotate',Q,[0,0,.8,.6],'apply-local-rotation'),('rename',['node-name'],[RENAMED],'apply-node-name'),('material',['authored-base-color-r','authored-base-color-g','authored-base-color-b'],RGB[:3],'apply-authored-base-color'),('peerEdit',T,PEER,'apply-local-translation'),('manualT',T,[.1,.125,0],'apply-local-translation'),('manualS',S,[.75,1.1,1],'apply-local-scale'),('manualQ',Q,[0,0,.6,.8],'apply-local-rotation')]:operation(A[k],ids0,vals,bt,view,render=(k!='rename'))
  for k,bt in [('undoT','undo-edit'),('redoT','redo-edit'),('hide','toggle-local-visibility'),('frame','frame-selected-group'),('gizmoShow','gizmo-visible'),('gizmoHide','gizmo-visible'),('return','return-previous-view'),('deletePeer','hide-selected'),('undoPeer','undo-edit'),('singularHide','toggle-local-visibility'),('singularShow','gizmo-visible'),('singularHideGizmo','gizmo-visible')]:action(A[k],bt,view)
  assert len(A['manualUndo'])==3
  for q in A['manualUndo']:action(q,'undo-edit',view)
  pointer(A['gizmoGesture'],view,False);pointer(A['singularGesture'],view,True)
  assert rows['gizmo-held'][0]['dragging']is True and rows['gizmo-held'][3]!=rows['gizmo-ready'][3]
  treecheck(rows['singular-edited'][4],sing,NAMES,1,(3,));assert old_trs(rows['singular-edited'][0])!=ORIG and rows['singular-gizmo-ready'][3]!=rows['singular-gizmo-committed'][3]
  assert rows['singular-edited'][0]['undo']is True and rows['singular-edited'][0]['dragging']is False
  assert not rows['peer-tombstoned'][0]['tree'][-1]['id']==ids[4]and any(n['id']==ids[4]for n in rows['peer-undone'][0]['tree'])
  dl_specs=[('ready-whole','ready','readyWhole',None),('ready-branch','ready-whole','readyBranch',ids[1]),('manual-whole','manual-restored','restoredWhole',None),('manual-branch','manual-whole','restoredBranch',ids[1])]
  if want:dl_specs += [('restored-whole','restored','restoredWhole',None),('restored-branch','restored-whole','restoredBranch',ids[1])]
  assert l['downloadCount']==len(l['downloads'])==len(dl_specs)
  for dl,(name,prior,ref,id) in zip(l['downloads'],dl_specs,strict=True):
   b=read(dl,view+'-'+name+'.download.glb');assert b==(rows[prior][3] if id is None else refs[ref])and dl['id']==id and dl['name']==name and dl['downloadDelta']==1
   no_change(rows[prior],rows[name])
   if id is None:
    assert dl['filename']=='Tria-Studio-local-asset.glb'and dl['reference']is None and dl['exactRepeatedNative']is False and dl['action']['id']=='export-glb'and dl['action']['event']['trusted']is True and dl['action']['serialBefore']==dl['action']['serialAfter']
   else:
    assert dl['filename']=='Tria-Studio-selected-branch.glb'and dl['reference']==pair(refs[ref])and dl['exactRepeatedNative']is True;action(dl['action'],'export-selected-branch-glb',view,False)
  final='manual-undone'
  if want:
   assert [x['name']for x in l['denials']]==DENIALS
   ex=flat(EDIT);orig=flat(ORIG);mod=lambda i,x:[x if k==i else v for k,v in enumerate(ex)]
   hidden=flat(trs([.125,.75,0],[0,0,0,1],[1,1,1]));peer=flat(trs(PEER,[0,0,0,1],[1,1,1]))
   specs=[('builtin-selected',A['builtin']['id'],orig,'false'),('local',ids[1],orig,'false'),('translation-undone',ids[1],['negzero'if i==2 else x for i,x in enumerate(orig)],'false'),('hidden',ids[3],hidden,'false'),('peer-selected',ids[1],ex,'false'),('gizmo-held',ids[1],flat(old_trs(rows['gizmo-held'][0])),'false')]
   specs += [('manual-undone',arg,ex,k)for arg,k in [('maxsafe','false'),('negative','id'),('fraction','id'),('unsafe','id'),('nan','id'),('inf','id')]]
   rounded=[mod(0,1+2**-25),mod(7,1+2**-25),mod(5,ex[5]+2**-30)]
   for item in rounded:assert item!=ex and list(map(promoted,item))==ex
   specs += [('manual-undone',ids[1],x,'false')for x in rounded+[orig]]
   specs += [('manual-undone',ids[1],x,'numeric')for x in [mod(0,'nan'),mod(1,'inf'),mod(0,'huge'),mod(7,0),[0 if 3<=i<7 else x for i,x in enumerate(ex)]]]
   specs += [('restored',ids[1],orig,'false'),('antipode-current',ids[1],flat(old_trs(rows['antipode-current'][0])),'false'),('peer-tombstoned',ids[4],peer,'false'),('fresh-selected',ids[1],orig,'false'),('negative-selected',A['negative']['id'],orig,'false'),('zero-selected',A['zero']['id'],orig,'false'),('singular-edited',sing[1],flat(old_trs(rows['singular-edited'][0])),'world'),('animated-selected',A['animated']['id'],orig,'false')]
   assert len(specs)==len(DENIALS)
   for row,(prior,id,x,k)in zip(l['denials'],specs,strict=True):
    exact(row['id'],id);assert len(row['expected'])==len(x)==10
    for aa,bb in zip(row['expected'],x,strict=True):
     if isinstance(bb,str):assert aa==bb
     else:assert number(aa)==number(bb)
    assert row['kind']==k;result=row['result'];raw_args(result,id,x)
    if k=='false':assert result['returned']is False and result['threw']is False
    else:assert result['returned']is None and result['threw']is True and re.search('safe|integer|id'if k=='id'else'world|subtree|invert|finite|singular'if k=='world'else'finite|transform|scale|quaternion|unit|number|represent',result['message'],re.I)
    no_change(rows[prior],rows[row['name']])
   for n,t,c in [('restored',ORIG,False),('restore-undo',EDIT,True),('restore-redo',ORIG,False),('antipode-other',trs([.1,.125,0],[0,0,.8,.6],[.75,1.1,1]),True),('antipode-current',trs([.1,.125,0],[0,0,-.6,-.8],[.75,1.1,1]),False),('antipode-undone',ORIG,False),('restore-undone',EDIT,True)]:
    state_trs(rows[n][0],True,ids[1],t,c);assert doc_trs(strict(rows[n][2]))==t
   action(A['restore'],'restore-imported-transform',view);action(A['undoRestore'],'undo-edit',view);action(A['redoRestore'],'redo-edit',view);action(A['restoreUndone'],'undo-edit',view)
   operation(A['antipodeOther'],Q,[0,0,.8,.6],'apply-local-rotation',view);operation(A['antipode'],Q,[0,0,-.6,-.8],'apply-local-rotation',view)
   assert len(A['antiUndo'])==2
   for q in A['antiUndo']:action(q,'undo-edit',view)
   equal(rows['manual-restored'],rows['restored']);cross['restored']=whole_cross(rows['restored'][3],refs['restoredWhole'],rows['restored'][0]['settings']);equal(rows['manual-undone'],rows['restore-undo']);equal(rows['restored'],rows['restore-redo']);equal(rows['restored'],rows['antipode-undone']);equal(rows['ready'],rows['restore-undone'])
   history(rows['restored'],True,False);history(rows['restore-undo'],True,True);history(rows['restore-redo'],True,False)
   stable(rows['ready'][0],rows['restored'][0],history=False,transform=False)
   final='restore-undone'
  else:assert l['denials']==[]
  # JS serializes 0.0 as 0; numeric vec validation above excludes booleans before equality.
  assert set(l['crossWhole'])==set(cross)
  for name,v in cross.items():
   q=l['crossWhole'][name];assert set(q)==set(v) and vec(q['browserSun'],4)==v['browserSun'] and vec(q['nativeSun'],4)==v['nativeSun']
   exact({k:x for k,x in q.items()if k not in ('browserSun','nativeSun')},{k:x for k,x in v.items()if k not in ('browserSun','nativeSun')})
  camera_only(rows[final],rows['returned']);assert rows['returned'][0]['groupFrame']['active']is False
  count=len(seen)-start;assert count==(332 if want else 180),count
  views.append({'view':view,'actualTarget':want,'actualTypedDenials':len(l['denials']),'nonDyadicF64Readback':want,'oneRestoreUndoRedoExact':want,'oldManualReferenceExact':True,'cameraAndExportsRetained':True,'rawFiles':count,'nativeIds':ids,'freshIds':fresh,'actualDownloads':len(dl_specs),'crossNativeBrowserWholeAuthoredExactSyntheticSunOnly':cross})
 assert len(d['noJs'])==2
 for n,(v,w,h)in zip(d['noJs'],VIEWS,strict=True):exact(n,{'view':v,'w':w,'h':h,'groupCount':int(want),'hidden':True,'buttonCount':int(want),'skipHidden':True})
 assert len(seen)==(664 if want else 360)and {p.name for p in E.iterdir()}==seen and all(p.is_file()and not p.is_symlink()for p in E.iterdir())
 return {'classification':'observed_restore_imported_transform'if want else'observed_missing_restore_imported_transform','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':len(seen),'noJs':2}
def self_test():
 assert promoted(.1)==0.10000000149011612 and promoted(.6)==0.6000000238418579 and promoted(.8)==0.800000011920929
 assert 1+2**-25!=1 and promoted(1+2**-25)==1 and promoted(EDIT['rotation'][2]+2**-30)==EDIT['rotation'][2]
 for raw in (b'',b'glTF'+b'\0'*24):
  try:glb_chunks(raw)
  except (AssertionError,struct.error):continue
  raise AssertionError('invalid GLB admitted')
 for v in (False,-1,0,2**53):
  try:idval(v)
  except AssertionError:continue
  raise AssertionError('invalid imported ID admitted')
 print('R95 parser-only: represented f32 exact promotion and rounded-stale witnesses; malformed GLB and imported IDs denied; no runtime claim.')
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
 for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence'):p.add_argument('--'+n,type=Path)
 for n in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+n)
 a=p.parse_args()
 if a.self_test:self_test();return
 assert a.expect and all(getattr(a,n.replace('-','_'))is not None for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence','expected-origin-sha','expected-native-origin-sha'))
 print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
if __name__=='__main__':main()
