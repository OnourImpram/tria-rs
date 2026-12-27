#!/usr/bin/env python3
"""Fail-closed raw native old/corrected R78 chart guard; no Rust execution."""
import argparse,hashlib,json,re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
HEADER="R78_TANGENT_"
PRIOR=["ordinary","ordinary-mirrored","ordinary-swapped","ordinary-quad","zero-uv","no-triangles","unused-vertex","empty"]
DENIALS=["nonfinite-position","nonfinite-normal","nonfinite-uv","nonfinite-unused-uv","index-count","index-range"]
PRIOR_TEST="r78_prior_ordinary_charts_and_legacy_fallbacks"
TORUS_TEST="tangent::tests::tangents_are_unit_and_orthogonal_to_normals"
FACADE_TEST="advanced_primitives_and_tbn_orthogonality"
WORD=r"[0-9a-f]{8}"
PAYLOAD=WORD+r"(?:,"+WORD+r"){3}"
ORACLE_SHA="6df5066dc89f242341edc71062b9bc17cee8538b8e13a84900372fb9c2f83067"
OFFICIAL_SHA="6d8b857bed74bc6f18d06e42dd695cd76f80623f64aaa591ef36d3009af3f8d9"
def need(v,msg):
    if not v:raise AssertionError(msg)
def row(b):return {"bytes":len(b),"sha256":H(b)}
def test_name(case):return "r78_desired_"+case.replace("-","_")
def canonical(raw):return ",".join("00000000" if w=="80000000" else w for w in raw.split(","))
def oracle(path):
    b=path.read_bytes();need(H(b)==ORACLE_SHA,"independent Fraction oracle immutable");o=json.loads(b)
    need(o["counts"]=={"prior":{"cases":8,"rows":39,"vertices":23},"desired":{"cases":9,"rows":48,"vertices":30}} and o["totalMarkerRows"]==93 and o["oldPredictedMismatchingVertices"]==28,"oracle exact corpus")
    return o
def input_marker(c):return "R78_TANGENT_INPUT case="+c["case"]+" "+" ".join(k+"="+c["input"][k] for k in ("positions","normals","uv","indices"))
def complete_marker(c):return f"R78_TANGENT_COMPLETE case={c['case']} vertices={c['vertices']} triangles={c['triangles']} source_unchanged=true frame_checked=true"
def row_marker(c,i,raw):return f"R78_TANGENT_ROW case={c['case']} vertex={i} raw={raw} canonical={canonical(raw)} expected={c['target'][i]}"
def markers_and_test_starts(log):
    marks=[];starts=[]
    for l in log.splitlines():
        if HEADER not in l:continue
        m=re.fullmatch(r"(?:test (r78_[a-z0-9_]+) \.\.\. )?(R78_TANGENT_.*)",l)
        need(m is not None,"unrecognized marker framing")
        if m[1]:starts.append(m[1])
        marks.append(m[2])
    return marks,starts
