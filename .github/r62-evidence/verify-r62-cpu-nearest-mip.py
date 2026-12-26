#!/usr/bin/env python3
"""Independent R62 image/crop/native missing-API guards. No runtime emulation."""
import argparse
import hashlib
import json
import math
import re
import struct
from pathlib import Path

BASE = [0, 255, 0, 0, 255, 255, 0, 255]
LINEAR = [BASE, [128, 0, 255, 128], [64, 192], [128]]
SRGB = [BASE, [188, 0, 255, 188], [137, 225], [188]]
# name, scale, shift, rotated, wrap, color encoding, selected level,
# surface kind, expected differing old pixel count
CASES = [
    ("repeat-low", 10., -1/64, False, "repeat", "linear", 1, "opaque", 512),
    ("repeat-high", 12., -1/64, False, "repeat", "linear", 2, "opaque", 1024),
    ("integer-two", 8., -1/64, False, "repeat", "linear", 1, "opaque", 512),
    ("integer-four", 16., -1/64, False, "repeat", "linear", 2, "opaque", 1024),
    ("cap", 128., -1/64, False, "repeat", "linear", 3, "opaque", 1024),
    ("rho-one", 4., -1/64, False, "repeat", "linear", 0, "opaque", 0),
    ("magnify", 1., -1/128, False, "repeat", "linear", 0, "opaque", 0),
    ("half-below", 5.5, -1/64, False, "repeat", "linear", 0, "opaque", 0),
    ("half-above", 5.75, -1/64, False, "repeat", "linear", 1, "opaque", 480),
    ("rect-unrotated", 6., -1/64, False, "repeat", "linear", 1, "opaque", 512),
    ("rect-rotated", 6., -1/128, True, "repeat", "linear", 0, "opaque", 0),
    ("mirror", 12., -65/64, False, "mirror", "linear", 2, "opaque", 1024),
    ("clamp", 10., -257/64, False, "clamp", "linear", 1, "opaque", 992),
    ("srgb-low", 10., -1/64, False, "repeat", "srgb", 1, "opaque", 512),
    ("srgb-high", 12., -1/64, False, "repeat", "srgb", 2, "opaque", 1024),
    ("secondary-emissive", 12., -1/64, False, "repeat", "linear", 2, "opaque", 1024),
    ("perspective", 10., -1/64, False, "repeat", "linear", 1, "perspective", 512),
    ("mask", 10., -1/64, False, "repeat", "linear", 0, "mask", 0),
]
assert len(CASES) == 18 and len({c[0] for c in CASES}) == 18
assert sum(c[6] > 0 for c in CASES) == 13
BLACK = (0, 0, 0, 255)


def H(b):
    return hashlib.sha256(b).hexdigest()


def encode(space, v):
    if space == "srgb":
        return v
    c = v / 255
    t = 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1/2.4) - 0.055
    return math.floor(t * 255 + .5)


def ideal(case, level):
    name, scale, shift, rotate, wrap, space, _, kind, _ = case
    row = (SRGB if space == "srgb" else LINEAR)[level]
    rgba, depth = bytearray(), bytearray()
    count = 0
    for y in range(64):
        for x in range(64):
            color, d = BLACK, 1.
            if 16 <= x < 48 and 16 <= y < 48:
                q = (-(y-15.5)/32 if rotate else (x-15.5)*scale/32)+shift
                if wrap == "repeat":
                    t = q % 1
                elif wrap == "mirror":
                    t = q % 2
                    t = 2-t if t > 1 else t
                else:
                    t = min(1, max(0, q))
                value = row[min(len(row)-1, math.floor(t*len(row)))]
                if kind != "mask" or value == 255:
                    display = 255 if kind == "mask" else encode(space, value)
                    color = (display, display, display, 255)
                    d = .75 if kind == "perspective" else .5
                    count += 1
            rgba.extend(color)
            depth.extend(struct.pack("<f", d))
    assert count == (512 if kind == "mask" else 1024), (name, count)
    return bytes(rgba), bytes(depth), count


def diff(a,b):
    assert len(a) == len(b) == 16384
    return sum(a[i:i+4] != b[i:i+4] for i in range(0,len(a),4))


