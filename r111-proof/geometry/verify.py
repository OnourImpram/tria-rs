#!/usr/bin/env python3
"""Strict frozen R111 represented ring regression receipt; no native work."""
import argparse
import hashlib
import json
from pathlib import Path
import re

CASES = {
    "large_annulus_four_rows": ("annulus", "OK 25 32 7e800000 7ea00000 7ec00000 7ee00000 7f000000"),
    "large_disc_two_rows": ("disc", "OK 15 12 00000000 7e800000 7f000000"),
    "large_safe_multiplication_control": ("safe", "OK 15 16 7e800000 7ec00000 7f000000"),
    "ordinary_closed_exact_control": ("ordinary", "OK 15 16 3f800000 40000000 40400000"),
    "ordinary_partial_exact_control": ("partial", "OK 20 24 exact"),
    "typed_invalid_controls": ("invalid", "OK 7 InvalidPrimitive"),
}
TARGETS = {"large_annulus_four_rows", "large_disc_two_rows"}
def require(condition, message):
    if not condition:
        raise ValueError(message)

def verify(stdout, stderr, exitcode, phase):
    old = phase == "old"
    require(exitcode == (101 if old else 0), "native exit")
    running = re.findall(r"(?m)^running (\d+) tests\s*$", stdout)
    require(running == ["6"], "running inventory")
    raw = re.findall(r"(?m)^test (\w+) \.\.\. R111_RING (\w+) ([^\n]+)\n(ok|FAILED)\s*$", stdout)
    require(len(raw) == len(CASES), "test row inventory")
    require(len(re.findall(r"R111_RING", stdout)) == len(CASES), "raw marker inventory")
    got = {}
    for name, marker, values, outcome in raw:
        require(name not in got and name in CASES, "unexpected/duplicate test")
        red = old and name in TARGETS
        want_marker, want_values = CASES[name]
        require(marker == want_marker, "marker identity " + name)
        require(values == ("ERR NonFiniteVertex" if red else want_values), "raw values " + name)
        require(outcome == ("FAILED" if red else "ok"), "test outcome " + name)
        got[name] = [marker, values, outcome]
    require(set(got) == set(CASES), "named test inventory")
    totals = re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", stdout)
    require(totals == [("FAILED","4","2","0","0","0") if old else ("ok","6","0","0","0","0")], "summary")
    panics = re.findall(r"(?m)^thread '(\w+)'(?: \(\d+\))? panicked at .*:\d+:\d+:\s*\nR111 expected representable ring: NonFiniteVertex\s*$", stderr)
    require(len(panics) == (2 if old else 0) and set(panics) == (TARGETS if old else set()), "intended panic inventory")
    require(stderr.count("panicked at") == len(panics), "unexpected panic")
    return got

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=("old","new"), required=True)
    ap.add_argument("--stdout", type=Path, required=True)
    ap.add_argument("--stderr", type=Path, required=True)
    ap.add_argument("--exit", type=Path, required=True)
    args = ap.parse_args()
    paths = {k: getattr(args,k) for k in ("stdout","stderr","exit")}
    outputs = {k: p.read_bytes() for k,p in paths.items()}
    status = int(outputs["exit"].decode().strip())
    rows = verify(outputs["stdout"].decode(), outputs["stderr"].decode(), status, args.phase)
    print(json.dumps({"phase":args.phase,"status":status,"rows":rows,
                      "raw":{k:{"bytes":len(v),"sha256":hashlib.sha256(v).hexdigest()} for k,v in outputs.items()}},
                     sort_keys=True))
if __name__ == "__main__":
    main()
