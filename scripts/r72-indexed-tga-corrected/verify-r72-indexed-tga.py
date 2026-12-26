#!/usr/bin/env python3
"""Replay real R72 indexed TGA native captures against independent wire oracle."""
import argparse
import hashlib
import json
import re
from pathlib import Path

TESTS=(
 "r72_prior_nonindexed_tga_exact",
 "r72_prior_tga_limits_and_short_payload",
 "r72_desired_indexed_tga_all_origins_raw_rle",
 "r72_desired_indexed_tga_content_and_bounds",
 "r72_domain_indexed_tga_invalid_or_unsupported_headers",
 "r72_desired_mtl_indexed_tga_image_decode",
)
MESSAGES={
 TESTS[2]:("R72 valid indexed TGA must expand every palette image",8),
 TESTS[3]:("R72 selected indexed TGA must enforce precise content and budget bounds",12),
 TESTS[5]:("R72 MTL indexed TGA texture must decode through ordinary asset image dispatch",1),
}

def need(ok,why):
    if not ok:raise ValueError(why)
def H(b):return hashlib.sha256(b).hexdigest()
def truth(b): return str(bool(b)).lower()
def verified_wire(row):
    raw=bytes.fromhex(row["wire"])
    need(raw.hex()==row["wire"] and len(raw)==row["bytes"] and H(raw)==row["sha256"],"exact independent wire bytes")
    return row["wire"]

def expectation(oracle,mode):
    need(oracle["classification"]=="pure_original_tga_wire_and_analytic_oracle","independent original oracle")
    groups={t:[] for t in TESTS}
    need(tuple(len(oracle[n]) for n in ("prior","priorBounds","targets","domains","contents","mtl"))==(12,4,8,8,13,2),
         "exact independent case inventories")
    for row in oracle["prior"]:
        groups[TESTS[0]].append(f"R72_TGA_PRIOR case={row['case']} rgba={row['rgba']} wire={verified_wire(row)} direct_detected_exact=true")
    for row in oracle["priorBounds"]:
        groups[TESTS[1]].append(f"R72_TGA_PRIOR_BOUND case={row['case']} direct={row['direct']} detected={row['detected']} wire={verified_wire(row)}")
    for row in oracle["targets"]:
        old=mode=="old"
        groups[TESTS[2]].append(f"R72_TGA_TARGET case={row['case']} old={truth(old)} selected={truth(not old)} rgba={'none' if old else row['rgba']} expected={row['rgba']} wire={verified_wire(row)} direct_detected_exact=true")
    for row in oracle["contents"]:
        old=mode=="old" and row["oldGap"]
        label="old" if mode=="old" else "corrected"
        groups[TESTS[3]].append(f"R72_TGA_CONTENT case={row['case']} old={truth(old)} typed={truth(not old)} direct={row[label+'Direct']} detected={row[label+'Detected']} wire={verified_wire(row)}")
    for row in oracle["domains"]:
        direct=row["oldDirect" if mode=="old" else "correctedDirect"]
        groups[TESTS[4]].append(f"R72_TGA_DOMAIN case={row['case']} direct={direct} detected={row['detected']} wire={verified_wire(row)}")
    for row in oracle["mtl"]:
        old=mode=="old" and row["case"]=="indexed_raw_ul"
        groups[TESTS[5]].append(f"R72_TGA_MTL case={row['case']} old={truth(old)} selected={truth(not old)} rgba={'none' if old else row['rgba']} expected={row['rgba']} wire={verified_wire(row)} resource_exact=true")
    need(sum(map(len,groups.values()))==47,"exact marker count")
    return groups

def verify(stdout,stderr,rc,mode,oracle):
    expected=expectation(oracle,mode)
    heads=list(re.finditer(r"(?m)^test ([A-Za-z0-9_]+) \.\.\. ",stdout))
    need(len(heads)==6 and {m[1] for m in heads}==set(TESTS),"six exact named tests")
    status={};rows={};all_rows=[]
    for i,m in enumerate(heads):
        body=stdout[m.end():heads[i+1].start() if i+1<len(heads) else len(stdout)]
        end=re.search(r"(?m)^(ok|FAILED)$",body)
        need(end is not None,"per-test terminal")
        found=re.findall(r"R72_TGA_[A-Z_]+[^\r\n]*",body[:end.start()])
        rows[m[1]]=found
        status[m[1]]=end[1];all_rows.extend(found)
    need(rows==expected,"exact scoped markers, actual pixels, wire bytes and error values")
    need(len(all_rows)==47 and sorted(all_rows)==sorted(re.findall(r"R72_TGA_[A-Z_]+[^\r\n]*",stdout)),"exact global marker inventory")
    old=mode=="old";fails=3 if old else 0;passes=6-fails
    want={name:("FAILED" if old and name in MESSAGES else "ok") for name in TESTS}
    need(status==want,"exact individual healthy/intentional test results")
    need(rc==(101 if old else 0),"exact actual cargo exit")
    need(re.findall(r"(?m)^running (\d+) tests$",stdout)==["6"],"exact actual target inventory")
    result=re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$",stdout)
    need(result==[("FAILED" if old else "ok",str(passes),str(fails),"0","0","0")],"exact actual libtest terminal")
    both=stdout+"\n"+stderr
    need(not re.search(r"(?m)^error\[[A-Z0-9]+\]:",both) and both.count("panicked at")==fails,"no compiler or unrelated panic")
    need(len(re.findall(r"(?m)^error: ",stderr))==int(old) and (not old or "error: test failed" in stderr),"only intentional old cargo failure")
    for msg,count in MESSAGES.values():
        need(both.count(msg)==int(old),"exact deliberate terminal message")
        if old:
            need(re.search(re.escape(msg)+r"\r?\n\s*left: "+str(count)+r"\r?\n\s*right: 0(?:\r?\n|$)",both) is not None,"exact old aggregate count")
    return {"pass":passes,"fail":fails,"markers":len(all_rows),
            "markerDigest":H("\n".join(sorted(all_rows)).encode()),"rows":rows,
            "validIndexedGap":8*int(old),"typedBoundsNotYetSelected":12*int(old),"mtlDecodeGap":int(old),
            "retainedPrior":16,"invalidDeclarationsRejected":8,"encodedCapRetained":1}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("old","corrected"),required=True)
    p.add_argument("--oracle",type=Path,required=True)
    p.add_argument("--log-dir",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();raw_oracle=a.oracle.read_bytes();oracle=json.loads(raw_oracle)
    result={}
    for profile in ("debug","release"):
        raw={k:(a.log_dir/f"{profile}.{k}").read_bytes() for k in ("stdout","stderr","exit")}
        rc=int(raw["exit"].decode());need(raw["exit"]==f"{rc}\n".encode(),"actual exit wire")
        z=verify(raw["stdout"].decode(),raw["stderr"].decode(),rc,a.mode,oracle)
        z["raw"]={k:{"bytes":len(b),"sha256":H(b)} for k,b in raw.items()}
        result[profile]=z
    need(result["debug"]["rows"]==result["release"]["rows"],"both profile exact marker outcomes")
    report={"classification":"guarded_actual_r72_indexed_tga_"+a.mode,"oracleSha256":H(raw_oracle),"profiles":result,
            "actualPass":sum(x["pass"] for x in result.values()),"actualFail":sum(x["fail"] for x in result.values()),
            "markers":sum(x["markers"] for x in result.values())}
    a.out.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")

if __name__=="__main__":main()
