#!/usr/bin/env python3
"""Separate authored material variant learning exercise on the same installed package."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "scripts/pages-tasks/materials/select-material-variant.mjs"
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
    assert (len(script), H(script)) == (7235,"e442b813dfb7baccce8ba626e85142298f72410decdf74510781c6ff3187f369")
    with tempfile.TemporaryDirectory(dir=consumer,prefix=".tria-material-choice-") as temp:
        folder = Path(temp)
        local = folder / SOURCE.name
        with local.open("xb") as f:
            f.write(script)
        def invoke():
            return subprocess.run(["node",str(local)],cwd=folder,capture_output=True,timeout=60)
        first = invoke()
        assert first.returncode == 0 and not first.stderr, first.stderr.decode(errors="replace")
        item = json.loads(first.stdout)
        assert item["scope"] == "Original authored GLB, Node CPU load-time material variant choices"
        exact_wasm = next(r["sha256"] for r in report["files"] if r["path"] == "wasm/tria_wasm_gpu_bg.wasm")
        assert item["wasmSha256"] == exact_wasm
        assert (item["sourceBytes"],item["sourceSha256"]) == (1628,"e09b2570c0d483780e560b02653d52509c9497f60f91f5bab21889a4ff05d903")
        assert item["names"] == ["Finish","Finish",""] and item["viewport"] == [96,72]
        assert all(item[k] is True for k in ("metadataOnly","defaultEqualsUnmappedOrdinal","distinctMappedColors",
                   "unmappedPeerUnchanged","loadTimeOnly","noVariantExportClaim"))
        expected = [
            ("core",None,"Core red",[255,0,0,255],"ac3d2f97a6df132ba2982e136a181006aa8c1e26cf6dbabccd2e449bbb77f4f5"),
            ("ordinal0",0,"Alternate green",[0,255,0,255],"3e551097c8a5476077d626ff5683aee77fbdc28af05ba7511ac20035b8d5713c"),
            ("ordinal1",1,"Alternate blue",[0,0,255,255],"02ecb8a74870682506ba70cacd2b1f985d96d3fcfdb8ae48739266add77fe73f"),
            ("ordinal2",2,"Core red",[255,0,0,255],"ac3d2f97a6df132ba2982e136a181006aa8c1e26cf6dbabccd2e449bbb77f4f5"),
        ]
        assert len(item["captures"]) == len(expected)
        hashes=[]
        for row,(label,ordinal,material,rgba,baked) in zip(item["captures"],expected):
            assert (row["choice"],row["ordinal"],row["material"],row["bakedGlbSha256"]) == (label,ordinal,material,baked)
            assert row["colors"] == [
                {"at":[34,37],"rgba":rgba,"node":"Selectable","triangle":True},
                {"at":[61,37],"rgba":[255,255,0,255],"node":"Unmapped","triangle":True},
                {"at":[0,0],"rgba":[0,0,0,255],"node":None,"triangle":None}]
            assert row["exactBakedRGBA"] is True and re.fullmatch("[0-9a-f]{64}",row["rgbaSha256"])
            assert row["rgbaSha256"] == row["bakedSha256"]
            hashes.append(row["rgbaSha256"])
        assert hashes[0] == hashes[3] and len(set(hashes[:3])) == 3
        assert item["denials"] == [
            {"ordinal":3,"message":"invalid asset: material variant selection index","sceneUnchanged":True,"rgbaUnchanged":True},
            {"ordinal":.5,"message":"`materialVariant` must be an integer from 0 to 4294967295","sceneUnchanged":True,"rgbaUnchanged":True}]
        repeat = invoke()
        assert repeat.returncode == 0 and not repeat.stderr and repeat.stdout == first.stdout
        assert list(folder.iterdir()) == [local] and local.read_bytes() == script
    after = inventory(consumer,report)
    assert after == before
    return {"scope":"One separate actual installed Node CPU authored material variant lesson",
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
