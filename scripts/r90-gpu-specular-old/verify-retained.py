#!/usr/bin/env python3
"""Independent exact current retained R89 raw/hash/marker join to admitted original."""
from pathlib import Path
import hashlib
import json
import re
import sys

def need(v,m):
    if not v:raise AssertionError(m)
def rec(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def pair(rows):
        d={}
        for k,v in rows:
            need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=pair,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))

def main():
    need(len(sys.argv)==2,"proof dir argument")
    root=Path(sys.argv[1]).resolve();here=Path(__file__).resolve().parent
    origin=strict((here/"prior-r89-origin.json").read_bytes())
    need(origin["schema"]=="tria-r90-retained-r89-admitted-actual-origin-v1" and (origin["run"],origin["job"],origin["artifact"],origin["conclusion"])==(52410332349,162120659998,18098187568,"success")
         and origin["helper"]=="903cb3d8632b032103a713687e43dacdd8941578" and origin["helperTree"]=="2d936c9924f8fb22f6cb8522942e2b5770235490"
         and origin["normalized"]=="9daa6348d09721a5ddeb38f68c4fcae11f565c62" and origin["normalizedTree"]=="5c453b746fa07a1f0628af83652980dfc6c01550"
         and origin["original"]=={"bytes":451950,"members":754,"manifestMembers":753,"sha256":"52d039cab7c728ae383135104b6ec8a0011a3a6fd67b74cbf126680da9952ef3"}
         and origin["independentReceipt"]=={"bytes":241632,"sha256":"aa9345443cfaff5da3929f99fbbdabfea99b2e21a7d36961b7c3b3b44a26f11d"},"exact independently admitted R89 origin")
    prior=(here/"prior-r89-current-primary.json").read_bytes()
    old=(here/"prior-r89-old-primary.json").read_bytes()
    marks=(here/"prior-r89-runtime-markers.txt").read_bytes()
    need(rec(prior)==origin["primaryReceipt"]=={"bytes":46378,"sha256":"1a7d326cbb4eaef3afa73e06f66076b93facaaa383a804caf2c3eb755c355539"}
        and rec(old)==origin["priorOldReceipt"]=={"bytes":38498,"sha256":"3af6e7ec221c0a6a4efa09e34827c0f6234f3c73a49f3e803a7155f5be8bc52f"}
        and {**rec(marks),"count":len(marks.splitlines())}==origin["runtimeMarkers"]=={"bytes":10314,"count":98,"sha256":"12147540161096556e8c37deeb75f122ed5e840d0b795b06da0bdd6104043ea4"},"exact prior raw receipts and actual ordered markers")
    p=strict(prior);b=strict(old);current=strict((root/"retained-r89-guard.log").read_bytes());r90=strict((root/"primary-guard.log").read_bytes())
    need(p["schema"]==current["schema"]=="tria-r89-clearcoat-factors-actual-v1" and p["phase"]==current["phase"]=="corrected"
         and p["compile"]["exit"]==p["runtime"]["exit"]==current["compile"]["exit"]==current["runtime"]["exit"]==0
         and p["completeRawMembers"]==current["completeRawMembers"]==270 and p["completeRawBytes"]==current["completeRawBytes"]==4423680
         and p["typedActualDenials"]==current["typedActualDenials"]==57 and p["noCallDenialPairs"]==current["noCallDenialPairs"]==0
         and p["prior"]==current["prior"]=={"receipt":rec(old),"literalOldRaw":204,"newActualRaw":66}
         and p["summary"]==current["summary"] and p["official"]==current["official"] and p["adapter"]==current["adapter"]==r90["adapter"]
         and p["official"]["tar"]==r90["official"]["tar"] and p["official"]["modules"]==r90["official"]["modules"],
         "same actual adapter, scalar controls, official exact source, corrected R89 scope")
    need(b["phase"]=="old" and b["compile"]["exit"]==101 and b["runtime"]["exit"]==0 and b["typedActualDenials"]==0 and len(b["raw"])==204
         and len(p["raw"])==len(current["raw"])==270 and current["raw"]==p["raw"] and all(p["raw"].get(n)==v for n,v in b["raw"].items()),
         "exact R89 historical old 204 and actual current 270 complete raw")
    raw=root/"retained-r89";seen={}
    for n,v in sorted(p["raw"].items()):
        f=raw/n
        need(f.is_file() and not f.is_symlink() and f.resolve()==f and rec(f.read_bytes())==v,"complete current actual raw matches exact previously admitted source "+n)
        seen[n]=v
    need(set(seen)=={f.relative_to(raw).as_posix()for f in raw.rglob("*")if f.is_file()},"complete retained R89 raw universe")
    for name in ("retained-r89-compile","retained-r89-runtime","retained-r89-guard"):
        need((root/(name+".exit")).read_bytes()==(root/(name+"-tee.exit")).read_bytes()==b"0\n","genuine retained process/tee "+name)
    run=(root/"retained-r89-runtime.log").read_bytes()
    match=[l for l in run.decode().splitlines()if l.startswith("R89_")]
    need(("\n".join(match)+"\n").encode()==marks and len(match)==98,"exact same current actual R89 chronology")
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",run.decode())==["1"]and re.findall(r"(?m)^test (.+) \.\.\. ok$",run.decode())==["r89_gpu_clearcoat_factors_desired"],"retained actual named private selection")
    need(run.decode().count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"retained actual healthy")
    need(current["runtime"]["log"]==rec(run) and current["compile"]["log"]==rec((root/"retained-r89-compile.log").read_bytes()),"actual retained receipt logs")
    print(json.dumps({"schema":"tria-r90-retained-r89-actual-v1","origin":origin,"actualRaw":seen,"actualLiteral":len(seen),"actualBytes":sum(v["bytes"]for v in seen.values()),
       "currentRuntime":rec(run),"currentGuard":rec((root/"retained-r89-guard.log").read_bytes()),"actualAdapter":current["adapter"],"actualTyped":current["typedActualDenials"],"actualRuntimeMarkers":{**rec(marks),"count":len(match)},
       "scope":"Direct current R89 complete raw joined to immediately admitted original; software CPU Vulkan only. No physical speed or aggregate VRAM claim."},sort_keys=True,indent=2))

if __name__=="__main__":main()
