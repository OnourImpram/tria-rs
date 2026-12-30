#!/usr/bin/env python3
"""Pure current complete RGBA/depth observer; archived old guard stays literal."""
import hashlib,json,pathlib,sys
import oracle,old_raw_guard
P=pathlib.Path(__file__).resolve().parent
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:dict(bytes=len(b),sha256=H(b))
PROFILES=('debug','release');WORKERS=(1,4)
DENIALS=[
 'point-ordinal','spot-ordinal','point-duplicate','spot-duplicate','request-cap','rig-point-cap','rig-spot-cap',
 *[f'{kind}-{name}'for name in ('negative-range','nan-range','infinite-range','bounded-range')for kind in ('point','spot')],
 *[f'{kind}-{name}'for name in ('nan-position','inf-position','bounded-position')for kind in ('point','spot')],
 *[f'{kind}-{name}'for name in ('negative-color','nan-color','inf-color','negative-intensity','nan-intensity','inf-intensity','radiance-bound','radiance-overflow')for kind in ('point','spot')],
 'zero-direction','nan-direction','inf-direction','bounded-direction',
 'negative-inner','negative-outer','equal-cone','reverse-cone','too-wide-cone','narrow-cosine-interval','nan-inner','inf-outer',
 'late-selected','unbound-malformed','draw-cap','vertex-cap','index-cap',
 'physical','toon','normal','depth','blend','alpha','mask','transmission','coat','sheen','iridescence','anisotropy',
 'base-texture','normal-texture','mr-texture','ao-texture','emission-texture','matcap','emissive-bound',
 'reflected-model','morph-state','caster','hidden-unsupported','vertex-alpha',
 'world-bound','near-outside','far-outside','behind-eye','zero-normal','normal-bound',
 'ambient','hemisphere','rect','fog','tone-map','exposure','taa','bloom','jitter','incoherent-eye','point-shadow','spot-shadow','shadow-pass','frame-first'
]
assert len(DENIALS)==len(set(DENIALS))==98
def need(v,why):
 if not v:raise AssertionError(why)
def markers():
 legacy=old_raw_guard.markers()
 desired=[f'R97_PUNCTUAL_DESIRED case={n} workers={w} light_color_depth_queries=exact'for w in WORKERS for n in [*oracle.CASES,'empty-mixed']]
 atomic=[f'R97_PUNCTUAL_DENIAL case={n} workers={w} typed=exact atomic_two_targets=exact'for n in DENIALS for w in WORKERS]+[f'R97_PUNCTUAL_ATOMIC workers={w} raw_two_targets=exact'for w in WORKERS]
 assert [len(legacy),len(desired),len(atomic)]==[54,54,198]
 return legacy,desired,atomic
def expected_pins():
 d=old_raw_guard.expected();out=dict(old_raw_guard.make_expected())
 for p in PROFILES:
  for w in WORKERS:
   for n in oracle.CASES:
    row=d['cases'][n];k=f'{p}/desired-{n}-w{w}'
    out[k+'.rgba']=row['desired'];out[k+'.depth']=row['depth']
   for stem,ref in [('desired-empty-mixed','emptyMixed'),('desired-atomic-sentinel','nonCalledSentinel'),('desired-atomic-populated','nonCalledPopulated')]:
    for ext in ('rgba','depth'):out[f'{p}/{stem}-w{w}.{ext}']=d[ref][ext]
 need(len(out)==872 and all(v['bytes']==16384 for v in out.values()),'whole 872 own expected raw attachments')
 return out
