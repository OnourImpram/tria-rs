"""Strict test-only R76 selected clip timeline with independent native actual oracle."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual CPU Studio selected animation clip timeline cycle and retained native controls'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r76_clip_timeline_tests.rs','scripts/r76-studio-clip-timeline/clip-timeline-browser.cjs','scripts/r76-studio-clip-timeline/verify-clip-timeline.py')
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
 assert o['schema']=='tria-r76-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'


CLIPS=[{'index':0,'name':'Short 1s','duration':1},{'index':1,'name':'Long 3s','duration':3}]
MOVING='R76AnimatedTriangle';ANCHOR='R76StaticTriangle'
NAMES={'none':'r76-no-clips.glb','one':'r76-one-clip.glb','multi':'r76-two-clips.glb'}
ROWS=[('short-zero',0,0,-.375),('short-turn',0,1,.125),('short-return',0,2,-.375),('long-zero',1,0,-.375),('long-old-reachable',1,2,.125),('long-turn',1,3,.375),('long-reverse',1,4,.125),('long-return',1,6,-.375),('short-again',0,1,.125)]
BIN=struct.pack('<18f3H2x16f',-.375,-.375,0,.375,-.375,0,0,.5,0,*([0,0,1]*3),0,1,2,0,1,0,3,-.375,0,0,.125,0,0,-.375,0,0,.375,0,0)
def glb(b,kind):
 assert b[:4]==b'glTF';v,length,jlen,jt=struct.unpack_from('<4I',b,4);assert (v,length,jt)==(2,len(b),0x4e4f534a) and jlen%4==0
 d=strict(b[20:20+jlen]);bl,bt=struct.unpack_from('<II',b,20+jlen);assert (bl,bt)==(144,0x004e4942) and b[28+jlen:]==BIN
 assert d['asset']['version']=='2.0' and d['buffers']==[{'byteLength':144}] and d['scenes']==[{'nodes':[0,1]}] and d['scene']==0
 assert d['nodes']==[{'name':MOVING,'mesh':0,'translation':[-.375,0,0]},{'name':ANCHOR,'mesh':1,'translation':[0,-.75,0]}]
 assert d['meshes']==[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1},'indices':2,'material':i}]} for i in (0,1)]
 for i,m in enumerate(d['materials']):assert m['extensions']=={'KHR_materials_unlit':{}} and m['pbrMetallicRoughness']['baseColorFactor']==([1,0,0,1] if i==0 else [0,0,1,1])
 assert [(x['byteOffset'],x['byteLength']) for x in d['bufferViews']]==[(0,36),(36,36),(72,6),(80,8),(88,8),(96,24),(120,24)]
 assert [(a['bufferView'],a['componentType'],a['count'],a['type']) for a in d['accessors']]==[(0,5126,3,'VEC3'),(1,5126,3,'VEC3'),(2,5123,3,'SCALAR'),(3,5126,2,'SCALAR'),(4,5126,2,'SCALAR'),(5,5126,2,'VEC3'),(6,5126,2,'VEC3')]
 assert d['accessors'][3]['min']==[0] and d['accessors'][3]['max']==[1] and d['accessors'][4]['min']==[0] and d['accessors'][4]['max']==[3]
 clips=[{'name':x['name'],'samplers':[{'input':3+i,'output':5+i,'interpolation':'LINEAR'}],'channels':[{'sampler':0,'target':{'node':0,'path':'translation'}}]} for i,x in enumerate(CLIPS)]
 assert d.get('animations',[])==({'none':[],'one':clips[:1],'multi':clips}[kind]) and not any(d.get(k) for k in ('skins','images','textures'))
 return d
def native(a,d):
 r=a.oracle.resolve();o=(r/'oracle.json').read_bytes();assert H(o)==a.expected_oracle_sha and pair(o)==d['oracle'];v=strict(o)
 orig=a.native_origin.read_bytes();assert H(orig)==a.expected_native_origin_sha;n=strict(orig)
 assert n['schema']=='tria-r76-native-clip-timeline-origin-v1' and n['mode']=='fresh_for_observation' and n['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and n['nativeExit']==0 and n['oracle']==pair(o)
 assert n['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 expected=set(NAMES.values())|{'oracle.json','native-none.rgba','native-one.rgba'}|{f'native-{name}.rgba' for name,_,_,_ in ROWS}
 assert expected=={p.name for p in r.iterdir()} and n['files']=={p.name:pair(p.read_bytes()) for p in r.iterdir()}
 fixtures={k:(r/name).read_bytes() for k,name in NAMES.items()};assert d['fixtures']=={k:pair(b) for k,b in fixtures.items()}
 docs={k:glb(b,k) for k,b in fixtures.items()}
 for k in ('none','one','multi'):docs[k].pop('animations',None)
 assert docs['none']==docs['one']==docs['multi']
 assert n['fixtures']=={NAMES[k]:pair(b) for k,b in fixtures.items()}
 assert v['schema']=='tria-r76-native-clip-timeline-v1' and v['viewport']==[96,72] and v['clips']==CLIPS and v['zeroClipStaticExport'] and v['animatedStaticExportDenied'] and v['singleClipRetained']
 images={}
 for row,(name,clip,t,x) in zip(v['rows'],ROWS,strict=True):
  b=(r/f'native-{name}.rgba').read_bytes();healthy_pixels(b,96,72)
  assert row=={'name':name,'clip':clip,'clock':t,'movingX':x,'rgbaBytes':len(b),'exactIndependent':True};images[name]=b
 for name in ('none','one'):b=(r/f'native-{name}.rgba').read_bytes();healthy_pixels(b,96,72);images[name]=b
 assert images['short-zero']!=images['short-turn'] and images['long-zero']!=images['long-turn']
 return fixtures,{k:pair(b) for k,b in images.items()}
def good_focus(a,id):
 q=a['rect'];w,h=a['viewport'];assert a['id']==id and a['focusVisible'] and a['documentHasFocus'] and q['w']>0 and q['h']>0 and q['x']>=-1 and q['y']>=-1 and q['x']+q['w']<=w+1 and q['y']+q['h']<=h+1
def stable(a,b):
 for k in ('scene','sceneName','nativeClips','clipRowHidden','options','yaw','pitch','zoom','playing','busy','nativeName','tree','history','address','backend','engine','nativeStaticExport','ariaStaticExport','selectedTab'):assert a[k]==b[k],k
def control(s,clips,idx,maximum,t,value,x):
 assert s['scene']==10 and s['nativeClips']==clips and s['clipRowHidden']==(not clips) and s['clipValue']==(str(idx) if clips else '')
 assert s['options']==[{'value':str(c['index']),'text':f'{c["name"]} ({c["duration"]:.2f}s)'} for c in clips]
 assert s['rail']=={'min':0,'max':maximum,'step':.02,'value':value,'type':'range','ariaLabel':'Animation timeline'}
 assert s['t']==t and s['timeText']==f'{t:.2f}s' and s['playing'] is False and s['playLabel']=='Play' and not s['busy']
 assert s['node']==[x,0,0] and s['anchor']==[0,-.75,0] and s['nativeName']=='' and s['history']=={'undo':False,'redo':False}
 assert s['backend']=='CPU · Rust/WASM' and s['engine']=='cpu' and s['selectedTab']=='tab-inspector'
 assert s['nativeStaticExport'] is (not clips) and s['ariaStaticExport']==str(bool(clips)).lower()
 assert [(n['name'],n['depth'],n['selected'],n['visible']) for n in s['tree']]==[(MOVING,0,False,True),(ANCHOR,0,False,True)]
def check(a,d,fixtures):
 want=a.expect=='desired';assert d['targetPassed'] is want and d['scope']==SCOPE and d['schema']=='tria-r76-studio-clip-timeline-v1' and d['playwright']=='1.62.1'
 assert d['signals']=={'errors':[],'external':[],'http':[]} and [(x['view'],x['w'],x['h']) for x in d['lanes']]==VIEWS and [(x['view'],x['w'],x['h']) for x in d['noJs']]==VIEWS
 found=set();out=[]
 def read(row,n,e):
  q=row[e];assert q['file']==n and n not in found;found.add(n);b=(a.evidence/n).read_bytes();assert pair(b)=={k:q[k] for k in ('bytes','sha256')}
  if e=='pixels':healthy_pixels(b,q['w'],q['h']);assert q['scene']==10 and q['serial']==row['state']['serial']
  else:
   v=strict(b);assert v['version']=='1.0.0'
   for nm,key in ((MOVING,'node'),(ANCHOR,'anchor')):
    z=[x for x in v['nodes'] if x['name']==nm];assert len(z)==1 and z[0]['translation']==row['state'][key]
  return b
 for l,(view,w,h) in zip(d['lanes'],VIEWS,strict=True):
  assert l['want'] is want and l['downloads']==0 and l['cold']['rail']['max']==10 and l['cold']['playing'] is False
  good_focus(l['first'],'studio-skip-viewport')
  assert l['loaded']==[{'name':NAMES['multi'],'bytes':len(fixtures['multi'])}] and l['singleFiles']==[{'name':NAMES['one'],'bytes':len(fixtures['one'])}] and l['noneFiles']==[{'name':NAMES['none'],'bytes':len(fixtures['none'])}]
  bound=6 if want else 2;endpoint=-.375 if want else .125
  specs=[('initial','initial',CLIPS,0,2,0,0,-.375,'clip'),('long','long',CLIPS,1,bound,0,0,-.375,'clip'),('end','long-end',CLIPS,1,bound,bound,bound,endpoint,'scrub'),('home','long-home',CLIPS,1,bound,0,0,-.375,'scrub'),('revisit','long-end-repeat',CLIPS,1,bound,bound,bound,endpoint,'scrub'),('short','short-return',CLIPS,0,2,bound,0 if want else 2,-.375,'clip'),('single','single',CLIPS[:1],0,2,0,0,-.375,'open'),('none','none',[],None,10,0,0,-.375,'open')]
  pixels={};docs={}
  for key,n,clips,i,m,t,val,x,f in specs:
   row=l[key];s=row['state'];control(s,clips,i,m,t,val,x)
   if f!='open':good_focus(s['active'],f)
   else:assert s['active']['documentHasFocus'] and s['active']['id']!='file'
   assert s['address']==l['initial']['state']['address'] and s['serial']>0
   if key not in ('single','none'):stable(l['initial']['state'],s)
   pixels[key]=read(row,f'{view}-{n}.rgba','pixels');docs[key]=read(row,f'{view}-{n}.json','document')
  assert pixels['end']==pixels['revisit'] and docs['end']==docs['revisit']
  assert pixels['long']==pixels['home'] and docs['long']==docs['home']
  # Same clock native pose and camera across the short/long zero frame is
  # retained; different clock may auto-orbit even if sampled pose returns.
  assert pixels['initial']==pixels['long']
  assert pixels['end']!=pixels['home']
  out.append({'view':view,'oldStaleMax':not want,'selectedLongMax':bound,'nativeEndClock':bound,'nativeEndPose':endpoint,'fullEndpointRepeat':True,'completeRgba':8,'sceneDocuments':8,'singleNoClipRetained':True})
 assert len(found)==32 and found=={p.name for p in a.evidence.iterdir() if p.is_file()}
 for n in d['noJs']:assert n['skipHidden'] and n['clipRowHidden'] and n['railMax']==10 and 'Enable JavaScript and WebAssembly' in n['noscript']
 return out
def pure():
 c={'scene':10,'nativeClips':CLIPS,'clipRowHidden':False,'clipValue':'1','options':[{'value':'0','text':'Short 1s (1.00s)'},{'value':'1','text':'Long 3s (3.00s)'}],'rail':{'min':0,'max':6,'step':.02,'value':6,'type':'range','ariaLabel':'Animation timeline'},'t':6,'timeText':'6.00s','playing':False,'playLabel':'Play','busy':False,'node':[-.375,0,0],'anchor':[0,-.75,0],'nativeName':'','history':{'undo':False,'redo':False},'backend':'CPU · Rust/WASM','engine':'cpu','selectedTab':'tab-inspector','nativeStaticExport':False,'ariaStaticExport':'true','tree':[{'name':MOVING,'depth':0,'selected':False,'visible':True},{'name':ANCHOR,'depth':0,'selected':False,'visible':True}]}
 control(c,CLIPS,1,6,6,6,-.375)
 import copy
 errors=0
 for key,bad in [('rail',{**c['rail'],'max':2}),('clipValue','0'),('node',[.125,0,0]),('t',2),('playing',True),('nativeClips',CLIPS[:1]),('timeText','2.00s')]:
  o=copy.deepcopy(c);o[key]=bad
  try:control(o,CLIPS,1,6,6,6,-.375)
  except AssertionError:errors+=1
  else:raise AssertionError('incorrect clip witness admitted')
 assert errors==7
 for b in (bytes(8),bytes(7)):
  try:healthy_pixels(b,2,1)
  except AssertionError:errors+=1
  else:raise AssertionError('incorrect pixel witness admitted')
 assert errors==9
 print('Pure R76 clip controls: 7 incorrect clip/range/pose/clock and 2 unhealthy frame witnesses rejected; no runtime claim.')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
 for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence'):p.add_argument('--'+n,type=Path)
 for n in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+n)
 a=p.parse_args()
 if a.self_test:pure();return
 assert a.expect and all(getattr(a,n) for n in ('raw','runner_exit','test_source','build_source','pages','binding','origin','expected_host','oracle','native_origin','evidence','expected_origin_sha','expected_oracle_sha','expected_native_origin_sha'))
 raw=a.raw.read_bytes();d=strict(raw);assert a.runner_exit.read_bytes()==(b'0\n' if a.expect=='desired' else b'1\n')
 built=provenance(a,d);fixtures,n=native(a,d);views=check(a,d,fixtures)
 print(json.dumps({'scope':SCOPE,'classification':'observed_selected_clip_cycle' if a.expect=='desired' else 'confirmed_stale_selected_clip_range','allExact':True,'raw':pair(raw),'source':d['source'],'studio':built,'nativeOracle':d['oracle'],'nativeOrigin':pair(a.native_origin.read_bytes()),'nativeFrames':n,'targetViews':2,'oldStaleViews':0 if a.expect=='desired' else 2,'retainedSingleNoClip':4,'completeRgba':16,'sceneDocuments':16,'noJsControls':2,'views':views},indent=2))
if __name__=='__main__':main()
