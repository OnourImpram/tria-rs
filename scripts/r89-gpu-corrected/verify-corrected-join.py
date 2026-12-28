#!/usr/bin/env python3
"""Join corrected actual complete raw to immutable admitted actual old proof."""
from pathlib import Path
import hashlib
import json
import re
import sys

def need(v,m):
    if not v:
        raise AssertionError(m)

def rec(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}

def strict(data):
    def obj(rows):
        d={}
        for k,v in rows:
            need(k not in d,"duplicate JSON key "+k)
            d[k]=v
        return d
    return json.loads(data,object_pairs_hook=obj,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))

def main():
    root=Path(sys.argv[1]).resolve()
    here=Path(__file__).resolve().parent
    origin=strict((here/"prior-r89-old-origin.json").read_bytes())
    need(origin["run"]==52404577821 and origin["job"]==162101523549 and origin["artifact"]==18094703122
         and origin["original"]=={"bytes":420184,"sha256":"8ddfb7bb7731515d59667f046351eabc8cbd35988ae58534ca51e144e24be83a","members":675,"manifestMembers":674}
         and origin["actualCompileExit"]==101 and origin["actualRuntimeExit"]==0
         and origin["oldTypedMappedDenials"]==0 and origin["oldNoCallPairs"]==57,
         "exact admitted old genuine evidence origin")
    pb=(here/"prior-r89-old-primary.json").read_bytes()
    rb=(here/"prior-r89-old-retained.json").read_bytes()
    need(rec(pb)==origin["primaryReceipt"]=={"bytes":38498,"sha256":"3af6e7ec221c0a6a4efa09e34827c0f6234f3c73a49f3e803a7155f5be8bc52f"}
         and rec(rb)==origin["retainedReceipt"]=={"bytes":67423,"sha256":"d764c2f2f73f2be98529944bc00004753d089826d191fd435ce643c37e38ca44"},
         "exact previous actual old primary and retained receipts")
    p0=strict(pb);r0=strict(rb)
    p=strict((root/"primary-guard.log").read_bytes())
    r=strict((root/"retained-guard.log").read_bytes())
    need(p0["phase"]=="old" and p0["compile"]["exit"]==101 and p0["runtime"]["exit"]==0 and
         p0["completeRawMembers"]==204 and p0["completeRawBytes"]==3342336 and p0["typedActualDenials"]==0
         and p0["noCallDenialPairs"]==57 and p0["intendedOldChartGaps"]==22 and p0["healthyWholeCharts"]==6,
         "genuine admitted old API absent, actual ordinary and no-call")
    need(p["phase"]=="corrected" and p["compile"]["exit"]==p["runtime"]["exit"]==0 and
         p["completeRawMembers"]==270 and p["completeRawBytes"]==4423680 and p["typedActualDenials"]==57
         and p["noCallDenialPairs"]==0 and p["intendedOldChartGaps"]==22 and p["healthyWholeCharts"]==6,
         "actual corrected complete mapped color and typed denial scope")
    need(p["prior"]=={"receipt":rec(pb),"literalOldRaw":204,"newActualRaw":66}
         and p["adapter"]==p0["adapter"] and p["official"]==p0["official"]
         and p["summary"]==p0["summary"] and len(p["raw"])==270 and len(p0["raw"])==204
         and all(p["raw"].get(k)==v for k,v in p0["raw"].items()) and len(set(p["raw"])-set(p0["raw"]))==66,
         "literal old 204 full raw, actual new 66, same scalar references, official and adapter")
    need(r["r88"]["actualRaw"]==r0["r88"]["actualRaw"] and len(r["r88"]["actualRaw"])==155
         and r["r88"]["origin"]==r0["r88"]["origin"] and r["r88"]["literalHistorical"]==155,
         "all immediate R88 actual raw remain exact to earlier admitted R88 and R89 old")
    need(r["r77"]["actualRaw"]==r0["r77"]["actualRaw"] and len(r["r77"]["actualRaw"])==234
         and r["r77"]["actualAdapter"]==r0["r77"]["actualAdapter"]==p["adapter"]
         and r["r77"]["typedDenials"]==r0["r77"]["typedDenials"]==35 and
         r["r77"]["historicalByteParity"].startswith("NOT_CLAIMED") and r0["r77"]["historicalByteParity"].startswith("NOT_CLAIMED"),
         "all actual current retained R77 controls literal to R89 old; no earlier R77-release raw claim")
    need(set(r["privateNamedTests"])==set(r0["privateNamedTests"]) and len(r["privateNamedTests"])==3,
         "retained exact three private Naga/contiguous-run selections")
    current_private={}
    for stem,name in (
        ("retained-r89-shader","clearcoat_factors::tests::r89_clearcoat_shader_private_binding_scope"),
        ("retained-r89-bounds","clearcoat_factors::tests::r89_clearcoat_admission_bounds"),
    ):
        need((root/(stem+".exit")).read_bytes()==(root/(stem+"-tee.exit")).read_bytes()==b"0\n","new private named actual exit")
        data=(root/(stem+".log")).read_bytes();s=data.decode()
        need(re.findall(r"(?m)^running (\d+) tests?\s*$",s)==["1"] and
             re.findall(r"(?m)^test (.+) \.\.\. ok$",s)==[name] and
             s.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,
             "new exact named actual private control "+name)
        current_private[name]=rec(data)
    print(json.dumps({"schema":"tria-r89-gpu-corrected-cross-run-actual-v1",
        "priorOld":origin,"oldPrimaryReceipt":rec(pb),"oldRetainedReceipt":rec(rb),
        "currentPrimaryReceipt":rec((root/"primary-guard.log").read_bytes()),"currentRetainedReceipt":rec((root/"retained-guard.log").read_bytes()),
        "oldPrimaryLiteral":204,"newActualPrimary":66,"actualPrimaryTotal":270,"typedMappedDenials":57,
        "r88LiteralHistorical":155,"r77LiteralR89Old":234,"r77ActualTypedDenials":35,
        "retainedPrivateNamed":3,"newPrivateNamed":current_private,
        "scope":"Exact current native software Vulkan actual; same-adapter independent scalar-baked reference. Old no-call preserved, no physical GPU/VRAM/BRDF parity claim."},sort_keys=True,indent=2))

if __name__=="__main__":
    main()
