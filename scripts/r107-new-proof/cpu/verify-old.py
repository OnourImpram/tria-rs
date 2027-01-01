#!/usr/bin/env python3
"""Independent literal oracle and strict OLD/NEW work receipt, no Rust dependency."""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

root = Path(sys.argv[1])
mode = sys.argv[2] if len(sys.argv) > 2 else "old"
assert mode in ("old", "new")
W, H = 128, 512
workers = ((1, 1), (2, 8), (8, 32), (17, 64))
counts = {"sparse": (32, 32), "mask": (9, 9),
          "dense-opaque": (8192, 8192), "dense-blend": (8198, 8195)}

def oracle(case):
    hdr = bytearray(struct.pack("<4f", 0, 0, 0, 1) * (W * H))
    depth = bytearray(struct.pack("<f", 1) * (W * H))
    rgba = bytearray(bytes((0, 0, 0, 255)) * (W * H))
    def encode(x):
        y = 12.92*x if x <= 0.0031308 else 1.055*x**(1/2.4)-0.055
        return int(y*255+0.5)
    def pix(x, y, c=(1, 1, 1, 1), z=.5):
        i = y*W+x
        struct.pack_into("<4f", hdr, 16*i, *c)
        struct.pack_into("<f", depth, 4*i, z)
        rgba[4*i:4*i+4] = bytes((*map(encode, c[:3]), 255))
    if case == "sparse":
        for i in range(32):
            for x in (1, 2):
                pix(x, 509 if i == 31 else 1+16*i)
    elif case == "mask":
        for x in (4, 5): pix(x, 4, (0, 1, 0, 1))
        for s in range(33): pix(48+s, 440, z=s/64)
        for s in range(65): pix(32+s, 128+s, z=.25)
    elif case in ("dense-opaque", "dense-blend"):
        blend = case == "dense-blend"
        for y in range(1, H, 4):
            for x in range(W):
                c = (1, 1, 1, 1)
                if blend:
                    c = (.0625, .625, .25, 1) if y == 1 and x < 2 else (.5, 0, 0, 1)
                pix(x, y, c, 1 if blend else .5)
    else:
        raise AssertionError(case)
    return {"hdr": bytes(hdr), "depth": bytes(depth), "rgba": bytes(rgba)}

gold = {case: oracle(case) for case in counts}
regex = re.compile(r"R107_RAW_LINE_WORK case=([a-z-]+) workers=(\d+) bands=(\d+) builds=(\d+) visits=(\d+) attached=(\d+) cells=(\d+) refs=(\d+) total=(\d+)")
expected = {}
for case,(n,valid) in counts.items():
    for w,b in workers:
        if mode == "new" and case.startswith("dense") and w != 1:
            expected[(case,w)] = (b,n,valid,1,b,valid,n+valid)
        else:
            expected[(case,w)] = (b,0,n*b,0,0,0,n*b)

receipts = []
for profile in ("debug","release"):
    d = root/profile
    log = (d/"combined.log").read_text()
    rc = int((d/"exit").read_text())
    hits = regex.findall(log)
    assert len(hits) == 16, (profile,len(hits))
    observed = {(case,int(w)):tuple(map(int,rest)) for case,w,*rest in hits}
    assert observed == expected, (profile,observed)
    for marker in ("R107_RAW_LINE_SPARSE_OK","R107_RAW_LINE_MASK_OK","R107_RAW_LINE_ALL_LITERAL_OK"):
        assert log.count(marker) == 1, (profile, marker)
    assert "error[E" not in log and "could not compile" not in log
    if mode == "old":
        assert rc == 101 and re.search(r"test result: FAILED\. 2 passed; 1 failed; 0 ignored;",log)
        assert log.count("R107_RAW_LINE_INTENDED_WORK_ONLY") == 1 and log.count("panicked at") == 1
        assert "R107_RAW_LINE_DESIRED_WORK_OK" not in log
    else:
        assert rc == 0 and re.search(r"test result: ok\. 3 passed; 0 failed; 0 ignored;",log)
        assert log.count("R107_RAW_LINE_DESIRED_WORK_OK") == 1
        assert "R107_RAW_LINE_INTENDED_WORK_ONLY" not in log and "panicked at" not in log
    files={f.name for f in d.iterdir() if f.is_file()}
    expected_files={f"{case}-w{w}.{ext}" for case in counts for w,_ in workers for ext in ("hdr","depth","rgba")}
    assert files==expected_files|{"combined.log","exit"}, (profile,files-expected_files)
    for case in counts:
        for w,_ in workers:
            for ext,raw in gold[case].items():
                assert (d/f"{case}-w{w}.{ext}").read_bytes()==raw,(profile,case,w,ext)
    receipts.append({"profile":profile,"exit":rc,"rawFiles":len(expected_files),
                     "observed":[[case,w,*observed[(case,w)]] for case,w in sorted(observed)]})
print(json.dumps({"status":"PASS","mode":mode,"profiles":receipts,
                  "goldSha256":{c:{e:hashlib.sha256(v).hexdigest() for e,v in m.items()} for c,m in gold.items()}},sort_keys=True))
