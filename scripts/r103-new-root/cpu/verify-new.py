#!/usr/bin/env python3
"""Strict actual R103 raw PointList ordinary CPU NEW proof and original OLD raw join."""
import hashlib
import json
import re
import struct
import zipfile
import subprocess
import sys
from pathlib import Path

BASE = "ac966eebf065259d76d2672d8a2316fd93d3de56"
BASE_TREE = "45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096"
BASE_RASTER = "96e70390750710fb82086a6325f5ba5396e4c5d3f0595e5a888b007e8045e185"
OLD_PATCH = "1ee064ff4d6147b19117fe6cd7c1f607a18d814a41246a85d8680458a1094f1d"
PRODUCT_PATCH = "031f6ff7ae098b5e6949501ae8472d1a3174de224519521dd32f369e21e24642"
OBSERVER_PATCH = "25bea12d2615ec9f62f64e178fa5ca91cc2a950dc05803dca23ee96361fd37e9"
NEW_TREE = "d52e0794201fc6115dffade43e1b2e36a86954e1"
OLD_ZIP_SHA = "58079d6bcc014842401a77adae9d5e6dbb19fcf77d51233876c8dbe3dae26238"
OLD_RECEIPT_SHA = "2e38bc4ad7e62c14cbb9fbee89efc8c40f3d96d7fe0c082c3ca9b3f5523143f4"
PINS = {
    "crates/tria-render/src/raster.rs": "ab44af75ec16735dbdda4d3906eec91a5e135e598c9790b2d90cecb64d3fec60",
    "crates/tria-render/src/r103_point_band_index_safety_tests.rs": "6390694f58efb97bf4e0d06c1a67d2748be9f3769566f91e6aa1b66d7fc2d722",
    "crates/tria-render/src/r103_raw_point_band_index_tests.rs": "2f72f79baff9ae5a43be21e252d47b9051a387de0531804d91c026f606e0cb9c",
}
CASES = {"sparse": (32, 32), "masked-boundary": (10, 10), "dense-red": (8192, 8192), "dense-blend": (8198, 8195)}
WORKERS = {1: 1, 2: 8, 8: 32, 17: 64}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def direct(n, bands):
    return (0, n * bands, 0, 0, 0, n * bands)


def desired(case, workers):
    n, valid = CASES[case]
    bands = WORKERS[workers]
    if workers == 1 or case in ("sparse", "masked-boundary"):
        return direct(n, bands)
    return (n, valid, 1, bands, valid, n + valid)


OLD = {(case, worker): direct(n, bands) for case, (n, _) in CASES.items() for worker, bands in WORKERS.items()}
DESIRED = {k: desired(*k) for k in OLD}
R = re.compile(r"R103_RAW_POINT_WORK case=([a-z-]+) workers=(\d+) builds=(\d+) visits=(\d+) attached=(\d+) cells=(\d+) refs=(\d+) total=(\d+)")
NAMES = {
    "raster::r103_raw_point_band_index_tests::r103_raw_point_band_index_positive_controls",
    "raster::r103_raw_point_band_index_tests::r103_raw_point_band_index_required_actual_work",
}
FAILED = "raster::r103_raw_point_band_index_tests::r103_raw_point_band_index_required_actual_work"


def pair(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def source(checkout):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(checkout), *args])

    def gs(*args):
        return git(*args).decode().strip()

    head = gs("rev-parse", "HEAD")
    tree = gs("rev-parse", "HEAD^{tree}")
    assert tree == NEW_TREE
    assert gs("show", "-s", "--format=%P", "HEAD").split() == [BASE]
    assert gs("rev-parse", BASE + "^{tree}") == BASE_TREE
    assert sha(git("show", BASE + ":crates/tria-render/src/raster.rs")) == BASE_RASTER
    changed = set(git("diff", "--name-only", "-z", BASE, "HEAD").decode().split("\0")[:-1])
    assert changed == set(PINS), changed
    for name, expected in PINS.items():
        b = (checkout / name).read_bytes()
        assert b == git("show", "HEAD:" + name) and sha(b) == expected, name
    assert not gs("status", "--porcelain", "--untracked-files=normal")
    return {"commit": head, "tree": tree, "parent": BASE, "baseTree": BASE_TREE, "pins": PINS, "frozenOldPatch": OLD_PATCH, "productPatch": PRODUCT_PATCH, "observerPatch": OBSERVER_PATCH}


