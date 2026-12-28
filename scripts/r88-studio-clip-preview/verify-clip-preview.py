"""Strict R88 test-only source-bound local clip preview policy and retained default controls."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite,isclose,sin,cos,tan,radians,hypot,sqrt
import argparse,base64,copy,gzip,io,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual CPU Studio explicit local clip preview policies, unchanged default PingPong and scene clock; no new mixer, autoplay stop, authored-animation export or GPU parity claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r88_clip_preview_tests.rs','scripts/r88-studio-clip-preview/clip-preview-browser.cjs','scripts/r88-studio-clip-preview/verify-clip-preview.py')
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
 sys.path.insert(0,str(B/'scripts'));from artifact_inputs import input_snapshot
 names=set(G(B,'ls-files','-z').decode().rstrip('\0').split('\0'));assert input_snapshot(B,names,'studio')==b['inputs']
 for n,h in files.items():assert H(G(B,'show','HEAD:'+n))==H((B/n).read_bytes())==h,n
 assert b['outputs']=={'dist/Tria-Studio.html':H(studio)}
 m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",studio);assert m
 with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True))) as f:wasm=f.read(64*1024*1024+1)
 assert len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0' and H(wasm)==b['embedded_wasm_sha256']
 built={**pair(studio),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(files),'inputSha256':b['inputs']['sha256']};assert built==s['built']
 ob=a.origin.read_bytes();assert H(ob)==a.expected_origin_sha and pair(ob)==s['origin'];o=strict(ob)
 assert o['schema']=='tria-r88-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
WIRE_PINS={'none': {'bytes': 1788, 'sha256': '64f007dadef82b1654851f1a0e7a73451316a8fe549e1e45385d3ec867e4e8a8'}, 'one': {'bytes': 1952, 'sha256': 'bf852f0dd5103845fc37660aa81bc53b37bd5d1a7ca40a2c29153c35b6eed585'}, 'multi': {'bytes': 2100, 'sha256': 'dabcf5007b46ec1a35ea133b78dda470ccad0d49c99e32ac97fa2b9a19c9601e'}}

CLIPS=[{'index':0,'name':'Short 1s','duration':1},{'index':1,'name':'Long 2s','duration':2}]
MOVING='R88AnimatedTriangle';ANCHOR='R88StaticTriangle'
WIRES={'none':'r88-no-clips.glb','one':'r88-one-clip.glb','multi':'r88-two-clips.glb'}
MODES=['ping-pong','repeat','hold'];BUTTONS=['clip-preview-'+m for m in MODES]
NATIVE_ROWS=[
 ('short-zero',2,0,0,-.375,'ping-pong',False),('short-turn',2,0,1,.125,'ping-pong',False),('short-return',2,0,2,-.375,'ping-pong',False),
 ('long-zero',2,1,0,-.375,'ping-pong',False),('long-loop-sampled',2,1,.5,-.125,'ping-pong',False),('long-turn',2,1,2,.625,'ping-pong',False),
 ('long-mid',2,1,2.5,.375,'ping-pong',False),('long-return',2,1,4,-.375,'ping-pong',False),
 ('ref-repeat-mid',2,1,2.5,-.125,'repeat',True),('ref-hold-mid',2,1,2.5,.625,'hold',True),('ref-hold-end',2,1,4,.625,'hold',True),
 ('ref-repeat-turn',2,1,2,-.375,'repeat',True),('ref-short-hold',2,0,2.5,.125,'hold',True),('short-mid',2,0,2.5,-.125,'ping-pong',False),
 ('static',0,0,0,-.375,'ping-pong',False),('single',1,0,0,-.375,'ping-pong',False)]
COMMON=['builtin','builtin-animated','initial','long-zero','long-mid','long-return','short-late','single','none','fresh']
DESIRED=['builtin-deny','builtin-animated-deny','repeat-mid','hold-mid','wrong-clip','out-of-range','wrong-expected','no-op','invalid-mode','invalid-expected','negative-clip','fractional-clip','oversize-clip','nan-clip','infinite-clip','short-hold','stale-clip','long-hold-return','back-ping-mid','hold-end','repeat-end','back-ping-end','short-hold-late','none-deny']
DENIALS=[
 ('builtin-deny',0,'ping-pong','repeat','semantic','builtin'),('builtin-animated-deny',0,'ping-pong','repeat','semantic','builtin-animated'),
 ('wrong-clip',0,'hold','repeat','semantic','hold-mid'),('out-of-range',2,'hold','repeat','semantic','hold-mid'),('wrong-expected',1,'ping-pong','repeat','semantic','hold-mid'),
 ('no-op',1,'hold','hold','semantic','hold-mid'),('invalid-mode',1,'hold','unsupported','semantic','hold-mid'),('invalid-expected',1,'unsupported','repeat','semantic','hold-mid'),
 ('negative-clip',1,'hold','repeat','negative','hold-mid'),('fractional-clip',1,'hold','repeat','fractional','hold-mid'),('oversize-clip',1,'hold','repeat','oversize','hold-mid'),
 ('nan-clip',1,'hold','repeat','nan','hold-mid'),('infinite-clip',1,'hold','repeat','infinite','hold-mid'),('stale-clip',1,'hold','repeat','semantic','short-hold'),
 ('none-deny',0,'ping-pong','hold','semantic','none')]
ACTS=[('repeat-mid','repeat','ping-pong'),('hold-mid','hold','repeat'),('back-ping-mid','ping-pong','hold'),('hold-end','hold','ping-pong'),('repeat-end','repeat','hold'),('back-ping-end','ping-pong','repeat'),('short-hold-late','hold','ping-pong')]
POS=[(-.375,-.375,0.),(.375,-.375,0.),(0.,.5,0.)]
BIN=struct.pack('<18f3H2x16f',*(v for p in POS for v in p),*([0,0,1]*3),0,1,2,0,1,0,2,-.375,0,0,.125,0,0,-.375,0,0,.625,0,0)
def exact(a,b):assert json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':'))
def glb_chunks(b):
 assert len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b))
 n,t=struct.unpack_from('<I4s',b,12);assert t==b'JSON' and n%4==0 and 20+n+8<=len(b)
 d=strict(b[20:20+n]);z,t=struct.unpack_from('<I4s',b,20+n);assert t==b'BIN\0' and z%4==0 and 28+n+z==len(b)
 assert d['asset']['version']=='2.0';return d,b[28+n:]
def authored_wire(b,kind):
 d,raw=glb_chunks(b);assert raw==BIN and d['buffers']==[{'byteLength':144}] and d['scene']==0 and d['scenes']==[{'nodes':[0,1]}]
 assert d['asset']['generator']=='Tria R88 authored clip preview' and d['extensionsUsed']==['KHR_materials_unlit']
 assert d['nodes']==[{'name':MOVING,'mesh':0,'translation':[-.375,0,0]},{'name':ANCHOR,'mesh':1,'translation':[0,-.75,0]}]
 assert d['meshes']==[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1},'indices':2,'material':i}]} for i in (0,1)]
 for i,m in enumerate(d['materials']):assert m['extensions']=={'KHR_materials_unlit':{}} and m['pbrMetallicRoughness']['baseColorFactor']==([1,0,0,1] if i==0 else [0,0,1,1])
 assert [(x['byteOffset'],x['byteLength']) for x in d['bufferViews']]==[(0,36),(36,36),(72,6),(80,8),(88,8),(96,24),(120,24)]
 assert [(a['bufferView'],a['componentType'],a['count'],a['type'])for a in d['accessors']]==[(0,5126,3,'VEC3'),(1,5126,3,'VEC3'),(2,5123,3,'SCALAR'),(3,5126,2,'SCALAR'),(4,5126,2,'SCALAR'),(5,5126,2,'VEC3'),(6,5126,2,'VEC3')]
 assert d['accessors'][3]['min']==[0] and d['accessors'][3]['max']==[1] and d['accessors'][4]['min']==[0] and d['accessors'][4]['max']==[2]
 clips=[{'name':x['name'],'samplers':[{'input':3+i,'output':5+i,'interpolation':'LINEAR'}],'channels':[{'sampler':0,'target':{'node':0,'path':'translation'}}]}for i,x in enumerate(CLIPS)]
 assert d.get('animations',[])=={'none':[],'one':clips[:1],'multi':clips}[kind] and not any(d.get(k)for k in ('skins','images','textures'))
 return d
def static_export(b):
 d,raw=glb_chunks(b);ns=d['nodes'];assert [x['name'] for x in ns]==[MOVING,ANCHOR,'sun']
 assert d['scenes'][d.get('scene',0)]['nodes']==[0,1,2] and not any(d.get(k)for k in ('animations','skins','images'))
 def stream(i,dim,types,count):
  a=d['accessors'][i];v=d['bufferViews'][a['bufferView']];fmt={5126:'f',5123:'H',5125:'I',5121:'B'}[a['componentType']]
  assert a['componentType'] in types and a['type']=={1:'SCALAR',3:'VEC3'}[dim] and a['count']==count and not a.get('normalized') and not a.get('sparse')
  size=struct.calcsize('<'+fmt*dim);off=v.get('byteOffset',0)+a.get('byteOffset',0);stride=v.get('byteStride',size)
  assert v['buffer']==0 and stride>=size and off>=v.get('byteOffset',0) and off+(count-1)*stride+size<=min(len(raw),v.get('byteOffset',0)+v['byteLength'])
  return [struct.unpack_from('<'+fmt*dim,raw,off+j*stride)for j in range(count)]
 for i,node in enumerate(ns[:2]):
  assert node.get('translation',[0,0,0])==([-.375,0,0]if i==0 else [0,-.75,0]) and not node.get('children') and node.get('rotation',[0,0,0,1])==[0,0,0,1] and node.get('scale',[1,1,1])==[1,1,1]
  pr=d['meshes'][node['mesh']]['primitives'];assert len(pr)==1;pr=pr[0];assert pr.get('mode',4)==4 and not pr.get('targets')
  assert stream(pr['attributes']['POSITION'],3,{5126},3)==POS
  assert stream(pr['attributes']['NORMAL'],3,{5126},3)==[(0.,0.,1.)]*3 and stream(pr['indices'],1,{5121,5123,5125},3)==[(0,),(1,),(2,)]
  m=d['materials'][pr['material']];assert m['extensions']=={'KHR_materials_unlit':{}} and m['pbrMetallicRoughness']['baseColorFactor']==([1,0,0,1]if i==0 else [0,0,1,1])
 sun=ns[-1];assert sun['extensions']['KHR_lights_punctual']['light']==0 and 'mesh' not in sun and not sun.get('children')
 assert len(d['extensions']['KHR_lights_punctual']['lights'])==1 and d['extensions']['KHR_lights_punctual']['lights'][0]['type']=='directional'
 assert len(sun['rotation'])==4 and all(isfinite(v)for v in sun['rotation'])and abs(sum(v*v for v in sun['rotation'])-1)<1e-5
def pixels(b,w,h):
 assert type(w)is int and type(h)is int and 0<w<=8192 and 0<h<=8192 and len(b)==w*h*4
 assert any(b[i:i+4]!=b[:4]for i in range(0,len(b),4))
def doc_shape(d,clock,x):
 assert d['version']=='1.0.0' and d['time']==clock and len(d['nodes'])==2
 assert [n['name']for n in d['nodes']]==[MOVING,ANCHOR]
 for i,n in enumerate(d['nodes']):
  assert n['parent'] is None and n['visible'] is True and n['translation']==([x,0,0]if i==0 else [0,-.75,0])
  assert n['rotation']==[0,0,0,1]and n['scale']==[1,1,1]and n['material'] is not None and (n.get('mesh')is not None or n.get('primitive')is not None)
def pose_only(a,b):
 x=copy.deepcopy(b);x['nodes'][0]['translation']=a['nodes'][0]['translation'];exact(x,a)
def native(a,d):
 r=a.oracle.resolve();raw=(r/'oracle.json').read_bytes();assert pair(raw)==d['oracle']and H(raw)==a.expected_oracle_sha
 o=strict(raw);ob=a.native_origin.read_bytes();orig=strict(ob)
 assert H(ob)==a.expected_native_origin_sha and orig['schema']=='tria-r88-native-clip-preview-origin-v1' and orig['mode']=='fresh_for_observation' and orig['source']=={k:d['source'][k]for k in ('commit','tree')} and orig['nativeExit']==0 and orig['oracle']==pair(raw)
 assert orig['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k]for k in ('runId','attempt','job')}}
 expected=set(WIRES.values())|{'oracle.json','native-static.glb'}|{f'native-{n}.{s}'for n,*_ in NATIVE_ROWS for s in ('rgba','json')}
 assert len(expected)==37 and expected=={p.name for p in r.iterdir()}and all(p.is_file()and not p.is_symlink()for p in r.iterdir())
 data={n:(r/n).read_bytes()for n in expected};assert orig['files']=={n:pair(b)for n,b in data.items()}
 fixture={k:data[n]for k,n in WIRES.items()};assert d['fixtures']=={k:pair(b)for k,b in fixture.items()}
 assert d['fixtures']==WIRE_PINS
 j={k:authored_wire(b,k)for k,b in fixture.items()}
 for v in j.values():v.pop('animations',None)
 assert j['none']==j['one']==j['multi'];static_export(data['native-static.glb'])
 rows=[dict(name=n,asset=z,clip=i,clock=t,movingX=x,policy=p,manualNativeReference=m,rgbaBytes=128*96*4)for n,z,i,t,x,p,m in NATIVE_ROWS]
 assert o==dict(schema='tria-r88-native-clip-preview-v1',viewport=[128,96],rows=rows,nativeReferenceOnly=True,defaultPingPongUnchanged=True,manualMotionSameClockAndCamera=True,samePosePixelReference=True,exactUnrelatedDocumentAndBindings=True,animatedStaticExportDenied=True,zeroClipStaticExport=True,singleClipRetained=True)
 imgs={};docs={}
 for n,z,i,t,x,p,m in NATIVE_ROWS:
  imgs[n]=data[f'native-{n}.rgba'];pixels(imgs[n],128,96);docs[n]=strict(data[f'native-{n}.json']);doc_shape(docs[n],t,x)
 for x,y in [('ref-repeat-mid','long-loop-sampled'),('ref-hold-mid','long-turn'),('ref-hold-end','long-turn'),('ref-repeat-turn','long-zero'),('ref-short-hold','short-turn')]:assert imgs[x]==imgs[y],(x,y)
 for x,y in [('long-mid','ref-repeat-mid'),('long-mid','ref-hold-mid'),('ref-repeat-mid','ref-hold-mid'),('long-return','ref-hold-end')]:assert imgs[x]!=imgs[y]
 for x,y in [('long-mid','ref-repeat-mid'),('long-mid','ref-hold-mid'),('long-return','ref-hold-end'),('short-mid','ref-short-hold')]:pose_only(docs[x],docs[y])
 return fixture,dict(files=37,completeCpuRgba=16,completeNativeSceneJson=16,nativeReferenceOnly=True,manualMotionSameClockAndCamera=True,samePosePixelReferences=True,defaultPingPongUnchanged=True,exactUnrelatedDocumentAndBindings=True,animatedStaticExportDenied=True,zeroClipStaticExport=True)
def good_focus(a,id,min_size=1):
 q=a['rect'];w,h=a['viewport'];assert a['id']==id and a['focusVisible']and a['documentHasFocus']and q['w']>=min_size and q['h']>=min_size and q['x']>=-1 and q['y']>=-1 and q['x']+q['w']<=w+1 and q['y']+q['h']<=h+1
def stable(a,b):
 for k in ('scene','sceneName','nativeClips','clipRowHidden','options','yaw','pitch','zoom','playing','busy','dirty','nativeName','tree','history','address','backend','engine','nativeStaticExport','ariaStaticExport','selectedTab'):exact(a[k],b[k])
def status(s,want,expected=None):
 c=s['controls'];assert s['nativeRead']is want and s['nativeSet']is want and c['group']is want
 if not want:assert s['preview'] is None and c['visible'] is False and c['buttons']==[];return
 exact(s['preview'],expected);assert c['hidden']==(expected is None)and c['visible'] is bool(expected and s['selectedTab']=='tab-inspector')and c['role']=='group'and c['label']=='Animation preview policy'and len(c['buttons'])==3
 for i,b in enumerate(c['buttons']):
  assert (b['id'],b['tag'],b['type'])==(BUTTONS[i],'BUTTON','button')and b['pressed']==str(bool(expected and expected['mode']==MODES[i])).lower()
  if expected:
   assert not b['disabled']and b['ariaDisabled']!='true'and b['tabIndex']==0
   if c['visible']:assert min(b['rect']['w'],b['rect']['h'])>=44
def local(s,clips,i,t,x,want,p='ping-pong',rail=None):
 assert s['scene']==10 and s['nativeClips']==clips and s['clipRowHidden']==(not clips)and s['clipValue']==(str(i)if clips else '')
 assert s['options']==[{'value':str(c['index']),'text':f'{c["name"]} ({c["duration"]:.2f}s)'}for c in clips]
 maximum=clips[i]['duration']*2 if clips else 10
 if rail is None:rail=t
 assert s['rail']=={'min':0,'max':maximum,'step':.02,'value':rail,'type':'range','ariaLabel':'Animation timeline'}
 assert s['t']==t and s['timeText']==f'{t:.2f}s' and s['playing'] is False and s['playLabel']=='Play'and not s['busy']and not s['dirty']
 assert s['node']==[x,0,0]and s['anchor']==[0,-.75,0]and s['nativeName']==''and s['history']=={'undo':False,'redo':False}
 assert s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu'and s['selectedTab']=='tab-inspector'
 assert s['nativeStaticExport']is(not clips)and s['ariaStaticExport']==str(bool(clips)).lower()
 assert [(n['name'],n['depth'],n['selected'],n['visible'])for n in s['tree']]==[(MOVING,0,False,True),(ANCHOR,0,False,True)]
 ids=[n['id']for n in s['tree']];assert len(set(ids))==2 and ids==sorted(ids)and all(type(x)is int and 0<=x<2**53 for x in ids)
 status(s,want,{'clipIndex':i,'mode':p}if want and clips else None)
def check(a,d,fixture):
 want=a.expect=='desired';assert d['targetPassed']is want and d['scope']==SCOPE and d['schema']=='tria-r88-studio-clip-preview-v1'and d['playwright']=='1.62.1'
 assert d['signals']=={'errors':[],'external':[],'http':[]}and [(x['view'],x['w'],x['h'])for x in d['lanes']]==VIEWS and [(x['view'],x['w'],x['h'])for x in d['noJs']]==VIEWS
 seen=set();views=[]
 def read(row,n,k):
  q=row[k];assert q['file']==n and n not in seen;seen.add(n);p=a.evidence/n
  assert p.is_file()and not p.is_symlink()and p.resolve()==p
  b=p.read_bytes();assert pair(b)=={k:q[k]for k in ('bytes','sha256')};return b
 for l,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert l['want']is want and l['downloads']==0
  good_focus(l['first'],'studio-skip-viewport')
  assert l['loaded']==l['reloaded']==[{'name':WIRES['multi'],'bytes':len(fixture['multi'])}] and l['singleFiles']==[{'name':WIRES['one'],'bytes':len(fixture['one'])}]and l['noneFiles']==[{'name':WIRES['none'],'bytes':len(fixture['none'])}]
  captures=l['captures'];assert set(captures)==set(COMMON+(DESIRED if want else []))
  states={n:q['state']for n,q in captures.items()};imgs={};docs={};raw={}
  for n,q in captures.items():
   s=states[n];b=read(q,view+'-'+n+'.rgba','pixels');doc=read(q,view+'-'+n+'.json','document');p=q['pixels']
   pixels(b,p['w'],p['h']);assert p['serial']==s['serial']and p['scene']==s['scene'] and type(s['serial'])is int and s['serial']>0
   assert s['playing']is False and not s['busy']and not s['dirty']and s['backend']=='CPU · Rust/WASM'and s['engine']=='cpu'
   docs[n]=strict(doc);imgs[n]=b
   if s['scene']==10:doc_shape(docs[n],s['t'],s['node'][0])
   else:assert docs[n]['version']=='1.0.0'and s['node']is None and s['anchor']is None
   glb=None
   if n in ('none','none-deny'):
    glb=read(q,view+'-'+n+'.glb','asset');static_export(glb)
   else:assert q['asset'] is None
   assert isinstance(q['omissions'],list)
   raw[n]=(b,doc,glb,q['omissions'])
  for n,scene in [('builtin',0),('builtin-animated',4)]:
   s=states[n];assert s['scene']==scene and s['t']==0 and s['history']=={'undo':False,'redo':False}and not s['nativeStaticExport'];status(s,want)
  assert states['builtin']['rail']['max']==10 and len(states['builtin-animated']['nativeClips'])>0
  specs=[
   ('initial',CLIPS,0,0,-.375,'ping-pong',0),('long-zero',CLIPS,1,0,-.375,'ping-pong',0),('long-mid',CLIPS,1,2.5,.375,'ping-pong',2.5),
   ('long-return',CLIPS,1,4,-.375,'ping-pong',4),('short-late',CLIPS,0,4,-.375,'ping-pong',0),('single',CLIPS[:1],0,0,-.375,'ping-pong',0),
   ('none',[],0,0,-.375,'ping-pong',0),('fresh',CLIPS,0,0,-.375,'ping-pong',0)]
  if want:specs += [
   ('repeat-mid',CLIPS,1,2.5,-.125,'repeat',2.5),('hold-mid',CLIPS,1,2.5,.625,'hold',2.5),
   ('short-hold',CLIPS,0,2.5,.125,'hold',.5),('long-hold-return',CLIPS,1,2.5,.625,'hold',2.5),('back-ping-mid',CLIPS,1,2.5,.375,'ping-pong',2.5),
   ('hold-end',CLIPS,1,4,.625,'hold',4),('repeat-end',CLIPS,1,4,-.375,'repeat',4),('back-ping-end',CLIPS,1,4,-.375,'ping-pong',4),
   ('short-hold-late',CLIPS,0,4,.125,'hold',0)]
  for n,clips,i,t,x,m,v in specs:local(states[n],clips,i,t,x,want,m,v)
  nav=l['noneNavigation'];assert set(nav)=={'before','from','to','keys','after'}
  base=states['none-deny' if want else 'none']
  assert nav['keys']==[{'key':'Tab','id':'tab-inspector','shift':False,'trusted':True}]
  for k,id,tag in [('from','tab-inspector','BUTTON'),('to','speed','INPUT')]:
   f=nav[k];assert f['id']==id and f['tag']==tag and f['focusVisible']is True and f['documentHasFocus']is True and min(f['rect']['w'],f['rect']['h'])>0
  assert nav['after']['active']['id']=='speed'and nav['after']['active']['focusVisible']is True
  for a0,b0 in [(base,nav['before']),(nav['before'],nav['after'])]:
   stable(a0,b0)
   for k in ('serial','t','timeText','rail','clipValue','preview','nativeRead','nativeSet','node','anchor','playLabel'):exact(a0[k],b0[k])
   status(b0,want)
   assert b0['nativeClips']==[]and b0['clipRowHidden']is True and b0['selectedTab']=='tab-inspector'
  for n in ('initial','long-zero','short-late'):good_focus(states[n]['active'],'clip')
  for n in ('long-mid','long-return'):good_focus(states[n]['active'],'scrub')
  for n in ('initial','long-zero','long-mid','long-return','short-late'):
   stable(states['initial'],states[n])
   assert states[n]['address']==states['initial']['address']
  # Clip replacement uses original scene-wide clock and fresh native IDs.
  ids=lambda n:[x['id']for x in states[n]['tree']]
  for n in ('single','none','fresh'):
   assert min(ids(n))>max(ids('initial'))
  assert min(ids('none'))>max(ids('single')) and min(ids('fresh'))>max(ids('none'))
  assert raw['initial'][0]==raw['long-zero'][0]
  assert raw['long-mid'][0]!=raw['long-return'][0]
  if want:
   assert len(l['activations'])==len(ACTS)==7
   for ac,(name,nx,ex)in zip(l['activations'],ACTS,strict=True):
    assert (ac['name'],ac['next'],ac['beforeMode'])==(name,nx,ex)
    assert ac['event']['id']=='clip-preview-'+nx and ac['event']['trusted'] is True and (ac['event']['detail']==0)==(view=='desktop')
    assert ac['activation']==('keyboard'if view=='desktop'else'touch')
    if view=='desktop':
     good_focus(ac['focus'],'clip-preview-'+nx,44)
     assert ac['pointerEvents']==[]
    else:
     rr=ac['rect'];vw,vh=ac['viewport']['width'],ac['viewport']['height']
     assert min(rr['width'],rr['height'])>=44 and 0<=rr['x']+rr['width']/2<=vw and 0<=rr['y']+rr['height']/2<=vh
     ps=ac['pointerEvents'];assert [e['type']for e in ps]==['pointerdown','pointerup'] and all(e['id']=='clip-preview-'+nx and e['trusted']is True and e['pointerType']=='touch'for e in ps) and ps[0]['pointerId']==ps[1]['pointerId']
   for x,y in [('long-mid','repeat-mid'),('long-mid','hold-mid'),('repeat-mid','hold-mid'),('long-return','hold-end'),('short-late','short-hold-late')]:
    pose_only(docs[x],docs[y]);stable(states[x],states[y]);assert states[x]['t']==states[y]['t']and raw[x][0]!=raw[y][0] and raw[x][3]==raw[y][3]
   for x,y in [('long-mid','back-ping-mid'),('hold-mid','long-hold-return'),('long-return','repeat-end'),('long-return','back-ping-end')]:assert raw[x]==raw[y]
   for x,y in [('long-mid','repeat-mid'),('repeat-mid','hold-mid'),('long-hold-return','back-ping-mid'),('long-return','hold-end'),('hold-end','repeat-end'),('repeat-end','back-ping-end'),('short-late','short-hold-late')]:
    assert states[x]['serial']<states[y]['serial']
   ds=l['denials'];assert len(ds)==len(DENIALS)==15
   for v,(n,clip,ex,nx,kind,base)in zip(ds,DENIALS,strict=True):
    assert (v['label'],v['clip'],v['expected'],v['next'],v['kind'],v['base'])==(n,clip,ex,nx,kind,view+'-'+base+'.rgba')
    if kind=='semantic':assert v['result']=={'returned':False,'error':None}
    else:assert v['result']['returned']is None and re.search(r'non-negative safe integer',v['result']['error'],re.I)
    stable(states[n],states[base]);assert raw[n]==raw[base]
    if states[base]['preview']is None:status(states[n],True)
    for k in ('serial','t','timeText','rail','clipValue','preview','nativeRead','nativeSet','node','anchor','playLabel'):exact(states[n][k],states[base][k])
  else:assert l['denials']==[]and l['activations']==[]
  views.append({'view':view,'actualTarget':want,'completeRows':34 if want else 10,'rawFiles':70 if want else 21,'actualTypedDenials':15 if want else 0,'actualTrustedPolicyChanges':7 if want else 0,'defaultPingPongRetained':True,'sameClockAllThreeModes':want,'clipSwitchAndFreshReset':want,'staticAndSingleRetained':True,'animatedStaticExportDenied':True,'inactivePreviewHidden':True,'noClipInspectorTabToSpeedActual':True,'noClipNavigationNoRender':True})
 assert len(seen)==(140 if want else 42)and seen=={p.name for p in a.evidence.iterdir()}and all(p.is_file()and not p.is_symlink()for p in a.evidence.iterdir())
 for n,(view,w,h) in zip(d['noJs'],VIEWS,strict=True):
  assert n['previewCount']==int(want)and n['previewHidden']and n['skipHidden']and n['clipRowHidden']and n['railMax']==10 and 'Enable JavaScript and WebAssembly'in n['noscript']
 return views
def self_test():
 for b in (b'',b'glTF'+b'\0'*16):
  try:glb_chunks(b)
  except (AssertionError,struct.error):pass
  else:raise AssertionError('malformed GLB accepted')
 try:pixels(bytes(4),1,1)
 except AssertionError:pass
 else:raise AssertionError('uniform CPU buffer accepted')
 assert len(NATIVE_ROWS)==16 and len(COMMON)==10 and len(DESIRED)==24 and len(DENIALS)==15 and len(ACTS)==7 and len(set(COMMON+DESIRED))==34 and len(BIN)==144
 print('R88 parser-only: malformed GLBs and uniform CPU buffer rejected; exact native/browser/policy/typed denial inventories; no actual runtime claim.')
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=['old','desired'])
 for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence'):p.add_argument('--'+n,type=Path)
 for n in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+n)
 a=p.parse_args()
 if a.self_test:self_test();return
 assert a.expect and all(getattr(a,n.replace('-','_'))for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence','expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'))
 raw=a.raw.read_bytes();d=strict(raw);assert a.runner_exit.read_text().strip()==('0'if a.expect=='desired'else'1')
 built=provenance(a,d);fixtures,native_r=native(a,d);views=check(a,d,fixtures)
 print(json.dumps({'classification':'observed_local_clip_preview_policies'if a.expect=='desired'else'observed_default_ping_pong_without_local_preview_policy','allExact':True,'scope':SCOPE,'source':d['source'],'studio':built,'raw':pair(raw),'native':native_r,'views':views,'actualTargetLanes':2,'browserEvidenceFiles':sum(v['rawFiles']for v in views),'noJs':2},sort_keys=True,indent=2))
if __name__=='__main__':main()
