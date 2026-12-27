#!/usr/bin/env python3
"""Exact old/new R77 independent green MASK complete image and typed guard."""
import argparse,hashlib,json,re,tempfile
from pathlib import Path
S=64
RED=(255,0,0,255);GREEN=(0,255,0,255);BLUE=(0,0,255,255)
CASES=(
 ("green-decoy-binary",(1,1),(0,1)),
 ("green-127-128",(1,1),(0,1)),
 ("repeat-shift",(1,1),(1,0)),
 ("retained-source-uv0",(1,1),(1,0)),
 ("base-vertex-factor-intersection",(1,0),(0,0)),
 ("inclusive-cutoff",(1,1),(0,1)),
 ("cutoff-zero",(1,1),(1,1)),
 ("white-green-noop",(1,1),(1,1)),
 ("base-alpha-retained",(0,1),(0,1)),
 ("standard-emissive",(1,1),(0,1)),
)
DENIALS=(
 ("ordinal","InvalidDraw"),("duplicate","DuplicateDraw"),("missing-chart","MissingSecondaryUv"),
 ("srgb","UnsupportedSource"),("linear","UnsupportedSource"),("compressed","UnsupportedSource"),("stored-mips","UnsupportedSource"),
 ("nan-transform","InvalidTransform"),("huge-transform","InvalidTransform"),
 ("caster","UnsupportedSurface"),("selected","UnsupportedSurface"),("opaque","UnsupportedSurface"),("blend","UnsupportedSurface"),("optical","UnsupportedSurface"),("posed","UnsupportedSurface"),
 ("wrong-target","InvalidTarget"),("invalid-frame","Frame"),
)
H=lambda b:hashlib.sha256(b).hexdigest()
row=lambda b:{"bytes":len(b),"sha256":H(b)}
def need(v,m):
 if not v:raise AssertionError(m)
def literal(v):
 return bytes(c for y in range(S)for x in range(S)for c in (RED if 16<=y<48 and ((16<=x<32 and v[0])or(32<=x<48 and v[1]))else BLUE))
def group(desired):
 return bytes(c for y in range(S)for x in range(S)for c in (BLUE if not(16<=y<48 and 8<=x<56)else RED if not desired or 16<=x<32 or 40<=x<56 else GREEN))
def sentinel():
 return bytes(v%251 for i in range(S*S)for v in (i*3,i*7,i*11,i*13))
def gap(a,b):
 need(len(a)==len(b)==S*S*4,"complete RGBA")
 return sum(a[i:i+4]!=b[i:i+4]for i in range(0,len(a),4))
def contract(phase):
 old=phase=="legacy";need(old or phase=="desired","phase")
 raw={};markers=[];targets=set();rows=[]
 def put(n,b):
  n+=".rgba";need(n not in raw,"unique raw "+n);raw[n]=b
 for name,v0,v1 in CASES:
  a,b=literal(v0),literal(v1)
  for role,img in (("ordinary",a),("reference-old",a),("masked",b),("reference-new",b)):put(f"cpu-{name}-{role}",img)
  markers.append(f"R77_GPU_OPACITY_CPU case={name} gap={gap(a,b)} exact=true")
 a,b=group(False),group(True)
 for role,img in (("ordinary",a),("reference-old",a),("masked",b),("reference-new",b)):put(f"cpu-group-{role}",img)
 markers.append(f"R77_GPU_OPACITY_CPU case=group gap={gap(a,b)} exact=true")
 for mode,samples in (("full1",1),("full4",4)):
  for role in ("actual","reference"):markers.append(("adapter",mode,role,"WebGpuFull",samples))
  for name,v0,v1 in CASES:
   a,b=literal(v0),literal(v1);img=a if old else b;target=a!=b
   for role,v in (("ordinary",a),("reference-old",a),("reference-new",b),("empty",a),("actual",img)):put(f"{mode}-{name}-{role}",v)
   if target:targets.add(f"{mode}-{name}-actual.rgba")
   rows.append({"mode":mode,"case":name,"target":target,"gap":gap(img,b)})
   markers.append(f"R77_GPU_OPACITY_ROW mode={mode} case={name} target={str(target).lower()} gap={gap(img,b)} exact=true empty=true")
  a,b=group(False),group(True);img=a if old else b
  for role,v in (("ordinary",a),("reference-old",a),("reference-new",b),("empty",a)):put(f"{mode}-group-{role}",v)
  for stage in ("cold","warm","after-clear"):
   put(f"{mode}-group-{stage}",img);targets.add(f"{mode}-group-{stage}.rgba")
   markers.append(f"R77_GPU_OPACITY_GROUP mode={mode} stage={stage} gap={gap(img,b)} shared_mesh_material=true same_source_distinct_transform=true depth_color_exact=true")
  rows.append({"mode":mode,"case":"group","target":True,"gap":gap(img,b)})
  for name,error in DENIALS:
   for role in ("before","after"):put(f"{mode}-deny-{name}-{role}",sentinel())
   markers.append(f"R77_GPU_OPACITY_DENIAL mode={mode} case={name} expected={error} observed={'not-called'if old else error} unchanged=true")
  put(f"{mode}-ordinary-after",literal((1,1)))
  markers.append(f"R77_GPU_OPACITY_MODE mode={mode} targets=8 unresolved={8 if old else 0} healthy=3 denials=17 raw=92")
 for role in ("actual","reference"):markers.append(("adapter","tier1",role,"WebGl2Downlevel",1))
 for role in ("ordinary","reference","empty","ordinary-after"):put(f"tier1-{role}",literal((1,1)))
 for role in ("before","after"):put(f"tier1-{role}",sentinel())
 markers.append(f"R77_GPU_OPACITY_TIER1 observed={'not-called'if old else 'UnsupportedTier'} empty=true ordinary=true untouched=true raw=6")
 markers.append(f"R77_GPU_OPACITY_DONE phase={phase} targets=16 unresolved={16 if old else 0} healthy=6 full_denials=34 tier1_denial=1 raw=234")
 need(len(raw)==234 and len(targets)==20 and len(rows)==22 and sum(x["target"]for x in rows)==16 and sum(bool(x["gap"])for x in rows)==(16 if old else 0),"exact raw and behavioral inventory")
 return raw,markers,targets,rows
