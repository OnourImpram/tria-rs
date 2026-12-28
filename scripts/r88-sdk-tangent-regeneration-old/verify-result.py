#!/usr/bin/env python3
"""Mandatory complete R88 per-owner actual old manifest and hard result join."""
import argparse
from pathlib import Path
from common import *
p=argparse.ArgumentParser();p.add_argument("--lane",choices=["native","setup","node","official"],required=True);p.add_argument("--dir",type=Path,required=True)
a=p.parse_args();rows=files(a.dir.resolve());manifest=load(rows["manifest.json"]);need(manifest["files"]=={n:M(b)for n,b in rows.items()if n!="manifest.json"},"all exact complete owner raw manifest")
lane=a.lane;classification="no_gap_observed"if lane=="setup"else "official_positive_reference"if lane=="official"else "confirmed_guarded_red"
need(load(rows["summary.json"])==dict(classification=classification,lane=lane,failedGuards=[]),"exact owner summary")
j=load(rows[lane+"-join.json"]);need(j["allExact"],"required actual owner final join")
if lane=="native":
    need(all(j[x]for x in ("compileMissingAllFour","healthyAllFour","allEightNativeMathRowsLiteral","baseAndAssetsBoth","sourceRestored"))and not rows["final-status.txt"]and not rows["restored-status.txt"]and load(rows["native-projection.json"])["inverseExact"]and load(rows["native-projection-restored.json"])["exact"],"actual all four compile-red and four healthy controls and source restoration")
    need(set(j["results"])=={f"{f}-{p}-{k}"for f in ("base","assets")for p in ("debug","release")for k in ("compile","healthy")},"all eight distinct actual results")
    for n,v in j["results"].items():
        need(load(rows[n+".receipt.json"])==v and rows[n+".exit"]==(b"101\n"if n.endswith("-compile")else b"0\n"),"actual exact native receipt and exit "+n)
        if n.endswith("-compile"):need(v["primaryColumns"]==[7,34]and len(v["diagnostics"])==1 and v["diagnostics"][0]["code"]=="E0599","sole expected missing native method")
        else:need(v["passed"]==1 and len(v["controls"])==8 and not v["packets"],"all retained raw chart control rows")
elif lane=="node":
    need(all(j[x]for x in ("sourceAndInstalledTwoHealthySixRed","allFourStrictOnlyMissingApi","priorPackageAll70Exact","sourceUnchanged","bothCpuAndAssetEntries","oldPublicAndRawMissing"))and len(j["results"])==6 and load(rows["installed-before.json"])==load(rows["installed-after.json"]),"source/installed 2+6 and strict four mode raw")
    for n,v in j["results"].items():need(load(rows[n+".receipt.json"])==v and rows[n+".exit"]==(b"1\n"if n in ("source","installed")else b"2\n"),"literal actual old Node or TS receipt and exit "+n)
elif lane=="setup":
    need(j["oneSharedCompilerInstall"]and not j["newBuild"]and not j["newPack"]and j["priorRawMembers"]==98,"one compiler no new build/pack")
elif lane=="official":
    need(all(j[x]for x in ("actualSixPositiveRows","ordinaryIndexedNondegenerateAllUsedOnly","noDegenerateUnusedFallbackParityClaim","noRendererParityClaim"))and len(j["receipt"]["reference"]["rows"])==6 and load(rows["oracle.receipt.json"])==j["receipt"] and rows["oracle.exit"]==b"0\n","genuine six positive-only r188 actual rows")
print(lane+" exact mandatory old scope PASS")
