#!/usr/bin/env python3
"""Independent R63 actual native baked-lightmap capability/additive admission oracle."""
import argparse
import hashlib
import json
import math
import re
import struct
from pathlib import Path

# name, mapping, perspective, uniform, metal, AO, emissive, MASK, selected,
# zero request, empty request. UV provenance is independently asserted in Rust.
CASES = [
    ("primary","identity",False,False,0.,1.,(0.,0.,0.),False,False,False,False),
    ("secondary","identity",False,False,0.,1.,(0.,0.,0.),False,False,False,False),
    ("swapped-source-uv0","identity",False,False,0.,1.,(0.,0.,0.),False,False,False,False),
    ("rotate","rotate",False,False,0.,1.,(0.,0.,0.),False,False,False,False),
    ("negative-repeat","repeat",False,False,0.,1.,(0.,0.,0.),False,False,False,False),
    ("perspective","identity",True,False,0.,1.,(0.,0.,0.),False,False,False,False),
    ("linear-uniform","identity",False,True,0.,1.,(0.,0.,0.),False,False,False,False),
    ("metal-half","identity",False,False,.5,1.,(0.,0.,0.),False,False,False,False),
    ("ao-half-emissive","identity",False,False,0.,.5,(.125,.0625,0.),False,False,False,False),
    ("mask","identity",False,False,0.,1.,(0.,0.,0.),True,False,False,False),
    ("selected-outline","identity",False,True,0.,1.,(0.,0.,0.),False,True,False,False),
    ("zero-intensity","identity",False,False,0.,1.,(0.,0.,0.),False,False,True,False),
    ("metal-one","identity",False,False,1.,1.,(.125,.0625,0.),False,False,False,False),
    ("ao-zero","identity",False,False,0.,0.,(.125,.0625,0.),False,False,False,False),
    ("empty-bindings","identity",False,False,0.,1.,(0.,0.,0.),False,False,False,True),
]
INVALID = {
    "out-of-range":("InvalidDraw",99),
    "duplicate":("DuplicateDraw",1),
    "missing-secondary":("MissingSecondaryUv",1),
    "srgb":("UnsupportedSource",1),
    "compressed":("UnsupportedSource",1),
    "intensity-nan":("InvalidIntensity",1),
    "intensity-negative":("InvalidIntensity",1),
    "intensity-high":("InvalidIntensity",1),
    "rotation-nan":("InvalidTransform",1),
    "overflow-nearest":("InvalidTransform",1),
    "overflow-linear":("InvalidTransform",1),
    **{n:("UnsupportedSurface",1) for n in (
        "legacy-unlit","explicit-unlit","blend","base-alpha","transmission",
        "clearcoat","sheen","iridescence","anisotropy","physical","point-list")},
}
assert len(CASES)==15 and len(INVALID)==22
BLACK=bytes((0,0,0,255))
SENTINEL=bytes((255,0,255,255))


def H(b):return hashlib.sha256(b).hexdigest()


def displayed(v):
    v=min(1.,max(0.,v))
    s=12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055
    return math.floor(s*255+.5)


def ideal(case,desired):
    name,mapping,perspective,uniform,metal,ao,emission,mask,selected,zero,empty=case
    rgba,depth=bytearray(),bytearray()
    energy=.5 if desired and not zero and not empty else 0.
    active=not (zero or empty or metal==1 or ao==0)
    for y in range(64):
        for x in range(64):
            color=BLACK;d=1.
            target=16<=x<48 and 16<=y<48 and (not mask or x>=32)
            sentinel=4<=x<12 and 4<=y<12
            if target:
                qx,qy=(x-16)//16,(y-16)//16
                if mapping=="rotate":sx,sy=1-qy,qx
                elif mapping=="repeat":sx,sy=1-qx,qy
                else:sx,sy=qx,qy
                sampled=(0,1,1) if uniform else [(1,0,0),(0,1,0),(0,0,1),(1,1,0)][sy*2+sx]
                base=(.5,.25,1.)
                rgb=[emission[k]+sampled[k]*energy*base[k]*(1-metal)*ao for k in range(3)]
                color=bytes([displayed(v) for v in rgb]+[255])
                d=.75 if perspective else .5
            elif sentinel:
                color=SENTINEL
                d=.75 if perspective else .25
            rgba.extend(color);depth.extend(struct.pack("<f",d))
    return bytes(rgba),bytes(depth),active,576 if mask else 1088


