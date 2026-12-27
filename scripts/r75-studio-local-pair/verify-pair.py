"""Strict test-only R75 literal paired local glTF admission and genuine browser guard."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual CPU Studio literal local glTF companion admission, atomic invalid pair denial and existing standalone controls'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
LEFT="R75PairRed";RIGHT="R75PairBlue"
IDS=('local-pair-import-scope',)
SCOPE_TEXT='Open one supported local asset, or a .gltf and its single named .bin companion together. Files stay local. URLs, folders and other sidecars are not supported.'
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r75_local_gltf_pair_tests.rs','scripts/r75-studio-local-pair/pair-browser.cjs','scripts/r75-studio-local-pair/verify-pair.py')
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
 assert o['schema']=='tria-r75-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'


BIN='R75Geometry.bin'
POS=[-.375,-.375,0.,.375,-.375,0.,0.,.5,0.]
NOR=[0.,0.,1.]*3
GEOMETRY=struct.pack('<18f3H',*POS,*NOR,0,1,2)
NAMES={'r75-paired.gltf','r75-embedded.gltf','r75-embedded.glb',BIN}
NATIVE_ROWS=('resolved-external','embedded-json','embedded-glb','studio-embedded-json','studio-embedded-glb')
ACCEPT=sorted(['.glb','.gltf','.obj','.ply','.hdr','.exr','.ttf','.otf'])
STATE=('scene','name','nativeName','tree','picked','history','camera','engine','backend','address','selectedTab','skipCount','exportGlb','jsonControl','pngCount','serial','sceneSerial','busy')
def source_docs(ext,bin,emb,glb):
 assert bin==GEOMETRY and len(bin)==78
 x,y=strict(ext),strict(emb)
 assert x['asset']['version']==y['asset']['version']=='2.0'
 assert x['buffers']==[{'byteLength':78,'uri':BIN}]
 assert len(y['buffers'])==1 and y['buffers'][0]['byteLength']==78
 prefix='data:application/octet-stream;base64,';uri=y['buffers'][0]['uri'];assert uri.startswith(prefix) and base64.b64decode(uri[len(prefix):],validate=True)==GEOMETRY
 assert glb[:4]==b'glTF';ver,total,jlen,jkind=struct.unpack_from('<4I',glb,4)
 assert ver==2 and total==len(glb) and jlen%4==0 and jkind==0x4e4f534a
 z=strict(glb[20:20+jlen]);bl,bk=struct.unpack_from('<II',glb,20+jlen);body=glb[28+jlen:]
 assert bl==80 and bk==0x004e4942 and body==GEOMETRY+b'\0\0' and z['buffers']==[{'byteLength':78}]
 for d in (x,y,z):
  assert d['scenes']==[{'nodes':[0,1]}] and d['scene']==0
  assert d['nodes']==[{'name':LEFT,'mesh':0,'translation':[-.625,0,0]},{'name':RIGHT,'mesh':1,'translation':[.625,0,0]}]
  assert d['meshes']==[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1},'indices':2,'material':i}]} for i in (0,1)]
  assert d['bufferViews']==[{'buffer':0,'byteOffset':0,'byteLength':36,'target':34962},{'buffer':0,'byteOffset':36,'byteLength':36,'target':34962},{'buffer':0,'byteOffset':72,'byteLength':6,'target':34963}]
  assert d['accessors']==[{'bufferView':0,'componentType':5126,'count':3,'type':'VEC3','min':[-.375,-.375,0],'max':[.375,.5,0]},{'bufferView':1,'componentType':5126,'count':3,'type':'VEC3'},{'bufferView':2,'componentType':5123,'count':3,'type':'SCALAR'}]
  assert len(d['materials'])==2
  for i,m in enumerate(d['materials']):assert m['extensions']=={'KHR_materials_unlit':{}} and m['pbrMetallicRoughness']['baseColorFactor']==([1,0,0,1] if i==0 else [0,0,1,1])
  assert not any(d.get(k) for k in ('images','animations','skins','textures'))
 for d in (x,y):d['buffers']=[{'byteLength':78}]
 assert x==y==z
def native(a,d):
 r=a.oracle.resolve();raw=(r/'oracle.json').read_bytes();assert H(raw)==a.expected_oracle_sha and pair(raw)==d['oracle'];o=strict(raw)
 no=a.native_origin.read_bytes();assert H(no)==a.expected_native_origin_sha;origin=strict(no)
 assert origin['schema']=='tria-r75-native-local-pair-origin-v1' and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and origin['nativeExit']==0 and origin['oracle']==pair(raw)
 host=origin['host'];assert host['checkout']==d['source']['commit'] and host['tree']==d['source']['tree'] and origin['mode']=='fresh_for_observation'
 assert {k:host[k] for k in ('runId','attempt','job')}=={k:d['source'][k] for k in ('runId','attempt','job')}
 expected=NAMES|{'oracle.json'}|{f'native-{n}.rgba' for n in NATIVE_ROWS}
 assert {p.name for p in r.iterdir()}==expected and origin['files']=={p.name:pair(p.read_bytes()) for p in r.iterdir()}
 fs={k:(r/n).read_bytes() for k,n in {'ext':'r75-paired.gltf','bin':BIN,'emb':'r75-embedded.gltf','glb':'r75-embedded.glb'}.items()}
 assert {k:pair(b) for k,b in fs.items()}==d['fixtures'] and origin['fixtures']=={n:pair((r/n).read_bytes()) for n in NAMES}
 source_docs(fs['ext'],fs['bin'],fs['emb'],fs['glb'])
 assert o['schema']=='tria-r75-native-local-pair-oracle-v1' and o['viewport']==[96,72] and o['dependency']==BIN
 assert [o[k] for k in ('externalBytes','companionBytes','embeddedJsonBytes','embeddedGlbBytes')]==[len(fs[k]) for k in ('ext','bin','emb','glb')]
 assert o['missingResource'] and o['shortCompanionDenied'] and o['directResolverCalls']==[BIN] and o['embeddedResolverCalls']==0 and o['studioBinaryOnlyExportRetained']
 p={}
 for row,n in zip(o['rows'],NATIVE_ROWS,strict=True):
  b=(r/f'native-{n}.rgba').read_bytes();healthy_pixels(b,96,72)
  assert row=={'name':n,'rgbaBytes':len(b),'leftHit':LEFT,'rightHit':RIGHT,'centerMiss':True}
  p[n]=b
 assert p['resolved-external']==p['embedded-json']==p['embedded-glb']
 assert p['studio-embedded-json']==p['studio-embedded-glb']
 return {n:pair(b) for n,b in p.items()},fs
def scope(s,want):
 t=s['target']
 if not want:assert t=={'counts':[0],'describedBy':None,'scope':None,'scopeVisible':False}
 else:
  assert t['counts']==[1] and t['describedBy']==IDS[0] and t['scope']==SCOPE_TEXT
  if s['selectedTab']=='tab-scenes':assert t['scopeVisible']
def exports(s,eligible):
 assert s['exportGlb']=={'count':1,'ariaDisabled':str(not eligible).lower(),'native':eligible}
 assert s['jsonControl']=={'count':1,'ariaLabel':'Download static SceneDocument JSON'} and s['pngCount']==1
def focus(a,id):
 q=a['rect'];w,h=a['viewport'];assert a['id']==id and a['documentHasFocus'] and a['focusVisible']
 assert q['x']>=-1 and q['y']>=-1 and q['x']+q['w']<=w+1 and q['y']+q['h']<=h+1 and q['w']>0 and q['h']>0
def stable(a,b):
 for k in STATE:assert a[k]==b[k],k
 assert not a['busy'] and not a['camera']['playing'] and a['backend']=='CPU · Rust/WASM'
def chooser(c,want,files,id='open'):
 assert c['selected']==files
 assert c['multiple'] is (want if id=='open' else False)
 expected=sorted(ACCEPT+(['.bin'] if want else [])) if id=='open' else (['.ply'] if id=='load-ply' else ['.exr','.hdr'])
 assert c['accept']==expected and c['active']['documentHasFocus']
def error(kind,want,v):
 assert not v['hidden'] and v['text'].startswith('Could not load asset: ')
 t=v['text'].lower()
 if kind=='missing':
  assert BIN.lower() in t
  if want:assert ('choose' in t or 'select' in t) and '.bin' in t
  else:assert v['text']==f'Could not load asset: missing resource "{BIN}"'
 elif kind=='wrong':assert BIN.lower() in t and 'wrong.bin' in t
 elif kind in ('duplicate','extra'):assert 'exactly one .gltf and one .bin' in t
 elif kind in ('path','url'):assert 'plain local .bin filename' in t
 elif kind=='short':assert BIN.lower() in t and any(x in t for x in ('length','short','truncated','buffer'))
 else:raise AssertionError(kind)
def tree(s):
 rows=s['tree'];ids=[n['id'] for n in rows];assert all(type(i) is int and 0<=i<=9007199254740991 for i in ids) and len(ids)==len(set(ids))
 return [{k:v for k,v in n.items() if k!='id'} for n in rows]
def twin_tree(s):
 assert tree(s)==[{'name':n,'depth':0,'visible':True,'selected':False} for n in (LEFT,RIGHT)]
 assert s['scene']==10 and s['nativeName']=='' and s['picked']=='—' and s['history']=={'undo':False,'redo':False}
def document(b):
 d=strict(b);assert d['version']=='1.0.0'
 nodes=[n for n in d['nodes'] if n['name'] in (LEFT,RIGHT)]
 assert [n['name'] for n in nodes]==[LEFT,RIGHT] and len(d['nodes'])==2
 for n in nodes:
  assert n['parent'] is None and n['visible'] and n['translation']==[-.625 if n['name']==LEFT else .625,0,0] and n['rotation']==[0,0,0,1] and n['scale']==[1,1,1]
  m=d['meshes'][n['mesh']];assert m.get('topology','triangles')=='triangles' and m['positions']==POS and m['normals']==NOR and m['indices']==[0,1,2]
  color=d['materials'][n['material']];assert color['unlit'] and color['base_color']==([1,0,0,1] if n['name']==LEFT else [0,0,1,1])
 return d
def file_rows(fs):
 def row(n,b):return {'name':n,'bytes':len(b)}
 e,b,j,g=(fs[k] for k in ('ext','bin','emb','glb'))
 ext=row('r75-paired.gltf',e);bin=row(BIN,b)
 def uri(n):
  # The browser replaces only this independently verified one source string.
  v=e.replace(b'"R75Geometry.bin"',json.dumps(n,separators=(',',':')).encode(),1);return row('r75-paired.gltf',v)
 return {'twin':[row('r75-embedded.glb',g)],'recovery':[row('r75-embedded.glb',g)],'embedded':[row('r75-embedded.gltf',j)],'missing':[ext],
         'pair-forward':[ext,bin],'pair-reverse':[bin,ext],'wrong':[ext,row('wrong.bin',b)],'duplicate':[ext,bin,bin],
         'extra':[ext,bin,row('extra.bin',b)],'path':[uri('../'+BIN),bin],'url':[uri('https://example.invalid/'+BIN),bin],
         'short':[ext,row(BIN,b[:-1])]}
def check_files(a,d,fs):
 want=a.expect=='desired';assert d['targetPassed'] is want and d['scope']==SCOPE and d['schema']=='tria-r75-studio-local-pair-v1' and d['playwright']=='1.62.1'
 assert d['signals']=={'errors':[],'external':[],'http':[]} and [(x['view'],x['w'],x['h']) for x in d['lanes']]==VIEWS and [(x['view'],x['w'],x['h']) for x in d['noJs']]==VIEWS
 names=set();rows=[];files=file_rows(fs)
 def read(n,p):
  assert PurePosixPath(n).as_posix()==n and '/' not in n and n not in names
  b=(a.evidence/n).read_bytes();assert pair(b)==p;names.add(n);return b
 def pix(p,expected,state):
  assert p['file']==expected and p['scene']==state['scene'] and p['serial']==state['serial']
  b=read(p['file'],{k:p[k] for k in ('bytes','sha256')});healthy_pixels(b,p['w'],p['h']);return b
 for l,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert l['want'] is want and l['downloadCount']==0
  cold=l['cold'];assert cold['scene']==0 and cold['active']['tag']=='BODY' and not cold['camera']['playing']
  assert cold['address']['search']=='?scene=gltf-pbr-gallery&keep=opaque%20value' and cold['address']['hash']=='#cpu';scope(cold,want);exports(cold,False);focus(l['first'],'studio-skip-viewport');assert l['viewport']['id']=='viewport' and l['viewport']['documentHasFocus']
  anchor=l['anchor'];assert anchor['nativeName']==LEFT and anchor['history']=={'undo':False,'redo':True} and anchor['selectedTab']=='tab-tree' and anchor['scene']==10
  assert tree(anchor)==[{'name':n,'depth':0,'visible':True,'selected':n==LEFT} for n in (LEFT,RIGHT)]
  drows=l['denied'];assert [x['kind'] for x in drows]==(['missing','wrong','duplicate','extra','path','url','short'] if want else ['missing'])
  for x in drows:
   k=x['kind'];before,after=x['before'],x['after'];stable(anchor,before);stable(before,after);scope(before,want);scope(after,want);exports(before,True);exports(after,True)
   chooser(x['chooser'],want,files[k]);error(k,want,after['notice'])
   assert after['active']['documentHasFocus'] and after['active']['id']!='file'
   if x['chooser']['active']['id']=='open':assert after['active']['id']=='open'
   p=pix(x['beforePixels'],f'{view}-{k}-before.rgba',before);q=pix(x['afterPixels'],f'{view}-{k}-after.rgba',after);assert p==q
   rows.append({'view':view,'kind':k,'actualDenied':True,'exactPriorStateAndCompleteRgba':True,'files':files[k],'rgba':pair(p)})
  prows=l['pairs'];assert [x['kind'] for x in prows]==(['pair-forward','pair-reverse'] if want else [])
  twin=None;tdoc=None
  for x in [l['twin'],*prows,l['embedded'],l['recovery']]:
   k=x['kind'];assert k in ('twin','pair-forward','pair-reverse','embedded','recovery');before,after=x['before'],x['after']
   assert after['serial']>before['serial'] and after['address']==before['address'] and not after['busy'] and not after['camera']['playing']
   twin_tree(after);scope(after,want);exports(after,k in ('twin','recovery'));chooser(x['chooser'],want,files[k])
   assert after['name']==files[k][0]['name'] if k!='pair-reverse' else after['name']=='r75-paired.gltf'
   assert after['active']['documentHasFocus'] and after['active']['id']!='file'
   p=pix(x['pixels'],f'{view}-{k}.rgba',after);q=x['document'];assert q['file']==f'{view}-{k}.json';b=read(q['file'],{z:q[z] for z in ('bytes','sha256')});document(b)
   if twin is None:twin,tdoc=p,b
   else:assert p==twin and b==tdoc
   rows.append({'view':view,'kind':k,'actualLoaded':True,'literalCompleteRgbaAndDocumentTwin':True,'files':files[k],'rgba':pair(p),'document':pair(b)})
  assert [x['id'] for x in l['specialty']]==['load-hdr','load-ply']
  for x in l['specialty']:
   k=x['id'];before,after=x['before'],x['after'];stable(before,after);chooser(x['chooser'],want,[],id=k)
   p=pix(x['beforePixels'],f'{view}-{k}-before.rgba',before);q=pix(x['afterPixels'],f'{view}-{k}-after.rgba',after);assert p==q
   rows.append({'view':view,'kind':k,'specialtySingleFileRetained':True,'exactPriorStateAndCompleteRgba':True,'rgba':pair(p)})
 for v in d['noJs']:
  assert v['skipHidden'] and 'Enable JavaScript and WebAssembly' in v['noscript']
  if want:assert v['count']==1 and v['scope']==SCOPE_TEXT and v['describedBy']==IDS[0]
  else:assert v['count']==0 and v['scope'] is None and v['describedBy'] is None
 assert len(rows)==(28 if want else 12) and len(names)==(56 if want else 24) and names=={p.name for p in a.evidence.iterdir() if p.is_file()}
 return rows
def pure():
 good={'selectedTab':'tab-scenes','target':{'counts':[1],'describedBy':IDS[0],'scope':SCOPE_TEXT,'scopeVisible':True}}
 scope(good,True)
 old={'selectedTab':'tab-scenes','target':{'counts':[0],'describedBy':None,'scope':None,'scopeVisible':False}}
 scope(old,False)
 file={'name':'r75-paired.gltf','bytes':100};bin={'name':BIN,'bytes':78}
 c={'selected':[file,bin],'multiple':True,'accept':sorted(ACCEPT+['.bin']),'active':{'documentHasFocus':True}}
 chooser(c,True,[file,bin])
 rejected=0
 def deny(f):
  nonlocal rejected
  try:f()
  except (AssertionError,KeyError,TypeError):rejected+=1
  else:raise AssertionError('invalid local pair witness admitted')
 for key,value in [('counts',[2]),('describedBy','wrong'),('scope','all files'),('scopeVisible',False)]:
  x=copy.deepcopy(good);x['target'][key]=value;deny(lambda:scope(x,True))
 for key,value in [('multiple',False),('accept',ACCEPT),('selected',[bin,file]),('selected',[file])]:
  x=copy.deepcopy(c);x[key]=value;deny(lambda:chooser(x,True,[file,bin]))
 for kind,text in [('missing','Could not load asset: retry'),('path','Could not load asset: unknown'),('extra','Could not load asset: opened all')]:
  deny(lambda:error(kind,True,{'hidden':False,'text':text}))
 for b,w,h in ((bytes(8),2,1),(bytes(7),2,1)):deny(lambda:healthy_pixels(b,w,h))
 assert rejected==13
 print('Pure R75 local pair controls: 4 incorrect discovery, 4 chooser, 3 invalid denial and 2 unhealthy frame witnesses rejected; no runtime claim.')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
 for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence'):p.add_argument('--'+n,type=Path)
 for n in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+n)
 a=p.parse_args()
 if a.self_test:pure();return
 assert a.expect and all(getattr(a,n) for n in ('raw','runner_exit','test_source','build_source','pages','binding','origin','expected_host','oracle','native_origin','evidence','expected_origin_sha','expected_oracle_sha','expected_native_origin_sha'))
 raw=a.raw.read_bytes();d=strict(raw);assert a.runner_exit.read_bytes()==(b'0\n' if a.expect=='desired' else b'1\n')
 built=provenance(a,d);n,fs=native(a,d);rows=check_files(a,d,fs);want=a.expect=='desired'
 print(json.dumps({'scope':SCOPE,'classification':'observed_literal_local_gltf_pair' if want else 'confirmed_single_file_gltf_companion_gap','allExact':True,'raw':pair(raw),'source':d['source'],'studio':built,'nativeOracle':d['oracle'],'nativeOrigin':pair(a.native_origin.read_bytes()),'nativeRows':n,'actualPairedLoads':4 if want else 0,'actualAtomicDenials':14 if want else 2,'standaloneLoads':6,'retainedSpecializedSingleFile':4,'completeRgba':46 if want else 18,'sceneDocuments':10 if want else 6,'noJsControls':2,'actualRows':rows},indent=2))
if __name__=='__main__':main()
