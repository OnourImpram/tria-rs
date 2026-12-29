#!/usr/bin/env python3
"""Exact current R92 adjacent actual 409 raw and immutable historical retained provenance."""
import argparse
import hashlib
import json
import re
from pathlib import Path
ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def need(x,m):
    if not x:raise AssertionError(m)
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def load(p,want=None):
    b=p.read_bytes()
    if want is not None:need(rec(b)==want,"immutable prior archived member "+p.name)
    return strict(b),rec(b)
def main():
    p=argparse.ArgumentParser();p.add_argument("--owner",type=Path,required=True);p.add_argument("--proof",type=Path,required=True);a=p.parse_args();owner=a.owner;proof=a.proof
    o,origin=load(owner/"prior-origin.json");r=o["r92"]
    need(o["schema"]=="tria-r93-native-gpu-retained-origin-v1" and o["acceptedMain"]=="5bfa7b5177bfd65b0f041a8860b88cca199b2974" and o["acceptedTree"]=="ba5f3385d6c52e75049a7021a6c65dd2a2d8e965","exact prior accepted source")
    need((r["run"],r["job"],r["artifact"],r["conclusion"],r["crc"],r["manifestRows"],r["rawCount"],r["rawBytes"],r["oldLiteral"],r["actualTyped"],r["markerCount"])==(52484151986,162366078838,18129223314,"success",850,849,409,7077888,312,59,114),"prior admitted R92 exact identity")
    old,op=load(owner/"r92-old-v2-primary.json",r["priorOldV2"])
    prior,pp=load(owner/"r92-current-primary.json",r["primary"])
    hist,hp=load(owner/"r92-historical-retained.json",r["historicalRetained"])
    porg,prp=load(owner/"r92-original-prior-origin.json",r["priorOrigin"])
    actual,ap=load(proof/"r92-current-receipt.json")
    need(old["schema"]==prior["schema"]==actual["schema"]=="tria-r92-native-gpu-diffuse-roughness-actual-v1" and old["phase"]=="old" and prior["phase"]==actual["phase"]=="corrected" and old["adapter"]==prior["adapter"]==actual["adapter"]==ADAPTER,"exact actual software adapter and prior phases")
    need(old["compile"]["exit"]==101 and old["runtime"]["exit"]==0 and old["rawCount"]==len(old["raw"])==312 and old["oldNoCallPairs"]==59 and old["actualTypedDenials"]==0,"old original genuine compile red, healthy and no-call")
    need(prior["prior"]=={"receipt":op,"literalOldRaw":312,"newActualRaw":97} and prior["compile"]["exit"]==prior["runtime"]["exit"]==0 and prior["rawCount"]==len(prior["raw"])==409 and prior["rawBytes"]==7077888 and prior["actualTypedDenials"]==59 and prior["oldNoCallPairs"]==0 and len(prior["primaryMarkers"])==114 and all(prior["raw"].get(n)==v for n,v in old["raw"].items()),"exact old R92 adjacent current and all prior raw")
    need(porg["priorR92V1Failure"] and porg["r92OldV2"],"preserve earlier scoped old V1 failure and actual V2")
    need(hist["schema"]=="tria-r92-gpu-selective-retained-actual-v1" and hist["actualSoftwareVulkanOnly"] is True and hist["origin"]==prp and hist["r90"]["currentRawLiteral"]==350 and hist["r90"]["actualTyped"]==71 and hist["r90"]["markerCount"]==129 and len(hist["r90"]["allRaw"])==350 and hist["r91"]["primaryRaw"]==272 and hist["r91"]["retainedR55Raw"]==72 and hist["r91"]["retainedR55Private"]==3,"immutable inherited historical only")
    need(prior["official"]["tar"]==old["official"]["tar"]==actual["official"]["tar"]==o["official"]["priorInner"],"identical actual official r188 tar")
    need(set(prior)==set(actual) and all(actual[k]==v for k,v in prior.items() if k not in ("compile","runtime")),"every current R92 observed result field literal prior except natural process log digests")
    for k in ("compile","runtime"):
        need(set(prior[k])==set(actual[k]) and all(actual[k][n]==v for n,v in prior[k].items() if n!="log"),"genuine exact current retained process")
        need(actual[k]["log"]==rec((proof/("r92-"+k+".log")).read_bytes()),"actual complete retained process log")
    for n in ("r92-compile","r92-runtime","r92-guard","r92-private"):
        need((proof/(n+".exit")).read_bytes()==(proof/(n+"-tee.exit")).read_bytes()==b"0\n","actual current process + tee "+n)
    observed=[x for x in (proof/"r92-runtime.log").read_text().splitlines() if x.startswith("R92_")]
    need(observed==prior["primaryMarkers"] and len(observed)==114,"current 114 exact ordered R92 actual markers")
    root=(proof/"retained-r92").resolve();found={}
    for f in root.rglob("*"):
        if f.is_file() or f.is_symlink():
            need(f.is_file() and not f.is_symlink() and f.resolve()==f,"current regular retained raw")
            found[f.relative_to(root).as_posix()]=rec(f.read_bytes())
    need(found==actual["raw"]==prior["raw"] and len(found)==409 and sum(v["bytes"] for v in found.values())==7077888,"full current R92 raw literal")
    private=(proof/"r92-private.log").read_text()
    need(re.findall(r"(?m)^test (.+) \.\.\. ok$",private)==[r["privateTest"]] and re.findall(r"(?m)^running (\d+) test$",private)==["1"] and len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; [0-9]+ filtered out; finished in [0-9.]+s$",private))==1,"actual exact named private current Naga/binding")
    result={"schema":"tria-r93-gpu-selective-retained-actual-v1","origin":origin,"r92":{"priorCurrent":pp,"priorOldV2":op,"current":ap,"currentRawLiteral":409,"currentRawBytes":7077888,"actualTyped":59,"markerCount":114,"privateNamed":r["privateTest"],"allRaw":found},"historical":{"priorReceipt":hp,"priorOrigin":prp,"r90Raw":350,"r91Raw":272,"r55Raw":72,"r55Private":3,"scope":"previous admitted historical actual only; not new current runtime"},"actualSoftwareVulkanOnly":True}
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=="__main__":main()
