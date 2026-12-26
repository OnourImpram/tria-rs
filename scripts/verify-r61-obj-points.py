#!/usr/bin/env python3
"""Strict raw R61 OBJ explicit point test classifier; no synthetic run is native evidence."""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

INVALID = 'Invalid("OBJ contains no faces")'
S = r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
def literal(s):
    return re.escape(s)

def probe(tag, value):
    return f'R61 OBJ probe {tag}: {value}'

def ok(b, v, i):
    return f'Ok(batches={b}, vertices={v}, indices={i})'

def err(e):
    return f'Err({e})'

def limit(reason):
    return err(f'Limit("{reason}")')

def missing(tag):
    return probe(tag, err(INVALID))

def rows(*strings):
    return [literal(s) for s in strings]

A = {}
# Entries: old marker patterns, corrected marker patterns, old panic evidence.
# A positive test's panic evidence list is empty, otherwise every needle required.
def add(name, old, green, panic=()):
    A[name] = (rows(*old), rows(*green), tuple(panic))

add("r61_prior_official_cc0_all_primitive_modes", [
    "R61 prior official CC0 seven modes: vertices=76 indices=93 points=7, exact source positions",
], [
    "R61 prior official CC0 seven modes: vertices=76 indices=93 points=7, exact source positions",
])
add("r61_prior_direct_points_faces_lines_and_unknown_records", [
    "R61 prior direct PointList repeated/color, triangle/line/freeform and vertex-only controls exact",
], [
    "R61 prior direct PointList repeated/color, triangle/line/freeform and vertex-only controls exact",
])
add("r61_desired_explicit_hexagon_matches_official_points", [
    missing("hexagon"),
], [
    probe("hexagon", ok(1,7,7)),
    "R61 exact hexagon OBJ and official glTF local PointList: 7 vertices, 7 indices, no colors",
], [f'R61 explicit OBJ hexagon point elements must import: {INVALID}'])
add("r61_desired_duplicate_relative_color_and_single_point_records", [
    missing("colored"), missing("single"),
], [
    probe("colored", ok(1,4,5)), probe("single", ok(1,1,1)),
    "R61 exact point occurrence order [0, 1, 0, 2, 3], white fill/alpha, relative alias, single point and unused normals/UV",
], [f'R61 explicit duplicate and relative OBJ point elements must import: {INVALID}'])
MIXED = "R61 mixed retained two smooth faces, one line, two MTL materials, literal resolver exact"
add("r61_desired_mixed_runs_materials_and_shared_smoothing", [
    MIXED,
    'R61 OBJ mixed names=["Fold"] topologies=[TriangleList, LineList, TriangleList] totals=(3, 8, 8)',
], [
    MIXED,
    'R61 OBJ mixed names=["Fold", "Peer"] topologies=[TriangleList, PointList, LineList, TriangleList, PointList, PointList] totals=(6, 13, 13)',
], [
    "R61 mixed topology must retain all three point runs",
    "left: [TriangleList, LineList, TriangleList]",
    "right: [TriangleList, PointList, LineList, TriangleList, PointList, PointList]",
])
MALFORMED = [
    ("", "point needs at least one corner"),
    ("0", "index out of range"),
    ("4", "index out of range"),
    ("-4", "index out of range"),
    ("bad", "invalid index"),
    ("9223372036854775808", "invalid index"),
    ("1/1", "malformed point corner"),
    ("1//1", "malformed point corner"),
    ("1 0", "index out of range"),
]
add("r61_desired_malformed_point_records_reject_at_source_line", [
    *(f'R61 OBJ malformed {json.dumps(row)}: silently accepted healthy triangle' for row,_ in MALFORMED),
    missing("no-source-position"),
    "R61 OBJ malformed summary accepted=9 proper=0",
], [
    *(f'R61 OBJ malformed {json.dumps(row)}: line5 {reason}' for row,reason in MALFORMED),
    probe("no-source-position", 'Err(Wavefront { line: 1, reason: "index out of range" })'),
    "R61 OBJ malformed summary accepted=0 proper=9",
], [
    "R61 malformed point records must reject at their own source line",
    "left: (9, 0)", "right: (0, 9)",
])
BUDGET = [
    probe("point-file126", limit("OBJ bytes")),
    probe("point-source3", limit("source positions")),
]
add("r61_desired_point_only_exact_source_index_and_batch_budgets", [
    *BUDGET, missing("point-index4"), missing("point-batch0"), missing("point-exact"),
], [
    *BUDGET, probe("point-index4", limit("point indices")), probe("point-batch0", limit("OBJ batches")), probe("point-exact", ok(1,4,5)),
], [f'R61 point-only exact budgets must import: {INVALID}'])
add("r61_desired_global_output_budgets_and_long_point_records", [
    *(probe(tag, ok(3,8,8)) for tag in ("mixed-exact","mixed-vertex12","mixed-index12")),
    *(probe(tag, ok(1,3,3)) for tag in ("long-exact","long-index302","long-vertex3","long-batch1")),
], [
    probe("mixed-exact", ok(6,13,13)),
    probe("mixed-vertex12", limit("vertices")),
    probe("mixed-index12", limit("point indices")),
    probe("long-exact", ok(2,4,303)),
    probe("long-index302", limit("point indices")),
    probe("long-vertex3", limit("vertices")),
    probe("long-batch1", limit("OBJ batches")),
], [
    "R61 mixed aggregate point budgets must retain all runs",
    "left: (3, 8, 8)", "right: (6, 13, 13)",
])
ROUNDTRIP = [
    literal("R61 OBJ CPU ordinary GLB reimport: coverage=4 color_diff=0 depth_diff=0"),
    r'R61 OBJ ordinary GLB bytes=[1-9]\d* mode=0 indices=5 RGBA_positions_exact=true',
]
PRIOR = rows("R61 prior CPU independent PointList coverage=4 primary_rgb_white=exact") + ROUNDTRIP
DESIRED = rows("R61 desired CPU independent PointList coverage=4 primary_rgb_white=exact")
F = {
    "r61_prior_native_point_list_cpu_and_ordinary_glb_roundtrip": (PRIOR, PRIOR, ()),
    "r61_desired_obj_points_cpu_and_ordinary_glb_roundtrip": (
        DESIRED + rows(f"R61 OBJ CPU import: Err({INVALID})"),
        DESIRED + rows("R61 OBJ CPU import: Ok",
                       "R61 OBJ CPU OBJ source: coverage=4 color_diff=0 depth_diff=0") + ROUNDTRIP,
        (f"R61 native OBJ explicit points must import: Asset({INVALID})",),
    ),
}