def literal(case, rgba, depth):
    assert len(rgba) == len(depth) == 128 * 512 * 4
    black, red = bytes((0, 0, 0, 255)), bytes((255, 0, 0, 255))
    depth1, depth05, depth0 = map(lambda x: struct.pack("<f", x), (1.0, 0.5, 0.0))
    lit = 0
    for y in range(512):
        for x in range(128):
            i = (y * 128 + x) * 4
            color, z = rgba[i:i+4], depth[i:i+4]
            expected = (black, depth1)
            if case == "dense-blend":
                assert z == depth1
                if x % 2 == 1 and y % 4 == 1:
                    lit += 1
                    r, g, b, a = color
                    if (x, y) == (1, 1):
                        assert g > b > r > 0 and a == 255
                    else:
                        assert 0 < r < 255 and g == b == 0 and a == 255
                else:
                    assert color == black
                continue
            if case == "sparse" and x == 1 and ((y % 16 == 1 and y < 497) or y == 509):
                expected = (red, depth05)
            elif case == "dense-red" and x % 2 == 1 and y % 4 == 1:
                expected = (red, depth05)
            elif case == "masked-boundary" and (x,y) == (4,4):
                expected = (bytes((0,255,0,255)), depth05)
            elif case == "masked-boundary" and (x,y) == (0,0):
                expected = (bytes((0,0,255,255)), depth0)
            assert (color,z)==expected,(case,x,y,color,z.hex())
    if case == "dense-blend":
        assert lit == 8192


def profile(path):
    assert (path/"exit.txt").read_text().strip()=="0"
    cmd=["cargo","test","--locked","-p","tria-render","--lib"]
    if path.name=="release":
        cmd+=["--release"]
    cmd+=["r103_raw_point_band_index","--","--nocapture","--test-threads=1"]
    assert (path/"command.txt").read_text().split()==cmd
    stdout=(path/"stdout.txt").read_bytes()
    stderr=(path/"stderr.txt").read_bytes()
    text=stdout.decode()+"\n"+stderr.decode()
    assert text.count("R103_RAW_POINT_POSITIVE_CONTROLS_PASSED")==1
    assert text.count("R103_RAW_POINT_REQUIRED_LITERAL_CONTROLS_PASSED")==1
    assert "R103_RAW_POINT_BAND_INDEX_REQUIRED:" not in text
    assert text.count("R103_RAW_POINT_DESIRED_WORK_PASSED")==1
    assert re.findall(r"test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored;",text)==[("ok","2","0","0")]
    assert set(re.findall(r"(?m)^test (raster::r103_raw_point_band_index_tests::\w+) \.\.\.",text))==NAMES
    assert re.findall(r"(?m)^    (raster::r103_raw_point_band_index_tests::\w+)$",text)==[]
    work={}
    for case,worker,*fields in R.findall(text):
        k=case,int(worker)
        assert k not in work
        work[k]=tuple(map(int,fields))
    assert work==DESIRED,(work,DESIRED)
    raw={}
    root=path/"raw"
    expected={f"{case}-w{worker}.{kind}" for case in CASES for worker in WORKERS for kind in ("rgba","depth")}
    assert len(expected)==32 and {p.name for p in root.iterdir()}==expected
    for case in CASES:
        reference={}
        for worker in WORKERS:
            record={}
            for kind in ("rgba","depth"):
                name=f"{case}-w{worker}.{kind}"
                p=root/name
                assert p.is_file() and not p.is_symlink()
                b=p.read_bytes()
                raw[name]=b
                if worker==1:reference[kind]=b
                else:assert reference[kind]==b,name
                record[kind]=b
            if worker==1:literal(case,record["rgba"],record["depth"])
    return {"stdout":pair(stdout),"stderr":pair(stderr),"exit":0,"work":{f"{c}-w{w}":list(v) for (c,w),v in sorted(work.items())},"raw":{k:pair(v) for k,v in sorted(raw.items())}},raw


