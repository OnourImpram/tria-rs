#!/usr/bin/env python3
"""Strict actual old/desired baked-lightmap scope, independent complete raw proof."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile

SIZE=96
N=SIZE*SIZE*4
CASES=("primary","complementary","swapped-source-uv0","rotate","negative-repeat",
       "perspective","linear-mip0","mask","metal-ao-vertex","direct-additive","selected-outline",
       "zero-intensity","metal-one","ao-zero","empty-bindings")
TARGETS=set(CASES[:11])
MODES=(("full1","WebGpuFull",1),("full4","WebGpuFull",4),("tier1","WebGl2Downlevel",1))
CPU_ROLES=("ordinary","reference","requested","requested-repeat")
GPU_ROLES=("ordinary","ordinary-repeat","reference","reference-repeat","requested","requested-repeat")
FAIL="R69 native GPU has no explicit baked diffuse irradiance binding"


def need(ok,w):
    if not ok:raise AssertionError(w)


def sha(b):return hashlib.sha256(b).hexdigest()
def byte_row(b):return dict(bytes=len(b),sha256=sha(b))


def data_row(s):
    d={}
    for token in s.split():
        k,sep,v=token.partition("=")
        need(k and sep and v and k not in d,"malformed marker")
        d[k]=v
    return d


def marker(log,prefix):
    out=[]
    for line in log.splitlines():
        if prefix in line:
            need(line.count(prefix)==1,"duplicate marker framing")
            out.append(line.split(prefix,1)[1].strip())
    return out


def exact(a,b):
    need(a=={k:str(v) for k,v in b.items()},("exact marker",a,b))


def path_inventory():
    cpu={f"cpu-{c}-{r}.{ext}" for c in CASES for r in CPU_ROLES for ext in ("rgba","depth-f32le")}
    gpu={f"{mode}-{c}-{r}.rgba" for mode,_,_ in MODES for c in CASES for r in GPU_ROLES}
    gpu|={f"{mode}-linear-mip0-implicit-mip-control.rgba" for mode,_,_ in MODES}
    need((len(cpu),len(gpu))==(120,273),"exact complete scope inventory")
    return cpu,gpu


def read_raw(root,expected):
    need(root.is_dir() and not root.is_symlink() and {p.name for p in root.iterdir()}==expected and
         all(p.is_file() and not p.is_symlink() for p in root.iterdir()),"literal raw inventory")
    out={n:(root/n).read_bytes() for n in sorted(expected)}
    need(all(len(b)==N for b in out.values()),"complete rgba/depth size")
    return out


def pixel(b,x,y):
    i=(y*SIZE+x)*4
    return b[i:i+4]


def rgba(b,case):
    need(len(b)==N and pixel(b,6,6)==bytes((255,0,255,255)) and pixel(b,90,90)==bytes(4),
         "actual unchanged independent non-target sentinel and transparent clear")
    if case=="mask":
        need(pixel(b,24,24)==bytes(4) and pixel(b,72,24)[3]==255 and
             pixel(b,48,48)==bytes((0,0,255,255)), "actual base MASK hole/opaque half and nearer occluder")


def diff(a,b):
    need(len(a)==len(b)==N,"complete image diff dimensions")
    return sum(a[i:i+4]!=b[i:i+4] for i in range(0,N,4))


def alpha_exact(a,b):return a[3::4]==b[3::4]


def selected(log,exit_code,expected):
    need(exit_code==expected,"exact selected exit")
    lines=[l for l in log.splitlines() if l.startswith("test result:")]
    need(len(lines)==1 and ("FAILED. 0 passed; 1 failed;" in lines[0] if expected==101 else "ok. 1 passed; 0 failed;" in lines[0])
         and "0 ignored; 0 measured;" in lines[0],"exact one selected integration test result")


def cpu_verify(log,exit_code,raws):
    selected(log,exit_code,0)
    rows=marker(log,"R69_BAKED_CPU_ROW ")
    need(len(rows)==15 and marker(log,"R69_BAKED_CPU_DONE ")==["rows=15"],"complete CPU source-scope markers")
    for c,m in zip(CASES,rows):
        images={r:raws[f"cpu-{c}-{r}.rgba"] for r in CPU_ROLES}
        depths={r:raws[f"cpu-{c}-{r}.depth-f32le"] for r in CPU_ROLES}
        for b in images.values():rgba(b,c)
        need(len(set(depths.values()))==1,"exact CPU complete depth")
        need(alpha_exact(images["ordinary"],images["reference"]),"exact CPU alpha")
        need(images["requested"]==images["reference"]==images["requested-repeat"],
             "actual independent CPU baked/readback same complete image")
        changed=diff(images["ordinary"],images["reference"])
        need(changed>100 if c in TARGETS else changed==0,"actual independent CPU positive/zero reference")
        exact(data_row(m),dict(case=c,target=int(c in TARGETS),diff=changed,depth_exact="true",requested_exact="true"))
    return dict(cases=15,positive=11,healthy=4,rgba=60,depth=60,allDepthExact=True)


def gpu_verify(log,exit_code,raws,phase):
    old=phase=="old";selected(log,exit_code,101 if old else 0)
    adapters=marker(log,"R69_BAKED_ADAPTER ")
    frames=marker(log,"R69_BAKED_FRAME ")
    rows=marker(log,"R69_BAKED_ROW ")
    mips=marker(log,"R69_BAKED_MIP ")
    mode_done=marker(log,"R69_BAKED_MODE_DONE ")
    need((len(adapters),len(frames),len(rows),len(mips),len(mode_done))==(3,273,45,3,3),
         "all exact current native markers")
    old_total=0;frame_cursor=0;row_cursor=0;proof=[]
    for i,(mode,tier,samples) in enumerate(MODES):
        need(adapters[i].startswith(f"mode={mode} tier={tier} samples={samples} ") and
             "llvmpipe" in adapters[i].lower() and "backend: Vulkan" in adapters[i] and
             "device_type: Cpu" in adapters[i],"actual genuine software Vulkan profile")
        old_count=0
        for c in CASES:
            images={r:raws[f"{mode}-{c}-{r}.rgba"] for r in GPU_ROLES}
            for b in images.values():rgba(b,c)
            a,b,q=(images[r] for r in ("ordinary","reference","requested"))
            need(a==images["ordinary-repeat"] and b==images["reference-repeat"] and
                 q==images["requested-repeat"],"whole native repeated output exact")
            need(alpha_exact(a,b) and alpha_exact(a,q),"complete ordinary coverage alpha retained")
            changed=diff(a,b)
            need(changed>100 if c in TARGETS else changed==0,"actual positive or exact zero reference")
            full_target=mode!="tier1" and c in TARGETS
            was_old=int(old and full_target)
            need(q==(b if full_target and not old else a),"exact actual requested output")
            status=("legacy" if old else "no-active" if c in ("zero-intensity","empty-bindings") else
                    "unsupported-tier" if mode=="tier1" else "applied")
            r=data_row(rows[row_cursor]);row_cursor+=1
            exact(r,dict(mode=mode,case=c,target=int(c in TARGETS),full_target=int(full_target),
                         diff=changed,old=was_old,status=status))
            roles=list(GPU_ROLES)
            if c=="linear-mip0":
                wrong=raws[f"{mode}-{c}-implicit-mip-control.rgba"];rgba(wrong,c)
                md=diff(b,wrong);need(md>5,"genuine implicit minification differs from level-zero reference")
                exact(data_row(mips[i]),dict(mode=mode,case=c,diff=md))
                roles.insert(4,"implicit-mip-control")
            for role in roles:
                frame=data_row(frames[frame_cursor]);frame_cursor+=1
                up=int(frame["mesh_uploads"]);tu=int(frame["texture_uploads"])
                visible=3 if c=="mask" else 2
                need(up>=0 and tu>=0 and (not role.endswith("-repeat") or up+tu==0),
                     "actual warm no mesh/texture upload")
                exact(frame,dict(mode=mode,case=c,role=role,instances=visible,triangles=visible*2,
                                 color_draws=visible,shadow_draws=0,mesh_uploads=up,texture_uploads=tu))
            old_count+=was_old;proof.append(r)
        exact(data_row(mode_done[i]),dict(mode=mode,targets=0 if mode=="tier1" else 11,
                                          old=old_count,mip_controls=1))
        old_total+=old_count
    need((frame_cursor,row_cursor,old_total)==(273,45,22 if old else 0),"exact old active/full controls")
    need(marker(log,"R69_BAKED_DONE ")==[f"modes=3 rows=45 old={old_total}"],"sole actual terminal classification")
    need((FAIL in log)==old and (log.count(FAIL)==1 if old else True),"only intended old terminal failure")
    return dict(cases=45,fullTargets=22,legacyFallbackPositive=11,zeroControls=12,oldRed=old_total,
                rgba=273,perModeRows=proof,adapters=adapters,mipControls=3)


def prior_verify(old_raw,new_raw,old_receipt,old_cpu,new_cpu):
    need(old_receipt["verified"] is True and old_receipt["phase"]=="old" and
         old_receipt["gpu"]["oldRed"]==22 and old_receipt["counts"]=={"cpu":120,"gpu":273},
         "exact admitted prior actual old receipt")
    maps={"cpu":old_cpu,"gpu":old_raw}
    need(old_receipt["raw"]=={k:{n:byte_row(b) for n,b in sorted(v.items())} for k,v in maps.items()},
         "every prior literal original complete hash")
    need(old_cpu==new_cpu,"all120 prior CPU complete bytes retained")
    need(set(old_raw)==set(new_raw),"all prior/current GPU raw paths")
    expect={f"{mode}-{c}-{role}.rgba" for mode in ("full1","full4") for c in TARGETS
            for role in ("requested","requested-repeat")}
    changed={n for n in old_raw if old_raw[n]!=new_raw[n]}
    need(changed==expect and len(changed)==44,"exact expected old-to-desired full-byte change set")
    for n in expect:
        stem=n.removesuffix("-requested-repeat.rgba") if n.endswith("-requested-repeat.rgba") else n.removesuffix("-requested.rgba")
        need(new_raw[n]==old_raw[stem+"-reference.rgba"],"literal prior independent same-mode reference")
    return dict(exact=True,changedGpu=44,retainedGpu=229,retainedCpu=120,totalRaw=393)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--phase",choices=("old","corrected"),required=True)
    for k in ("cpu-log","gpu-log","cpu-raw","gpu-raw","out"):
        p.add_argument("--"+k,type=Path,required=True)
    for k in ("cpu-exit","gpu-exit"):
        p.add_argument("--"+k,type=int,required=True)
    for k in ("prior-cpu-raw","prior-gpu-raw","prior-receipt"):
        p.add_argument("--"+k,type=Path)
    a=p.parse_args()
    need(not a.out.exists(),"fresh independent receipt")
    cpu_paths,gpu_paths=path_inventory()
    cpu=read_raw(a.cpu_raw,cpu_paths);gpu=read_raw(a.gpu_raw,gpu_paths)
    c=cpu_verify(a.cpu_log.read_text(),a.cpu_exit,cpu)
    g=gpu_verify(a.gpu_log.read_text(),a.gpu_exit,gpu,a.phase)
    r=dict(verified=True,phase=a.phase,cpu=c,gpu=g,counts={"cpu":120,"gpu":273},
           raw={k:{n:byte_row(b) for n,b in sorted(v.items())} for k,v in (("cpu",cpu),("gpu",gpu))},
           qualification="Actual native per-backend full bytes and independently authored Lambertian emission references; no cross-backend byte equality, physical device performance, or general Three.js parity.")
    if a.phase=="corrected":
        need(a.prior_cpu_raw and a.prior_gpu_raw and a.prior_receipt,"corrected requires literal prior original")
        old_cpu=read_raw(a.prior_cpu_raw,cpu_paths);old_gpu=read_raw(a.prior_gpu_raw,gpu_paths)
        old=json.loads(a.prior_receipt.read_bytes())
        r["priorParity"]=prior_verify(old_gpu,gpu,old,old_cpu,cpu)
        r["priorReceiptSha256"]=sha(a.prior_receipt.read_bytes())
    else:
        need(not a.prior_cpu_raw and not a.prior_gpu_raw and not a.prior_receipt,"old independent genuine baseline")
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
    print("R69_BAKED_INDEPENDENT_PASS",a.phase,g["oldRed"],len(cpu)+len(gpu))


if __name__=="__main__":main()
