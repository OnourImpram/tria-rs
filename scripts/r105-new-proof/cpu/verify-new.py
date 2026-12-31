#!/usr/bin/env python3
"""Validate actual NEW debug/release receipts, RGBA/depth gold and optional exact OLD join."""
import argparse
import hashlib
import json
import pathlib
import re
import struct
import zipfile

BASE = "e962137a1b61ae4a4b923966d8e082dcef0f54ac"
TREE = "5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0"
WORKERS = {1: 1, 2: 8, 8: 32, 17: 64}
COUNTS = {"sparse": 5, "mixed": 2, "dense": 8192, "blend": 8194}
DEPTH = struct.pack("<f", 1.0) * (128 * 512)
ROW = re.compile(
    r"R105_SPLAT_WORK case=(sparse|mixed|dense|blend) workers=(\d+) "
    r"projected=(\d+) visits=(\d+) classified=(\d+) refs=(\d+)"
)

def image(case):
    b = bytearray()
    for y in range(512):
        for x in range(128):
            pixel = (0, 0, 0, 255)
            if case == "sparse":
                if (x, y) == (1, 1):
                    pixel = (188, 0, 0, 255)
                elif 3 <= x < 7 and 6 <= y < 10:
                    pixel = (188, 188, 188, 255)
            elif case == "mixed":
                if (x, y) == (17, 63):
                    pixel = (137, 188, 0, 255)
                elif 16 <= x <= 18 and 62 <= y <= 64:
                    pixel = (100 if x == 17 else 88 if y == 63 else 43, 0, 0, 255)
            elif case == "blend" and (x, y) == (1, 1):
                pixel = (137, 188, 99, 255)
            elif x % 2 == 1 and y % 4 == 1:
                pixel = (188, 0, 0, 255)
            b.extend(pixel)
    return bytes(b)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def verify(root, profile):
    p = root/profile
    assert (p/"exit.txt").read_text().strip() == "0"
    log = (p/"test.log").read_text()
    assert log.count("R105_SPLAT_POSITIVE_CONTROLS_PASSED") == 1
    assert log.count("R105_SPLAT_REQUIRED_LITERAL_CONTROLS_PASSED") == 1
    assert "R105_SPLAT_BAND_INDEX_REQUIRED:" not in log
    assert log.count("R105_SPLAT_DESIRED_WORK_PASSED") == 1
    assert re.search(r"test result: ok\. 5 passed; 0 failed;", log)
    assert "panicked at" not in log
    assert not re.search(r"error\[E\d+\]", log)
    for test in (
        "r105_splat_band_membership_stable_clipped_and_crossing",
        "r105_splat_band_budget_and_nonfinite_fallback",
        "r105_splat_band_indexed_ewa_matches_direct_crossing_depth",
    ):
        assert re.search(r"test .*::" + test + r" \.\.\. ok", log), test
    rows = {}
    for case, worker, projected, visits, classified, refs in ROW.findall(log):
        key = (case, int(worker))
        assert key not in rows
        rows[key] = [int(projected), int(visits), int(classified), int(refs)]
    assert len(rows) == 16 and set(rows) == {(c,w) for c in COUNTS for w in WORKERS}
    files = {}
    for (c,w), row in rows.items():
        n = COUNTS[c]
        expected = [n,n,n,n] if c in ("dense","blend") and w != 1 else [n,n*WORKERS[w],0,0]
        assert row == expected, (c,w,row,expected)
        for suffix, data in [("rgba",image(c)),("depth",DEPTH)]:
            name = f"{c}-w{w}.{suffix}"
            actual = (p/"raw"/name).read_bytes()
            assert actual == data, (profile,name,digest(actual),digest(data))
            files[name] = digest(actual)
    assert set(files) == {f.name for f in (p/"raw").iterdir() if f.is_file()}
    return {"work": {f"{k[0]}:{k[1]}":v for k,v in rows.items()}, "raw":files}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("evidence",type=pathlib.Path)
    parser.add_argument("--old-zip",type=pathlib.Path)
    args=parser.parse_args()
    results={p:verify(args.evidence,p) for p in ("debug","release")}
    assert results["debug"] == results["release"]
    receipt={"base":BASE,"tree":TREE,"profiles":results}
    if args.old_zip is not None:
        original=args.old_zip.read_bytes()
        assert len(original)==42314 and digest(original)=="47dc45dc71a2094061403899fd0310f45e50db4ba99eb8148824b9f676589542"
        matched=0
        with zipfile.ZipFile(args.old_zip) as z:
            assert z.testzip() is None
            for profile in ("debug","release"):
                for name in results[profile]["raw"]:
                    assert z.read(f"{profile}/raw/{name}")== (args.evidence/profile/"raw"/name).read_bytes()
                    matched+=1
        assert matched==64
        receipt["exactOldRawMatches"]=matched
        receipt["oldArtifactSha256"]=digest(original)
    print(json.dumps(receipt,sort_keys=True,indent=2))

if __name__ == "__main__":
    main()
