#!/usr/bin/env python3
"""Strict independent actual R81 point-shadow evidence classifier; no render."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

TEST = "gpu::r81_point_shadow_face_tests::r81_actual_point_shadow_face_batches"
MODES = [("full1", "WebGpuFull", 1), ("full4", "WebGpuFull", 4), ("tier1", "WebGl2Downlevel", 1)]
PIXELS = 128 * 128
RES = 1024
ROW = re.compile(
    r"R81_SHADOW_ROW mode=([a-z0-9]+) role=([a-z0-9-]+) "
    r"layers=(\d+) extent=(\d+) allocation=(\d+) passes=(\d+) draws=(\d+) records=(\d+) indices=(\d+) "
    r"color=(\d+) triangles=(\d+) visible=(\d+) first_instance=([01]) intended=([01]) lit=(\d+)$"
)
KEYS = ("layers", "extent", "allocation", "passes", "draws", "records", "indices",
        "color", "triangles", "visible", "first_instance", "intended", "lit")
ADAPTER = re.compile(
    r'R81_SHADOW_ADAPTER mode=([a-z0-9]+) tier=(WebGpuFull|WebGl2Downlevel) samples=(1|4) '
    r'hdr=Rgba16Float (AdapterInfo \{ name: "llvmpipe[^"]*", vendor: 65541, device: 0, device_type: Cpu, '
    r'driver: "llvmpipe", driver_info: "Mesa [^"]+", backend: Vulkan \})$'
)
AXES = [(0, 1), (0, -1), (1, 1), (1, -1), (2, 1), (2, -1)]
# Existing physical shadow array rule: at least four array layers,
# and an extra layer for multiples of six to avoid GL cube-map binding.
ALLOCATIONS = {0: 0, 1: 4, 6: 7, 8: 8}


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def metadata(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def group(first, count, faces):
    return (first, count, faces)


def primary_groups():
    # Independent interval geometry from the authored 8x4 grid of cube
    # centers. Each cube has half extent1/8. For either signed world axis,
    # the relevant point-face has positive W>=31/8 and transverse <=1.
    # For the opposite face W<=-31/8. Other axes have W<=1 while the
    # major transverse coordinate is >=31/8; padded plane still excludes.
    # This analytic margin check is not a production culler or a runtime
    # count: actual call stream below must match every original range.
    groups = []
    edge = 1 + 8 / RES
    for face, (major, sign) in enumerate(AXES):
        transverse = [a for a in range(3) if a != major]
        for j in range(8):
            corners = []
            for k in range(4):
                center = [0., 0., 0.]
                center[major] = 4 * sign
                center[transverse[0]] = (j-3.5)/4
                center[transverse[1]] = (k-1.5)/2
                for bits in range(8):
                    corners.append(tuple(c + (.125 if bits & (1 << a) else -.125)
                                         for a, c in enumerate(center)))
            # Independent signs of the actual padded cardinal projection:
            # need a single strictly negative side for every box corner.
            for other, (dim, direction) in enumerate(AXES):
                sides = [tuple(p[dim]*direction + orient*p[t]/edge for p in corners)
                         for t in range(3) if t != dim for orient in [-1, 1]]
                if other == face:
                    need(min(min(side) for side in sides) > 2.8, "own face inside")
                else:
                    need(min(max(side) for side in sides) < -2.8, "other face excludes")
            ordinal = face*8+j
            groups.append(group(1+ordinal*4, 4, (face,)))
    return groups


def cases():
    rows = []
    def add(name, layers=0, res=0, groups=(), visible=1):
        rows.append((name, layers, res, tuple(groups), visible))
    def pair(name, layers, res, groups, visible=1):
        add(name+"-open", visible=visible)
        add(name, layers, res, groups, visible)
    p = primary_groups()
    for face in range(6):
        pair(f"axis-{face}", 6, RES, p)
    add("warm-open")
    add("warm-start", 6, RES, [group(1, 1, (0,))])
    add("warm-moved", 6, RES, [group(1, 1, (4,))])
    pair("seam", 6, RES, [group(1, 1, (0, 4))])
    pair("broad", 6, RES, [group(1, 6, tuple(range(6)))])
    pair("posed", 6, RES, [group(1, 2, tuple(range(6)))])
    add("origin", 6, RES, [group(1, 1, tuple(range(6)))])
    pair("visible", 6, RES, [group(1, 1, (4,)), group(2, 1, (1,))], 2)
    pair("spot", 1, RES, [group(1, 1, (0,))])
    pair("directional", 1, 128, [group(1, 1, (0,))])
    pair("mixed", 8, 128, [group(1, 1, tuple(range(8)))])
    add("empty")
    add("filtered")
    need(len(rows) == 32 and len({x[0] for x in rows}) == 32, "role inventory")
    return rows


def call_rows(groups, layers, first_instance, legacy):
    # Existing ordered shadow pass: layer-major, then original packed
    # visible and hidden opaque group ranges; no new split/reorder.
    return [(layer, start, start+count, 36, first_instance)
            for layer in range(layers) for start,count,faces in groups
            if legacy or layer in faces]


def encode(rows):
    return b"".join(struct.pack("<5I", *r) for r in rows)


def image_metrics(data):
    need(len(data) == PIXELS*4, "complete RGBA length")
    need(data[3::4] == b"\xff"*PIXELS, "opaque display alpha")
    return sum(max(data[i:i+3]) >= 32 for i in range(0,len(data),4))


def darker(open_, blocked):
    return sum(any(open_[i+k] - blocked[i+k] >= 8 for k in range(3))
               for i in range(0,len(open_),4))


def audit(log, raw, phase, status, prior=None):
    old = phase == "legacy"
    rows = cases()
    expected_names = {f"{mode}-{role}.{suffix}" for mode,_,_ in MODES
                      for role,*_ in rows for suffix in ("rgba","calls")}
    need(set(raw) == expected_names and len(raw) == 192, "exact all raw inventory")
    need(status == (101 if old else 0), "actual process exit")
    selected = re.findall(r"test result: (FAILED|ok)\. (\d+) passed; (\d+) failed; (\d+) ignored; 0 measured; \d+ filtered out;",log)
    need(selected == ([("FAILED","0","1","0")] if old else [("ok","1","0","0")]),"sole selected test status")
    need("running 1 test" in log and TEST in log, "exact selected test")
    panic = re.findall(r"thread '[^']+'[^\n]*panicked at [^\n]+", log)
    if old:
        need(len(panic)==1 and TEST in panic[0] and "R81 redundant indexed point-shadow face batch submissions" in log
             and re.search(r"left: 30\s+right: 0", log), "sole intended terminal assertion")
    else:
        need(not panic and "R81 redundant indexed point-shadow face batch submissions" not in log, "no panic")
    # Extract only actual producer-tagged lines; first marker may follow
    # libtest's inline 'test ... ... ' prefix.
    markers = [line[line.index("R81_SHADOW_"):] for line in log.splitlines() if "R81_SHADOW_" in line]
    need(len(markers) == 3*(1+32+1)+1, "exact complete marker count")
    cursor = iter(markers)
    adapter = None
    total_intents=0
    sums = {"draws":0,"records":0,"indices":0,"point_faces_only_draws":0,"point_faces_only_records":0,"point_faces_only_indices":0}
    amounts = {}
    positive = {}
    for mode,tier,samples in MODES:
        a = ADAPTER.fullmatch(next(cursor))
        need(a is not None and a.groups()[:3] == (mode,tier,str(samples)), "software Vulkan and exact modes")
        need(adapter is None or adapter == a.group(4), "same exact software adapter identity")
        adapter = a.group(4)
        mode_first = None
        targets=0
        for role,layers,res,groups,visible in rows:
            m=ROW.fullmatch(next(cursor))
            need(m is not None and m.groups()[:2]==(mode,role), "exact chronology "+mode+"/"+role)
            info=dict(zip(KEYS,map(int,m.groups()[2:]),strict=True))
            fi=info["first_instance"]
            need(mode_first is None or fi==mode_first,"one actual first-instance route per mode")
            mode_first=fi
            legacy=call_rows(groups,layers,fi,True)
            desired=call_rows(groups,layers,fi,False)
            expect=legacy if old else desired
            intended=int(legacy!=desired)
            targets+=intended
            draws=len(expect)
            records=sum(end-start for _,start,end,_,_ in expect)
            indices=sum((end-start)*n for _,start,end,n,_ in expect)
            prefix=f"{mode}-{role}"
            need(raw[prefix+".calls"] == encode(expect), "exact actual indexed call sequence "+prefix)
            rgba=raw[prefix+".rgba"]
            lit=image_metrics(rgba)
            need(role=="origin" or lit>=256, "nonvacuous lit receiver "+prefix)
            wanted=dict(zip(KEYS,[layers,res,ALLOCATIONS[layers],layers,draws,records,indices,
                                  visible,2+12*(visible-1),visible,fi,intended,lit],strict=True))
            need(info==wanted, "exact actual stats, allocation, pass count and raw-derived metrics "+prefix)
            amounts[prefix]=info
            for k,v in (("draws",draws),("records",records),("indices",indices)):
                sums[k]+=v
                if role.startswith("axis-") and not role.endswith("-open"):
                    sums["point_faces_only_"+k]+=v
            if prior is not None:
                # Old and corrected captures must be literal images; healthy
                # submission streams are also literal (no cross-host tolerance).
                need(prior[prefix+".rgba"]==rgba,"whole historical RGBA identity "+prefix)
                need(prior[prefix+".calls"]==encode(legacy),"literal original old call sequence "+prefix)
        need(targets==10, "exact intended count per mode")
        total_intents+=targets
        need(next(cursor)==f"R81_SHADOW_MODE mode={mode} targets=10 healthy=22 rows=32 unresolved={10 if old else 0}", "mode marker")
        roles=["axis-"+str(i) for i in range(6)]+["seam","broad","posed","visible","spot","directional","mixed"]
        for role in roles+["warm-moved"]:
            ref="warm-open" if role=="warm-moved" else role+"-open"
            n=darker(raw[f"{mode}-{ref}.rgba"],raw[f"{mode}-{role}.rgba"])
            need(n>=16, "real shadow positive "+mode+"/"+role)
            positive[f"{mode}-{role}"]=n
        reference=raw[f"{mode}-warm-open.rgba"]
        for role in ("warm-start","empty","filtered"):
            need(raw[f"{mode}-{role}.rgba"]==reference,"nonshadow full image identity "+mode+"/"+role)
    need(total_intents==30 and len(positive)==42,"all intended and independent positive rows")
    need(next(cursor)==f"R81_SHADOW_DONE phase={phase} targets=30 healthy=66 rows=96 raw=192 unresolved={30 if old else 0}","terminal marker")
    need(next(cursor,None) is None,"no extra marker")
    need(sums["point_faces_only_draws"] == 18*(288 if old else 48) and
         sums["point_faces_only_records"] == 18*(1152 if old else 192) and
         sums["point_faces_only_indices"] == 18*(41472 if old else 6912),"primary actual count totals")
    return {"phase":phase,"adapter":adapter,"exit":status,"unresolved":30 if old else 0,
            "intended":30,"healthy":66,"raw_count":192,"rgba_count":96,
            "rgba_bytes":96*PIXELS*4,"positive_darkened_pixels":positive,
            "counts":sums,"rows":amounts,"files":{k:metadata(raw[k]) for k in sorted(raw)},
            "prior_literal_rgba":96 if prior is not None else 0,
            "physical_gpu":False,"timing_claim":False}


def pure_fixture(phase):
    old=phase=="legacy"
    raw={}
    lines=["running 1 test",f"test {TEST} ..."]
    # Synthetic parser tests alone; cannot serve as hosted GPU proof.
    info='AdapterInfo { name: "llvmpipe PURE ONLY", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa PURE ONLY", backend: Vulkan }'
    open_=bytes([64,64,64,255])*PIXELS
    blocked=bytes([8,8,8,255])*32+open_[128:]
    for mode,tier,samples in MODES:
        lines.append(f"R81_SHADOW_ADAPTER mode={mode} tier={tier} samples={samples} hdr=Rgba16Float {info}")
        for role,layers,res,groups,visible in cases():
            a=call_rows(groups,layers,1,True)
            b=call_rows(groups,layers,1,False)
            rows=a if old else b
            prefix=f"{mode}-{role}"
            im=open_ if role.endswith("-open") or role in ("warm-start","empty","filtered") else blocked
            raw[prefix+".rgba"]=im
            raw[prefix+".calls"]=encode(rows)
            count=sum(r[2]-r[1] for r in rows)
            lit=image_metrics(im)
            vals=[layers,res,ALLOCATIONS[layers],layers,len(rows),count,36*count,visible,2+12*(visible-1),visible,1,int(a!=b),lit]
            lines.append(f"R81_SHADOW_ROW mode={mode} role={role} "+" ".join(f"{k}={v}" for k,v in zip(KEYS,vals,strict=True)))
        lines.append(f"R81_SHADOW_MODE mode={mode} targets=10 healthy=22 rows=32 unresolved={10 if old else 0}")
    lines.append(f"R81_SHADOW_DONE phase={phase} targets=30 healthy=66 rows=96 raw=192 unresolved={30 if old else 0}")
    if old:
        lines.extend([f"thread '{TEST}' panicked at fixture:1:1:", "R81 redundant indexed point-shadow face batch submissions","left: 30","right: 0","test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 1 filtered out;"])
    else:
        lines.append("test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1 filtered out;")
    return "\n".join(lines),raw


def self_test():
    old_log,old_raw=pure_fixture("legacy")
    new_log,new_raw=pure_fixture("desired")
    audit(old_log,old_raw,"legacy",101)
    audit(new_log,new_raw,"desired",0,old_raw)
    def reject(fn):
        try:
            fn()
        except AssertionError:
            return
        raise AssertionError("negative control admitted")
    reject(lambda:audit(old_log,old_raw,"legacy",0))
    reject(lambda:audit(old_log.replace("left: 30","left: 29"),old_raw,"legacy",101))
    reject(lambda:audit(old_log.replace("backend: Vulkan","backend: Gl"),old_raw,"legacy",101))
    reject(lambda:audit(old_log.replace("device_type: Cpu","device_type: DiscreteGpu"),old_raw,"legacy",101))
    reject(lambda:audit(old_log.replace("draws=288","draws=287",1),old_raw,"legacy",101))
    reject(lambda:audit(old_log.replace("allocation=7","allocation=6",1),old_raw,"legacy",101))
    reject(lambda:audit(old_log.replace("R81_SHADOW_MODE mode=full1","R81_SHADOW_MODE mode=full4"),old_raw,"legacy",101))
    for key,replacement in [
        ("full1-axis-0.rgba",b"\0"),("full1-axis-0.calls",b"\0"*20),
        ("full4-seam.rgba",old_raw["full4-seam-open.rgba"]),
        ("tier1-empty.rgba",old_raw["tier1-origin.rgba"]),
        ("tier1-warm-start.calls",b""),
        ("full1-filtered.rgba",old_raw["full1-filtered.rgba"][:-1]+b"\0"),
    ]:
        altered=dict(old_raw); altered[key]=replacement
        reject(lambda:audit(old_log,altered,"legacy",101))
    altered=dict(old_raw); altered["full1-axis-0.rgba"]=bytes([63])+altered["full1-axis-0.rgba"][1:]
    reject(lambda:audit(new_log,new_raw,"desired",0,altered))
    print("R81 PURE parser controls 2 positive 14 malformed rejected")


def read_raw(folder):
    files=list(folder.iterdir())
    need(all(p.is_file() and not p.is_symlink() for p in files), "flat regular raw files")
    return {p.name:p.read_bytes() for p in files}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--phase",choices=("legacy","desired"))
    p.add_argument("--log",type=Path)
    p.add_argument("--raw",type=Path)
    p.add_argument("--exit",type=int)
    p.add_argument("--prior-raw",type=Path)
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    if args.self_test:
        self_test()
        return
    need(all(v is not None for v in (args.phase,args.log,args.raw,args.exit,args.out)),"actual evidence args")
    need(args.prior_raw is None or args.phase=="desired","only corrected can join prior")
    result=audit(args.log.read_text(),read_raw(args.raw),args.phase,args.exit,
                 read_raw(args.prior_raw) if args.prior_raw is not None else None)
    args.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("R81 guard PASS",json.dumps(result["counts"],sort_keys=True))


if __name__=="__main__":
    main()