def compile_red(log,code):
 s=Path(log).read_text();need(code==101,"missing API actual compile red")
 errs=re.findall(r"^error\[(E\d+)\]: ([^\n]+)",s,re.M)
 need(len(errs)==2 and sorted(k for k,_ in errs)==["E0432","E0599"],"only missing API diagnostics")
 need(any(k=="E0432"and "GpuDrawOpacityMask"in m and "GpuOpacityMaskError"in m for k,m in errs)
      and any(k=="E0599"and "render_with_opacity_masks"in m for k,m in errs),"exact missing types and method")
 need(not re.search(r"^error: (?!could not compile)",s,re.M),"no unrelated compile error")
 return {"exit":101,"diagnostics":errs,"logSHA256":H(Path(log).read_bytes())}
def verify(log,folder,phase,code,prior=None):
 raw,markers,targets,rows=contract(phase)
 s=Path(log).read_text()
 actual=re.findall(r"^(?:test r77_gpu_opacity_map_(?:legacy|desired) \.\.\. )?(R77_GPU_OPACITY_[^\n]+)",s,re.M)
 need(len(actual)==len(markers),"exact marker count/chronology")
 adapters=[]
 for a,b in zip(actual,markers):
  if isinstance(b,tuple):
   _,mode,role,tier,samples=b
   need(a.startswith(f"R77_GPU_OPACITY_ADAPTER mode={mode} role={role} tier={tier} samples={samples} AdapterInfo {{")
        and re.search(r'name: "[^"\n]*llvmpipe[^"\n]*"',a,re.I)
        and 'device_type: Cpu'in a and 'backend: Vulkan'in a,"real native software adapter identity")
   adapters.append(a)
  else:need(a==b,"exact marker "+b)
 need(len(adapters)==6,"two actual device requests each Full1/4/Tier1")
 if phase=="legacy":
  need(code==101 and len(re.findall(r"panicked at",s))==1 and re.search(r"assertion `left == right` failed: R77 independent native green opacity MASK capability\s+left: 16\s+right: 0",s)and re.search(r"test result: FAILED\. 0 passed; 1 failed; 0 ignored;",s),"only deliberate old terminal red")
 else:need(code==0 and "panicked at"not in s and re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored;",s),"exact desired actual success")
 folder=Path(folder)
 need(folder.is_dir()and not folder.is_symlink()and {p.name for p in folder.iterdir()}==set(raw),"exact complete raw inventory")
 r={}
 for n,b in sorted(raw.items()):
  p=folder/n;need(p.is_file()and not p.is_symlink()and p.read_bytes()==b,"complete independent literal "+n);r[n]=row(b)
 out={"verified":True,"phase":phase,"exit":code,"rows":rows,"targets":16,"unresolved":16 if phase=="legacy"else 0,"healthy":6,"rawCount":234,
      "cpuRaw":44,"fullRawPerMode":92,"tier1Raw":6,"actualTypedDenials":0 if phase=="legacy"else 35,"oldNotCalledSentinels":35 if phase=="legacy"else 0,
      "adapters":adapters,"raw":r,"actualLogSHA256":H(Path(log).read_bytes()),"qualification":"Actual native software Vulkan only. Full1/4 nearest decoded green MASK capability; Tier1 old ordinary or typed future rejection, no physical speed/VRAM, generic linear/mips/shadow/depth readback claim. Current CPU independent RGBA oracle and group farther-color occlusion."}
 if prior:
  need(phase=="desired"and prior["verified"]and prior["phase"]=="legacy"and prior["unresolved"]==16 and set(prior["raw"])==set(r),"exact accepted old receipt")
  changed={n for n,v in r.items()if prior["raw"][n]!=v}
  need(changed==targets and len(changed)==20,"precise desired output changes only")
  for n in changed:
   x=n.removesuffix("-actual.rgba")+"-reference-new.rgba" if n.endswith("-actual.rgba")else re.sub(r"-group-(cold|warm|after-clear)\.rgba$","-group-reference-new.rgba",n)
   need(x!=n and r[n]==prior["raw"][x],"new endpoint exact old independent reference "+n)
  out["oldNew"]={"changed":20,"retained":214,"allNewExactOldIndependentReference":True}
 return out
def synthetic(phase):
 _,markers,_,_=contract(phase);lines=[]
 for v in markers:
  if isinstance(v,tuple):
   _,m,r,t,n=v;lines.append(f'R77_GPU_OPACITY_ADAPTER mode={m} role={r} tier={t} samples={n} AdapterInfo {{ name: "llvmpipe SYNTHETIC", device_type: Cpu, backend: Vulkan }}')
  else:lines.append(v)
 if phase=="legacy":lines.extend(["thread 'synthetic' panicked at x:","assertion `left == right` failed: R77 independent native green opacity MASK capability"," left: 16"," right: 0","test result: FAILED. 0 passed; 1 failed; 0 ignored;"])
 else:lines.append("test result: ok. 1 passed; 0 failed; 0 ignored;")
 return "\n".join(lines)+"\n"
def pure():
 o,_,targets,rows=contract("legacy");n,_,_,_=contract("desired")
 need({k for k in o if o[k]!=n[k]}==targets and len(targets)==20,"pure difference scope")
 with tempfile.TemporaryDirectory()as td:
  d=Path(td);a=d/"old";b=d/"new";a.mkdir();b.mkdir()
  for root,data in ((a,o),(b,n)):
   for name,img in data.items():(root/name).write_bytes(img)
  x=d/"old.log";y=d/"new.log";x.write_text(synthetic("legacy"));y.write_text(synthetic("desired"));old=verify(x,a,"legacy",101);verify(y,b,"desired",0,old)
  c=d/"compile";c.write_text('error[E0432]: unresolved imports `tria_wgpu::GpuDrawOpacityMask`, `tria_wgpu::GpuOpacityMaskError`\nerror[E0599]: no method named `render_with_opacity_masks`\nerror: could not compile tria-wgpu\n');compile_red(c,101)
  rejected=0
  def reject(f):
   nonlocal rejected
   try:f()
   except AssertionError:rejected+=1
   else:raise AssertionError("synthetic malformed input accepted")
  orig=x.read_text()
  for s in (orig.replace("llvmpipe SYNTHETIC","Discrete SYNTHETIC",1),orig.replace("role=reference","role=actual",1),orig.replace("targets=16 unresolved=16","targets=15 unresolved=16"),orig.replace("observed=not-called","observed=InvalidDraw",1),orig.replace("left: 16","left: 15")):
   x.write_text(s);reject(lambda:verify(x,a,"legacy",101))
  x.write_text(orig);reject(lambda:verify(x,a,"legacy",0))
  key=next(iter(o));p=a/key;v=p.read_bytes();p.write_bytes(bytes([v[0]^1])+v[1:]);reject(lambda:verify(x,a,"legacy",101));p.write_bytes(v)
  (a/"extra.rgba").write_bytes(v);reject(lambda:verify(x,a,"legacy",101));(a/"extra.rgba").unlink()
  old["raw"][key]={"bytes":len(v),"sha256":"0"*64};reject(lambda:verify(y,b,"desired",0,old))
  c.write_text(c.read_text().replace("E0599","E0308"));reject(lambda:compile_red(c,101))
  orig=y.read_text();y.write_text(orig.replace("observed=UnsupportedTier","observed=not-called"));reject(lambda:verify(y,b,"desired",0))
  need(rejected==11,"exact synthetic negatives")
 return {"pureOnly":True,"syntheticPositive":3,"syntheticRejected":rejected,"rawCount":234,"oldTargets":16,"newTargets":0,"changed":20,"retained":214,"oldRows":rows,"qualification":"Independent synthetic parser and literal controls only, no actual adapter or product runtime."}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--pure",action="store_true");p.add_argument("--phase",choices=("legacy","desired"));p.add_argument("--log");p.add_argument("--raw");p.add_argument("--exit",type=int);p.add_argument("--compile-log");p.add_argument("--compile-exit",type=int);p.add_argument("--old-receipt");p.add_argument("--out")
 a=p.parse_args()
 if a.pure:print(json.dumps(pure(),sort_keys=True));return
 need(a.phase and a.log and a.raw and a.exit is not None and a.out,"actual inputs")
 prior=json.loads(Path(a.old_receipt).read_bytes())if a.old_receipt else None
 q=verify(a.log,a.raw,a.phase,a.exit,prior)
 if a.phase=="legacy":
  need(a.compile_log and a.compile_exit is not None and not prior,"actual old compile proof");q["compile"]=compile_red(a.compile_log,a.compile_exit)
 else:need(prior and not a.compile_log and a.compile_exit is None,"desired actual immutable old join")
 out=Path(a.out);need(not out.exists(),"fresh receipt");out.write_text(json.dumps(q,sort_keys=True,indent=2)+"\n");print(f'PASS R77 {a.phase} raw234 targets16 healthy6 unresolved={q["unresolved"]} denials={q["actualTypedDenials"]} sha256={H(out.read_bytes())}')
if __name__=="__main__":main()
