#!/usr/bin/env python3
"""R85 frozen complete raw/actual queue-call guard; no runtime execution."""
import argparse, ast, hashlib, json, re
from pathlib import Path

MODES = ("full1", "full4")
DIFFUSE = ("zero", "negative-zero", "plus45", "minus45", "plus90", "minus90", "plus180", "minus180")
SPECULAR = ("zero", "negative-zero", "plus90", "minus90", "plus180", "minus180")
CHARTS = {**{f"diffuse-{a}": a not in DIFFUSE[:2] for a in DIFFUSE},
          **{f"specular-{a}": a not in SPECULAR[:2] for a in SPECULAR},
          "direct-zero": False, "direct-plus90": False}
# source key, actual old uploads, actual strict uploads, ordinary-only flag.
LIFE = {
    "cold-a": ("A",5,5,False), "warm-angle": ("A",0,0,False),
    "source-b": ("B",5,5,False), "resume-a": ("A",5,5,False),
    "cow-a": ("C",5,5,False), "resume-snapshot": ("A",5,5,False),
    "same-revision-reshape": ("S",5,5,False), "resume-shape": ("A",5,5,False),
    "sh-edit": ("A",0,0,False), "intensity-edit": ("A",0,0,False),
    "ordinary-same": ("A",0,0,True), "after-clear": ("A",0,0,False),
    "ordinary-no-ibl": (None,0,0,True), "resume-after-no-ibl": ("A",0,0,False),
    "ordinary-source-b": ("B",5,5,True),
    "strict-after-ordinary-upload": ("B",0,5,False), "strict-b-warm": ("B",0,0,False),
    "retry-aborted-a": ("A",0,5,False), "ordinary-after-abort": ("B",0,5,True),
    "strict-after-ordinary-recovery": ("B",0,5,False), "warm-after-abort": ("B",0,0,False),
    "backend-recovery": ("B",0,5,False), "warm-recovered": ("B",0,0,False),
    "original-device-still-warm": ("B",0,0,False),
}
DENIALS = {
    **{n:"InvalidYaw" for n in ("yaw-nan","yaw-inf","yaw-negative-inf","yaw-nextup","yaw-nextdown","yaw-periodic-positive","yaw-periodic-negative")},
    **{n:"InvalidSource" for n in ("source-absent-zero","source-procedural","shape-zero","shape-mismatch","shape-too-large","radiance-negative","radiance-nan")},
    "radiance-nextup-generic-cached":"SourceRange", "sh-nextup":"SourceRange", "sh-sum-nextup":"SourceRange",
    "sh-nan":"InvalidSource", "intensity-nextup":"SourceRange", "intensity-negative":"InvalidSource", "intensity-inf":"InvalidSource",
    **{n:"UnsupportedFrame" for n in ("profile-bloom","profile-exposure","mat-blend","mat-alpha-mask","mat-clearcoat","mat-transmission","mat-anisotropy","draw-selected","draw-hidden-selected","draw-caster","draw-reflected")},
    "invalid-clear":"Frame", "target-linear":"Target","target-no-attachment":"Target",
}
TIER1_DENIALS = {n:"UnsupportedTier" for n in ("tier1-zero","tier1-negative-zero","tier1-positive")}
ABORTS = ("abort-to-a","abort-to-b","consumed-fault-boundary")
BOUNDS = ("source-bound","sh-bound","outer-bound")
MIPS = [(0,64,196608),(1,32,49152),(2,16,12288),(3,8,3072),(4,4,768)]
SENTINEL = bytes([17,83,149,211]) * 4096
assert len(CHARTS)==16 and sum(CHARTS.values())==10 and len(LIFE)==24 and len(DENIALS)==35
def sha(b): return hashlib.sha256(b).hexdigest()
def trace_sequence(old):
    rows=[]
    for _ in MODES:
        for i in range(len(CHARTS)): rows.extend([5 if i==0 else 0,0,5 if i==0 else 0])
        key=None
        for n,(map_key,prev,want,ordinary) in LIFE.items():
            if n in ("retry-aborted-a","ordinary-after-abort"): rows.append(5)
            if n=="backend-recovery": rows.extend([0] if old else [0,0])
            if n=="original-device-still-warm": rows.append(5)
            if map_key is None: rows.extend([0,0])
            else:
                rows.extend([5 if map_key!=key else 0,0,prev if old else want])
                key=map_key
        for k in (5,5,0): rows.extend([k,0,k])
        rows.extend([5]+[0]*35+[0])
    rows.extend([5,0,0,0,0])
    return rows
