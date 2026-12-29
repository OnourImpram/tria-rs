"""Strict R92 actual view-only hierarchy disclosure and retained native selection/history/visibility/exports."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite,isclose
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys,io,math
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual Studio view-only hierarchy branch disclosure and parent-child navigation; preserved authoritative local visibility, selection, Find, history, CPU and complete exports'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r92_hierarchy_disclosure_tests.rs','scripts/r92-studio-hierarchy-disclosure/browser.cjs','scripts/r92-studio-hierarchy-disclosure/verify.py')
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
 files=b['inputs']['files'];names=set(G(B,'ls-files','-z').decode().rstrip('\0').split('\0'));sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import input_snapshot
 assert input_snapshot(B,names,'studio')==b['inputs']
 for n,dig in [('apps/studio/src/r80_local_translation_tests.rs','01dc426320f50144ed393ab0de97c3aefe6c0f839ee2e6a052d40b9a0355d302'),('scripts/r80-studio-local-translation/translation-browser.cjs','72b1f19df093a350c98ca6f00c3c06933d2b6919226e73ca3ffd1737be6729f9'),('scripts/r80-studio-local-translation/verify-translation.py','a1b01a78517c1cfce6972cf4c6102946bfd725396b7b62a29695a723a7b2ec31')]:
  for r in (T,B):assert H(G(r,'show','HEAD:'+n))==H((r/n).read_bytes())==dig,n
 assert H(json.dumps(dict(sorted(files.items())),separators=(',',':')).encode())==b['inputs']['sha256']
 for n,dig in [('apps/studio/src/r89_local_scale_tests.rs','2c50cdb5bcc2fd367039975063219ac27c921937b8807cdbd808f32a42313b82'),('scripts/r89-studio-local-scale/scale-browser.cjs','39f3d6af9f51795ce606b38ab40031268c88fac3dc288068703ba2ac560f8223'),('scripts/r89-studio-local-scale/verify-scale.py','c356e0dbd13aefdccf7401f9254753bfce68fc4a742cb01de934f3e07b23c28d')]:
  for r in (T,B):assert H(G(r,'show','HEAD:'+n))==H((r/n).read_bytes())==dig,n
 for n,dig in [('apps/studio/src/r83_authored_roughness_tests.rs', '946071447d4a1e00aceb0d44dde23b7d2081677207565624755d8742aa3f8fe3'), ('scripts/r83-studio-authored-roughness/roughness-browser.cjs', '783b4626b2d8ffc5d1acbf9a6d2ddffb42be145f098d4e39a7a02b0e9c0c816c'), ('scripts/r83-studio-authored-roughness/verify-roughness.py', 'df73b53d6c101674515fc930ad4be457a5502f9ef05fd8733ecc7360ff43fa37'), ('apps/studio/src/r90_local_rotation_tests.rs', '7152930b2acfa2028d8b76722a4659943a42e4d9f69d12ba2ec334185b6bc857'), ('scripts/r90-studio-local-rotation/rotation-browser.cjs', 'd806a51c6a5b357948d8332ee6bcde74fc6d5721b92ace096b84f1bdfd888f16'), ('scripts/r90-studio-local-rotation/verify-rotation.py', '1bdf12d971156aafbfb85c62a19fe024eb138bab3bc864d28c0f1837d70a0802')]:
  for r in (T,B):assert H(G(r,'show','HEAD:'+n))==H((r/n).read_bytes())==dig,n
 for n,dig in [('apps/studio/src/r84_hierarchy_find_tests.rs', '6e4e4d1dd4582403ca7f7ded2f10563a9f6e37cb9c91aff31e59df08a2aaa37e'), ('scripts/r84-studio-hierarchy-find/find-browser.cjs', '114a43b99af863c2979f081a67a3b5cc07b6febcbee8ed09ac9b96f937689913'), ('scripts/r84-studio-hierarchy-find/verify-find.py', '53f13ddfa45c14765a62401edde6d5787405aa37b714ddbb850f185ab17f03eb'), ('apps/studio/src/r87_local_visibility_tests.rs', 'a2aefaaaf406968a36d08318a875cfb432b58b5d0edce482a503d5aaec909821'), ('scripts/r87-studio-local-visibility/visibility-browser.cjs', '56ca6c7018c9c85af3164a21fcceaceb431569658b90ab50edf3c3980c9cd4c2'), ('scripts/r87-studio-local-visibility/verify-visibility.py', '4d7b5e313720e43a709da888b6539f81ae03e5e8cced7df2064970281b0aff74'), ('apps/studio/src/r91_authored_base_color_tests.rs', 'efb185c3f0e13eb4b42ce1f6abb36f325d30591c892f2cf6cf0ee29837e0a3aa'), ('scripts/r91-studio-authored-base-color/browser.cjs', '63d96083c6bb246310bdc4c457bbec6215c094ab7226aff9fe66f025e8b3aa51'), ('scripts/r91-studio-authored-base-color/verify.py', '02ad62faede3254d970df70a50e5ffdd3a2309608ac45f63f01843546b473283')]:
  for r in (T,B):assert H(G(r,'show','HEAD:'+n))==H((r/n).read_bytes())==dig,n
 for n,h in files.items():assert H(G(B,'show','HEAD:'+n))==H((B/n).read_bytes())==h,n
 assert b['outputs']=={'dist/Tria-Studio.html':H(studio)}
 m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",studio);assert m
 with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True))) as z:wasm=z.read(64*1024*1024+1)
 assert len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0' and H(wasm)==b['embedded_wasm_sha256']
 built={**pair(studio),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(files),'inputSha256':b['inputs']['sha256']};assert built==s['built']
 ob=a.origin.read_bytes();assert H(ob)==a.expected_origin_sha and pair(ob)==s['origin'];o=strict(ob)
 assert o['schema']=='tria-r92-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId'] and (bc,bt)==('c7e8fea3f25f7da723e5d6bace0705e51477e938','c183a6b1cc7fc305577f00715cd0dd7b9eea922c') and o['compileOrigin']=={'runId':int('52465861000'),'attempt':1,'job':'build'}
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'




NAMES=['R92Root', 'R92BranchA', 'R92Valve', 'R92Deep00', 'R92Deep01', 'R92Deep02', 'R92Deep03', 'R92Deep04', 'R92Deep05', 'R92Deep06', 'R92Deep07', 'R92Deep08', 'R92Deep09', 'R92Deep10', 'R92Deep11', 'R92Deep12', 'R92Deep13', 'R92Deep14', 'R92Deep15', 'R92Deep16', 'R92Deep17', 'R92Needle', 'R92Side', 'R92BranchB', 'R92Needle', 'R92Peer']
PARENTS=[None, 0, 1, 1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 1, 0, 23, None]
DEPTH=[0, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 2, 1, 2, 0]
POSITIONS=[[0, 0, 0], [0, 0, 0], [-2, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [-1, 0, 0], [0, 0, 0], [0, 0, 0], [1, 0, 0], [2, 0, 0]]
MESH={2: 0, 21: 1, 22: 0, 24: 1, 25: 0}
NATIVE_ROWS=['local', 'branch', 'deep', 'clear', 'hidden-in-place', 'visibility-restored', 'deleted', 'restored', 'fresh']
WIRE={'bytes': 2228, 'sha256': 'e72aa56cefd3f583f23260d4c340bb72d0fb7f991f018f5af7fae8216388918d'}
ASSET='r92-hierarchy-disclosure.glb'
GROUP='hierarchy-disclosure-controls';TOGGLE='toggle-hierarchy-branch';STATUS='hierarchy-disclosure-status';INPUT='hierarchy-find';NEXT='hierarchy-find-next'
COMMON_ROWS=['builtin', 'local', 'root-focus', 'left-root', 'right-root', 'right-child', 'left-child', 'find-none', 'find-query', 'find-first', 'find-next', 'find-wrap', 'selected-deep', 'cleared', 'branch-selected', 'visibility-hidden', 'visibility-restored', 'deleted', 'restored', 'fresh']
DESIRED_ROWS=['branch-open', 'leaf-focus', 'parent-focus', 'branch-collapsed', 'deep-parent', 'deep-child', 'fold-selected', 'unfold-selected', 'two-folds']
def exact(a,b):assert json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':'))
def idval(a,zero=False):
 assert type(a) is int and (0 if zero else 1)<=a<2**53;return a
def number(x):assert type(x) in (int,float) and isfinite(x);return x
def glb_chunks(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,k=struct.unpack_from('<I4s',b,12);assert k==b'JSON' and n%4==0 and 20+n+8<=len(b)
 j=strict(b[20:20+n]);z,k=struct.unpack_from('<I4s',b,20+n);assert k==b'BIN\0' and z%4==0 and 28+n+z==len(b)
 assert j['asset']['version']=='2.0' and not j.get('skins')
 return j,b[28+n:]
def decode(j,data,idx,width,types):
 a=j['accessors'][idx];bv=j['bufferViews'][a['bufferView']];assert bv['buffer']==0 and a['componentType'] in types and a['type']==('SCALAR' if width==1 else f'VEC{width}') and not a.get('sparse')
 n=a['count'];assert type(n) is int and n>0
 fmt={5126:'f',5121:'B',5123:'H',5125:'I'}[a['componentType']];e=struct.calcsize('<'+fmt*width);stride=bv.get('byteStride',e);start=bv.get('byteOffset',0);off=start+a.get('byteOffset',0)
 assert stride>=e and 0<=start<=off and off+(n-1)*stride+e<=min(len(data),start+bv['byteLength'])
 return [struct.unpack_from('<'+fmt*width,data,off+i*stride) for i in range(n)]

def pos_normal_indices(j,data,prim):
 assert prim.get('mode',4)==4 and not prim.get('targets')
 attrs=prim['attributes']
 assert decode(j,data,attrs['POSITION'],3,{5126})==[(-.5,-.5,0.),(.5,-.5,0.),(0.,.5,0.)]
 assert decode(j,data,attrs['NORMAL'],3,{5126})==[(0.,0.,1.)]*3
 assert decode(j,data,prim['indices'],1,{5121,5123,5125})==[(0,),(1,),(2,)]
def material(j,p,color):
 m=j['materials'][idval(p['material'],True)];q=m['pbrMetallicRoughness']
 assert 'KHR_materials_unlit' in m.get('extensions',{}) and q['baseColorFactor']==color and m.get('doubleSided') is True and m.get('alphaMode','OPAQUE')=='OPAQUE'
def ids_from(values):
 result=[idval(x) for x in values];assert len(result)==26 and result==sorted(set(result));return result
def indexes(deleted=False):return [i for i in range(26) if not deleted or i not in (23,24)]
def visible_indexes(hidden=False):return indexes(hidden)
def tree(rows,ids,selected=None,hidden=False,deleted=False):
 exact(rows,[{'id':ids[i],'name':NAMES[i],'depth':min(DEPTH[i],17),'visible':not(hidden and i==23),'selected':ids[i]==selected} for i in indexes(deleted)])
def authored_glb(b):
 assert pair(b)==WIRE
 j,data=glb_chunks(b);literal=struct.pack('<18f3H',-.5,-.5,0,.5,-.5,0,0,.5,0,*([0,0,1]*3),0,1,2)+b'\0\0'
 assert data==literal and j['buffers']==[{'byteLength':78}] and j['scene']==0 and j['scenes']==[{'nodes':[0,25]}]
 expected=[]
 for i,name in enumerate(NAMES):
  n={'name':name};children=[k for k,p in enumerate(PARENTS) if p==i]
  if children:n['children']=children
  if i in MESH:n.update(mesh=MESH[i],translation=POSITIONS[i])
  expected.append(n)
 exact(j['nodes'],expected);assert not j.get('animations') and len(j['meshes'])==len(j['materials'])==2
 for i,m in enumerate(j['meshes']):
  assert len(m['primitives'])==1;p=m['primitives'][0];assert p['material']==i;pos_normal_indices(j,data,p);material(j,p,[[1,0,0,1],[0,0,1,1]][i])
def vec(v,n):assert isinstance(v,list) and len(v)==n;return [number(x) for x in v]
def scene_doc(b,local=True,hidden=False,deleted=False):
 d=strict(b);assert d['version']=='1.0.0' and set(d['camera'])=={'eye','target','up','fov_y','aspect','near','far'}
 c=d['camera'];assert all(len(c[k])==3 and all(isfinite(number(x)) for x in c[k]) for k in ('eye','target','up'));assert 0<number(c['near'])<number(c['far']) and number(c['aspect'])>0
 if not local:return d
 ns=d['nodes'];assert len(ns)==26 and [n['name'] for n in ns]==NAMES
 for i,n in enumerate(ns):
  exact(n.get('parent'),PARENTS[i]);assert vec(n['translation'],3)==POSITIONS[i] and vec(n['rotation'],4)==[0,0,0,1] and vec(n['scale'],3)==[1,1,1]
  assert n['visible'] is not(hidden and i==23 or deleted and i==24)
  if i not in MESH or deleted and i==24:assert all(n.get(k) is None for k in ('material','mesh','primitive'))
  else:assert type(n['material']) is int and n['material']>=0 and type(n['mesh']) is int and n['mesh']>=0
 return d
def exported_glb(b,hidden=False):
 j,data=glb_chunks(b);ns=j['nodes'];idx=visible_indexes(hidden);nmap={old:new for new,old in enumerate(idx)}
 assert [n['name'] for n in ns[:-1]]==[NAMES[i] for i in idx] and j['scene']==0 and j['scenes']==[{'nodes':[0,nmap[25],len(idx)]}] and not j.get('animations')
 sun=ns[-1];assert set(sun)=={'name','rotation','extensions'} and sun['name']=='sun' and sun['extensions']=={'KHR_lights_punctual':{'light':0}}
 assert isclose(sum(x*x for x in vec(sun['rotation'],4)),1.,rel_tol=2e-6,abs_tol=2e-6)
 assert j['extensions']=={'KHR_lights_punctual':{'lights':[{'color':[1.,.95689654,.9051724],'intensity':5.8,'type':'directional'}]}}
 for old,i in nmap.items():
  n=ns[i];assert vec(n.get('translation',[0,0,0]),3)==POSITIONS[old] and vec(n.get('rotation',[0,0,0,1]),4)==[0,0,0,1] and vec(n.get('scale',[1,1,1]),3)==[1,1,1]
  kids=[nmap[k] for k,p in enumerate(PARENTS) if p==old and k in nmap];exact(n.get('children',[]),kids)
  if old not in MESH:assert 'mesh' not in n;continue
  ps=j['meshes'][idval(n['mesh'],True)]['primitives'];assert len(ps)==1;p=ps[0];pos_normal_indices(j,data,p);material(j,p,[[1,0,0,1],[0,0,1,1]][MESH[old]])
 return j,data
ORACLE={'schema':'tria-r92-native-hierarchy-disclosure-reference-v1','viewport':[128,96],'nativeReferenceOnly':True,'actualParentDepth20':True,'legacyCappedDepth17':True,'selectionExportExact':True,'visibilityAndTombstoneUndoExact':True,'freshSceneExact':True,'rows':NATIVE_ROWS}
def native(a,d):
 r=a.oracle;raw=(r/'oracle.json').read_bytes();assert H(raw)==a.expected_oracle_sha and pair(raw)==d['oracle'];o=strict(raw)
 old,new=ids_from(o['ids']),ids_from(o['freshIds']);assert old[-1]<new[0];exact({k:v for k,v in o.items() if k not in ('ids','freshIds')},ORACLE)
 ob=a.native_origin.read_bytes();assert H(ob)==a.expected_native_origin_sha;origin=strict(ob)
 assert origin['schema']=='tria-r92-native-hierarchy-disclosure-origin-v1' and origin['mode']=='fresh_for_observation' and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and origin['nativeExit']==0 and origin['oracle']==pair(raw)
 assert origin['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 names={'oracle.json',ASSET}|{f'{n}.{x}' for n in NATIVE_ROWS for x in ('rgba','json','glb','tree.json')}
 assert len(names)==38 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
 rows={n:(r/n).read_bytes() for n in names};assert origin['files']=={k:pair(v) for k,v in rows.items()}
 assert pair(rows[ASSET])==d['nativeAsset'];authored_glb(rows[ASSET])
 ss={}
 for n in NATIVE_ROWS:
  p,j,g,t=[rows[n+'.'+x] for x in ('rgba','json','glb','tree.json')]
  hidden=n in ('hidden-in-place','deleted');deleted=n=='deleted'
  healthy_pixels(p,128,96);scene_doc(j,True,hidden,deleted);exported_glb(g,hidden)
  tree(strict(t),new if n=='fresh' else old,old[23] if n in ('branch','hidden-in-place','visibility-restored') else old[21] if n=='deep' else None,hidden,deleted)
  ss[n]=(p,j,g,t)
 assert ss['local']==ss['clear']==ss['restored'] and ss['local'][:3]==ss['fresh'][:3]
 assert ss['branch']==ss['visibility-restored'] and ss['branch'][1:3]==ss['deep'][1:3]==ss['local'][1:3]
 for edited,prior in [('hidden-in-place','branch'),('deleted','local')]:
  assert all(x!=y for x,y in zip(ss[edited][:3],ss[prior][:3],strict=True))
 # Independently bind complete local versus destructive scene data: collapsing
 # the UI never changes visibility, hiding in place changes just one local bit.
 h=strict(ss['hidden-in-place'][1]);h['nodes'][23]['visible']=True;exact(h,strict(ss['branch'][1]))
 assert ss['hidden-in-place'][2]==ss['deleted'][2]
 return {'files':38,'completeCpuRgba':9,'nativeReferenceOnly':True,'trueDepth20':True,'legacyDepth17':True,'selectionExportsExact':True,'visibilityAndTombstoneUndoExact':True,'freshNodeIds':old+new}
def state(s,scene):
 assert s['scene']==scene and s['t']==0 and s['playing'] is s['busy'] is False and s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu'
 a=s['address'];assert a['path']=='/tria-rs/studio/' and a['search']=='?scene=gltf-pbr-gallery&keep=opaque%20value' and a['hash']=='#cpu' and a['navigation']==1 and number(a['timeOrigin'])>0 and type(a['history']) is int and a['history']>0
 assert type(s['serial']) is int and s['serial']>0 and all(type(x) is int and x>0 for x in s['physical']) and all(type(s[k]) is bool for k in ('undo','redo','staticExport','parentMethod'))
 for k in ('yaw','pitch','zoom'):number(s[k])
def focus_row(f,id):
 assert idval(f['nodeId'],True)==id and f['tag']=='BUTTON' and f['documentHasFocus'] is True
def hierarchy(s,ids,want,folds=(),selected=None,hidden=False,deleted=False,focus=None):
 ix=indexes(deleted);tree(s['tree'],ids,selected,hidden,deleted)
 assert s['parentMethod'] is want
 expected=[{'nodeId':str(ids[i]),'parentId':None if PARENTS[i] is None else str(ids[PARENTS[i]])} for i in ix] if want else None
 exact(s['parents'],expected)
 if want:assert len({x['nodeId'] for x in s['parents']})==len(ix)
 rows=s['hierarchy'];assert [idval(x['id']) for x in rows]==[ids[i] for i in ix]
 def shown(i):
  p=PARENTS[i]
  while p is not None:
   if p in folds:return False
   p=PARENTS[p]
  return True
 for i,r in zip(ix,rows,strict=True):
  branch=any(PARENTS[k]==i for k in ix);vis=not want or shown(i)
  exact({k:r[k] for k in ('selected','level','expanded','hidden','visible','label')},{'selected':str(ids[i]==selected).lower(),'level':str((DEPTH[i] if want else min(DEPTH[i],17))+1),'expanded':str(i not in folds).lower() if want and branch else None,'hidden':not vis,'visible':vis,'label':NAMES[i]+(' (culled)' if hidden and i==23 else '')})
  assert type(r['tabIndex']) is int and r['tabIndex'] in (-1,0)
  if not vis:assert r['tabIndex']==-1
 stops=[x for x in rows if x['tabIndex']==0];assert len(stops)==1 and stops[0]['visible'] is True
 if focus is not None:assert stops[0]['id']==ids[focus];focus_row(s['active'],ids[focus])
 if selected is None:assert not s['nativeName'] and s['picked']=='—'
 else:assert s['nativeName']==s['picked']==NAMES[ids.index(selected)]
 c=s['controls'];assert c['group'] is want
 if not want:assert c['toggle'] is c['status'] is None;return
 assert c['role']=='group' and c['label']=='Hierarchy disclosure' and c['status']['role']=='status' and c['status']['live']=='polite' and c['status']['text']
 b=c['toggle'];assert b['tag']=='BUTTON' and b['type']=='button' and b['id']==TOGGLE and STATUS in b['describedBy'].split()
 si=ids.index(selected) if selected is not None else None;branch=si is not None and any(PARENTS[k]==si for k in ix)
 if branch:
  assert c['hidden'] is False and b['disabled'] is False and b['ariaDisabled']=='false' and b['tabIndex']==0
  assert b['ariaExpanded']==str(si not in folds).lower() and b['text']==('Expand selected branch' if si in folds else 'Collapse selected branch')
 else:assert b['ariaDisabled']=='true' and (b['disabled'] is True or b['tabIndex']==-1)
def raw_file(a,meta,seen,file):
 assert meta['file']==file and file not in seen and PurePosixPath(file).name==file;seen.add(file)
 p=a.evidence/file;assert p.is_file() and not p.is_symlink();b=p.read_bytes();exact({'bytes':meta['bytes'],'sha256':meta['sha256']},pair(b));return b
def stable(a,b):
 for k in ('scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','settings','clips','undo','redo','gizmo','tree','nativeName','picked','scope','parents','parentMethod','serial'):exact(a[k],b[k])
def click(act,view,id,node=None):
 e=act['event'];assert e['kind']=='click' and e['trusted'] is True and (e['id']==id if node is None else idval(e['nodeId'])==node)
 assert type(e['detail']) is int and ((e['detail']==0)==(view=='desktop'))
 if view=='mobile':assert e['pointerType']=='touch'
def key_action(act,key,fr,to):
 exact(act['event'],{'kind':'keydown','nodeId':fr,'key':key,'trusted':True});exact([act['from'],act['to']],[fr,to])
def rect_ok(rect,view=None,id=None,want=True):
 min_height=34 if view=='desktop' and id=='clear-pick' and want is False else 44
 assert number(rect['width'])>=44 and number(rect['height'])>=min_height
def find(s,q,count):
 exact(s['find'],{'query':q,'status':str(count)+(' match' if count==1 else ' matches'),'prevDisabled':count==0,'nextDisabled':count==0})
def verify(a,d):
 want=a.expect=='desired';assert d['schema']=='tria-r92-studio-hierarchy-disclosure-v1' and d['scope']==SCOPE and d['targetPassed'] is want
 assert a.runner_exit.read_text().strip()==('0' if want else '1') and d['signals']=={'errors':[],'external':[],'http':[]} and isinstance(d['browser'],str) and d['browser'] and d['playwright']=='1.62.1'
 built=provenance(a,d);nr=native(a,d);views=[];seen=set();names=set(COMMON_ROWS+(DESIRED_ROWS if want else []))
 for l,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  exact([l['view'],l['w'],l['h'],l['want']],[view,w,h,want]);ids,fresh=ids_from(l['ids']),ids_from(l['freshIds']);assert ids[-1]<fresh[0]
  assert l['skip']['id']=='studio-skip-viewport' and l['skip']['focusVisible'] is True;exact(l['files'],[[{'name':ASSET,'bytes':WIRE['bytes']}]]*2);exact(l['downloadCount'],2)
  caps=l['caps'];assert set(caps)==names
  focus={'root-focus':0,'left-root':0,'right-root':0,'right-child':1 if want else 0,'left-child':1 if want else 0,'branch-open':1,'leaf-focus':2,'parent-focus':1,'branch-collapsed':1,'find-first':21,'find-next':24,'find-wrap':21,'deep-parent':20,'deep-child':21,'two-folds':1}
  folds={'left-root':[0],'left-child':[1],'branch-collapsed':[1],'find-none':[1],'find-query':[1],'fold-selected':[23],'two-folds':[1,23],'visibility-hidden':[1,23],'visibility-restored':[1,23],'deleted':[1],'restored':[1]} if want else {}
  select={'selected-deep':21,'branch-selected':23,'fold-selected':23,'unfold-selected':23,'two-folds':23,'visibility-hidden':23,'visibility-restored':23}
  ss={}
  for n,c in caps.items():
   s=c['state'];state(s,0 if n=='builtin' else 10)
   p=raw_file(a,c['pixels'],seen,f'{view}-{n}.rgba');exact(s['physical'],[c['pixels']['w'],c['pixels']['h']]);assert s['serial']==c['pixels']['serial'];healthy_pixels(p,*s['physical'])
   j=raw_file(a,c['document'],seen,f'{view}-{n}.json')
   if n=='builtin':
    assert c['asset'] is None and s['staticExport'] is False and s['parentMethod'] is want and s['controls']['group'] is want;scene_doc(j,False);continue
   assert s['staticExport'] is True and not s['clips'];assert c['asset'] is not None
   g=raw_file(a,c['asset'],seen,f'{view}-{n}.glb')
   hidden=n in ('visibility-hidden','deleted');deleted=n=='deleted';scene_doc(j,True,hidden,deleted);exported_glb(g,hidden)
   hierarchy(s,fresh if n=='fresh' else ids,want,folds.get(n,[]),ids[select[n]] if n in select else None,hidden,deleted,focus.get(n))
   ss[n]=(p,j,g)
  before=caps['local']['state'];assert before['undo'] is before['redo'] is False
  for n in ('root-focus','left-root','right-root','right-child','left-child','find-none','find-query','find-first','find-next','find-wrap',*(['branch-open','leaf-focus','parent-focus','branch-collapsed','deep-parent','deep-child'] if want else [])):
   assert ss[n]==ss['local'];stable(before,caps[n]['state'])
  assert ss['local']==ss['cleared']==ss['restored']==ss['fresh'] and ss['local'][1:]==ss['selected-deep'][1:]==ss['branch-selected'][1:]
  assert ss['branch-selected']==ss['visibility-restored']
  for n in ('fold-selected','unfold-selected','two-folds') if want else ():
   assert ss[n]==ss['branch-selected'];stable(caps['branch-selected']['state'],caps[n]['state'])
  for n,b in [('visibility-hidden','branch-selected'),('deleted','local')]:assert all(x!=y for x,y in zip(ss[n],ss[b],strict=True))
  hdoc=strict(ss['visibility-hidden'][1]);hdoc['nodes'][23]['visible']=True;exact(hdoc,strict(ss['branch-selected'][1]))
  assert ss['visibility-hidden'][2]==ss['deleted'][2]
  for n,undo,redo in [('cleared',False,False),('branch-selected',False,False),('visibility-hidden',True,False),('visibility-restored',False,True),('deleted',True,False),('restored',False,True),('fresh',False,False)]:exact([caps[n]['state']['undo'],caps[n]['state']['redo']],[undo,redo])
  find(caps['find-none']['state'],'absent-R92',0)
  for n in ('find-query','find-first','find-next','find-wrap'):find(caps[n]['state'],'r92nEeDlE',2)
  find(caps['fresh']['state'],'',0)
  actions=l['actions']
  common=['legacy','leftRoot','rightRoot','rightChild','leftChild','none','noneTab','query','first','next','wrap','activate','clear','branch','hide','visibilityUndo','delete','undo']
  desired=['branchOpen','leafFocus','parentFocus','branchCollapse','deepParent','deepChild','fold','unfold','foldAgain','focusA','foldA']
  assert set(actions)==set(common+(desired if want else []))
  legacy=actions['legacy'];assert legacy['row']['focusVisible'] is True and legacy['next']['tag']=='SUMMARY' and legacy['ret']['nodeId']==legacy['row']['nodeId'] and legacy['clear']['id']=='clear-pick'
  idval(legacy['row']['nodeId']);assert actions['noneTab']['clear']['id']=='clear-pick' and actions['noneTab']['input']['id']==INPUT
  for k,key,fr,to in [('leftRoot','ArrowLeft',0,0),('rightRoot','ArrowRight',0,0),('rightChild','ArrowRight',0,1 if want else 0),('leftChild','ArrowLeft',1 if want else 0,1 if want else 0)]+([('branchOpen','ArrowRight',1,1),('leafFocus','ArrowRight',1,2),('parentFocus','ArrowLeft',2,1),('branchCollapse','ArrowLeft',1,1),('deepParent','ArrowLeft',21,20),('deepChild','ArrowRight',20,21),('focusA','ArrowRight',0,1),('foldA','ArrowLeft',1,1)] if want else []):key_action(actions[k],key,ids[fr],ids[to])
  for k,i in [('first',21),('next',24),('wrap',21)]:
   x=actions[k];assert x['id']==NEXT;exact(x['expected'],ids[i]);click(x,view,NEXT);rect_ok(x['rect']);focus_row(x['focus'],ids[i])
  for k,id in [('clear','clear-pick'),('hide','toggle-local-visibility'),('visibilityUndo','undo-edit'),('delete','hide-selected'),('undo','undo-edit')]+([('fold',TOGGLE),('unfold',TOGGLE),('foldAgain',TOGGLE)] if want else []):
   x=actions[k];assert x['id']==id;rect_ok(x['rect'],view,id,want);click(x,view,id);assert x['activation']==('touch' if view=='mobile' else 'keyboard')
  x=actions['activate'];exact(x['id'],ids[21]);click(x,view,'',ids[21])
  x=actions['branch'];exact([x['index'],x['id'],x['name']],[23,ids[23],NAMES[23]]);click(x,view,'',ids[23])
  for x,ext,k,id in zip(l['downloads'],('json','glb'),(1,2),('export-json','export-glb'),strict=True):
   assert x['id']==id and x['filename']=='Tria-Studio-local-asset.'+ext and x['activation']==('touch' if view=='mobile' else 'keyboard')
   assert raw_file(a,x,seen,f'{view}-before-download.{ext}')==ss['branch-selected'][k];stable(x['before'],x['after'])
  views.append({'view':view,'actualTarget':want,'retainedHealthy':True,'actualDepth20':want,'unfoldedAncestorFind':want,'viewOnlyRgbaDocumentGlbSerialExact':True,'nativeSelectionOnActivationOnly':True,'visibilityAndTombstoneUndoExact':True,'twoIndependentFolds':want,'freshAllExpanded':True,'rawFiles':3*len(names)+1,'nativeRowIds':ids,'freshIds':fresh})
 for l,(view,w,h) in zip(d['noJs'],VIEWS,strict=True):exact(l,{'view':view,'w':w,'h':h,'groupCount':int(want),'hidden':True,'toggleCount':int(want),'skipHidden':True})
 assert len(seen)==sum(v['rawFiles'] for v in views) and {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file() and not p.is_symlink() for p in a.evidence.iterdir())
 return {'classification':'observed_view_only_hierarchy_disclosure' if want else 'observed_missing_hierarchy_disclosure','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':len(seen),'noJs':2}
def self_test():
 def denied(fn):
  try:fn()
  except (AssertionError,struct.error,ValueError):return
  raise AssertionError('invalid pure observation admitted')
 for w,h,b in ((2,2,b'\0'*16),(2,2,b'\0'*12),(0,1,b'')):denied(lambda:healthy_pixels(b,w,h))
 for x in (False,0,-1,2**53,.5):denied(lambda:idval(x))
 for b in (b'',b'glTF'+b'\0'*24,struct.pack('<4sII',b'glTF',2,12)):denied(lambda:glb_chunks(b))
 ids=list(range(10,36));rr=[{'id':ids[i],'name':NAMES[i],'depth':min(DEPTH[i],17),'visible':True,'selected':False} for i in range(26)]
 tree(rr,ids);denied(lambda:tree(rr[::-1],ids));denied(lambda:tree(rr,ids,ids[1]));bad=copy.deepcopy(rr);bad[21]['depth']=20;denied(lambda:tree(bad,ids));bad=copy.deepcopy(rr);bad[0]['id']=True;denied(lambda:tree(bad,ids))
 assert len(COMMON_ROWS)==20 and len(DESIRED_ROWS)==9 and len(set(COMMON_ROWS+DESIRED_ROWS))==29 and 2*(3*20+1)==122 and 2*(3*29+1)==176
 print('R92 pure parser contracts reject malformed buffers/IDs/GLBs/tree/selection and incomplete inventories. No runtime claim.')
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=['old','desired'])
 for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence','oracle','native-origin'):p.add_argument('--'+k,type=Path)
 for k in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+k)
 a=p.parse_args()
 if a.self_test:self_test();return
 assert a.expect and all(getattr(a,k.replace('-','_')) is not None for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence','oracle','native-origin','expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'))
 print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
if __name__=='__main__':main()
