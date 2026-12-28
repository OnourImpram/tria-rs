#!/usr/bin/env python3
"""R88 independent whole-image and actual typed admission guard for explicit Full4 min depth."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

S=(64,64)
SENTINEL=(17,83,149,211)
# name,size, visible red and blue half-open screen-space boundaries,
# independently literal normalized near/far hardware values.
CHARTS=(
 ("clear-empty",S,None,None,.125,.75),
 ("aligned-red",S,(8,8,56,56),None,.125,.75),
 ("far-before-near",S,(16,16,48,48),(4,4,60,60),.125,.75),
 ("near-before-far",S,(16,16,48,48),(4,4,60,60),.125,.75),
 ("complement-left",S,(16,16,32.5,48),(8,8,56,56),.125,.75),
 ("complement-right",S,(32.5,16,48,48),(8,8,56,56),.125,.75),
 ("near-clear-edge",S,(16,16,31.5,48),None,.125,.75),
 ("far-clear-edge",S,None,(16,16,48,32.5),.125,.75),
 ("odd-wide",(65,33),(16.25,8.25,48.75,24.75),None,.125,.75),
 ("odd-small",(17,9),(4.25,2.25,12.75,6.75),None,.125,.75),
 ("near-plane",S,(16,16,48,48),None,0.,.75),
 ("far-plane",S,None,None,.125,1.),
 ("hidden-near",S,None,(4,4,60,60),.125,.75),
 ("reflected",S,(16,16,48,48),None,.25,.75),
)
MIXED={"complement-left","complement-right","near-clear-edge","far-clear-edge","odd-wide","odd-small"}
FRAME_DENIALS=(
 ("nonopaque-clear","UnsupportedFrame"),("jitter","UnsupportedFrame"),("hidden-selected","UnsupportedFrame"),
 ("caster","UnsupportedFrame"),("blend","UnsupportedFrame"),("mask","UnsupportedFrame"),
 ("lit","UnsupportedFrame"),("texture","UnsupportedFrame"),("bloom","UnsupportedFrame"),
 ("combined-camera","UnsupportedFrame"),("invalid-clear","Frame"),("consumed-backend","Backend"),
)
TARGET_DENIALS=(
 ("wrong-format",S,1,1,"InvalidTarget"),("missing-render-usage",S,1,1,"InvalidTarget"),
 ("array",S,1,2,"InvalidTarget"),("mip",S,2,1,"InvalidTarget"),
 ("3d",S,1,2,"InvalidTarget"),("budget",(2049,2048),1,1,"CaptureBudget"),
)
def need(ok,msg):
 if not ok: raise AssertionError(msg)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def encode(x):
 y=12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055
 return int(y*255+.5)
IDEAL_PALETTE=tuple(encode(k/4)for k in range(5))
# Exact measured lookup, not an approximation or tolerance. The ideal formula
# rounds half to 188; this pinned actual software target returns 187.
PALETTE=(0,137,187,225,255)
# Prior genuine diagnostic observed all 38 ordinary/calibration buffers on the
# exact software target, without a depth route or old admission. Require the
# complete current bytes, not merely a tuned threshold or same-host heuristic.
DIAGNOSTIC_ORIGIN={"run":52370922071,"job":161986616892,"artifact":18082550695,"original":{"bytes":111374,"sha256":"be1abac8922c9fe62e9bde6e51e0fef83658818d2212e8bce3e758882501e817"},"log":{"bytes":175645,"sha256":"0c0e226f262dcf01fd5c02b746dcea0f10524ba234e736c10faa6daad87b8702"},"independent":{"bytes":18807,"sha256":"61955dee13828f069ee8d41cf97e1d09a1f1e18d3de61a96539e524455e97191"},"helper":"c4dda5a5998355fec3d13bb5fc6929261b9cfc0a","tree":"e7c6b3de07f1724289021b144869d10f97e7bacc"}
V1_FAILED_ORIGIN={"run":52366770775,"job":161972335818,"artifact":18078598691,"original":{"bytes":177108,"sha256":"7a1e76cba45f160fb0d074877cd1b36bb41507d57461d1e8778ab56482a33858"},"log":{"bytes":187532,"sha256":"9fd563e23f288a8957a877c9d9f6363ddaec7c52a9177b546a9a1843e5b486bd"},"runtimeExit":101,"guardExit":1,"runnerExit":1,"helper":"246c56639c9040018415219f203e41f2070e6739","tree":"ce868c86fcd32ed695943a3c137b6db44cd3f564"}
DIAGNOSTIC_ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
DIAGNOSTIC_RAW={
 "full4/aligned-red-ordinary.rgba": "fa724d4816084d39c4e1a7c06e8e648bc3b17423a6c9e956e8ddc29318b95a48",
 "full4/aligned-red-repeat-ordinary.rgba": "fa724d4816084d39c4e1a7c06e8e648bc3b17423a6c9e956e8ddc29318b95a48",
 "full4/calibration-0-ordinary.rgba": "62fb561c59d0cea247fc588f3311ee665375f35d8675b186e2792cb7dfcff88c",
 "full4/calibration-0-repeat-ordinary.rgba": "62fb561c59d0cea247fc588f3311ee665375f35d8675b186e2792cb7dfcff88c",
 "full4/calibration-1-ordinary.rgba": "9df607d181c88247dfb4e15ec4c94b2fca8e608b9a15acbdbd5664ab5b66e034",
 "full4/calibration-1-repeat-ordinary.rgba": "9df607d181c88247dfb4e15ec4c94b2fca8e608b9a15acbdbd5664ab5b66e034",
 "full4/calibration-2-ordinary.rgba": "75042827ae0d0c752dad4451d57b764c6932129598b368a37d46a33bf6e6ea6c",
 "full4/calibration-2-repeat-ordinary.rgba": "75042827ae0d0c752dad4451d57b764c6932129598b368a37d46a33bf6e6ea6c",
 "full4/calibration-3-ordinary.rgba": "17f026d26d2bfdc5edfbdab1da7433ee6f633e7a4b714c3113cb6da46244da80",
 "full4/calibration-3-repeat-ordinary.rgba": "17f026d26d2bfdc5edfbdab1da7433ee6f633e7a4b714c3113cb6da46244da80",
 "full4/calibration-4-ordinary.rgba": "0fbba07a833d4dcfc7024eaf313661a0ba8f80a05c6d29b8801c612e10e60dee",
 "full4/calibration-4-repeat-ordinary.rgba": "0fbba07a833d4dcfc7024eaf313661a0ba8f80a05c6d29b8801c612e10e60dee",
 "full4/clear-empty-ordinary.rgba": "3d558540e8c59a9e6915aaa700c8d714c8927167920bf0bcf84c4ece2589f368",
 "full4/clear-empty-repeat-ordinary.rgba": "3d558540e8c59a9e6915aaa700c8d714c8927167920bf0bcf84c4ece2589f368",
 "full4/complement-left-ordinary.rgba": "2290c648e747e858d07119f41738986a3055395e2bb0d7efe6690ac667e764d9",
 "full4/complement-left-repeat-ordinary.rgba": "2290c648e747e858d07119f41738986a3055395e2bb0d7efe6690ac667e764d9",
 "full4/complement-right-ordinary.rgba": "5f687cb5a87ee6cfbe7106b886610978639dedd6d64d0c7470beea1edd106f36",
 "full4/complement-right-repeat-ordinary.rgba": "5f687cb5a87ee6cfbe7106b886610978639dedd6d64d0c7470beea1edd106f36",
 "full4/far-before-near-ordinary.rgba": "3ca231a5451ddaf09fca0bac69292fb7c23345696d2b7198c3e6853497b6c0dc",
 "full4/far-before-near-repeat-ordinary.rgba": "3ca231a5451ddaf09fca0bac69292fb7c23345696d2b7198c3e6853497b6c0dc",
 "full4/far-clear-edge-ordinary.rgba": "c5978eee446348eaad85e8766d50a9070dbf21cf62468e164dac8371d09f8bcc",
 "full4/far-clear-edge-repeat-ordinary.rgba": "c5978eee446348eaad85e8766d50a9070dbf21cf62468e164dac8371d09f8bcc",
 "full4/far-plane-ordinary.rgba": "3d558540e8c59a9e6915aaa700c8d714c8927167920bf0bcf84c4ece2589f368",
 "full4/far-plane-repeat-ordinary.rgba": "3d558540e8c59a9e6915aaa700c8d714c8927167920bf0bcf84c4ece2589f368",
 "full4/hidden-near-ordinary.rgba": "bf4030b07d00afd8d442303a12f940a3581cc5de745c5756a4013e2f35746626",
 "full4/hidden-near-repeat-ordinary.rgba": "bf4030b07d00afd8d442303a12f940a3581cc5de745c5756a4013e2f35746626",
 "full4/near-before-far-ordinary.rgba": "3ca231a5451ddaf09fca0bac69292fb7c23345696d2b7198c3e6853497b6c0dc",
 "full4/near-before-far-repeat-ordinary.rgba": "3ca231a5451ddaf09fca0bac69292fb7c23345696d2b7198c3e6853497b6c0dc",
 "full4/near-clear-edge-ordinary.rgba": "2024a29337b3abf32e39a4a9567439379e85721ba5c9410b0042e2399a564d0e",
 "full4/near-clear-edge-repeat-ordinary.rgba": "2024a29337b3abf32e39a4a9567439379e85721ba5c9410b0042e2399a564d0e",
 "full4/near-plane-ordinary.rgba": "d515a0cfe11341ff1fdaa8de8965bcdec356fc71529d2c01daaf467903272803",
 "full4/near-plane-repeat-ordinary.rgba": "d515a0cfe11341ff1fdaa8de8965bcdec356fc71529d2c01daaf467903272803",
 "full4/odd-small-ordinary.rgba": "b84ba4608e0859b61a98b9100313116b25430fed8a0dbd1d37346725d74750c5",
 "full4/odd-small-repeat-ordinary.rgba": "b84ba4608e0859b61a98b9100313116b25430fed8a0dbd1d37346725d74750c5",
 "full4/odd-wide-ordinary.rgba": "1221a0b05f682db99c8ebe192c4773c6490ef9c75676d2989bac0424e5e173af",
 "full4/odd-wide-repeat-ordinary.rgba": "1221a0b05f682db99c8ebe192c4773c6490ef9c75676d2989bac0424e5e173af",
 "full4/reflected-ordinary.rgba": "d515a0cfe11341ff1fdaa8de8965bcdec356fc71529d2c01daaf467903272803",
 "full4/reflected-repeat-ordinary.rgba": "d515a0cfe11341ff1fdaa8de8965bcdec356fc71529d2c01daaf467903272803"
}
V1_FAILED_RAW={
 "full1/existing-control-capture-color.rgba": "fa724d4816084d39c4e1a7c06e8e648bc3b17423a6c9e956e8ddc29318b95a48",
 "full1/existing-control-capture-depth.f32le": "3ac241eddb84d3cef9e645413d898e7973556b1afcdf86652ab0164b8eb36de0",
 "full1/existing-control-ordinary.rgba": "fa724d4816084d39c4e1a7c06e8e648bc3b17423a6c9e956e8ddc29318b95a48",
 "full4/aligned-red-ordinary.rgba": "fa724d4816084d39c4e1a7c06e8e648bc3b17423a6c9e956e8ddc29318b95a48",
 "full4/aligned-red-repeat-ordinary.rgba": "fa724d4816084d39c4e1a7c06e8e648bc3b17423a6c9e956e8ddc29318b95a48",
 "full4/clear-empty-ordinary.rgba": "3d558540e8c59a9e6915aaa700c8d714c8927167920bf0bcf84c4ece2589f368",
 "full4/clear-empty-repeat-ordinary.rgba": "3d558540e8c59a9e6915aaa700c8d714c8927167920bf0bcf84c4ece2589f368",
 "full4/existing-rejection-after.rgba": "6e55c4235ec19c131aa02911418292f28bff18db8120bac0e770b17b95c9ee00",
 "full4/existing-rejection-before.rgba": "6e55c4235ec19c131aa02911418292f28bff18db8120bac0e770b17b95c9ee00",
 "full4/far-before-near-ordinary.rgba": "3ca231a5451ddaf09fca0bac69292fb7c23345696d2b7198c3e6853497b6c0dc",
 "full4/far-before-near-repeat-ordinary.rgba": "3ca231a5451ddaf09fca0bac69292fb7c23345696d2b7198c3e6853497b6c0dc",
 "full4/near-before-far-ordinary.rgba": "3ca231a5451ddaf09fca0bac69292fb7c23345696d2b7198c3e6853497b6c0dc",
 "full4/near-before-far-repeat-ordinary.rgba": "3ca231a5451ddaf09fca0bac69292fb7c23345696d2b7198c3e6853497b6c0dc"
}

def check_calibration(k,col,repeat):
 code=PALETTE[k];want=bytes((code,code,code,255))*(S[0]*S[1])
 need(col==repeat==want,"independent actual same-run full flat transfer calibration "+str(k))
def decode(p):
 need(len(p)==4 and p[3]==255,"actual one-hot alpha")
 need(all(x in PALETTE for x in p[:3]),"actual exact sRGB sample lattice")
 n=tuple(PALETTE.index(x)for x in p[:3])
 need(sum(n)==4,"actual normalized four-sample counts")
 return n
def cov(rect,x,y):
 if rect is None:return 0
 l,t,r,b=rect
 if max(l,x)>=min(r,x+1)or max(t,y)>=min(b,y+1):return 0
 if l<=x and x+1<=r and t<=y and y+1<=b:return 2
 return 1
def pixel(data,size,x,y):
 i=(y*size[0]+x)*4
 return data[i:i+4]
def oracle(chart,col):
 name,(w,h),red,blue,dr,db=chart
 need(len(col)==w*h*4,name+" complete color")
 result=bytearray(); mixed=0
 for y in range(h):
  for x in range(w):
   nr,ng,nb=decode(pixel(col,(w,h),x,y))
   cr,cb=cov(red,x,y),cov(blue,x,y)
   if cr==2:need((nr,ng,nb)==(4,0,0),name+" definite red")
   elif cr==0 and cb==2:need((nr,ng,nb)==(0,0,4),name+" definite blue")
   elif cr==0 and cb==0:need((nr,ng,nb)==(0,4,0),name+" definite clear")
   elif cr==1 and cb==2:need(ng==0,name+" no clear inside far")
   elif cr==1 and cb==0:need(nb==0,name+" no far outside far")
   elif cr==0 and cb==1:need(nr==0,name+" no near outside near")
   else:raise AssertionError("overlapping partial boundary outside frozen design")
   mixed+=sum(n>0 for n in (nr,ng,nb))>1
   result.extend(struct.pack("<f",dr if nr else db if nb else 1.))
 need((mixed>0)==(name in MIXED),name+" real mixed or aligned control")
 return bytes(result),mixed
def comp(left,right):
 for y in range(16,48):
  l=decode(pixel(left,S,32,y));r=decode(pixel(right,S,32,y))
  need(0<l[0]<4 and 0<r[0]<4 and l[0]+r[0]==4 and l[1]==r[1]==0,"disjoint complementary mixed near support")
def planned(desired):
 paths={}
 def add(mode,name,role,kind,size):
  n=f"{mode}/{name}-{role}.{kind}"
  need(n not in paths,"unique raw path "+n);paths[n]=size[0]*size[1]*4
 for role,kind in (("ordinary","rgba"),("capture-color","rgba"),("capture-depth","f32le")):add("full1","existing-control",role,kind,S)
 for mode in ("full4","tier1"):
  for role in ("before","after"):add(mode,"existing-rejection",role,"rgba",S)
 for k in range(5):
  for role in ("ordinary","repeat-ordinary"):add("full4",f"calibration-{k}",role,"rgba",S)
 for c in CHARTS:
  for role in ("ordinary","repeat-ordinary"):add("full4",c[0],role,"rgba",c[1])
  if desired:
   for role,kind in (("capture-color","rgba"),("capture-depth","f32le"),("repeat-color","rgba"),("repeat-depth","f32le")):add("full4",c[0],role,kind,c[1])
 for name,_ in FRAME_DENIALS:
  for role in ("deny-before","deny-after"):add("full4",name,role,"rgba",S)
 for name,(w,h),mips,layers,_ in TARGET_DENIALS:
  for mip in range(mips):
   for lay in range(layers):
    for role in ("deny-before","deny-after"):add("full4",name,f"{role}-m{mip}-l{lay}","rgba",(w>>mip,h>>mip))
 for mode,name in (("full4","msaa-color"),("full1-new","samples"),("tier1","tier")):
  for role in ("deny-before","deny-after"):add(mode,name,role,"rgba",S)
 if desired:
  for role,kind in (("color","rgba"),("depth","f32le")):add("full4","backend-recovery",role,kind,S)
  for name,size in (("ownership-a-after-b",S),("ownership-a-after-ordinary",S),("ownership-a-after-clear-resize",S),("ownership-b-after-clear-resize",(65,33))):add("full4",name,"depth","f32le",size)
 return paths
def synthetic():
 need(IDEAL_PALETTE==(0,137,188,225,255) and PALETTE==(0,137,187,225,255),"independent ideal versus exact measured software sRGB codes")
 need(len(DIAGNOSTIC_RAW)==38 and len(V1_FAILED_RAW)==13 and len(set(DIAGNOSTIC_RAW)&set(V1_FAILED_RAW))==8 and all(DIAGNOSTIC_RAW[n]==V1_FAILED_RAW[n] for n in set(DIAGNOSTIC_RAW)&set(V1_FAILED_RAW)),"complete exact diagnostic and failed V1 prior maps")
 for k,code in enumerate(PALETTE):
  b=bytes((code,code,code,255))*(S[0]*S[1]);check_calibration(k,b,b)
 need(2049*2048==4196352 and 2049*2048>4194304 and 2048*2048==4194304,"exact budget above and boundary arithmetic")
 old,new=planned(False),planned(True)
 need(len(old)==93 and len(new)==155 and set(old)<set(new) and len(set(new)-set(old))==62,"original 83/145 plus ten same-run calibration buffers")
 need(set(DIAGNOSTIC_RAW)|set(V1_FAILED_RAW)<=set(old),"all frozen actual anchor paths")
 need(not any(n.startswith("full4/")and n.endswith(".f32le")for n in old),"never fabricate old Full4 depth raw")
 # Synthetic pure controls of comparator only, NOT graphics.
 def sample(chart,edge):
  _,(w,h),red,blue,_,_=chart;data=bytearray()
  for y in range(h):
   for x in range(w):
    a=cov(red,x,y);b=cov(blue,x,y)
    nr=4 if a==2 else edge if a==1 else 0
    nb=4-nr if b==2 else 0
    data.extend((PALETTE[nr],PALETTE[4-nr-nb],PALETTE[nb],255))
  return bytes(data)
 l=sample(CHARTS[4],1);r=sample(CHARTS[5],3)
 comp(l,r)
 for chart,rgba in ((CHARTS[4],l),(CHARTS[5],r)):
  z,m=oracle(chart,rgba);need(m==32 and pixel(z,S,32,32)==struct.pack("<f",.125),"synthetic minimum rather than averaged depth")
 bad=0
 for op in (lambda:comp(l,l),lambda:oracle(CHARTS[4],b"\x01"+l[1:]),lambda:oracle(CHARTS[4],l[:-4]),lambda:decode(bytes((188,0,187,255))),lambda:check_calibration(2,bytes((188,188,188,255))*(S[0]*S[1]),bytes((188,188,188,255))*(S[0]*S[1]))):
  try:op()
  except AssertionError:bad+=1
 need(bad==5,"three original plus two exact calibration negatives")
 return {"schema":"tria-r88-depth-resolve-pure-v2","actualRuntime":"NOT_RUN","oldRaw":len(old),"desiredRaw":len(new),"originalOldRaw":83,"originalDesiredRaw":145,"sameRunCalibrationRaw":10,"measuredPalette":PALETTE,"idealFormulaPalette":IDEAL_PALETTE,"oldBytes":sum(old.values()),"desiredBytes":sum(new.values()),"desiredOnly":len(set(new)-set(old)),"typedNew":21,"oldPriorDenials":2,"charts":14,"complementRows":32,"syntheticNegatives":bad}
def read_marks(s):
 pattern=re.compile(r"R88_(?:ADAPTER|EXISTING_FULL1|EXISTING_DENIAL|PALETTE_CALIBRATION|CHART|COMPLEMENT|DENIAL|BACKEND|RECOVERY|OWNERSHIP|TERMINAL) ")
 return [m.string[m.start():].strip() for l in s.splitlines() if (m:=pattern.search(l))]
def test_log(s,name):
 need(re.findall(r"(?m)^running (\d+) tests?\s*$",s)==["1"],"exactly one actual test")
 need(re.findall(r"(?m)^test (.+) \.\.\. ok$",s)==[name],"exact actual named test "+name)
 need(s.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1 and not re.search(r"(?m)^error(?:\[|:)",s),"genuine runtime pass")
def actual(args):
 desired=args.phase=="corrected";inventory=planned(desired);root=args.raw
 paths={p.relative_to(root).as_posix():p for p in root.rglob("*")if p.is_file()}
 need(set(paths)==set(inventory)and all(not p.is_symlink()for p in paths.values()),"complete actual raw path set")
 records={}
 def read(mode,name,role,kind):
  n=f"{mode}/{name}-{role}.{kind}";d=paths[n].read_bytes()
  need(len(d)==inventory[n],n+" full actual bytes")
  records[n]=rec(d);return d
 def den(mode,name,size,roles=("deny-before","deny-after"),sent=SENTINEL):
  a=read(mode,name,roles[0],"rgba");b=read(mode,name,roles[1],"rgba")
  need(a==b==bytes(sent)*(size[0]*size[1]),name+" complete unchanged sentinel")
 def mark_adapter(s,mode,samp):
  prefix=f"R88_ADAPTER mode={mode} samples={samp} info="
  vals=[x for x in read_marks(s)if x.startswith(prefix)]
  need(len(vals)==1,mode+" adapter marker")
  info=vals[0][len(prefix):]
  need("llvmpipe" in info.lower()and "backend: Vulkan" in info and "device_type: Cpu" in info,mode+" actual software adapter")
  return vals[0],info
 def denial_mark(mode,name,size,num,want):
  return f"R88_DENIAL mode={mode} name={name} w={size[0]} h={size[1]} subresources={num} expected={want} observed={want if desired else 'not-called'} unchanged=true"
 compile_log=args.compile_log.read_text()
 need(args.compile_exit==(0 if desired else 101),"exact actual API compile exit")
 if desired:need(not re.search(r"(?m)^error(?:\[|:)",compile_log),"corrected API compiles")
 else:
  diags=re.findall(r"(?m)^error\[(E\d+)\]: (.+)$",compile_log)
  need(len(diags)==1 and diags[0][0]=="E0599"and "no method named `render_with_min_sample_depth_capture`"in diags[0][1],"sole old absent method")
  need(len(re.findall(r"(?m)^\s*--> .*r88_gpu_depth_resolve_api\.rs:9:7$",compile_log))==1 and len(re.findall(r"(?m)^error:",compile_log))==1,"exact old compile diagnostic location and terminal")
 runtime=args.runtime_log.read_text();need(args.runtime_exit==0,"actual healthy old or desired runtime")
 test_log(runtime,"r88_actual_full4_depth_resolve_desired"if desired else"r88_actual_full4_depth_resolve_legacy")
 chron=[];infos=[]
 def adapter(mode,samples):
  m,i=mark_adapter(runtime,mode,samples);chron.append(m);infos.append(i)
 adapter("full1",1)
 c=read("full1","existing-control","ordinary","rgba");a=read("full1","existing-control","capture-color","rgba");d=read("full1","existing-control","capture-depth","f32le")
 need(a==c and oracle(CHARTS[1],c)[0]==d,"existing real Full1 captured control retained")
 chron.append("R88_EXISTING_FULL1 actual_sampled=true whole_exact=true")
 adapter("full4",4);den("full4","existing-rejection",S,("before","after"))
 chron.append("R88_EXISTING_DENIAL mode=full4 typed=UnsupportedSamples unchanged=true")
 for k,code in enumerate(PALETTE):
  n=f"calibration-{k}";col=read("full4",n,"ordinary","rgba");repeat=read("full4",n,"repeat-ordinary","rgba")
  check_calibration(k,col,repeat);chron.append(f"R88_PALETTE_CALIBRATION k={k} code={code} w=64 h=64 whole_exact=true")
 colors={};depths={};metrics={}
 for chart in CHARTS:
  n,size=chart[:2];col=read("full4",n,"ordinary","rgba");repeat=read("full4",n,"repeat-ordinary","rgba")
  need(col==repeat,n+" actual ordinary repeat")
  z,m=oracle(chart,col);colors[n]=col;depths[n]=z;metrics[n]=m
  if desired:
   for role in ("capture-color","repeat-color"):need(read("full4",n,role,"rgba")==col,n+" whole actual color")
   for role in ("capture-depth","repeat-depth"):need(read("full4",n,role,"f32le")==z,n+" whole actual minimum normal-depth bits")
  chron.append(f"R88_CHART name={n} w={size[0]} h={size[1]} mixed={m} ordinary_exact=true actual_resolved={str(desired).lower()}")
 comp(colors["complement-left"],colors["complement-right"])
 chron.append("R88_COMPLEMENT rows=32 both_mixed=true disjoint_counts=4 fixed_sample0_wrong=true mean_max_wrong=true")
 for n,want in FRAME_DENIALS:
  if n=="consumed-backend":chron.append("R88_BACKEND real_callback=true consumed_once=true")
  den("full4",n,S);chron.append(denial_mark("full4",n,S,1,want))
 if desired:
  need(read("full4","backend-recovery","color","rgba")==colors["aligned-red"] and read("full4","backend-recovery","depth","f32le")==depths["aligned-red"],"true post-fault first capture exact")
  chron.append("R88_RECOVERY actual_resolved=true whole_exact=true")
  for n,k in (("ownership-a-after-b","complement-left"),("ownership-a-after-ordinary","complement-left"),("ownership-a-after-clear-resize","complement-left"),("ownership-b-after-clear-resize","odd-wide")):
   need(read("full4",n,"depth","f32le")==depths[k],n+" complete alive immutable output")
  chron.append("R88_OWNERSHIP independent=true cloned_after_drop=true ordinary=true clear_resize=true sampled_words=4")
 for n,size,mips,layers,want in TARGET_DENIALS:
  for mip in range(mips):
   for lay in range(layers):den("full4",n,(size[0]>>mip,size[1]>>mip),(f"deny-before-m{mip}-l{lay}",f"deny-after-m{mip}-l{lay}"))
  chron.append(denial_mark("full4",n,size,mips*layers,want))
 den("full4","msaa-color",S,sent=(255,0,255,255));chron.append(denial_mark("full4","msaa-color",S,1,"InvalidTarget"))
 adapter("full1-new",1);den("full1-new","samples",S);chron.append(denial_mark("full1-new","samples",S,1,"UnsupportedResolveSamples"))
 adapter("tier1",1);den("tier1","existing-rejection",S,("before","after"));chron.append("R88_EXISTING_DENIAL mode=tier1 typed=UnsupportedTier unchanged=true")
 den("tier1","tier",S);chron.append(denial_mark("tier1","tier",S,1,"UnsupportedTier"))
 chron.append(f"R88_TERMINAL desired={str(desired).lower()} charts=14 actual_resolves={28 if desired else 0} typed_denials={21 if desired else 0} complementary=32 prior_full1=true prior_rejections=2")
 need(read_marks(runtime)==chron and len(set(infos))==1 and infos[0]==DIAGNOSTIC_ADAPTER,"exact actual runtime chronology and measured software adapter")
 need(args.graph_exit==0,"actual private ordinary graph exit")
 graph=args.graph_log.read_text();test_log(graph,"gpu::r88_ordinary_full4_depth_graph_tests::r88_ordinary_full4_depth_graph_has_no_export")
 want_graph=f"R88_ORDINARY_GRAPH mode=full4 format=Depth32Float usage=16 samples=4 consumers=false no_export=true adapter={infos[0]}"
 need([l[l.index("R88_ORDINARY_GRAPH "):].strip()for l in graph.splitlines()if "R88_ORDINARY_GRAPH "in l]==[want_graph],"actual ordinary Full4 depth has no export/extra usage")
 need(set(records)==set(inventory),"all exact raw records")
 need(all(records[n]["sha256"]==h for n,h in DIAGNOSTIC_RAW.items()),"all 38 prior observed actual diagnostic color/calibration bytes, no tolerance")
 need(all(records[n]["sha256"]==h for n,h in V1_FAILED_RAW.items()),"all 13 prior failed V1 actually recorded attachments literal")
 prior=None
 if desired:
  need(args.prior is not None,"exact earlier admitted old receipt required")
  p=json.loads(args.prior.read_bytes());need(p["schema"]=="tria-r88-depth-resolve-actual-v2" and p["phase"]=="old" and p["actual_raw_members"]==93 and p["calibration_raw_members"]==10 and p["sole_missing_api"] and p["adapter"]==infos[0],"exact old actual proof and adapter")
  prior_map={n:records[n]for n in planned(False)}
  need(p["raw"]==prior_map,"all old actual raw literal retained, no tolerance")
  prior={"receipt":rec(args.prior.read_bytes()),"literal_retained":len(prior_map),"new_only":len(records)-len(prior_map)}
 else:need(args.prior is None,"old no carry-in")
 print(json.dumps({"schema":"tria-r88-depth-resolve-actual-v2","phase":args.phase,"adapter":infos[0],"sole_missing_api":not desired,"runtime_exit":0,"compile_exit":args.compile_exit,"graph_exit":0,"actual_raw_members":len(records),"actual_raw_bytes":sum(v["bytes"]for v in records.values()),"original_primary_raw_members":len(records)-10,"calibration_raw_members":10,"calibration_raw_bytes":163840,"measured_palette":PALETTE,"ideal_formula_palette":IDEAL_PALETTE,"diagnostic_origin":DIAGNOSTIC_ORIGIN,"prior_diagnostic_raw_literal":38,"v1_failed_origin":V1_FAILED_ORIGIN,"prior_v1_failed_recorded_raw_literal":13,"raw":records,"actual_primary_resolve_charts":14 if desired else 0,"actual_primary_resolve_calls":28 if desired else 0,"typed_new_denials":21 if desired else 0,"prior_existing_typed_denials":2,"full1_actual_sampled":True,"mixed_pixels":metrics,"complement_rows":32,"actual_ordinary_full4_no_export":True,"prior":prior,"actual_runtime_log":rec(args.runtime_log.read_bytes()),"actual_compile_log":rec(args.compile_log.read_bytes()),"actual_graph_log":rec(args.graph_log.read_bytes()),"scope":"Native actual software Vulkan only; old Full4 color and typed existing API rejection, no old Full4 captured depth. New actual complete sampled min depth only, no physical speed/VRAM claim."},sort_keys=True,indent=2))
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--phase",choices=("old","corrected"))
 p.add_argument("--raw",type=Path);p.add_argument("--runtime-log",type=Path);p.add_argument("--runtime-exit",type=int)
 p.add_argument("--compile-log",type=Path);p.add_argument("--compile-exit",type=int);p.add_argument("--graph-log",type=Path);p.add_argument("--graph-exit",type=int)
 p.add_argument("--prior",type=Path);a=p.parse_args()
 if a.self_test:print(json.dumps(synthetic(),sort_keys=True,indent=2))
 else:
  need(all(v is not None for v in (a.phase,a.raw,a.runtime_log,a.runtime_exit,a.compile_log,a.compile_exit,a.graph_log,a.graph_exit)),"complete actual proof input")
  actual(a)
