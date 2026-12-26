#!/usr/bin/env python3
"""Verify separate authored static geometry uniqueness lesson on the same package."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "scripts/pages-tasks/ownership/make-geometry-unique.mjs"
H = lambda data: hashlib.sha256(data).hexdigest()


def inventory(consumer, report):
    package = consumer / "node_modules/@tria-rs/web"
    assert package.is_dir() and package.resolve() == package
    files = {}
    for item in package.rglob("*"):
        assert not item.is_symlink() and item.resolve() == item
        if item.is_dir():
            continue
        assert item.is_file()
        data = item.read_bytes()
        files[item.relative_to(package).as_posix()] = (len(data), H(data))
    rows = report["files"]
    assert report["name"] == "@tria-rs/web" and len(rows) == len(files) == 70
    assert len({r["path"] for r in rows}) == 70
    assert files == {r["path"]: (r["bytes"], r["sha256"]) for r in rows}
    return H(json.dumps([[n,files[n][1]] for n in sorted(files)],separators=(",",":")).encode())


def run(consumer, report):
    consumer = consumer.resolve()
    before = inventory(consumer, report)
    script = SOURCE.read_bytes()
    assert (len(script), H(script)) == (9521,"4e7c9569e83452ace1f8aa23ce14266dcc6ec252612fa32687442f413f6632a6")
    with tempfile.TemporaryDirectory(dir=consumer,prefix=".tria-unique-geometry-") as temp:
        folder = Path(temp)
        local = folder / SOURCE.name
        with local.open("xb") as f:
            f.write(script)
        def invoke():
            return subprocess.run(["node",str(local)],cwd=folder,capture_output=True,timeout=60)
        first = invoke()
        assert first.returncode == 0 and not first.stderr, first.stderr.decode(errors="replace")
        item = json.loads(first.stdout)
        assert item["scope"] == "Authored Node CPU static geometry uniqueness and independent edit"
        exact_wasm = next(r["sha256"] for r in report["files"] if r["path"] == "wasm/tria_wasm_bg.wasm")
        assert item["wasmSha256"] == exact_wasm and item["viewport"] == [104,80]
        assert item["geometry"] == {"vertices":4,"indices":6,"sourceBounds":[.5,.5,0],
            "cloneBounds":[1,.5,0],"sourceArea":.25,"cloneArea":.5}
        assert item["controls"] == {k:True for k in ("sharedInitial","partialReadbackLosesStreams","sharedUpdateChangesBoth",
            "retainedSnapshotUnchanged","identityStable","distinctGeometryIds","sharedMaterialRetained","sourceSnapshotUnchanged")}
        assert all(item[k] is True for k in ("sourceRetiredCloneAlive","lastOwnerReleased","noMaterialOrNodeCloneClaim","noPosedOrSkinnedCloneClaim"))
        c = item["captures"]
        assert set(c) == {"original","originalReference","partial","sharedEdit","sharedReference","cloneAttached",
            "uniqueEdit","uniqueReference","survivor","survivorReference"}
        assert all(re.fullmatch("[0-9a-f]{64}",x) for x in c.values())
        assert c["original"] == c["originalReference"] == c["cloneAttached"]
        assert c["sharedEdit"] == c["sharedReference"]
        assert c["uniqueEdit"] == c["uniqueReference"]
        assert c["survivor"] == c["survivorReference"]
        assert len({c[k] for k in ("original","partial","sharedEdit","uniqueEdit","survivor")}) == 5
        G=[0,255,0,255];B=[0,0,255,255];K=[0,0,0,255]
        left="left original";right="right editable"
        def hit(x,n,c=G,u=[.75,.5]):return {"at":[x,40],"rgba":c,"node":n,"uv":u}
        def blank(x):return hit(x,None,K,None)
        expected={
            "original":[hit(31,left),hit(70,right),blank(23),blank(77),blank(52)],
            "partial":[hit(31,left),hit(70,right,B,None),blank(23),blank(77),blank(52)],
            "sharedEdit":[hit(31,left),hit(70,right),hit(23,left),hit(77,right),blank(52)],
            "uniqueEdit":[hit(31,left),hit(70,right),blank(23),hit(77,right),blank(52)],
            "survivor":[blank(31),hit(70,right),blank(23),hit(77,right),blank(52)]}
        assert item["probes"] == expected
        ds = item["denials"]
        assert [d["label"] for d in ds] == ["source geometry","clone geometry","shared material","texture retained by material"]
        patterns=[r"geometry (\d+) is still used by 1 node, so remove or change those first",
                  r"geometry (\d+) is still used by 1 node, so remove or change those first",
                  r"material (\d+) is still used by 2 nodes, so remove or change those first",
                  r"texture (\d+) is still used by 1 material, so remove or change those first"]
        ids=[]
        for d,p in zip(ds,patterns):
            match=re.fullmatch(p,d["error"]);assert match and d["exactUnchanged"] is True
            ids.append(match.group(1))
        assert ids[0]!=ids[1]
        stale=item["stale"]
        assert stale["unchanged"] is True and re.fullmatch(r"`geometryId` is "+ids[0]+r", but this engine has no such object\. It was removed, or the id belongs to another engine or an earlier scene",stale["error"])
        repeat = invoke()
        assert repeat.returncode == 0 and not repeat.stderr and repeat.stdout == first.stdout
        assert list(folder.iterdir()) == [local] and local.read_bytes() == script
    after = inventory(consumer,report)
    assert after == before
    return {"scope":"One separate actual installed Node CPU static geometry uniqueness lesson",
            "archiveSha256":report["archiveSha256"],"packageMembers":70,
            "inventoryBefore":before,"inventoryAfter":after,"scriptBytes":len(script),"scriptSha256":H(script),
            "nativeNodeVersion":subprocess.check_output(["node","--version"],text=True).strip(),
            "witness":item,"repeatedOutputExact":True,"noOutputFiles":True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("consumer",type=Path)
    parser.add_argument("report",type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.consumer,json.loads(args.report.read_bytes())),indent=2))
