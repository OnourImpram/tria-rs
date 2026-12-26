#!/usr/bin/env python3
"""Retain either full, exact independently accepted R62 corrected native map."""
import argparse,hashlib,json
from pathlib import Path
MAP_SHA="1f6ecc71dc92c46e7d932de39158c3d221dbc2fa9d2fd85cf095198bab99d36e"
def H(b):return hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def read(f):return json.loads(f.read_bytes())
def compare(anchors,current,raw):
    data=anchors.read_bytes();need(H(data)==MAP_SHA,"exact accepted prior R62 whole-map anchors")
    a=json.loads(data);c=read(current)
    need(a["schema"]=="tria-r62-retained-corrected-dual-anchor-v1" and a["historicalPairChanged"]==12 and a["historicalPairUnchanged"]==73 and a["crossOriginalControlCount"]==11 and a["crossOriginalChannelChanges"]==3178,"accepted strict same-runner pair provenance")
    need(c["verified"] and c["classification"]=="green" and c["actualExit"]==0 and c["rawFiles"]==85 and c["redTargets"]==0 and c["actualAdapters"]==a["actualAdapters"],"current actual primary and exact native adapter")
    need([c["modes"][str(m)]["rows"] for m in (0,1,2)]==[27,27,31] and c["modes"]["2"]["fallbackDifferingPixels"]>0,"current all actual scope controls")
    for m in (0,1):
        need(c["modes"][str(m)]["classification"]=="guarded_green" and len(c["modes"][str(m)]["targets"])==3 and all(t["old"] is False and t["completeSameWorldExact"] is True for t in c["modes"][str(m)]["targets"]),"all six same-world actual target controls")
    files=list(raw.iterdir());need(all(p.is_file() and not p.is_symlink() and p.suffix==".rgba" for p in files),"actual exact raw files")
    actual={p.name:{"bytes":len(b),"sha256":H(b)} for p in files for b in [p.read_bytes()]}
    need(len(actual)==85 and actual==c["raw"] and all(r["bytes"]==65536 for r in actual.values()),"all85 exact current complete raw rehash")
    maps=a["correctedRawAnchors"]
    need(set(maps)=={"historical_combined_corrected","same_runner_corrected"} and all(set(m)==set(actual) for m in maps.values()),"exact two whole-map inventories")
    diff={k:[n for n in sorted(actual) if actual[n]!=m[n]] for k,m in maps.items()}
    matched=[k for k,v in diff.items() if not v]
    return {"verified":len(matched)==1,"classification":"retained_corrected_whole_map" if len(matched)==1 else "historical_control_drift_unresolved","rawCount":85,"historicalPairChanged":12,"historicalPairUnchanged":73,"matchedAnchor":matched[0] if len(matched)==1 else None,"anchorDifferences":diff,"exactWholeMap":len(matched)==1,"anchorMapSha256":H(data),"currentReceiptSha256":H(current.read_bytes()),"scope":"All primary same-run native controls plus exact equality to one of two complete prior accepted corrected raw maps; no per-file mixing or numerical tolerance; unmatched results require investigation."}
def main():
    p=argparse.ArgumentParser()
    for n in ("anchors","current","raw","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    try:r=compare(a.anchors,a.current,a.raw)
    except Exception as e:r={"verified":False,"error":str(e)}
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
    print(json.dumps(r,sort_keys=True));raise SystemExit(0 if r["verified"] else 1)
if __name__=="__main__":main()