def check(files):
 want=expected_pins();oldpins=old_raw_guard.make_expected()
 need(set(files)==set(want),'complete exact own corrected raw paths')
 observed=old_raw_guard.check({n:files[n]for n in oldpins})
 pins={n:pin(v)for n,v in sorted(files.items())}
 need(pins==want,'all whole current RGBA/depth expected hashes')
 gaps={}
 for n in oracle.CASES:
  first=None
  for p in PROFILES:
   for w in WORKERS:
    read=lambda role,ext:files[f'{p}/{role}-{n}-w{w}.{ext}']
    desired=read('desired','rgba');depth=read('desired','depth');old=read('old','rgba')
    need((desired,depth)==(read('baked-new','rgba'),read('baked-new','depth')) and depth==read('old','depth'),'actual desired literal independent authored baked reference, original depth')
    gap=sum(old[i:i+4]!=desired[i:i+4]for i in range(0,len(old),4));need(gap==observed['caseChangedPixels'][n],'exact current old-vs-desired full changed pixel count')
    pair=(desired,depth)
    if first is None:first=pair
    else:need(pair==first,'literal both profiles and workers')
  gaps[n]=gap
 for p in PROFILES:
  for w in WORKERS:
   b=lambda role,ext:files[f'{p}/{role}-w{w}.{ext}']
   need(b('desired-empty-mixed','rgba')==files[f'{p}/old-mixed-w{w}.rgba'] and b('desired-empty-mixed','depth')==files[f'{p}/old-mixed-w{w}.depth'],'empty request exact ordinary mixed')
   for name in ('sentinel','populated'):
    need(all(b('desired-atomic-'+name,ext)==b('old-no-call-'+name,ext)for ext in ('rgba','depth')),'actual typed atomic raw literal old no-call baseline')
 return {'completeRawCount':len(pins),'completeRawBytes':sum(v['bytes']for v in pins.values()),'oldRawCount':640,'newRawCount':232,'expectedMarkersPerProfile':306,'literalWorkersProfiles':True,'exactIndependentWholeRgbaDepth':True,'actualDesiredOldGapCases':sum(v>0 for v in gaps.values()),'actualDesiredNeutralCases':sum(v==0 for v in gaps.values()),'caseChangedPixels':gaps,'typedDenialLabelsPerWorker':98,'typedMarkerRowsPerProfile':196,'typedMarkerRowsBothProfiles':392,'typedTargetAttemptsPerProfile':392,'finalAtomicTargetAttemptsPerProfile':4,'oldNoCallPairsDistinct':8,'raw':pins}
def self_test():
 files={}
 for p in PROFILES:
  for w in WORKERS:
   for n in oracle.CASES:
    c=oracle.config(n);a,z,_,_=oracle.render(c,False);b,d,_,_=oracle.render(c,True);need(z==d,'pure expected equal depth')
    for role,img in (('old',a),('baked-old',a),('baked-new',b),('desired',b)):
     k=f'{p}/{role}-{n}-w{w}';files[k+'.rgba']=img;files[k+'.depth']=z
   for role,a,z in (('sentinel',old_raw_guard.SENTINEL,old_raw_guard.SDEPTH),('populated',files[f'{p}/old-point-half-w{w}.rgba'],files[f'{p}/old-point-half-w{w}.depth'])):
    for kind in ('old-no-call','desired-atomic'):
     k=f'{p}/{kind}-{role}-w{w}';files[k+'.rgba']=a;files[k+'.depth']=z
   for ext in ('rgba','depth'):files[f'{p}/desired-empty-mixed-w{w}.{ext}']=files[f'{p}/old-mixed-w{w}.{ext}']
 need(check(files)['completeRawCount']==872,'pure expected complete parser')
 bad=[]
 def reject(n,fn):
  try:fn()
  except (AssertionError,KeyError,ValueError,TypeError):bad.append(n)
  else:raise AssertionError('accepted negative '+n)
 flip=lambda b:bytes([b[0]^1])+b[1:]
 k='debug/desired-point-half-w1.rgba';old='debug/old-point-half-w1.rgba';depth='debug/desired-point-half-w1.depth';atomic='release/desired-atomic-sentinel-w4.depth';empty='debug/desired-empty-mixed-w1.rgba'
 reject('missing',lambda:check({n:b for n,b in files.items()if n!=k}))
 reject('extra',lambda:check({**files,'extra.rgba':files[k]}))
 reject('new-actual',lambda:check({**files,k:flip(files[k])}))
 reject('prior-old',lambda:check({**files,old:flip(files[old])}))
 reject('depth',lambda:check({**files,depth:flip(files[depth])}))
 reject('swap-old-for-desired',lambda:check({**files,k:files[old]}))
 reject('wrong-empty',lambda:check({**files,empty:flip(files[empty])}))
 reject('atomic-sign',lambda:check({**files,atomic:flip(files[atomic])}))
 reject('truncated',lambda:check({**files,k:files[k][:-1]}))
 reject('profile-mutate',lambda:check({**files,'release/desired-point-half-w4.rgba':flip(files[k])}))
 need(len(bad)==10,'all ten pure tamper negatives')
 print('R97_PUNCTUAL_CORRECTED_RAW_PURE_PASS cases=26 old=640 corrected=872 negatives=10 actual_runtime=false')
if __name__=='__main__':
 if sys.argv[1:]==['--self-test']:self_test()
 else:raise SystemExit('only pure --self-test')
