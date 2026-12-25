#!/usr/bin/env python3
"""Verify separate authored atomic grouping lesson on the same installed package."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "scripts/pages-tasks/hierarchy/group-selection-atomically.mjs"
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
    assert (len(script), H(script)) == (9316,"9bda419c2db9b7a0414a3a340d1678f2c4184c2cc5c92a2f27ff3a4db5de5123")
    with tempfile.TemporaryDirectory(dir=consumer,prefix=".tria-atomic-grouping-") as temp:
        folder = Path(temp)
        local = folder / SOURCE.name
        with local.open("xb") as f:
            f.write(script)
        def invoke():
            return subprocess.run(["node",str(local)],cwd=folder,capture_output=True,timeout=60)
        first = invoke()
        assert first.returncode == 0 and not first.stderr, first.stderr.decode(errors="replace")
        item = json.loads(first.stdout)
        assert item["scope"] == "Authored Node CPU atomic grouping with world pose preservation"
        exact_wasm = next(r["sha256"] for r in report["files"] if r["path"] == "wasm/tria_wasm_bg.wasm")
        assert item["wasmSha256"] == exact_wasm and item["viewport"] == [96,72]
        assert item["noUndoStackClaim"] is True and item["worldPoseNotVisibilityGuarantee"] is True
        v = item["valid"]
        assert v["selectionOrder"] == ["B","A"]
        assert v["destinationChildren"] == ["existing child","B","A"]
        assert v["promotedOrder"] == ["A","B"] and v["idCount"] == 8
        assert all(v[k] is True for k in ("stableResources","stableDescendantWorld","sourceGroupsNowEmpty","exactFullRgba"))
        blank = {"at":[48,36],"rgba":[0,0,0,255],"node":None}
        assert v["probes"] == [
            {"at":[29,29],"rgba":[255,0,0,255],"node":"red tile"},
            {"at":[64,40],"rgba":[0,0,255,255],"node":"blue tile"},blank]
        rgba = v["rgba"]
        assert set(rgba) == {"original","reference","grouped","promoted"}
        assert re.fullmatch("[0-9a-f]{64}",rgba["reference"]) and len(set(rgba.values())) == 1
        inv = item["invalid"]
        assert inv["normalizedShear"] == .6
        assert inv["initialProbes"] == [
            {"at":[29,31],"rgba":[255,0,0,255],"node":"red tile"},
            {"at":[66,40],"rgba":[0,0,255,255],"node":"blue tile"},blank]
        invalid_rgba = inv["initialRgbaSha256"]
        assert re.fullmatch("[0-9a-f]{64}",invalid_rgba) and invalid_rgba != rgba["reference"]
        assert inv["scalarControl"] == {"partialHierarchy":True,"parentOfAligned":"nonuniform shelf",
            "parentOfRotated":None,"worldAndPixelsStable":True,"rgbaSha256":invalid_rgba}
        labels = ["aligned then rotated","rotated then aligned","duplicate aligned","ancestor plus child"]
        assert [d["label"] for d in inv["denials"]] == labels
        reasons = [r"batch reparent node (\d+): invalid transform: translation, rotation and scale must be finite and the rotation quaternion must not be zero",
                   r"batch reparent node (\d+): invalid transform: translation, rotation and scale must be finite and the rotation quaternion must not be zero",
                   r"duplicate selected node (\d+)",r"selected node (\d+) is a descendant of selected node (\d+)"]
        matches=[]
        for d,why in zip(inv["denials"],reasons):
            match=re.fullmatch(why,d["error"])
            assert match and d["serializedSceneIdsOrderTelemetryUnchanged"] is True and d["worldUnchanged"] is True
            assert d["rgbaSha256"] == invalid_rgba
            matches.append(match.groups())
        assert matches[0] == matches[1]
        assert matches[2][0] == matches[3][1] and matches[3][0] != matches[3][1]
        assert matches[0][0] not in (matches[2][0],matches[3][0])
        repeat = invoke()
        assert repeat.returncode == 0 and not repeat.stderr and repeat.stdout == first.stdout
        assert list(folder.iterdir()) == [local] and local.read_bytes() == script
    after = inventory(consumer,report)
    assert after == before
    return {"scope":"One separate actual installed Node CPU atomic grouping lesson",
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
