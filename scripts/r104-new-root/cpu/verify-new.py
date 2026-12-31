#!/usr/bin/env python3
"""Strict R104 particle NEW runtime and optional retained literal OLD join."""
import argparse
import hashlib
import json
import pathlib
import re
import struct
import zipfile

B = "af32491d0322505f51a4ea17528c97a077cb59b8"
TREE = "c2e4fdb7c212944e47befcc3dabb931e480b8f4a"
OLD_PATCH = "cc163abc50fb0d6a31454db2b62b6a8361621848528fe08053ea974bbda2199e"
PRODUCT = "9d96c7a3eb0af736c525132ca54024d822d487fcf52cb3d27a262017ea510da9"
OBSERVER = "3014de6dd6596b4a365fbe7bb73d0d8c939cf4c594f3087038ca28b7f0207a33"
NEW_TREE = "1a98cdf91417747ae0c872179d0282f7ca05c7c6"
OLD_ZIP = "e390538d335c52cffbb105959a82ee95388f121f7f5aea488324238c592b6efe"
OLD_RECEIPT = "2534a5e42f59015cccd52be3b15fa6cab4a449649e9557d28703209bd59ea7aa"
FIXTURE = "0b0a6c9914102c6327698235ba3006e356e81b9235a70370c23b7d5f3ae3812d"
CASES = {"sparse": 7, "dense": 8192, "blend": 8195}
WORKERS = {1: 1, 2: 8, 8: 32, 17: 64}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def expect(case, workers):
    n, bands = CASES[case], WORKERS[workers]
    if case != "sparse" and workers > 1:
        return (n,n,n*3,n,n)
    return (0, n*bands, (14 if case == "sparse" else n*3)*bands,
            (4 if workers == 17 else 3) if case == "sparse" else n, 0)

def literal(case):
    black = bytes((0, 0, 0, 255))
    red = bytes((255, 0, 0, 255))
    out = bytearray()
    for y in range(512):
        for x in range(128):
            color = black
            if case == "sparse":
                if x < 2 and y < 2:
                    color = bytes((137, 0, 0, 255))
                elif 4 <= x < 6 and 6 <= y < 10:
                    color = bytes((255,)*4)
            elif y % 4 < 2:
                color = bytes((137,225,137,255)) if case == "blend" and x < 2 and y < 2 else red
            out.extend(color)
    return bytes(out)

def verify_profile(log_path, exit_path, raw_dir):
    log = log_path.read_bytes()
    assert int(exit_path.read_text()) == 0
    s = log.decode()
    assert "test result: ok. 4 passed; 0 failed;" in s
    assert s.count("R104_PARTICLE_POSITIVE_CONTROLS_PASSED") == 1
    assert s.count("R104_PARTICLE_REQUIRED_LITERAL_CONTROLS_PASSED") == 1
    assert "R104_PARTICLE_BAND_INDEX_REQUIRED:" not in s
    assert s.count("R104_PARTICLE_DESIRED_WORK_PASSED") == 1
    assert s.count("R104_PARTICLE_SAFETY_ORDER_DEPTH_PASSED") == 1
    assert s.count("R104_PARTICLE_SAFETY_CAMERA_CAPS_PASSED") == 1
    assert "error[E" not in s
    assert len(re.findall(r"test .*r104_particle_band_positive_controls \.\.\.", s)) == 1
    assert len(re.findall(r"test .*r104_particle_band_required_actual_work \.\.\.", s)) == 1
    rows = {}
    for case, worker, *work in re.findall(
        r"R104_PARTICLE_WORK case=(\w+) workers=(\d+) builds=(\d+) visits=(\d+) transforms=(\d+) nonempty=(\d+) refs=(\d+)", s):
        key = (case, int(worker))
        assert key not in rows
        rows[key] = tuple(map(int,work))
    expected = {(case,w): expect(case,w) for case in CASES for w in WORKERS}
    assert rows == expected, (rows, expected)
    inventory = {}
    expected_names = {f"{case}-w{worker}.{ext}" for case, worker in expected for ext in ("rgba","depth")}
    assert {p.name for p in raw_dir.iterdir()} == expected_names
    depth = struct.pack("<f",1.0)*(128*512)
    for case, worker in expected:
        for ext, gold in [("rgba",literal(case)),("depth",depth)]:
            name = f"{case}-w{worker}.{ext}"
            raw = (raw_dir/name).read_bytes()
            assert raw == gold, name
            inventory[name] = {"bytes":len(raw),"sha256":sha(raw)}
    return dict(log_sha256=sha(log),exit=0,work=[dict(case=c,workers=w,builds=a,visits=b,transforms=t,nonempty=n,refs=r)
                for (c,w),(a,b,t,n,r) in sorted(rows.items())],raw=inventory)

def main():
    p=argparse.ArgumentParser()
    for profile in ("debug","release"):
        for field in ("log","exit","raw"):
            p.add_argument(f"--{profile}-{field}",type=pathlib.Path,required=True)
    p.add_argument("--output",type=pathlib.Path,required=True)
    p.add_argument("--old-zip",type=pathlib.Path)
    a=p.parse_args()
    profiles={k: verify_profile(getattr(a,k+"_log"),getattr(a,k+"_exit"),getattr(a,k+"_raw")) for k in ("debug","release")}
    assert profiles["debug"]["raw"] == profiles["release"]["raw"]
    assert profiles["debug"]["work"] == profiles["release"]["work"]
    prior = None
    if a.old_zip:
        data=a.old_zip.read_bytes()
        assert len(data)==38764 and sha(data)==OLD_ZIP
        with zipfile.ZipFile(a.old_zip) as z:
            assert len(z.namelist())==len(set(z.namelist()))==62 and z.testzip() is None
            assert sha(z.read("strict-receipt.json"))==OLD_RECEIPT
            for profile in ("debug","release"):
                for name in profiles[profile]["raw"]:
                    assert z.read(f"{profile}/raw/{name}")== (getattr(a,profile+"_raw")/name).read_bytes(),name
        prior=dict(zip=OLD_ZIP,receipt=OLD_RECEIPT,raw_byte_comparisons=48)
    a.output.write_text(json.dumps(dict(base=B,tree=TREE,new_tree=NEW_TREE,old_patch=OLD_PATCH,product=PRODUCT,observer=OBSERVER,fixture=FIXTURE,profiles=profiles,prior=prior,status="strict-new-old-join" if prior else "strict-new-current-only"),sort_keys=True,indent=2)+"\n")
    print("R104 particle NEW strict: 2 profiles, 8 green tests, 24 records, 48 exact literal raw files; prior join", bool(prior))

if __name__ == "__main__":
    main()
