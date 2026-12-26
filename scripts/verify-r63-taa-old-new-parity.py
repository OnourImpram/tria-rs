#!/usr/bin/env python3
"""R63 strict actual old/new full raw inventory parity, no rendering."""
import argparse,hashlib,json
from pathlib import Path
OLD_SHA="2db53353c9318ff02e74fddaf04f9693435ce77876263d52b595a8279f3e223f"
def H(b):return hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def compare(old,current,raw):
    b=old.read_bytes();need(H(b)==OLD_SHA,"exact actual admitted R63 baseline guard")
    a=json.loads(b);v=json.loads(current.read_bytes())
    for r,phase,exit,red in ((a,"red",101,8),(v,"green",0,0)):
        need(r["verified"] and (r["classification"],r["actualExit"],r["pureExit"],r["redTargets"],r["rawFiles"])==(phase,exit,0,red,144),"complete actual "+phase+" primary guard")
        need([(s["mode"],s["width"]) for s in r["scopes"]]==[(m,w) for m in range(3) for w in (1,2)],"all six actual controlled scopes")
    need(a["actualAdapters"]==v["actualAdapters"],"exact same reported native adapter modes")
    files=list(raw.iterdir());need(all(p.is_file() and not p.is_symlink() and p.suffix==".rgba" for p in files),"actual exact regular RGBA paths")
    actual={p.name:{"bytes":len(b),"sha256":H(b)} for p in files for b in [p.read_bytes()]}
    need(len(actual)==144 and actual==v["raw"] and set(actual)==set(a["raw"]) and all(x["bytes"]==65536 for x in actual.values()),"all144 actual full RGBA rehash")
    target={f"mode{m}-width{w}-{kind}-warm{suffix}.rgba" for m in (0,1) for w in (1,2) for kind in ("far","near") for suffix in ("","-repeat")}
    changed={n for n in actual if actual[n]!=a["raw"][n]}
    for n in target:
        cold=n.split("-")[0]+"-"+n.split("-")[1]+"-cold.rgba"
        need(actual[n]==actual[cold] and a["raw"][n]!=a["raw"][cold],"every native invalid-depth target/repeat exact corrected cold and old noncold")
    return {"verified":changed==target,"rawCount":144,"requiredChangedRgba":len(target),"actualChangedRgba":len(changed),"unchangedRgba":144-len(changed),"expectedChanged":sorted(target),"unexpectedChanged":sorted(changed-target),"missingExpected":sorted(target-changed),"oldReceiptSha256":OLD_SHA,"newReceiptSha256":H(current.read_bytes()),"sameReportedAdapter":True,"scope":"Exact complete historical old red/new green raw parity: only 8 target warm buffers and 8 exact repeats may change, all128 other buffers must remain byte identical; no historical drift waiver."}
def main():
    p=argparse.ArgumentParser()
    for n in ("old","current","raw","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    try:r=compare(a.old,a.current,a.raw)
    except Exception as e:r={"verified":False,"error":str(e)}
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
    print(json.dumps(r,sort_keys=True));raise SystemExit(0 if r["verified"] else 1)
if __name__=="__main__":main()
