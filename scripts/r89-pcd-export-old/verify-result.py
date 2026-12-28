#!/usr/bin/env python3
"""Mandatory exact complete R89 per-scope actual old raw replay after upload."""
import argparse
from common import *
from run_node import REPLACE
from tap_transport import replay_web
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--repo",type=Path,required=True);ap.add_argument("--dir",type=Path,required=True);ap.add_argument("--lane",choices=("native","node","official"),required=True)
    a=ap.parse_args();r=a.repo.resolve();rows=files(a.dir.resolve());lane=a.lane;g=guard(r)
    need(load(rows["manifest.json"])==dict(scope="R89 bounded ordinary binary PCD export old "+lane+" genuine or partial",files={n:M(b)for n,b in rows.items()if n!="manifest.json"}),"exact full actual manifest")
    p,src=source(r);need(load(rows["source-pin.json"])==src and not rows["final-status.txt"],"exact actual immutable source gate and current source")
    classification="official_positive_reference"if lane=="official"else "confirmed_guarded_red"
    need(load(rows["summary.json"])==dict(classification=classification,lane=lane,failedGuards=[]),"exact complete actual summary")
    j=load(rows[lane+"-join.json"]);need(j["allExact"] is True,"mandatory completed owner join")
    expected={"source-pin.json","summary.json","manifest.json","final-status.txt",lane+"-join.json"}
    def raw(n,rc,receipt=True):
        expected.update(n+s for s in (".stdout",".stderr",".exit",".command.json"))
        if receipt:expected.add(n+".receipt.json")
        need(rows[n+".exit"]==f"{rc}\n".encode(),"exact observed exit "+n)
        c=load(rows[n+".command.json"]);need(c["exit"]==rc and isinstance(c["argv"],list)and c["argv"],"literal recorded command exit "+n)
        return rows[n+".stdout"].decode(),rows[n+".stderr"].decode(),rc,c["argv"]
    if lane=="native":
        needed={"coreTwoHealthyAndSoleMissingBoth","rawOneHealthyAndSoleMissingAllFour","allRetainedCoreAndRawLiteral","sourceRestored"}
        need(all(j[k]is True for k in needed),"actual all native healthy and sole missing")
        for n,want in (("rustc","rustc 1.101.0 "),("cargo","cargo 1.101.0 ")):
            b,e,c,argv=raw(n,0,False);need(b.startswith(want)and not e and argv==([n,"-vV"]if n=="rustc"else[n,"--version"]),"exact native tools")
        results={};core=[];held=[]
        for profile in ("debug","release"):
            for kind in ("healthy","missing"):
                n="core-"+profile+"-"+kind;b,e,c,argv=raw(n,0 if kind=="healthy"else 101)
                need(argv[:3]==["cargo","test","--locked"] and ["-p","tria-geometry"]==argv[5:7] and (("--release"in argv)==(profile=="release")),"exact core profile command")
                suffix=["--test","r89_pcd_export_controls","--","--test-threads=1","--show-output"]if kind=="healthy"else["--test","r89_pcd_export","--no-run","--message-format=json"]
                need(argv[-len(suffix):]==suffix,"exact actual core scoped command")
                if kind=="healthy":v=g["native"](b,e,c,"core-healthy","old")
                else:
                    diag,rendered=missing_observation(rows[n+".stdout"],rows[n+".stderr"],c,"core");expected.update((n+".diagnostics.json",n+".rendered.stderr"))
                    need(load(rows[n+".diagnostics.json"])==diag and rows[n+".rendered.stderr"]==rendered,"literal complete actual core JSON/primary/rendered evidence")
                    v=g["native_missing"]("",rendered.decode(),c,"core")
                need(load(rows[n+".receipt.json"])==v,"actual core raw replay "+n);results[n]=v
                if kind=="healthy":core.append(v["rows"])
        for flavor in ("base","assets"):
            for profile in ("debug","release"):
                for kind in ("healthy","missing"):
                    n=f"raw-{flavor}-{profile}-{kind}";b,e,c,argv=raw(n,0 if kind=="healthy"else 101)
                    need(argv[:3]==["cargo","test","--locked"] and argv[5:9]==["--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"] and (("--features"in argv)==(flavor=="assets"))and (("--release"in argv)==(profile=="release")),"exact raw profile command")
                    if flavor=="assets":need(argv[argv.index("--features")+1]=="assets","exact assets native feature")
                    suffix=["geometry::r89_pcd_export_controls::r89_pcd_export_raw_existing_import_and_scene","--","--exact","--test-threads=1","--show-output"]if kind=="healthy"else["--no-run","--message-format=json"]
                    need(argv[-len(suffix):]==suffix,"exact scoped raw command")
                    if kind=="healthy":v=g["native"](b,e,c,"raw-old","old")
                    else:
                        diag,rendered=missing_observation(rows[n+".stdout"],rows[n+".stderr"],c,"raw");expected.update((n+".diagnostics.json",n+".rendered.stderr"))
                        need(load(rows[n+".diagnostics.json"])==diag and rows[n+".rendered.stderr"]==rendered,"literal complete actual raw JSON/primary/rendered evidence")
                        v=g["native_missing"]("",rendered.decode(),c,"raw")
                    need(load(rows[n+".receipt.json"])==v,"actual raw replay "+n);results[n]=v
                    if kind=="healthy":held.append(v["rows"])
        need(len(results)==12 and j["results"]==results and core[0]==core[1]and all(x==held[0]for x in held),"literal all12 actual native current results and retained old controls")
        expected.update(("projection.json","restoration.json"))
        projection=load(rows["projection.json"]);restored=load(rows["restoration.json"])
        geom=direct(r,CAN,GEOM);graph=direct(r,CAN,GRAPH)
        need(projection==dict(paths={GEOM:dict(original=M(geom),compile=M(geom),healthy=M(geom.removesuffix(DESIRED)),removedDesired=DESIRED.decode()),GRAPH:dict(original=M(graph),compileAndHealthy=M(graph.removesuffix(GRAPH_DESIRED)),removedIndependentDesired=GRAPH_DESIRED.decode())},inverseExact=True,onlyCfgTestRegistrations=True),"only exact two test-only registrations projected")
        orig={GEOM:M(geom),GRAPH:M(graph)}
        need(restored==dict(exact=True,original=orig,restored=orig,clean=True),"exact complete restored bytes")
    elif lane=="node":
        needed=("sourceAndInstalledTwoHealthySixRed","allFourStrictOnlyMissingApi","priorPackageAll70Exact","allEightRawMarkerRowsLiteral","sourceUnchanged","bothCpuAndAssetEntries","oldPublicAndRawMissing")
        need(all(j[k]is True for k in needed),"exact all two Node and four strict modes")
        for n,want in (("node-version","v24.22.3\n"),("npm-version","11.19.1\n"),("typescript-version","Version 6.0.2\n")):
            b,e,c,argv=raw(n,0,False);need(b==want and not e,"exact SDK compiler "+n)
        raw("install",0,False);results={}
        for n in ("source","installed"):
            b,e,c,argv=raw(n,1);need(argv[:3]==["node","--test","--test-reporter=tap"]and argv[-1].endswith("r89-pcd-export.test.mjs"),"actual old Node exact command")
            v=replay_web(g,rows[n+".stdout"],rows[n+".stderr"],c,"old");need(load(rows[n+".receipt.json"])==v,"actual old Node replay "+n);results[n]=v
        need(results["source"]["markers"]==results["installed"]["markers"],"all exact old raw markers")
        for n in ("source-type-Bundler","installed-type-Bundler","source-type-NodeNext","installed-type-NodeNext"):
            b,e,c,argv=raw(n,2);need(argv[0]=="node"and argv[1].endswith("typescript/bin/tsc")and argv[2]=="--project"and argv[-2:]==["--pretty","false"],"actual strict command")
            expected.add(n+".json");cfg=load(rows[n+".json"]);opts=cfg["compilerOptions"];res=n.split("-")[-1]
            need(opts["moduleResolution"]==res and opts["module"]==("ESNext"if res=="Bundler"else"NodeNext")and opts["strict"]is True and opts["noEmit"]is True and opts["skipLibCheck"]is False and opts["types"]==[] and len(cfg["files"])==1 and cfg["files"][0].endswith("r89-pcd-export.types.ts") and (("paths"in opts)==n.startswith("source-")),"all exact strict TS config semantics")
            v=g["types"](b,e,c,"old");need(load(rows[n+".receipt.json"])==v,"actual strict old TS replay "+n);results[n]=v
        expected.update(("prior-package.json","prior-shared-setup-binding.json","fixture-adaptation.json","installed-before.json","installed-after.json"))
        prior=load(rows["prior-package.json"]);before=load(rows["installed-before.json"]);after=load(rows["installed-after.json"])
        need(prior["allExact"]is True and prior["acceptedMainCanonicalIdentityExact"]is True and prior["priorRawMembers"]==94 and before==after==prior["priorPackageFiles"] and len(before)==70 and j["results"]==results,"actual prior canonical all94, installed70 and six results exact")
        sf=direct(r,CAN,"packages/tria-web/test/r89-pcd-export.test.mjs");t=sf
        for x,y in REPLACE:need(t.count(x)==1 and t.count(y)==0,"exact sole installed replacement");t=t.replace(x,y,1)
        need(load(rows["fixture-adaptation.json"])==dict(source=M(sf),installed=M(t),literalReplacements=6,inverseExact=True)and M(t)==p["installedFixture"],"exact six installed route transformations")
    else:
        from run_official import TAR,SELECTED
        b,e,c,argv=raw("node-version",0,False);need(b=="v24.22.3\n"and not e and argv==["node","--version"],"actual pinned official Node")
        b,e,c,argv=raw("oracle",0);v=g["official"](b,e,c)
        need(argv[0]=="node"and argv[1].endswith("scripts/r89-pcd-export-official.mjs")and argv[-1].endswith("/package"),"actual genuine official oracle command")
        expected.add("official-source.json")
        need(load(rows["official-source.json"])==dict(tar=TAR,members=SELECTED,selectionOnly=True)and load(rows["oracle.receipt.json"])==v and j==dict(allExact=True,actualTwoPositiveParserRows=True,noExporterParityClaim=True,noRendererParityClaim=True,tar=TAR,members=SELECTED,receipt=v),"genuine exact two positive official parser rows")
    need(set(rows)==expected,"exact complete owner raw member inventory")
    print(lane+" exact mandatory R89 old scope PASS; "+str(len(rows))+" raw members")
if __name__=="__main__":main()
