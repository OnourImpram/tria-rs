#!/usr/bin/env python3
"""Join exact actual OLD and NEW raw GPU proofs, no renderer execution."""
import argparse,hashlib,json
from pathlib import Path
OLD_SHA="77dd0d31d064501aa478cec4491134f94626f64013581fb0061814765e64f14e"
EXPECTED_CHANGED_PHASES=("repeat","camera","params","normal","signed-zero","shift","filtered",
                         "shrink","regrow","cap-repeat","typed-abort","backend-abort",
                         "portable-recovery","final-repeat")
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
    return p.read_bytes()
def validated_receipt(root,p,old):
    blob=read(p)
    if old:assert sha(blob)==OLD_SHA
    r=json.loads(blob)
    assert r["schema"]=="tria-r106-custom-instance-actual-v1" and r["phase"]==("legacy" if old else "desired")
    assert r["targets"]==28 and r["unresolved"]==(28 if old else 0) and r["tier1_controls"]==8
    expected=[dict(mode=mode,first_instance=True,writes=24 if old else 16,bytes=402080 if old else 251104,
                   red=14 if old else 0,reference_bytes=402080) for mode in ("full1","full4")]
    assert r["modes"]==expected
    inv=r["raw"]
    assert len(inv)==336 and {p.name for p in root.iterdir()}==set(inv)
    for name,record in inv.items():
        assert Path(name).name==name and name not in (".","..")
        b=read(root/name);assert record=={"bytes":len(b),"sha256":sha(b)},name
    return r,sha(blob)
def run(old_raw,old_receipt,new_raw,new_receipt):
    old_raw=old_raw.resolve();old_receipt=old_receipt.resolve()
    new_raw=new_raw.resolve();new_receipt=new_receipt.resolve()
    old,oh=validated_receipt(old_raw,old_receipt,True)
    new,nh=validated_receipt(new_raw,new_receipt,False)
    assert set(old["raw"])==set(new["raw"])
    changed={f"{mode}-{phase}-candidate.upload" for mode in ("full1","full4") for phase in EXPECTED_CHANGED_PHASES}
    actual={name for name in old["raw"] if old["raw"][name]!=new["raw"][name]}
    assert actual==changed,(actual^changed)
    for name in old["raw"]:
        if name not in changed:assert read(old_raw/name)==read(new_raw/name),name
        else:assert read(old_raw/name)!=read(new_raw/name),name
    images=[name for name in old["raw"] if name.endswith(".rgba")]
    draws=[name for name in old["raw"] if name.endswith(".draw")]
    assert len(images)==108 and len(draws)==114
    return dict(schema="tria-r106-custom-instance-old-new-v1",oldReceiptSHA256=oh,newReceiptSHA256=nh,raw=336,
                unchanged=308,changedCandidateUploads=sorted(changed),completeRgbaUnchanged=len(images),
                completeDrawRawUnchanged=len(draws),targetDiscrepanciesResolved=28,fullHealthyControls=24,
                tier1Controls=8,scope="actual software Vulkan queue and draw/readback; no physical throughput claim")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("old-raw","old-receipt","new-raw","new-receipt"):p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.old_raw,a.old_receipt,a.new_raw,a.new_receipt),sort_keys=True,indent=2))
