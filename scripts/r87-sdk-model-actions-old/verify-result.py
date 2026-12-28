#!/usr/bin/env python3
"""Mandatory complete per-owner old proof manifest and derived result hard join."""
import argparse
from pathlib import Path
from common import *
p=argparse.ArgumentParser();p.add_argument("--lane",choices=["native","setup","node","official"],required=True);p.add_argument("--dir",type=Path,required=True)
a=p.parse_args();rows=files(a.dir.resolve());manifest=load(rows["manifest.json"]);need(manifest["files"]=={n:M(b)for n,b in rows.items()if n!="manifest.json"},"all exact complete owner raw manifest")
lane=a.lane;classification="no_gap_observed"if lane=="setup"else "official_positive_reference"if lane=="official"else "confirmed_guarded_red"
need(load(rows["summary.json"])==dict(classification=classification,lane=lane,failedGuards=[]),"exact owner summary")
j=load(rows[lane+"-join.json"]);need(j["allExact"],"required actual owner final join")
if lane=="native":
    need(all(j[x]for x in ("assetsCompileMissingBoth","assetHealthyBoth","noassetHealthyBoth","assetOnlyNativeModule","sourceRestored")) and not rows["final-status.txt"] and not rows["restored-status.txt"] and load(rows["native-projection.json"])["inverseExact"] and load(rows["native-projection-restored.json"])["exact"],"actual old native complete six selected controls and restoration")
    need(set(j["results"])=={f"assets-{p}-{k}"for p in ("debug","release")for k in ("compile","healthy")}|{f"base-{p}-healthy"for p in ("debug","release")},"all six distinct raw results")
elif lane=="node":
    need(all(j[x]for x in ("sourceAndInstalledTwoHealthySixRed","allFourStrictOnlyMissingApi","priorPackageAll70Exact","sourceUnchanged","assetEntryOnly","baseAssetsAbsent"))and len(j["results"])==6 and load(rows["installed-before.json"])==load(rows["installed-after.json"]),"source/installed 2+6 and strict four mode raw")
elif lane=="setup":
    need(j["oneSharedCompilerInstall"]and not j["newBuild"]and not j["newPack"]and j["priorRawMembers"]==124,"one compiler no build/pack")
elif lane=="official":
    need(all(j[x]for x in ("actualFourPositiveRows","ordinaryNormalizedCrossfadeOnly","noInterruptedStopParityClaim","noRendererParityClaim"))and len(j["receipt"]["reference"]["rows"])==4,"genuine r188 actual positive-only")
print(lane+" exact mandatory old scope PASS")
