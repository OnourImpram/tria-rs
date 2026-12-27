#!/usr/bin/env python3
"""Strict independent R78 native GPU static depth-only fixture classifier."""
import argparse, hashlib, json, re, struct, tempfile
from pathlib import Path

S=64
P="R78_GPU_DEPTH_"
BLACK=(0,0,0,255); RED=(255,0,0,255); BLUE=(0,0,255,255); GREEN=(0,255,0,255); FRACTIONAL=(0,0,255,96)
CASES=(
 ("early-proxy",2,2,2,True),("late-proxy",2,2,2,True),("near-first",3,3,3,False),
 ("near-after",3,3,3,True),("equal-depth",2,2,2,True),("backface-single",2,2,2,False),
 ("backface-double",2,2,2,True),("hidden-proxy",1,1,1,False),("fractional-clear",1,1,1,True),
 ("reflected-single",2,2,2,True),("shared-group",4,2,4,True),("packed-chronology",3,2,3,True),
)
DENIALS=(
 ("ordinal","InvalidDraw"),("duplicate","DuplicateDraw"),("budget","TooManyDraws"),
 ("texture","UnsupportedDraw"),("mask","UnsupportedDraw"),("blend","UnsupportedDraw"),
 ("optical","UnsupportedDraw"),("posed","UnsupportedDraw"),("selected","UnsupportedDraw"),
 ("caster","UnsupportedDraw"),("factor-alpha","UnsupportedDraw"),("vertex-alpha","UnsupportedDraw"),
 ("mixed-group","UnsupportedDraw"),("post","UnsupportedFrame"),("invalid-frame","Frame"),("wrong-target","InvalidTarget"),
)
MODES=(("full1",1,"WebGpuFull"),("full4",4,"WebGpuFull"),("tier1",1,"WebGl2Downlevel"))
H=lambda b:hashlib.sha256(b).hexdigest()
row=lambda b:{"bytes":len(b),"sha256":H(b)}
def need(v,msg):
 if not v: raise AssertionError(msg)
def tf(b):return str(bool(b)).lower()
def pixel(name,x,y,new,cpu):
 proxy=16<=x<48 and 16<=y<48
 if name=="near-first":return GREEN
 if name in ("backface-single","hidden-proxy"):return BLUE
 if name=="fractional-clear":return RED if proxy and not new else FRACTIONAL
 if name=="shared-group":
  if not(16<=y<48 and 8<=x<56):return BLUE
  return RED if not new or 24<=x<40 else BLACK
 if name=="packed-chronology":
  if 16<=y<48 and 8<=x<24:return RED
  if 16<=y<48 and 40<=x<56:return (BLUE if cpu else BLACK) if new else RED
  return BLUE
 if name=="near-after" and 24<=x<40 and 24<=y<40:return GREEN
 if not proxy:return BLUE
 return RED if not new else BLUE if name=="late-proxy" else BLACK
def image(name,new=False,cpu=False):return bytes(z for y in range(S)for x in range(S)for z in pixel(name,x,y,new,cpu))
def dep(name,x,y):
 proxy=16<=x<48 and 16<=y<48
 if name=="near-first":return .125
 if name in ("backface-single","hidden-proxy"):return .75
 if name=="fractional-clear":return .25 if proxy else 1.
 if name=="equal-depth":return .25
 if name=="near-after" and 24<=x<40 and 24<=y<40:return .125
 if name=="shared-group":return .25 if 16<=y<48 and 8<=x<56 else .75
 if name=="packed-chronology":return .25 if 16<=y<48 and (8<=x<24 or 40<=x<56) else .75
 return .25 if proxy else .75
def depth(name):return b"".join(struct.pack("<f",dep(name,x,y))for y in range(S)for x in range(S))
def sentinel():return bytes(v%251 for i in range(S*S)for v in (i*3,i*7,i*11,i*13))
def gap(a,b):
 need(len(a)==len(b)==S*S*4,"whole RGBA")
 return sum(a[i:i+4]!=b[i:i+4]for i in range(0,len(a),4))
