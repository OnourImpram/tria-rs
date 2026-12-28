"""Strict R84 test-only accessible native hierarchy find and focus-only jumps, complete raw controls."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite,isclose,sin,cos,tan,radians,hypot,sqrt
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual Studio accessible hierarchy find/jump; native selection only on existing activation, full scene and pixel preservation'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r84_hierarchy_find_tests.rs','scripts/r84-studio-hierarchy-find/find-browser.cjs','scripts/r84-studio-hierarchy-find/verify-find.py')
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
 assert o['schema']=='tria-r84-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'




NAMES=['R84Left','R84Valve','R84ValveExtra','R84Right','R84Valve','R84 <mesh> "Ω"','R84Other']
DEPTH=[0,1,1,0,1,1,1]
PARENTS=[None,0,0,None,3,3,3]
POSITIONS=[[0,0,0],[-1.5,0,0],[-.5,0,0],[0,0,0],[.5,0,0],[1.5,0,0],[0,1,0]]
ASSET='r84-hierarchy.glb'
GROUP='hierarchy-find-controls';INPUT='hierarchy-find';STATUS='hierarchy-find-status';PREV='hierarchy-find-prev';NEXT='hierarchy-find-next'
NATIVE_ROWS=['local','left','right','clear','hidden','restored','fresh']
COMMON_ROWS=['builtin','local','left','right','selected','selected-right','hidden','restored','fresh','fresh-selected']
DESIRED_ROWS=['query','next-first','next-extra','next-second','next-wrap','prev-wrap','activate-second','literal-query','literal-jump','none','none-focus','query-keys','query-clear','retained-query']
ORACLE={'schema':'tria-r84-native-hierarchy-reference-v1','viewport':[128,96],'duplicateNamesDistinctIds':True,'nativeReferenceOnly':True,'completeSelectionExportExact':True,'completeHideUndoExact':True,'rows':NATIVE_ROWS}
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
def authored_glb(b):
 assert pair(b)=={'bytes':1532,'sha256':'eda616649c37b3ce94b9a84f8caee8938dbc13e2dfa125f536d88719a00dd1ff'}
 j,data=glb_chunks(b)
 literal=struct.pack('<18f3H',-.5,-.5,0,.5,-.5,0,0,.5,0,*([0,0,1]*3),0,1,2)+b'\0\0'
 assert data==literal and j['buffers']==[{'byteLength':78}] and j['scene']==0 and j['scenes']==[{'nodes':[0,3]}]
 expected=[{'name':NAMES[0],'children':[1,2]},{'name':NAMES[1],'mesh':0,'translation':POSITIONS[1]},{'name':NAMES[2],'mesh':1,'translation':POSITIONS[2]},{'name':NAMES[3],'children':[4,5,6]},{'name':NAMES[4],'mesh':1,'translation':POSITIONS[4]},{'name':NAMES[5],'mesh':0,'translation':POSITIONS[5]},{'name':NAMES[6],'translation':POSITIONS[6]}]
 assert j['nodes']==expected and not j.get('animations') and len(j['meshes'])==len(j['materials'])==2
 for i,m in enumerate(j['meshes']):
  assert len(m['primitives'])==1;p=m['primitives'][0];assert p['material']==i;pos_normal_indices(j,data,p);material(j,p,[[1,0,0,1],[0,0,1,1]][i])
def scene_doc(b,local=True,hidden=False):
 d=strict(b);assert d['version']=='1.0.0' and set(d['camera'])=={'eye','target','up','fov_y','aspect','near','far'}
 c=d['camera'];assert all(len(c[k])==3 and all(isfinite(number(x)) for x in c[k]) for k in ('eye','target','up'));assert 0<number(c['near'])<number(c['far']) and number(c['aspect'])>0
 if not local:return d
 ns=d['nodes'];assert len(ns)==7 and [n['name'] for n in ns]==NAMES
 for i,n in enumerate(ns):
  assert n.get('parent')==PARENTS[i] and n['translation']==POSITIONS[i] and n['rotation']==[0,0,0,1] and n['scale']==[1,1,1]
  assert n['visible'] is not(hidden and i==4)
  if i in (0,3,6) or hidden and i==4:assert all(n.get(k) is None for k in ('material','mesh','primitive'))
  else:assert type(n['material']) is int and n['material']>=0
 return d
def exported_glb(b,hidden=False):
 j,data=glb_chunks(b);ns=j['nodes'];idx=[0,1,2,3,5,6] if hidden else list(range(7))
 nmap={old:new for new,old in enumerate(idx)}
 assert [n['name'] for n in ns[:-1]]==[NAMES[i] for i in idx] and j['scene']==0 and j['scenes']==[{'nodes':[0,3,len(idx)]}] and not j.get('animations')
 sun=ns[-1];assert set(sun)=={'name','rotation','extensions'} and sun['name']=='sun' and sun['extensions']=={'KHR_lights_punctual':{'light':0}}
 assert len(sun['rotation'])==4 and isclose(sum(number(x)**2 for x in sun['rotation']),1.,rel_tol=2e-6,abs_tol=2e-6)
 assert j['extensions']=={'KHR_lights_punctual':{'lights':[{'color':[1.,.95689654,.9051724],'intensity':5.8,'type':'directional'}]}}
 for old,i in nmap.items():
  n=ns[i];assert n.get('translation',[0,0,0])==POSITIONS[old] and n.get('rotation',[0,0,0,1])==[0,0,0,1] and n.get('scale',[1,1,1])==[1,1,1]
  kids=[nmap[k] for k,p in enumerate(PARENTS) if p==old and k in nmap];assert n.get('children',[])==kids
  if old in (0,3,6):assert 'mesh' not in n;continue
  ps=j['meshes'][idval(n['mesh'],True)]['primitives'];assert len(ps)==1;p=ps[0];pos_normal_indices(j,data,p);material(j,p,[1,0,0,1] if old in (1,5) else [0,0,1,1])
 return j,data
def tree(rows,ids,selected=None,hidden=False):
 ix=[0,1,2,3,5,6] if hidden else list(range(7))
 assert rows==[{'id':ids[i],'name':NAMES[i],'depth':DEPTH[i],'visible':True,'selected':ids[i]==selected} for i in ix]
def native(a,d):
 r=a.oracle;raw=(r/'oracle.json').read_bytes();assert H(raw)==a.expected_oracle_sha and pair(raw)==d['oracle'];o=strict(raw)
 ids=[idval(x) for x in o['ids']+o['freshIds']];assert len(ids)==14 and ids==sorted(set(ids))
 assert {k:v for k,v in o.items() if k not in ('ids','freshIds')}==ORACLE
 ob=a.native_origin.read_bytes();assert H(ob)==a.expected_native_origin_sha;origin=strict(ob)
 assert origin['schema']=='tria-r84-native-hierarchy-origin-v1' and origin['mode']=='fresh_for_observation' and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and origin['nativeExit']==0 and origin['oracle']==pair(raw)
 assert origin['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 names={'oracle.json',ASSET}|{f'{n}.{x}' for n in NATIVE_ROWS for x in ('rgba','json','glb','tree.json')}
 assert len(names)==30 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
 rows={n:(r/n).read_bytes() for n in names};assert origin['files']=={k:pair(v) for k,v in rows.items()}
 assert pair(rows[ASSET])==d['nativeAsset'];authored_glb(rows[ASSET])
 ss={};old,new=o['ids'],o['freshIds']
 for n in NATIVE_ROWS:
  p,j,g,t=[rows[n+'.'+x] for x in ('rgba','json','glb','tree.json')]
  healthy_pixels(p,128,96);scene_doc(j,True,n=='hidden');exported_glb(g,n=='hidden')
  tree(strict(t),new if n=='fresh' else old,old[1] if n=='left' else old[4] if n=='right' else None,n=='hidden')
  ss[n]=(p,j,g,t)
 assert ss['local']==ss['clear']==ss['restored'];assert ss['local'][:3]==ss['fresh'][:3]
 assert ss['left'][1:3]==ss['right'][1:3]==ss['local'][1:3]
 assert all(x!=y for x,y in zip(ss['hidden'][:3],ss['local'][:3],strict=True))
 return {'files':30,'completeCpuRgba':7,'completeNativeTreeJson':7,'nativeReferenceOnly':True,'duplicateNamesDistinctIds':True,'completeSelectionExportExact':True,'completeHideUndoExact':True,'freshNodeIds':ids}
def state(s,scene):
 assert s['scene']==scene and s['t']==0 and s['playing'] is s['busy'] is False and s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu'
 address=s['address'];assert address['path']=='/tria-rs/studio/' and address['search']=='?scene=gltf-pbr-gallery&keep=opaque%20value' and address['hash']=='#cpu' and address['navigation']==1 and number(address['timeOrigin'])>0 and type(address['history']) is int and address['history']>0
 assert type(s['serial']) is int and s['serial']>0 and all(type(x) is int and x>0 for x in s['physical'])
 assert all(type(s[k]) is bool for k in ('undo','redo','staticExport'))
 assert s['gizmo']['mode']=='Translate' and s['gizmo']['requestedSpace']==s['gizmo']['effectiveSpace']=='World' and s['gizmo']['visible'] is False and s['gizmo']['hasTarget'] is bool(s['nativeName'])
 assert float(s['settings']['scrub'])==0
 for k in ('yaw','pitch','zoom'):number(s[k])


def control(s,want,query='',count=0):
 q=s['controls']
 if not want:
  assert q['group'] is False and q['input'] is q['status'] is q['prev'] is q['next'] is None;return
 assert q['group'] is True and q['hidden'] is False and q['visible'] is True and q['role']=='group' and q['label']=='Find in hierarchy'
 i=q['input'];assert i['id']==INPUT and i['tag']=='INPUT' and i['type']=='search' and i['disabled'] is False and i['value']==query and STATUS in i['describedBy'].split() and q['inputLabels']==['Find in hierarchy']
 st=q['status'];assert st['role']=='status' and st['live']=='polite' and re.search(r'(?:^|\D)'+str(count)+' match'+('' if count==1 else 'es')+r'(?:$|\W)',st['text'],re.I)
 for k,id,label in [('prev',PREV,'Previous match'),('next',NEXT,'Next match')]:
  b=q[k];assert b['id']==id and b['tag']=='BUTTON' and b['type']=='button' and b['text']==label and STATUS in b['describedBy'].split()
  if count:assert b['disabled'] is False and b['tabIndex']==0 and b['ariaDisabled']!='true'
  else:assert b['disabled'] is True or b['tabIndex']==-1 and b['ariaDisabled']=='true'
def identity(s,ids,selected=None,hidden=False):
 tree(s['tree'],ids,selected,hidden)
 ix=[0,1,2,3,5,6] if hidden else list(range(7));h=s['hierarchy'];assert len(h)==len(ix)
 assert [x['id'] for x in h]==[ids[i] for i in ix] and [x['label'] for x in h]==[NAMES[i] for i in ix] and [x['level'] for x in h]==[str(DEPTH[i]+1) for i in ix]
 assert all(x['labelChildren']==0 and x['selected']==str(x['id']==selected).lower() and x['tabIndex'] in (0,-1) for x in h);assert sum(x['tabIndex']==0 for x in h)==1
 assert s['nativeName']==('' if selected is None else NAMES[ids.index(selected)])
 if selected is not None:assert s['picked']==s['nativeName'] and s['scope'].startswith('Selected node: '+s['nativeName']+'. ')
def focus(a,id=None,node=None,keyboard=True):
 assert a['documentHasFocus'] is True and a['nodeId']==node
 if id is not None:assert a['id']==id
 if keyboard:assert a['focusVisible'] is True and a['outlineWidth']>=1 and a['outlineStyle']!='none'
def stable(a,b):
 for k in ('scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','settings','clips','undo','redo','gizmo','tree','nativeName','picked','scope'):exact(a[k],b[k])
 assert [{k:v for k,v in x.items() if k!='tabIndex'} for x in a['hierarchy']]==[{k:v for k,v in x.items() if k!='tabIndex'} for x in b['hierarchy']]
def same(a,b,raw=True):
 if raw:assert a[1:]==b[1:]
 else:assert a[2:]==b[2:]
def no_change(a,b):
 stable(a[0],b[0]);assert a[0]['serial']==b[0]['serial'];same(a,b)
def verify(a,d):
 want=a.expect=='desired';assert a.runner_exit.read_bytes()==(b'0\n' if want else b'1\n')
 assert d['schema']=='tria-r84-studio-hierarchy-find-v1' and d['scope']==SCOPE and d['targetPassed'] is want and d['signals']=={'errors':[],'external':[],'http':[]}
 assert re.fullmatch(r'\d+\.\d+\.\d+\.\d+',d['browser']) and d['playwright']=='1.62.1'
 built=provenance(a,d);nr=native(a,d);seen=set();views=[]
 def read(r,file):
  assert r['file']==file and file not in seen and (a.evidence/file).is_file() and not (a.evidence/file).is_symlink()
  b=(a.evidence/file).read_bytes();assert {k:r[k] for k in ('bytes','sha256')}==pair(b);seen.add(file);return b
 assert len(d['lanes'])==2
 for l,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert (l['view'],l['w'],l['h'],l['want'])==(view,w,h,want)
  keyboard=view=='desktop';f=l['first'];fresh=l['second'];assert len(f)==len(fresh)==7 and [idval(x) for x in f+fresh]==sorted(set(f+fresh))
  names=set(COMMON_ROWS+(DESIRED_ROWS if want else []));assert set(l['caps'])==names
  rows={}
  for n,r in l['caps'].items():
   s=r['state'];local=n!='builtin';state(s,10 if local else 0);assert s['staticExport'] is local and s['tab']=='tab-tree'
   b=read(r['pixels'],view+'-'+n+'.rgba');p=r['pixels'];assert [p['w'],p['h']]==s['physical'] and p['serial']==s['serial'];healthy_pixels(b,p['w'],p['h'])
   j=read(r['document'],view+'-'+n+'.json');scene_doc(j,local,n=='hidden')
   g=None
   if local:g=read(r['asset'],view+'-'+n+'.glb');exported_glb(g,n=='hidden')
   else:assert r['asset'] is None
   if local:
    selected=f[1] if n in ['left','selected','query','next-first','next-extra','next-second','next-wrap','prev-wrap'] else f[4] if n in ['right','selected-right','activate-second','literal-query','literal-jump','none','none-focus','query-keys','query-clear','retained-query'] else fresh[4] if n=='fresh-selected' else None
    identity(s,fresh if n.startswith('fresh') else f,selected,n=='hidden')
   rows[n]=(s,b,j,g)
  for n in ('builtin','local','fresh'):control(rows[n][0],want)
  if not want:assert all(not x[0]['controls']['group'] for x in rows.values())
  local,left,right,selected,sr,hidden,restored,fr,fs=[rows[x] for x in ('local','left','right','selected','selected-right','hidden','restored','fresh','fresh-selected')]
  same(left,right,False);same(left,selected);same(right,sr);same(local,restored);same(local,fr);same(right,fs)
  assert all(x!=y for x,y in zip(local[1:],hidden[1:],strict=True))
  assert [hidden[0]['undo'],hidden[0]['redo']]==[True,False] and [restored[0]['undo'],restored[0]['redo']]==[False,True] and [fr[0]['undo'],fr[0]['redo']]==[False,False]
  assert l['file']==l['refile']==[{'name':ASSET,'bytes':d['nativeAsset']['bytes']}]
  for key,ids,i in (('leftPick',f,1),('rightPick',f,4),('pick',f,1),('reselect',fresh,4)):
   x=l[key];assert (x['id'],x['index'],x['name'],x['activation'])==(ids[i],i,NAMES[i],'keyboard' if keyboard else 'touch')
   if keyboard:focus(x['focus'],node=ids[i])
  lt=l['legacyTab'];focus(lt['row'],node=f[0]);focus(lt['next'],id='');assert lt['next']['tag']=='SUMMARY';focus(lt['ret'],node=f[0]);focus(lt['clear'],id='clear-pick')
  focus(l['skip'],id='studio-skip-viewport')
  for key,id in (('hide','hide-selected'),('undo','undo-edit')):
   x=l[key];assert x['id']==id and x['activation']==('keyboard' if keyboard else 'touch')
   if keyboard:focus(x['focus'],id)
  assert l['downloadCount']==len(l['downloads'])==4
  for i,x in enumerate(l['downloads']):
   name=['before','before','fresh','fresh'][i];ext=['json','glb'][i%2];assert x['id']=='export-'+ext and x['filename']=='Tria-Studio-local-asset.'+ext and x['activation']==('keyboard' if keyboard else 'touch')
   raw=read(x,view+'-'+name+'-download.'+ext);assert raw==(selected if name=='before' else fs)[2+i%2]
   stable(x['before'],x['after']);assert x['before']['serial']==x['after']['serial']
  actions=l['actions']
  if want:
   assert set(actions)=={'query','next-first','next-extra','next-second','next-wrap','prev-wrap','activate','special','literal','none','noneTab','keys','clear','retained'}
   for n in ['query','next-first','next-extra','next-second','next-wrap','prev-wrap']:
    control(rows[n][0],True,'r84vAlVe',3);no_change(selected,rows[n])
   focus(rows['query'][0]['active'],id=INPUT,keyboard=keyboard)
   for name,button,i in [('next-first',NEXT,1),('next-extra',NEXT,2),('next-second',NEXT,4),('next-wrap',NEXT,1),('prev-wrap',PREV,4),('literal-jump',NEXT,5)]:
    x=actions['literal' if name=='literal-jump' else name];assert x['id']==button and x['expected']==f[i] and x['event']['id']==button and x['event']['trusted'] is True and (x['event']['detail']==0) is keyboard
    focus(x['focus'],node=f[i],keyboard=keyboard);focus(rows[name][0]['active'],node=f[i],keyboard=keyboard);assert [z['id'] for z in rows[name][0]['hierarchy'] if z['tabIndex']==0]==[f[i]]
    ff=x['focus'];rr=ff['rect'];assert rr['w']>=44 and rr['h']>=44 and 0<=rr['x']+rr['w']/2<=w and 0<=rr['y']+rr['h']/2<=h and ff['scrollWidth']<=w+1
    rect=x['rect'];assert number(rect['width'])>=44 and number(rect['height'])>=44 and 0<=rect['x']+rect['width']/2<=w and 0<=rect['y']+rect['height']/2<=h
   ac=rows['activate-second'];same(right,ac);control(ac[0],True,'r84vAlVe',3);assert ac[0]['serial']>selected[0]['serial']
   act=actions['activate'];assert act['id']==f[4] and act['activation']==('keyboard' if keyboard else 'touch');focus(act['before'],node=f[4],keyboard=keyboard)
   for n,q,c in [('literal-query','<mesh>',1),('literal-jump','<mesh>',1),('none','absent-R84',0),('none-focus','absent-R84',0),('query-clear','',0),('retained-query','R84Valve',3)]:
    control(rows[n][0],True,q,c);no_change(ac,rows[n])
   no_change(ac,rows['query-keys']);focus(rows['query-keys'][0]['active'],id=INPUT,keyboard=keyboard)
   for key in ('query','special','none','clear','retained'):
    x=actions[key];focus(x['focus'],id=INPUT,keyboard=keyboard);r=x['rect'];assert number(r['width'])>=44 and number(r['height'])>=44 and 0<=r['x']+r['width']/2<=w and 0<=r['y']+r['height']/2<=h
   focus(actions['noneTab']['forward'],id='clear-pick');focus(actions['noneTab']['back'],id=INPUT)
   keys=actions['keys'];assert all(x['trusted'] is True for x in keys) and [x['key'] for x in keys if x['key']!='Control']==['ArrowLeft','Delete','z','z'] and any(x['key']=='z' and x['ctrl'] is True for x in keys)
   control(sr[0],True,'R84Valve',3);control(hidden[0],True,'R84Valve',2);control(restored[0],True,'R84Valve',3);control(fr[0],True,'',0)
  else:assert actions=={}
  views.append({'view':view,'actualTarget':want,'retainedHealthy':True,'duplicateIds':[f[1],f[4]],'freshIds':[fresh[1],fresh[4]],'focusOnlyJumpCount':6 if want else 0,'nativeSelectionOnlyOnActivation':want,'zeroMatchSequentialSkip':want,'retainedTombstoneUndoCount':want,'rawFiles':3*len(names)-1+4})
 assert len(d['noJs'])==2
 for l,(v,w,h) in zip(d['noJs'],VIEWS,strict=True):assert (l['view'],l['w'],l['h'],l['groupCount'],l['inputCount'],l['prevCount'],l['nextCount'],l['hidden'],l['skipHidden'])==(v,w,h,int(want),int(want),int(want),int(want),True,True)
 assert len(seen)==sum(x['rawFiles'] for x in views) and {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file() and not p.is_symlink() for p in a.evidence.iterdir())
 return {'classification':'observed_accessible_hierarchy_find' if want else 'observed_missing_hierarchy_find','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(a.raw.read_bytes()),'native':nr,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':len(seen),'noJs':2}
def self_test():
 def denied(fn):
  try:fn()
  except (AssertionError,struct.error,ValueError):return
  raise AssertionError('invalid pure observation admitted')
 for w,h,b in ((2,2,b'\0'*16),(2,2,b'\0'*12),(0,1,b'')):denied(lambda:healthy_pixels(b,w,h))
 for x in (False,0,-1,2**53,.5):denied(lambda:idval(x))
 for b in (b'',b'glTF'+b'\0'*24,struct.pack('<4sII',b'glTF',2,12)):denied(lambda:glb_chunks(b))
 ids=list(range(10,17));rr=[{'id':ids[i],'name':NAMES[i],'depth':DEPTH[i],'visible':True,'selected':i==1} for i in range(7)]
 tree(rr,ids,ids[1]);denied(lambda:tree(rr[::-1],ids,ids[1]));denied(lambda:tree(rr,ids,ids[4]))
 assert len(COMMON_ROWS)==10 and len(DESIRED_ROWS)==14 and len(set(COMMON_ROWS+DESIRED_ROWS))==24
 assert 3*len(COMMON_ROWS)-1+4==33 and 3*24-1+4==75
 print('R84 parser-only: malformed buffers, IDs, GLBs, order/selection and incorrect inventories rejected. No hosted runtime claim.')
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
