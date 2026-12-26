#!/usr/bin/env python3
"""Require exact whole prior accepted current maps, never old-host tolerance."""
import argparse,hashlib,json
from pathlib import Path
def h(b):return hashlib.sha256(b).hexdigest()
def need(x,m):
    if not x:raise AssertionError(m)
def raw(p):
    need(p.is_dir(),"missing complete raw folder "+str(p))
    files=list(p.iterdir())
    need(all(f.is_file() and not f.is_symlink() and f.suffix==".rgba" for f in files),"exact RGBA paths")
    return {f.name:dict(bytes=len(b),sha256=h(b)) for f in files for b in [f.read_bytes()]}
def main(a):
    b=a.anchor.read_bytes();old=json.loads(b)
    if a.scope=="ssao":
        need(h(b)=="e7ee9c91dce75b03e859e1664b83f040e4eda9e9af083842306a040a847c227f","exact accepted R64 map")
        v=json.loads(a.guard.read_text())
        need(v["verified"] is True and v["scope"]=="gpu" and v["classification"]=="green" and v["rawFiles"]==36
             and v["rowCount"]==36 and v["redModes"]==0 and v["actualExit"]==v["pureExit"]==0,"current actual SSAO primary")
        current=raw(a.root/"raw")
        need(current==v["raw"] and len(current)==36 and set(current)==set(old["raw"]),"all complete actual R64 raw")
        unexpected=[dict(path=n,expected=old["raw"][n],actual=x["sha256"]) for n,x in current.items() if x["sha256"]!=old["raw"][n]]
        result=dict(verified=not unexpected,scope="strict prior accepted corrected whole R64 SSAO map",rawCount=36,
                    exactCount=36-len(unexpected),unexpected=unexpected,priorMapSha256=h(b),guardSha256=h(a.guard.read_bytes()))
    else:
        need(h(b)=="a8c0929b2ef91a1989c1cc19cb13fb3ac199f7528c5896fd4263355b7fb2c84c" and old["priorReceiptSha256"]==
             "ef33007e7c45b846735efddb4c24878d363e3b2a3e76fe7b20f83ace82edb32d","exact previously accepted R63 paired corrected maps")
        roots={"hdr":a.root/"r62-retained/r61-retained/r61-current/hdr-raw","froxel":a.root/"r62-retained/r62-current/raw",
               "taa":a.root/"r63-current/raw"}
        report={}
        for scope,path in roots.items():
            want=old["newRaw"][scope];current=raw(path);need(set(want)==set(current),f"complete prior {scope} paths")
            unexpected=[dict(path=n,expected=want[n],actual=x) for n,x in current.items() if x!=want[n]]
            report[scope]=dict(rawCount=len(want),exactCount=len(want)-len(unexpected),unexpected=unexpected)
        result=dict(verified=all(not r["unexpected"] for r in report.values()),scope="diagnostic strict prior R63 accepted current full maps; does not change any historical guard exit",
                    rawCount=sum(x["rawCount"] for x in report.values()),maps=report,priorMapSha256=h(b))
    a.receipt.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("maps","unexpected")},sort_keys=True))
    return 0 if result["verified"] else 2
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--scope",choices=("ssao","r63-diagnostic"),required=True)
    for n in ("anchor","root","receipt"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--guard",type=Path);raise SystemExit(main(p.parse_args()))