def contract(phase):
 old=phase=="legacy";need(old or phase=="desired","phase")
 raw={};markers=[];targets=set();rows=[]
 def put(n,b,kind="rgba"):
  n+="."+kind;need(n not in raw,"unique "+n);raw[n]=b
 for n,_,_,_,_ in CASES:
  a,b=image(n,cpu=True),image(n,True,True);d=depth(n)
  for role,v in (("ordinary",a),("depth-only",b)):
   put(f"cpu-{n}-{role}",v);put(f"cpu-{n}-{role}",d,"f32le")
  markers.append(f"{P}CPU case={n} gap={gap(a,b)} depth_exact=true packed_distinct={tf(n=='packed-chronology')}")
 for mode,samples,tier in MODES:
  for role in ("actual","reference"):markers.append(("adapter",mode,role,tier,samples))
  for n,instances,ob,nb,target in CASES:
   a,b=image(n),image(n,True);v=a if old else b;draws=ob if old else nb
   need((a!=b)==target,"literal target classification "+n)
   for role,img in (("ordinary",a),("reference-old",a),("reference-new",b),("empty",a),("actual",v)):
    put(f"{mode}-{n}-{role}",img)
   g=gap(v,b)
   if target:targets.add(f"{mode}-{n}-actual.rgba")
   markers.append(f"{P}ROW mode={mode} case={n} target={tf(target)} gap={g} exact=true empty=true instances={instances} batches={draws}")
   rows.append({"mode":mode,"case":n,"target":target,"gap":g,"instances":instances,"batches":draws})
   if n=="shared-group":
    for stage in ("warm","after-clear"):
     put(f"{mode}-shared-group-{stage}",v);targets.add(f"{mode}-shared-group-{stage}.rgba")
     markers.append(f"{P}REPEAT mode={mode} case=shared-group stage={stage} gap={g} exact=true batches={draws}")
  for n,error in DENIALS:
   for role in ("before","after"):put(f"{mode}-deny-{n}-{role}",sentinel())
   markers.append(f"{P}DENIAL mode={mode} case={n} expected={error} observed={'not-called'if old else error} unchanged=true")
  put(f"{mode}-ordinary-after",image("early-proxy"))
  markers.append(f"{P}MODE mode={mode} targets=9 unresolved={9 if old else 0} healthy=3 denials=16 raw=95")
 markers.append(f"{P}DONE phase={phase} targets=27 unresolved={27 if old else 0} healthy=9 denials=48 raw=333")
 need(len(raw)==333 and len(rows)==36 and len(targets)==33 and sum(bool(r["gap"]) for r in rows)==(27 if old else 0),"frozen inventory")
 return raw,markers,targets,rows
def compile_red(log,code):
 b=Path(log).read_bytes();s=b.decode()
 errs=re.findall(r"^error\[(E\d+)\]: ([^\n]+)",s,re.M)
 need(code==101 and len(errs)==2 and sorted(k for k,_ in errs)==["E0432","E0599"],"exact missing API diagnostics")
 need(any(k=="E0432"and "GpuDepthOnlyError"in m for k,m in errs) and any(k=="E0599"and "render_with_depth_only_draws"in m for k,m in errs),"exact absent type and method")
 need(not re.search(r"^error: (?!could not compile)",s,re.M),"no unrelated compile error")
 return {"exit":101,"diagnostics":errs,"sha256":H(b)}
