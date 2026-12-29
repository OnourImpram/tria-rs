#!/usr/bin/env python3
"""Literal R90 nearest native sidecar actual, and separately historical R91/R55."""
import argparse
import hashlib
import json
from pathlib import Path
ADAPTER = 'AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def need(x,m):
    if not x:raise AssertionError(m)
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:
            need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def load(p,want=None):
    b=p.read_bytes()
    if want is not None:need(rec(b)==want,"immutable exact archived member "+p.name)
    return strict(b),rec(b)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--owner",type=Path,required=True);p.add_argument("--proof",type=Path,required=True)
    q=p.parse_args();owner=q.owner;proof=q.proof
    o,origin=load(owner/"prior-origin.json")
    need(o["schema"]=="tria-r92-native-gpu-retained-origin-v1","actual prior origin schema")
    a=o["r90"];b=o["r91"]
    need((a["run"],a["job"],a["artifact"],a["conclusion"],a["crc"],a["manifestRows"],a["rawCount"],a["oldLiteral"],a["actualTyped"],a["primaryMarkers"])==(52436246849,162208073184,18108383138,"success",714,713,350,264,71,129),"exact admitted R90 actual identity")
    need((b["run"],b["job"],b["artifact"],b["conclusion"],b["crc"],b["manifestRows"],b["rawCount"],b["oldLiteral"],b["actualTyped"],b["primaryMarkers"])==(52457578184,162278576542,18117253777,"success",425,424,272,201,28,69),"exact admitted R91 actual identity")
    old,old_pin=load(owner/"r90-old-primary.json",a["oldPrimary"])
    prior,prior_pin=load(owner/"r90-current-primary.json",a["primary"])
    optics,optics_pin=load(owner/"r91-current-primary.json",b["primary"])
    actual,actual_pin=load(proof/"retained-r90-receipt.json")
    marks,marks_pin=load(owner/"r90-current-markers.json")
    need(prior["schema"]=="tria-r90-native-gpu-specular-maps-actual-v1" and prior["phase"]=="corrected" and prior["adapter"]==ADAPTER and prior["compile"]["exit"]==prior["runtime"]["exit"]==0 and prior["actualTypedDenials"]==71 and prior["oldNoCallPairs"]==0 and prior["oldGapCharts"]==28 and prior["healthyCharts"]==10 and len(prior["raw"])==prior["completeRawMembers"]==350 and prior["completeRawBytes"]==5734400,"literal admitted R90 scope")
    need(old["phase"]=="old" and old["compile"]["exit"]==101 and old["runtime"]["exit"]==0 and old["oldNoCallPairs"]==71 and old["actualTypedDenials"]==0 and len(old["raw"])==264 and prior["prior"]["receipt"]==old_pin and all(prior["raw"].get(n)==v for n,v in old["raw"].items()) and len(set(prior["raw"])-set(old["raw"]))==86,"literal R90 original older receipt")
    need(optics["schema"]=="tria-r91-native-gpu-screen-absorption-actual-v1" and optics["phase"]=="corrected" and optics["adapter"]==ADAPTER and optics["compile"]["exit"]==optics["runtime"]["exit"]==0 and optics["rawCount"]==len(optics["raw"])==272 and optics["rawBytes"]==4403760 and optics["actualTypedDenials"]==28 and optics["oldNoCallPairs"]==0 and optics["prior"]["literalOldRaw"]==201 and optics["prior"]["newActualRaw"]==71 and len(optics["primaryMarkers"])==69,"exact historical R91 actual raw/typed scope")
    r55=optics["retainedR55"]
    need(r55["rawCount"]==len(r55["raw"])==72 and r55["rawBytes"]==3801888 and len(r55["privateMarkers"])==3 and sum(v["bytes"] for v in optics["raw"].values())==4403760 and sum(v["bytes"] for v in r55["raw"].values())==3801888,"exact historical R55 raw/private scope")
    # No cross-feature official module-set equality: the inner official tar is identical.
    need(prior["official"]["tar"]==optics["official"]["tar"]==o["official"]["priorInner"],"exact historical official source tar")
    # Only currently observed process log hashes may naturally differ.
    need(set(prior)==set(actual) and all(actual[k]==v for k,v in prior.items() if k not in ("compile","runtime")),"all actual current R90 result fields/raw maps identical")
    for k in ("compile","runtime"):
        need(set(prior[k])==set(actual[k]) and all(actual[k][n]==v for n,v in prior[k].items() if n!="log"),"current successful actual process receipt")
    need(actual["compile"]["log"]==rec((proof/"r90-compile.log").read_bytes()) and actual["runtime"]["log"]==rec((proof/"r90-runtime.log").read_bytes()),"current actual process logs pinned")
    for n in ("r90-compile","r90-runtime","r90-guard"):
        need((proof/(n+".exit")).read_bytes()==(proof/(n+"-tee.exit")).read_bytes()==b"0\n","current actual successful R90 status "+n)
    observed=[line for line in (proof/"r90-runtime.log").read_text().splitlines() if line.startswith("R90_")]
    need(len(observed)==129 and observed==marks,"all 129 prior actual R90 markers literal including same adapter/device limits/typed")
    root=(proof/"retained-r90").resolve();found={}
    for f in root.rglob("*"):
        if f.is_file() or f.is_symlink():
            need(f.is_file() and not f.is_symlink() and f.resolve()==f,"current regular retained raw")
            found[f.relative_to(root).as_posix()]=rec(f.read_bytes())
    need(found==actual["raw"]==prior["raw"] and len(found)==350 and sum(v["bytes"] for v in found.values())==5734400,"all current R90 actual full raw exact prior")
    print(json.dumps({"schema":"tria-r92-gpu-selective-retained-actual-v1","origin":origin,
        "r90":{"scope":"one current real desired runtime and API compile; frozen previous full strict oracle", "prior":prior_pin,"priorOld":old_pin,"priorMarkerProjection":marks_pin,"current":actual_pin,"currentRawLiteral":350,"actualTyped":71,"markerCount":129,"allRaw":found},
        "r91":{"scope":"historical literal prior original receipt only, never claimed new current runtime", "prior":optics_pin,"primaryRaw":272,"oldLiteral":201,"actualTyped":28,"retainedR55Raw":72,"retainedR55Private":3},
        "actualSoftwareVulkanOnly":True},sort_keys=True,indent=2))
if __name__=="__main__":main()
