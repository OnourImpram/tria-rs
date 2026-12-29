#!/usr/bin/env python3
"""Exact archived R94 V1 actual, V2 source carryforward and fresh corrected/adjacent joins."""
import argparse
import base64
import gzip
import hashlib
import json
import re
from pathlib import Path

ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
INNER={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
V1="d3a90af81661d5ac10ca9b97020cd17813b21905"
V1_TREE="2d1863b594547b0ccc7e087f597107ce52704a9c"
V1_HELPER="2ed0851f086b6244fce3dbefab9ddbe9a65bbe33"
V1_HELPER_TREE="ad44865967da05d7140455ae8ad9968d3deb127c"
V2="47822bead80a53b0fcc87c689fd6da8e2aef0507"
V2_TREE="007f6346ba5d4c6b2ab2ddf7257ea3159bd61ff2"
PRIVATE=[
    ("private-shader","sheen_maps::tests::r94_sheen_shader_private_binding_scope"),
    ("private-admission","sheen_maps::tests::r94_sheen_admission_limits_and_uv"),
    ("r93-private","ibl_occlusion::tests::r93_ibl_occlusion_private_binding_endpoints_selection"),
]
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
    if pin is not None:need(rec(b)==pin,"immutable prior archived member "+p.name)
    return strict(b),rec(b)
def named(p,name):
    s=p.read_text()
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",s)==["1"] and re.findall(r"(?m)^test (.+) \.\.\. ok$",s)==[name] and len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; [0-9]+ filtered out; finished in [0-9.]+s$",s))==1,"exact actual private selector "+name)
def decoded(p,gp,rp):
    s=p.read_bytes();g=base64.b64decode(s,validate=True)
    need(base64.b64encode(g)==s and rec(g)==gp,"exact independently admitted gzip transport")
    b=gzip.decompress(g);need(rec(b)==rp,"exact independently admitted full old receipt")
    return strict(b)
