#!/usr/bin/env python3
"""Mandatory complete current PCD native or same-producer Web raw replay."""
import argparse
from common import *
from run_web import observe_web
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--repo",type=Path,required=True);ap.add_argument("--dir",type=Path,required=True);ap.add_argument("--lane",choices=("native","web"),required=True)
    for n in ("old","old-official","evidence","v1","v2","setup"):ap.add_argument("--"+n,type=Path)
    a=ap.parse_args();r=a.repo.resolve();d=a.dir.resolve();rows=files(d);lane=a.lane;g=guard(r)
    need(load(rows["manifest.json"])==dict(scope="R89 corrected PCD "+lane+" genuine actual",files={n:M(b)for n,b in rows.items()if n!="manifest.json"}),"complete exact current raw manifest")
    need(load(rows["summary.json"])==dict(classification="no_gap_observed",lane=lane,failedGuards=[]),"actual corrected owner success")
    need(load(rows["source-pin.json"])==source(r,web=lane=="web"),"exact normalized actual source gate")
    if lane=="native":
        old=previous_native(r,a.old.resolve());reference=previous_official(r,a.old_official.resolve())
        need(load(rows["prior-official-binding.json"])==reference and not rows["final-status.txt"],"literal previous official actual and current native clean checkout")
        need(load(rows["prior-binding.json"])==dict(independent=NATIVE_PIN,original=old["original"],source=old["source"],originalProviderConclusion="failure",all12Actual=True,metadataOnlyRecovery=old["wholeImportMetadataOnlyRecovered"],all86Exact=True,noOldRuntime=True),"exact original native V1 failed metadata proof retained")
        j=load(rows["native-join.json"]);need(all(j[k]is True for k in ("allExact","priorNativeActualExact","priorV1FailureRetained","priorOfficialActualExact","priorOfficialNoRerun","allPriorHealthyRowsExact","allCurrentRowsExact","sourceUnchanged"))and [j[k]for k in ("coreHealthyBoth","coreDesiredBoth","rawCurrentAllFour")]==[2,3,3],"exact corrected native scope")
        expected={"source-pin.json","prior-binding.json","prior-official-binding.json","native-join.json","summary.json","manifest.json","final-status.txt"}
        for n,want in (("rustc",b"rustc 1.101.0 "),("cargo",b"cargo 1.101.0 ")):
            expected.update(n+s for s in (".stdout",".stderr",".exit",".command.json"))
            need(rows[n+".stdout"].startswith(want)and not rows[n+".stderr"]and rows[n+".exit"]==b"0\n","exact actual native tools")
        results={};desired=[];current=[]
        for p in ("debug","release"):
            for k in ("healthy","desired"):
                n=f"core-{p}-{k}";expected.update(n+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
                v=g["native"](rows[n+".stdout"].decode(),rows[n+".stderr"].decode(),int(rows[n+".exit"]),"core-"+k,"corrected")
                need(v==load(rows[n+".receipt.json"]),"actual raw core replay "+n);results[n]=v
                if k=="healthy":need(v["rows"]==old["actualHealthyCoreRows"],"literal prior healthy native rows")
                else:desired.append(v["rows"])
        for f in ("base","assets"):
            for p in ("debug","release"):
                n=f"raw-{f}-{p}";expected.update(n+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
                v=g["native"](rows[n+".stdout"].decode(),rows[n+".stderr"].decode(),int(rows[n+".exit"]),"raw-current","corrected")
                need(v==load(rows[n+".receipt.json"])and {"healthy":v["rows"]["healthy"]}==old["actualHealthyRawRows"],"exact actual raw and prior full healthy row");results[n]=v;current.append(v["rows"])
        need(set(rows)==expected and len(results)==8 and results==j["results"]and desired[0]==desired[1]and all(x==current[0]for x in current),"complete current native raw inventory and all8 cross-profile")
    else:
        old,hist=previous_web(r,a.v1.resolve(),a.v2.resolve(),a.setup.resolve())
        nv=receipt(r,"prior-native-independent.json",NATIVE_PIN);need(nv["all12Actual"]and nv["originalProviderConclusion"]=="failure"and not nv["nativeRerun"],"previous actual native exact independent receipt")
        j=load(rows["pcd-export-join.json"]);observed=observe_web(r,a.evidence.resolve())
        need(all(j[k]==v for k,v in observed.items())and all(j[k]is True for k in ("allExact","priorV1FailureRetained","priorNativeActualExact","priorV2ActualExact","retainedHealthyExact","oneCanonicalProducer"))and j["additionalPackedRuntimeExecuted"]is False,"exact same-producer full current PCD source installed and report markers")
        need([x for x in observed["sourceMarkers"]if x["case"]=="healthy"]==[x for x in old["actualMarkers"]if x["case"]=="healthy"],"literal prior actual retained healthy markers")
        need(load(rows["prior-binding.json"])==dict(v1Independent=HIST_PIN,v2Independent=NODE_PIN,v1ProviderConclusion="failure",v2ProviderConclusion="success",exactV1ActualSource=True,exactV2ActualBothEntriesAndStrict=True,allOldMarkersExact=True,priorOfficialActualExact=True,priorOfficialNoRerun=True,priorNativeIndependent=NATIVE_PIN),"exact V1/V2 actual prior binding")
        expected={"source-pin.json","prior-binding.json","pcd-export-join.json","summary.json","manifest.json"}
        n="typescript-version";expected.update(n+s for s in (".stdout",".stderr",".exit",".command.json"));need(rows[n+".stdout"]==b"Version 6.0.2\n"and not rows[n+".stderr"]and rows[n+".exit"]==b"0\n","actual same compiler version")
        types={}
        for res in ("Bundler","NodeNext"):
            n="source-type-"+res;expected.update(n+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json",".json"))
            v=g["types"](rows[n+".stdout"].decode(),rows[n+".stderr"].decode(),int(rows[n+".exit"]),"corrected")
            cfg=load(rows[n+".json"]);opts=cfg["compilerOptions"];need(opts["moduleResolution"]==res and opts["module"]==("ESNext"if res=="Bundler"else"NodeNext")and opts["strict"]and opts["noEmit"]and not opts["skipLibCheck"] and opts["types"]==[] and cfg["files"][0].endswith("r89-pcd-export.types.ts"),"actual focused strict ts config")
            need(v==load(rows[n+".receipt.json"]),"actual focused source noEmit both modes");types[res]=v
        need(set(rows)==expected and types==j["strictSource"]and j["strictModes"]==["Bundler","NodeNext"],"complete exact Web owner raw inventory and current strict modes")
    print("R89 corrected "+lane+" exact mandatory PCD scope PASS; "+str(len(rows))+" raw files")
if __name__=="__main__":main()
