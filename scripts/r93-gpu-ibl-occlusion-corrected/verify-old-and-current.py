#!/usr/bin/env python3
"""R93 old actual archival joins and current private/native R92 controls.
No old API rerun, synthesized raw, or historical GPU scope relabeled fresh.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
INNER={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
PRIVATE="ibl_occlusion::tests::r93_ibl_occlusion_private_binding_endpoints_selection"
def need(x,m):
    if not x:raise AssertionError(m)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def read(p,pin=None):
    b=p.read_bytes()
    if pin is not None:need(rec(b)==pin,"literal archived "+p.name)
    return strict(b),rec(b)
def named(p,name):
    s=p.read_text()
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",s)==["1"] and re.findall(r"(?m)^test (.+) \.\.\. ok$",s)==[name] and s.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"exact actual private selector "+name)
def old(owner):
    o,op=read(owner/"r93-old-origin.json")
    need(o["schema"]=="tria-r93-gpu-ibl-occlusion-old-origin-v1" and (o["run"],o["job"],o["artifact"],o["conclusion"],o["crc"],o["manifestRows"])==(52502667841,162428590211,18136946470,"success",843,842),"exact actual genuine R93 native old origin")
    need(o["helper"]=="afc3f194aa4f3c960c468c6716180bd9888e31b7" and o["helperTree"]=="d3f9b018ba1d721499a5c71622fb824c04caaed2" and o["canonical"]=="da298ef4f01571925a1e71f38a782f47030ff03f" and o["canonicalTree"]=="545014c84392f1eb0de5906ec31ccf88ab3a7e4e","exact proof source origin")
    need(o["archive"]=={"bytes":475354,"sha256":"4198dfa5ddea95d218808d49c79afd374ecc4bfca803a47e6f95ba263df7c3be"} and o["independent"]=={"bytes":331408,"sha256":"bc40f5651f63e595484060c99584c997e6e9412e0304eff337eb57a20b49238a"},"actual original independent old audit")
    p,pp=read(owner/"r93-old-primary.json",o["primary"]);r,rp=read(owner/"r93-old-retained.json",o["retained"])
    a,ap=read(owner/"r93-old-r92-current.json",o["r92ActualCurrent"]);s,sp=read(owner/"r93-old-source.json",o["source"])
    need(p["schema"]=="tria-r93-native-gpu-ibl-occlusion-actual-v1" and p["phase"]=="old" and p["prior"] is None and p["adapter"]==ADAPTER and p["official"]["tar"]==INNER,"literal derived old actual primary")
    need(p["compile"]["exit"]==101 and p["runtime"]["exit"]==0 and sorted(e["code"] for e in p["compile"]["errors"])==["E0432","E0599"],"real old API compile red and old runtime success")
    need((p["rawCount"],len(p["raw"]),p["rawBytes"],p["oldGapCharts"],p["healthyCharts"],p["groupedCharts"],p["oldNoCallPairs"],p["actualTypedDenials"],p["markerCount"])==(348,348,72828432,30,12,4,67,0,130),"all genuine old raw and no-call count")
    need(len(p["primaryMarkers"])==130 and p["rawBytes"]==sum(v["bytes"] for v in p["raw"].values()),"complete prior primary digest inventory")
    need(r["schema"]=="tria-r93-gpu-selective-retained-actual-v1" and r["actualSoftwareVulkanOnly"] is True and r["r92"]["current"]==ap and r["r92"]["allRaw"]==a["raw"] and len(a["raw"])==409 and r["r92"]["actualTyped"]==59 and r["r92"]["markerCount"]==114,"actual R93 old same-host R92 retained complete")
    need(r["historical"]["r90Raw"]==350 and r["historical"]["r91Raw"]==272 and r["historical"]["r55Raw"]==72 and r["historical"]["r55Private"]==3,"previous historical distinct scope")
    need(a["phase"]=="corrected" and a["actualTypedDenials"]==59 and len(a["primaryMarkers"])==114 and a["adapter"]==ADAPTER and a["official"]["tar"]==INNER,"prior actual adjacent R92")
    need(s["helper"]==o["helper"] and s["helperTree"]==o["helperTree"] and s["canonical"]==o["canonical"] and s["canonicalTree"]==o["canonicalTree"] and s["paths"]==1023 and s["sourceBytes"]==14017051 and s["allLiteral"] is True and s["trackedClean"] is True,"prior exact old source closure")
    need(o["official"]["priorRun"]==52502667841 and o["official"]["priorProducerJob"]==162428265484 and o["official"]["priorArtifact"]==18137595124 and o["official"]["priorInner"]==INNER and o["official"]["currentSharedArtifact"]=="r93-official-three-188-corrected","old official and one current producer")
    return o,op,p,pp,r,rp,a,ap
def main():
    q=argparse.ArgumentParser();q.add_argument("--owner",type=Path,required=True);q.add_argument("--proof",type=Path);x=q.parse_args()
    o,op,p,pp,r,rp,a,ap=old(x.owner)
    if x.proof is None:
        print(json.dumps({"schema":"tria-r93-gpu-archived-old-origin-v1","origin":op,"primary":pp,"retained":rp,"r92PreviousCurrent":ap,"oldActualRaw":348,"oldNoCall":67,"oldTyped":0,"priorActualRetainedR92":409,"noOldRerun":True},sort_keys=True,indent=2))
        return
    proof=x.proof
    v,vp=read(proof/"primary-receipt.json");n,np=read(proof/"r92-current-receipt.json");ret,retp=read(proof/"retained-receipt.json")
    need(v["phase"]=="corrected" and v["compile"]["exit"]==v["runtime"]["exit"]==0 and v["adapter"]==ADAPTER and v["official"]==p["official"],"actual current API+native and exact official")
    need((v["rawCount"],len(v["raw"]),v["rawBytes"],v["oldGapCharts"],v["healthyCharts"],v["groupedCharts"],v["oldNoCallPairs"],v["actualTypedDenials"],v["markerCount"])==(461,461,74664216,30,12,4,0,67,130),"actual full desired raw / typed and markers")
    need(v["prior"]=={"receipt":pp,"literalOldRaw":348,"newActualRaw":113} and all(v["raw"].get(k)==row for k,row in p["raw"].items()) and len(set(v["raw"])-set(p["raw"]))==113,"all actual old raw literal and new observed selected/typed")
    need(set(a)==set(n) and all(n[k]==vv for k,vv in a.items() if k not in ("compile","runtime")) and a["raw"]==n["raw"]==ret["r92"]["allRaw"]==r["r92"]["allRaw"] and len(n["raw"])==409 and n["actualTypedDenials"]==59 and len(n["primaryMarkers"])==114,"current R92 same software actual raw/marker/typed equals both old R93 and prior R92")
    need(n["compile"]["exit"]==n["runtime"]["exit"]==0 and n["compile"]["log"]==rec((proof/"r92-compile.log").read_bytes()) and n["runtime"]["log"]==rec((proof/"r92-runtime.log").read_bytes()),"actual current adjacent R92 process logs")
    need(ret["actualSoftwareVulkanOnly"] is True and ret["historical"]==r["historical"],"historical prior unchanged")
    for selector in ("private-ibl","r92-private"):
        need((proof/(selector+".exit")).read_bytes()==(proof/(selector+"-tee.exit")).read_bytes()==b"0\n","actual named private status "+selector)
    named(proof/"private-ibl.log",PRIVATE)
    named(proof/"r92-private.log","diffuse_roughness::tests::r92_diffuse_roughness_private_binding_scalar_limits")
    print(json.dumps({"schema":"tria-r93-gpu-corrected-old-adjacent-join-v1","origin":op,"oldPrimary":pp,"oldRetained":rp,"currentPrimary":vp,"currentAdjacentR92":np,"actualRetained":retp,"allOldLiteral":348,"newActualRaw":113,"actualTyped":67,"actualAdjacentR92Raw":409,"actualAdjacentTyped":59,"actualPrivate":[PRIVATE,"diffuse_roughness::tests::r92_diffuse_roughness_private_binding_scalar_limits"],"oldRerun":False,"softwareVulkanOnly":True},sort_keys=True,indent=2))
if __name__=="__main__":main()
