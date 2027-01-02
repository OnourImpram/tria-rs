#!/usr/bin/env python3
"""Join two actual guarded R112 receipts; no runtime or provider action."""
import hashlib
import json
import sys
from pathlib import Path

old_path, new_path = map(Path, sys.argv[1:])
old_raw, new_raw = old_path.read_bytes(), new_path.read_bytes()
sha = lambda b: hashlib.sha256(b).hexdigest()
assert sha(old_raw) == "52db9442176d1df8a7232ea763a69688c294e2208add8b626af5dae70921df19"
old, new = json.loads(old_raw), json.loads(new_raw)
for x, phase, code, old_targets in ((old,"old",101,16),(new,"new",0,0)):
    assert x["phase"] == phase and x["exit"] == code
    assert x["native_software_only"] is True and x["targets"] == 16
    assert x["expected_old_visible"] == old_targets and x["healthy_rows"] == 48
    assert x["typed_denials"] == 2 and len(x["rows"]) == 8
tiers=("WebGpuFull","WebGl2Downlevel")
modes=("plain-alpha","plain-additive","textured-alpha","textured-additive")
order=[(tier,mode) for tier in tiers for mode in modes]
names={"blank","positive-left","positive-right","zero","minus-zero","negative","mixed","recovery"}
target=healthy=cpu=0
for a,b,(tier,mode) in zip(old["rows"],new["rows"],order,strict=True):
    assert (a["tier"],a["mode"]) == (b["tier"],b["mode"]) == (tier,mode)
    # Adapter names include LLVM/Mesa versions; guard verifies actual tier/backend
    # on both runs. Do not require identical driver version across separate hosts.
    for q in (a,b):
        assert f"tier={tier} AdapterInfo" in q["adapter"]
        assert 'name: "llvmpipe' in q["adapter"] and "device_type: Cpu" in q["adapter"] and "backend: Vulkan" in q["adapter"]
        assert set(q["rows"]) == names
    for n in names:
        x,y=a["rows"][n],b["rows"][n]
        assert len(x)==len(y)==8
        assert tuple(x[i] for i in (0,1,4,5,6))==tuple(y[i] for i in (0,1,4,5,6))
        cpu+=1
        if n=="negative":
            assert x[2]>0 and y==b["rows"]["blank"]
            assert x[3]==y[3]==0 and x[7]!=y[7]
            target+=1
        elif n=="mixed":
            assert x[2]>0 and y==b["rows"]["positive-right"]
            assert x[3]==y[3] and x[7]!=y[7]
            target+=1
        else:
            assert x==y
            healthy+=1
assert (target,healthy,cpu)==(16,48,64)
print(json.dumps({"schema":"tria-r112-native-particle-size-old-new-v1","phase":"pair","oldReceiptSha256":sha(old_raw),"newReceiptSha256":sha(new_raw),"targetGpuCorrected":target,"healthyLiteralRows":healthy,"cpuLiteralRows":cpu,"typedDenialsRetained":2,"softwareTiers":list(tiers),"scope":"actual guarded native CPU/Vulkan llvmpipe receipts; no physical GPU or browser claim"},sort_keys=True))
