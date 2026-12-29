#!/usr/bin/env python3
"""Independently verify complete real raw attachments when supplied; self-test is modeled only."""
import argparse, hashlib, json, math, re, struct
from pathlib import Path
import oracle
H=lambda b:hashlib.sha256(b).hexdigest()
DENIALS=['ordinal','duplicate','request-cap']+[f'{k}-{n}' for n in ('nan','inf','negative','high') for k in ('color','strength')]+[f'shininess-{n}'for n in ('nan','inf','negative','zero','below','high')]+'''physical unlit metallic blend alpha-mask double-sided transmission clearcoat anisotropy sheen iridescence emission base-map normal-map mr-map ao-map emission-map matcap reflected selected caster lines morph skin-stream active-skin vertex-alpha zero-normal opposed-normal-chart ambient point light-count radiance sun-radiance shadow-pass taa tone-map frame-first hidden-invalid late-invalid'''.split()
assert len(DENIALS)==56 and len(DENIALS)==len(set(DENIALS))
CASES=oracle.CASES;PROFILES=('debug','release');WORKERS=(1,4)
SENTINEL_RGBA=bytes([37,19,71,43])*4096;SENTINEL_DEPTH=struct.pack('<I',0x7fc02345)*4096
EXPECTED=Path(__file__).with_name('expected.json')
def roles(mode):
 for c in CASES:
  yield 'old-'+c,c,False
  if c!='perspective':yield 'baked-'+c,c,True
 if mode=='corrected':
  for c in CASES:yield 'desired-'+c,c,True
  yield 'desired-empty','front-phong',False
  yield 'atomic-sentinel',None,None
def markers(mode):
 out=[]
 for w in WORKERS:
  out.extend(f'R94_CLASSIC_LEGACY case={c} workers={w} old_baked_raw=exact' for c in CASES)
 if mode=='corrected':
  for w in WORKERS:
   out.extend(f'R94_CLASSIC_DESIRED case={c} workers={w} lighting_depth_queries=exact' for c in (*CASES,'empty'))
  for name in DENIALS:
   out.extend(f'R94_CLASSIC_DENIAL case={name} workers={w} typed=exact atomic=exact' for w in WORKERS)
  out.extend(f'R94_CLASSIC_ATOMIC workers={w} target=exact' for w in WORKERS)
 return out
