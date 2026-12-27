"""Strict R77 test-only actual ordinal editor, native graph and WGSL oracle."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from math import isfinite
import argparse,base64,copy,gzip,json,re,struct,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual CPU Studio canonical shader graph authoring and retained native WGSL; no GPU shader execution claim'
VIEWS=[('desktop',1440,900),('mobile',390,844)]
NATIVE=('apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/index.html','apps/studio/node_editor.js')
TEST=('apps/studio/src/r77_shader_editor_tests.rs','scripts/r77-studio-shader-editor/shader-editor-browser.cjs','scripts/r77-studio-shader-editor/verify-shader-editor.py')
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
 assert o['schema']=='tria-r77-studio-build-origin-v1' and o['source']=={'commit':bc,'tree':bt} and o['studio']==built
 if o['mode']=='reused_verified_main_pages':assert a.expect=='old' and o['compileOrigin']['runId']!=s['runId']
 else:assert a.expect=='desired' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:s[k] for k in ('runId','attempt','job')}
 host=strict(a.expected_host.read_bytes());assert host=={k:s[k] for k in ('commit','tree','buildCommit','buildTree','runId','attempt','job')}
 return built
def healthy_pixels(p,w,h):
 assert type(w) is int and type(h) is int and w>0 and h>0 and len(p)==w*h*4
 assert any(p[i:i+4]!=p[:4] for i in range(0,len(p),4)), 'uniform CPU output is not a healthy frame'



from collections import Counter
PRESETS=[(0,'hologram'),(4,'dissolve'),(6,'waves')]
NAMES=('hologram','dissolve','waves','scalar','vector','restored')
DENIED=('id','values','short','overflow')
# Native schema edges are operation-specific references, never literal slot/channel.
FIELDS={}
for op in ('WorldPosition','WorldNormal','Uv','ViewDir','Time'):FIELDS[op]=()
for op in ('ConstFloat','ConstVec2','ConstVec3','ConstVec4','UniformFloat','UniformVec3','UniformVec4'):FIELDS[op]=()
for op in ('Add','Sub','Mul','Div','Pow','Min','Max','Cross','Reflect','Dot','ComposeVec2'):FIELDS[op]=('a','b')
for op in ('Abs','Length','Normalize','Sin','Cos','Fract','Saturate','Noise3D','SimplexNoise3D','Voronoi2D','SampleTexture2D','SwizzleComponent'):FIELDS[op]=('input',)
FIELDS.update(Clamp=('x','lo','hi'),Refract=('incident','normal','eta'),Step=('edge','x'),Mix=('a','b','t'),Smoothstep=('edge0','edge1','x'),Fresnel=('power',),ComposeVec3=('x','y','z'),ComposeVec4=('x','y','z','w'))
OUT=('base_color','metallic','roughness','emissive','alpha')
HOLOGRAM=[{'op':'WorldPosition'},{'op':'SwizzleComponent','input':0,'channel':1},{'op':'ConstFloat','value':18},{'op':'Time'},{'op':'ConstFloat','value':3},{'op':'Mul','a':3,'b':4},{'op':'Mul','a':1,'b':2},{'op':'Add','a':6,'b':5},{'op':'Sin','input':7},{'op':'ConstFloat','value':.5},{'op':'Mul','a':8,'b':9},{'op':'Add','a':10,'b':9},{'op':'ConstFloat','value':2.5},{'op':'Fresnel','power':12},{'op':'Add','a':13,'b':11},{'op':'ConstVec3','value':[.96,.62,.16]},{'op':'Mul','a':15,'b':14},{'op':'ConstVec3','value':[.12,.14,.16]},{'op':'ConstFloat','value':.1},{'op':'ConstFloat','value':.25},{'op':'Saturate','input':13}]
HGRAPH={'schema_version':1,'nodes':HOLOGRAM,'output':{'base_color':17,'metallic':18,'roughness':19,'emissive':16,'alpha':20},'displacement':None}
def ordinal_graph(g):
 assert set(g)=={'schema_version','nodes','output','displacement'} and g['schema_version']==1
 n=g['nodes'];assert isinstance(n,list) and 0<len(n)<=4096
 edges=[]
 def ref(i):assert type(i) is int and 0<=i<len(n);return i
 for i,x in enumerate(n):
  op=x['op'];fields=FIELDS[op];extra=set()
  if op.startswith('Const'):
   extra={'value'};v=x['value']
   if op=='ConstFloat':assert type(v) in (int,float) and isfinite(v)
   else:assert isinstance(v,list) and len(v)==int(op[-1]) and all(type(z) in (int,float) and isfinite(z) for z in v)
  if op.startswith('Uniform'):
   extra={'slot'};assert type(x['slot']) is int and 0<=x['slot']<(16 if op=='UniformFloat' else 4)
  if op=='SwizzleComponent':extra={'channel'};assert type(x['channel']) is int and 0<=x['channel']<4
  assert set(x)=={'op',*fields,*extra},x
  edges.extend((ref(x[k]),i) for k in fields)
 assert set(g['output'])==set(OUT);outputs={ref(v) for v in g['output'].values()}
 if g['displacement'] is not None:outputs.add(ref(g['displacement']))
 return Counter(edges),outputs
def layout(s,g,want):
 e,outputs=ordinal_graph(g);boxes=s['boxes'];assert len(boxes)==len(g['nodes'])
 assert len({x['transform'] for x in boxes})==(len(boxes) if want else 1)
 assert all(re.fullmatch(r'translate\([0-9.]+,[0-9.]+\)',x['transform']) for x in boxes)
 for i,(x,n) in enumerate(zip(boxes,g['nodes'],strict=True)):
  assert x['label']==f"#{i if want else 'undefined'} {n['op'][:16]}"
  assert x['output']==(want and i in outputs)
  assert x['nodeIndex']==(str(i) if want else None)
  if want and n['op']=='UniformFloat':assert x['sub']=='slot #'+str(n['slot'])
  if n['op']=='ConstFloat':assert x['sub']==f"{n['value']:.2f}"
  if n['op']=='ConstVec3':
   if want:assert x['sub']==('['+', '.join(f'{v:.2f}' for v in n['value'])+']')[:22]
   else:assert x['sub']==''
 if want:
  assert s['pickerCount']==1 and len(s['wires'])==sum(e.values())
  assert Counter((int(x['source']),int(x['target'])) for x in s['wires'])==e
  positions=[tuple(map(float,re.fullmatch(r'translate\(([0-9.]+),([0-9.]+)\)',x['transform']).groups())) for x in boxes]
  by_target=Counter()
  for x in s['wires']:
   source,target=int(x['source']),int(x['target'])
   # Match each actual cubic endpoint to the actual source and target box,
   # not merely a data attribute that could conceal incorrect visual wiring.
   vals=re.fullmatch(r'M (-?[0-9.]+) (-?[0-9.]+) C (-?[0-9.]+) (-?[0-9.]+), (-?[0-9.]+) (-?[0-9.]+), (-?[0-9.]+) (-?[0-9.]+)',x['d'])
   assert vals,x
   x1,y1,c1x,c1y,c2x,c2y,x2,y2=map(float,vals.groups())
   sx,sy=positions[source];tx,ty=positions[target]
   assert (x1,y1,x2,y2)==(sx+148,sy+22,tx,ty+14+min(by_target[target],2)*10)
   assert c1y==y1 and c2y==y2 and all(isfinite(v) for v in (c1x,c2x))
   by_target[target]+=1
 else:assert s['pickerCount']==0 and not s['wires'] and s['pickerValue'] is None
 return {'nodes':len(boxes),'typedWires':sum(e.values()),'actualWires':len(s['wires']),'outputs':sorted(outputs),'actualOutputMarks':sum(x['output'] for x in boxes)}
def native(a,d):
 r=a.oracle.resolve();o=(r/'oracle.json').read_bytes();assert H(o)==a.expected_oracle_sha and pair(o)==d['oracle']
 assert strict(o)=={'schema':'tria-r77-native-shader-editor-v1','presets':['hologram','dissolve','waves'],'variants':['scalar','vector','restored'],'denied':list(DENIED),'viewport':[96,72],'cpuFallbackOnly':True}
 orig=a.native_origin.read_bytes();assert H(orig)==a.expected_native_origin_sha;n=strict(orig)
 assert n['schema']=='tria-r77-native-shader-editor-origin-v1' and n['mode']=='fresh_for_observation' and n['source']=={'commit':d['source']['commit'],'tree':d['source']['tree']} and n['nativeExit']==0 and n['oracle']==pair(o)
 assert n['host']=={'checkout':d['source']['commit'],'tree':d['source']['tree'],**{k:d['source'][k] for k in ('runId','attempt','job')}}
 names={f'{v}.{ext}' for v in NAMES for ext in ('json','wgsl','rgba')}|{'oracle.json','rejection-before.rgba'}|{f'rejection-after-{k}.rgba' for k in DENIED}
 assert len(names)==24 and {p.name for p in r.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in r.iterdir())
 data={v:(r/v).read_bytes() for v in names};assert n['files']=={k:pair(v) for k,v in data.items()}
 docs={v:strict(data[v+'.json']) for v in NAMES}
 for v,g in docs.items():
  ordinal_graph(g);w=data[v+'.wgsl'];assert b'@fragment' in w and b'fn fs_main' in w
  assert (b'fn vs_main' in w)==(v=='waves')
 assert docs['hologram']==docs['restored']==HGRAPH and data['hologram.json']==data['restored.json'] and data['hologram.wgsl']==data['restored.wgsl']
 sg=copy.deepcopy(HGRAPH);sg['nodes'][2]['value']=12;vg=copy.deepcopy(HGRAPH);vg['nodes'][15]['value']=[.25,.5,.75]
 assert docs['scalar']==sg and docs['vector']==vg
 assert len({data[k+'.wgsl'] for k in ('hologram','scalar','vector')})==3
 assert len(docs['dissolve']['nodes'])==29 and docs['dissolve']['nodes'][13]=={'op':'UniformFloat','slot':0}
 assert len(docs['waves']['nodes'])==21 and docs['waves']['displacement']==10 and docs['waves']['nodes'][2]=={'op':'SwizzleComponent','input':0,'channel':2}
 for k in names:
  if k.endswith('.rgba'):healthy_pixels(data[k],96,72)
 assert all(data[f'rejection-after-{k}.rgba']==data['rejection-before.rgba'] for k in DENIED)
 return data,docs,n
STABLE=('scene','playing','t','yaw','pitch','zoom','engine','backend','tree','nativeName','undo','redo','address')
def stable(a,b):assert all(a[k]==b[k] for k in STABLE)
def equal_source(a,b):assert all(a[k]==b[k] for k in ('graph','wgsl','display','info'))
def check_capture(a,c,native,name,view,stem,seen):
 s=c['state'];assert s['scene']==7 and s['backend']=='CPU · Rust/WASM' and s['playing'] is False and s['nativeName']=='' and s['undo'] is s['redo'] is False
 assert s['address']['path']=='/tria-rs/studio/' and s['address']['search']=='?scene=live-shader-graph&keep=opaque%20value' and s['address']['hash']=='#cpu'
 assert s['wgsl']==s['display'] and s['graph'].encode()==native[name+'.json'] and s['wgsl'].encode()==native[name+'.wgsl']
 assert set(c['files'])=={'rgba','json','wgsl'}
 raw={}
 for ext,x in c['files'].items():
  expected=f'{view}-{stem}.{ext}';assert x['file']==expected and expected not in seen
  seen.add(expected);b=(a.evidence/expected).read_bytes();assert pair(b)=={k:x[k] for k in ('bytes','sha256')};raw[ext]=b
 assert raw['json']==native[name+'.json'] and raw['wgsl']==native[name+'.wgsl']
 pix=c['pixels'];assert pix['serial']==s['serial'] and pix['serial']>0;healthy_pixels(raw['rgba'],pix['w'],pix['h'])
 return raw
def verify(a,d):
 built=provenance(a,d);data,docs,origin=native(a,d)
 assert d['schema']=='tria-r77-studio-shader-editor-v1' and d['scope']==SCOPE and d['playwright']=='1.62.1' and d['signals']=={'errors':[],'external':[],'http':[]}
 want=a.expect=='desired';assert d['targetPassed'] is want and a.runner_exit.read_text().strip()==('0' if want else '1')
 seen=set();out=[]
 assert len(d['lanes'])==len(d['noJs'])==2
 for lane,no,(view,w,h) in zip(d['lanes'],d['noJs'],VIEWS,strict=True):
  assert (lane['view'],lane['w'],lane['h'],lane['want'])==(view,w,h,want)
  assert no=={'view':view,'w':w,'h':h,'shaderHidden':True,'generated':'','editorChildren':0,'copyVisible':False,'downloadVisible':False}
  assert [(x['i'],x['name']) for x in lane['rows']]==PRESETS
  layouts=[]
  for row,(i,n) in zip(lane['rows'],PRESETS,strict=True):
   before=check_capture(a,row['b'],data,n,view,n+'-before',seen);reset=check_capture(a,row['reset'],data,n,view,n+'-reset',seen);assert before==reset
   x,y=row['b']['state'],row['reset']['state'];stable(x,y);equal_source(x,y);assert x['serial']==y['serial'] and x['preset']==y['preset']==str(i)
   layouts.append(layout(x,docs[n],want));assert layout(y,docs[n],want)==layouts[-1]
   z=row['download'];file=f'{view}-{n}-download.wgsl';assert z['file']==file and z['name']=='tria-generated.wgsl' and file not in seen
   seen.add(file);b=(a.evidence/file).read_bytes();assert b==data[n+'.wgsl'] and pair(b)=={k:z[k] for k in ('bytes','sha256')}==z['clipboard']
  fresh=check_capture(a,lane['fresh'],data,'hologram',view,'fresh-hologram',seen);layout(lane['fresh']['state'],docs['hologram'],want)
  end=check_capture(a,lane['end'],data,'restored',view,'end',seen);stable(lane['fresh']['state'],lane['end']['state'])
  if want:
   expect=[('scalar','scalar'),('scalar-restore','restored'),('vector','vector'),('denied','vector'),('vector-restore','restored')]
   assert [x['name'] for x in lane['edits']]==[x[0] for x in expect]
   captures={}
   for e,(stem,n) in zip(lane['edits'],expect,strict=True):
    captures[stem]=check_capture(a,e['capture'],data,n,view,stem,seen)
    stable(lane['fresh']['state'],e['capture']['state'])
    layout(e['capture']['state'],docs[n],True)
   assert lane['edits'][0]['pick']['tag']=='SELECT' and lane['edits'][0]['pick']['label']=='Shader graph node' and lane['edits'][0]['pick']['focusVisible'] and lane['edits'][0]['pick']['documentHasFocus']
   pointer=lane['pointer'];assert pointer['pickerValue']=='15' and [x['label'] for x in pointer['numberInputs']]==['X','Y','Z']
   equal_source(pointer,lane['edits'][1]['capture']['state']);stable(pointer,lane['edits'][1]['capture']['state'])
   assert captures['denied']==captures['vector']
   den=lane['edits'][3]['capture']['state'];vec=lane['edits'][2]['capture']['state'];equal_source(den,vec);assert den['serial']==vec['serial'] and re.search('reject|finite|range|invalid',den['hint'],re.I)
   assert end==captures['vector-restore']
  else:
   assert lane['edits']==[] and lane['pointer']['pickerCount']==0 and lane['pointer']['numberInputs']==[]
   equal_source(lane['pointer'],lane['fresh']['state']);stable(lane['pointer'],lane['fresh']['state']);assert fresh==end
  out.append({'view':view,'layouts':layouts,'desiredEdits':5 if want else 0,'retainedNativeDownloads':3,'sameClockControlsExact':True})
 assert len(seen)==(84 if want else 54)
 assert {p.name for p in a.evidence.iterdir()}==seen and all(p.is_file() and not p.is_symlink() for p in a.evidence.iterdir())
 return {'scope':SCOPE,'classification':'observed_canonical_ordinal_editor' if want else 'observed_undefined_collapsed_editor','allExact':True,'raw':pair(a.raw.read_bytes()),'source':d['source'],'studio':built,'nativeOracle':d['oracle'],'nativeFiles':len(data),'browserRawFiles':len(seen),'targets':2,'nativeDownloads':6,'nativeClipboardReads':6,'noJsControls':2,'views':out}
def self_test():
 assert ordinal_graph(HGRAPH)[0][(0,1)]==1 and (1,1) not in ordinal_graph(HGRAPH)[0]
 assert ordinal_graph(HGRAPH)[1]=={16,17,18,19,20}
 for mutate in (lambda x:x['nodes'][0].update(id=0),lambda x:x['nodes'][2].update(values=[12]),lambda x:x['nodes'][1].update(channel=4),lambda x:x['nodes'][1].update(input=99),lambda x:x['nodes'][15].update(value=[1]),lambda x:x['output'].update(extra=0),lambda x:x.update(displacement=-1)):
  g=copy.deepcopy(HGRAPH);mutate(g)
  try:ordinal_graph(g)
  except (AssertionError,KeyError):continue
  raise AssertionError('malformed schema admitted')
 print('Parser-only R77 exact canonical ordinal edge/output checks; seven malformed graphs rejected; no actual runtime claim.')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
 for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence'):p.add_argument('--'+k,type=Path)
 for k in ('expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'):p.add_argument('--'+k)
 a=p.parse_args()
 if a.self_test:self_test()
 else:
  assert a.expect and all(getattr(a,k.replace('-','_')) is not None for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','oracle','native-origin','evidence','expected-origin-sha','expected-oracle-sha','expected-native-origin-sha'))
  print(json.dumps(verify(a,strict(a.raw.read_bytes())),sort_keys=True,indent=2))
