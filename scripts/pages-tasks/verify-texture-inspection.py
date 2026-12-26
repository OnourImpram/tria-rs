#!/usr/bin/env python3
"""Verify the separate stored decoded texture lesson on the same installed package."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "scripts/pages-tasks/texture/inspect-and-edit-texture.mjs"
H = lambda data: hashlib.sha256(data).hexdigest()

R=[255,0,0,255];G=[0,255,0,255];B=[0,0,255,255];Y=[255,255,0,255]
C=[0,255,255,255];M=[255,0,255,255];WHITE=[255,255,255,255];BLACK=[0,0,0,255]
SLOTS=[([36,33],"left upper",[.25,.25]),([51,33],"middle upper",[.75,.25]),
       ([36,54],"left lower",[.25,.75]),([51,54],"middle lower",[.75,.75]),
       ([72,44],"unrelated peer",[.5,.5])]
CONTROL_KEYS=("inputOwnership","twoIndependentSnapshots","additionalPeerSnapshot","callerEditUnchanged",
 "stableSceneNodesAndMaterials","sharedTextureIdRetained","unrelatedPeerUnchanged","metadataRetained",
 "retainedAfterUpdateAndRelease","retainedAfterDispose","noGpuReadbackClaim")


def probes(colors,alive):
    rows=[{"at":xy,"rgba":color,"node":name if live else None,"uv":uv if live else None}
          for (xy,name,uv),color,live in zip(SLOTS,colors,alive)]
    return rows+[{"at":[0,0],"rgba":BLACK,"node":None,"uv":None}]


def verify_witness(w,wasm):
    assert set(w)=={"scope","wasmSha256","viewport","texture","controls","captures","probes","denials"}
    assert w["scope"]=="Authored Node CPU stored decoded texture inspection and explicit edit"
    assert w["wasmSha256"]==wasm and w["viewport"]==[112,88]
    assert w["texture"]=={"metadata":{"width":2,"height":2,"colorSpace":"srgb","wrapU":"mirror",
        "wrapV":"clamp","filter":"nearest","linearLevelZero":False},"budgetAccepted":16,"budgetDenied":15,
        "initial":R+G+B+WHITE,"edited":Y+C+M+B,"peer":M}
    assert w["controls"]=={k:True for k in CONTROL_KEYS}
    c=w["captures"]
    assert set(c)=={"before","beforeReference","copyOnly","after","afterReference","survivor","survivorReference"}
    assert all(re.fullmatch("[0-9a-f]{64}",x) for x in c.values())
    assert c["before"]==c["beforeReference"]==c["copyOnly"] and c["after"]==c["afterReference"]
    assert c["survivor"]==c["survivorReference"] and len({c["before"],c["after"],c["survivor"]})==3
    expected_before=probes([R,G,B,WHITE,M],[True]*5)
    expected_after=probes([Y,C,M,B,M],[True]*5)
    expected_survivor=probes([BLACK,BLACK,BLACK,BLACK,M],[False]*4+[True])
    assert w["probes"]=={"before":expected_before,"copyOnly":expected_before,"after":expected_after,
                          "survivor":expected_survivor}
    d=w["denials"]
    assert set(d)=={"budget","twoMaterials","oneMaterial","stale"} and d["budget"]=="texture snapshot exceeds maxBytes (15)"
    a=re.fullmatch(r"texture (\d+) is still used by 2 materials, so remove or change those first",d["twoMaterials"])
    b=re.fullmatch(r"texture (\d+) is still used by 1 material, so remove or change those first",d["oneMaterial"])
    assert a and b and a.group(1)==b.group(1)
    assert d["stale"]==f"`textureId` is {a.group(1)}, but this engine has no such object. It was removed, or the id belongs to another engine or an earlier scene"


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
    assert (len(script), H(script)) == (8571,"472c9789593c899cf48da66e20dc6495b36e0fd3e2df9509dd7f7fd65125ac7e")
    with tempfile.TemporaryDirectory(dir=consumer,prefix=".tria-texture-inspection-") as temp:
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
    return {"scope":"One separate actual installed Node CPU stored texture inspection/edit lesson",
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
