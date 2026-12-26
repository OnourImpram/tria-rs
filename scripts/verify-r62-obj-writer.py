#!/usr/bin/env python3
"""Strict R62 explicit native OBJ writer guard; synthetic rows are not runtime evidence."""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

S = r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
INVALID = "InvalidIndexCount"
def lit(s):
    return re.escape(s)
def rows(*s):
    return [lit(x) for x in s]
def probe(prefix, label, result):
    return f"R62 {prefix} probe {label}: {result}"
def old_probe(prefix, label):
    return lit(probe(prefix, label, f"Err({INVALID})"))
def new_probe(prefix, label, size=None):
    if size is not None:
        return lit(probe(prefix, label, f"Ok(bytes={size})"))
    return lit(f"R62 {prefix} probe {label}: Ok(bytes=") + r"[1-9]\d*\)"
def prior(patterns):
    return (patterns, patterns, ())

NUM = r"[-+0-9.eE]+"
# Three actual tiny colored triangle rows are retained verbatim in the
# baseline receipt. Test source checks all numeric channels/geometry.
TRI_RGB = (r'R62 prior triangle colored v rows=\["v 0 0 0\.25 '
           + NUM + " " + NUM + " " + NUM + r'", "v 0\.5 0 0\.25 '
           + NUM + " " + NUM + " " + NUM + r'", "v 0 0\.5 0\.25 '
           + NUM + " " + NUM + " " + NUM + r'"\]')
G = {
    "r62_prior_triangle_obj_complete_bytes_empty_and_rgb_policy": prior(
        rows("R62 prior triangle exact bytes=122 empty_header=true vertex_only_v_vt_vn=true rgb_only=true") + [TRI_RGB]),
    "r62_prior_empty_invalid_and_non_obj_formats_unchanged": prior(rows(
        "R62 prior empty raw OBJ errors=4, malformed index constructors=3, STL errors=2, PLY line error and all source points exact")),
    "r62_desired_point_obj_complete_ordered_bytes": (
        [old_probe("OBJ", "point")],
        [new_probe("OBJ", "point", 113)] + rows(
            "R62 exact point OBJ source vertices=5 occurrences=5 unique=4 no_uv_normal_face_line=true"),
        (f"R62 explicit indexed point OBJ writer must succeed: {INVALID}",)),
    "r62_desired_line_obj_complete_pairs_and_uv_bytes": (
        [old_probe("OBJ", "line")],
        [new_probe("OBJ", "line", 221)] + rows(
            "R62 exact line OBJ source vertices=6 segments=4 repeated_pair=true no_bridge=true UV_flip=true"),
        (f"R62 explicit indexed line OBJ writer must succeed: {INVALID}",)),
    "r62_desired_raw_point_and_line_rgb_only_writer": (
        [old_probe("OBJ", "point-rgb"), old_probe("OBJ", "line-rgb")],
        [new_probe("OBJ", "point-rgb"), new_probe("OBJ", "line-rgb")] + rows(
            "R62 exact raw RGB-only writer all source rows, display conversion tolerance, alpha not emitted"),
        (f"R62 point RGB-only OBJ writer must succeed: {INVALID}",)),
}
POINT_COVERAGE = lit("(2, 2, 0)")
LINE_COVERAGE = r"\((?:3[1-9]|[4-9][0-9]|[1-9][0-9]{2,}), (?:2[1-9]|[3-9][0-9]|[1-9][0-9]{2,}), 0\)"
def coverage(label, point):
    return lit(label) + (POINT_COVERAGE if point else LINE_COVERAGE)
def cpu(label, point):
    return coverage(f"R62 CPU {label}: coverage=",point) + lit(" color_diff=0 depth_diff=0")
def glb(label, point):
    return lit(f"R62 GLB {label}: bytes=") + r"[1-9]\d*" + lit(
        f" topology={'PointList' if point else 'LineList'} indices={5 if point else 8} supported attributes exact")
def prior_cpu(name, point):
    return [coverage(f"R62 prior CPU {name}: coverage=", point), cpu(f"{name} GLB reimport",point),glb(name,point)]
def desired_cpu(name, point, panic):
    prefix=[coverage(f"R62 desired CPU {name}: prior coverage=",point)]
    return (
        prefix + [old_probe("facade",name)],
        prefix + [new_probe("facade",name),cpu(name,point),cpu(f"{name} GLB reimport",point),glb(name,point)] + rows(
            f"R62 exact {name}: first-use vertices={4 if point else 5} ordered indices={5 if point else 8} RGB retained alpha omitted"),
        (f"{panic}: {INVALID}",))
