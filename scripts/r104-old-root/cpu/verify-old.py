#!/usr/bin/env python3
"""Strict R104 particle OLD runtime log and literal RGBA/depth verification."""
import argparse
import hashlib
import json
import pathlib
import re
import struct

B = "af32491d0322505f51a4ea17528c97a077cb59b8"
TREE = "c2e4fdb7c212944e47befcc3dabb931e480b8f4a"
PATCH = "cc163abc50fb0d6a31454db2b62b6a8361621848528fe08053ea974bbda2199e"
FIXTURE = "0b0a6c9914102c6327698235ba3006e356e81b9235a70370c23b7d5f3ae3812d"
CASES = {"sparse": 7, "dense": 8192, "blend": 8195}
WORKERS = {1: 1, 2: 8, 8: 32, 17: 64}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def expect(case, workers):
    n, bands = CASES[case], WORKERS[workers]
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
    assert int(exit_path.read_text()) == 101, "not an intended Rust test-red exit"
    s = log.decode()
    assert "test result: FAILED. 1 passed; 1 failed;" in s
    assert s.count("R104_PARTICLE_POSITIVE_CONTROLS_PASSED") == 1
    assert s.count("R104_PARTICLE_REQUIRED_LITERAL_CONTROLS_PASSED") == 1
    assert s.count("R104_PARTICLE_BAND_INDEX_REQUIRED:") == 1
    assert "R104_PARTICLE_DESIRED_WORK_PASSED" not in s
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
    return dict(log_sha256=sha(log),exit=101,work=[dict(case=c,workers=w,builds=a,visits=b,transforms=t,nonempty=n,refs=r)
                for (c,w),(a,b,t,n,r) in sorted(rows.items())],raw=inventory)

def main():
    p=argparse.ArgumentParser()
    for profile in ("debug","release"):
        for field in ("log","exit","raw"):
            p.add_argument(f"--{profile}-{field}",type=pathlib.Path,required=True)
    p.add_argument("--output",type=pathlib.Path,required=True)
    a=p.parse_args()
    profiles={k: verify_profile(getattr(a,k+"_log"),getattr(a,k+"_exit"),getattr(a,k+"_raw")) for k in ("debug","release")}
    assert profiles["debug"]["raw"] == profiles["release"]["raw"]
    assert profiles["debug"]["work"] == profiles["release"]["work"]
    a.output.write_text(json.dumps(dict(base=B,tree=TREE,patch=PATCH,fixture=FIXTURE,profiles=profiles,status="strict-old-work-red"),sort_keys=True,indent=2)+"\n")
    print("R104 particle OLD strict: 2 profiles, 2 healthy literal gates, 2 intended work reds, 24 records, 48 exact raw files")

if __name__ == "__main__":
    main()
