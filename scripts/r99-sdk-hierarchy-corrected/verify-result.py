#!/usr/bin/env python3
"""Mandatory raw current hard joins after upload, no repeated runtime."""
from common import *
def main():
    a=argparse.ArgumentParser();a.add_argument("--lane",choices=("native","web"),required=True);a.add_argument("--dir",type=Path,required=True);a=a.parse_args();r=Path.cwd().resolve();o=a.dir.resolve();f=files(o);need(load(f["summary.json"])==dict(classification="no_gap_observed",lane=a.lane,failedGuards=[])and load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"},"exact successful current raw manifest and summary")
    p,sp=source(r);need(sp==load(f["source-pin.json"]),"exact current source");h=historical(r);g=guard(r)
    if a.lane=="native":
        j=load(f["native-join.json"]);old=load(f["old-native-origin.json"]);official=load(f["old-official-reference.json"])
        need(len(f)==44 and j["allExact"]and [j[k]for k in ("actualCoreTests","actualRawTests","actualTests")]==[8,16,24]and j["allSixProfiles"]and j["oldSixMissingAndSixHealthyRetained"]and j["oldOfficialSixPositiveRetained"]and not j["newOfficialRuntime"]and old["all78Exact"]and old["all12OldReceiptsExact"]and official["receipt"]==h["official"]and official["currentSharedTar"]==h["officialTar"],"all six actual current profiles and archived exact originals")
        for lane,q in PROFILES:
            n=lane+"-"+q;prior=old["oldControls"][n];need(M(receipt_bytes(prior))==h["members"]["native"][n+"-healthy.receipt.json"]and load(f[n+".command.json"])==dict(argv=native_argv(lane,q),cwd=str(r),exit=0),"literal command and prior receipt "+n)
            v=g["native_host"](f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"]),"core"if lane=="core"else"raw","green",prior)
            need(v==load(f[n+".receipt.json"])==j["results"][n],"current raw reparse "+n)
        for prefix,count in (("core-",2),("raw",4)):
            vs=[v for n,v in j["results"].items()if (n.startswith("core-")if prefix=="core-"else not n.startswith("core-"))];need(len(vs)==count and all((v["controls"],v["packets"],v["markers"])==(vs[0]["controls"],vs[0]["packets"],vs[0]["markers"])for v in vs),"same-family complete raw exact")
    else:
        import runpy
        current=runpy.run_path(str(r/ROOTDIR/"run-web.py"),run_name="pure_current_owner")
        j=load(f["hierarchy-snapshot-join.json"]);old=h["members"]["node"]
        need(len(f)==34 and j["allExact"]and j["sourceAndInstalledAllEightExact"]and j["oldSharedNodeWholeSuccess"]and j["allFourOldStrictMissingOnly"]and j["allFourCurrentStrictPassed"]and j["noNewOwnerWebBuild"]and j["noNewOwnerPack"]and j["noNewOwnerCompilerInstall"]and j["noNewFocusedSourceRuntime"]and M(f["prior-old-source.stdout"])==old["source.stdout"]and M(f["prior-old-source.exit"])==old["source.exit"],"exact current owner and archived source")
        prior=g["node"](f["prior-old-source.stdout"],int(f["prior-old-source.exit"]),"red");need(M(receipt_bytes(prior))==h["members"]["node"]["source.receipt.json"],"exact archived old source reparse")
        # Raw source log reparsed directly, never sorted receipt rows.
        src,ins,b,w=current["current_rows"](r,o.parent,g,prior);need(src==j["source"]==load(f["source.receipt.json"])and ins==j["installed"]==load(f["installed.receipt.json"])and b==f["installed-canonical.stdout"]and w==j["currentCanonicalWitness"],"exact raw current source+installed")
        compiler=r/"packages/tria-web/node_modules/typescript/bin/tsc"
        for mode in ("Bundler","NodeNext"):
            n="source-type-"+mode;cmd=load(f[n+".command.json"]);cfg=load(f[n+".json"])["compilerOptions"]
            need(cmd["argv"]==["node",str(compiler),"--project",cmd["cwd"]+"/"+n+".json","--pretty","false"]and cmd["exit"]==0 and cfg["strict"]and cfg["noEmit"]and not cfg["skipLibCheck"]and cfg["moduleResolution"]==mode and not f[n+".stderr"]and g["types"](f[n+".stdout"],int(f[n+".exit"]),"green")==load(f[n+".receipt.json"])==j["sourceStrictModes"][mode],"exact actual focused strict command/config/result "+mode)
    print(json.dumps(dict(allExact=True,lane=a.lane,rawMembers=len(f),manifest=M(f["manifest.json"])),sort_keys=True))
if __name__=="__main__":main()
