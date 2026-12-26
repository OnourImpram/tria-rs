#!/usr/bin/env python3
"""Pure invented buffers/markers for verifier positive/negative tests, NOT rendering."""
import copy
from pathlib import Path
import runpy
M=runpy.run_path(str(Path(__file__).with_name("verify-r69-gpu-baked-lightmap.py")))
C,T,MR,GR,CR=M["CASES"],M["TARGETS"],M["MODES"],M["GPU_ROLES"],M["CPU_ROLES"]
N,S=M["N"],M["SIZE"]
def img(c,positive):
    a=bytearray(N)
    def setp(x,y,v):
        i=(y*S+x)*4;a[i:i+4]=bytes(v)
    for y in range(12,84):
        for x in range(12,84):
            if c=="mask" and x<48:continue
            setp(x,y,(0,110 if positive else 0,0,255))
    if c=="mask":
        for y in range(42,54):
            for x in range(42,54):setp(x,y,(0,0,255,255))
    for y in range(12):
        for x in range(12):setp(x,y,(255,0,255,255))
    return bytes(a)
def marker(prefix,**v):return prefix+" "+" ".join(f"{k}={x}" for k,x in v.items())
cpu={};cl=[]
for c in C:
    a,b=img(c,False),img(c,c in T)
    for r,v in zip(CR,(a,b,b,b)):
        cpu[f"cpu-{c}-{r}.rgba"]=v;cpu[f"cpu-{c}-{r}.depth-f32le"]=bytes(N)
    cl.append(marker("R69_BAKED_CPU_ROW",case=c,target=int(c in T),diff=M["diff"](a,b),depth_exact="true",requested_exact="true"))
cl.extend(["R69_BAKED_CPU_DONE rows=15","test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 99 filtered out; finished in 0.00s"])
c_log="\n".join(cl)+"\n"
def fake(old):
    raw={};log=[]
    for mode,tier,samples in MR:
        log.append(f"R69_BAKED_ADAPTER mode={mode} tier={tier} samples={samples} SYNTHETIC llvmpipe backend: Vulkan device_type: Cpu")
        for c in C:
            a,b=img(c,False),img(c,c in T)
            full=c in T and mode!="tier1"
            q=b if full and not old else a
            roles=list(zip(GR,(a,a,b,b,q,q)))
            if c=="linear-mip0":
                roles.insert(4,("implicit-mip-control",a))
                log.append(marker("R69_BAKED_MIP",mode=mode,case=c,diff=M["diff"](b,a)))
            for r,v in roles:
                raw[f"{mode}-{c}-{r}.rgba"]=v
                n=3 if c=="mask" else 2
                log.append(marker("R69_BAKED_FRAME",mode=mode,case=c,role=r,instances=n,triangles=2*n,color_draws=n,shadow_draws=0,mesh_uploads=0,texture_uploads=0))
            status="legacy" if old else "no-active" if c in ("zero-intensity","empty-bindings") else "unsupported-tier" if mode=="tier1" else "applied"
            log.append(marker("R69_BAKED_ROW",mode=mode,case=c,target=int(c in T),full_target=int(full),diff=M["diff"](a,b),old=int(old and full),status=status))
        log.append(marker("R69_BAKED_MODE_DONE",mode=mode,targets=0 if mode=="tier1" else 11,old=11 if old and mode!="tier1" else 0,mip_controls=1))
    log.append(f"R69_BAKED_DONE modes=3 rows=45 old={22 if old else 0}")
    if old:log.append(M["FAIL"])
    log.append("test result: "+("FAILED. 0 passed; 1 failed;" if old else "ok. 1 passed; 0 failed;")+" 0 ignored; 0 measured; 100 filtered out; finished in 0.00s")
    return raw,"\n".join(log)+"\n"
old,ol=fake(True);new,nl=fake(False)
cpu_rec=M["cpu_verify"](c_log,0,cpu)
old_rec=M["gpu_verify"](ol,101,old,"old");new_rec=M["gpu_verify"](nl,0,new,"corrected")
prior={"verified":True,"phase":"old","gpu":old_rec,"counts":{"cpu":120,"gpu":273},
       "raw":{k:{n:M["byte_row"](v) for n,v in x.items()} for k,x in (("cpu",cpu),("gpu",old))}}
assert M["prior_verify"](old,new,prior,cpu,cpu)["changedGpu"]==44
assert M["path_inventory"]()==(set(cpu),set(old))
def reject(fn):
    try:fn()
    except (AssertionError,KeyError):return
    raise AssertionError("accepted corrupt synthetic case")
checks=0
for bad in [ol.replace("llvmpipe","wrong",1),ol.replace("old=22","old=0",1),
            ol.replace("shadow_draws=0","shadow_draws=1",1),ol.replace("depth_exact=true","no",1) if "depth_exact=true" in ol else ol.replace("status=legacy","status=applied",1),
            ol.replace("role=ordinary-repeat instances=2 triangles=4 color_draws=2 shadow_draws=0 mesh_uploads=0",
                       "role=ordinary-repeat instances=2 triangles=4 color_draws=2 shadow_draws=0 mesh_uploads=1",1)]:
    reject(lambda b=bad:M["gpu_verify"](b,101,old,"old"));checks+=1
for path,replacement in [
    ("full1-primary-reference.rgba",old["full1-primary-ordinary.rgba"]),
    ("full1-linear-mip0-implicit-mip-control.rgba",old["full1-linear-mip0-reference.rgba"]),
    ("full4-mask-requested.rgba",bytes(N)),
]:
    bad=dict(old);bad[path]=replacement;reject(lambda b=bad:M["gpu_verify"](ol,101,b,"old"));checks+=1
bad=dict(cpu);bad["cpu-primary-requested.depth-f32le"]=bytes([1])*N
reject(lambda:M["cpu_verify"](c_log,0,bad));checks+=1
bad=dict(new);bad["full1-primary-requested.rgba"]=old["full1-primary-requested.rgba"]
reject(lambda:M["prior_verify"](old,bad,prior,cpu,cpu));checks+=1
bad_receipt=copy.deepcopy(prior);bad_receipt["raw"]["gpu"]["full1-primary-reference.rgba"]["sha256"]="0"*64
reject(lambda:M["prior_verify"](old,new,bad_receipt,cpu,cpu));checks+=1
reject(lambda:M["gpu_verify"](ol,0,old,"old"));checks+=1
assert checks==12
print("R69_BAKED_SYNTHETIC_PASS positives=5 negatives=12; not native evidence")
