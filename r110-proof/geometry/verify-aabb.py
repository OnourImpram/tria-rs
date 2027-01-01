#!/usr/bin/env python3
"""R110 literal expected AABB observations; check named test results without building."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

TARGETS = {
    "singleton_subnormal_midpoint_remains_contained": (
        "singleton", "00000000 80000000 00000004 00800000 00800000 00800000",
        "00000001 80000001 00000003 00800001 00800001 00800001"),
    "represented_subnormal_half_extents": (
        "half", "00000000 00000004 00000001 00000002 00000002 00000002",
        "00000001 00000003 00000001 00000001 00000001 00000002"),
    "extreme_finite_line_has_zero_surface_area": ("line", "nan", "00000000"),
    "extreme_thin_slab_area_remains_finite": ("slab", "nan", "35ffffff"),
    "doubled_underflowing_face_area_remains_representable": (
        "underflow_area", "00000000", "00000001"),
}

def words(values):
    return " ".join(struct.pack(">f", v).hex() for v in values)

HEALTHY = {
    "healthy_ordinary_and_negative_bounds": (
        "ordinary", words([1,3,-1,3,2,3,168,-5,-4,-3,3,2,1,88])),
    "healthy_signed_zero_and_point_bounds": (
        "signed_zero", words([-0.0,-0.0,-0.0,0,0,0,0,0,0,0,-0.0,-0.0,-0.0,0])+
        " 7f7fffff 7f7fffff 7f7fffff 00000000 00000000 00000000 00000000"),
    "healthy_true_area_overflow_and_invalid_bounds": (
        "range", "7f800000 00000000 00000000 00000000 7f7fffff 7f7fffff 7f7fffff"),
}

def verify(phase, stdout, stderr, status):
    old = phase == "old"
    assert status == (101 if old else 0)
    assert re.findall(r"(?m)^running (\d+) tests?$", stdout) == ["8"]
    found = re.findall(r"(?m)^test ([a-z_]+) \.\.\. R110_AABB ([a-z_]+) ([^\r\n]+)\n(ok|FAILED)$", stdout)
    assert len(found) == len(TARGETS)+len(HEALTHY)
    observed = {n:(case,raw,outcome) for n,case,raw,outcome in found}
    assert len(observed)==8 and set(observed) == set(TARGETS)|set(HEALTHY)
    assert stdout.count("R110_AABB ") == 8
    for n,(case,legacy,corrected) in TARGETS.items():
        assert observed[n]==(case,legacy if old else corrected,"FAILED" if old else "ok"),n
    for n,(case,raw) in HEALTHY.items():
        assert observed[n]==(case,raw,"ok"),n
    summary = re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",stdout)
    assert summary == [("FAILED","3","5","0","0","0") if old else ("ok","8","0","0","0","0")]
    panics = re.findall(r"thread '([^']+)'[^\n]* panicked at",stderr)
    assert sorted(panics)==(sorted(TARGETS) if old else [])
    return {"phase":phase,"target":len(TARGETS),"healthy":len(HEALTHY),"raw":observed}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--phase",choices=["old","new"],required=True)
    p.add_argument("--stdout",type=Path,required=True)
    p.add_argument("--stderr",type=Path,required=True)
    p.add_argument("--exit",type=Path,required=True)
    a=p.parse_args()
    data={k:getattr(a,k).read_bytes() for k in ("stdout","stderr","exit")}
    receipt=verify(a.phase,data["stdout"].decode(),data["stderr"].decode(),int(data["exit"]))
    receipt["inputs"]={k:{"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()} for k,b in data.items()}
    print(json.dumps(receipt,sort_keys=True,separators=(",",":")))

if __name__=="__main__":
    main()