def parse_native(data,rc,phase,mode,o):
    need(phase in ("prior","desired") and mode in ("old","corrected"),"mode")
    log=data.decode("utf8")
    # No compiler or unrelated setup failures may ever be accepted as intended.
    need("error[E" not in log and "could not compile" not in log and not re.search(r"(?m)^error:(?! test failed,)",log),"actual native test, no compiler/setup error")
    cases=PRIOR if phase=="prior" else sorted(n for n,v in o["cases"].items() if v["phase"]=="desired")
    tests=[PRIOR_TEST] if phase=="prior" else [test_name(n) for n in cases]
    count=len(tests);old_red=phase=="desired" and mode=="old";passed=0 if old_red else count;failed=count if old_red else 0
    need(rc==(101 if old_red else 0),"expected actual cargo exit")
    need(len(re.findall(r"(?m)^running "+str(count)+r" tests?\s*$",log))==1,"exact test harness count")
    result="FAILED" if old_red else "ok"
    regex=rf"(?m)^test result: {result}\. {passed} passed; {failed} failed; 0 ignored; 0 measured; {10-count} filtered out; finished in [0-9.]+s$"
    need(len(re.findall(regex,log))==1,"exact terminal aggregate")
    marks,starts=markers_and_test_starts(log);need(starts==tests,"exact selected named tests and ordering")
    pos=0;raw_map={};mismatch=0
    for name in cases:
        c=o["cases"][name];need(marks[pos]==input_marker(c),"exact represented input "+name);pos+=1
        raw_map[name]=[]
        for i,want in enumerate(c["target"]):
            expected_prefix=f"R78_TANGENT_ROW case={name} vertex={i} raw="
            m=re.fullmatch(re.escape(expected_prefix)+f"({PAYLOAD}) canonical=({PAYLOAD}) expected=({PAYLOAD})",marks[pos])
            need(m is not None and m[2]==canonical(m[1]) and m[3]==want,"exact vertex row "+name)
            if phase=="prior" or mode=="old":
                need(m[1]==c["oldPredictedRaw"][i],"actual old/retained raw words "+name)
            else:need(m[2]==want,"actual corrected canonical direction/hand "+name)
            mismatch+=m[2]!=want;raw_map[name].append(m[1]);pos+=1
        need(marks[pos]==complete_marker(c),"all pre-assert finite/orthonormal/immutable controls "+name);pos+=1
    if phase=="prior":
        for n in DENIALS:
            need(marks[pos]==f"R78_TANGENT_DENIAL case={n} error={o['denials'][n]}","exact existing typed denial "+n);pos+=1
    need(pos==len(marks)==(45 if phase=="prior" else 48),"complete marker chronology")
    if old_red:
        expected_fail={test_name(n):n for n in cases}
        panics=re.findall(r"(?m)^thread '([^']+)' \([^\n]+\) panicked at (?:[^\n]*?/)?tests/r78_uv_chart_tangents\.rs:125:\d+:\s*\nassertion `left == right` failed: R78 tangent chart direction/hand: ([a-z0-9-]+)$",log)
        need(len(panics)==9 and dict(panics)==expected_fail and log.count("panicked at")==9,"only nine intended exact old orientation assertion failures")
        need(log.count("assertion `left == right` failed: R78 tangent chart direction/hand: ")==9 and mismatch==28,"actual 28 mismatching vertices and intended assertions")
        need(len(re.findall(r"(?m)^FAILED$",log))==9,"all old desired test statuses")
    else:
        need("panicked at" not in log and "FAILED" not in log and mismatch==0 and len(re.findall(r"(?m)^ok$",log))==count,"all selected successes")
    return {"exit":rc,"tests":tests,"passed":passed,"failed":failed,"markers":len(marks),"markerSHA256":H("\n".join(marks).encode()),"raw":raw_map,"mismatchVertices":mismatch,"actualLog":row(data)}
