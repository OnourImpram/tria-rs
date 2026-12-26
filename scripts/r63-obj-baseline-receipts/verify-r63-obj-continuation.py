#!/usr/bin/env python3
"""Strict R63 continuation classifier. Synthetic validation is not native evidence."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re

S = r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
L = re.escape
def literals(*s):
    return [L(x) for x in s]
def ok(label, counts):
    return L(f"R63 native probe {label}: Ok({','.join(map(str,counts))})")
def wf(label, line, reason):
    return L(f'R63 native probe {label}: Err(Wavefront {{ line: {line}, reason: "{reason}" }})')
def lim(label, reason):
    return L(f'R63 native probe {label}: Err(Limit("{reason}"))')
def prior(*lines):
    p=literals(*lines)
    return p,p,()
def desired(old, new, marker, panic, cause=None):
    return old,new+literals(marker),tuple(x for x in (panic,cause) if x)

A = {
    "r63_prior_plain_topologies_and_literal_controls": prior(
        "R63 prior plain topology positions/indices/UV/RGB exact; LF/CRLF/BOM; comment backslash and literal resolver exact"),
    "r63_prior_per_statement_limits_and_malformed_controls": prior(
        "R63 prior file/index caps, plain 256 polygon/762 indices, 257 cap, ordinary malformed and freeform exact"),
    "r63_desired_face_lf_crlf_and_quad": desired(
        [wf(x,11,"invalid index") for x in ("face-lf","face-crlf","face-quad")],
        [ok("face-lf",(1,3,3)),ok("face-crlf",(1,3,3)),ok("face-quad",(1,4,6))],
        "R63 exact continued LF/CRLF triangle, independent quad winding and attributes match",
        "R63 continued FACE must import", 'Wavefront { line: 11, reason: "invalid index" }'),
    "r63_desired_line_continuation": desired(
        [wf(x,11,"invalid index") for x in ("line-lf","line-crlf")],
        [ok(x,(1,3,4)) for x in ("line-lf","line-crlf")],
        "R63 exact continued line pair order, relative UV references and no implicit bridge",
        "R63 continued LINE must import", 'Wavefront { line: 11, reason: "invalid index" }'),
    "r63_desired_point_continuation": desired(
        [wf(x,11,"invalid index") for x in ("point-lf","point-crlf")],
        [ok(x,(1,2,3)) for x in ("point-lf","point-crlf")],
        "R63 exact continued point occurrences=3 unique=2 and RGB",
        "R63 continued POINT must import", 'Wavefront { line: 11, reason: "invalid index" }'),
    "r63_desired_numeric_token_continuation": desired(
        [wf(x,line,"expected finite number") for x,line in (("numeric-position",2),("numeric-uv",7),("numeric-normal",10))],
        [ok(x,(1,3,3)) for x in ("numeric-position","numeric-uv","numeric-normal")],
        "R63 exact numeric token splice and position/UV/normal source rows",
        "R63 numeric continuation must splice exact bytes", 'Wavefront { line: 2, reason: "expected finite number" }'),
    "r63_desired_resolver_and_mixed_topology": desired(
        [ok("resolver",(3,8,10)),L("R63 resolver calls="+json.dumps(["folder/long\\"]))],
        [ok("resolver",(3,8,10)),L("R63 resolver calls="+json.dumps(["folder/longname.mtl"]))],
        "R63 exact resolver literal once, material and three ordered topology batches",
        "R63 continued resolver name must splice exactly"),
    "r63_desired_continued_limits": desired(
        [wf("limit-exact",11,"invalid index"),lim("limit-file-low","OBJ bytes"),
         wf("limit-index-low",11,"invalid index"),wf("limit-polygon",11,"invalid index")],
        [ok("limit-exact",(1,3,3)),lim("limit-file-low","OBJ bytes"),
         lim("limit-index-low","triangle indices"),lim("limit-polygon","256 corners per polygon")],
        "R63 exact raw byte cap, continued triangle index cap, 256/257 logical corner boundary",
        "R63 exact continued budgets must admit",'Wavefront { line: 11, reason: "invalid index" }'),
    "r63_desired_logical_diagnostics": desired(
        [wf(x,11,"invalid index") for x in ("diagnostic-dangling","diagnostic-later","diagnostic-next")],
        [wf("diagnostic-dangling",11,"unterminated OBJ continuation"),wf("diagnostic-later",11,"index out of range"),wf("diagnostic-next",13,"index out of range")],
        "R63 exact dangling start11, later-fragment start11, next physical13 diagnostics",
        "R63 logical-line diagnostics must retain physical start",'Wavefront { line: 11, reason: "invalid index" }'),
}
N = r"[1-9]\d*"
def coverage(label):
    return {"face": r"(?:10[1-9]|1[1-9]\d|[2-9]\d{2}|[1-9]\d{3,})",
            "line": r"(?:2[1-9]|[3-9]\d|[1-9]\d{2,})",
            "point": "2"}[label]
def facade_prefix(label):
    return L(f"R63 desired CPU {label}: prior coverage=")+coverage(label)
def facade_prior(label):
    indices={"face":3,"line":4,"point":3}[label]
    return L(f"R63 prior CPU {label}: coverage=")+coverage(label)+L(" GLB bytes=")+N+L(f" indices={indices} color_diff=0 depth_diff=0")
def facade_desired(label):
    indices={"face":3,"line":4,"point":3}[label]
    p=facade_prefix(label)
    old=[p]+[L(f'R63 facade probe {label}-{kind}: Err(Wavefront {{ line: 11, reason: "invalid index" }})') for kind in ("lf","crlf")]
    new=[p]+[L(f"R63 facade probe {label}-{kind}: Ok") for kind in ("lf","crlf")]+[
        L(f"R63 exact CPU {label}: coverage=")+coverage(label)+L(" GLB bytes=")+N+L(f" indices={indices} LF/CRLF workers1/4 color_diff=0 depth_diff=0")]
    return old,new,("R63 continued OBJ facade must import",'Wavefront { line: 11, reason: "invalid index" }')
P=[facade_prior(x) for x in ("face","line","point")]
F={"r63_prior_ordinary_native_cpu_and_glb_controls":(P,P,())}
F.update({f"r63_desired_{x}_native_cpu_and_glb":facade_desired(x) for x in ("face","line","point")})

def classify(log, rc, expectations):
    headers=list(re.finditer(r"(?m)^test (r63_[a-z0-9_]+) \.\.\. ",log))
    issues=[]
    if collections.Counter(x.group(1) for x in headers)!=collections.Counter(expectations.keys()):
        issues.append("exact test-name inventory mismatch")
    parsed={}
    for i,h in enumerate(headers):
        end=headers[i+1].start() if i+1<len(headers) else len(log)
        block=log[h.end():end]
        split=re.search(r"(?m)^failures:\s*$|^test result:",block)
        if split:
            block=block[:split.start()]
        status=re.findall(r"(?m)^(ok|FAILED)\s*$",block)
        output=re.split(r"(?m)^thread '[^']+' .*panicked at ",block,maxsplit=1)[0]
        markers=re.findall(r"(?m)^R63 (?:prior |native probe |resolver calls=|exact |desired CPU |facade probe )[^ \n][^\n]*$",output)
        if len(re.findall(r"(?m)^R63 ",output))!=len(markers):
            issues.append("unclassified R63 marker "+h.group(1))
        parsed[h.group(1)]=(status,markers,block)
    def check(green):
        bad=issues[:]
        passed=len(expectations) if green else sum(not p for _,_,p in expectations.values())
        failed=len(expectations)-passed
        for name,(old,new,panic) in expectations.items():
            status,actual,block=parsed.get(name,([],[],""))
            red=bool(panic) and not green
            patterns=new if green else old
            if status!=(["FAILED"] if red else ["ok"]):
                bad.append("status "+name)
            if len(actual)!=len(patterns) or any(re.fullmatch(p,m) is None for p,m in zip(patterns,actual)):
                bad.append("marker "+name)
            if len(re.findall(r"(?m)^thread '[^']+' .*panicked at ",block))!=int(red):
                bad.append("panic inventory "+name)
            if red and not all(x in block for x in panic):
                bad.append("panic cause "+name)
            if green and name in F and name!="r63_prior_ordinary_native_cpu_and_glb_controls":
                if len(actual)==4:
                    cov1=re.search(r"coverage=(\d+)",actual[0])
                    cov2=re.search(r"coverage=(\d+)",actual[3])
                    if not cov1 or not cov2 or cov1.group(1)!=cov2.group(1):
                        bad.append("target coverage mismatch "+name)
        wanted=("ok" if green else "FAILED",str(passed),str(failed),"0","0","0")
        if re.findall(S,log)!=[wanted] or rc!=(0 if green else 101):
            bad.append("exact summary/exit mismatch")
        if bad:
            return None,bad
        rows={n:{"status":s[0],"markers":m} for n,(s,m,_) in parsed.items()}
        markers=[m for row in rows.values() for m in row["markers"]]
        return {"classification":"confirmed_no_gap" if green else "confirmed_guarded_red",
                "tests":len(expectations),"passed":passed,"failed":failed,"markers":len(markers),
                "marker_sha_no_lf":hashlib.sha256("\n".join(sorted(markers)).encode()).hexdigest(),
                "rows":rows},[]
    q,old=check(False)
    if q is not None: return q
    q,new=check(True)
    if q is not None: return q
    return {"classification":"inconclusive","old_problems":old,"corrected_problems":new}

def bind(result, baseline, expectations, lane):
    if (result["classification"]!="confirmed_no_gap" or
        baseline.get("classification")!="confirmed_guarded_red" or
        baseline.get("lane")!=lane or baseline.get("exit")!=101 or
        set(baseline.get("rows",{}))!=set(expectations)):
        return False
    for name,(_,_,p) in expectations.items():
        old=baseline["rows"][name]
        new=result["rows"][name]
        if not p and old!=new:
            return False
        if lane=="facade" and p and old["markers"][0]!=new["markers"][0]:
            return False
    return True

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("lane",choices=("asset","facade"))
    p.add_argument("log",type=Path)
    p.add_argument("rc",type=int)
    p.add_argument("--baseline",type=Path)
    args=p.parse_args()
    raw=args.log.read_bytes()
    expected=A if args.lane=="asset" else F
    result=classify(raw.decode("utf8"),args.rc,expected)
    result.update(lane=args.lane,exit=args.rc,raw_bytes=len(raw),raw_sha256=hashlib.sha256(raw).hexdigest())
    if args.baseline:
        old=args.baseline.read_bytes()
        valid=bind(result,json.loads(old),expected,args.lane)
        result["baseline_receipt_sha256"]=hashlib.sha256(old).hexdigest()
        result["baseline_prior_rows_exact"]=valid
        if not valid:
            result["classification"]="inconclusive"
    print(json.dumps(result,indent=2,sort_keys=True))
    raise SystemExit(int(result["classification"]=="inconclusive"))