def names(mode):return {f'{p}/{role}-w{w}.{ext}'for p in PROFILES for role,_,_ in roles(mode)for w in WORKERS for ext in ('rgba','depth')}
def check(mode,files):
 expected=json.loads(EXPECTED.read_bytes());assert expected==oracle.expected();assert expected['minimumHalfCodeMargin'][0]>.008
 assert set(files)==names(mode) and len(files)==(456 if mode=='old' else 704)
 rows={};maximum=0.;pairs={}
 for role,c,target in roles(mode):
  if c is None: ref,depth=SENTINEL_RGBA,SENTINEL_DEPTH
  else:ref,depth,_,_=oracle.raw(c,target)
  reference=None
  for p in PROFILES:
   for w in WORKERS:
    key=f'{p}/{role}-w{w}';rgba=files[key+'.rgba'];rawd=files[key+'.depth']
    assert len(rgba)==len(rawd)==16384 and rgba==ref,(key,'complete RGBA')
    if c is None:assert rawd==depth
    else:
     for idx,(actual,want)in enumerate(zip(struct.iter_unpack('<f',rawd),struct.iter_unpack('<f',depth),strict=True)):
      a,b=actual[0],want[0];assert math.isfinite(a)
      if b==1.:assert rawd[idx*4:idx*4+4]==depth[idx*4:idx*4+4],(key,idx,'clear depth')
      else:assert abs(a-b)<=2e-6,(key,idx,a,b);maximum=max(maximum,abs(a-b))
    if reference is None:reference=(rgba,rawd)
    else:assert reference==(rgba,rawd),(key,'profile/worker literal')
    rows[key+'.rgba']={'bytes':len(rgba),'sha256':H(rgba)};rows[key+'.depth']={'bytes':len(rawd),'sha256':H(rawd)}
  pairs[role]=reference
 for c in CASES:
  if c!='perspective':assert pairs['old-'+c][1]==pairs['baked-'+c][1]
  if mode=='corrected':
   assert pairs['old-'+c][1]==pairs['desired-'+c][1]
   if c!='perspective':assert pairs['baked-'+c]==pairs['desired-'+c]
  # An unaffected right panel remains literal, not just the center pixel.
  if c!='two-bindings':
   target=('desired-'if mode=='corrected'else'baked-')+c
   if target in pairs:
    for y in range(64):assert pairs['old-'+c][0][(y*64+32)*4:(y+1)*64*4]==pairs[target][0][(y*64+32)*4:(y+1)*64*4]
 if mode=='corrected':
  assert pairs['desired-empty']==pairs['old-front-phong']
  assert pairs['desired-lambert']==pairs['desired-zero-strength']==pairs['desired-signed-zero']
  assert pairs['desired-front-phong']==pairs['desired-vertex-color']
  assert pairs['desired-tilted'][0]==pairs['desired-rotated'][0]==pairs['desired-nonuniform'][0]
  assert pairs['desired-zero-f0-grazing'][0]!=pairs['desired-grazing-lambert'][0]
  assert pairs['desired-exponent-one'][0]!=pairs['desired-exponent-128'][0] and pairs['desired-tail-eight'][0]!=pairs['desired-tail-128'][0]
  for c in ('hidden','backlit','horizon','no-light'):assert pairs['old-'+c]==pairs['desired-'+c]
 return {'mode':mode,'completeRawCount':len(rows),'completeRawBytes':sum(v['bytes']for v in rows.values()),'maximumAnalyticDepthDifference':maximum,'expectedMarkerCountPerProfile':len(markers(mode)),'literalProfilesWorkers':True,'raw':rows}
def synthetic(mode):
 result={}
 for role,c,target in roles(mode):
  a,b=(SENTINEL_RGBA,SENTINEL_DEPTH)if c is None else oracle.raw(c,target)[:2]
  for p in PROFILES:
   for w in WORKERS:
    result[f'{p}/{role}-w{w}.rgba']=a;result[f'{p}/{role}-w{w}.depth']=b
 return result
def self_test():
 for mode in ('old','corrected'):
  f=synthetic(mode);x=check(mode,f);assert len(f)==x['completeRawCount'];assert x['maximumAnalyticDepthDifference']==0.
  keys=sorted(f);first=keys[0];bad=dict(f);bad.pop(first)
  for tampered in (bad,{**f,'debug/unmodeled-w1.rgba':b'\0'}, {**f,first:bytes([f[first][0]^1])+f[first][1:]}, {**f,'debug/old-front-phong-w1.depth':b'\0'*16384}):
   try:check(mode,tampered)
   except AssertionError:pass
   else:raise AssertionError('malformed modeled raw accepted')
 assert len(markers('old'))==58 and len(markers('corrected'))==232
 print('R94_CLASSIC_PURE_ORACLE_PASS panels=29 old=456 corrected=704 negative=8 actual_runtime=false')
def main():
 parser=argparse.ArgumentParser();parser.add_argument('mode',choices=('old','corrected'),nargs='?');parser.add_argument('raw',type=Path,nargs='?');parser.add_argument('--self-test',action='store_true');args=parser.parse_args()
 if args.self_test:assert args.mode is None and args.raw is None;self_test();return
 assert args.mode and args.raw and args.raw.is_dir()
 files={p.relative_to(args.raw).as_posix():p.read_bytes()for p in args.raw.rglob('*')if p.is_file()and not p.is_symlink()};assert all(not p.is_symlink()for p in args.raw.rglob('*'))
 print(json.dumps(check(args.mode,files),sort_keys=True,indent=2))
if __name__=='__main__':main()
