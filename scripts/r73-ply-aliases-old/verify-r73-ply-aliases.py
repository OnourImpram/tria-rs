#!/usr/bin/env python3
"""Fail closed over exact old/desired native PLY alias logs, wire and facade actuals."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

TESTS=("r73_prior_canonical_legacy_and_optional_custom",
       "r73_prior_position_rejection_and_bounds","r73_desired_position_aliases",
       "r73_desired_optional_alias_groups","r73_desired_combined_alias_topologies",
       "r73_desired_selected_alias_domains")
MSGS={
    TESTS[2]:("R73 complete alternate position families must import",6),
    TESTS[3]:("R73 complete alternate optional groups must preserve their streams",9),
    TESTS[4]:("R73 complete alternate groups across ordinary mesh topologies",10),
    TESTS[5]:("R73 selected alias payloads must obey existing finite stream and declared byte bounds",6),
}
FACADE=("r73_prior_canonical_ply_cpu_glb","r73_desired_aliased_ply_cpu_glb")
FMESSAGE={FACADE[1]:("R73 alternate vertex names must retain native CPU and ordinary GLB equivalent geometry",1)}
FIELDS=("state","top","p","n","uv","rgba","indices","writer","error","wire")

def need(ok,why):
    if not ok:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def observed(test,out,err,rc,mode,messages,prefix):
    heads=list(re.finditer(r"(?m)^test ([A-Za-z0-9_]+) \.\.\. ",out))
    need(len(heads)==len(test) and {h[1] for h in heads}==set(test),"exact named tests")
    status={};rows={};all_rows=[]
    for i,h in enumerate(heads):
        body=out[h.end():heads[i+1].start() if i+1<len(heads) else len(out)]
        end=re.search(r"(?m)^(ok|FAILED)$",body)
        need(end is not None,"each exact test terminal")
        found=re.findall(re.escape(prefix)+r"[^\r\n]*",body[:end.start()])
        rows[h[1]]=found;all_rows.extend(found);status[h[1]]=end[1]
    need(sorted(all_rows)==sorted(re.findall(re.escape(prefix)+r"[^\r\n]*",out)),"no markers outside exact test blocks")
    old=mode=="old";fail=len(messages) if old else 0;passes=len(test)-fail
    need(status=={t:"FAILED" if old and t in messages else "ok" for t in test},"exact healthy and intended red names")
    need(rc==(101 if old else 0),"actual cargo exit")
    need(re.findall(r"(?m)^running (\d+) tests$",out)==[str(len(test))],"target inventory")
    result=re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$",out)
    need(result==[("FAILED" if old else "ok",str(passes),str(fail),"0","0","0")],"actual libtest terminal")
    both=out+"\n"+err
    need(not re.search(r"(?m)^error\[[A-Z0-9]+\]:",both) and both.count("panicked at")==fail,"no compiler or unrelated panic")
    need(len(re.findall(r"(?m)^error: ",err))==int(old) and (not old or "error: test failed" in err),"only deliberate failure")
    for message,count in messages.values():
        need(both.count(message)==int(old),"exact deliberate terminal")
        if old:need(re.search(re.escape(message)+r"\r?\n\s*left: "+str(count)+r"\r?\n\s*right: 0(?:\r?\n|$)",both) is not None,"exact old aggregate count")
    return rows,passes,fail,all_rows
def parse(marker,prefix,keys):
    need(marker.startswith(prefix+" "),"marker prefix")
    fields=marker[len(prefix)+1:].split(" ")
    need(len(fields)==len(keys),"exact field count")
    pairs=[x.split("=",1) for x in fields]
    need(all(len(p)==2 for p in pairs) and tuple(p[0] for p in pairs)==keys,"exact field grammar")
    return dict(pairs)
def check_midtones(actual,expected):
    need(len(actual)==len(expected)==96,"three RGBA texels")
    for i in range(0,96,8):
        a,e=actual[i:i+8],expected[i:i+8]
        if i in (0,32,64):
            f=lambda v:struct.unpack(">f",bytes.fromhex(v))[0]
            need(abs(f(a)-f(e))<=2e-6,"independent selected sRGB midtone")
        else:need(a==e,"all other channels exact")
def verify_native(out,err,rc,mode,oracle):
    groups,passes,fail,all_rows=observed(TESTS,out,err,rc,mode,MSGS,"R73_PLY_ROW")
    expect={t:[x for x in oracle["rows"] if x["test"]==t] for t in TESTS}
    need(tuple(map(len,expect.values()))==(12,7,6,9,10,6),"frozen fixture group counts")
    for test,models in expect.items():
        need(len(groups[test])==len(models),"exact case count in "+test)
        for line,x in zip(groups[test],models):
            a=parse(line,"R73_PLY_ROW",("case",*FIELDS))
            need(a.pop("case")==x["case"],"case order")
            wire=bytes.fromhex(x["wire"])
            need(wire.hex()==x["wire"] and len(wire)==x["bytes"] and sha(wire)==x["sha256"],"independent exact wire bytes")
            e={**x[mode],"wire":x["wire"]}
            if x["midtone"] and mode=="corrected":
                check_midtones(a["rgba"],e["rgba"])
                a["rgba"]=e["rgba"]
            need(a==e,"exact source wire and analytic retained/target streams: "+x["case"])
    need(len(all_rows)==50,"exact all 50 markers")
    return dict(passCount=passes,failCount=fail,markers=50,markerDigest=sha("\n".join(sorted(all_rows)).encode()),rows=groups)
def verify_facade(out,err,rc,mode):
    groups,passes,fail,all_rows=observed(FACADE,out,err,rc,mode,FMESSAGE,"R73_PLY_FACADE")
    keys=("case","state","coverage","glb_bytes","cpu_rgba_depth","worker_exact","glb_exact")
    need(len(all_rows)==2 and all(len(groups[t])==1 for t in FACADE),"two exact facade rows")
    base,target=(parse(groups[t][0],"R73_PLY_FACADE",keys) for t in FACADE)
    need(base["case"]=="canonical" and base["state"]=="healthy","positive native facade")
    need(re.fullmatch(r"[1-9][0-9]*",base["coverage"]) and int(base["coverage"])>500,"nonvacuous canonical CPU")
    need(re.fullmatch(r"[1-9][0-9]*",base["glb_bytes"]) and int(base["glb_bytes"])>100,"nonvacuous canonical GLB")
    for key in ("cpu_rgba_depth","worker_exact","glb_exact"):
        need(base[key]=="true" and target[key]==str(mode=="corrected").lower(),"exact actual facade control "+key)
    need(target["case"]=="aliases" and target["state"]==("old_gap" if mode=="old" else "corrected"),"intended facade gap")
    need(target["coverage"]==base["coverage"] and target["glb_bytes"]==base["glb_bytes"],"same actual canonical reference extent")
    return dict(passCount=passes,failCount=fail,coverage=int(base["coverage"]),glbBytes=int(base["glb_bytes"]),markers=2,
                markerDigest=sha("\n".join(sorted(all_rows)).encode()),rows=groups)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("old","corrected"),required=True)
    p.add_argument("--oracle",type=Path,required=True)
    p.add_argument("--log-dir",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();raw=a.oracle.read_bytes();oracle=json.loads(raw)
    need(oracle["classification"]=="pure_original_r73_ply_alias_wire_analytic_oracle" and tuple(oracle["tests"])==TESTS,"independent frozen oracle")
    results={}
    for scope in ("geometry","facade"):
        for profile in ("debug","release"):
            label=f"{scope}-{profile}"
            b={k:(a.log_dir/f"{label}.{k}").read_bytes() for k in ("stdout","stderr","exit")}
            rc=int(b["exit"]);need(b["exit"]==f"{rc}\n".encode(),"exact exit wire")
            args=(b["stdout"].decode(),b["stderr"].decode(),rc,a.mode)
            r=verify_native(*args,oracle) if scope=="geometry" else verify_facade(*args)
            r["raw"]={k:dict(bytes=len(v),sha256=sha(v)) for k,v in b.items()}
            results[label]=r
    for scope in ("geometry","facade"):
        x,y=(results[f"{scope}-{p}"]["rows"] for p in ("debug","release"))
        need(x.keys()==y.keys(),"same named profile rows")
        for k in x:
            need(len(x[k])==len(y[k]),"same cardinality")
            for left,right in zip(x[k],y[k]):
                if a.mode=="corrected" and "case=rgb_midtone_ascii " in left:
                    # Independent per-profile float tolerance already checked; retain
                    # all actual bits but don't assume identical powf implementation.
                    left=re.sub(r" rgba=[0-9a-f]{96} "," rgba=checked_midtone ",left)
                    right=re.sub(r" rgba=[0-9a-f]{96} "," rgba=checked_midtone ",right)
                need(left==right,"same old/all exact non-midtone profile markers")
    report=dict(classification="guarded_actual_r73_ply_vertex_aliases_"+a.mode,oracleSha256=sha(raw),profiles=results,
                actualPass=sum(r["passCount"] for r in results.values()),actualFail=sum(r["failCount"] for r in results.values()),
                markers=sum(r["markers"] for r in results.values()))
    a.out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
if __name__=="__main__":main()
