#!/usr/bin/env python3
"""Retain accepted R61 same-runner corrected HDR complete raw pixels exactly."""
import argparse,hashlib,json
from pathlib import Path
MAP_SHA="3ca84e428224a5fb0a6cae81dc50bd641b28ea7297aede8a4a07b54c2643e826"
PAIR_SHA="a405d9bf15813d229c73a0a961db7b69bc4ac0b1b749473f9fb0369b560bad0f"
def H(b):return hashlib.sha256(b).hexdigest()
def need(v,msg):
    if not v:raise ValueError(msg)
def compare(history,current,raw):
    old_bytes=history.read_bytes();need(H(old_bytes)==MAP_SHA,"exact accepted paired corrected HDR map")
    old=json.loads(old_bytes);now_bytes=current.read_bytes();now=json.loads(now_bytes)
    need(old["schema"]=="tria-r61-accepted-paired-corrected-hdr-raw-map-v1" and old["accepted_pair"]["archive_sha256"]==PAIR_SHA and old["accepted_pair"]["old_new_exact_changed"]==42 and old["accepted_pair"]["old_new_exact_unchanged"]==152,"accepted strict old/red new/green paired provenance")
    need(now["schema"]=="tria-r61-native-offaxis-hdr-subviews-independent-v1" and now["backend"]=="gpu" and now["phase"]=="corrected" and now["classification"]=="confirmed_offaxis_profile_applied" and now["exit"]==0 and now["raw_count"]==194,"actual current complete strict primary HDR receipt")
    need(set(now["modes"])=={"full1","full4"} and all(x=={"desired":20,"controls":16,"gaps":0,"rgba_files":97,"depth_files":0} for x in now["modes"].values()),"actual all40 current targets and32 controls")
    files=list(raw.iterdir());need(all(p.is_file() and not p.is_symlink() and p.suffix==".rgba" for p in files),"exact actual raw path type")
    actual={p.name:{"bytes":len(b),"sha256":H(b)} for p in files for b in [p.read_bytes()]}
    need(len(actual)==194 and actual.keys()==old["raw"].keys()==now["raw_sha256"].keys() and {n:v["sha256"] for n,v in actual.items()}==now["raw_sha256"],"all actual same-run raw sizes and SHA rederive")
    changed=sorted(n for n in actual if actual[n]!=old["raw"][n])
    exact=not changed and now["adapters"]==old["actual_adapters"]
    return {"schema":"tria-r61-hdr-retained-corrected-exact-v1","verified":exact,"backend":"gpu","accepted_paired_archive_sha256":PAIR_SHA,
            "accepted_corrected_map_sha256":MAP_SHA,"current_guard_sha256":H(now_bytes),"raw_count":194,
            "changed_rgba_count":len(changed),"unchanged_rgba_count":194-len(changed),"sameReportedAdapter":now["adapters"]==old["actual_adapters"],
            "changed":changed,"changed_digests":{n:{"accepted":old["raw"][n],"current":actual[n]} for n in changed},
            "scope":"Actual current primary off-axis HDR same-backend exact controls, exact retained corrected pixels from accepted prior paired native witness. Historical raw drift is a failure, not a waiver."}
def main():
    p=argparse.ArgumentParser()
    for n in ("baseline","current","raw","receipt"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    try:r=compare(a.baseline,a.current,a.raw)
    except Exception as e:r={"verified":False,"error":str(e)}
    a.receipt.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
    print(json.dumps(r,sort_keys=True))
    raise SystemExit(0 if r.get("verified") else 1)
if __name__=="__main__":main()
