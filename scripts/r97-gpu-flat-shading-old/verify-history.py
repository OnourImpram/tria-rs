#!/usr/bin/env python3
"""Offline exact prior R96 failed-original + admitted archive-only carry for scoped R97 retention."""
import argparse,base64,gzip,hashlib,json,re
from pathlib import Path
BASE=Path(__file__).resolve().parent
RAW_PINS={
  "r96-original-failure-independent.gzip64": {
    "bytes": 220352,
    "sha256": "46e9ade0a03a74cb701fb18ef3db2dddf3e95b1622b31e908182f61b5c0c6ae9"
  },
  "r96-supplement-local-independent.gzip64": {
    "bytes": 626330,
    "sha256": "70c96a1fca7e8d9a9f626d81d29d9e724782d2d4877f05a4c0fbec257f5cb56b"
  },
  "r96-final-ordinary-carry.gzip64": {
    "bytes": 172735,
    "sha256": "f793a09add7483bb49e45db44c846ca697a7d417ad7378d5947da811f4b3ab45"
  },
  "r96-old-v4-primary.gzip64": {
    "bytes": 137830,
    "sha256": "86c8d9764c5e4d8bc6374e39449d11e9f4452f48b42498ba929b46d4e161ece7"
  }
}
def need(v,m):
    if not v:raise AssertionError(m)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in()).throw(ValueError("nonfinite JSON")))
def load(name,origin):
    e=(BASE/name).read_bytes();z=base64.b64decode(e,validate=True);b=gzip.decompress(z)
    need({"encoded":rec(e),"gzip":rec(z),"raw":rec(b)}==origin["transports"][name]and rec(b)==RAW_PINS[name],"literal prior receipt "+name)
    return strict(b)
def project(old):
    def once(k):
        a=[l for l in old["orderedMarkers"]if l.startswith(k)];need(len(a)==1,"literal historical marker "+k)
        return a[0]
    marks=[]
    for mode in ("full1","full4"):
        for tag in ("ADAPTER","LIMITS","CALIBRATION"):marks.append(once(f"R96_{tag} mode={mode} "))
        for name in ("smooth-quarter","smooth-endpoints","exp2-depths","zero-density"):
            marks.append(once(f"R96_CHART mode={mode} name={name} ").replace("actual_mapped=false","actual_mapped=true"))
        marks.append(once(f"R96_EMPTY mode={mode} ").replace("actual_empty=false","actual_empty=true"))
        for name in ("msaa-target","invalid-frame","consumed-backend"):
            if name=="consumed-backend":marks.append(once(f"R96_BACKEND mode={mode} "))
            l=once(f"R96_DENIAL mode={mode} name={name} ");e=re.search(r" expected=(\w+)",l)[1]
            marks.append(l.replace("observed=not-called","observed="+e))
        marks.append(once(f"R96_RECOVERY mode={mode} ").replace("actual_mapped=false","actual_mapped=true"))
        marks.append(f"R96_R97_RETAINED_PROFILE mode={mode} charts=4 typed=3 actual_mapped=true")
    for tag in ("ADAPTER","LIMITS"):marks.append(once(f"R96_{tag} mode=tier1 "))
    marks.append(once("R96_EMPTY mode=tier1 ").replace("actual_empty=false","actual_empty=true"))
    marks.append(once("R96_DENIAL mode=tier1 name=tier1 ").replace("observed=not-called","observed=UnsupportedTier"))
    marks.append("R96_R97_RETAINED_TERMINAL charts=8 typed=7 actual_mapped=true")
    return marks