F = {
    "r62_prior_official_cc0_topology_and_source_attributes": prior(rows(
        "R62 prior CC0 modes=7 vertices=76 indices=93 POINTS=7 LINES=6 exact source bytes")),
    "r62_prior_direct_raw_cpu_and_ordinary_glb_controls": prior(
        prior_cpu("direct points",True) + prior_cpu("direct lines",False)),
    "r62_desired_official_points_and_lines_obj_roundtrip": (
        [old_probe("facade","official-points"),old_probe("facade","official-lines")],
        [new_probe("facade","official-points"),new_probe("facade","official-lines")] + rows(
            "R62 exact CC0 POINTS and LINES exported/reopened with ordered local positions and occurrences"),
        (f"R62 CC0 point primitive OBJ export must succeed: {INVALID}",)),
    "r62_desired_indexed_point_obj_cpu_and_glb_roundtrip": desired_cpu(
        "OBJ points",True,"R62 indexed point OBJ CPU export must succeed"),
    "r62_desired_indexed_line_obj_cpu_and_glb_roundtrip": desired_cpu(
        "OBJ lines",False,"R62 indexed line OBJ CPU export must succeed"),
}

def classify(log, rc, expectations):
    headers = list(re.finditer(r"(?m)^test (r62_[a-z0-9_]+) \.\.\. ",log))
    problems = []
    if collections.Counter(h.group(1) for h in headers) != collections.Counter(expectations.keys()):
        problems.append("exact test-name inventory mismatch")
    parsed={}
    for i,h in enumerate(headers):
        end=headers[i+1].start() if i+1<len(headers) else len(log)
        block=log[h.end():end]
        split=re.search(r"(?m)^failures:\s*$|^test result:",block)
        if split:
            block=block[:split.start()]
        status=re.findall(r"(?m)^(ok|FAILED)\s*$",block)
        out=re.split(r"(?m)^thread '[^']+' .*panicked at ",block,maxsplit=1)[0]
        markers=re.findall(r"(?m)^R62 (?:prior |OBJ probe |exact |facade probe |desired CPU |CPU |GLB )[^\n]+$",out)
        parsed[h.group(1)]=(status,markers,block)
    def check(green):
        bad=problems[:]
        n=len(expectations)
        passed=n if green else sum(not failure for _,_,failure in expectations.values())
        failed=n-passed
        for name,(old,new,panic) in expectations.items():
            status,actual,block=parsed.get(name,([],[],""))
            red=bool(panic) and not green
            expected=new if green else old
            if status != (["FAILED"] if red else ["ok"]):
                bad.append(f"status mismatch {name}")
            if len(actual)!=len(expected) or any(re.fullmatch(p,m) is None for p,m in zip(expected,actual)):
                bad.append(f"marker mismatch {name}")
            if len(re.findall(r"(?m)^thread '[^']+' .*panicked at ",block)) != int(red):
                bad.append(f"panic inventory mismatch {name}")
            if red and not all(p in block for p in panic):
                bad.append(f"panic cause mismatch {name}")
        result=("ok" if green else "FAILED",str(passed),str(failed),"0","0","0")
        if re.findall(S,log)!=[result] or rc!=(0 if green else 101):
            bad.append("exact exit/summary mismatch")
        if bad:
            return None,bad
        markers=[m for _,ms,_ in parsed.values() for m in ms]
        return dict(classification="confirmed_no_gap" if green else "confirmed_guarded_red",
                    passed=passed,failed=failed,tests=n,markers=len(markers),
                    marker_sha_no_lf=hashlib.sha256("\n".join(sorted(markers)).encode()).hexdigest(),
                    rows={n:{"status":st[0],"markers":ms} for n,(st,ms,_) in parsed.items()}),[]
    result,old=check(False)
    if result is not None:
        return result
    result,new=check(True)
    if result is not None:
        return result
    return dict(classification="inconclusive",old_problems=old,corrected_problems=new)

def bind_prior(result, baseline, expectations, lane):
    if result["classification"]!="confirmed_no_gap" or baseline.get("classification")!="confirmed_guarded_red" or baseline.get("lane")!=lane or baseline.get("exit")!=101:
        return False
    prior_names={name for name,(_,_,panic) in expectations.items() if not panic}
    return all(result["rows"].get(n)==baseline.get("rows",{}).get(n) for n in prior_names)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("lane",choices=("geometry","facade"))
    ap.add_argument("log",type=Path)
    ap.add_argument("rc",type=int)
    ap.add_argument("--baseline",type=Path,
                    help="Optional immutable genuine old receipt; mandatory for corrected retention gate.")
    args=ap.parse_args()
    raw=args.log.read_bytes()
    expected=G if args.lane=="geometry" else F
    result=classify(raw.decode("utf-8"),args.rc,expected)
    result.update(lane=args.lane,exit=args.rc,raw_bytes=len(raw),raw_sha256=hashlib.sha256(raw).hexdigest())
    if args.baseline:
        old=args.baseline.read_bytes()
        bound=bind_prior(result,json.loads(old),expected,args.lane)
        result["baseline_receipt_sha256"]=hashlib.sha256(old).hexdigest()
        result["baseline_prior_rows_exact"]=bound
        if not bound:
            result["classification"]="inconclusive"
            result["baseline_problem"]="prior status/marker rows or baseline identity mismatch"
    print(json.dumps(result,indent=2,sort_keys=True))
    raise SystemExit(int(result["classification"]=="inconclusive"))