def retained(data,rc,name):
    t=data.decode();need(rc==0 and "panicked at" not in t and "error[E" not in t and len(re.findall(r"(?m)^running 1 test\s*$",t))==1,"retained actual selected "+name)
    need(len(re.findall(r"(?m)^test "+re.escape(name)+r" \.\.\. ok$",t))==1 and len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in [0-9.]+s$",t))==1,"retained exact terminal "+name)
    return {"test":name,"exit":rc,"actualLog":row(data)}
def official(data,o):
    need(H(data)==OFFICIAL_SHA,"actual local reference complete byte retention");v=json.loads(data)
    need(v["revision"]=="188" and v["oracleSHA256"]==ORACLE_SHA and v["caseCount"]==14 and v["vertices"]==46 and v["moduleSHA256"]=="39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d" and v["coreSHA256"]=="d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7","official reference identity")
    cases={r["case"]:r for r in v["cases"]};need(len(cases)==14 and set(cases)=={n for n,c in o["cases"].items() if c["officialUsedVertices"]},"official exact case inventory")
    for n,c in cases.items():
        a=o["cases"][n];need([r["vertex"] for r in c["used"]]==a["officialUsedVertices"],"official used vertex ordinals")
        for r in c["used"]:need(canonical(r["raw"])==r["canonical"]==a["target"][r["vertex"]],"official full used words")
    return {"receipt":row(data),"caseCount":14,"vertices":46}
def audit(root,mode,o,old=None):
    profiles={}
    for p in ("debug","release"):
        d=root/p;exit=lambda n:int((d/(n+".exit")).read_text())
        profiles[p]={
            "prior":parse_native((d/"prior.log").read_bytes(),exit("prior"),"prior",mode,o),
            "desired":parse_native((d/"desired.log").read_bytes(),exit("desired"),"desired",mode,o),
            "torus":retained((d/"torus.log").read_bytes(),exit("torus"),TORUS_TEST),
            "facade":retained((d/"facade.log").read_bytes(),exit("facade"),FACADE_TEST),
        }
    for phase in ("prior","desired"):
        d,r=(profiles[p][phase] for p in ("debug","release"));need(d["raw"]==r["raw"] and d["markerSHA256"]==r["markerSHA256"],"exact complete cross-profile raw "+phase)
    out={"classification":"actual_old_uv_chart_loss" if mode=="old" else "actual_corrected_uv_chart_generation","mode":mode,"profiles":profiles,"official":official((root/"official.actual.json").read_bytes(),o),"desiredCasesPerProfile":9,"priorCasesPerProfile":8,"markerRowsPerProfile":93,"exactCrossProfileRaw":True}
    if mode=="corrected":
        need(old is not None and old["classification"]=="actual_old_uv_chart_loss" and old["exactCrossProfileRaw"] and old["markerRowsPerProfile"]==93,"immutable admitted old actual receipt")
        for p in ("debug","release"):
            a,b=old["profiles"][p],profiles[p]
            need(a["prior"]["raw"]==b["prior"]["raw"] and a["prior"]["markerSHA256"]==b["prior"]["markerSHA256"] and a["desired"]["mismatchVertices"]==28,"exact historical healthy/old runtime defect")
            for n,c in o["cases"].items():
                if c["phase"]!="desired":continue
                for i,raw in enumerate(a["desired"]["raw"][n]):
                    if i not in c["oldPredictedMismatchVertices"]:need(b["desired"]["raw"][n][i]==raw,"unaffected original mixed incident vertex raw retained")
        out["oldHealthyExact"]=True
    return out
def self_test(o):
    # Parser-only synthetic observations; never persisted or described as actual.
    def example(phase,mode):
        cases=PRIOR if phase=="prior" else sorted(n for n,c in o["cases"].items() if c["phase"]=="desired")
        tests=[PRIOR_TEST] if phase=="prior" else [test_name(n) for n in cases]
        red=phase=="desired" and mode=="old";n=len(tests);lines=[f"running {n} tests" if n!=1 else "running 1 test"]
        for i,name in enumerate(cases):
            c=o["cases"][name];line=input_marker(c)
            if phase=="desired" or i==0:line="test "+(test_name(name) if phase=="desired" else PRIOR_TEST)+" ... "+line
            lines.append(line)
            lines += [row_marker(c,j,raw) for j,raw in enumerate(c["oldPredictedRaw"] if red or phase=="prior" else c["target"])]
            lines.append(complete_marker(c))
            if red:
                lines.extend([f"thread '{test_name(name)}' (1234) panicked at crates/tria-geometry/tests/r78_uv_chart_tangents.rs:125:5:",f"assertion `left == right` failed: R78 tangent chart direction/hand: {name}","FAILED"])
            elif phase=="desired":lines.append("ok")
        if phase=="prior":
            lines += [f"R78_TANGENT_DENIAL case={name} error={o['denials'][name]}" for name in DENIALS]
            lines.append("ok")
        lines.append(f"test result: {'FAILED' if red else 'ok'}. {0 if red else n} passed; {n if red else 0} failed; 0 ignored; 0 measured; {10-n} filtered out; finished in 0.00s")
        return ("\n".join(lines)+"\n").encode(),101 if red else 0
    for p in ("prior","desired"):
        for mode in ("old","corrected"):
            b,rc=example(p,mode);parse_native(b,rc,p,mode,o)
    old,rc=example("desired","old");good,_=example("prior","old")
    candidates=[(old,0,"desired","old"),(old.replace(b"source_unchanged=true",b"source_unchanged=false",1),rc,"desired","old"),(old.replace(b":125:5",b":124:5",1),rc,"desired","old"),(old.replace(b"raw=bf800000",b"raw=3f800000",1),rc,"desired","old"),(old.replace(b"positions=",b"other=",1),rc,"desired","old"),(old.replace(b"9 failed;",b"8 failed;",1),rc,"desired","old"),(old+b"error[E0001]: unrelated\n",rc,"desired","old"),(good.replace(b"IndexOutOfBounds",b"NonFiniteVertex"),0,"prior","old"),(good.replace(b"frame_checked=true",b"frame_checked=false",1),0,"prior","old")]
    for b,c,p,m in candidates:
        try:parse_native(b,c,p,m,o)
        except (AssertionError,IndexError):pass
        else:raise AssertionError("malformed observation accepted")
    print("Parser-only: four positive and nine malformed observations rejected. No native runtime claim.")
def main():
    p=argparse.ArgumentParser();p.add_argument("--oracle",type=Path,required=True);p.add_argument("--root",type=Path);p.add_argument("--mode",choices=("old","corrected"));p.add_argument("--out",type=Path);p.add_argument("--old-receipt",type=Path);p.add_argument("--self-test",action="store_true");a=p.parse_args();o=oracle(a.oracle)
    if a.self_test:self_test(o);return
    need(a.root and a.mode and a.out,"actual proof arguments")
    old=json.loads(a.old_receipt.read_bytes()) if a.old_receipt else None
    out=audit(a.root,a.mode,o,old);a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n");print(out["classification"])
if __name__=="__main__":main()