def old(owner):
    o,op=read(owner/"r94-old-origin.json")
    need(o["schema"]=="tria-r94-gpu-sheen-maps-old-origin-v1" and (o["run"],o["job"],o["artifact"],o["conclusion"],o["crc"],o["manifestRows"])==(52535583091,162540266883,18149129277,"success",903,902),"genuine actual R94 V1 old origin")
    need((o["helper"],o["helperTree"],o["canonical"],o["canonicalTree"],o["effectiveCanonical"],o["effectiveCanonicalTree"])==(V1_HELPER,V1_HELPER_TREE,V1,V1_TREE,V2,V2_TREE),"actual V1 and effective V2 carryforward distinct")
    need(o["archive"]=={"bytes":604128,"sha256":"357a64599dee754abb86f7e6bf50fb9f4eedc7cfeda79629e97f5c601cb93510"} and o["independent"]=={"bytes":425523,"sha256":"4a6b5d18062c1f33af6f64f770f492027a109e64bb960fc515b4c895fcf918b3"},"exact old original and independently replayed actual receipt")
    h=decoded(owner/"r94-old-independent.gzip64",o["independentGzip"],o["independent"])
    need(h["schema"]=="tria-r94-gpu-sheen-maps-old-independent-actual-v1" and h["provider"]["run"]==o["run"] and h["software"]["adapter"]==ADAPTER,"actual independently admitted software GPU origin")
    hp=h["provider"]["gpu"];need((hp["job"],hp["artifact"],hp["conclusion"],hp["zip"],hp["log"],hp["actualCheckout"])==(o["job"],o["artifact"],o["conclusion"],o["archive"],o["log"],V1_HELPER),"literal actual hosted provenance")
    arc=h["archive"];need(arc["crcCount"]==len(arc["allMembers"])==903 and arc["manifestCount"]==902 and arc["manifest"]==o["manifest"],"actual previous complete archive inventory")
    procs=h["actualProcesses"];need(len(procs)==48 and procs["compile.exit"]=="101" and all(v=="0" for n,v in procs.items() if n!="compile.exit"),"prior actual old red and all other process/tee zero")
    p,pp=read(owner/"r94-old-primary.json",o["primary"])
    a,ap=read(owner/"r94-old-r93-current.json",o["r93ActualCurrent"])
    r,rp=read(owner/"r94-old-retained.json",o["retained"])
    s,sp=read(owner/"r94-old-source.json",o["source"])
    for n,d in (("primary-receipt.json",pp),("r93-current-receipt.json",ap),("retained-receipt.json",rp),("source-before.json",sp),("source-after.json",sp)):
        need(arc["allMembers"][n]==d,"exact archived actual member "+n)
    need(p["schema"]=="tria-r94-native-gpu-sheen-maps-actual-v1" and p["phase"]=="old" and p["prior"] is None and p["adapter"]==ADAPTER and p["official"]["tar"]==INNER,"genuine prior primary")
    need(p["compile"]["exit"]==101 and p["runtime"]["exit"]==0 and sorted(e["code"] for e in p["compile"]["errors"])==["E0432","E0599"],"genuine old absent API and healthy runtime")
    need((p["completeRawMembers"],len(p["raw"]),p["completeRawBytes"],p["oldGapCharts"],p["healthyCharts"],p["oldNoCallPairs"],p["actualTypedDenials"],len(p["orderedMarkers"]))==(354,354,72926736,38,10,91,0,159),"complete old raw/no-call chronology")
    ind=h["oldPrimary"]["independent"]
    need(h["oldPrimary"]["receipt"]==pp and h["oldPrimary"]["frozenPureReplayLiteral"] is True and ind["raw"]==p["raw"] and ind["markers"]==p["orderedMarkers"] and ind["oldNoCallPairs"]==91 and ind["actualTyped"]==0,"literal independent old proof and immutable formal guard")
    need({n.removeprefix("raw/"):v for n,v in arc["allMembers"].items() if n.startswith("raw/")}==p["raw"] and sum(v["bytes"] for v in p["raw"].values())==72926736,"all old actual raw archived exact digest map")
    need(a["schema"]=="tria-r93-native-gpu-ibl-occlusion-actual-v1" and a["phase"]=="corrected" and a["compile"]["exit"]==a["runtime"]["exit"]==0 and a["adapter"]==ADAPTER and a["official"]["tar"]==INNER,"exact adjacent R93 old-run actual")
    need((a["rawCount"],len(a["raw"]),a["rawBytes"],a["actualTypedDenials"],a["oldNoCallPairs"],a["markerCount"])==(461,461,74664216,67,0,130),"all prior adjacent actual data")
    rr=h["retainedR93"];need(rr["receipt"]==ap and rr["retainedJoinReceipt"]==rp and rr["actualSameHostRaw"]==a["raw"] and rr["orderedMarkers"]==a["primaryMarkers"] and rr["actualTyped"]==67 and rr["frozenPureReplayLiteral"] is True,"exact prior independent adjacent raw and guard")
    need(r["schema"]=="tria-r94-gpu-selective-retained-actual-v1" and r["actualSoftwareVulkanOnly"] is True and r["r93"]["current"]==ap and r["r93"]["allRaw"]==a["raw"] and r["r93"]["currentRawDigestJoin"]==461 and r["r93"]["actualTyped"]==67 and r["r93"]["markerCount"]==130,"exact prior same host retained guard joined")
    hist=r["historical"];need((hist["r92Raw"],hist["r92Typed"],hist["r92Markers"],hist["r90Raw"],hist["r91Raw"],hist["r55Raw"],hist["r55Private"])==(409,59,114,350,272,72,3),"historical scope retained separately")
    need(s==h["source"]["sourceReceipt"] and (s["helper"],s["helperTree"],s["canonical"],s["canonicalTree"],s["paths"],s["sourceBytes"])==(V1_HELPER,V1_HELPER_TREE,V1,V1_TREE,1043,14252437) and s["allLiteral"] is True and s["trackedClean"] is True,"exact archived V1 source provenance")
    c,cp=read(owner/"r94-old-v1-v2-carryforward.json",{"bytes":9409,"sha256":"228c627c5f8f3c6f17ee87051a4d346632bc67fb80bb039ec7b36dbbf4c81c6b"})
    need(cp==o["carryforward"] and c["oldActualIndependentReceipt"]==o["independent"] and c["oldActualOriginals"]["oldActualCheckout"]==V1_HELPER and c["oldActualOriginals"]["gpuZip"]==o["archive"],"independently proved V1 actual exact carryforward")
    need(c["identity"][V2]["tree"]==V2_TREE and c["identity"][V2]["parents"]==[V1] and c["gpuCompleteCrateScope"]["rows"]==215 and c["gpuCompleteCrateScope"]["allLiteral"] is True and len(c["gpuFrozenFive"])==5 and c["broadClosure"]["sameRows"]==1041 and set(c["broadClosure"]["changedOnlyTwoTestOrVerifierRows"])=={"crates/tria-wasm/src/textures/r94_texture_material_uses_tests.rs","scripts/r94-studio-selected-branch-glb/verify-selected-branch.py"} and c["v2Root"]["noGpuRerun"] is True,"no product or GPU fixture delta, no V2 hosted GPU rerun")
    u=o["official"];hu=h["provider"]["official"];need((hu["run"],hu["job"],hu["artifact"],hu["zip"],hu["log"],hu["conclusion"])==(u["priorRun"],u["priorProducerJob"],u["priorArtifact"],u["priorOuter"],u["priorLog"],u["priorConclusion"])==(52535583091,162539901274,18150591956,{"bytes":4489862,"sha256":"e2dc55eb98099ae8a442ed21383065e8a232803d88272d6b11a0a2d042bbcc77"},{"bytes":104966,"sha256":"543cab57552947aae22916d6e403fde73bcdcad3daf278a567ca5c30affb03a3"},"success") and u["priorInner"]==INNER and h["official"]["tar"]==INNER and u["currentSharedArtifact"]=="r94-official-three-188-corrected" and u["currentSharedProducer"]=="r188-shared-source","exact old actual single official source pin and current consume")
    return o,op,p,pp,a,ap,r,rp,cp
