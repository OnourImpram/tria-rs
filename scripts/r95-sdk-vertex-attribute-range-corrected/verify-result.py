#!/usr/bin/env python3
"""Mandatory SDK corrected raw joins; no duplicate execution."""
from common import *
def main():
    p=argparse.ArgumentParser();p.add_argument("--lane",choices=("native","web"),required=True);p.add_argument("--dir",type=Path,required=True);a=p.parse_args();r=Path.cwd().resolve()
    f=files(a.dir);need(load(f["summary.json"])==dict(classification="no_gap_observed",lane=a.lane,failedGuards=[])and load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"},"complete actual raw manifest and successful scope")
    g=guard(r);pins,sp=source(r);need(sp==load(f["source-pin.json"]),"exact direct current source")
    h=historical(r,pins)
    if a.lane=="native":
        j=load(f["native-join.json"]);need(j["allExact"]and j["actualTests"]==16 and all(j[k]for k in ("allFourProfiles","oldNativeAllEightRetained","allFourOldControlsLiteral","allFourCompleteVertexRangePacketsExact","oldOfficialReferenceRetained","oldV1NodeWholeFailureRetained","oldV2StrictProviderSuccess","sourceUnchanged"))and set(j["results"])=={f+"-"+p for f in ("base","assets")for p in ("debug","release")},"all current native and exact original joins")
        need(len(f)==34 and load(f["old-official-reference.json"])["currentSharedSourceExact"] and load(f["old-native-origin.json"])["all56OldMembersExact"],"exact current native raw inventory and prior official/source")
        for n,v in j["results"].items():need(g["native_host"](f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"]),"green")==load(f[n+".receipt.json"])==v and H(C(v["controls"]))==h["oldV1Native"]["healthyControlsSha256"],"literal current native and prior healthy "+n)
    else:
        j=load(f["vertex-attribute-range-join.json"]);need(all(j[k]for k in ("allExact","allEightCases","priorExactControls","oldOfficialReferenceRetained","oldScopedNodeSuccess","oldSharedSetupExact","oldV1FailureRetained","oldV2ProviderSuccess","bothCpuAndAssetEntries","selectedStoredAttributeOnly","ownedFloat32Bits","oneRawCallPerQuery","oneFreshProducer"))and j["explicitPayloadCap"]==67108864 and not j["repeatFocusedSourceRuntime"]and j["strictModes"]==["Bundler","NodeNext"]and j["source"]["witnesses"]==j["installed"]["witnesses"]==j["currentCanonicalWitness"]["markers"],"current source/installed/strict and original")
        old=h["oldV1Node"];need(M(f["prior-old-source.stdout"])==old["members"]["source.stdout"]and M(f["prior-old-source.exit"])==old["members"]["source.exit"],"literal archived V1 actual old source")
        prior=g["node"](f["prior-old-source.stdout"],int(f["prior-old-source.exit"]),"red");need(H(C(prior))==old["sourceReceiptSha256"],"exact archived source reparse")
        need(g["node"](f["installed-canonical.stdout"],0,"green",prior)==j["installed"]==load(f["installed.receipt.json"]),"actual canonical raw scoped installed reparse")
        need(len(f)==36 and load(f["old-node-origin.json"])["allFourOldStrictModes"] and load(f["old-node-origin.json"])["oldV1InstalledAfterUnobserved"] and load(f["installed-origin.json"])["actualInstalledStrictBothModes"],"exact current owner raw inventory and historical three strict continuation")
        for mode in ("Bundler","NodeNext"):
            n="source-type-"+mode;need(not f[n+".stderr"]and g["types"](f[n+".stdout"],int(f[n+".exit"]),"green")==load(f[n+".receipt.json"])==j["strictSource"][mode],"actual current strict source "+mode)
    print(json.dumps(dict(allExact=True,lane=a.lane,rawMembers=len(f),manifest=M(f["manifest.json"])),sort_keys=True))
if __name__=="__main__":main()
