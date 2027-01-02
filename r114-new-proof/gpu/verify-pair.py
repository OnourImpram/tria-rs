#!/usr/bin/env python3
"""R114 pure receipt join. The two receipts must first pass the frozen raw guard.
No renderer invocation. Recovery resource expectation is supplemental and
pre-registered before NEW; separate from the original 21 target rows.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

OLD_SHA = "7fb409545c4d52c9fb1cc0b54d9dbfb014f1df6cc306c1dd9091afbc603b981b"
MODES = (("full1", "WebGpuFull", 1), ("full4", "WebGpuFull", 4), ("tier1", "WebGl2Downlevel", 1))
CASES = ("base", "ordinary_shadow", "visible_reference", "hidden_cold", "hidden_warm", "reveal", "reveal_warm", "hidden_again", "shared_cold", "shared_warm", "recovered")
OLD = ((17,16,17,16),(0,0,17,16),(0,0,17,16),(0,0,17,16),(0,0,17,16),(17,16,17,16),(0,0,17,16))
NEW = ((1,0,1,0),(0,0,1,0),(1,1,2,1),(0,0,2,1),(0,0,2,1),(2,1,2,1),(0,0,2,1))
HEALTHY = ((1,0,1,0),(2,0,2,0),(2,1,2,1))
RECOVERY_OLD = (0,0,2,0)
RECOVERY_NEW = (0,0,1,0)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def digest(x):
    assert isinstance(x, str) and re.fullmatch(r"[0-9a-f]{64}", x)
    return x


def verify(old_bytes, new_bytes):
    assert sha(old_bytes) == OLD_SHA
    old, new = json.loads(old_bytes), json.loads(new_bytes)
    expected = {f"{mode}-{case}.rgba" for mode, _, _ in MODES for case in CASES}
    for d, phase, status in ((old, "old", 101), (new, "new", 0)):
        assert set(d) == {"schema", "phase", "exit", "nativeSoftwareOnly", "targetRows", "raw", "modes", "stdoutSha256", "stderrSha256"}
        assert d["schema"] == "tria-r114-custom-caster-residency-v1"
        assert d["phase"] == phase and type(d["exit"]) is int and d["exit"] == status
        assert d["nativeSoftwareOnly"] is True and d["targetRows"] == 21
        assert set(d["raw"]) == expected and len(d["modes"]) == 3
        for value in d["raw"].values():
            digest(value)
        digest(d["stdoutSha256"]); digest(d["stderrSha256"])
    assert old["raw"] == new["raw"]
    resources = []
    for a, b, (mode, tier, samples) in zip(old["modes"], new["modes"], MODES, strict=True):
        for m in (a,b):
            assert set(m) == {"mode", "tier", "samples", "adapter", "rows", "typedExtent"}
            assert (m["mode"], m["tier"], m["samples"]) == (mode,tier,samples)
            assert m["adapter"].startswith(f"R114_CUSTOM_CASTER_ADAPTER mode={mode} tier={tier} samples={samples} AdapterInfo {{")
            assert 'name: "llvmpipe' in m["adapter"] and "device_type: Cpu" in m["adapter"] and "backend: Vulkan" in m["adapter"]
            assert set(m["rows"]) == set(CASES)
            w,h,limit = m["typedExtent"]
            assert type(w) is type(h) is type(limit) is int and w == limit + 1 and h == 1 and limit > 0
        assert a["typedExtent"] == b["typedExtent"]
        for i, case in enumerate(CASES):
            x,y = a["rows"][case],b["rows"][case]
            for row in (x,y):
                assert set(row) == {"resource", "draws", "pipeline", "fnv"}
                assert len(row["resource"]) == len(row["draws"]) == 4
                assert all(type(v) is int and v >= 0 for v in row["resource"] + row["draws"] + [row["pipeline"]])
                assert isinstance(row["fnv"],str) and re.fullmatch(r"[0-9a-f]{16}",row["fnv"])
            assert (x["draws"],x["pipeline"],x["fnv"]) == (y["draws"],y["pipeline"],y["fnv"])
            if i < 3:
                assert tuple(x["resource"]) == tuple(y["resource"]) == HEALTHY[i]
                kind = "retained_healthy"
            elif i < 10:
                assert tuple(x["resource"]) == OLD[i-3] and tuple(y["resource"]) == NEW[i-3]
                kind = "frozen_target"
            else:
                assert tuple(x["resource"]) == RECOVERY_OLD and tuple(y["resource"]) == RECOVERY_NEW
                kind = "supplemental_recovery"
            resources.append({"mode":mode,"case":case,"kind":kind,"old":x["resource"],"new":y["resource"]})
    return {"schema":"tria-r114-custom-caster-pair-v1","oldReceiptSha256":sha(old_bytes),"newReceiptSha256":sha(new_bytes),"nativeSoftwareOnly":True,"rawFramesEqual":33,"drawRowsEqual":33,"pipelineRowsEqual":33,"fnvRowsEqual":33,"typedExtentEqual":3,"frozenCorrectedResources":21,"retainedHealthyResources":9,"supplementalRecoveryResources":3,"resources":resources}


if __name__ == "__main__":
    assert len(sys.argv) == 3
    print(json.dumps(verify(Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]).read_bytes()),sort_keys=True))
