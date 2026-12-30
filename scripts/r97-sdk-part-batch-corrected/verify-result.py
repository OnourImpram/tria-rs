#!/usr/bin/env python3
"""Mandatory current SDK raw joins after upload; no duplicate execution."""
from common import *
def main():
    p=argparse.ArgumentParser();p.add_argument("--lane",choices=("native","web"),required=True);p.add_argument("--dir",type=Path,required=True);a=p.parse_args();r=Path.cwd().resolve()
    f=files(a.dir);need(load(f["summary.json"])==dict(classification="no_gap_observed",lane=a.lane,failedGuards=[])and load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"},"complete actual raw manifest and successful scope")
    g=guard(r);pins,sp=source(r);need(sp==load(f["source-pin.json"]),"exact current direct source")
    h=historical(r,pins)
    if a.lane=="native":
        j=load(f["native-join.json"])
        need(j["allExact"]and j["actualTests"]==16 and all(j[k]for k in ("allFourProfiles","oldNativeAllEightRetained","allFourOldControlsLiteral","allFourCompletePartBatchRowsExact","oldOfficialReferenceRetained","originalSharedNodeWholeFailureRetained","all448OldCanonicalSourceLiteral","sourceUnchanged"))and set(j["results"])=={f0+"-"+q for f0,q in PROFILES},"all current native and exact original joins")
        need(len(f)==34 and load(f["old-official-reference.json"])["currentSharedSourceExact"]and load(f["old-native-origin.json"])["all56OldMembersExact"],"exact current native raw inventory and prior official/source")
        for feature,profile in PROFILES:
            n=feature+"-"+profile;v=j["results"][n];argv=native_argv(feature,profile)+["graph::r97_part_batch_","--","--show-output","--test-threads=1"]
            need(load(f[n+".command.json"])==dict(argv=argv,cwd=str(r),exit=0)and g["native_host"](f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"]),"green")==load(f[n+".receipt.json"])==v and H(C(v["controls"]))==h["native"]["healthyControlsSha256"],"literal current native command/row and prior healthy "+n)
        v=list(j["results"].values());need(all(x["controls"]==v[0]["controls"]and x["packets"]==v[0]["packets"]and x["markers"]==v[0]["markers"] for x in v),"four complete current native observations literal")
    else:
        j=load(f["part-batch-join.json"])
        need(all(j[k]for k in ("allExact","allEightCases","priorExactControls","oldOfficialReferenceRetained","oldScopedNodeSuccess","oldSharedSetupExact","originalSharedNodeWholeFailureRetained","allFourOldStrictModes","bothCpuAndAssetEntries","singleNodeAtomicSubset","oneRawCallPerBatch","oneFreshProducer"))and j["wholeNodeAndPacketCap"]==4096 and j["maxTransportWords"]==16384 and not j["repeatFocusedSourceRuntime"]and j["strictModes"]==["Bundler","NodeNext"]and j["source"]["witnesses"]==j["installed"]["witnesses"]==j["currentCanonicalWitness"]["markers"],"current source/installed/strict and original")
        old=h["node"];need(M(f["prior-old-source.stdout"])==old["members"]["source.stdout"]and M(f["prior-old-source.exit"])==old["members"]["source.exit"],"literal archived V1 actual source")
        prior=g["node"](f["prior-old-source.stdout"],int(f["prior-old-source.exit"]),"red");need(H(C(prior["witnesses"]))==old["logicalOldRowsSha256"] and H(C(prior["controls"]))==old["healthyControlsSha256"],"exact original source reparse")
        need(g["node"](f["installed-canonical.stdout"],0,"green",prior)==j["installed"]==load(f["installed.receipt.json"])and g["node_spec"]((a.dir.parent/"sdk.log").read_bytes(),int((a.dir.parent/"sdk.exit").read_bytes()),prior)==j["source"]==load(f["source.receipt.json"]),"actual canonical scoped installed and retained source reparse")
        origin=load(f["old-node-origin.json"]);need(len(f)==36 and origin["allFourOldStrictModes"]and origin["oldInstalledBeforeAfterExact"]and load(f["installed-origin.json"])["actualInstalledStrictBothModes"],"exact actual owner raw inventory and historical strict")
        compiler=r/"packages/tria-web/node_modules/typescript/bin/tsc"
        for mode in ("Bundler","NodeNext"):
            n="source-type-"+mode;cmd=load(f[n+".command.json"]);cfg=load(f[n+".json"])["compilerOptions"]
            need(cmd["exit"]==0 and cmd["argv"]==["node",str(compiler),"--project",cmd["cwd"]+"/"+n+".json","--pretty","false"]and cfg["strict"]and cfg["noEmit"]and not cfg["skipLibCheck"]and cfg["moduleResolution"]==mode and not f[n+".stderr"]and g["types"](f[n+".stdout"],int(f[n+".exit"]),"green")==load(f[n+".receipt.json"])==j["strictSource"][mode],"actual strict source command/receipt "+mode)
    print(json.dumps(dict(allExact=True,lane=a.lane,rawMembers=len(f),manifest=M(f["manifest.json"])),sort_keys=True))
if __name__=="__main__":main()
