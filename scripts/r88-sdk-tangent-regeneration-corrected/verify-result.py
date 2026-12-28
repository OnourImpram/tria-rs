#!/usr/bin/env python3
"""Required actual R88 SDK native and Web owner complete raw manifest joins."""
from common import *
p=argparse.ArgumentParser();p.add_argument("--lane",choices=["native","web"],required=True);p.add_argument("--dir",type=Path,required=True)
a=p.parse_args();d=files(a.dir);need(len(d)==(33 if a.lane=="native"else 34) and load(d["manifest.json"])["files"]=={n:M(b)for n,b in d.items()if n!="manifest.json"},"exact complete actual owner member inventory and manifest")
need(load(d["summary.json"])==dict(classification="no_gap_observed",lane=a.lane,failedGuards=[]),"exact scoped success")
j=load(d["native-join.json"if a.lane=="native"else"tangent-regeneration-join.json"]);need(j["allExact"],"exact actual owner join")
if a.lane=="native":
    need(j["actualPassed"]==16 and all(j[k]for k in ("baseAndAssetsBoth","allOldNativeRawExact","allEightOldChartRowsLiteral","oldControlExact","sourceRestored","priorWholeProviderFailureRetained")) and len(j["actualFourProfiles"])==4 and all(x["passed"]==4 and len(x["controls"])==len(x["packets"])==8 for x in j["actualFourProfiles"].values()),"actual native all four current profiles and retained old rows")
else:
    need(all(j[k]for k in ("allEightCases","priorExactControls","oldOfficialReferenceRetained","oldScopedNodeSuccess","priorWholeProviderFailureRetained","bothCpuAndAssetEntries","sameGeometryId","storedStaticTangentsOnly","oneFreshProducer"))and not j["repeatFocusedSourceRuntime"] and j["strictModes"]==["Bundler","NodeNext"] and set(j["strictSource"])=={"Bundler","NodeNext"},"actual current source/installed, four strict modes and historical evidence")
print("R88 "+a.lane+" exact mandatory corrected owner PASS")
