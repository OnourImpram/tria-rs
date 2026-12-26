#!/usr/bin/env python3
"""Verify the separate stored normal repair lesson on the same installed package."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import re
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "scripts/pages-tasks/normals/repair-mesh-normals.mjs"
H = lambda data: hashlib.sha256(data).hexdigest()


def verify_witness(w,wasm):
    assert set(w)=={"scope","wasmSha256","viewport","geometry","controls","captures","probes","denial"}
    assert w["scope"]=="Authored Node CPU base normal repair after position edits" and w["wasmSha256"]==wasm
    assert w["viewport"]==[128,112]
    assert w["controls"]=={k:True for k in (
        "ownedSnapshotUnchanged","authoredNormalsInitiallyRetained","unchangedOtherStoredStreams",
        "sameNodeGeometryMaterial","independentStaleReferenceExact","independentCorrectedReferenceExact",
        "positiveLightingContrast","idempotent","noPosedWeldTangentClaim")}
    # Two unequal-area faces contribute +Z and 2*+Y to the shared vertex indices.
    # Derive stored analytic values, and separately the actual GLB's unit-normal
    # representation from f32 arithmetic. No tolerance on geometry or pixels.
    def f32(v):return struct.unpack("<f",struct.pack("<f",v))[0]
    y,z=f32(2/math.sqrt(5)),f32(1/math.sqrt(5))
    length=f32(math.sqrt(f32(f32(y*y)+f32(z*z))))
    ey,ez=f32(y/length),f32(z/length)
    geometry={
        "initial":[-.5,0,0,.5,0,0,-.5,1,0,-.5,-1,0],
        "folded":[-.5,0,0,.5,0,0,-.5,1,0,-.5,0,2],
        "indices":[0,1,2,0,3,1],"uv":[.125,.5,.875,.5,.125,.875,.125,.125],
        "color":[.875,.75,.625,1]*4,"authoredNormals":[0,0,1]*4,
        "analyticNormals":[0,y,z,0,y,z,0,0,1,0,1,0],
        "expectedExportedNormals":[0,ey,ez,0,ey,ez,0,0,1,0,1,0],
        "crossProducts":[[0,0,1],[0,2,0]]}
    assert w["geometry"]==geometry
    c=w["captures"]
    initial="9df113ab028efeda4627f744aac7f3fadaf1ec56d537b0f764734ed07f724899"
    stale="23b86552694f040e246b22368847af73cc22df9368670c5e08e955c4997cb47c"
    corrected="c83d20d36113ce95074417bed028ea51d5753e4663f6bd4123efcb35a6883a52"
    assert c=={"initial":initial,"stale":stale,"staleReference":stale,"corrected":corrected,
               "correctedReference":corrected,"repeat":corrected,"denied":corrected}
    def pixel(at,index,rgba):return {"at":at,"index":index,"rgba":rgba}
    assert w["probes"]=={
        "initial":[pixel([66,49],0,[49,45,41,255]),pixel([66,63],1,[49,45,41,255])],
        "stale":[pixel([66,49],0,[49,45,41,255]),pixel([58,62],1,[49,45,41,255])],
        "corrected":[pixel([66,49],0,[148,138,128,255]),pixel([58,62],1,[170,159,147,255])]}
    assert w["denial"]=={"message":"index count is incompatible with mesh topology","unchanged":True}
    norm={k:v for k,v in w.items() if k!="wasmSha256"}
    assert H(json.dumps(norm,sort_keys=True,separators=(",",":")).encode())=="5a1c142148bdfade6e4dafc6b5ae552d042dda5afb0c857455c4a6f31b9f4be6"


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
    assert (len(script), H(script)) == (8961,"772d664b5134acb2b2826a4842a8b91d29c4cbbd17a0082ec254892df125dfcc")
    with tempfile.TemporaryDirectory(dir=consumer,prefix=".tria-normal-repair-") as temp:
        folder = Path(temp)
        local = folder / SOURCE.name
        with local.open("xb") as f:
            f.write(script)
        def invoke():
            return subprocess.run(["node",str(local)],cwd=folder,capture_output=True,timeout=60)
        first = invoke()
        assert first.returncode == 0 and not first.stderr, first.stderr.decode(errors="replace")
        item = json.loads(first.stdout)
        exact_wasm = next(r["sha256"] for r in report["files"] if r["path"] == "wasm/tria_wasm_bg.wasm")
        verify_witness(item, exact_wasm)
        repeat = invoke()
        assert repeat.returncode == 0 and not repeat.stderr and repeat.stdout == first.stdout
        assert list(folder.iterdir()) == [local] and local.read_bytes() == script
    after = inventory(consumer,report)
    assert after == before
    return {"scope":"One separate actual installed Node CPU stored normal repair lesson",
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
