#!/usr/bin/env python3
"""Strict independently computed complete native LUT images and actual creation-seam count."""
import argparse,hashlib,json,math,re,tempfile
from pathlib import Path

PALETTE=((0,255,0),(255,0,0),(0,0,255),(255,255,0),(0,255,255),(255,0,255),(128,64,192),(32,137,225),(17,21,23),(96,160,224))
PERM2=(17,16,2,'perm');RED3=(9,13,3,'red');PERM5=(13,11,5,'perm');ID65=(7,7,65,'id')
# scope, name, width/height/edge/mode, action, intensity, desired create count
ROWS=(
 ('full1','cold-zero',PERM2,'ok',0,0),('full1','cold-nan',PERM2,'InvalidIntensity',None,0),('full1','cold-alias',PERM2,'Aliased',1,0),
 ('full4','cold-zero',PERM2,'ok',0,0),('full4','cold-nan',RED3,'InvalidIntensity',None,0),
 ('full1','first-perm',PERM2,'ok',1,1),('full1','warm-red',RED3,'ok',.5,0),
 ('full4','first-perm',PERM5,'ok',.5,1),('full1','warm-id65',ID65,'ok',.5,0),
 ('full4','warm-red',RED3,'ok',.5,0),('full1','warm-perm',PERM5,'ok',.5,0),
 ('full4','warm-zero',PERM2,'ok',0,0),('full4','warm-alias',PERM2,'Aliased',1,0),
 ('full1','clear-zero',PERM2,'ok',0,0),('full1','clear-perm',PERM2,'ok',1,1),('full1','clear-warm-red',RED3,'ok',.5,0),
 ('full4','other-clear-warm-perm',PERM2,'ok',1,0),
 ('tier1','reject-full',PERM2,'UnsupportedTier',1,0),('tier1','reject-zero',PERM2,'UnsupportedTier',0,0))
PROFILES=(('full1','WebGpuFull',1),('full4','WebGpuFull',4),('tier1','WebGl2Downlevel',1))
TEST='display_lut::r75_pipeline_tests::r75_gpu_display_lut_pipeline_reuse'
ROLES=('source','prefill','reference','output','source-after')
sha=lambda b:hashlib.sha256(b).hexdigest()
def need(ok,msg):
 if not ok:raise AssertionError(msg)
def dec(x):
 v=x/255
 return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
def encc(x):
 x=max(0.,min(1.,x))
 return 255*(12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055)
def literal(shape):
 w,h,_,_=shape
 return bytes(v for i in range(w*h) for v in(*PALETTE[i%len(PALETTE)],i%256))
def oracle(shape,t,src):
 mode=shape[3];out=bytearray();margin=1.
 for i in range(0,len(src),4):
  rgb=tuple(map(dec,src[i:i+3]));r,g,b=rgb;q={'perm':(b,r,g),'red':(1.,0.,0.),'id':rgb}[mode]
  values=[encc(x*(1-t)+y*t)for x,y in zip(rgb,q)]
  margin=min(margin,*(abs(v%1-.5)for v in values));out.extend([*(math.floor(v+.5)for v in values),src[i+3]])
 need(margin>.01,'independent half-code margin')
 return bytes(out),margin
def wanted(row):
 scope,name,shape,action,t,exp=row;src=literal(shape);prefill=bytes([17,19,23,37])*(shape[0]*shape[1])
 ref,margin=oracle(shape,t,src)if action=='ok' else(prefill,None)
 return {'source':src,'prefill':prefill,'reference':ref,'output':ref,'source-after':src},margin
def ordinary():
 return bytes(v for y in range(16) for x in range(16) for v in ((255,0,0,255) if 4<=x<12 and 4<=y<12 else (0,255,0,255)))
def oldcount(row):return int(row[3]=='ok' and row[4]>0)
def marker(row,phase):
 scope,name,shape,act,t,exp=row;w,h,e,_=shape;actual=oldcount(row)if phase=='old'else exp;bad=int(actual!=exp);t='NaN'if t is None else f'{t:g}'
 return f'R75_LUT_PIPELINE_ROW mode={scope} case={name} width={w} height={h} edge={e} intensity={t} result={act} expected={exp} actual={actual} unresolved={bad} rgba_exact=true source_exact=true'