def verify(log,folder,phase,code,prior=None):
 raw,markers,targets,rows=contract(phase);old=phase=="legacy"
 s=Path(log).read_text()
 actual=re.findall(r"^(?:test r78_gpu_depth_only_(?:legacy|desired) \.\.\. )?(R78_GPU_DEPTH_[^\n]+)",s,re.M)
 need(len(actual)==len(markers),"exact marker inventory and chronology")
 adapters=[]
 for a,b in zip(actual,markers):
  if isinstance(b,tuple):
   _,m,r,t,n=b
   need(a.startswith(f"{P}ADAPTER mode={m} role={r} tier={t} samples={n} AdapterInfo {{")and re.search(r'name: "[^"\n]*llvmpipe[^"\n]*"',a,re.I)and "device_type: Cpu"in a and "backend: Vulkan"in a,"actual native software Vulkan adapter")
   adapters.append(a)
  else:need(a==b,"exact marker "+str(b))
 need(len(adapters)==6,"six actual adapter requests")
 if old:
  need(code==101 and len(re.findall(r"panicked at",s))==1 and re.search(r"assertion `left == right` failed: R78 explicit native invisible depth occlusion capability\s+left: 27\s+right: 0",s)and re.search(r"test result: FAILED\. 0 passed; 1 failed; 0 ignored;",s),"only intentional terminal old red")
 else:need(code==0 and "panicked at"not in s and re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored;",s),"actual desired success")
 folder=Path(folder)
 need(folder.is_dir()and not folder.is_symlink()and {p.name for p in folder.iterdir()}==set(raw),"complete exact raw inventory")
 result={}
 for n,b in sorted(raw.items()):
  p=folder/n;need(p.is_file()and not p.is_symlink()and p.read_bytes()==b,"whole independent literal "+n)
  result[n]=row(b)
 out={"verified":True,"phase":phase,"exit":code,"rows":rows,"targets":27,"unresolved":27 if old else 0,"healthy":9,"rawCount":333,"rgbaCount":309,"cpuDepthCount":24,"typedDenials":0 if old else 48,"oldNotCalledSentinels":48 if old else 0,"adapters":adapters,"raw":result,"logSHA256":H(Path(log).read_bytes()),"qualification":"Actual native software Vulkan Full1/4/Tier1 only. Existing GPU packed chronology intentionally differs from CPU authored chronology for A,B,A. GPU deeper/nearer/equal color occlusion, no GPU depth readback, physical performance, or general web/material claim."}
 if prior:
  need(not old and prior["verified"]and prior["phase"]=="legacy"and prior["unresolved"]==27 and set(prior["raw"])==set(result),"exact admitted prior")
  changed={n for n,v in result.items()if prior["raw"][n]!=v}
  need(changed==targets and len(changed)==33,"only intended whole buffers changed")
  for n in changed:
   ref=n.removesuffix("-actual.rgba")+"-reference-new.rgba" if n.endswith("-actual.rgba")else re.sub(r"-shared-group-(warm|after-clear)\.rgba$","-shared-group-reference-new.rgba",n)
   need(ref!=n and result[n]==prior["raw"][ref],"literal prior independent endpoint "+n)
  out["oldNew"]={"changed":33,"retained":300,"allChangedExactOldReference":True}
 return out
def synthetic(phase):
 _,markers,_,_=contract(phase);lines=[]
 for v in markers:
  if isinstance(v,tuple):
   _,m,r,t,n=v;lines.append(f'{P}ADAPTER mode={m} role={r} tier={t} samples={n} AdapterInfo {{ name: "llvmpipe SYNTHETIC", device_type: Cpu, backend: Vulkan }}')
  else:lines.append(v)
 if phase=="legacy":lines+=["thread 'synthetic' panicked at x:","assertion `left == right` failed: R78 explicit native invisible depth occlusion capability"," left: 27"," right: 0","test result: FAILED. 0 passed; 1 failed; 0 ignored;"]
 else:lines.append("test result: ok. 1 passed; 0 failed; 0 ignored;")
 return "\n".join(lines)+"\n"
def pure():
 old,_,targets,_=contract("legacy");new,_,_,_=contract("desired")
 need({n for n in old if old[n]!=new[n]}==targets and len(targets)==33,"pure exact changes")
 need(image("packed-chronology",True)!=image("packed-chronology",True,True),"nonvacuous packed chronology witness")
 need(image("early-proxy",True)!=image("late-proxy",True),"nonvacuous color chronology")
 with tempfile.TemporaryDirectory()as td:
  d=Path(td);a=d/"old";b=d/"new";a.mkdir();b.mkdir()
  for folder,data in ((a,old),(b,new)):
   for name,img in data.items():(folder/name).write_bytes(img)
  x=d/"old.log";y=d/"new.log";x.write_text(synthetic("legacy"));y.write_text(synthetic("desired"))
  prior=verify(x,a,"legacy",101);verify(y,b,"desired",0,prior)
  compile=d/"compile.log";compile.write_text("error[E0432]: unresolved import `tria_wgpu::GpuDepthOnlyError`\nerror[E0599]: no method named `render_with_depth_only_draws`\nerror: could not compile tria-wgpu\n")
  compile_red(compile,101)
  rejected=0
  def reject(f):
   nonlocal rejected
   try:f()
   except AssertionError:rejected+=1
   else:raise AssertionError("synthetic mutation accepted")
  reject(lambda:verify(x,a,"legacy",0))
  reject(lambda:verify(y,b,"desired",101,prior))
  reject(lambda:compile_red(compile,0))
  for n in ("full1-early-proxy-actual.rgba","tier1-packed-chronology-actual.rgba","cpu-near-after-depth-only.f32le","full4-deny-post-after.rgba"):
   p=b/n;v=p.read_bytes();p.write_bytes(bytes([v[0]^1])+v[1:])
   reject(lambda:verify(y,b,"desired",0,prior));p.write_bytes(v)
  p=b/"extra";p.touch();reject(lambda:verify(y,b,"desired",0,prior));p.unlink()
  v=y.read_text()
  for altered in (v.replace("device_type: Cpu","device_type: DiscreteGpu",1),v.replace("backend: Vulkan","backend: Gl",1),v.replace("batches=4","batches=2",1),v.replace("observed=InvalidDraw","observed=not-called",1),v.replace("targets=27","targets=26",1)):
   y.write_text(altered);reject(lambda:verify(y,b,"desired",0,prior))
  y.write_text(v)
  for extra in ("error[E0308]: unrelated mismatch\n","error: could not read fixture\n"):
   oldcompile=compile.read_text();compile.write_text(oldcompile+extra);reject(lambda:compile_red(compile,101));compile.write_text(oldcompile)
  need(rejected==15,"all synthetic negatives")
 return {"pure":True,"notRuntimeEvidence":True,"rawCount":333,"targetRows":27,"healthyRows":9,"typedDenials":48,"changed":33,"retained":300,"negativeRejections":rejected}
def main():
 p=argparse.ArgumentParser();p.add_argument("--pure",action="store_true");p.add_argument("--phase",choices=("legacy","desired"));p.add_argument("--log");p.add_argument("--raw");p.add_argument("--exit",type=int);p.add_argument("--compile-log");p.add_argument("--compile-exit",type=int);p.add_argument("--prior");p.add_argument("--out")
 a=p.parse_args()
 if a.pure:r=pure()
 else:
  need(all(v is not None for v in (a.phase,a.log,a.raw,a.exit,a.out)),"actual args")
  r=verify(a.log,a.raw,a.phase,a.exit,json.loads(Path(a.prior).read_text())if a.prior else None)
  if a.phase=="legacy":r["compile"]=compile_red(a.compile_log,a.compile_exit)
  Path(a.out).write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
 print(json.dumps({k:v for k,v in r.items()if k not in ("raw","rows","adapters")},sort_keys=True))
if __name__=="__main__":main()
