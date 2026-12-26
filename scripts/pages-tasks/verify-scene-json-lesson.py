#!/usr/bin/env python3
"""Verify the separate static scene JSON save/reopen lesson on the same installed package."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "scripts/pages-tasks/scene-json/save-reopen-static-scene.mjs"
H = lambda data: hashlib.sha256(data).hexdigest()

R=[255,0,0,255];G=[0,255,0,255];B=[0,0,255,255];W=[255,255,255,255];K=[0,0,0,255]
CONTROL=("deterministicRepeatedExport","exportBeforeDrawNoFrameAdvance","sourceUnchangedByDrawing",
         "malformedImportRetainsPreviousSceneResourcesAndPixels","validImportRetiresPreviousHandles",
         "resolvedNamesNotReusedIds","textureBindingOmitted","noLosslessOrSessionClaim")
def verify_witness(w,wasm):
    assert set(w)=={"scope","wasmSha256","viewport","controls","pose","document","captures","probes","denials"}
    assert w["scope"]=="Authored Node CPU static scene JSON save and reopen" and w["wasmSha256"]==wasm
    assert w["viewport"]==[112,88] and w["controls"]=={k:True for k in CONTROL}
    def pose(parent,world):
        return {"parent":"paint rack","children":["red tile","green tile"],"parentPosition":parent,
            "localPositions":[[-.75,.25,0],[.75,-.25,0]],"worldPositions":world}
    initial=pose([-.25,0,0],[[-1,.25,0],[.5,-.25,0]])
    moved=pose([.25,.25,0],[[-.5,.5,0],[1,0,0]])
    assert w["pose"]=={"initial":initial,"moved":moved,"restored":moved}
    d=w["document"];assert set(d)=={"nodeCount","importCount","bytes","sha256","initialSha256","deterministic"}
    assert d["nodeCount"]==d["importCount"]==3 and d["deterministic"] is True
    assert (d["bytes"],d["sha256"],d["initialSha256"])==(2230,"4ca54f63f8e13766f2b23d6ccc913ac126b1470a92fc6735af47db1ce34e212c","b1329d19216548602bce4398fd8aaaa0d4ecdecd35effed79add32541cae4d1a")
    def row(at,color,name):return {"at":at,"rgba":color,"node":name}
    blank=row([0,0],K,None);centerBlank=row([56,44],K,None)
    old=[row([31,37],R,"red tile"),row([68,50],G,"green tile"),centerBlank,blank]
    new=[row([43,31],R,"red tile"),row([80,44],G,"green tile"),centerBlank,blank]
    blue=[row([56,44],B,"old blue tile"),blank]
    assert w["probes"]=={"initial":old,"moved":new,"restored":new,"sentinel":blue,"sentinelDenied":blue,
            "textureBefore":[row([56,44],R,"textured tile"),blank],
            "textureAfter":[row([56,44],W,"textured tile"),blank]}
    c=w["captures"];assert set(c)=={"initial","initialReference","moved","movedReference","restored","sentinel",
            "sentinelDenied","textureBefore","textureAfter","textureWhiteReference"}
    assert c["initial"]==c["initialReference"]=="41f661518edbf0894b2080b6d2c079a1a0084f3d18d62413ab64d9b47247482d"
    assert c["moved"]==c["movedReference"]==c["restored"]=="88c9e3395860ada053f509569674af7afd329ca50b94322c6a899a4c217230fc"
    assert c["sentinel"]==c["sentinelDenied"]=="f8e5d4c5855071d6ff96ae092aa03093fc40c3aa181d2e3f3759649a38bb08cf"
    assert c["textureBefore"]=="559c26ab8bbc81d697e61c521361feda40c1a79d531b160bdf4a67f949ce2568"
    assert c["textureAfter"]==c["textureWhiteReference"]=="d33e8d37efccdcd4a6e2f990292e52a150f721e36b97eaa894557e6c54eb0371"
    assert len({c["initial"],c["moved"],c["sentinel"],c["textureBefore"],c["textureAfter"]})==5
    e=w["denials"];assert set(e)=={"malformed","staleNode","staleGeometry","staleMaterial","staleTexture"}
    assert e["malformed"]=="JSON parse error at byte 2: expected '\"'"
    for key,kind in [("staleNode","node"),("staleGeometry","geometry"),("staleMaterial","material"),("staleTexture","texture")]:
        assert e[key]==f"\x60{kind}Id\x60 is 0, but this engine has no such object. It was removed, or the id belongs to another engine or an earlier scene"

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
    assert (len(script), H(script)) == (9757,"e6e0780b730c03ac9e5e3e395691d373e802e05b365fcbbda8c53f4160fafa99")
    with tempfile.TemporaryDirectory(dir=consumer,prefix=".tria-scene-json-") as temp:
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
    return {"scope":"One separate actual installed Node CPU static scene JSON save/reopen lesson",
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
