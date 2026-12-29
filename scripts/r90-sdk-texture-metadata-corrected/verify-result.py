#!/usr/bin/env python3
"""Hard post-upload corrected scoped proof and raw manifest check."""
import argparse
from common import *
def main():
    p=argparse.ArgumentParser();p.add_argument("--lane",choices=("native","web"),required=True);p.add_argument("--dir",type=Path,required=True);a=p.parse_args()
    f=files(a.dir);need(load(f["summary.json"])==dict(classification="no_gap_observed",lane=a.lane,failedGuards=[]),"actual corrected scope successful");need(load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"},"full exact raw owner manifest")
    if a.lane=="native":
        j=load(f["native-join.json"]);need(j["allExact"]and j["actualTests"]==16 and j["allFourProfiles"] and j["oldNativeAllEightRetained"] and j["allFourOldPixelRowsLiteral"] and j["all16NewMetadataPacketRowsExact"] and j["oldOfficialReferenceRetained"] and j["priorWholeProviderFailureRetained"] and j["sourceUnchanged"],"all exact mandatory current native scope")
    else:
        j=load(f["texture-metadata-join.json"]);need(all(j[k]for k in ("allExact","allEightCases","priorExactControls","oldOfficialReferenceRetained","oldScopedNodeSuccess","priorWholeProviderFailureRetained","bothCpuAndAssetEntries","constantSizeOwnedMetadata","oneRawCallPerQuery","oneFreshProducer"))and not j["repeatFocusedSourceRuntime"]and j["strictModes"]==["Bundler","NodeNext"]and j["source"]["witnesses"]==j["installed"]["witnesses"]==j["currentCanonicalWitness"]["cases"],"actual current full source/installed/strict and old")
    print(json.dumps(dict(allExact=True,lane=a.lane,rawMembers=len(f),manifest=M(f["manifest.json"])),sort_keys=True))
if __name__=="__main__":main()