def pure_contract():
 expect={}
 margins=[]
 for row in ROWS:
  files,margin=wanted(row);name='-'.join(row[:2]);need(len(files)==5,'roles')
  if margin is not None:margins.append(margin)
  if row[3]=='ok' and row[4]>0 and row[2][3]!='id':need(files['reference']!=files['source'],'nonvacuous LUT')
  for role,b in files.items():
   key=name+'-'+role+'.rgba';need(key not in expect,'unique file');expect[key]=b
 for mode in('full1','full4'):
  for stage in('before','after'):expect[f'{mode}-ordinary-{stage}.rgba']=ordinary()
 need(len(expect)==99 and len(ROWS)==19 and sum(r[-1]for r in ROWS)==3 and sum(map(oldcount,ROWS))==9 and sum(oldcount(r)!=r[-1]for r in ROWS)==6,'frozen counts')
 need(set(literal(PERM2)[3::4])==set(range(256)),'all alpha')
 return expect,min(margins)
def verify(log,raw_path,phase,exit_code,old=None):
 text=Path(log).read_text();raw=Path(raw_path);expected,margin=pure_contract()
 def markers(k):return re.findall(r'^(?:test '+re.escape(TEST)+r' \.\.\. )?('+k+r'[^\n]*)',text,re.M)
 adapter=markers('R75_LUT_PIPELINE_ADAPTER ');need(len(adapter)==3,'exact adapters')
 for profile,line in zip(PROFILES,adapter):
  mode,tier,samples=profile;need(line.startswith(f'R75_LUT_PIPELINE_ADAPTER mode={mode} tier={tier} samples={samples} AdapterInfo {{') and re.search(r'name: "[^"\n]*llvmpipe[^"\n]*"',line,re.I) and 'backend: Vulkan' in line and 'device_type: Cpu' in line,'genuine expected software Vulkan')
 rows=markers('R75_LUT_PIPELINE_ROW ');need(rows==[marker(r,phase)for r in ROWS],'exact actual ordered rows')
 ords=markers('R75_LUT_PIPELINE_ORDINARY ');need(ords==[f'R75_LUT_PIPELINE_ORDINARY mode={m} stage={s} actual=0 rgba_exact=true red=64 green=192'for s in('before','after')for m in('full1','full4')],'ordinary renders unchanged')
 need(markers('R75_LUT_PIPELINE_CLEAR ')==['R75_LUT_PIPELINE_CLEAR mode=full1 actual=0'],'one clear without creation')
 count,red=(9,6)if phase=='old'else(3,0)
 need(markers('R75_LUT_PIPELINE_DONE ')==[f'R75_LUT_PIPELINE_DONE rows=19 expected=3 actual={count} unresolved={red} raw=99'],'complete actual terminal')
 # Guard demands chronology, not merely each separately grouped grammar.
 events=re.findall(r'^(?:test '+re.escape(TEST)+r' \.\.\. )?(R75_LUT_PIPELINE_(?:ADAPTER|ORDINARY|ROW|CLEAR|DONE) [^\n]*)',text,re.M)
 need(events==[*adapter[:2],*ords[:2],*rows[:13],'R75_LUT_PIPELINE_CLEAR mode=full1 actual=0',*rows[13:17],*ords[2:],adapter[2],*rows[17:],*markers('R75_LUT_PIPELINE_DONE ')],'actual chronology and interleave')
 need('NOT RUN' not in text,'no adapter bypass')
 if phase=='old':
  need(exit_code==101 and re.search(r'assertion `left == right` failed: R75 repeated native LUT pipeline creation\s+left: 6\s+right: 0',text) and re.search(r'test result: FAILED\. 0 passed; 1 failed; 0 ignored;',text),'only intended actual old terminal mismatch')
  need(len(re.findall(r'panicked at',text))==1,'only intended panic')
 else:need(exit_code==0 and 'panicked at' not in text and re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored;',text),'actual corrected runtime exit')
 need(raw.is_dir() and not raw.is_symlink() and {x.name for x in raw.iterdir()}==set(expected),'exact 99 raw inventory')
 digest={}
 for n,want in sorted(expected.items()):
  p=raw/n;need(p.is_file()and not p.is_symlink(),'safe raw file');b=p.read_bytes();need(b==want,'complete literal RGBA '+n);digest[n]={'bytes':len(b),'sha256':sha(b)}
 if old is not None:
  need(phase=='corrected' and old['verified'] and old['phase']=='old' and old['actualCreations']==9 and old['unresolved']==6 and old['raw']==digest,'immutable actual old full raw exact')
 return {'verified':True,'phase':phase,'exit':exit_code,'actualCreations':count,'expectedCreations':3,'unresolved':red,'rows':19,'changedCreationRows':6,'healthyCreationRows':13,'rawCount':99,'raw':digest,'profiles':adapter,'ordinaryCount':4,'minIndependentHalfCodeMargin':margin,'oldFullRawExact':old is not None,'actualLogSHA256':sha(Path(log).read_bytes()),'qualification':'actual returned device API create_compute_pipeline calls, not driver compilation, residency or timing. Full raw independently computed exact and native software Vulkan only.'}

def synthetic_log(phase):
 # Explicitly only self-test the parser. Never pass these synthetic rows to
 # the actual old/new admission pipeline or manufacture real adapter evidence.
 a=[f'R75_LUT_PIPELINE_ADAPTER mode={m} tier={t} samples={s} AdapterInfo {{ name: "llvmpipe SYNTHETIC", backend: Vulkan, device_type: Cpu }}'for m,t,s in PROFILES]
 o=[f'R75_LUT_PIPELINE_ORDINARY mode={m} stage={st} actual=0 rgba_exact=true red=64 green=192'for st in('before','after')for m in('full1','full4')]
 r=[marker(x,phase)for x in ROWS];count,red=(9,6)if phase=='old'else(3,0)
 e=[*a[:2],*o[:2],*r[:13],'R75_LUT_PIPELINE_CLEAR mode=full1 actual=0',*r[13:17],*o[2:],a[2],*r[17:],f'R75_LUT_PIPELINE_DONE rows=19 expected=3 actual={count} unresolved={red} raw=99']
 if phase=='old':e+=["thread 'SYNTHETIC' panicked at x:1:1:",'assertion `left == right` failed: R75 repeated native LUT pipeline creation','  left: 6',' right: 0','test result: FAILED. 0 passed; 1 failed; 0 ignored;']
 else:e+=['test result: ok. 1 passed; 0 failed; 0 ignored;']
 return '\n'.join(e)+'\n'
def selftest():
 raw,margin=pure_contract()
 with tempfile.TemporaryDirectory()as t:
  p=Path(t);d=p/'raw';d.mkdir()
  for n,b in raw.items():(d/n).write_bytes(b)
  l=p/'old.log';l.write_text(synthetic_log('old'));old=verify(l,d,'old',101)
  n=p/'new.log';n.write_text(synthetic_log('corrected'));verify(n,d,'corrected',0,old)
  bad=0
  def reject(fn):
   nonlocal bad
   try:fn()
   except AssertionError:bad+=1
   else:raise AssertionError('malformed synthetic control accepted')
  orig=l.read_text()
  for changed in (orig.replace('actual=9 unresolved=6','actual=8 unresolved=6'),orig.replace('llvmpipe SYNTHETIC','CUDA SYNTHETIC',1),orig.replace('R75_LUT_PIPELINE_CLEAR mode=full1 actual=0','R75_LUT_PIPELINE_CLEAR mode=full4 actual=0'),orig.replace('expected=0 actual=1 unresolved=1','expected=0 actual=0 unresolved=0',1),orig.replace('left: 6','left: 5')):
   l.write_text(changed);reject(lambda:verify(l,d,'old',101))
  l.write_text(orig);reject(lambda:verify(l,d,'old',0))
  k=next(iter(raw));f=d/k;b=f.read_bytes();f.write_bytes(bytes([b[0]^1])+b[1:]);reject(lambda:verify(l,d,'old',101));f.write_bytes(b)
  (d/'unexpected.rgba').write_bytes(b);reject(lambda:verify(l,d,'old',101));(d/'unexpected.rgba').unlink()
  old['raw']=dict(old['raw']);old['raw'][k]={'bytes':len(b),'sha256':'0'*64};reject(lambda:verify(n,d,'corrected',0,old))
  need(bad==9,'synthetic negative inventory')
 return {'pure_only':True,'synthetic_positive':2,'synthetic_rejected':bad,'rawCount':99,'oldCreations':9,'desiredCreations':3,'expectedOldUnresolved':6,'minHalfCodeMargin':margin}
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--phase',choices=('old','corrected'));p.add_argument('--log');p.add_argument('--raw');p.add_argument('--exit',type=int);p.add_argument('--old-receipt');p.add_argument('--out');a=p.parse_args()
 if a.self_test:print(json.dumps(selftest(),sort_keys=True));return
 need(a.phase and a.log and a.raw and a.exit is not None and a.out,'actual inputs required')
 old=json.loads(Path(a.old_receipt).read_bytes())if a.old_receipt else None
 q=verify(a.log,a.raw,a.phase,a.exit,old);need(a.phase=='old' or old is not None,'prior actual old receipt required')
 out=Path(a.out);need(not out.exists(),'fresh receipt');out.write_text(json.dumps(q,sort_keys=True,indent=2)+'\n')
 print(f"PASS R75 {a.phase} rows=19 actualCreations={q['actualCreations']} expected=3 unresolved={q['unresolved']} raw=99 sha256={sha(out.read_bytes())}")
if __name__=='__main__':main()
