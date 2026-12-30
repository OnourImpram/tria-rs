#!/usr/bin/env python3
"""Exact prior genuine old archive digest/member join and current complete actual comparison."""
import argparse,base64,gzip,hashlib,json,re
from pathlib import Path
BASE=Path(__file__).resolve().parent
ORIGIN={"bytes":4543,"sha256":"2d34a0ca13a0b8aa37b44d25f765086405d5e2246ee379415615b394dcb013af"}
def need(v,m):
    if not v:raise AssertionError(m)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def load(name,o):
    meta=o["transports"][name];enc=(BASE/name).read_bytes();z=base64.b64decode(enc,validate=True);b=gzip.decompress(z)
    need(rec(enc)==meta["encoded"]and rec(z)==meta["gzip"]and rec(b)==meta["raw"],"exact admitted prior transport "+name)
    return b
def prior():
    ob=(BASE/"old-current-origin.json").read_bytes();need(rec(ob)==ORIGIN,"literal original old actual origin")
    o=strict(ob);need(o["schema"]=="tria-r97-gpu-flat-shading-corrected-original-old-origin-v1","exact prior schema")
    i_raw=load("r97-old-independent.gzip64",o);i=strict(i_raw);p_raw=load("r97-old-primary.gzip64",o);p=strict(p_raw)
    r_raw=load("r97-old-retained.gzip64",o);r=strict(r_raw);h_raw=load("r97-old-historical.gzip64",o);h=strict(h_raw);s_raw=load("r97-old-source.gzip64",o);s=strict(s_raw)
    x=o["originalOld"]
    need(i["schema"]=="tria-r97-gpu-flat-shading-old-independent-actual-v1"and i["conclusion"]==x["conclusion"]=="success"and all(i[k]==x[k]for k in ("run","job","artifact","archive","log")) and (i["run"],i["job"],i["artifact"])==(52651776346,162938918683,18199199613),"genuine original actual provider success")
    need(i["crcMembers"]==x["crcMembers"]==527 and i["manifestRows"]==x["manifestRows"]==526 and len(i["members"])==527 and all(i["members"][n]==rec(b)for n,b in (("primary-receipt.json",p_raw),("retained-receipt.json",r_raw),("historical-receipt.json",h_raw),("source-before.json",s_raw),("source-after.json",s_raw))),"exact original whole archive map and compact literal receipts")
    need(i["primaryReceipt"]==rec(p_raw) and i["retainedReceipt"]==rec(r_raw)and i["historicalReceipt"]==rec(h_raw)and i["primary"]==p and i["retained"]==r and i["historical"]==h and i["pureChecks"]["allThreeExactArchivedVerifiersReplay"]and i["pureChecks"]["allArchiveRawRead"],"exact independent original actual replay")
    need(i["source"]["helper"]==x["helper"]==s["helper"] and i["source"]["tree"]==x["helperTree"]==s["helperTree"]and i["source"]["canonical"]==x["canonical"]==s["canonical"]and i["source"]["canonicalTree"]==x["canonicalTree"]==s["canonicalTree"]and i["source"]["fullSource"]==s and i["source"]["actualSourceBeforeAfterLiteral"]==rec(s_raw) and s["paths"]==1106 and s["sourceBytes"]==15585798 and s["sourceMap"]==x["sourceMap"]and i["source"]["owner"]==x["owner"] and s["allLiteral"]and s["trackedClean"],"literal genuine old source bound separately")
    need(p["schema"]=="tria-r97-native-gpu-flat-shading-actual-v1"and p["phase"]=="old"and p["compile"]["exit"]==101 and p["runtime"]["exit"]==0 and p["oldNoCallPairs"]==109 and p["actualTypedDenials"]==0 and p["completeRawMembers"]==len(p["raw"])==332 and p["completeRawBytes"]==72566288 and len(p["orderedMarkers"])==157 and p["oldGapCharts"]==20 and p["healthyCharts"]==4 and p["prior"]is None,"genuine old missing API/healthy old exact no-call and raw")
    need({n.removeprefix("raw/"):v for n,v in i["members"].items()if n.startswith("raw/")}==p["raw"]and sum(v["bytes"]for v in p["raw"].values())==72566288,"all332 prior actual raw literal original archive member map")
    need(r["rawCount"]==len(r["raw"])==73 and r["rawBytes"]==1196032 and r["actualTyped"]==7 and len(r["markers"])==33 and len(r["actualPrivate"])==2 and r["priorOriginalFailedPreserved"]and r["noTolerance"]and r["noFullHistoricalRuntime"],"exact prior genuine adjacent selective actual")
    need({n.removeprefix("retained-r96/raw/"):v for n,v in i["members"].items()if n.startswith("retained-r96/raw/")}==r["raw"]and sum(v["bytes"]for v in r["raw"].values())==1196032,"all73 exact prior adjacent raw")
    need(h["priorFailurePreserved"]and h["priorArchiveOnlySupplementPreserved"]and h["previousOldCommon"]==52 and h["previousCurrentOnly"]==21 and h["known14RadialExcludedFromSelectiveActualOnly"]and h["priorActualSources"]==416 and i["historicalOriginalFailureNotRelabeled"]and i["historicalNoGeneralTolerance"],"R96 original failed and exact subsequent scoped supplement separate")
    need(len(i["statuses"])==30 and i["statuses"]["compile"]["process"]==101 and all(v["tee"]==0 and v["process"]==(101 if n=="compile"else 0)for n,v in i["statuses"].items()),"all60 prior actual process/tee outcomes")
    off=o["official"];need(i["official"]["archive"]==off["priorOuter"]and i["official"]["log"]==off["priorLog"]and i["official"]["inner"]==off["inner"]==p["official"]["tar"] and off["currentArtifact"]=="r97-official-three-188-corrected"and off["currentProducer"]=="r188-shared-source","one exact retained r188 original and current reference")
    scope=strict((BASE/"retained-scope.json").read_bytes());need(r["raw"]==scope["raw"]and r["markers"]==scope["orderedMarkers"]and p["adapter"]==scope["expectedAdapter"]and p["deviceLimits"]==scope["expectedDeviceLimits"],"actual old primary and adjacent adapter limits and exact raw")
    return o,i,p,r,h,s,{"prior-primary.json":p_raw,"prior-retained.json":r_raw,"prior-historical.json":h_raw,"prior-source.json":s_raw}
