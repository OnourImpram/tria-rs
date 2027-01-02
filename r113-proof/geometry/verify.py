#!/usr/bin/env python3
"""Exact native R113 raw OLD/NEW guard; no renderer or compiler execution."""
import argparse,hashlib,json,pathlib,re
NARROW="close_distinct_interval_and_authored_key"
WIDE="wide_finite_interval_does_not_erase_or_reject_weights"
ORDINARY="ordinary_sorted_endpoints_and_clip_pose_control"
CONTROLS="duplicate_single_empty_and_invalid_clip_control"
def verify(stdout,stderr,status,phase):
    old=phase=="old"
    assert status==(101 if old else 0)
    assert re.findall(r"(?m)^running (\d+) tests\s*$",stdout)==["4"]
    expected={
        NARROW: [
            "narrow mid "+("0:3f617b80 1:3df42400 pose=3ef42400" if old else "0:3f000000 1:3f000000 pose=40000000"),
            "narrow key "+("0:3f42f700 1:3e742400 pose=3f742400" if old else "0:00000000 1:3f800000 pose=40800000"),
            "narrow after pose=40800000",
        ],
        WIDE: [
            "wide quarter "+("0:3f800000 1:00000000 pose=00000000" if old else "0:3f400000 1:3e800000 pose=3f800000"),
            "wide mid "+("0:3f800000 1:00000000 pose=00000000" if old else "0:3f000000 1:3f000000 pose=40000000"),
            "wide threequarter "+("0:nonfinite 1:nonfinite pose=InvalidWeight" if old else "0:3e800000 1:3f400000 pose=40400000"),
        ],
        ORDINARY:["ordinary OK 3 pairs 4 holds 5 poses"],
        CONTROLS:["controls OK duplicate single empty invalid-clip"],
    }
    cases={}
    for name,body,statusword in re.findall(r"(?m)^test (\w+) \.\.\. ((?:R113_BLEND [^\n]+\n)+)(ok|FAILED)\s*$",stdout):
        assert name not in cases and name in expected
        rows=[line.removeprefix("R113_BLEND ") for line in body.splitlines()]
        assert rows==expected[name],(name,rows,expected[name])
        assert statusword==("FAILED" if old and name in (NARROW,WIDE) else "ok")
        cases[name]={"rows":rows,"status":statusword}
    assert set(cases)==set(expected) and stdout.count("R113_BLEND ")==8
    assert re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",stdout)==[("FAILED","2","2","0","0","0") if old else ("ok","4","0","0","0","0")]
    panics=re.findall(r"(?m)^thread '(\w+)'(?: \(\d+\))? panicked at .*:\d+:\d+:\s*\n(R113_BLEND_DISTINCT_(?:NARROW|WIDE)_REQUIRED)\s*$",stderr)
    assert set(panics)==({(NARROW,"R113_BLEND_DISTINCT_NARROW_REQUIRED"),(WIDE,"R113_BLEND_DISTINCT_WIDE_REQUIRED")} if old else set())
    assert stderr.count("panicked at")==len(panics)==(2 if old else 0) and "could not compile" not in stderr and "error[E" not in stderr
    return cases

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--phase",choices=("old","new"),required=True)
    for k in ("stdout","stderr","exit"):p.add_argument("--"+k,type=pathlib.Path,required=True)
    a=p.parse_args();raw={k:getattr(a,k).read_bytes() for k in ("stdout","stderr","exit")}
    status=int(raw["exit"]);rows=verify(raw["stdout"].decode(),raw["stderr"].decode(),status,a.phase)
    print(json.dumps({"phase":a.phase,"status":status,"rows":rows,"raw":{k:{"bytes":len(v),"sha256":hashlib.sha256(v).hexdigest()} for k,v in raw.items()}},sort_keys=True))
if __name__=="__main__":main()
