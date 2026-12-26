#!/usr/bin/env python3
"""R61 archived old/new complete-buffer identity check; no rendering."""
import argparse
import hashlib
import json
from pathlib import Path

OLD_PINS = {
    "cpu":"578bec552a6329890317b166aaf872a3397cd6becbef1acdab5f0ae0c0e265ab",
    "gpu":"057e3f6e3fcf8aeec50e06f1b84ccbf331cf97f7f14a225406e3ece8553ee359",
}
TARGETS = {"reflected-single","reflected-blend","reflected-inactive-nonaffine"}

def need(v, why):
    if not v:
        raise ValueError(why)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def compare(old_raw,new_raw,scope):
    need(sha(old_raw)==OLD_PINS[scope],"exact actual old "+scope+" receipt")
    old=json.loads(old_raw);new=json.loads(new_raw)
    count,targets,rgba,depth=(22,6,72,72) if scope=="cpu" else (66,18,216,0)
    for r,classification,rc in ((old,"red",101),(new,"green",0)):
        need(r["verified"] is True and r["scope"]==scope and r["expected"]==classification and r["exit"]==rc,"both complete actual independent receipts")
        need((len(r["rows"]),r["rgba"],r["depth"])==(count,rgba,depth),"exact actual inventory")
    need(set(old["raw"])==set(new["raw"]) and len(old["raw"])==rgba+depth,"complete old/new raw inventory")
    changed=unchanged=0
    for name,new_row in new["raw"].items():
        mode,case,appearance,variant,ext=name.split(".")
        old_row=old["raw"][name]
        need(new_row["bytes"]==old_row["bytes"]==16384,"exact full raw size")
        if case in TARGETS and variant in ("live","repeat") and ext=="rgba":
            desired=old["raw"][".".join((mode,case,appearance,"desired",ext))]
            need(old_row!=desired and new_row==desired,"exact target live/repeat becomes actual baseline desired "+name)
            changed+=1
        else:
            need(new_row==old_row,"all non-target/reference/depth raw exact "+name)
            unchanged+=1
    need(changed==targets*2 and unchanged==rgba+depth-changed,"exact changed and unchanged file counts")
    for x,y in zip(old["rows"],new["rows"]):
        need(tuple(x[k] for k in ("mode","case","appearance","coverage","contrast"))==tuple(y[k] for k in ("mode","case","appearance","coverage","contrast")),"exact case identity and coverage")
        if x["case"] in TARGETS:
            need((x["desiredDiffering"],x["legacyDiffering"],x["contrast"])==(256,0,256) and (y["desiredDiffering"],y["legacyDiffering"],y["contrast"])==(0,256,256),"exact complete target behavior")
            need(y["centers"]["live"]==y["centers"]["repeat"]==x["centers"]["desired"],"exact target actual center follows old desired")
        else:
            need(x==y,"all positive controls unchanged")
    return {"verified":True,"oldReceiptSha256":sha(old_raw),"newReceiptSha256":sha(new_raw),
            "changedTargetLiveRepeatRgba":changed,"unchangedRaw":unchanged,"totalRaw":rgba+depth,
            "sameReportedAdapter":old["actualAdapters"]==new["actualAdapters"]}

def main():
    p=argparse.ArgumentParser()
    for n in ("old-cpu","new-cpu","old-gpu","new-gpu","out"):
        p.add_argument("--"+n,required=True,type=Path)
    a=p.parse_args()
    try:
        cpu=compare(a.old_cpu.read_bytes(),a.new_cpu.read_bytes(),"cpu")
        gpu=compare(a.old_gpu.read_bytes(),a.new_gpu.read_bytes(),"gpu")
        r={"verified":True,"cpu":cpu,"gpu":gpu,"changedTargetLiveRepeatRgba":48,"unchangedRaw":312,
           "scope":"Exact digest identities of supplied actual independently guarded native old/new buffers only; no timing, physical GPU, browser or arbitrary shape claim."}
    except Exception as e:
        r={"verified":False,"error":str(e)}
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
    print(json.dumps(r,sort_keys=True));raise SystemExit(0 if r["verified"] else 1)

if __name__=="__main__":
    main()