def classify(log, rc, expectations):
    headers = list(re.finditer(r"(?m)^test (r61_[a-z0-9_]+) \.\.\. ", log))
    problems = []
    if collections.Counter(h.group(1) for h in headers) != collections.Counter(expectations.keys()):
        problems.append("exact test-name inventory mismatch")
    parsed = {}
    for i, h in enumerate(headers):
        end = headers[i+1].start() if i+1 < len(headers) else len(log)
        block = log[h.end():end]
        split = re.search(r"(?m)^failures:\s*$|^test result:", block)
        if split:
            block = block[:split.start()]
        statuses = re.findall(r"(?m)^(ok|FAILED)\s*$", block)
        # The panic message can also include an R61 assertion label. Only
        # stdout lines, including libtest's first-line prefix already removed,
        # are markers. Do not match arbitrary embedded substrings.
        output = re.split(r"(?m)^thread '[^']+' .*panicked at ", block, maxsplit=1)[0]
        markers = re.findall(r"(?m)^R61 (?:prior |exact |mixed |OBJ |desired CPU )[^\n]+$", output)
        parsed[h.group(1)] = (statuses, markers, block)
    def check(green):
        errors = problems[:]
        passed = len(expectations) if green else sum(not panic for _,_,panic in expectations.values())
        failed = len(expectations) - passed
        for name, (old, new, panic) in expectations.items():
            statuses, actual, block = parsed.get(name, ([], [], ""))
            expected = new if green else old
            red = bool(panic) and not green
            if statuses != (["FAILED"] if red else ["ok"]):
                errors.append(f"status mismatch {name}")
            if len(actual) != len(expected) or any(re.fullmatch(p,m) is None for p,m in zip(expected,actual)):
                errors.append(f"marker mismatch {name}")
            if len(re.findall(r"(?m)^thread '[^']+' .*panicked at ", block)) != int(red):
                errors.append(f"panic inventory mismatch {name}")
            if red and not all(p in block for p in panic):
                errors.append(f"panic cause mismatch {name}")
        summary = ("ok" if green else "FAILED", str(passed), str(failed), "0", "0", "0")
        if re.findall(S,log) != [summary] or rc != (0 if green else 101):
            errors.append("exact exit/summary mismatch")
        if errors:
            return None,errors
        all_markers = [m for _,ms,_ in parsed.values() for m in ms]
        report = dict(classification="confirmed_no_gap" if green else "confirmed_guarded_red",
                      passed=passed,failed=failed,tests=len(expectations),
                      markers=len(all_markers),marker_sha_no_lf=hashlib.sha256("\n".join(sorted(all_markers)).encode()).hexdigest(),
                      rows={name:{"status":st[0],"markers":ms} for name,(st,ms,_) in parsed.items()})
        return report,[]
    result, old_problems = check(False)
    if result is not None:
        return result
    result, green_problems = check(True)
    if result is not None:
        return result
    return dict(classification="inconclusive",old_problems=old_problems,corrected_problems=green_problems)

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("lane",choices=("asset","facade"))
    parser.add_argument("log",type=Path)
    parser.add_argument("rc",type=int)
    args=parser.parse_args()
    raw=args.log.read_bytes()
    report=classify(raw.decode("utf-8"),args.rc,A if args.lane=="asset" else F)
    report.update(lane=args.lane,exit=args.rc,raw_bytes=len(raw),raw_sha256=hashlib.sha256(raw).hexdigest())
    print(json.dumps(report,indent=2,sort_keys=True))
    raise SystemExit(int(report["classification"]=="inconclusive"))
