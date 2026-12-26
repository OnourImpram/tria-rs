"""Strict test-only R73 native SceneDocument omission oracle and genuine browser guard."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual standalone CPU Studio canonical SceneDocument JSON export and native omission discoverability; not a project save or screen-reader claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
SCOPES=[('gallery',0,'gltf-pbr-gallery'),('ribbon',4,'gpu-skin-morph-ik'),('shader',7,'live-shader-graph'),('static',10,'local-asset')]
REQ={'gallery':{'textures'},'ribbon':{'skinning','morph_targets'},'shader':{'shading_model'},'static':set()}
CODES={'textures','shading_model','skinning','morph_targets','source_uv0','layers','environment_image','particles','splats','debug_lines'}
IDS=('scene-json-export-scope','scene-json-export-details','scene-json-export-details-toggle','scene-json-export-omissions')
SCOPE_TEXT='Static SceneDocument JSON, not a full Studio project. Reopen supported content with the CLI or Web SDK; Open Asset does not load this document.'
ZERO='No native omissions reported. This is not a full project save.'
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html')
TEST=('apps/studio/src/r73_scene_json_export_tests.rs','scripts/r73-studio-json-export/json-export-browser.cjs','scripts/r73-studio-json-export/verify-json-export.py')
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
 assert o['schema']=='tria-r73-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'

def native(a,d):
 r=a.oracle.resolve();raw=(r/'oracle.json').read_bytes();assert H(raw)==a.expected_oracle_sha and pair(raw)==d['oracle'];o=strict(raw)
 no=a.native_origin.read_bytes();assert H(no)==a.expected_native_origin_sha;origin=strict(no)
 assert origin['schema']=='tria-r73-native-json-export-origin-v1' and origin['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and origin['nativeExit']==0 and origin['oracle']==pair(raw) and origin['fixture']==d['fixture']
 host=origin['host'];assert re.fullmatch('[0-9a-f]{40}',host['checkout']) and re.fullmatch('[0-9a-f]{40}',host['tree'])
 if origin['mode']=='reused_verified_native':assert host['runId']!=d['source']['runId'] and all(type(host[x]) is int and host[x]>0 for x in ('runId','attempt','jobId','artifact'))
 else:assert origin['mode']=='fresh_for_observation' and {k:host[k] for k in ('runId','attempt','job')}=={k:d['source'][k] for k in ('runId','attempt','job')}
 assert origin['files']=={p.name:pair(p.read_bytes()) for p in r.iterdir() if p.is_file()}
 assert o['schema']=='tria-r73-native-export-omission-oracle-v1' and o['viewport']==[96,72]
 names={p.name for p in r.iterdir()};assert names=={'oracle.json','r73-static.glb'}|{f'native-{n}.{e}' for n,_,_ in SCOPES for e in ('json','rgba')}
 f=(r/'r73-static.glb').read_bytes();assert len(f)==o['fixtureBytes'] and pair(f)==d['fixture'] and f[:4]==b'glTF'
 ver,total,jlen,jtype=struct.unpack_from('<4I',f,4);assert ver==2 and total==len(f) and jtype==0x4e4f534a
 doc=strict(f[20:20+jlen]);assert doc['asset']['generator']=='Tria R73 independently authored static triangle' and doc['nodes']==[{'name':'R73StaticTriangle','mesh':0}] and doc['materials'][0]['extensions']=={'KHR_materials_unlit':{}}
 assert struct.unpack_from('<2I',f,20+jlen)==(80,0x004e4942) and struct.unpack_from('<6B',f,28+jlen+72)==(0,0,1,0,2,0)
 assert doc['buffers']==[{'byteLength':78}] and len(f)==28+jlen+80
 assert [(n['name'],n['mode']) for n in o['rows']]==[(n,m) for n,m,_ in SCOPES]
 result={}
 for v in o['rows']:
  name=v['name'];rows=v['omissions'];codes={x['code'] for x in rows}
  assert REQ[name]<=codes<=CODES and (bool(rows)==bool(REQ[name]))
  assert len({(x['code'],x['path']) for x in rows})==len(rows)
  for row in rows:
   assert set(row)=={'code','path','message'} and re.fullmatch(r'stage|(?:nodes|materials)\[[0-9]+\]',row['path']) and row['message'].strip()
  j=(r/f'native-{name}.json').read_bytes();p=(r/f'native-{name}.rgba').read_bytes()
  assert len(j)==v['documentBytes'] and len(p)==v['rgbaBytes'];healthy_pixels(p,96,72)
  d0=strict(j);assert d0['version']=='1.0.0' and d0['nodes']
  if name=='static':assert any(x['name']=='R73StaticTriangle' for x in d0['nodes'])
  result[name]={'omissions':rows,'document':pair(j),'rgba':pair(p)}
 return result
def focus_ok(f,id,keyboard=True):
 assert f['id']==id and f['documentHasFocus']
 if keyboard:assert f['focusVisible'] and f['outlineStyle']=='solid' and f['outlineWidth']>=2
 q=f['rect'];assert all(type(q[k]) in (int,float) and isfinite(q[k]) for k in ('x','y','w','h'))
 w,h=f['viewport'];assert q['x']>=-1 and q['y']>=-1 and q['x']+q['w']<=w+1 and q['y']+q['h']<=h+1
 # Existing desktop header's deliberately compact control has legacy size.
 # New scope disclosure itself is independently required to be 44px minimum.
 assert q['w']>0 and q['h']>0
def state_exact(a,b):
 for k in ('scene','name','nativeName','tree','picked','history','camera','engine','backend','address','selectedTab','skipCount','control','sceneSerial'):
  assert a[k]==b[k],k
 assert not b['camera']['playing'] and a['backend']=='CPU · Rust/WASM'
def old_target(s):
 t=s['target'];assert t=={'counts':[0,0,0,0],'scope':None,'detailsHidden':None,'detailsOpen':None,'detailsVisible':False,'detailsText':None,'rows':[]}
 assert s['control']['count']==1 and s['control']['tag']=='BUTTON' and s['control']['text']=='JSON' and s['control']['ariaLabel'] is None and s['control']['describedBy'] is None
def desired_target(s,expected,*,before=False):
 t=s['target'];c=s['control'];assert t['counts']==[1,1,1,1] and t['scope']==SCOPE_TEXT
 assert c['count']==1 and c['tag']=='BUTTON' and c['ariaLabel']=='Download static SceneDocument JSON' and c['describedBy']==IDS[0]
 if before:
  assert t['detailsHidden'] and not t['detailsOpen'] and not t['detailsVisible'] and t['rows']==[]
  return
 assert not t['detailsHidden'] and t['detailsVisible'] and len(t['rows'])==len(expected)
 for x,y in zip(t['rows'],expected,strict=True):
  assert x=={**y,'text':y['path']+': '+y['message']}
 if not expected:assert ZERO in t['detailsText']
def check_files(a,d,oracle):
 expected=set();rows=[]
 def evidence(name,pin):
  assert PurePosixPath(name).as_posix()==name and '/' not in name and name not in expected
  p=a.evidence/name;assert p.is_file();b=p.read_bytes();assert pair(b)==pin,name;expected.add(name);return b
 want=a.expect=='desired';assert d['targetPassed'] is want and d['schema']=='tria-r73-studio-json-export-v1' and d['scope']==SCOPE and d['playwright']=='1.62.1'
 assert d['signals']=={'errors':[],'external':[],'http':[]} and [(l['view'],l['w'],l['h']) for l in d['lanes']]==VIEWS
 assert [(x['view'],x['w'],x['h']) for x in d['noJs']]==VIEWS
 for lane,v in zip(d['lanes'],VIEWS,strict=True):
  view,w,h=v;cold=lane['cold'];assert cold['active']['tag']=='BODY' and cold['scene']==0 and not cold['camera']['playing']
  assert cold['address']['search']=='?scene=gltf-pbr-gallery&keep=opaque%20value' and cold['address']['hash']=='#cpu'
  focus_ok(lane['first'],'studio-skip-viewport');focus_ok(lane['viewport'],'viewport',False)
  assert lane['downloadCount']==9
  for row,scope in zip(lane['rows'],SCOPES,strict=True):
   name,scene,slug=scope;assert (row['name'],row['scene'],row['slug'])==scope and row['pre']['scene']==scene and not row['pre']['camera']['playing']
   om=oracle[name]['omissions'];pre=row['pre'];(desired_target(pre,om,before=True) if want else old_target(pre))
   previous=None
   for ex in row['exports']:
    run=ex['run'];assert run in (1,2) and ex['filename']==f'Tria-Studio-{slug}.json' and ex['downloadDelta']==1 and ex['documentVersion']=='1.0.0'
    assert ex['activation']==(('Enter' if run==1 else 'Space') if view=='desktop' else 'touch')
    doc=evidence(ex['file'],ex['document']);direct=evidence(ex['directFile'],ex['document']);assert direct==doc
    obj=strict(doc);assert obj['version']=='1.0.0' and len(obj['nodes'])==ex['nodeCount']>0
    if name=='static':assert any(x['name']=='R73StaticTriangle' for x in obj['nodes'])
    before,after=ex['before'],ex['after'];state_exact(before,after);focus_ok(before['active'],'export-json');focus_ok(after['active'],'export-json',view=='desktop')
    assert before['active']['id']==after['active']['id'] and before['serial']==after['serial']
    a0,a1=(ex[k] for k in ('beforePixels','afterPixels'))
    b0,b1=(evidence(x['file'],{k:x[k] for k in ('bytes','sha256')}) for x in (a0,a1))
    assert a0['w']==a1['w'] and a0['h']==a1['h'] and a0['scene']==a1['scene']==scene and a0['serial']==a1['serial'] and b0==b1 and len(b0)==a0['w']*a0['h']*4
    healthy_pixels(b0,a0['w'],a0['h'])
    if previous:assert previous==(doc,b0)
    else:previous=(doc,b0)
    if want:
     desired_target(after,om);assert not after['notice']['hidden']
     text=after['notice']['text'];assert 'static SceneDocument JSON' in text and 'not a full project' in text.lower() and re.search(r'\b'+str(len(om))+r' native omissions?\b',text),text
    else:
     old_target(before);old_target(after);units=len(doc.decode().encode('utf-16-le'))//2
     assert after['notice']=={'text':f'Exported SceneDocument JSON ({units:,} B).','hidden':False}
    rows.append({'view':view,'name':name,'run':run,'bytes':len(doc),'sha256':H(doc),'fullNativeDownloadBytesExact':True,'fullCpuNoMutation':True,'actualNativeOmissionCount':len(om),'visibleOmissions':len(after['target']['rows'])})
   assert [x['run'] for x in row['exports']]==[1,2]
   report=row['report'];assert report['absent'] is not want
   if want:
    assert set(report)=={'absent','closed','open','restored'}
    for key,opened in [('closed',False),('open',True),('restored',False)]:
     x=report[key];desired_target(x,om);assert x['target']['detailsOpen'] is opened;focus_ok(x['active'],IDS[2]);q=x['active']['rect'];vw,vh=x['active']['viewport'];assert q['w']>=44 and q['h']>=44 and q['x']>=0 and q['y']>=0 and q['x']+q['w']<=vw and q['y']+q['h']<=vh
     state_exact(report['closed'],x)
   else:assert report=={'absent':True}
  shot=lane['healthyPng'];png=evidence(shot['file'],{k:shot[k] for k in ('bytes','sha256')})
  assert png[:8]==b'\x89PNG\r\n\x1a\n' and list(struct.unpack_from('>2I',png,16))==shot['dimensions'] and min(shot['dimensions'])>=128
  assert shot['name']=='Tria-Studio-local-asset.png';state_exact(shot['before'],shot['after'])
 for q in d['noJs']:
  assert q['skipHidden'] and 'Enable JavaScript and WebAssembly' in q['noscript']
  if want:assert q['counts']==[1,1,1,1] and q['scope']==SCOPE_TEXT and q['detailsHidden']
  else:assert q['counts']==[0,0,0,0] and q['scope'] is None and q['detailsHidden'] is None
 assert len(rows)==16 and len(expected)==66 and expected=={p.name for p in a.evidence.iterdir() if p.is_file()}
 return rows
def pure():
 old={'control':{'count':1,'tag':'BUTTON','text':'JSON','ariaLabel':None,'describedBy':None},'target':{'counts':[0,0,0,0],'scope':None,'detailsHidden':None,'detailsOpen':None,'detailsVisible':False,'detailsText':None,'rows':[]}}
 row={'code':'textures','path':'materials[0]','message':'native texture omitted'}
 good={'control':{'count':1,'tag':'BUTTON','text':'JSON','ariaLabel':'Download static SceneDocument JSON','describedBy':IDS[0]},'target':{'counts':[1,1,1,1],'scope':SCOPE_TEXT,'detailsHidden':False,'detailsOpen':True,'detailsVisible':True,'detailsText':'Native omissions: 1','rows':[{**row,'text':row['path']+': '+row['message']}]}}
 old_target(old);desired_target(good,[row])
 zero=copy.deepcopy(good);zero['target']['rows']=[];zero['target']['detailsText']=ZERO;desired_target(zero,[])
 bad=[]
 for key,val in [('code','shading_model'),('path','materials[9]'),('message','fake'),('text','fake')]:
  x=copy.deepcopy(good);x['target']['rows'][0][key]=val;bad.append((x,[row]))
 x=copy.deepcopy(good);x['target']['rows']=[];bad.append((x,[row]))
 x=copy.deepcopy(zero);x['target']['detailsText']='Lossless full project';bad.append((x,[]))
 x=copy.deepcopy(good);x['target']['scope']='Full project save';bad.append((x,[row]))
 x=copy.deepcopy(good);x['target']['counts']=[1,1,1,2];bad.append((x,[row]))
 for x,o in bad:
  try:desired_target(x,o)
  except AssertionError:pass
  else:raise AssertionError('malformed omission/promise admitted')
 healthy_pixels(bytes((0,0,0,255,255,0,0,255)),2,1)
 for p,w,h in ((bytes(8),2,1),(bytes(7),2,1)):
  try:healthy_pixels(p,w,h)
  except AssertionError:pass
  else:raise AssertionError('uniform/truncated raw frame admitted')
 print('Pure R73 old/desired UI and zero-omission classification; 8 incorrect/mixed controls and 2 unhealthy frame controls rejected; no runtime claim.')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
 for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence'):p.add_argument('--'+n,type=Path)
 p.add_argument('--expected-origin-sha');p.add_argument('--expected-oracle-sha');p.add_argument('--expected-native-origin-sha');a=p.parse_args()
 if a.self_test:pure();return
 assert a.expect and all(getattr(a,n) for n in ('raw','runner_exit','test_source','build_source','pages','binding','origin','expected_host','oracle','native_origin','evidence','expected_origin_sha','expected_oracle_sha','expected_native_origin_sha'))
 raw=a.raw.read_bytes();d=strict(raw);assert a.runner_exit.read_bytes()==(b'0\n' if a.expect=='desired' else b'1\n')
 built=provenance(a,d);native_rows=native(a,d);rows=check_files(a,d,native_rows)
 print(json.dumps({'scope':SCOPE,'classification':'observed_truthful_scene_json_omissions' if a.expect=='desired' else 'confirmed_unguarded_scene_json_export_scope_gap','allExact':True,'raw':pair(raw),'source':d['source'],'studio':built,'nativeOracle':d['oracle'],'nativeOrigin':pair(a.native_origin.read_bytes()),'nativeRows':native_rows,'downloads':16,'fullDirectLegacyDocumentAndNativeDownloadsExact':True,'fullCpuBeforeAfterRaw':32,'healthyPng':2,'noJsControls':2,'actualRows':rows},indent=2))
if __name__=='__main__':main()