def transformed_markers(old):
    result=[]
    for l in old:
        if l.startswith("R94_CHART ") and " name=group-physical " in l:
            mode=l.split(" mode=",1)[1].split(" ",1)[0]
            result.append(f"R94_GROUP mode={mode} ordinary_draws=1 mapped_draws=4 visible=4 triangles=8 unique_source_uploads=2 repeated_uploads=0 reversed_exact=true")
        if l.startswith("R94_DENIAL "):
            expected=re.search(r" expected=([^ ]+) ",l)
            need(expected is not None and l.count(" observed=not-called ")==1,"prior exact no-call marker")
            l=l.replace(" observed=not-called "," observed="+expected.group(1)+" ")
        elif l.startswith("R94_SHARED_CAP "):
            l=l.replace("upload_observed=not-called repeated_uploads=not-called","upload_observed=1 repeated_uploads=0")
        elif l.startswith("R94_LIFECYCLE "):
            l=l.replace("desired=false","desired=true").replace("uploads=not-called","uploads=2,2,0,0,2")
        elif l.startswith("R94_TERMINAL "):
            l=l.replace("desired=false","desired=true")
        else:
            l=l.replace("actual_mapped=false","actual_mapped=true").replace("actual_empty=false","actual_empty=true")
        result.append(l)
    need(len(result)==161 and sum(l.startswith("R94_GROUP ") for l in result)==2,"159 actual old marker projection + two genuinely new group marks")
    return result