def verify_runtime(a):
    assert int(a.exit.read_text().strip()) == 0
    log = a.log.read_text()
    runtime = re.findall(r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", log)
    assert runtime == [("ok", "1", "0", "0", "0", "0")], runtime
    selector = "r62_legacy_nearest_level_zero_and_independent_mip_reference" if a.phase == "legacy" else "r62_desired_cpu_nearest_mip_policy"
    assert len(re.findall(r"(?m)^test " + selector + r"\s", log)) == 1
    rows = {}
    for line in re.findall(r"R62_NEAREST_ROW ([^\r\n]+)", log):
        fields = dict(item.split("=", 1) for item in line.split())
        assert len(fields) == 10 and fields["phase"] == a.phase
        assert fields["case"] not in rows
        rows[fields["case"]] = fields
    assert set(rows) == {c[0] for c in CASES}
    assert a.raw is not None and a.raw.is_dir()
    seen = {}
    def read_pair(n, label, expected):
        files = [f"{n}-{label}.rgba", f"{n}-{label}.depth-f32le"]
        got=[]
        for f, e in zip(files, expected[:2]):
            p=a.raw/f
            assert p.is_file() and not p.is_symlink() and f not in seen
            b=p.read_bytes()
            assert len(b)==16384 and b==e, f
            seen[f]=H(b)
            got.append(b)
        return tuple(got)
    old_differences = {}
    for case in CASES:
        n,scale,_,rotate,_,_,level,kind,old_diff = case
        rho=.25 if rotate else scale/4
        expected_level=0 if kind=="mask" or rho<=1 else min(3,math.floor(math.log2(rho)+.5))
        assert level==expected_level
        old=ideal(case,0); ref=ideal(case,level)
        assert old[1]==ref[1] and old[2]==ref[2] and diff(old[0],ref[0])==old_diff
        want=old if a.phase=="legacy" else ref
        observed=rows[n]
        expected_fields={
            "phase":a.phase,"case":n,"rho":observed["rho"],"level":str(level),
            "coverage":str(old[2]),"old_diff":str(old_diff),
            "target_diff":str(old_diff if a.phase=="legacy" else 0),
            "depth_exact":"1","worker_exact":"1","analytic":"1",
        }
        assert float(observed["rho"])==rho and observed==expected_fields
        read_pair(n,"old",old)
        read_pair(n,"reference",ref)
        read_pair(n,"target",want)
        read_pair(n,"worker",want)
        old_differences[n]=old_diff
    toggle=re.findall(r"R62_NEAREST_TOGGLE ([^\r\n]+)",log)
    assert toggle==[f"phase={a.phase} case=repeat-high enabled_diff={0 if a.phase=='legacy' else 1024} disabled_exact=1 worker=4"]
    read_pair("repeat-high","disabled",ideal(CASES[1],0))
    api=re.findall(r"R62_NEAREST_API ([^\r\n]+)",log)
    assert api==([] if a.phase=="legacy" else ["default=0 stored=0 enabled=1 disabled=0 linear=0 one=0 compressed=0 direct=exact mip_count=4"])
    terminal=re.findall(r"R62_NEAREST_TERMINAL ([^\r\n]+)",log)
    assert terminal==[f"phase={a.phase} targets=13 controls=5 gap={13 if a.phase=='legacy' else 0} rows=18"]
    assert len(seen)==146 and {p.name for p in a.raw.iterdir()}==set(seen)
    return {
        "classification":"legacy_level_zero_capability_gap" if a.phase=="legacy" else "explicit_nearest_mip_applied",
        "phase":a.phase,"exit":0,"targets":13,"controls":5,"rows":18,
        "gap":13 if a.phase=="legacy" else 0,"raw_count":len(seen),
        "actual_log_sha256":H(a.log.read_bytes()),"raw_sha256":seen,
        "independent_old_differing_pixels":sum(old_differences.values()),
        "old_differences":old_differences,
        "scope":"Independent complete CPU pixel-center nearest-level/nearest-texel oracle, 64x64, exact depth, same workers. No GPU/GLB/SDK/physical parity claim.",
    }


def verify_compile(a):
    assert int(a.exit.read_text().strip()) == 101
    assert a.fixture is not None
    fixture=a.fixture.read_text().splitlines()
    expected={}
    for method in ("with_cpu_nearest_mip_sampling","cpu_nearest_mip_sampling"):
        matches=[i for i,s in enumerate(fixture,1) if f".{method}(" in s]
        assert len(matches)==1
        expected[method]=matches[0]
    log=a.log.read_text()
    errors=re.findall(r"(?m)^error\[(E\d+)\]: ([^\r\n]+)\r?\n\s*-->\s*([^\r\n]+)",log)
    assert len(errors)==2,errors
    found={}
    for code,message,location in errors:
        assert code=="E0599"
        m=re.search(r"no method named \x60(with_cpu_nearest_mip_sampling|cpu_nearest_mip_sampling)\x60 found",message)
        assert m,message
        name=m.group(1)
        assert name not in found
        line=re.search(r"r62_cpu_nearest_mip_desired\.rs:(\d+):\d+$",location)
        assert line,location
        found[name]=int(line.group(1))
    assert found==expected
    assert re.findall(r"(?m)^error:",log)==["error:"]  # terminal cargo compile failure only
    assert "could not compile \x60tria-render\x60 (test \x60r62_cpu_nearest_mip_desired\x60) due to 2 previous errors" in log
    assert "R62_NEAREST_ROW " not in log and "test result:" not in log
    return {"classification":"missing_explicit_cpu_nearest_mip_api","exit":101,"exact_missing_methods":found,"fixture_sha256":H(a.fixture.read_bytes()),"actual_log_sha256":H(a.log.read_bytes()),"runtime_executed":False}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--phase",choices=["legacy","desired","compile"],required=True)
    p.add_argument("--log",type=Path,required=True)
    p.add_argument("--exit",type=Path,required=True)
    p.add_argument("--raw",type=Path)
    p.add_argument("--fixture",type=Path)
    p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args()
    receipt=verify_compile(a) if a.phase=="compile" else verify_runtime(a)
    receipt["schema"]="tria-r62-cpu-nearest-mip-independent-v1"
    a.receipt.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in receipt.items() if k!="raw_sha256"},sort_keys=True))


if __name__=="__main__":
    main()
