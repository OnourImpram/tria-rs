#!/usr/bin/env python3
"""Mandatory complete R89 per-owner actual old manifest and hard result join."""
import argparse
from pathlib import Path
from common import *
p=argparse.ArgumentParser();p.add_argument("--lane",choices=["native","setup","node","official"],required=True);p.add_argument("--dir",type=Path,required=True)
a=p.parse_args();rows=files(a.dir.resolve());manifest=load(rows["manifest.json"]);need(manifest["files"]=={n:M(b)for n,b in rows.items()if n!="manifest.json"},"all exact complete owner raw manifest")
lane=a.lane;classification="no_gap_observed"if lane=="setup"else "official_positive_reference"if lane=="official"else "confirmed_guarded_red"
need(load(rows["summary.json"])==dict(classification=classification,lane=lane,failedGuards=[]),"exact owner summary")
j=load(rows[lane+"-join.json"]);need(j["allExact"],"required actual owner final join")
g=guard(Path.cwd(),"scripts/verify-r89-visibility-snapshot.py")
if lane=="native":
    need(all(j[x]for x in ("compileMissingAllFour","healthyAllFour","allElevenNativeControlRowsLiteral","baseAndAssetsBoth","sourceRestored","compileOnlyOtherDesiredProjection","healthyBothDesiredOnlyProjection","allHealthyRegistrationsRetained"))and not rows["final-status.txt"]and not rows["restored-status.txt"]and load(rows["native-projection.json"])["inverseExact"]and load(rows["native-projection-restored.json"])["exact"],"actual all four compile-red and four healthy controls and source restoration")
    proj=load(rows["native-projection.json"]);restored=load(rows["native-projection-restored.json"])
    need(proj["compileProjection"]==["pcd"]and proj["healthyProjection"]==["pcd","sdk"]and proj["compileRetainsSdkDesired"]and proj["allHealthyRegistrationsRetained"]and proj["onlyDesiredModules"]and proj["inverseExact"]and set(proj["owners"])=={"sdk","pcd"},"exact reciprocal owner projections")
    need(restored["clean"]and restored["original"]==restored["restored"]=={q["path"]:q["original"]for q in proj["owners"].values()}and all(q["inverseExact"]and q["onlyDesiredRegistration"]for q in proj["owners"].values()),"both exact restored native source bytes")
    cp=load(rows["compile-projection-status.json"]);hp=load(rows["healthy-projection-status.json"])
    need(cp["onlyOtherDesired"]and cp["status"]==" M crates/tria-wasm/src/geometry.rs\n"and cp["sdkOriginal"]==proj["owners"]["sdk"]["original"]and cp["pcdProjected"]==proj["owners"]["pcd"]["projected"],"actual compile scope other-only")
    need(hp["bothDesiredOnly"]and hp["status"]==" M crates/tria-wasm/src/geometry.rs\n M crates/tria-wasm/src/graph.rs\n"and hp["sdkProjected"]==proj["owners"]["sdk"]["projected"]and hp["pcdProjected"]==proj["owners"]["pcd"]["projected"],"actual healthy scope both desired-only")
    need(set(j["results"])=={f"{f}-{p}-{k}"for f in ("base","assets")for p in ("debug","release")for k in ("compile","healthy")},"all eight distinct actual results")
    for n,v in j["results"].items():
        need(load(rows[n+".receipt.json"])==v and rows[n+".exit"]==(b"101\n"if n.endswith("-compile")else b"0\n"),"actual exact native receipt and exit "+n)
        b,e,c=rows[n+".stdout"],rows[n+".stderr"],int(rows[n+".exit"])
        if n.endswith("-compile"):
            replay=g["native_compile"](b,e,c);replay.update(primaryColumns=[7,31])
            need(v["primaryColumns"]==[7,31]and len(v["diagnostics"])==1 and v["diagnostics"][0]["code"]=="E0599","sole expected missing native method")
        else:
            replay=g["native_host"](b,e,c,"red")
            need(v["passed"]==1 and len(v["controls"])==11 and not v["packets"],"all retained authored visibility control rows")
        replay.update(exitSha256=H(rows[n+".exit"]));need(replay==v,"exact independent hard raw native replay "+n)
elif lane=="node":
    need(all(j[x]for x in ("sourceAndInstalledTwoHealthySixRed","allFourStrictOnlyMissingApi","priorPackageAll70Exact","sourceUnchanged","bothCpuAndAssetEntries","oldPublicAndRawMissing"))and len(j["results"])==6 and load(rows["installed-before.json"])==load(rows["installed-after.json"]),"source/installed 2+6 and strict four mode raw")
    for n,v in j["results"].items():
        need(load(rows[n+".receipt.json"])==v and rows[n+".exit"]==(b"1\n"if n in ("source","installed")else b"2\n"),"literal actual old Node or TS receipt and exit "+n)
        b,e,c=rows[n+".stdout"],rows[n+".stderr"],int(rows[n+".exit"]);need(not e,"actual empty scoped stderr")
        replay=g["node"](b,c,"red")if n in ("source","installed")else g["types"](b,c,"red")
        replay.update(exitSha256=H(rows[n+".exit"]),stderrBytes=len(e),stderrSha256=H(e));need(replay==v,"exact independent hard raw source/installed TypeScript replay "+n)
    need(j["results"]["source"]["witnesses"]==j["results"]["installed"]["witnesses"]and j["results"]["source"]["controls"]==j["results"]["installed"]["controls"],"same all eight actual old raw source and installed markers")
elif lane=="setup":
    need(j["oneSharedCompilerInstall"]and not j["newBuild"]and not j["newPack"]and j["priorRawMembers"]==94,"one compiler no new build/pack")
    v=load(rows["prior-fresh-verified.json"]);need(v["allExact"]and v["acceptedMainCanonicalIdentityExact"]and v["priorRawMembers"]==94 and len(v["priorPackageFiles"])==70 and not v["newWebBuild"]and not v["newPack"]and v["priorIndependentReceipt"]==j["priorIndependentReceipt"],"exact shared old prior proof join")
    for n,b in (("node-version",b"v24.22.3\n"),("npm-version",b"11.19.1\n"),("typescript-version",b"Version 6.0.2\n")):
        need(rows[n+".stdout"]==b and not rows[n+".stderr"]and rows[n+".exit"]==b"0\n","actual pinned tool "+n)

elif lane=="official":
    need(all(j[x]for x in ("actualElevenPositiveRows","ordinaryAuthoredHierarchyOnly","noCapOrSameParentOrderParityClaim","noRendererParityClaim"))and len(j["receipt"]["reference"]["rows"])==11 and load(rows["oracle.receipt.json"])==j["receipt"] and rows["oracle.exit"]==b"0\n","genuine eleven positive-only r188 actual rows")
    need(not rows["oracle.stderr"]and g["official"](rows["oracle.stdout"],int(rows["oracle.exit"]))==j["receipt"]and load(rows["official-tar.json"])==j["tar"],"exact hard genuine official raw replay")
print(lane+" exact mandatory old scope PASS")
