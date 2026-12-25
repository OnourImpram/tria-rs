#!/usr/bin/env python3
"""Verify one separate stored-mesh learning exercise on the same installed package."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "scripts/pages-tasks/geometry/inspect-and-edit-mesh.mjs"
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
    with tempfile.TemporaryDirectory(dir=consumer,prefix=".tria-mesh-snapshot-") as temp:
        folder = Path(temp)
        local = folder / SOURCE.name
        with local.open("xb") as f:
            f.write(script)
        def invoke():
            return subprocess.run(["node",str(local)],cwd=folder,capture_output=True,timeout=60)
        first = invoke()
        assert first.returncode == 0 and not first.stderr, first.stderr.decode(errors="replace")
        item = json.loads(first.stdout)
        assert item["scope"] == "Stored local mesh, Node CPU owned snapshot and explicit update"
        exact_wasm = next(r["sha256"] for r in report["files"] if r["path"] == "wasm/tria_wasm_bg.wasm")
        assert item["wasmSha256"] == exact_wasm
        assert item["geometry"] == {"vertices":4,"indices":6,"order":[0,1,2,0,2,3],"translation":[.75,0,0]}
        assert item["viewport"] == [96,72]
        assert item["payload"]["accepted"] == 72 and item["payload"]["denied"] == 71
        assert re.search(r"maxBytes|budget",item["payload"]["budgetError"],re.I)
        assert item["area"] == {"storedBefore":2,"callerEdited":4,"storedAfter":4,"retained":2}
        bounds = item["bounds"]
        expected = {
            "originalLocal":([-1,-.5,0],[1,.5,0]),
            "originalWorld":([-.25,-.5,0],[1.75,.5,0]),
            "updatedLocal":([-2,-.5,0],[2,.5,0]),
            "updatedWorld":([-1.25,-.5,0],[2.75,.5,0]),
        }
        assert set(bounds) == set(expected)
        for key,(lo,hi) in expected.items():
            assert (bounds[key]["min"],bounds[key]["max"]) == (lo,hi)
        center = {"at":[61,36],"rgba":[255,0,0,255],"hit":"original rectangle"}
        initial = {"at":[85,36],"rgba":[0,0,0,255],"hit":None}
        edited = {"at":[85,36],"rgba":[255,0,0,255],"hit":"original rectangle"}
        assert item["pixels"] == {"before":[center,initial],"copyOnly":[center,initial],
                                  "updated":[center,edited],"reference":[center,edited]}
        rgba = item["rgba"]
        assert all(re.fullmatch("[0-9a-f]{64}",rgba[key]) for key in ("before","copyOnly","updated","reference"))
        assert rgba["before"] == rgba["copyOnly"] != rgba["updated"] == rgba["reference"]
        assert rgba["copyOnlyExact"] is True and rgba["updatedIndependentReferenceExact"] is True
        assert item["retainedOwnershipAfterEdit"] is True
        repeat = invoke()
        assert repeat.returncode == 0 and not repeat.stderr and repeat.stdout == first.stdout
        assert list(folder.iterdir()) == [local] and local.read_bytes() == script
    after = inventory(consumer,report)
    assert after == before
    return {"scope":"One separate actual installed Node CPU stored-mesh inspection/edit lesson",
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
