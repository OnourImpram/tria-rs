#!/usr/bin/env python3
"""Pure actual OLD to NEW R113 raw channel join; no GPU runtime."""
import hashlib
import json
import sys
from pathlib import Path

old_path, channels_path, new_path, raw_path = map(Path, sys.argv[1:])
sha = lambda b: hashlib.sha256(b).hexdigest()
old_raw, channels_raw, new_raw = (p.read_bytes() for p in (old_path, channels_path, new_path))
assert sha(old_raw) == "27305315e2c7b6106628288768fdeebc5ce3c37da0cf53de42cf91e64c9b4982"
assert sha(channels_raw) == "9b0dc96ca8c937744e756eb5776721a7c0d2f954c31dc061231b25bbd757221b"
old, pins, new = (json.loads(b) for b in (old_raw, channels_raw, new_raw))
assert pins["oldReceiptSha256"] == sha(old_raw)
assert pins["oldArtifactSha256"] == "bc7849ad0040e94f2f1256266dc226a66b72447dfacfaf841df3392d65f49bd3"
assert pins["schema"] == "tria-r113-actual-old-channel-pins-v1"
for x, phase, code, bad in ((old, "old", 101, 16), (new, "new", 0, 0)):
    assert x["schema"] == "tria-r113-particle-additive-alpha-v1"
    assert x["phase"] == phase and x["exit"] == code and x["bad"] == bad
    assert x["targets"] == 16 and x["nativeSoftwareOnly"] is True
    assert len(x["raw"]) == 168 and len(x["rows"]) == 24
assert set(old["raw"]) == set(new["raw"]) == set(pins["raw"])
assert {p.name for p in raw_path.iterdir()} == set(new["raw"])
assert all(p.is_file() and not p.is_symlink() for p in raw_path.iterdir())
for a,b in zip(old["rows"], new["rows"], strict=True):
    assert all(a[k] == b[k] for k in ("tier","mode","clear","backend","hdr","positive"))
    assert b["additiveDiff"] == b["mixedDiff"] == 0
    assert b["hdr"] == "Rgba16Float"  # actual OLD both observed this format
target = unchanged = all_rgb = cpu = 0
for name, o in pins["raw"].items():
    assert o["rgba"] == old["raw"][name]
    data = (raw_path/name).read_bytes()
    assert len(data) == 16384 and sha(data) == new["raw"][name]
    assert sha(b"".join(data[i:i+3] for i in range(0,len(data),4))) == o["rgb"]
    all_rgb += 1
    tier,mode,clear,case,backend = name.removesuffix(".rgba").split("-")
    assert tier in ("WebGpuFull","WebGl2Downlevel") and mode in ("plain","textured")
    assert clear in ("opaque","transparent","partial")
    assert case in ("blank","ordinary","ordinary2","additive","mixed","zero","recovery")
    assert backend in ("cpu","gpu")
    if backend == "cpu":
        cpu += 1
    if backend == "gpu" and clear != "opaque" and case in ("additive","mixed"):
        ref = "blank" if case == "additive" else "ordinary"
        expected = pins["raw"][f"{tier}-{mode}-{clear}-{ref}-gpu.rgba"]["alpha"]
        assert o["alpha"] != expected and sha(data[3::4]) == expected
        assert new["raw"][name] != old["raw"][name]
        target += 1
    else:
        assert new["raw"][name] == old["raw"][name]
        unchanged += 1
assert (target,unchanged,all_rgb,cpu) == (16,152,168,84)
print(json.dumps({"schema":"tria-r113-particle-additive-alpha-pair-v1","oldReceiptSha256":sha(old_raw),
                  "oldChannelsSha256":sha(channels_raw),"newReceiptSha256":sha(new_raw),
                  "correctedAlphaFrames":target,"literalHealthyFrames":unchanged,"literalRgbFrames":all_rgb,
                  "literalCpuFrames":cpu,"scope":"same actual native software Vulkan tiers; no physical or browser claim"},sort_keys=True))
