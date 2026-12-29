#!/usr/bin/env python3
"""Actual same-host R93 adjacent replay, exact historical admitted digest join.
Previous original is not rehydrated in this proof. The independent full receipt
and exact historical old compact member are pinned, not fabricated or rerun.
"""
import argparse
import base64
import gzip
import hashlib
import json
import re
from pathlib import Path
ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
def rec(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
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
def decode(p,gzip_pin,raw_pin):
    encoded=p.read_bytes();g=base64.b64decode(encoded,validate=True)
    need(base64.b64encode(g)==encoded and rec(g)==gzip_pin,"exact prior digest transport "+p.name)
    b=gzip.decompress(g);need(rec(b)==raw_pin,"exact historical independently admitted raw receipt "+p.name)
    return strict(b),b
def history(owner):
    o,op=load(owner/"prior-origin.json");r=o["r93"];u=o["official"]
    need(o["schema"]=="tria-r94-native-gpu-retained-origin-v1" and o["acceptedMain"]=="3b525c95b7b272b73f0997abf4ec4d05ad6b2012" and o["acceptedTree"]=="cf855da086c16c0bd4e1155e61cb7d9a460918e1","exact admitted R93 main source")
    need((r["run"],r["job"],r["artifact"],r["conclusion"],r["crc"],r["manifestRows"],r["rawCount"],r["rawBytes"],r["oldLiteral"],r["newRaw"],r["actualTyped"],r["markerCount"])==(52507580669,162445144615,18139735317,"success",971,970,461,74664216,348,113,67,130),"prior actual R93 identity")
    need(r["priorIndependent"]=={"bytes":396699,"sha256":"3f22d9bce80369a9d766afb1314091cbd808872ffb07c81955fee72f6e5e5fbe"} and r["priorIndependentGzip"]=={"bytes":35068,"sha256":"49d794330f8d4f18859b06ff7d552b2ea8f777cb06e802927e408fc58825e86b"} and r["oldPrimary"]=={"bytes":104401,"sha256":"db16cacab70fbd941f0264367c9cbd5df1a7c94e357c22e62452d8c3b0883a4b"},"exact previous immutable independent and old actual member pins")
    h,hb=decode(owner/"r93-prior-independent.gzip64",r["priorIndependentGzip"],r["priorIndependent"])
    old,ob=decode(owner/"r93-old-primary.gzip64",r["oldPrimaryTransportGzip"],r["oldPrimary"])
    need(h["schema"]=="tria-r93-gpu-ibl-occlusion-corrected-independent-actual-v1" and h["provider"]["run"]==r["run"] and h["software"]["adapter"]==ADAPTER,"previous actual independent scope and software adapter")
    hp=h["provider"]["gpu"];need((hp["job"],hp["artifact"],hp["conclusion"],hp["zip"],hp["log"])==(r["job"],r["artifact"],r["conclusion"],r["archive"],r["log"]),"prior exact hosted origin")
    ho=h["provider"]["official"];need((ho["run"],ho["job"],ho["artifact"],ho["zip"],ho["provider"]["log"])==(u["priorRun"],u["priorProducerJob"],u["priorArtifact"],u["priorOuter"],u["priorLog"]) and ho["priorLiteral"] is True and h["official"]["tar"]==u["priorInner"],"prior actual official r188 origin/digest")
    s=h["source"]["sourceReceipt"];need(s["allLiteral"] and s["trackedClean"] and (s["helper"],s["helperTree"],s["normalized"],s["normalizedTree"],s["paths"])==(r["helper"],r["helperTree"],r["normalized"],r["normalizedTree"],1026),"previous actual exact source bound prior to accepted ordinary main")
    arc=h["archive"];need(arc["crcCount"]==len(arc["allMembers"])==971 and arc["manifestCount"]==970 and arc["manifest"]==r["manifest"],"historical original complete CRC and SHA admitted in exact receipt")
    procs=h["actualProcesses"];need(len(procs)==52 and set(procs.values())=={"0"},"all previous actual process and tee statuses zero")
    p=h["correctedPrimary"];ind=p["independent"];raw=ind["raw"];markers=ind["markers"]
    need(p["receipt"]==r["currentPrimary"]==arc["allMembers"]["primary-receipt.json"] and p["oldRawLiteral"]==348 and p["newActualRaw"]==113 and p["api"]["target"]["name"]=="r93_gpu_ibl_occlusion_api","historical current primary exact")
    need(len(raw)==461 and sum(v["bytes"] for v in raw.values())==74664216 and len(markers)==130 and ind["actualTyped"]==67 and ind["oldNoCallPairs"]==0,"historical complete observed raw/markers typed")
    need({n.removeprefix("raw/"):v for n,v in arc["allMembers"].items() if n.startswith("raw/")}==raw,"historical complete raw digest map from actual previous archived original")
    need(old["phase"]=="old" and old["schema"]=="tria-r93-native-gpu-ibl-occlusion-actual-v1" and old["adapter"]==ADAPTER and old["official"]==h["official"] and old["compile"]["exit"]==101 and old["runtime"]["exit"]==0 and old["rawCount"]==len(old["raw"])==348 and old["oldNoCallPairs"]==67 and old["actualTypedDenials"]==0,"previous actual genuine old compact, not rerun")
    need(h["priorR93Original"]["primary"]==r["oldPrimary"]==rec(ob) and all(raw.get(n)==v for n,v in old["raw"].items()) and p["newRaw"]=={"raw/"+n:v for n,v in raw.items() if n not in old["raw"]} and len(p["newRaw"])==113,"prior old actual literal subset and exactly113 new observed")
    join=h["actualCurrentJoin"];j=join["content"];need(join["receipt"]==r["currentJoin"]==arc["allMembers"]["current-join-receipt.json"] and j["currentPrimary"]==r["currentPrimary"] and j["oldPrimary"]==r["oldPrimary"] and j["actualTyped"]==67 and j["allOldLiteral"]==348 and j["newActualRaw"]==113 and j["actualAdjacentR92Raw"]==409 and j["actualAdjacentTyped"]==59 and j["softwareVulkanOnly"] is True and j["oldRerun"] is False,"prior actual old/adjacent hard join")
    need(j["actualPrivate"]==[r["privateTest"],r["retainedR92"]["private"]],"exact prior actual private selectors")
    private_rows=h["retained"]["actualNewPrivate"]
    need([x for x in private_rows if x.startswith("test ")and x.endswith(" ... ok")]==["test "+r["privateTest"]+" ... ok"] and "running 1 test" in private_rows,"previous actual private Naga selection")
    ret=h["retained"];need(ret["receipt"]==r["retained"]==arc["allMembers"]["retained-receipt.json"] and len(ret["raw"])==409 and sum(v["bytes"]for v in ret["raw"].values())==7077888 and ret["actualTyped"]==59 and len(ret["markers"])==114 and ret["literalPriorOriginals"]==2,"historical admitted adjacent R92 actual complete")
    need({n.removeprefix("retained-r92/"):v for n,v in arc["allMembers"].items() if n.startswith("retained-r92/")}==ret["raw"] and all(ret["historical"][k]==v for k,v in r["historical"].items()),"historical only R92/R90/R91/R55 records retained")
    return o,op,h,hb,old,ob
def main():
    p=argparse.ArgumentParser();p.add_argument("--owner",type=Path,required=True);p.add_argument("--proof",type=Path,required=True);p.add_argument("--prepare",action="store_true")
    a=p.parse_args();owner=a.owner;proof=a.proof
    o,op,h,hb,old,ob=history(owner);r=o["r93"]
    if a.prepare:
        path=proof/"r93-old-primary.json";path.write_bytes(ob)
        need(rec(path.read_bytes())==r["oldPrimary"],"decoded exact historical old compact")
        print(json.dumps({"schema":"tria-r94-historical-r93-digest-join-v1","historicalArchive":r["archive"],"priorIndependent":rec(hb),"oldPrimary":rec(ob),"previousOriginalRereadHere":False,"priorActualRaw":461,"priorTyped":67,"priorMarkers":130,"previousOldRerun":False},sort_keys=True,indent=2))
        return
    need((proof/"r93-old-primary.json").read_bytes()==ob,"literal decoded old actual compact")
    actual,ap=load(proof/"r93-current-receipt.json")
    primary,pp=load(proof/"primary-receipt.json")
    ind=h["correctedPrimary"]["independent"]
    need(actual["schema"]=="tria-r93-native-gpu-ibl-occlusion-actual-v1" and actual["phase"]=="corrected" and actual["adapter"]==primary["adapter"]==ADAPTER and actual["official"]==h["official"] and primary["official"]["tar"]==actual["official"]["tar"],"current same-host software adapter and actual shared official tar")
    need(actual["compile"]["exit"]==actual["runtime"]["exit"]==0 and actual["rawCount"]==len(actual["raw"])==461 and actual["rawBytes"]==74664216 and actual["actualTypedDenials"]==67 and actual["oldNoCallPairs"]==0 and actual["markerCount"]==130 and actual["prior"]=={"receipt":rec(ob),"literalOldRaw":348,"newActualRaw":113},"actual current R93 frozen corrected guard")
    need(actual["raw"]==ind["raw"] and all(actual["raw"].get(n)==v for n,v in old["raw"].items()),"all461 current exact complete historical raw digest joins with actual old subset")
    need(actual["compile"]["log"]==rec((proof/"r93-compile.log").read_bytes()) and actual["runtime"]["log"]==rec((proof/"r93-runtime.log").read_bytes()),"complete current actual process logs")
    guard,gr=load(proof/"r93-guard.log");need(guard=={"phase":"corrected","raw":461,"bytes":74664216,"typed":67,"noCall":0,"markers":130,"receipt":ap},"current frozen guard exact result")
    for n in ("r93-compile","r93-runtime","r93-private","r93-guard","archived-prior","primary-guard"):
        need((proof/(n+".exit")).read_bytes()==(proof/(n+"-tee.exit")).read_bytes()==b"0\n","actual current process + tee "+n)
    observed=[l for l in (proof/"r93-runtime.log").read_text().splitlines() if l.startswith("R93_")]
    need(observed==ind["markers"] and len(observed)==130,"exact130 current prior actual chronology")
    root=(proof/"retained-r93").resolve();found={}
    for f in root.rglob("*"):
        if f.is_file() or f.is_symlink():
            need(f.is_file() and not f.is_symlink() and f.resolve()==f,"current regular retained raw")
            found[f.relative_to(root).as_posix()]=rec(f.read_bytes())
    need(found==actual["raw"]==ind["raw"] and len(found)==461 and sum(v["bytes"]for v in found.values())==74664216,"all current actual primary R93 raw digest-joined to independent historical actual")
    private=(proof/"r93-private.log").read_text()
    need(re.findall(r"(?m)^test (.+) \.\.\. ok$",private)==[r["privateTest"]] and re.findall(r"(?m)^running (\d+) test$",private)==["1"] and len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; [0-9]+ filtered out; finished in [0-9.]+s$",private))==1,"one exact genuinely current private test")
    out={"schema":"tria-r94-gpu-selective-retained-actual-v1","origin":op,"r93":{"historicalOriginal":r["archive"],"priorIndependent":rec(hb),"priorCurrentPrimary":r["currentPrimary"],"priorOldPrimary":rec(ob),"current":ap,"currentRawDigestJoin":461,"currentRawBytes":74664216,"allRaw":found,"actualTyped":67,"markerCount":130,"privateNamed":r["privateTest"],"previousOriginalRereadHere":False,"scope":"current actual same-host R93 whole raw digest-joined against prior independently admitted original; not direct previous raw archive reread"},"historical":{"r92Raw":409,"r92Typed":59,"r92Markers":114,"r90Raw":350,"r91Raw":272,"r55Raw":72,"r55Private":3,"scope":"previous admitted historical actual only; no fresh runtime"},"actualSoftwareVulkanOnly":True}
    print(json.dumps(out,sort_keys=True,indent=2))
if __name__=="__main__":main()
