#!/usr/bin/env python3
"""Invented parser cases only; these do not certify native output."""
import runpy
from pathlib import Path
V=runpy.run_path(str(Path(__file__).resolve().with_name("verify-r70-baked-residency.py")))
N=96*96*4
def pane(rgb):
    a=bytearray(N)
    for y in range(36,60):
        for x in range(36,60):
            i=(y*96+x)*4;a[i:i+4]=bytes((*rgb,255))
    return bytes(a)
dark=pane((0,0,0));lod=pane((180,120,0));mipped=pane((80,70,20))
def make(old):
    raw={};log=[]
    for mode,tier,samples in V["MODES"]:
        t=mode=="tier1";log.append(f'R70_BAKED_MIP_ADAPTER mode={mode} tier={tier} samples={samples} AdapterInfo {{ name: "llvmpipe", backend: Vulkan, device_type: Cpu }}')
        for c,auth,M,imp in V["CASES"]:
            ordinary=mipped if imp else lod;baked=dark if t else lod
            values=[dark,lod,ordinary,dark,baked,baked,ordinary,ordinary,baked,ordinary,baked,dark]
            active=0 if t else M if old else 1
            prom=int(not old and not t and M>1);red=int(old and not t and M>1);seen=0 if t else 1
            expected=[(0,1,0,0),(0,0,1,1),(M,0,1,2),(0,1,0,0),(active,0,seen,seen),(active,0,0,seen),
                      (M,0,int(t)+prom,1),(M,0,0,1),(M,0,0,1),(M,1,1,1),(M,0,0,1),(0,0,0,0)]
            for r,b,(m,mu,tu,res) in zip(V["ROLES"],values,expected):
                raw[f"{mode}-{c}-{r}.rgba"]=b
                log.append(f"R70_BAKED_MIP_ROW mode={mode} case={c} role={r} mips={m} logical_bytes={ {0:0,1:16384,7:21844}[m]} mesh_uploads={mu} texture_uploads={tu} resident_textures={res}")
            log.append(f"R70_BAKED_MIP_CASE mode={mode} case={c} authored_mips={auth} ordinary_mips={M} baked_mips={active} implicit_diff={576 if imp else 0} old={red} promoted={prom} handle_exact=true retirement_exact=true invalid_zero_exact=true")
    log.append(f"R70_BAKED_MIP_DONE modes=3 cases=15 raw=180 old={8 if old else 0}")
    if old:log.append(V["FAIL"])
    log.append("test result: "+("FAILED. 0 passed; 1 failed;" if old else "ok. 1 passed; 0 failed;")+" 0 ignored; 0 measured;")
    return "\n".join(log),raw
old,raw=make(True);new,raw2=make(False)
assert V["verify"](old,101,raw,"old")["oldRed"]==8
assert V["verify"](new,0,raw2,"corrected")["oldRed"]==0 and raw==raw2
neg=0
def bad(f):
    global neg
    try:f()
    except AssertionError:neg+=1
    else:raise AssertionError("negative passed")
bad(lambda:V["verify"](old,0,raw,"old"))
bad(lambda:V["verify"](new.replace("promoted=1","promoted=0",1),0,raw2,"corrected"))
bad(lambda:V["verify"](old.replace("mips=7 logical_bytes=21844","mips=1 logical_bytes=16384",1),101,raw,"old"))
bad(lambda:V["verify"](old.replace("backend: Vulkan","backend: Gl",1),101,raw,"old"))
bad(lambda:V["verify"](new.replace("handle_exact=true","handle_exact=false",1),0,raw2,"corrected"))
bad(lambda:V["verify"](old,101,{**raw,"full1-linear-stored-baked-cold.rgba":dark},"old"))
bad(lambda:V["verify"](new,0,{**raw2,"full4-linear-autogen-ordinary-after-baked.rgba":lod},"corrected"))
bad(lambda:V["verify"](old.replace("resident_textures=2","resident_textures=1",1),101,raw,"old"))
assert neg==8
print("R70_BAKED_MIP_SYNTHETIC_PASS positives=2 negatives=8; invented evidence only")
