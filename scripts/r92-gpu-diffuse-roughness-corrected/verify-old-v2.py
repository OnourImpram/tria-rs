#!/usr/bin/env python3
"""Bind admitted V2 genuine old raw receipts, never resimulate an old runtime."""
import hashlib
import json
from pathlib import Path
import sys

def need(condition, message):
    if not condition:
        raise AssertionError(message)

def rec(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def strict(data):
    def obj(rows):
        out={}
        for k,v in rows:
            need(k not in out,"duplicate JSON key "+k)
            out[k]=v
        return out
    return json.loads(data,object_pairs_hook=obj,
                      parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))

def load(path, want):
    data=path.read_bytes()
    need(rec(data)==want,"literal admitted archived receipt: "+path.name)
    return strict(data)

def main():
    need(len(sys.argv)==2,"usage: verify-old-v2.py owner")
    owner=Path(sys.argv[1])
    o=strict((owner/"prior-origin.json").read_bytes())
    a=o["r92OldV2"];v1=o["priorR92V1Failure"];off=o["v2OfficialActual"]
    need((a["run"],a["job"],a["artifact"],a["conclusion"],a["crc"],a["manifestRows"])==
         (52478970109,162348715864,18125823714,"success",745,744),"exact admitted old V2 provider origin")
    need(a["archive"]=={"bytes":382799,"sha256":"f190bcb58f0f3fd7b7b0952d84926c4fd43c38854e67c5c8e886508f6caa6e4e"} and
         a["providerLog"]=={"bytes":900485,"sha256":"f4060bebffe3a2dd924f215e407a848cfc92b77e981ab75d3a6d3b0da6a2f376"},
         "immutable actual old ZIP and complete log pins")
    need(a["canonical"]=="d6c2759fecc70320cc7bdc379a10a1a08e05f797" and
         a["helper"]=="bae60b53f01c1d119ab7345e659752534b848c3c","exact old source binding")
    need(v1["provider"]["conclusion"]=="failure" and v1["primaryRaw"]==0 and
         v1["soleHealthyCompileError"]=="E0061" and v1["oldApiCompileExit"]==101 and
         (v1["provider"]["run"],v1["provider"]["job"],v1["provider"]["artifact"])==
         (52476437054,162340445103,18126520868),"V1 failed actual remains failed")
    need((off["run"],off["job"],off["artifact"],off["conclusion"])==
         (52478970109,162348531938,18126089289,"success"),"old V2 official origin")
    need(off["inner"]==o["official"]["priorInner"],"same official source inner")
    p=load(owner/"r92-old-v2-primary.json",a["primary"]);r=load(owner/"r92-old-v2-retained.json",a["retained"])
    current=load(owner/"r90-current-primary.json",o["r90"]["primary"])
    need(a["primary"]=={"bytes":72186,"sha256":"8c0691c1d92f83d0d719a29c320ba5d7f6b6a4fc600f5cc53b4cdb81ac420866"} and
         a["retained"]=={"bytes":59056,"sha256":"80c9c0ed98178a9a210378f82ac3b717b87b9bdfefd4814b6ad677a45d1c71e3"},
         "literal independently admitted old V2 receipt digests")
    need(p["schema"]=="tria-r92-native-gpu-diffuse-roughness-actual-v1" and p["phase"]=="old" and p["compile"]["exit"]==101 and p["runtime"]["exit"]==0 and p["prior"] is None and
         (p["rawCount"],len(p["raw"]),p["rawBytes"],p["oldGapCharts"],p["healthyCharts"],p["groupedCharts"],p["oldNoCallPairs"],p["actualTypedDenials"],p["markerCount"],len(p["primaryMarkers"]))==
         (312,312,5390336,30,6,4,59,0,114,114),"genuine old V2 admission distinct old API absent, healthy runtime")
    need(sum(v["bytes"] for v in p["raw"].values())==5390336 and p["official"]["tar"]==off["inner"],"old actual complete raw byte total and official tar")
    need(r["schema"]=="tria-r92-gpu-selective-retained-actual-v1" and r["actualSoftwareVulkanOnly"] is True and
         (r["r90"]["currentRawLiteral"],r["r90"]["actualTyped"],r["r90"]["markerCount"])==(350,71,129) and
         r["r90"]["allRaw"]==current["raw"] and sum(v["bytes"] for v in r["r90"]["allRaw"].values())==5734400,
         "old V2 genuine adjacent R90 actual full raw exactly historical")
    need((r["r91"]["primaryRaw"],r["r91"]["retainedR55Raw"],r["r91"]["retainedR55Private"])==(272,72,3),
         "historical R91/R55 retained only")
    old_origin=dict(o)
    for k in ("r92OldV2","v2OfficialActual"):
        del old_origin[k]
    old_origin["official"]=dict(old_origin["official"],currentSharedArtifact="r92-official-three-188")
    need(r["origin"]==rec((json.dumps(old_origin,indent=2)+"\n").encode()),
         "old retained receipt exact prior-origin source bytes, no retrospective relabel")
    print(json.dumps({"status":"R92_GPU_ADMITTED_OLD_V2_LITERAL_RECEIPTS","oldProvider":a,
         "oldPrimaryRaw":312,"oldNoCallPairs":59,"oldActualTyped":0,"oldAdjacentR90":350,"oldV1FailurePreserved":True,
         "newRuntime":False,"historicalR91Raw":272,"historicalR55Raw":72},sort_keys=True,indent=2))

if __name__=="__main__":
    main()
