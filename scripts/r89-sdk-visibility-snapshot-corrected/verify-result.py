#!/usr/bin/env python3
"""Mandatory exact corrected visibility native and Web actual hard joins."""
from common import *
p=argparse.ArgumentParser();p.add_argument("--lane",choices=["native","web"],required=True);p.add_argument("--dir",type=Path,required=True)
a=p.parse_args();d=files(a.dir);need(len(d)==34 and load(d["manifest.json"])["files"]=={n:M(b)for n,b in d.items()if n!="manifest.json"},"exact complete34 per-owner actual member inventory and manifest")
need(load(d["summary.json"])==dict(classification="no_gap_observed",lane=a.lane,failedGuards=[]),"exact scoped success")
j=load(d["native-join.json"if a.lane=="native"else"visibility-snapshot-join.json"]);need(j["allExact"],"exact completed owner join")
r=Path.cwd();pins,src=source(r,a.lane=="native");need(load(d["source-pin.json"])==src,"literal current source pin")
m=historical(r,pins);g=guard(r,"scripts/verify-r89-visibility-snapshot.py")
if a.lane=="native":
    need(j["actualTests"]==16 and all(j[k]for k in ("allFourProfiles","oldNativeAllEightRetained","allElevenOldRowsLiteral","all13NewPacketRowsExact","allWideDeepCapsExact","oldOfficialReferenceRetained","priorWholeProviderFailureRetained","sourceUnchanged"))and load(d["old-official-reference.json"])==official_old(r,pins,g,m),"actual native all current and prior controls")
    need(set(j["results"])=={f+"-"+q for f in ("base","assets")for q in ("debug","release")},"exact native four profiles")
    for n,v in j["results"].items():
        replay=g["native_host"](d[n+".stdout"],d[n+".stderr"],int(d[n+".exit"]),"green")
        need(d[n+".exit"]==b"0\n"and replay==v==load(d[n+".receipt.json"]) and v["passed"]==4 and len(v["packets"])==13 and v["controls"]==m["nativeOldControls"],"actual exact complete current native raw "+n)
else:
    need(all(j[k]for k in ("allEightCases","priorExactControls","oldOfficialReferenceRetained","oldScopedNodeSuccess","priorWholeProviderFailureRetained","bothCpuAndAssetEntries","authoredPreorder","externalAncestorsCounted","oneFreshProducer"))and not j["repeatFocusedSourceRuntime"] and j["strictModes"]==["Bundler","NodeNext"]and set(j["strictSource"])=={"Bundler","NodeNext"},"actual current whole source+installed, four strict modes and historical evidence")
    need(load(d["official-old-reference.json"])==official_old(r,pins,g,m),"exact old actual official reuse")
    raw=d["installed-canonical.stdout"];replay=g["node"](raw,0,"green",m["nodeOldResults"]["installed"]);need(replay==load(d["installed.receipt.json"])==j["installed"] and replay["witnesses"]==j["source"]["witnesses"]==g["cases"]("green")and replay["controls"]==m["nodeOldResults"]["source"]["controls"],"exact current installed actual and retained controls")
    for n in ("Bundler","NodeNext"):
        k="source-type-"+n;v=g["types"](d[k+".stdout"],int(d[k+".exit"]),"green")
        need(not d[k+".stderr"]and v==load(d[k+".receipt.json"])==j["strictSource"][n],"exact actual strict focused source "+n)
    suite=a.dir.parent
    for k,n in (("sdkLog","sdk.log"),("consumerLog","npm-consumer.log"),("archive","npm/tria-rs-web-1.0.0.tgz"),("report","npm/web-package-report.json"),("emission","sdk-emission.json")):need(j[k]==M((suite/n).read_bytes()),"one actual fresh producer "+k)
print("R89 "+a.lane+" exact mandatory corrected owner PASS")