def safety(path):
    cmd=["cargo","test","--locked","-p","tria-render","--lib"]
    if path.name=="release":
        cmd+=["--release"]
    cmd+=["r103_point_band_index_safety","--","--nocapture","--test-threads=1"]
    assert (path/"safety-command.txt").read_text().split()==cmd
    assert (path/"safety-exit.txt").read_text().strip()=="0"
    stdout=(path/"safety-stdout.txt").read_bytes()
    stderr=(path/"safety-stderr.txt").read_bytes()
    text=stdout.decode()+"\n"+stderr.decode()
    tests=set(re.findall(r"(?m)^test (raster::r103_point_band_index_safety_tests::\w+) \.\.\. ok$",text))
    assert tests=={
      "raster::r103_point_band_index_safety_tests::r103_point_band_index_safety_shared_budget_and_order",
      "raster::r103_point_band_index_safety_tests::r103_point_band_index_safety_dense_mask_and_selection_parity",
    }, tests
    assert re.findall(r"test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored;",text)==[("ok","2","0","0")]
    return {"stdout":pair(stdout),"stderr":pair(stderr),"exit":0,"tests":sorted(tests)}


def old_join(path, debug, release):
    raw=path.read_bytes()
    assert len(raw)==51608 and sha(raw)==OLD_ZIP_SHA
    with zipfile.ZipFile(path) as z:
        assert len(set(z.namelist()))==len(z.namelist())==80 and z.testzip() is None
        receipt=z.read("old-verified.json")
        assert sha(receipt)==OLD_RECEIPT_SHA
        receipt=json.loads(receipt)
        assert receipt["source"]["commit"]=="f134df5bf333f2b779bb9d3909e2c6b361f3c2eb"
        assert receipt["source"]["parent"]==BASE and receipt["source"]["tree"]=="c2c87ef2e497b94041af98f49b89ffab0d67eb86"
        assert receipt["source"]["frozenPatch"]==OLD_PATCH
        for mode, records in (("debug",debug),("release",release)):
            assert receipt["profiles"][mode]["work"]=={f"{c}-w{w}":list(v) for (c,w),v in sorted(OLD.items())}
            assert set(receipt["profiles"][mode]["raw"])==set(records)
            for name, b in records.items():
                prior=z.read(f"{mode}/raw/{name}")
                assert pair(prior)==receipt["profiles"][mode]["raw"][name]
                assert b==prior,(mode,name)
    return {"artifactId":18324656683,"archive":pair(raw),"receiptSha256":OLD_RECEIPT_SHA,"exactRawByteComparisons":64}


def main():
    if len(sys.argv)==3 and sys.argv[1]=="--source":
        print(json.dumps(source(Path(sys.argv[2])),sort_keys=True,indent=2))
        return
    assert len(sys.argv) in (3,4)
    checkout,proof=map(Path,sys.argv[1:3])
    pin=source(checkout)
    assert pin==json.loads((proof/"source.json").read_text())
    debug,draw=profile(proof/"debug")
    release,rraw=profile(proof/"release")
    assert draw==rraw,"literal profile raw mismatch"
    result={"source":pin,"classification":"strict NEW ordinary raw point source work and literal healthy controls","bothProfiles":True,"actualWorkRowsPerProfile":16,"rawPerProfile":32,"rawLiteralEqualAcrossProfiles":True,"old":{f"{c}-w{w}":list(v) for (c,w),v in sorted(OLD.items())},"desired":{f"{c}-w{w}":list(v) for (c,w),v in sorted(DESIRED.items())},"profiles":{"debug":debug,"release":release},"safety":{"debug":safety(proof/"debug"),"release":safety(proof/"release")}}
    if len(sys.argv)==4:
        result["originalOldJoin"]=old_join(Path(sys.argv[3]),draw,rraw)
        destination=proof/"new-joined.json"
        print("R103_RAW_POINT_NEW_ORIGINAL_JOIN_VERIFIED",2,16,32,64)
    else:
        destination=proof/"new-current.json"
        print("R103_RAW_POINT_NEW_CURRENT_VERIFIED",2,16,32)
    destination.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    main()
