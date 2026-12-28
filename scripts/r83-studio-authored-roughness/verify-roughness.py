"""Strict R83 test-only authored roughness, existing native history reference and transient controls."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite,isclose,sin,cos,tan,radians,hypot,sqrt
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual Studio selected unique static local GLB material roughness via explicit Stage history; transient override, full CPU RGBA and material-only exports'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r83_authored_roughness_tests.rs','scripts/r83-studio-authored-roughness/roughness-browser.cjs','scripts/r83-studio-authored-roughness/verify-roughness.py')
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
 assert o['schema']=='tria-r83-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'



NAMES=['R83Root','R83Unique','R83SharedA','R83SharedB']
ASSET='r83-roughness.glb';ANIMATED='r83-animated.glb';UNSUPPORTED='r83-unsupported.glb'
GROUP='authored-roughness-controls';STATUS='authored-roughness-status';INPUT='authored-roughness';APPLY='apply-authored-roughness';FROM=.125;TO=.875
NATIVE_ROWS=['before','temporary','temporary-reset','reference-edited','reference-undo','reference-redo','fresh']
COMMON_ROWS=['builtin','builtin-selected','animated','animated-selected','unsupported','multi','unlit','texture','local','shared-a','shared-b','selected','temporary','temporary-reset','fresh','fresh-selected','hidden','remaining-shared','restored-shared']
EDIT_ROWS=['draft-blank','blank-ui-denied','draft-keys','draft-value','edited','undone','redone','restore-roughness','same-ui-denied']
DENIALS=['builtin-denied','animated-denied','multi-denied','unlit-denied','texture-denied','no-target-denied','shared-a-denied','shared-b-denied','temporary-denied','wrong-id','unknown-id','negative-id','fractional-id','unsafe-id','nan-id','same-value','rounded-noop','stale-expected','negative-value','over-one','negative-rounded-zero','over-one-rounded','nan-expected','nan-value','infinite-value','drag-denied','prior-id-denied','hidden-denied','detached-share-denied']
EMPTY_ASSET={'builtin','builtin-selected','animated','animated-selected','builtin-denied','animated-denied'}
UNSUPPORTED_ROWS={'unsupported','multi','unlit','texture','multi-denied','unlit-denied','texture-denied'}
HIDDEN_ROWS={'hidden','remaining-shared','hidden-denied','detached-share-denied'}
EDITED_ROWS={'edited','redone'}
ORACLE={'schema':'tria-r83-native-roughness-reference-v1','viewport':[128,96],'nativeReferenceOnly':True,'uniqueAndSharedHandlesExact':True,'temporaryOverrideNotAuthored':True,'oneExistingHistoryCommand':True,'earlierFrameImmutable':True,'completeUndoRedoExact':True,'animatedStaticExportDenied':True,'unsupportedBindingsAdmitted':True,'rows':NATIVE_ROWS}
V=[(1.,0.,0.),(-1.,0.,0.),(0.,1.,0.),(0.,-1.,0.),(0.,0.,1.),(0.,0.,-1.)]
POS=[tuple(x*.5 for x in v) for v in V]
IND=[4,0,2,4,2,1,4,1,3,4,3,0,5,2,0,5,1,2,5,3,1,5,0,3]
UV=[1.,.5,0.,.5,.5,1.,.5,0.,.75,.75,.25,.25]
COLORS=[[.875,.5,.25,1.],[.25,.5,.875,1.],[.25,.5,.875,1.]]
PNG='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGM40ODwHwAGBAKAhQLkFgAAAABJRU5ErkJggg=='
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
def geometry(j,data,prim,texture=False):
 assert prim.get('mode',4)==4 and not prim.get('targets')
 attrs=prim['attributes'];assert decode(j,data,attrs['POSITION'],3,{5126})==POS
 assert decode(j,data,attrs['NORMAL'],3,{5126})==V and [x[0] for x in decode(j,data,prim['indices'],1,{5121,5123,5125})]==IND
 if texture:assert decode(j,data,attrs['TEXCOORD_0'],2,{5126})==list(zip(UV[::2],UV[1::2]))
def pbr(j,prim,rough,metal,color,unlit=False,texture=False):
 i=idval(prim['material'],True);m=j['materials'][i];q=m['pbrMetallicRoughness'];assert q.get('roughnessFactor',1.)==rough and q.get('metallicFactor',1.)==metal and q.get('baseColorFactor',[1.,1.,1.,1.])==color
 assert ('KHR_materials_unlit' in m.get('extensions',{})) is unlit
 assert ('baseColorTexture' in q) is texture and m.get('alphaMode','OPAQUE')=='OPAQUE'
 return i
def authored_glb(b,kind):
 j,data=glb_chunks(b);literal=struct.pack('<36f24H',*[x for v in POS for x in v],*[x for v in V for x in v],*IND)
 if kind=='animated':literal+=struct.pack('<8f',0,1,-1.25,0,0,-1,0,0)
 if kind=='unsupported':literal+=struct.pack('<12f',*UV)
 assert data==literal and j['buffers']==[{'byteLength':len(literal)}] and j['scene']==0 and j['scenes']==[{'nodes':[0]}]
 assert j['nodes']==[{'name':NAMES[0],'children':[1,2,3]},{'name':NAMES[1],'mesh':0,'translation':[-1.25,0,0]},{'name':NAMES[2],'mesh':1},{'name':NAMES[3],'mesh':2 if kind=='unsupported' else 1,'translation':[1.25,0,0]}]
 if kind=='animated':
  assert j['animations']==[{'name':'R83Move','samplers':[{'input':3,'output':4,'interpolation':'LINEAR'}],'channels':[{'sampler':0,'target':{'node':1,'path':'translation'}}]}]
  assert j['bufferViews'][3:]==[{'buffer':0,'byteOffset':192,'byteLength':8},{'buffer':0,'byteOffset':200,'byteLength':24}]
 else:assert not j.get('animations')
 if kind=='unsupported':
  assert j['images']==[{'uri':'data:image/png;base64,'+PNG}] and j['textures']==[{'source':0}] and len(j['meshes'])==3 and len(j['materials'])==4
  assert [len(m['primitives']) for m in j['meshes']]==[2,1,1]
  ps=[x for m in j['meshes'] for x in m['primitives']]
  assert [x['material'] for x in ps]==[0,1,2,3]
  for i,x in enumerate(ps):geometry(j,data,x,i==3)
  assert pbr(j,ps[0],FROM,.75,COLORS[0])==0 and pbr(j,ps[1],.5,.5,COLORS[1])==1
  assert pbr(j,ps[2],.5,0,COLORS[2],True)==2 and pbr(j,ps[3],.5,.5,[1]*4,texture=True)==3
 else:
  assert not j.get('images') and len(j['meshes'])==len(j['materials'])==2
  for i,m in enumerate(j['meshes']):
   assert len(m['primitives'])==1;pr=m['primitives'][0];geometry(j,data,pr);assert pbr(j,pr,[FROM,.5][i],[.75,.5][i],COLORS[i])==i
def exported_glb(b,rough=FROM,hidden=False,unsupported=False):
 j,data=glb_chunks(b);ns=j['nodes'];count=3 if hidden else 4;assert len(ns)==count+1 and not j.get('animations')
 assert [n['name'] for n in ns[:-1]]==NAMES[:count] and j['scene']==0 and j['scenes']==[{'nodes':[0,count]}]
 sun=ns[-1];assert set(sun)=={'name','rotation','extensions'} and sun['name']=='sun' and sun['extensions']=={'KHR_lights_punctual':{'light':0}}
 assert len(sun['rotation'])==4 and isclose(sum(number(x)**2 for x in sun['rotation']),1.,rel_tol=2e-6,abs_tol=2e-6)
 assert j['extensions']=={'KHR_lights_punctual':{'lights':[{'color':[1.,.95689654,.9051724],'intensity':5.8,'type':'directional'}]}}
 assert 'KHR_lights_punctual' in j['extensionsUsed']
 assert ns[0]['children']==list(range(1,count))
 materials=[]
 for i,n in enumerate(ns[1:count],1):
  assert n.get('translation',[0,0,0])==[[-1.25,0,0],[0,0,0],[1.25,0,0]][i-1] and n.get('rotation',[0,0,0,1])==[0,0,0,1] and n.get('scale',[1,1,1])==[1,1,1]
  ps=j['meshes'][n['mesh']]['primitives'];assert len(ps)==(2 if unsupported and i==1 else 1)
  for k,pr in enumerate(ps):
   geometry(j,data,pr,unsupported and i==3)
   if unsupported:q=pbr(j,pr,FROM if i==1 and k==0 else .5,.75 if i==1 and k==0 else 0 if i==2 else .5,COLORS[0] if i==1 and k==0 else [1]*4 if i==3 else COLORS[1],i==2,i==3)
   else:q=pbr(j,pr,rough if i==1 else .5,.75 if i==1 else .5,COLORS[0 if i==1 else 1])
   materials.append(q)
 if not unsupported:assert materials[0]!=materials[1] and (hidden or materials[1]==materials[2]) and not j.get('images')
 else:assert len(set(materials))==4 and len(j['images'])==1
 return j,data,materials[0]
def doc(b,rough=FROM,hidden=False,local=True,unsupported=False):
 d=strict(b);assert d['version']=='1.0.0';c=d['camera'];assert set(c)=={'eye','target','up','fov_y','aspect','near','far'}
 for k in ('eye','target','up'):assert len(c[k])==3;[number(x) for x in c[k]]
 assert 0<number(c['near'])<number(c['far']) and number(c['aspect'])>0 and number(c['fov_y'])>0
 if not local or unsupported:return d
 ns=d['nodes'];assert len(ns)==4 and [n['name'] for n in ns]==NAMES
 for i,n in enumerate(ns):
  assert n.get('parent')==(None if i==0 else 0) and n['translation']==[[0,0,0],[-1.25,0,0],[0,0,0],[1.25,0,0]][i] and n['scale']==[1,1,1] and n['rotation']==[0,0,0,1]
  assert n['visible'] is not(hidden and i==3)
  if i==0 or hidden and i==3:assert all(n.get(k) is None for k in ('material','mesh','primitive'))
  else:assert type(n['material']) is int
 i,j=ns[1]['material'],ns[2]['material'];assert i!=j and (hidden or ns[3]['material']==j)
 assert d['materials'][i]['roughness']==rough and d['materials'][j]['roughness']==.5
 return d
def material_delta(a,b):
 assert a[0]!=b[0] and a[1]!=b[1] and a[2]!=b[2]
 d=doc(a[1]);e=doc(b[1],TO);i=d['nodes'][1]['material'];assert e['nodes'][1]['material']==i;e['materials'][i]['roughness']=FROM;exact(d,e)
 j,x,m=exported_glb(a[2]);k,y,n=exported_glb(b[2],TO);assert x==y and m==n;k['materials'][n]['pbrMetallicRoughness']['roughnessFactor']=FROM;exact(j,k)
def native(a,d):
 r=a.oracle;raw=(r/'oracle.json').read_bytes();assert H(raw)==a.expected_oracle_sha and pair(raw)==d['oracle'];o=strict(raw)
 ids=[idval(x) for x in o['ids']+o['freshIds']];assert len(ids)==8 and ids==sorted(set(ids))
 assert {k:v for k,v in o.items() if k not in ('ids','freshIds')}==ORACLE
 ob=a.native_origin.read_bytes();assert H(ob)==a.expected_native_origin_sha;origin=strict(ob)
 assert origin['schema']=='tria-r83-native-roughness-origin-v1' and origin['mode']=='fresh_for_observation' and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and origin['nativeExit']==0 and origin['oracle']==pair(raw)
 assert origin['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 names={'oracle.json',ASSET,ANIMATED,UNSUPPORTED}|{f'{n}.{x}' for n in NATIVE_ROWS for x in ('rgba','json','glb')}
 assert len(names)==25 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
 rows={n:(r/n).read_bytes() for n in names};assert origin['files']=={k:pair(v) for k,v in rows.items()}
 for n,k,kind in ((ASSET,'nativeAsset','static'),(ANIMATED,'nativeAnimated','animated'),(UNSUPPORTED,'nativeUnsupported','unsupported')):
  assert pair(rows[n])==d[k];authored_glb(rows[n],kind)
 ss={}
 for n in NATIVE_ROWS:
  p,j,g=[rows[n+'.'+x] for x in ('rgba','json','glb')];healthy_pixels(p,128,96);v=TO if n in ('reference-edited','reference-redo') else FROM;doc(j,v);exported_glb(g,v);ss[n]=(p,j,g)
 before=ss['before'];temp=ss['temporary'];assert temp[0]!=before[0] and temp[1:]==before[1:]
 assert before==ss['temporary-reset']==ss['reference-undo']==ss['fresh']
 assert ss['reference-edited']==ss['reference-redo'];material_delta(before,ss['reference-edited'])
 return {'files':25,'completeCpuRgba':7,'nativeReferenceOnly':True,'uniqueAndSharedHandlesExact':True,'temporaryOverrideNotAuthored':True,'completeMaterialOnlyEdit':True,'oneExistingHistoryCommand':True,'completeUndoRedoExact':True,'freshNodeIds':ids}
def state(s,scene):
 assert s['scene']==scene and s['t']==0 and s['playing'] is s['busy'] is False and s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu'
 address=s['address'];assert address['path']=='/tria-rs/studio/' and address['search']=='?scene=gltf-pbr-gallery&keep=opaque%20value' and address['hash']=='#cpu' and address['navigation']==1 and number(address['timeOrigin'])>0 and type(address['history']) is int and address['history']>0
 assert type(s['serial']) is int and s['serial']>0 and all(type(x) is int and x>0 for x in s['physical'])
 assert all(type(s[k]) is bool for k in ('undo','redo','staticExport'))
 assert s['gizmo']['mode']=='Translate' and s['gizmo']['requestedSpace']==s['gizmo']['effectiveSpace']=='World' and s['gizmo']['visible'] is False and s['gizmo']['hasTarget'] is bool(s['nativeName'])
 assert float(s['settings']['scrub'])==0
 for k in ('yaw','pitch','zoom'):number(s[k])

def target(s,want,node=None,value=None,draft=None):
 q=s['controls'];assert s['nativeMethods']==[want]*2
 if not want:
  assert q['group'] is False and s['native'] is q['input'] is q['apply'] is None;return
 assert q['group'] is True and q['role']=='group' and q['label']=='Authored roughness' and q['hidden'] is not s['staticExport'] and q['status']['role']=='status' and q['status']['text']
 b=q['apply'];i=q['input'];assert b['count']==1 and b['tag']=='BUTTON' and b['type']=='button' and b['text']=='Apply roughness' and b['disabled'] is False and STATUS in b['describedBy'].split()
 assert i['count']==1 and i['tag']=='INPUT' and i['type']=='number' and i['min']=='0' and i['max']=='1' and STATUS in i['describedBy'].split() and q['inputLabels']==['Authored roughness']
 if node is not None:idval(node)
 assert s['native']==(None if node is None else {'nodeId':str(node),'roughness':value})
 assert i['disabled'] is (node is None) and b['ariaDisabled']==str(node is None).lower() and b['tabIndex']==(-1 if node is None else 0)
 if draft is None:draft='' if value is None else str(value)
 assert i['value']==draft
def identity(s,hidden=False):
 names=NAMES[:3] if hidden else NAMES;ns=s['tree'];assert [n['name'] for n in ns]==names and [n['depth'] for n in ns]==[0]+[1]*(len(names)-1) and all(n['visible'] is True for n in ns)
 i=[idval(n['id']) for n in ns];assert i==sorted(set(i)) and i==[n['id'] for n in s['hierarchy']] and sum(n['tabIndex']==0 for n in s['hierarchy'])==1;return i
def focus_target(a,id):
 assert a['id']==id and a['focusVisible'] is a['documentHasFocus'] is True
 r=a['rect'];w,h=a['viewport'];assert r['w']>=44 and r['h']>=44 and r['x']>=-1 and r['y']>=-1 and r['x']+r['w']<=w+1 and r['y']+r['h']<=h+1 and a['scrollWidth']<=w+1
def choose(meta,row,node,name,view):
 s=row[0];assert meta['id']==node and meta['activation']==('touch' if view=='mobile' else 'keyboard')
 assert s['nativeName']==s['picked']==name and [x['id'] for x in s['tree'] if x['selected']]==[node] and next(n for n in s['hierarchy'] if n['id']==node)['tabIndex']==0
 assert s['scope'].startswith('Selected node: '+name+'. ')
 if view=='desktop':assert meta['focus']['nodeId']==node and meta['focus']['focusVisible'] is meta['focus']['documentHasFocus'] is True

def stable(a,b,selection=True,history=True,material=True,native=True):
 for k in ('scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','settings','clips'):exact(a[k],b[k])
 if history:
  for k in ('undo','redo'):exact(a[k],b[k])
 if material:exact(a['materialOverride'],b['materialOverride'])
 if selection:
  for k in ('gizmo','tree','nativeName','picked','scope','hierarchy'):exact(a[k],b[k])
  if native:exact(a['native'],b['native'])
def rawfile(a,ref,name,seen):
 assert ref['file']==name and PurePosixPath(name).name==name and name not in seen;seen.add(name)
 p=a.evidence/name;assert p.is_file() and not p.is_symlink();b=p.read_bytes();assert pair(b)=={k:ref[k] for k in ('bytes','sha256')};return b

def capture(a,row,prefix,name,seen):
 n=prefix+'-'+name;s=row['state'];state(s,0 if name.startswith('builtin') else 10)
 p=rawfile(a,row['pixels'],n+'.rgba',seen);pr=row['pixels'];assert [pr['w'],pr['h']]==s['physical'] and pr['serial']==s['serial'];healthy_pixels(p,pr['w'],pr['h'])
 raw=rawfile(a,row['document'],n+'.json',seen);asset=None
 if name in EMPTY_ASSET:
  assert s['staticExport'] is False and row['asset'] is None;doc(raw,local=False)
 elif name in UNSUPPORTED_ROWS:
  assert s['staticExport'] is True;asset=rawfile(a,row['asset'],n+'.glb',seen);doc(raw,unsupported=True);exported_glb(asset,unsupported=True)
 else:
  assert s['staticExport'] is True and s['clips']==[];asset=rawfile(a,row['asset'],n+'.glb',seen)
  hidden=name in HIDDEN_ROWS;v=TO if name in EDITED_ROWS else FROM;doc(raw,v,hidden);exported_glb(asset,v,hidden)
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
 assert d['schema']=='tria-r83-studio-authored-roughness-v1' and d['scope']==SCOPE and d['signals']=={'errors':[],'external':[],'http':[]} and d['playwright']=='1.62.1' and re.fullmatch(r'\d+(?:\.\d+){3}',d['browser'])
 want=a.expect=='desired';assert d['targetPassed'] is want and a.runner_exit.read_text().strip()==('0' if want else '1')
 built=provenance(a,d);nr=native(a,d);seen=set();views=[]
 for l,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert (l['view'],l['w'],l['h'],l['want'],l['downloadCount'])==(view,w,h,want,4 if want else 2)
  names=set(COMMON_ROWS+(EDIT_ROWS+DENIALS if want else []));assert set(l['caps'])==names
  rows={n:capture(a,l['caps'][n],view,n,seen) for n in names}
  builtin,bs,anim,asel,us,mu,un,tx,local,sa,sb,sel,temp,reset,fresh,fs,hidden,rs,restore_share=[rows[n] for n in COMMON_ROWS]
  bsel=l['builtinSelection'];index=bsel['index'];assert type(index) is int and index==next(i for i,n in enumerate(builtin[0]['tree']) if n['visible'] and n['name'])
  bnode=builtin[0]['tree'][index];assert idval(bnode['id'],True)==bsel['nodeId'] and bnode['name']==bsel['name'];choose({**bsel,'id':bnode['id']},bs,bnode['id'],bnode['name'],view);equal(builtin,bs,False)
  ai=identity(anim[0]);ui=identity(us[0]);first=identity(local[0]);second=identity(fresh[0]);assert ai[-1]<ui[0] and ui[-1]<first[0] and first[-1]<second[0] and l['first']==first and l['second']==second
  choose(l['animSelection'],asel,ai[1],NAMES[1],view);equal(anim,asel,False)
  for p0,r0,n in zip(l['blocked'],(mu,un,tx),range(1,4),strict=True):assert p0['index']==n;choose(p0,r0,ui[n],NAMES[n],view);equal(us,r0,False)
  for p0,r0,n in zip(l['shared'],(sa,sb),range(2,4),strict=True):assert p0['index']==n;choose(p0,r0,first[n],NAMES[n],view);equal(local,r0,False)
  for k,r0,id,name,ix in (('pick',sel,first[1],NAMES[1],1),('freshPick',fs,second[1],NAMES[1],1),('remaining',rs,second[2],NAMES[2],2)):
   assert l[k]['index']==ix;choose(l[k],r0,id,name,view)
  assert l['beforeHide']['index']==3 and l['beforeHide']['id']==second[3] and l['beforeHide']['name']==NAMES[3]
  for k,name,r in (('animatedFile',ANIMATED,'nativeAnimated'),('unsupportedFile',UNSUPPORTED,'nativeUnsupported'),('file',ASSET,'nativeAsset'),('refile',ASSET,'nativeAsset')):assert l[k]==[{'name':name,'bytes':d[r]['bytes']}]
  assert l['skip']['id']=='studio-skip-viewport' and l['skip']['focusVisible'] is True
  for row in (builtin,bs,anim,asel,us,mu,un,tx,local,sa,sb,temp,fresh,hidden,rs,restore_share):target(row[0],want)
  for row,id in ((sel,first[1]),(reset,first[1]),(fs,second[1])):target(row[0],want,id,FROM)
  equal(local,sel,False);equal(sel,temp,False);assert temp[1]!=sel[1];stable(sel[0],temp[0],material=False,native=False)
  assert temp[0]['materialOverride']['enabled'] is True and number(float(temp[0]['materialOverride']['rough']))==.88
  assert l['tempAction']=={'activation':'touch-checkbox+keyboard-range' if view=='mobile' else 'keyboard','settings':temp[0]['materialOverride']}
  assert l['resetAction']=={'activation':'touch' if view=='mobile' else 'keyboard'} and reset[0]['materialOverride']['enabled'] is False
  equal(sel,reset);equal(local,fresh);equal(reset,fs)
  assert identity(hidden[0],True)==identity(rs[0],True)==second[:3] and identity(restore_share[0])==second and hidden[0]['nativeName']=='' and rs[0]['nativeName']==restore_share[0]['nativeName']==NAMES[2]
  assert hidden[1]!=fresh[1] and hidden[3]!=fresh[3];equal(hidden,rs,False);equal(fresh,restore_share,False)
  for row in (local,sa,sb,sel,temp,reset,fresh,fs):assert row[0]['undo'] is row[0]['redo'] is False
  assert [hidden[0]['undo'],hidden[0]['redo'],restore_share[0]['undo'],restore_share[0]['redo']]==[True,False,False,True]
  history_action(l['hide'],'hide-selected',view);history_action(l['undoHide'],'undo-edit',view)
  labels=['before','edited'] if want else ['before'];assert len(l['downloads'])==2*len(labels)
  for i,label in enumerate(labels):
   r0=sel if label=='before' else rows['edited']
   for k,(ext,id) in enumerate((('json','export-json'),('glb','export-glb'))):
    q=l['downloads'][2*i+k];assert q['id']==id and q['activation']==('touch' if view=='mobile' else 'keyboard') and q['filename']=='Tria-Studio-local-asset.'+ext
    b=rawfile(a,q,view+'-'+label+'-download.'+ext,seen);assert b==r0[2+k];stable(q['before'],q['after']);assert q['before']['serial']==q['after']['serial']
  if want:
   q=l['desired'];assert set(q)=={'blankDraft','blankApply','keys','draft','apply','undo','redo','restore','sameApply'}
   for k in ('blankDraft','draft'):draft_action(q[k],view)
   for k in ('blankApply','apply','sameApply'):action(q[k],view)
   for k,id in (('undo','undo-edit'),('redo','redo-edit'),('restore','undo-edit')):history_action(q[k],id,view)
   keys=q['keys'];assert all(x['trusted'] is True for x in keys) and [x['key'] for x in keys if x['key']!='Control']==['ArrowLeft','Delete','z','z'] and any(x['key']=='z' and x['ctrl'] is True for x in keys)
   for n in ('draft-blank','blank-ui-denied','draft-keys','draft-value'):no_change(reset,rows[n])
   target(rows['draft-blank'][0],True,first[1],FROM,'');target(rows['draft-value'][0],True,first[1],FROM,str(TO))
   edited,undone,redone,restored,same=[rows[n] for n in ('edited','undone','redone','restore-roughness','same-ui-denied')]
   for row,v,hist in ((edited,TO,[True,False]),(undone,FROM,[False,True]),(redone,TO,[True,False]),(restored,FROM,[False,True])):
    target(row[0],True,first[1],v);assert identity(row[0])==first and [row[0]['undo'],row[0]['redo']]==hist
    assert row[0]['nativeName']==row[0]['picked']==NAMES[1] and [n['id'] for n in row[0]['tree'] if n['selected']]==[first[1]]
    stable(reset[0],row[0],history=False,native=False)
   assert edited[0]['serial']>reset[0]['serial'];material_delta(reset[1:],edited[1:]);equal(edited,redone);equal(reset,undone);equal(reset,restored);no_change(restored,same)
   assert [x['name'] for x in l['denials']]==DENIALS
   control=[(bs,bnode['id'],FROM,TO,'ordinary'),(asel,ai[1],FROM,TO,'ordinary'),(mu,ui[1],FROM,TO,'ordinary'),(un,ui[2],.5,TO,'ordinary'),(tx,ui[3],.5,TO,'ordinary'),(local,first[1],FROM,TO,'ordinary'),(sa,first[2],.5,TO,'ordinary'),(sb,first[3],.5,TO,'ordinary'),(temp,first[1],FROM,TO,'ordinary'),
    (restored,first[2],FROM,TO,'ordinary'),(restored,2**53-1,FROM,TO,'ordinary'),(restored,-1,FROM,TO,'ordinary'),(restored,first[1]+.5,FROM,TO,'ordinary'),(restored,2**53,FROM,TO,'ordinary'),(restored,None,FROM,TO,'nan-id'),
    (restored,first[1],FROM,FROM,'ordinary'),(restored,first[1],FROM,FROM+2**-30,'ordinary'),(restored,first[1],TO,.5,'ordinary'),(restored,first[1],FROM,-.01,'ordinary'),(restored,first[1],FROM,1.01,'ordinary'),(restored,first[1],FROM,-(2**-150),'ordinary'),(restored,first[1],FROM,1+2**-25,'ordinary'),(restored,first[1],None,TO,'nan-expected'),(restored,first[1],FROM,None,'nan-value'),(restored,first[1],FROM,None,'infinite-value'),(restored,first[1],FROM,TO,'drag'),
    (fs,first[1],FROM,TO,'ordinary'),(hidden,second[3],.5,TO,'ordinary'),(rs,second[2],.5,TO,'ordinary')]
   for q,(prior,node,expected,value,kind) in zip(l['denials'],control,strict=True):
    assert (q['node'],q['expected'],q['value'],q['kind'])==(node,expected,value,kind);v=q['result'];assert v['threw'] is True or v['returned'] is False
    if v['threw']:assert v['returned'] is None and isinstance(v['message'],str)
    else:assert v['threw'] is False and v['returned'] is False
    if kind=='drag':assert v['started'] is v['ended'] is True and len(v['ndc'])==2 and all(abs(number(x))<1 for x in v['ndc'])
    no_change(prior,rows[q['name']])
  else:assert l['desired']=={} and l['denials']==[]
  views.append({'view':view,'actualTarget':want,'nativeSelectedId':first[1],'sharedSiblingIds':first[2:],'freshSelectedId':second[1],'retainedHealthy':True,'completeMaterialOnlyEdit':want,'nativeUndoRedoExact':want,'actualTypedDenials':len(l['denials']),'rawFiles':3*len(names)-len(names&EMPTY_ASSET)+2*len(labels)})
 assert len(d['noJs'])==2
 for l,(v,w,h) in zip(d['noJs'],VIEWS,strict=True):assert (l['view'],l['w'],l['h'],l['groupCount'],l['inputCount'],l['applyCount'],l['hidden'],l['skipHidden'])==(v,w,h,int(want),int(want),int(want),True,True)
 assert len(seen)==sum(x['rawFiles'] for x in views) and {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file() and not p.is_symlink() for p in a.evidence.iterdir())
 return {'classification':'observed_selected_authored_roughness' if want else 'observed_missing_selected_authored_roughness','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':len(seen),'noJs':2}
def self_test():
 def denied(fn):
  try:fn()
  except (AssertionError,struct.error,ValueError):return
  raise AssertionError('invalid pure observation admitted')
 for w,h,b in ((2,2,b'\0'*16),(2,2,b'\0'*12),(0,1,b'')):denied(lambda:healthy_pixels(b,w,h))
 for x in (False,0,-1,2**53,.5):denied(lambda:idval(x))
 for b in (b'',b'glTF'+b'\0'*24,struct.pack('<4sII',b'glTF',2,12)):denied(lambda:glb_chunks(b))
 assert struct.unpack('<f',struct.pack('<f',FROM+2**-30))[0]==FROM
 assert struct.pack('<f',-(2**-150))==bytes.fromhex('00000080') and struct.unpack('<f',struct.pack('<f',1+2**-25))[0]==1.
 assert len(COMMON_ROWS)==19 and len(EDIT_ROWS)==9 and len(DENIALS)==29
 assert len(set(COMMON_ROWS+EDIT_ROWS+DENIALS))==57
 assert 3*len(COMMON_ROWS)-len(set(COMMON_ROWS)&EMPTY_ASSET)+2==55
 assert 3*57-len(EMPTY_ASSET)+4==169
 print('R83 parser-only: malformed raw buffers, IDs and GLBs rejected; exact represented noop and inventory. No runtime claim.')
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
