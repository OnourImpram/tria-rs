#!/usr/bin/env python3
"""Pure full R97 old raw proof parser; no native or browser execution."""
import hashlib,json,pathlib,sys
import oracle
P=pathlib.Path(__file__).resolve().parent
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,why):
 if not v:raise AssertionError(why)
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:need(k not in d,'duplicate JSON key');d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in()).throw(ValueError(x)))
PROFILES=('debug','release')
WORKERS=(1,4)
SENTINEL=bytes((37,19,71,43))*4096
SDEPTH=bytes.fromhex('4523c07f')*4096
EXPECT_PIN={'bytes':77355,'sha256':'eaa83636d984b9b394c3a1b734c0bfdcda89957725eddfc4297504227cd43b79'}
def expected():
 b=(P/'expected.json').read_bytes();need(pin(b)==EXPECT_PIN,'exact frozen independent oracle bytes');d=strict(b)
 need(d['schema']=='tria-r97-punctual-lighting-provisional-independent-model-v1' and d['actualRuntime'] is False and d['counts']==dict(cases=26,changed=19,neutral=7,fullPixelsEach=4096,litPanelPixels=16,unlitControlPixels=16) and d['minimumHalfCodeMargin']==0.03937229342478332,'frozen chart evidence scope')
 need(set(d['cases'])==set(oracle.CASES)and len(oracle.CASES)==26,'explicit complete case inventory')
 return d
def markers():
 return [m for w in WORKERS for m in ([f'R97_PUNCTUAL_LEGACY case={n} workers={w} full_old_and_two_bakes=exact'for n in oracle.CASES]+[f'R97_PUNCTUAL_NO_CALL workers={w} no_api_call_controls=exact'])]
def make_expected():
 d=expected();out={}
 for p in PROFILES:
  for w in WORKERS:
   for n in oracle.CASES:
    row=d['cases'][n]
    for kind,k in (('old','old'),('baked-old','old'),('baked-new','desired')):
     stem=f'{p}/{kind}-{n}-w{w}'
     out[stem+'.rgba']=row[k];out[stem+'.depth']=row['depth']
   for kind,k in (('sentinel','nonCalledSentinel'),('populated','nonCalledPopulated')):
    for ext in ('rgba','depth'):out[f'{p}/old-no-call-{kind}-w{w}.{ext}']=d[k][ext]
 need(len(out)==640 and all(v['bytes']==16384 for v in out.values()),'complete 640 expected attachments')
 return out
def check(files):
 d=expected();want=make_expected();need(set(files)==set(want),'full exact raw path inventory')
 pins={n:pin(b)for n,b in sorted(files.items())};need(pins==want,'every actual whole RGBA/depth matches independent expected hash')
 casegaps={}
 for n in oracle.CASES:
  first=None
  for p in PROFILES:
   for w in WORKERS:
    b=lambda role,ext:files[f'{p}/{role}-{n}-w{w}.{ext}']
    old,bo,bn=b('old','rgba'),b('baked-old','rgba'),b('baked-new','rgba');z=b('old','depth')
    need(old==bo and z==b('baked-old','depth')==b('baked-new','depth'),'whole genuine ordinary and two authored bakes, depth literal')
    gap=sum(old[i:i+4]!=bn[i:i+4]for i in range(0,len(old),4));need(gap==d['cases'][n]['changedPixels'],'exact independent changed-pixel count')
    row=(old,bo,bn,z)
    if first is None:first=row
    else:need(row==first,'literal debug/release and worker1/4 whole attachments')
  casegaps[n]=gap
 need(sum(n>0 for n in casegaps.values())==19 and len(markers())==54,'nineteen real-gap charts plus seven neutral and two no-call witnesses')
 for p in PROFILES:
  for w in WORKERS:
   b=lambda n,ext:files[f'{p}/{n}-w{w}.{ext}']
   need(b('old-no-call-sentinel','rgba')==SENTINEL and b('old-no-call-sentinel','depth')==SDEPTH,'explicit old no-call exact bit sentinel; not typed denial')
   need(b('old-no-call-populated','rgba')==b('old-point-half','rgba') and b('old-no-call-populated','depth')==b('old-point-half','depth'),'explicit populated no-call literal; not typed denial')
 return {'completeRawCount':len(pins),'completeRawBytes':sum(v['bytes']for v in pins.values()),'expectedMarkersPerProfile':54,'literalWorkersProfiles':True,'exactIndependentWholeRgbaDepth':True,'oldChangedCases':19,'oldNeutralCases':7,'actualTypedDenials':0,'oldNoCallControls':8,'caseChangedPixels':casegaps,'raw':pins}
def self_test():
 files={}
 for p in PROFILES:
  for w in WORKERS:
   for n in oracle.CASES:
    c=oracle.config(n);a,z,_,_=oracle.render(c,False);b,zz,_,_=oracle.render(c,True);need(z==zz,'pure predicted depth')
    for role,img in (('old',a),('baked-old',a),('baked-new',b)):
     s=f'{p}/{role}-{n}-w{w}';files[s+'.rgba']=img;files[s+'.depth']=z
   for role,a,z in (('sentinel',SENTINEL,SDEPTH),('populated',files[f'{p}/old-point-half-w{w}.rgba'],files[f'{p}/old-point-half-w{w}.depth'])):
    s=f'{p}/old-no-call-{role}-w{w}';files[s+'.rgba']=a;files[s+'.depth']=z
 need(check(files)['completeRawCount']==640,'pure synthetic complete raw parser')
 bad=[]
 def reject(n,fn):
  try:fn()
  except (AssertionError,KeyError,TypeError,ValueError):bad.append(n)
  else:raise AssertionError('accepted negative '+n)
 flip=lambda b:bytes([b[0]^1])+b[1:]
 k='debug/old-point-half-w1.rgba';e='debug/old-point-half-w1.depth';s='release/old-no-call-sentinel-w4.depth'
 reject('missing',lambda:check({n:b for n,b in files.items()if n!=k}))
 reject('extra',lambda:check({**files,'extra.rgba':files[k]}))
 reject('old-color',lambda:check({**files,k:flip(files[k])}))
 reject('depth',lambda:check({**files,e:flip(files[e])}))
 reject('sentinel-sign',lambda:check({**files,s:flip(files[s])}))
 reject('swap-role',lambda:check({**files,k:files['debug/baked-new-point-half-w1.rgba']}))
 reject('truncated',lambda:check({**files,k:files[k][:-1]}))
 reject('profile-mutate',lambda:check({**files,'release/old-point-half-w4.rgba':flip(files[k])}))
 need(len(bad)==8,'all eight pure tamper negatives')
 print('R97_PUNCTUAL_RAW_PURE_PASS cases=26 old=640 negatives=8 actual_runtime=false')
if __name__=='__main__':
 need(sys.argv[1:]==['--self-test'],'pure self-test only')
 self_test()
