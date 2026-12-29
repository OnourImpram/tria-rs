#!/usr/bin/env python3
"""Hard post-upload corrected old/current SDK raw joins; no additional runtime."""
from common import *
def main():
    p=argparse.ArgumentParser();p.add_argument("--lane",choices=("native","web"),required=True);p.add_argument("--dir",type=Path,required=True);a=p.parse_args();r=Path.cwd().resolve()
    f=files(a.dir);need(load(f["summary.json"])==dict(classification="no_gap_observed",lane=a.lane,failedGuards=[]),"actual successful scope");need(load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"},"all raw owner members")
    g=guard(r);pins,sp=source(r);need(sp==load(f["source-pin.json"]),"exact direct current source")
    if a.lane=="native":
        j=load(f["native-join.json"]);need(j["allExact"]and j["actualTests"]==16 and j["allFourProfiles"]and j["oldNativeAllEightRetained"]and j["allFourOldControlsLiteral"]and j["allFourCompleteColorPacketsExact"]and j["oldOfficialReferenceRetained"]and j["priorWholeProviderSuccess"]and j["sourceUnchanged"],"all current native and original gates")
        for n,v in j["results"].items():need(g["native_host"](f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"]),"green")==load(f[n+".receipt.json"])==v,"literal actual current native reparse "+n)
    else:
        j=load(f["color-range-join.json"]);need(all(j[k]for k in ("allExact","allEightCases","priorExactControls","oldOfficialReferenceRetained","oldScopedNodeSuccess","oldSharedSetupExact","priorWholeProviderSuccess","bothCpuAndAssetEntries","atomicColorRange","oneRawCallPerEdit","oneFreshProducer"))and not j["repeatFocusedSourceRuntime"]and j["strictModes"]==["Bundler","NodeNext"]and j["source"]["witnesses"]==j["installed"]["witnesses"]==j["currentCanonicalWitness"]["markers"],"actual full current source/installed/strict plus original")
        h=historical(r,pins);old=h["actual"]["node"];need(M(f["prior-old-source.stdout"])==old["members"]["source.stdout"] and M(f["prior-old-source.exit"])==old["members"]["source.exit"],"exact archived old source raw order");prior=g["node"](f["prior-old-source.stdout"],int(f["prior-old-source.exit"]),"red");need(H(C(prior))==old["receiptHashes"]["source"],"exact prior raw old reparse")
        need(g["node"](f["installed-canonical.stdout"],0,"green",prior)==j["installed"]==load(f["installed.receipt.json"]),"literal canonical installed actual")
        for mode in ("Bundler","NodeNext"):
            n="source-type-"+mode;need(not f[n+".stderr"]and g["types"](f[n+".stdout"],int(f[n+".exit"]),"green")==load(f[n+".receipt.json"])==j["strictSource"][mode],"actual strict source mode "+mode)
    print(json.dumps(dict(allExact=True,lane=a.lane,rawMembers=len(f),manifest=M(f["manifest.json"])),sort_keys=True))
if __name__=="__main__":main()
