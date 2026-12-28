#!/usr/bin/env python3
"""R88 V1 palette observation only; validates complete actual data, never old admission."""
import argparse,collections,hashlib,json,re
from pathlib import Path
if not __debug__:raise RuntimeError("strict assertions required")
H=lambda b:hashlib.sha256(b).hexdigest()
S=(64,64)
CHARTS=(
 ("clear-empty",S,None,None),("aligned-red",S,(8,8,56,56),None),
 ("far-before-near",S,(16,16,48,48),(4,4,60,60)),("near-before-far",S,(16,16,48,48),(4,4,60,60)),
 ("complement-left",S,(16,16,32.5,48),(8,8,56,56)),("complement-right",S,(32.5,16,48,48),(8,8,56,56)),
 ("near-clear-edge",S,(16,16,31.5,48),None),("far-clear-edge",S,None,(16,16,48,32.5)),
 ("odd-wide",(65,33),(16.25,8.25,48.75,24.75),None),("odd-small",(17,9),(4.25,2.25,12.75,6.75),None),
 ("near-plane",S,(16,16,48,48),None),("far-plane",S,None,None),
 ("hidden-near",S,None,(4,4,60,60)),("reflected",S,(16,16,48,48),None),
)
ANCHORS={
 "clear-empty":"3d558540e8c59a9e6915aaa700c8d714c8927167920bf0bcf84c4ece2589f368",
 "aligned-red":"fa724d4816084d39c4e1a7c06e8e648bc3b17423a6c9e956e8ddc29318b95a48",
 "far-before-near":"3ca231a5451ddaf09fca0bac69292fb7c23345696d2b7198c3e6853497b6c0dc",
 "near-before-far":"3ca231a5451ddaf09fca0bac69292fb7c23345696d2b7198c3e6853497b6c0dc",
}
ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
def cover(r,x,y):
 if r is None:return 0
 l,t,bottom_x,bottom_y=r
 if x+1<=l or x>=bottom_x or y+1<=t or y>=bottom_y:return 0
 if x>=l and y>=t and x+1<=bottom_x and y+1<=bottom_y:return 2
 return 1
def histogram(b):return dict(sorted(collections.Counter(b[i:i+4].hex() for i in range(0,len(b),4)).items()))
p=argparse.ArgumentParser();p.add_argument("--raw",type=Path,required=True);p.add_argument("--runtime-log",type=Path,required=True);p.add_argument("--runtime-exit",type=int,required=True);a=p.parse_args()
assert a.runtime_exit==0
s=a.runtime_log.read_text();lines=s.splitlines()
assert [x for x in lines if x.startswith("R88_ADAPTER ") ]==["R88_ADAPTER mode=diagnostic-full4 samples=4 info="+ADAPTER]
assert sum(x=="test r88_palette_observe_only ... ok" for x in lines)==1
assert len(re.findall(r'(?m)^test result: ok\. 1 passed; 0 failed;.*$',s))==1
events=[f"R88_PALETTE_OBSERVE_CHART name={n} w={w} h={h} ordinary_repeat_exact=true" for n,(w,h),_,_ in CHARTS]
events += [f"R88_PALETTE_OBSERVE_CALIBRATION k={k} input={('0','0.25','0.5','0.75','1')[k]} w=64 h=64 ordinary_repeat_exact=true" for k in range(5)]
events += ["R88_PALETTE_OBSERVE_TERMINAL charts=14 calibrations=5 real_ordinary_raw=38 no_new_depth=true diagnostic_only=true"]
assert [x for x in lines if x.startswith("R88_PALETTE_OBSERVE_")]==events
assert not any(x.startswith("R88_TERMINAL ") for x in lines)
sizes={n:sz for n,sz,_,_ in CHARTS}|{f"calibration-{k}":S for k in range(5)}
want={f"diagnostic-full4/{n}-{r}.rgba":w*h*4 for n,(w,h) in sizes.items() for r in ("ordinary","repeat-ordinary")}
actual={f.relative_to(a.raw).as_posix():f for f in a.raw.rglob("*") if f.is_file()}
assert set(actual)==set(want) and len(want)==38 and all(not f.is_symlink() for f in actual.values())
members={};primary={};anchors=0
for n,(w,h) in sizes.items():
 x=[f"diagnostic-full4/{n}-{r}.rgba" for r in ("ordinary","repeat-ordinary")]
 bb=[actual[f].read_bytes() for f in x]
 assert bb[0]==bb[1],n
 for f,b in zip(x,bb):
  assert len(b)==want[f]
  members[f]={"bytes":len(b),"sha256":H(b)}
  if n in ANCHORS:
   assert H(b)==ANCHORS[n]
   anchors+=1
 primary[n]=bb[0]
assert anchors==8
# No proposed palette or numerical tolerance. Record actual full color codes,
# expected geometric endpoint discrepancies, and edge codes; diagnosis only.
charts={}
for n,(w,h),r,b in CHARTS:
 raw=primary[n];definite=collections.Counter();edge=collections.Counter();wrong=collections.Counter()
 for y in range(h):
  for x in range(w):
   i=(y*w+x)*4;p=raw[i:i+4];cr=cover(r,x,y);cb=cover(b,x,y)
   ref=bytes((255,0,0,255)) if cr==2 else bytes((0,0,255,255)) if cr==0 and cb==2 else bytes((0,255,0,255)) if cr==0 and cb==0 else None
   if ref is not None:
    definite[p.hex()]+=1
    if p!=ref:wrong[ref.hex()+":"+p.hex()]+=1
   else:edge[p.hex()]+=1
 charts[n]={"histogram":histogram(raw),"definiteHistogram":dict(sorted(definite.items())),"definiteUnexpected":dict(sorted(wrong.items())),"geometricEdgeHistogram":dict(sorted(edge.items()))}
cal={n:histogram(primary[n]) for n in sizes if n.startswith('calibration-')}
pairs=[]
for y in range(16,48):
 i=(y*64+32)*4;pairs.append([y,primary["complement-left"][i:i+4].hex(),primary["complement-right"][i:i+4].hex()])
print(json.dumps({"schema":"r88-gpu-palette-observation-actual-v1","diagnosticOnly":True,"oldAdmitted":False,"newDepthRead":False,"actualAdapter":ADAPTER,"runtimeExit":a.runtime_exit,"runtimeLogSha256":H(a.runtime_log.read_bytes()),"priorFailedOrigin":{"run":52366770775,"job":161972335818,"artifact":18078598691,"sha256":"7a1e76cba45f160fb0d074877cd1b36bb41507d57461d1e8778ab56482a33858","runtimeExit":101,"priorPrimaryRaw":13,"priorAnchorsReobserved":8},"charts":charts,"calibrations":cal,"complementEdgeRows":pairs,"completeRaw":len(members),"completeRawBytes":sum(want.values()),"members":members},sort_keys=True,indent=2))
