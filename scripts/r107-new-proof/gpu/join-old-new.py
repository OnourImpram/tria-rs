#!/usr/bin/env python3
"""Join the exact admitted R107 OLD raw and fresh actual NEW raw."""
import argparse,hashlib,json
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
PHASES=("repeat-empty","repeat","recolor","jitter-change","camera-repeat","camera-no-query","repeat-cull","typed-repeat","portable-recovery","repeat-shrink","final-repeat")
def need(ok,msg):
    if not ok:raise AssertionError(msg)
def read(p):
    need(p.is_file()and not p.is_symlink()and p.resolve()==p,"regular raw file "+str(p));return p.read_bytes()
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--old",type=Path,required=True);ap.add_argument("--new",type=Path,required=True);a=ap.parse_args()
    o,n=a.old.resolve(),a.new.resolve()
    old_bytes=read(o/"independent-receipt.json");new_bytes=read(n/"independent-receipt.json")
    need(H(old_bytes)=="a06a93d00a11b5191e9d1224c259753cc8bc9148647a25b9212fb5cbf963ae06","admitted actual old strict receipt")
    old,new=json.loads(old_bytes),json.loads(new_bytes)
    need(old["schema"]==new["schema"]=="tria-r107-cluster-cell-strict-v1" and old["phase"]=="legacy" and new["phase"]=="desired" and old["red"]==22 and new["red"]==0 and old["tier1Controls"]==new["tier1Controls"]==12,"actual phase identity and all controls")
    need(old["modes"]==[dict(mode=m,calls=25,bytes=387344,red=11)for m in("full1","full4")]and new["modes"]==[dict(mode=m,calls=14,bytes=221344,red=0)for m in("full1","full4")],"exact actual mode results")
    need(set(old["raw"])==set(new["raw"]) and len(old["raw"])==450,"complete joined raw paths")
    want={f"{m}-{p}-candidate.cells"for m in("full1","full4")for p in PHASES};changed=set();joined={}
    for root in (o,n):need({p.name for p in (root/"raw").iterdir()}==set(old["raw"]),"exact actual raw inventory")
    for name in sorted(old["raw"]):
        a0,b=read(o/"raw"/name),read(n/"raw"/name)
        for payload,receipt in ((a0,old["raw"][name]),(b,new["raw"][name])):need(dict(bytes=len(payload),sha256=H(payload))==receipt,"actual literal raw receipt "+name)
        if a0!=b:
            need(name in want and len(a0)>0 and b==b"","only intended dropped redundant cell packet");changed.add(name)
        joined[name]=dict(old=old["raw"][name],new=new["raw"][name])
    need(changed==want and len(changed)==22,"exact 22 changed cell packet payloads and 428 unchanged")
    print(json.dumps(dict(schema="tria-r107-cell-actual-old-new-join-v1",oldReceiptSha256=H(old_bytes),newReceiptSha256=H(new_bytes),changed=sorted(changed),unchanged=428,raw=joined,physicalGpuClaim=False),sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
