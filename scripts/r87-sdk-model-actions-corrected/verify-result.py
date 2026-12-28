#!/usr/bin/env python3
"""Mandatory actual R87 SDK native/Web owner hard manifest join."""
from common import *
p=argparse.ArgumentParser();p.add_argument("--lane",choices=["native","web"],required=True);p.add_argument("--dir",type=Path,required=True)
a=p.parse_args();d=files(a.dir);need(load(d["manifest.json"])["files"]=={n:M(b)for n,b in d.items()if n!="manifest.json"},"complete actual owner raw manifest")
need(load(d["summary.json"])==dict(classification="no_gap_observed",lane=a.lane,failedGuards=[]),"exact scoped success")
j=load(d["native-join.json"if a.lane=="native"else"model-actions-join.json"]);need(j["allExact"],"exact actual owner join")
if a.lane=="native":
    need(j["actualPassed"]==8 and j["assetActualBoth"]and j["baseRetainedBoth"]and j["allOldNativeRawExact"] and j["oldControlExact"]and j["sourceRestored"]and j["assetOnly"],"actual four native profile controls")
else:
    need(all(j[x]for x in ("allEightCases","priorExactControls","oldOfficialReferenceRetained","oldScopedNodeSuccess","assetOnly","storedFadeWeightsNotEffectiveInfluence","oneFreshProducer")) and j["rawPacketWords"]==10 and not j["repeatFocusedSourceRuntime"] and j["strictModes"]==["Bundler","NodeNext"],"exact actual source/installed old raw and four TS modes")
print("R87 "+a.lane+" exact mandatory corrected owner PASS")
