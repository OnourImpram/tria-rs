#!/usr/bin/env python3
"""R64 strict STL facet-color red/new guard; draft, no native runtime yet."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re

S=r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
L=re.escape
def exact(*s): return [L(x) for x in s]
def prior(*s):
    p=exact(*s)
    return p,p,()
def probe(label,green):
    return f"R64 STL probe {label}: vertices={10 if green else 6} indices=12 colors={'true' if green else 'false'}"
def desired(labels,marker,*panic):
    return exact(*(probe(l,False) for l in labels)),exact(*(probe(l,True) for l in labels),marker),panic

G={
"r64_prior_unmarked_and_incomplete_binary_records":prior("R64 prior STL no marker and incomplete header retain exact 6 welded vertices/12 indices, nonzero attributes ignored, trailing bytes and plain writer exact"),
"r64_prior_ascii_and_malformed_counts":prior("R64 prior ASCII colorless and truncated/oversized binary fail without partial mesh"),
"r64_desired_header_default_and_linear_facet_colors":desired(("linear",),"R64 exact default bit, asymmetric RGB5 order, sRGB conversion and constant header alpha all 12 occurrences","R64 explicit Magics linear RGBA must be retained"),
"r64_desired_color_seam_and_same_color_weld":desired(("seam",),"R64 exact color-aware 10 vertex seam and same-color weld; uncolored STL writer bytes unchanged","R64 facet color seam must preserve ten vertices","left: 6","right: 10"),
"r64_desired_complete_boundary_last_marker_and_trailing":desired(("boundary","duplicate","trailing"),"R64 exact complete marker at header boundary, last complete precedence and native trailing bytes","R64 complete header at byte seventy must admit colors"),
"r64_desired_degenerate_zero_alpha_color_and_selected_limits":(
    exact("R64 prior selected oversized headers reject and unmarked degenerate normal/indices exact","R64 STL degenerate probe: vertices=1 indices=6 colors=false"),
    exact("R64 prior selected oversized headers reject and unmarked degenerate normal/indices exact","R64 STL degenerate probe: vertices=2 indices=6 colors=true","R64 exact degenerate fallback normal, zero alpha and color-separated vertex identities"),
    ("R64 degenerate alpha-zero facet colors must be retained",)),
}
POS=r'[1-9]\d*'
BIG=r'(?:10[1-9]|1[1-9]\d|[2-9]\d{2}|[1-9]\d{3,})'
P=L("R64 prior STL CPU coverage=")+BIG+L(" GLB bytes=")+POS+L(" vertices=6 indices=12 colors=false color_diff=0 depth_diff=0")
B=L("R64 desired baked reference RGB pixels=")+BIG+"/"+BIG+"/"+BIG+L(" prior_plain_diff=")+BIG
O=L("R64 STL facade probe: vertices=6 indices=12 colors=false color_diff=")+BIG
N=L("R64 STL facade probe: vertices=10 indices=12 colors=true color_diff=0")
T=L("R64 exact STL CPU RGB pixels=")+BIG+"/"+BIG+"/"+BIG+L(" GLB bytes=")+POS+L(" vertices=10 indices=12 color_diff=0 depth_diff=0")
F={
"r64_prior_stl_plain_cpu_and_glb":([P],[P],()),
"r64_desired_stl_rgb_cpu_and_glb":([B,O],[B,N,T],("R64 opaque STL facet colors must survive native import",)),
}
def classify(log,rc,expectations):
    heads=list(re.finditer(r'(?m)^test (r64_[a-z0-9_]+) \.\.\. ',log))
    problems=[]
    if collections.Counter(h.group(1) for h in heads)!=collections.Counter(expectations.keys()):
        problems.append("test inventory")
    parsed={}
    for i,h in enumerate(heads):
        block=log[h.end():heads[i+1].start() if i+1<len(heads) else len(log)]
        split=re.search(r"(?m)^failures:\s*$|^test result:",block)
        if split:block=block[:split.start()]
        statuses=re.findall(r"(?m)^(ok|FAILED)\s*$",block)
        marker_text=re.split(r"(?m)^thread '[^']+' .*panicked at ",block,maxsplit=1)[0]
        markers=re.findall(r"(?m)^R64 (?:prior |STL probe |STL degenerate probe: |exact |desired baked reference |STL facade probe: )[^\n]+$",marker_text)
        if len(re.findall(r"(?m)^R64 ",marker_text))!=len(markers):problems.append("unknown marker "+h.group(1))
        parsed[h.group(1)]=(statuses,markers,block)
    def check(green):
        bad=problems[:]
        passed=len(expectations) if green else sum(not x[2] for x in expectations.values())
        failed=len(expectations)-passed
        for name,(old,new,causes) in expectations.items():
            statuses,ms,block=parsed.get(name,([],[],""))
            red=bool(causes) and not green
            want=new if green else old
            if statuses!=(["FAILED"] if red else ["ok"]):bad.append("status "+name)
            if len(ms)!=len(want) or any(re.fullmatch(p,m) is None for p,m in zip(want,ms)):bad.append("markers "+name)
            if len(re.findall(r"(?m)^thread '[^']+' .*panicked at ",block))!=int(red):bad.append("panic inventory "+name)
            if red and not all(x in block for x in causes):bad.append("panic cause "+name)
        if expectations is F and not bad:
            old_ms=parsed["r64_prior_stl_plain_cpu_and_glb"][1]
            target=parsed["r64_desired_stl_rgb_cpu_and_glb"][1]
            a=re.search(r"coverage=(\d+)",old_ms[0])
            b=re.search(r"RGB pixels=(\d+)/(\d+)/(\d+) prior_plain_diff=(\d+)",target[0])
            c=re.search(r"color_diff=(\d+)",target[1])
            if not a or not b or not c or int(a.group(1))!=sum(map(int,b.groups()[:3])):bad.append("CPU coverage relation")
            elif not green and c.group(1)!=b.group(4):bad.append("old exact color-drop reference")
            elif green:
                d=re.search(r"RGB pixels=(\d+)/(\d+)/(\d+) GLB",target[2])
                if not d or d.groups()!=b.groups()[:3] or c.group(1)!="0":bad.append("new exact color reference")
        summary=("ok" if green else "FAILED",str(passed),str(failed),"0","0","0")
        if re.findall(S,log)!=[summary] or rc!=(0 if green else 101):bad.append("summary/exit")
        if bad:return None,bad
        rows={n:{"status":s[0],"markers":m} for n,(s,m,_) in parsed.items()}
        ms=[m for v in rows.values() for m in v["markers"]]
        return {"classification":"confirmed_no_gap" if green else "confirmed_guarded_red","passed":passed,"failed":failed,
                "tests":len(expectations),"markers":len(ms),"marker_sha_no_lf":hashlib.sha256("\n".join(sorted(ms)).encode()).hexdigest(),"rows":rows},[]
    result,old=check(False)
    if result:return result
    result,new=check(True)
    if result:return result
    return {"classification":"inconclusive","old_problems":old,"corrected_problems":new}
def bind(result,baseline,expectations,lane):
    if result.get("classification")!="confirmed_no_gap" or baseline.get("classification")!="confirmed_guarded_red" or baseline.get("exit")!=101 or baseline.get("lane")!=lane or set(baseline.get("rows",{}))!=set(expectations):
        return False
    for n,(_,_,p) in expectations.items():
        if not p and baseline["rows"][n]!=result["rows"][n]:return False
        if lane=="facade" and p and baseline["rows"][n]["markers"][0]!=result["rows"][n]["markers"][0]:return False
    return True
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("lane",choices=("geometry","facade"))
    p.add_argument("log",type=Path)
    p.add_argument("rc",type=int)
    p.add_argument("--baseline",type=Path)
    a=p.parse_args()
    raw=a.log.read_bytes()
    expected=G if a.lane=="geometry" else F
    result=classify(raw.decode(),a.rc,expected)
    result.update(lane=a.lane,exit=a.rc,raw_bytes=len(raw),raw_sha256=hashlib.sha256(raw).hexdigest())
    if a.baseline:
        prior=a.baseline.read_bytes()
        valid=bind(result,json.loads(prior),expected,a.lane)
        result.update(baseline_prior_rows_exact=valid,baseline_receipt_sha256=hashlib.sha256(prior).hexdigest())
        if not valid:result["classification"]="inconclusive"
    print(json.dumps(result,indent=2,sort_keys=True))
    raise SystemExit(int(result["classification"]=="inconclusive"))
