#!/usr/bin/env python3
"""Independent R103 actual software Vulkan splat OLD/desired queue and RGBA evidence."""
import argparse, hashlib, json, pathlib, re, struct
P=argparse.ArgumentParser();P.add_argument('--evidence',required=True,type=pathlib.Path);P.add_argument('--expect',choices=['old','desired'],required=True);P.add_argument('--exit',required=True,type=int);P.add_argument('--receipt',required=True,type=pathlib.Path);a=P.parse_args()
def need(v,why):
 if not v:raise AssertionError(why)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
N=43690;ROW=48;C=2097152
# Independent literal phase plan (not parsed from implementation or Rust tests).
PHS=[
 ('cold',N,C,0,N*ROW),('warm',N,C,0,0),('camera-only',N,C,0,0),
 ('active-edit',N,C,17*ROW,ROW),('equal-depth-reorder',N,C,0,2*ROW),
 ('shrink',N//2,C,0,0),('regrow',N,C,N//2*ROW,(N-N//2)*ROW),('warm-grown',N,C,0,0),
 ('empty',0,C,0,0),('restore',N,C,0,N*ROW),('portable-warm',N,C,0,0),
 ('typed-abort',N,C,0,ROW),('typed-recovery',N,C,0,N*ROW),('typed-warm',N,C,0,0),
 ('backend-abort',N,C,ROW,ROW),('backend-recovery',N,C,0,N*ROW),('backend-warm',N,C,0,0),
 ('clear-cache',N,C,0,N*ROW),('clear-warm',N,C,0,0),('over-cap',N+1,2*C,0,(N+1)*ROW),
 ('over-cap-repeat',N+1,2*C,0,(N+1)*ROW),('below-cap',N,2*C,0,N*ROW),('final-warm',N,2*C,0,0)]
def row(i):
 if i==0:x,y,rgb=-.5,0.,(1.,0.,0.)
 elif i==1:x,y,rgb=-.5,0.,(0.,0.,1.)
 elif i==17:x,y,rgb=.5,.5,(0.,1.,0.)
 else:x,y,rgb=8+(i%32)/32.,0.,((i%64)/64.,((i//64)%64)/64.,.25)
 return [x,y,.5,8.,.25,0.,.25,.75,*rgb,1.]
def pack(rows):return b''.join(struct.pack('<12f',*r)for r in rows)
def pixel(b,x,y):i=(64*y+x)*4;return b[i:i+4]
BLACK=bytes([0,0,0,255]);old=a.expect=='old'
m=json.loads((a.evidence/'metadata.json').read_bytes())
need(m['parent']=='ac966eebf065259d76d2672d8a2316fd93d3de56' and m['baseTree']=='45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096' and re.fullmatch('[0-9a-f]{40}',m['tree']),'exact base identity')
l=(a.evidence/'actual.log').read_bytes();s=l.decode();lines=s.splitlines();rows=[l[l.index('R103_SPLAT_'):]for l in lines if 'R103_SPLAT_' in l]
def one(s):need(rows.count(s)==1,s)
need((a.exit==101 and s.count('R103 redundant native Full Gaussian splat queue writes after all healthy actual controls')==1 and re.search(r'left: 30\s+right: 0',s) and 'test result: FAILED. 0 passed; 1 failed;' in s) if old else (a.exit==0 and 'test result: ok. 1 passed; 0 failed;' in s),'actual terminal named expectation')
need(s.count('running 1 test')==1 and len(re.findall(r'thread .* panicked at',s))==int(old) and 'could not compile' not in s and 'NOT RUN:' not in s,'isolated real test, no skip or unrelated panic')
d=a.evidence/'raw';files={};reports={}
def get(mode,name,role,kind):
 n=f'{mode}-{name}-{role}.{kind}';f=d/n
 need(f.is_file() and not f.is_symlink() and n not in files,('unique raw',n));b=f.read_bytes();files[n]=pin(b);return b
def trace(mode,name,role,b,off,cap,img,drawn):
 one(f'R103_SPLAT_ROW mode={mode} phase={name} role={role} calls={int(bool(b))} offset={off} bytes={len(b)} capacity={cap} image={str(img).lower()} draws={int(bool(drawn))}')
 if drawn:one(f'R103_SPLAT_DRAW mode={mode} phase={name} role={role} indices=0..6 instances=0..{drawn}')
def image(b,n):
 need(len(b)==64*64*4 and pixel(b,2,2)==BLACK,'actual image shape/background')
 k=sum(b[i:i+4]!=BLACK for i in range(0,len(b),4));need(k>n if n else k==0,'actual pixel coverage')
for mode,samples in [('full1',1),('full4',4)]:
 for role in ['candidate','reference']:
  v=[r for r in rows if r.startswith(f'R103_SPLAT_ADAPTER mode={mode} role={role} ')]
  need(len(v)==1 and f'tier=WebGpuFull samples={samples} ' in v[0] and 'llvmpipe' in v[0].lower() and 'device_type: Cpu' in v[0] and 'backend: Vulkan' in v[0],'real negotiated software Full')
 authored=[row(i)for i in range(N+1)];replay=None;cap0=0;previous=None;calls=total=refbytes=unresolved=0
 for name,n,cap,off,w in PHS:
  if name=='active-edit':authored[17][0]=.25
  if name=='equal-depth-reorder':authored[0],authored[1]=authored[1],authored[0]
  if name=='typed-abort':authored[0][0]=-.25
  if name=='backend-abort':authored[1][9]=.5
  table=pack(authored[:n]);ref=get(mode,name,'reference','upload');cand=get(mode,name,'candidate','upload')
  o,k=(0,len(table)) if old else (off,w)
  need(ref==table and cand==table[o:o+k] and len(cand)==k,'independent literal ABI and actual selected span')
  if cap!=cap0:cap0=cap;replay=bytearray([205])*cap;need(o==0 and len(cand)==len(table),'allocation replacement initialized')
  replay[o:o+k]=cand;need(replay[:len(table)]==table,'actual active prefix replay')
  rb=get(mode,name,'reference','rgba');image(rb,60 if n else 0)
  aborted=name in ('typed-abort','backend-abort')
  if not aborted:
   need(get(mode,name,'candidate','rgba')==rb,'exact same-run cold reference image')
  if name=='cold':
   p=pixel(rb,16,32);need(p[2]>p[0]>0 and pixel(rb,48,16)[1]>0,'cold color order and position')
  if name=='camera-only':need(rb==previous,'projected camera invariant')
  if name=='active-edit':
   need(pixel(previous,48,16)[1]>pixel(rb,48,16)[1] and pixel(rb,40,16)[1]>pixel(previous,40,16)[1],'active edit moved green')
  if name=='equal-depth-reorder':
   p=pixel(previous,16,32);q=pixel(rb,16,32);need(p[2]>p[0] and q[0]>q[2],'equal-depth order witness')
  if aborted:
   one(f'R103_SPLAT_ABORT mode={mode} phase={name} actual_write=true draws=0')
  if name=='portable-warm':
   need(get(mode,'portable-denial','candidate','upload')==b'','portable denied before write')
   one(f'R103_SPLAT_PORTABLE mode={mode} writes=0 draws=0 typed=true')
  trace(mode,name,'candidate',cand,o,cap,not aborted,n if not aborted else 0);trace(mode,name,'reference',ref,0,cap,True,n)
  calls+=k>0;total+=k;refbytes+=len(ref);unresolved+=(o,k)!=(off,w);previous=rb
 need((calls,total,refbytes,unresolved)==((22,45088176,45088176,14) if old else (13,17825856,45088176,0)),'projected per-mode exact totals')
 prior_img=prior_table=None
 for name,w in [('raw-cold',96),('raw-warm',0),('raw-camera',96)]:
  ref=get(mode,name,'reference','upload');cand=get(mode,name,'candidate','upload');need(len(ref)==96 and cand==(ref if old or w else b''),'actual raw span')
  rimg=get(mode,name,'reference','rgba');image(rimg,8)
  need(get(mode,name,'candidate','rgba')==rimg,'raw candidate/cold exact pixels')
  if name=='raw-warm':need(ref==prior_table and rimg==prior_img,'raw repeat exact')
  if name=='raw-camera':need(ref!=prior_table and rimg!=prior_img,'raw camera actual changed')
  trace(mode,name,'candidate',cand,0,2*C,True,2);trace(mode,name,'reference',ref,0,2*C,True,2)
  prior_table,prior_img=ref,rimg
 unresolved+=int(old)
 one(f'R103_SPLAT_MODE mode={mode} projected_phases=23 raw_phases=3 projected_calls={calls} projected_bytes={total} projected_reference_bytes={refbytes} unresolved={unresolved}')
 reports[mode]={'projectedCalls':calls,'projectedBytes':total,'projectedReferenceBytes':refbytes,'unresolved':unresolved}
v=[r for r in rows if r.startswith('R103_SPLAT_ADAPTER mode=downlevel1 role=candidate ')]
need(len(v)==1 and 'tier=WebGl2Downlevel samples=1' in v[0] and 'llvmpipe' in v[0].lower() and 'backend: Vulkan' in v[0],'native downlevel positive')
prev=None
for name in ['cold','repeat']:
 b=get('downlevel1',name,'candidate','upload');need(b==pack([row(0),row(17)]),'unchanged Tier1 full write')
 im=get('downlevel1',name,'candidate','rgba');image(im,60)
 if prev is not None:need(im==prev,'Tier1 repeat actual image')
 trace('downlevel1',name,'candidate',b,0,256,True,2);prev=im
one(f'R103_SPLAT_DONE phase={"legacy" if old else "desired"} modes=2 downlevel=2 targets=30 unresolved={30 if old else 0}')
need(len(files)==210 and set(files)=={f.name for f in d.iterdir()},'exact original 210 raw files')
need(len(rows)==218 and sum(x.startswith('R103_SPLAT_ROW ')for x in rows)==106 and sum(x.startswith('R103_SPLAT_DRAW ')for x in rows)==98,'exact trace inventory')
out={'classification':'strict_actual_old_red' if old else 'strict_corrected_actual','source':m,'rawFiles':files,'traceRows':len(rows),'log':pin(l),'modes':reports,'scope':'actual software Vulkan llvmpipe native Full1/Full4 and native downlevel; no physical GPU speed/VRAM claim'}
a.receipt.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print(out['classification'],len(files),'actual raw files,',len(rows),'actual trace rows')