def prior_receipt(o,i,p,r,h,s):
    return {"schema":"tria-r97-gpu-flat-shading-corrected-prior-join-v1","originalOld":o["originalOld"],"independentPriorReceipt":o["transports"]["r97-old-independent.gzip64"]["raw"],"priorPrimary":i["primaryReceipt"],"priorRetained":i["retainedReceipt"],"priorHistorical":i["historicalReceipt"],"priorRaw":len(p["raw"]),"priorRetainedActual":len(r["raw"]),"priorNoCallNotTyped":p["oldNoCallPairs"],"priorSources":s["paths"],"historicalR96FailurePreserved":h["priorFailurePreserved"],"noPriorRuntimeRerun":True,"originalArchiveNotPhysicallyRereadByThisGuard":True}
def rawcheck(root,wanted):
    found={x.relative_to(root).as_posix()for x in root.rglob("*")if x.is_file()}
    need(found==set(wanted),"entire actual raw inventory")
    for n,v in wanted.items():
        f=root/n;need(f.is_file()and not f.is_symlink()and f.resolve()==f and rec(f.read_bytes())==v,"exact actual raw "+n)
def named(raw,test):
    s=raw.decode()
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",s)==["1"] and re.findall(r"(?m)^test (.+) \.\.\. ok$",s)==[test] and s.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1 and "test result: FAILED"not in s,"one actual exact current named test "+test)
def current(proof,o,i,p,r,h,s,compact):
    for n,b in compact.items():need((proof/n).read_bytes()==b,"literal prior compact emitted by current runner "+n)
    current=strict((proof/"primary-receipt.json").read_bytes());ret=strict((proof/"retained-receipt.json").read_bytes());hist=strict((proof/"historical-receipt.json").read_bytes())
    need(current["schema"]=="tria-r97-native-gpu-flat-shading-actual-v1"and current["phase"]=="corrected"and current["compile"]["exit"]==current["runtime"]["exit"]==0 and current["completeRawMembers"]==len(current["raw"])==407 and current["actualTypedDenials"]==109 and current["oldNoCallPairs"]==0 and len(current["orderedMarkers"])==157 and current["oldGapCharts"]==20 and current["healthyCharts"]==4,"complete genuine current typed/mapped actual")
    need(current["prior"]=={"receipt":rec(compact["prior-primary.json"]),"literalOldRaw":332,"newActualRaw":75} and all(current["raw"].get(k)==v for k,v in p["raw"].items())and len(set(current["raw"])-set(p["raw"]))==75 and current["summary"]==p["summary"]and current["adapter"]==p["adapter"] and current["deviceLimits"]==p["deviceLimits"]and current["official"]==p["official"],"full332 literal old/75 new selected actual, no tolerance")
    rawcheck(proof/"raw",current["raw"])
    need(ret["raw"]==r["raw"]and ret["rawCount"]==73 and ret["rawBytes"]==1196032 and ret["actualTyped"]==7 and ret["markers"]==r["markers"]and ret["actualPrivate"]==r["actualPrivate"] and ret["noTolerance"]and ret["noFullHistoricalRuntime"]and ret["priorOriginalFailedPreserved"]and hist==h and (proof/"historical-receipt.json").read_bytes()==compact["prior-historical.json"],"same-host actual selective R96 and exact immutable earlier history")
    rawcheck(proof/"retained-r96/raw",ret["raw"])
    private={}
    for n,test in (("current-private-shader","flat_shading::tests::r97_flat_shading_private_shader_binding_selection"),("current-private-witness","flat_shading::tests::r97_flat_shading_private_admission_witness")):
        need((proof/(n+".exit")).read_bytes()==(proof/(n+"-tee.exit")).read_bytes()==b"0\n","actual current private exit/tee "+n)
        b=(proof/(n+".log")).read_bytes();named(b,test);private[test]=rec(b)
    for n in ("compile","runtime","primary-guard","retained-guard","source-before","source-after","temporary-prepare","temporary-restore"):
        need((proof/(n+".exit")).read_bytes()==(proof/(n+"-tee.exit")).read_bytes()==b"0\n","actual mandatory process/tee "+n)
    need((proof/"source-before.json").read_bytes()==(proof/"source-after.json").read_bytes(),"literal current source before/after temporary prior selector")
    return {"schema":"tria-r97-gpu-flat-shading-corrected-old-current-join-v1","prior":prior_receipt(o,i,p,r,h,s),"currentPrimary":rec((proof/"primary-receipt.json").read_bytes()),"currentRaw":407,"literalOld":332,"newActual":75,"actualTyped":109,"oldNoCall":0,"orderedMarkers":157,"currentRetainedActual":73,"currentRetainedTyped":7,"currentRetainedMarkers":33,"currentRetainedPrivate":2,"newPrivate":private,"allCurrentRawDirect":True,"allMappedBakedRequiredByFrozenGuard":True,"sourceBeforeAfterExact":True,"historicalR96FailurePreserved":True,"historicalR96SeparateArchiveSupplementPreserved":True,"noFullPriorNativeRuntime":True,"softwareVulkanOnly":True}
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--proof",type=Path,required=True);ap.add_argument("--stage",choices=("prior","current"),required=True);a=ap.parse_args();proof=a.proof.resolve()
    o,i,p,r,h,s,compact=prior()
    if a.stage=="prior":
        for n,b in compact.items():
            f=proof/n;need(not f.exists(),"fresh prior compact "+n);f.write_bytes(b)
        q=prior_receipt(o,i,p,r,h,s)
    else:q=current(proof,o,i,p,r,h,s,compact)
    print(json.dumps(q,sort_keys=True,indent=2))
if __name__=="__main__":main()
