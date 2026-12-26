#!/usr/bin/env python3
"""Verify complete actual R68 reflection-cull evidence; no rendering here."""
import argparse
import hashlib
import json
import pathlib
import re
import struct

# Independent hand-derived pixel boxes. Geometry flags are explicit, not
# computed by a determinant, triangle rasterizer, or renderer output.
CASES = [
    ("identity-front", (16,16,48,48), True, True, "solid"),
    ("identity-back", (16,16,48,48), False, False, "solid"),
    ("flip-x-front", (16,16,48,48), True, True, "solid"),
    ("flip-x-back", (16,16,48,48), False, True, "solid"),
    ("flip-y-front", (16,16,48,48), True, True, "solid"),
    ("flip-y-back", (16,16,48,48), False, True, "solid"),
    ("flip-xy-front", (16,16,48,48), True, True, "solid"),
    ("flip-xy-back", (16,16,48,48), False, False, "solid"),
    ("scaled-x-front", (8,20,56,44), True, True, "solid"),
    ("scaled-x-back", (8,20,56,44), False, True, "solid"),
    ("double-x-front", (16,16,48,48), True, True, "solid"),
    ("double-x-back", (16,16,48,48), True, True, "solid"),
    ("mask-id-front", (32,16,48,48), True, True, "mask"),
    ("mask-id-back", (32,16,48,48), False, False, "mask"),
    ("mask-x-front", (16,16,32,48), True, True, "mask"),
    ("mask-x-back", (16,16,32,48), False, True, "mask"),
    ("selected-x-back", (16,16,48,48), True, True, "selected"),
    ("blend-x-back", (16,16,48,48), True, True, "blend"),
    ("posed-x-back", (16,16,48,48), True, True, "posed"),
]
RED=bytes([255,0,0,255])
BLUE=bytes([0,0,255,255])
DNEAR=struct.pack("<f",0.25)
DFAR=struct.pack("<f",0.75)

def require(value, why):
    if not value:
        raise AssertionError(why)

def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()

def area(rect):
    l,t,r,b=rect
    return (r-l)*(b-t)

def image(rect, visible, surface):
    l,t,r,b=rect
    rgb=bytearray()
    depth=bytearray()
    for y in range(64):
        for x in range(64):
            covered=visible and l<=x<r and t<=y<b
            rgb.extend(RED if covered else BLUE)
            depth.extend(DNEAR if covered and surface!="blend" else DFAR)
    return bytes(rgb), bytes(depth)