def main():
    o_raw=(BASE/"prior-origin.json").read_bytes();o=strict(o_raw)
    need(o["schema"]=="tria-r97-native-gpu-prior-origin-v1"and set(o["transports"])==set(RAW_PINS),"exact historical origin")
    ft=load("r96-original-failure-independent.gzip64",o)
    sp=load("r96-supplement-local-independent.gzip64",o)
    old=load("r96-old-v4-primary.gzip64",o)
    carry=load("r96-final-ordinary-carry.gzip64",o)
    p_raw=(BASE/"retained-scope.json").read_bytes();p=strict(p_raw)
    need(rec(p_raw)=={"bytes":36019,"sha256":"41fe0ffdd7066566f266317090f40663d9ebd29e251133829876aef9452167c2"}and {"bytes":len((BASE/"retained-guard.py").read_bytes()),"sha256":hashlib.sha256((BASE/"retained-guard.py").read_bytes()).hexdigest()}=={"bytes":8179,"sha256":"79fa2fffeaedd049636dc468bc37701ff973c4f6f64070358ee7b2ecfd93ee2a"},"exact retained scope and pure guard")
    x=o["r96OriginalCorrected"]
    need((x["run"],x["job"],x["artifact"],x["conclusion"])==(52626547572,162854268407,18188822692,"failure")and x["zip"]==ft["original"]and x["log"]==ft["log"],"prior original provider failure retained")
    need(ft["currentRaw"]==467 and ft["currentTyped"]==113 and ft["currentMarkers"]==171 and ft["oldCommon"]==370 and ft["oldLiteral"]==356 and ft["oldRadialCrossRunChanged"]==14 and ft["allCurrentMappedAgainstCurrentBakedExact"] and ft["originalFrozenGuardFailurePureReproduced"] and ft["causalityNotEstablished"] is True,"exact prior complete native actual and precise failed historical join")
    need(ft["originalArchiveMembers"]==1105 and ft["originalManifestRows"]==1104 and len(ft["allCurrentMemberPins"])==1105 and ft["exactFailedAssertion"]=="literal complete genuine old raw subset and97 new","original archive and exact original failure assertion")
    need(sp["currentOriginalFailurePreserved"] and sp["currentOriginalFrozenGuardStillFails"] and sp["originalCorrectedOverallConclusion"]=="failure"and sp["oldCommon"]==370 and sp["oldLiteralCrossRun"]==356 and sp["actualSameHost28CompleteOldCurrentAndArchivedOldLiteral"]and sp["exactObservedForwardInverse"]and not sp["toleranceUsed"]and not sp["causalClaim"]and not sp["nativeRuntimePerformedBySupplement"],"prior exact archive supplement preserved without relabel or tolerance")
    need(sp["actualDesiredCompileExit"]==sp["actualDesiredRuntimeExit"]==0 and sp["actualCurrentTypedDenials"]==113 and len(sp["originalActualCurrentRaw"])==467 and len(sp["actualNew97"])==97 and len(sp["prior14ExactChanged"])==14 and set(sp["prior14ExactChanged"])==set(ft["delta"]),"literal actual previous raw and exact 14 specific differences")
    need(o["r96HostedArchiveOnlySupplement"]["receipt"]=={"bytes":626334,"sha256":"5823b292ae9c3c65308a1ce62ca677e20b808b18572310e508babc4034b96e0a"} and o["r96HostedArchiveOnlySupplement"]["originalFailurePreserved"] and o["r96SameHostDiagnostic"]["oldAndCurrent28Literal"],"exact admitted hosted successor and same-host actual historical only")
    need(old["phase"]=="old"and old["compile"]["exit"]==101 and old["runtime"]["exit"]==0 and len(old["raw"])==370 and len(old["orderedMarkers"])==171 and old["oldNoCallPairs"]==113 and old["actualTypedDenials"]==0,"genuine prior old V4 separate")
    raw=p["raw"];need(len(raw)==73 and sum(v["bytes"]for v in raw.values())==1196032 and set(raw).isdisjoint(sp["prior14ExactChanged"])and all(sp["originalActualCurrentRaw"].get(k)==v==ft["allCurrentMemberPins"].get("raw/"+k)for k,v in raw.items()),"73 exact already admitted current raw and none of the 14 radial differences")
    common={k:v for k,v in raw.items()if k in old["raw"]}
    new={k:v for k,v in raw.items()if k not in common}
    need(len(common)==52 and common==p["oldCommon52"]and all(old["raw"][k]==v for k,v in common.items())and len(new)==21 and new==p["desiredOnly21"]and all(sp["actualNew97"][k]==v for k,v in new.items()),"52 exact older common and21 genuine current-only")
    need(project(old)==p["orderedMarkers"]and len(p["orderedMarkers"])==33 and p["actualTypedRequired"]==7 and p["expectedDeviceLimits"]==old["deviceLimits"]and p["expectedAdapter"]==old["adapter"],"literal 33 prior marker projection, seven typed desired only")
    q=carry["gpuAllTarget"]
    need(carry["ordinary"]["tree"]=="914acafaaec49b6c2f5b623f2e097f2ee1517e95" and q["all416Literal"] and q["count"]==416 and q["bytes"]==8350543 and carry["all18OutsideBothNativeGpuClosures"] and carry["broadSource"]["knownFourUnrelatedNetChangesVsNormalized"],"exact previous current source scope carried separately; no broad claim")
    need(sp["retainedR95ActualTyped115"]and sp["retainedR95Actual183Markers"]and len(sp["retainedR95Actual519"])==519,"earlier R95/R94 etc historical only")
    need(o["official"]["currentSharedArtifact"]=="r97-official-three-188"and o["official"]["currentSharedProducer"]=="r188-shared-source"and o["official"]["priorInner"]=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"},"one exact shared official prior/current tar")
    print(json.dumps({"schema":"tria-r97-gpu-historical-exact-scope-v1","origin":rec(o_raw),"historicalReceipts":RAW_PINS,"priorFailurePreserved":True,"priorArchiveOnlySupplementPreserved":True,"priorOldV4Separate":True,"currentRawScope":73,"previousOldCommon":52,"previousCurrentOnly":21,"known14RadialExcludedFromSelectiveActualOnly":True,"projected33Markers":True,"projected7Typed":True,"priorActualSources":416,"priorR95AndEarlierHistoricalOnly":True,"historicalOriginalZipPhysicalRereadByThisGuard":False,"nativeRuntime":False,"noTolerance":True,"noCausalClaim":True},sort_keys=True,indent=2))
if __name__=="__main__":main()
