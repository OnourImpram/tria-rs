#!/usr/bin/env python3
"""Frozen raw OLD/NEW terrain boundary normal guard; no native work."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct

TARGETS = {"anisotropic_planar_dual_slope", "two_by_two_reflected_single_slope"}
NAMES = {
    "anisotropic_planar_dual_slope": "dual",
    "two_by_two_reflected_single_slope": "reflected",
    "flat_grid_exact_control": "flat",
    "nonlinear_interior_centered_stencil_control": "interior",
    "invalid_terrain_inputs_control": "invalid",
}

def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def bits(value):
    return f"{struct.unpack('<I', struct.pack('<f', value))[0]:08x}"


def represented_unit(x, y, z):
    # These small dyadic gradients are exact. Model the documented legacy
    # ordinary f32 normal operation order without calling production code.
    square = f32(f32(f32(x*x) + f32(y*y)) + f32(z*z))
    norm = f32(math.sqrt(square))
    return [bits(f32(v/norm)) for v in (x, y, z)]


def expected(phase):
    old = phase == "old"
    dual = []
    for z in range(3):
        for x in range(3):
            dual.extend(represented_unit(-0.5 if old and x != 1 else -1.0, 1.0,
                                         -1.0 if old and z != 1 else -2.0))
    reflected = represented_unit(1.0 if old else 2.0, 1.0, 0.0)*4
    flat = ["00000000","3f800000","00000000"]*12
    interior = []
    for z in (1, 2):
        for x in (1, 2):
            interior.extend(represented_unit(-float(x), 1.0, -4.0*z))
    return {
        "dual": f"9 8 {8 if old else 0} 0 " + " ".join(dual),
        "reflected": f"4 2 {4 if old else 0} 0 " + " ".join(reflected),
        "flat": "12 12 0 0 " + " ".join(flat),
        "interior": "4 18 0 0 " + " ".join(interior),
        "invalid": "OK 5 InvalidPrimitive 2 NonFiniteVertex",
    }


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify(stdout, stderr, status, phase):
    old = phase == "old"
    require(status == (101 if old else 0), "native process status")
    require(re.findall(r"(?m)^running (\d+) tests\s*$", stdout) == ["5"], "running inventory")
    got = re.findall(r"(?m)^test (\w+) \.\.\. R112_TERRAIN (\w+) ([^\n]+)\n(ok|FAILED)\s*$", stdout)
    require(len(got) == len(NAMES) and stdout.count("R112_TERRAIN") == len(NAMES), "marker inventory")
    reference = expected(phase)
    rows = {}
    for name, marker, data, result in got:
        require(name in NAMES and name not in rows and NAMES[name] == marker, "named case identity")
        require(data == reference[marker], f"normal words/counts {name}")
        require(result == ("FAILED" if old and name in TARGETS else "ok"), f"test result {name}")
        rows[name] = [marker, data, result]
    require(set(rows) == set(NAMES), "test inventory")
    summary = re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", stdout)
    require(summary == [("FAILED","3","2","0","0","0") if old else ("ok","5","0","0","0","0")], "summary")
    panics = re.findall(r"(?m)^thread '(\w+)'(?: \(\d+\))? panicked at .*:\d+:\d+:\s*\nR112_TERRAIN_PLANAR_BOUNDARY_NORMAL\s*$", stderr)
    require(len(panics) == (2 if old else 0) and set(panics) == (TARGETS if old else set()), "intended panic inventory")
    require(stderr.count("panicked at") == len(panics) and "could not compile" not in stderr and "error[E" not in stderr, "unexpected native failure")
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--phase", choices=("old","new"), required=True)
    for key in ("stdout", "stderr", "exit"):
        p.add_argument("--"+key, type=Path, required=True)
    a = p.parse_args()
    raw = {key:getattr(a,key).read_bytes() for key in ("stdout","stderr","exit")}
    status = int(raw["exit"].decode().strip())
    rows = verify(raw["stdout"].decode(), raw["stderr"].decode(), status, a.phase)
    print(json.dumps({"phase":a.phase,"status":status,"rows":rows,"raw":{k:{"bytes":len(v),"sha256":hashlib.sha256(v).hexdigest()} for k,v in raw.items()}}, sort_keys=True))


if __name__ == "__main__":
    main()