def grid(phase, old):
    rgb=bytearray()
    for y in range(64):
        for x in range(64):
            tile=(y//8)*16+x//4
            # Each four-tile group has two front, two rear. Reflection
            # alternates across tiles, with the second phase reversing it.
            red=tile%4 in (0,1) or (old and (tile+phase)%2==1)
            rgb.extend(RED if red else BLUE)
    return bytes(rgb)

def expected(backend, phase):
    old=phase=="old"
    cpu=backend=="cpu"
    modes=("cpu1","cpu4") if cpu else ("full1","full4","down1")
    raw={}
    markers=[]
    changed=[]
    for mode in modes:
        for name,rect,desired,prior,surface in CASES:
            actual=prior if old else desired
            ref_r,ref_d=image(rect,desired,surface)
            act_r,act_d=image(rect,actual,surface)
            diff=area(rect) if desired!=actual else 0
            dd=str(diff) if cpu else "na"
            pd=str(3 if diff else 0) if cpu else "na"
            prefix=f"{mode}--{name}"
            for arm,rgb,dep in (("actual",act_r,act_d),("reference",ref_r,ref_d)):
                raw[f"{prefix}--{arm}.rgba"]=rgb
                if cpu:
                    raw[f"{prefix}--{arm}.depth"]=dep
            markers.append(f"R68_CULL_ROW mode={mode} case={name} desired_red={area(rect) if desired else 0} observed_red={area(rect) if actual else 0} rgba_diff={diff} depth_diff={dd} pick_diff={pd}")
            if desired!=prior:
                changed.append(f"{prefix}--actual.rgba")
                if cpu:
                    changed.append(f"{prefix}--actual.depth")
        if not cpu:
            for step,p in enumerate((0,0,1,1,0)):
                prefix=f"{mode}--grid-{step}"
                raw[f"{prefix}--actual.rgba"]=grid(p,old)
                raw[f"{prefix}--reference.rgba"]=grid(p,False)
                markers.append(f"R68_CULL_GRID mode={mode} step={step} phase={p} draws=129 desired_red=2048 observed_red={3072 if old else 2048} rgba_diff={1024 if old else 0}")
                changed.append(f"{prefix}--actual.rgba")
    # CPU fixture traverses CASES outermost and workers 1/4 innermost.
    if cpu:
        markers=[m for pair in zip(markers[:len(CASES)],markers[len(CASES):],strict=True) for m in pair]
    gaps=(8 if cpu else 27) if old else 0
    markers.append(f"R68_CULL_SUMMARY backend={backend} rows={38 if cpu else 72} gaps={gaps}")
    require(len(raw)==(152 if cpu else 144),"independent raw inventory")
    require(len(changed)==(16 if cpu else 27),"independent changed-raw inventory")
    return raw,markers,sorted(changed),gaps

def verify(backend,phase,log_bytes,rc,raw_dir,old_receipt=None):
    cpu=backend=="cpu"
    old=phase=="old"
    raw,markers,changed,gaps=expected(backend,phase)
    expected_rc=101 if old else 0
    require(rc==expected_rc,"actual exit must identify old intended runtime failure or corrected pass")
    text=log_bytes.decode("utf-8")
    require(not re.search(r"(?m)^error\[E\d+\]",text),"unexpected compiler error, not runtime")
    test=f"r68_{backend}_reflected_static_front_face"
    require(len(re.findall(r"(?m)^running 1 test\s*$",text))==1,"one genuine target test")
    summary=f"test result: {'FAILED. 0 passed; 1 failed' if old else 'ok. 1 passed; 0 failed'}; 0 ignored; 0 measured; 0 filtered out;"
    require(len(re.findall(r"(?m)^"+re.escape(summary)+r" finished in [^\n]+$",text))==1,"exact single terminal summary")
    panics=re.findall(r"(?m)^thread '[^']+'(?: \([^\n]*\))? panicked at [^\n]+",text)
    if old:
        require(len(panics)==1 and f"thread '{test}'" in panics[0],"only expected terminal runtime failure")
        require(len(re.findall(r"(?m)^assertion `left == right` failed: R68 static authored backfaces admitted after model reflection$",text))==1,
                "exact expected terminal assertion")
        require(re.search(r"(?m)^\s*left: "+str(gaps)+r"\n\s*right: 0\s*$",text) is not None,"exact intended old aggregate gap count")
    else:
        require(not panics and "FAILED" not in text,"corrected actual target did not panic")
    # libtest can attach its name prefix to the first emitted marker.
    all_rows=[]
    adapters=[]
    for line in text.splitlines():
        if "R68_CULL_" not in line:
            continue
        match=re.fullmatch(r"(?:test "+re.escape(test)+r" \.\.\. )?(R68_CULL_.+)",line)
        require(match is not None,"unexpected marker framing")
        marker=match[1]
        if marker.startswith("R68_CULL_ADAPTER "):
            adapters.append(marker)
        else:
            all_rows.append(marker)
    require(all_rows==markers,"exact ordered primary+control markers")
    if cpu:
        require(not adapters,"no GPU claim in CPU proof")
    else:
        require(len(adapters)==3,"three actual adapter declarations")
        for mode,tier,samples,line in zip(("full1","full4","down1"),("WebGpuFull","WebGpuFull","WebGl2Downlevel"),(1,4,1),adapters):
            require(line.startswith(f"R68_CULL_ADAPTER mode={mode} tier={tier} samples={samples} hdr=")
                    and "AdapterInfo" in line and "device_type: Cpu" in line
                    and 'driver: "llvmpipe"' in line and "backend: Vulkan" in line,
                    "actual requested llvmpipe Vulkan tier/samples")
    found={p.name:p for p in raw_dir.iterdir()}
    require(set(found)==set(raw) and all(p.is_file() and not p.is_symlink() for p in found.values()),"complete exclusive raw inventory")
    hashes={}
    for name,data in sorted(raw.items()):
        b=found[name].read_bytes()
        require(b==data,"complete independent analytic "+name)
        hashes[name]={"bytes":len(b),"sha256":hash_bytes(b)}
    if old_receipt is not None:
        before=json.loads(old_receipt.read_bytes())
        require(not old and before["backend"]==backend and before["phase"]=="old"
                and before["classification"]=="confirmed_old_reflected_face_cull_gap","old receipt phase/backend")
        old_raw,_,old_changed,old_gaps=expected(backend,"old")
        require(before["raw"]=={k:{"bytes":len(v),"sha256":hash_bytes(v)} for k,v in sorted(old_raw.items())}
                and before["gaps"]==old_gaps and old_changed==changed,"exact independently admitted historical raw map")
        require(sorted(k for k,v in hashes.items() if v!=before["raw"][k])==changed,"only preregistered target buffers can change")
    return {"classification":"confirmed_old_reflected_face_cull_gap" if old else "confirmed_corrected_reflected_face_culling",
            "backend":backend,"phase":phase,"exit":rc,"gaps":gaps,"rows":len(markers)-1,
            "healthy_controls":len(markers)-1-(8 if cpu else 27),
            "target_rows":8 if cpu else 27,"raw_files":len(raw),"raw_bytes":sum(map(len,raw.values())),
            "raw":hashes,"expected_old_new_changed_raw":changed,
            "exact_old_receipt_bound":old_receipt is not None,
            "marker_sha256_sorted_no_terminal_lf":hash_bytes("\n".join(sorted(markers)).encode()),
            "adapters":adapters,
            "scope":"Native CPU complete color/depth plus geometric pixel pick or native software Vulkan complete RGBA and warm submissions; no GPU depth-array readback, physical hardware, optical, posed-culling or universal parity claim."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--backend",choices=("cpu","gpu"),required=True)
    p.add_argument("--phase",choices=("old","corrected"),required=True)
    p.add_argument("--log",type=pathlib.Path,required=True)
    p.add_argument("--exit",type=pathlib.Path,required=True)
    p.add_argument("--raw",type=pathlib.Path,required=True)
    p.add_argument("--receipt",type=pathlib.Path,required=True)
    p.add_argument("--old-receipt",type=pathlib.Path)
    a=p.parse_args()
    rc=int(a.exit.read_text())
    result=verify(a.backend,a.phase,a.log.read_bytes(),rc,a.raw,a.old_receipt)
    a.receipt.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(result["classification"])

if __name__=="__main__":
    main()