def main():
    q=argparse.ArgumentParser();q.add_argument("--owner",type=Path,required=True);q.add_argument("--proof",type=Path);x=q.parse_args()
    o,op,p,pp,a,ap,r,rp,cp=old(x.owner)
    markers=transformed_markers(p["orderedMarkers"])
    if x.proof is None:
        print(json.dumps({"schema":"tria-r94-gpu-archived-v1-old-v2-carryforward-v1","origin":op,"primary":pp,"retained":rp,"r93PreviousCurrent":ap,"carryforward":cp,"oldActualRaw":354,"oldNoCall":91,"oldTyped":0,"priorActualRetainedR93":461,"oldNoRuntimeRerun":True,"requiredDesiredMarkerCount":len(markers)},sort_keys=True,indent=2))
        return
    proof=x.proof
    v,vp=read(proof/"primary-receipt.json");n,np=read(proof/"r93-current-receipt.json");ret,retp=read(proof/"retained-receipt.json")
    need(v["schema"]==p["schema"] and v["phase"]=="corrected" and v["compile"]["exit"]==v["runtime"]["exit"]==0 and v["compile"]["errors"]==[] and v["adapter"]==p["adapter"]==n["adapter"]==ADAPTER and v["official"]==p["official"] and v["official"]["tar"]==n["official"]["tar"]==INNER,"genuinely new corrected compile/runtime and same software adapter")
    need((v["completeRawMembers"],len(v["raw"]),v["completeRawBytes"],v["oldGapCharts"],v["healthyCharts"],v["oldNoCallPairs"],v["actualTypedDenials"],len(v["orderedMarkers"]))==(472,472,74844440,38,10,0,91,161),"exact desired full raw, genuine typed denials")
    need(v["prior"]=={"receipt":pp,"literalOldRaw":354,"newActualRaw":118} and v["summary"]==p["summary"] and v["deviceLimits"]==p["deviceLimits"] and all(v["raw"].get(k)==d for k,d in p["raw"].items()) and len(set(v["raw"])-set(p["raw"]))==118,"all old actual354 exact and118 new observed")
    need(v["orderedMarkers"]==markers and [l for l in (proof/"runtime.log").read_text().splitlines() if l.startswith("R94_")]==markers,"actual exact desired chronology reconciled old")
    need((proof/"primary-guard.log").read_bytes()==(proof/"primary-receipt.json").read_bytes() and v["compile"]["log"]==rec((proof/"compile.log").read_bytes()) and v["runtime"]["log"]==rec((proof/"runtime.log").read_bytes()),"actual frozen guard and complete current process logs")
    rawroot=(proof/"raw").resolve();found={}
    for f in rawroot.rglob("*"):
        if f.is_file() or f.is_symlink():
            need(f.is_file() and not f.is_symlink() and f.resolve()==f,"regular current raw")
            found[f.relative_to(rawroot).as_posix()]=rec(f.read_bytes())
    need(found==v["raw"] and len(found)==472 and sum(d["bytes"] for d in found.values())==74844440,"actual complete whole raw directory")
    need(set(n)==set(a) and all(n[k]==d for k,d in a.items() if k not in ("compile","runtime")),"entire adjacent prior R93 actual current lanes equal except natural process log digests")
    for k in ("compile","runtime"):
        need(set(n[k])==set(a[k]) and all(n[k][j]==d for j,d in a[k].items() if j!="log") and n[k]["log"]==rec((proof/("r93-"+k+".log")).read_bytes()),"actual complete adjacent process and prior results")
    need(ret["r93"]["current"]==np and ret["r93"]["allRaw"]==a["raw"]==n["raw"] and ret["r93"]["currentRawDigestJoin"]==461 and ret["r93"]["actualTyped"]==67 and ret["r93"]["markerCount"]==130 and ret["historical"]==r["historical"] and ret["actualSoftwareVulkanOnly"] is True,"actual exact retained R93 current full and inherited history separate")
    for name in ("archived-old","archived-prior","compile","runtime","r93-compile","r93-runtime","primary-guard","r93-guard","retained-guard",*[n for n,_ in PRIVATE]):
        need((proof/(name+".exit")).read_bytes()==(proof/(name+"-tee.exit")).read_bytes()==b"0\n","actual mandatory process/tee "+name)
    for name,test in PRIVATE:named(proof/(name+".log"),test)
    out={"schema":"tria-r94-gpu-corrected-old-adjacent-join-v1","origin":op,"oldPrimary":pp,"currentPrimary":vp,"retained":retp,"priorSameHostCurrent":ap,"actualSameHostCurrent":np,"carryforward":cp,"allOldLiteral":354,"newActualRaw":118,"actualTyped":91,"actualMarkerCount":161,"actualAdjacentR93Raw":461,"actualAdjacentTyped":67,"actualPrivate":[v for _,v in PRIVATE],"softwareVulkanOnly":True,"oldRerun":False,"oldActualV1":True,"v2CarryforwardOnly":True}
    print(json.dumps(out,sort_keys=True,indent=2))
if __name__=="__main__":main()