def raw_inventory():
    names=set()
    def add(m,n,roles): names.update(f"{m}/{n}-{r}.rgba" for r in roles)
    for m in MODES:
        for n in list(CHARTS)+list(LIFE)+list(BOUNDS): add(m,n,("baseline","reference","request"))
        for n in list(DENIALS)+list(ABORTS): add(m,n,("sentinel-before","sentinel-after"))
        for n in ("before-denials","after-denials","independent-device-cold"): add(m,n,("request",))
    add("tier1","ordinary",("cold","warm"))
    for n in TIER1_DENIALS: add("tier1",n,("sentinel-before","sentinel-after"))
    assert len(names)==424
    return names
def image_checks(img, spec):
    assert len(img)==16384
    rectangles=((8,8,28,56),(36,8,56,56)) if spec else ((8,8,24,24),(40,8,56,24),(8,40,24,56),(40,40,56,56))
    for y in range(64):
        for x in range(64):
            p=img[(y*64+x)*4:(y*64+x+1)*4]
            assert p[3]==255
            if not any(l<=x<r and t<=y<b for l,t,r,b in rectangles): assert p==bytes([0,0,0,255])
            if not spec and 40<=x<56 and 40<=y<56: assert p==bytes([255,0,255,255])
def audit_raw(root, old):
    assert root.is_dir()
    actual={str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    assert actual==raw_inventory(), (sorted(actual-raw_inventory()),sorted(raw_inventory()-actual))
    data={n:(root/n).read_bytes() for n in actual}
    assert all(len(b)==16384 for b in data.values())
    def get(m,n,r): return data[f"{m}/{n}-{r}.rgba"]
    for m in MODES:
        for n,intent in CHARTS.items():
            a,b,c=(get(m,n,r) for r in ("baseline","reference","request"))
            assert (a!=b)==intent, (m,n,"intent")
            assert c==(a if old else b), (m,n,"request")
            for image in (a,b,c): image_checks(image,n.startswith("specular-"))
        for n,(_,_,_,ordinary) in LIFE.items():
            a,b,c=(get(m,n,r) for r in ("baseline","reference","request"))
            assert c==(a if old or ordinary else b), (m,n,"lifecycle")
            # Exactly one yaw-neutral cold, four ordinary controls, 19
            # nonzero strict request rows, all independently visible.
            assert (a!=b)==(not ordinary and n!="cold-a"), (m,n,"lifecycle intended gap")
        for n in BOUNDS:
            a,b,c=(get(m,n,r) for r in ("baseline","reference","request"))
            assert a==b==c
        for n in list(DENIALS)+list(ABORTS):
            assert get(m,n,"sentinel-before")==get(m,n,"sentinel-after")==SENTINEL
        assert get(m,"before-denials","request")==get(m,"after-denials","request")
        assert get(m,"independent-device-cold","request")==get(m,"source-b","request")
        assert get(m,"source-b","request")!=get(m,"resume-a","request")
        assert get(m,"cow-a","request")!=get(m,"resume-a","request")
        assert get(m,"warm-angle","request")==get(m,"resume-snapshot","request")==get(m,"resume-shape","request")==get(m,"after-clear","request")==get(m,"retry-aborted-a","request")
        assert get(m,"source-b","request")==get(m,"backend-recovery","request")==get(m,"warm-recovered","request")==get(m,"original-device-still-warm","request")
    assert get("tier1","ordinary","cold")==get("tier1","ordinary","warm")
    for n in TIER1_DENIALS: assert get("tier1",n,"sentinel-before")==get("tier1",n,"sentinel-after")==SENTINEL
    return data
def audit_log(path,old,old_red):
    s=path.read_text()
    def records(prefix): return re.findall(r"(?m)"+prefix+r"[^\r\n]*",s)
    actual=[]
    for l in records("R85_UPLOAD_TRACE "):
        m=re.fullmatch(r"R85_UPLOAD_TRACE expected=(0|5) actual=(.*)",l)
        assert m,l
        count=int(m[1]); items=ast.literal_eval(m[2])
        assert items==(MIPS if count else []),l
        actual.append(count)
    assert actual==trace_sequence(old), (len(actual),len(trace_sequence(old)))
    for m in MODES:
        for name,intent in CHARTS.items():
            expected=f"R85_CHART mode={m} name={name} intended_difference={str(intent).lower()} old={str(old).lower()} full=true"
            assert s.count(expected)==1, expected
        assert s.count(f"R85_CHART_TERMINAL mode={m} charts=16 gaps=10")==1
        for n,(_,a,b,ordinary) in LIFE.items():
            expected=f"R85_LIFECYCLE mode={m} name={n} ordinary={str(ordinary).lower()} uploads={a if old else b} full=true"
            assert s.count(expected)==1, expected
        assert s.count(f"R85_LIFECYCLE_TERMINAL mode={m} phase_rows=24 peer=1 injected=2 actual_callback=1")==1
        assert s.count(f"R85_DEVICE_PEER mode={m} cold_uploads=5 full=true")==1
        assert s.count(f"R85_BOUNDS mode={m} source=256 sh_abs_sum=1024 outer_intensity=4 accepted=3")==1
        for n in ABORTS[:2]:
            assert s.count(f"R85_INJECTED_ABORT mode={m} name={n} actual_writes=5 target_unchanged=true actual_fault=false")==1
        assert s.count(f"R85_CONSUMED_BACKEND mode={m} real_callback=true consumed_once=true strict_attempted={str(not old).lower()} writes=0 target_unchanged=true")==1
    for m in (*MODES,"tier1"):
        denials=TIER1_DENIALS if m=="tier1" else DENIALS
        for n,v in denials.items():
            expected=f"R85_DENIAL mode={m} name={n} expected={v} actual_typed={str(not old).lower()} writes=0 target_unchanged=true"
            assert s.count(expected)==1,expected
        assert s.count(f"R85_DENIAL_TERMINAL mode={m} attempts={len(denials)} typed={str(not old).lower()}")==1
    expected_lifecycle=[]
    for m in MODES:
        for n,(_,a,b,ordinary) in LIFE.items():
            expected_lifecycle.append(f"R85_LIFECYCLE mode={m} name={n} ordinary={str(ordinary).lower()} uploads={a if old else b} full=true")
        for n,uploads in zip(BOUNDS,(5,5,0)):
            expected_lifecycle.append(f"R85_LIFECYCLE mode={m} name={n} ordinary=false uploads={uploads} full=true")
    assert len(records("R85_CHART "))==32
    assert len(expected_lifecycle)==54 and records("R85_LIFECYCLE ")==expected_lifecycle
    assert len(records("R85_DENIAL "))==73 and len(records("R85_INJECTED_ABORT "))==4
    assert len(records("R85_CONSUMED_BACKEND "))==2
    adapters=records("R85_ADAPTER ")
    assert len(adapters)==18,adapters
    identities=[]
    for l in adapters:
        assert "backend: Vulkan" in l and "device_type: Cpu" in l and "llvmpipe" in l.lower()
        identities.append(l.split(" info=",1)[1])
    assert len(set(identities))==1
    assert s.count("R85_TIER1_ORDINARY cold=5 warm=0 exact=true")==1
    terminal=f"R85_TERMINAL lane={'legacy' if old else 'desired'} unresolved={20 if old else 0} typed_denials={0 if old else 73}"
    assert s.count(terminal)==1
    if old_red:
        assert old and "R85 exact intended old orientation gaps" in s and re.search(r"test result: FAILED\. 0 passed; 1 failed;",s)
    else:
        assert re.search(r"test result: ok\. 1 passed; 0 failed;",s) and "R85 exact intended old orientation gaps" not in s
    return {"adapter":identities[0],"trace_rows":len(actual),"cube_writes":sum(actual),"cube_payload_bytes":sum(actual)//5*sum(t[2] for t in MIPS)}
def compile_red(p):
    s=p.read_text()
    blocks=re.split(r"(?m)^error\[(E\d+)\]:\s*",s)
    found=[]
    for code,body in zip(blocks[1::2],blocks[2::2]):
        title=body.splitlines()[0]
        loc=re.search(r"(?m)^\s*-->\s+(?:crates/tria-wgpu/)?src/r85_ibl_yaw_desired\.rs:(\d+):\d+\s*$",body)
        assert loc,(code,title)
        line=int(loc[1])
        assert (code=="E0432" and "unresolved import" in title and "GpuEnvironmentLightingYawError" in title) or (code=="E0599" and "no method named" in title and "render_with_environment_lighting_yaw" in title),(code,title)
        found.append((code,line))
    assert sorted(found)==sorted([("E0432",4),("E0599",8),("E0599",12),("E0599",18),("E0599",24)]),found
    errors=[code for code,_ in found]
    plain=re.findall(r"(?m)^error:([^\r\n]*)",s)
    assert len(plain)==1 and "could not compile" in plain[0],plain
    return {"exact_missing_code_counts":{k:errors.count(k) for k in sorted(set(errors))},"sha256":sha(p.read_bytes())}

def main():
    a=argparse.ArgumentParser()
    a.add_argument("--lane",choices=("old-red","legacy","desired"),required=True)
    a.add_argument("--raw",type=Path,required=True);a.add_argument("--log",type=Path,required=True)
    a.add_argument("--compile",type=Path);a.add_argument("--prior",type=Path)
    a.add_argument("--out",type=Path,required=True)
    o=a.parse_args(); old=o.lane!="desired"
    raw=audit_raw(o.raw,old)
    trace=audit_log(o.log,old,o.lane=="old-red")
    proof={"lane":o.lane,"raw_count":len(raw),"raw_bytes":sum(map(len,raw.values())),
        "raw":{n:{"bytes":len(b),"sha256":sha(b)} for n,b in sorted(raw.items())},
        "log":{"bytes":o.log.stat().st_size,"sha256":sha(o.log.read_bytes())},"trace":trace}
    if o.lane=="old-red":
        assert o.compile is not None and o.prior is None
        proof["compile_red"]=compile_red(o.compile)
    elif o.prior is not None:
        prior=audit_raw(o.prior,True)
        changed=sorted(n for n in raw if raw[n]!=prior[n])
        want=set()
        if not old:
            for m in MODES:
                want.update(f"{m}/{n}-request.rgba" for n,red in CHARTS.items() if red)
                want.update(f"{m}/{n}-request.rgba" for n,(_,_,_,ordinary) in LIFE.items() if not ordinary and n!="cold-a")
                want.add(f"{m}/independent-device-cold-request.rgba")
        assert set(changed)==want,(changed,sorted(want))
        proof["prior_exact_comparison"]={"changed":changed,"changed_count":len(changed),"retained":len(raw)-len(changed)}
    else:
        raise AssertionError("corrected or retained actual requires prior full raw")
    o.out.write_text(json.dumps(proof,sort_keys=True,indent=2)+"\n")
    print("R85 independent raw and actual upload chronology guard PASS",o.lane,len(raw),trace)
if __name__=="__main__": main()