def diff(a,b):
    assert len(a)==len(b)==16384
    return sum(a[i:i+4]!=b[i:i+4] for i in range(0,len(a),4))


def fields(s):
    items=[item.split("=",1) for item in s.split()]
    result=dict(items)
    assert len(result)==len(items)
    return result


def verify_runtime(a):
    assert int(a.exit.read_text().strip())==0
    log=a.log.read_text()
    summaries=re.findall(r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",log)
    assert summaries==[("ok","1","0","0","0","0")],summaries
    selector="r63_legacy_baked_lightmap_gap" if a.phase=="legacy" else "r63_desired_baked_lightmap_profile"
    assert len(re.findall(r"(?m)^test "+selector+r"\s",log))==1
    rows={}
    for text in re.findall(r"R63_LIGHTMAP_ROW ([^\r\n]+)",log):
        j=fields(text);assert j["case"] not in rows;rows[j["case"]]=j
    assert set(rows)=={c[0] for c in CASES}
    seen={}
    def raw(name,extension):
        p=a.raw/f"{name}.{extension}"
        assert p.is_file() and not p.is_symlink() and p.name not in seen
        b=p.read_bytes()
        assert len(b)==16384
        seen[p.name]=H(b)
        return b
    differences={}
    for case in CASES:
        n,_,_,_,_,_,_,mask,selected,_,_=case
        old_ideal=ideal(case,False);ref_ideal=ideal(case,True)
        assert old_ideal[1]==ref_ideal[1]
        arm={}
        for label in ("old","target","worker","reference"):
            arm[label]=(raw(f"{n}-{label}","rgba"),raw(f"{n}-{label}","depth-f32le"))
            assert arm[label][1]==old_ideal[1]
        expected=arm["old"] if a.phase=="legacy" else arm["reference"]
        assert arm["target"]==arm["worker"]==expected
        if not selected:
            assert arm["old"]==old_ideal[:2] and arm["reference"]==ref_ideal[:2],n
        else:
            # Actual independent selected reference retains its post outline.
            # Core plateau/depth and unrelated sentinel independently verified;
            # exact same-run reference controls the complete rendered outline.
            for y in range(64):
                for x in range(64):
                    i=(y*64+x)*4
                    if (24<=x<40 and 24<=y<40) or (4<=x<12 and 4<=y<12):
                        assert arm["old"][0][i:i+4]==old_ideal[0][i:i+4]
                        assert arm["reference"][0][i:i+4]==ref_ideal[0][i:i+4]
                    if not (16<=x<48 and 16<=y<48):
                        assert arm["old"][0][i:i+4]==arm["reference"][0][i:i+4]
        old_diff=diff(arm["old"][0],arm["reference"][0])
        target_diff=diff(arm["target"][0],arm["reference"][0])
        if old_ideal[2]:
            if selected: assert 700<=old_diff<=1024
            else: assert old_diff==(512 if mask else 1024)
        else: assert old_diff==0
        assert target_diff==(old_diff if a.phase=="legacy" else 0)
        expected_fields={"phase":a.phase,"case":n,"coverage":str(old_ideal[3]),
            "old_diff":str(old_diff),"target_diff":str(target_diff),"exact_depth":"1",
            "worker":"exact","pick":"exact","outline":str(int(selected))}
        assert rows[n]==expected_fields,rows[n]
        differences[n]=old_diff
    terminal=re.findall(r"R63_LIGHTMAP_TERMINAL ([^\r\n]+)",log)
    assert terminal==[f"phase={a.phase} rows=15 targets=11 controls=4 gaps={11 if a.phase=='legacy' else 0}"]
    invalid={}
    for text in re.findall(r"R63_LIGHTMAP_INVALID ([^\r\n]+)",log):
        j=fields(text);assert j["case"] not in invalid;invalid[j["case"]]=j
    terminal_invalid=re.findall(r"R63_LIGHTMAP_INVALID_TERMINAL ([^\r\n]+)",log)
    if a.phase=="legacy":
        assert not invalid and not terminal_invalid
    else:
        assert set(invalid)==set(INVALID)
        assert terminal_invalid==["rows=22 atomic=exact"]
        for name,(reason,draw) in INVALID.items():
            assert invalid[name]=={"case":name,"reason":reason,"draw":str(draw),"atomic":"exact"}
            assert raw(f"invalid-{name}","rgba")==bytes((11,22,33,44))*4096
            assert raw(f"invalid-{name}","depth-f32le")==struct.pack("<f",.375)*4096
    assert len(re.findall(r"R63_LIGHTMAP_",log))==(16 if a.phase=="legacy" else 39)
    count=120 if a.phase=="legacy" else 164
    assert len(seen)==count and {p.name for p in a.raw.iterdir()}==set(seen)
    return {"classification":"legacy_baked_lightmap_capability_gap" if a.phase=="legacy" else "explicit_cpu_baked_lightmap_applied",
        "phase":a.phase,"exit":0,"targets":11,"controls":4,"rows":15,"gap":11 if a.phase=="legacy" else 0,
        "invalid_rows":0 if a.phase=="legacy" else 22,"raw_count":count,
        "actual_log_sha256":H(a.log.read_bytes()),"raw_sha256":seen,"old_differences":differences,
        "scope":"Independent dyadic RGB/depth CPU oracle, separate UV chart and full selected reference; typed prewrite rejects. No GPU, GLB or reference-engine pixel parity."}


def verify_compile(a):
    assert int(a.exit.read_text().strip())==101
    fixture=a.fixture.read_text().splitlines()
    method=[i for i,s in enumerate(fixture,1) if ".render_with_baked_lightmaps(" in s]
    assert len(method)==1
    log=a.log.read_text()
    errors=re.findall(r"(?m)^error\[(E\d+)\]: ([^\r\n]+)\r?\n\s*-->\s*([^\r\n]+)",log)
    assert len(errors)==2,errors
    codes=[e[0] for e in errors];assert codes==["E0432","E0599"]
    imports=errors[0][1]
    assert imports.startswith("unresolved imports ")
    assert set(re.findall(r"\x60tria_render::(\w+)\x60",imports))=={"CpuBakedLightmap","CpuBakedLightmapUv","CpuBakedLightmapError"}
    assert re.search(r"r63_cpu_baked_lightmap_desired\.rs:\d+:\d+$",errors[0][2]),errors[0]
    assert "no method named \x60render_with_baked_lightmaps\x60 found" in errors[1][1]
    location=re.search(r"r63_cpu_baked_lightmap_desired\.rs:(\d+):\d+$",errors[1][2])
    assert location and int(location.group(1))==method[0]
    assert len(re.findall(r"(?m)^error:",log))==1
    assert 'could not compile \x60tria-render\x60 (test "r63_cpu_baked_lightmap_desired") due to 2 previous errors' in log
    assert "R63_LIGHTMAP_ROW " not in log and "test result:" not in log
    return {"classification":"missing_native_cpu_baked_lightmap_api","exit":101,"diagnostics":errors,
        "fixture_sha256":H(a.fixture.read_bytes()),"actual_log_sha256":H(a.log.read_bytes()),"runtime_executed":False}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--phase",choices=("legacy","desired","compile"),required=True)
    p.add_argument("--log",type=Path,required=True);p.add_argument("--exit",type=Path,required=True)
    p.add_argument("--raw",type=Path);p.add_argument("--fixture",type=Path)
    p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args()
    r=verify_compile(a) if a.phase=="compile" else verify_runtime(a)
    r["schema"]="tria-r63-native-cpu-baked-lightmap-independent-v1"
    a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in r.items() if k!="raw_sha256"},sort_keys=True))


if __name__=="__main__":
    main()
