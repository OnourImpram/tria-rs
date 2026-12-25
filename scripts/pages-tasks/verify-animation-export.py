#!/usr/bin/env python3
"""Exercise the optional seventh exercise, separately from six task/SDK counts."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "scripts/pages-tasks/advanced/export-model-clip.mjs"
FIXTURE = ROOT / "crates/tria-assets/fixtures/ribbon.glb"
H = lambda raw: hashlib.sha256(raw).hexdigest()


def inventory(consumer, report):
    package = consumer / "node_modules/@tria-rs/web"
    assert package.is_dir() and package.resolve() == package
    actual = {}
    for p in package.rglob("*"):
        assert not p.is_symlink() and p.resolve() == p
        if p.is_dir():
            continue
        assert p.is_file()
        data = p.read_bytes()
        actual[p.relative_to(package).as_posix()] = (len(data), H(data))
    rows = report["files"]
    assert report["name"] == "@tria-rs/web" and len(rows) == len(actual) == 70
    assert len({r["path"] for r in rows}) == 70
    assert actual == {r["path"]: (r["bytes"], r["sha256"]) for r in rows}
    return H(json.dumps([[n, actual[n][1]] for n in sorted(actual)],
                        separators=(",", ":")).encode())


def verify_glb(data):
    assert struct.unpack_from("<4sII", data) == (b"glTF", 2, len(data))
    size, kind = struct.unpack_from("<I4s", data, 12)
    assert kind == b"JSON" and size % 4 == 0
    model = json.loads(data[20:20 + size])
    bin_size, kind = struct.unpack_from("<I4s", data, 20 + size)
    binary = data[28 + size:]
    assert kind == b"BIN\0" and bin_size == len(binary)
    assert len(model["buffers"]) == 1 and "uri" not in model["buffers"][0]
    assert all("uri" not in i for i in model.get("images", []))
    assert len(model["skins"]) == 1
    assert [model["nodes"][j]["name"] for j in model["skins"][0]["joints"]] == ["Pinned", "Lift"]
    assert len(model["animations"]) == 1
    clip = model["animations"][0]
    assert clip["name"] == "Lift and billow"
    assert len(clip["samplers"]) == len(clip["channels"]) == 2

    def floats(index, kind, width):
        a = model["accessors"][index]
        view = model["bufferViews"][a["bufferView"]]
        assert a["componentType"] == 5126 and a["type"] == kind and a["count"] == 2
        assert view["buffer"] == 0 and view.get("byteStride", width * 4) == width * 4
        local = a.get("byteOffset", 0)
        start = view.get("byteOffset", 0) + local
        assert local + 2 * width * 4 <= view["byteLength"] and start + 2 * width * 4 <= len(binary)
        return struct.unpack_from("<" + "f" * 2 * width, binary, start)

    expected = [("Lift", "translation", "VEC3", 3, (0,0,0,0,1,0)),
                ("Ribbon", "weights", "SCALAR", 1, (0,1))]
    for ch, (node, path, kind, width, values) in zip(clip["channels"], expected):
        assert (model["nodes"][ch["target"]["node"]]["name"], ch["target"]["path"]) == (node,path)
        sample = clip["samplers"][ch["sampler"]]
        assert sample["interpolation"] == "LINEAR"
        assert floats(sample["input"], "SCALAR", 1) == (0,1)
        assert floats(sample["output"], kind, width) == values


def run(consumer, report):
    consumer = consumer.resolve()
    before = inventory(consumer, report)
    fixture, script = FIXTURE.read_bytes(), SOURCE.read_bytes()
    assert (len(fixture), H(fixture)) == (2664, "c142cc4b0112792ed5278516504d102ffe0d2b42089a681681bca1824c127cc0")
    with tempfile.TemporaryDirectory(dir=consumer, prefix=".tria-animation-export-") as folder:
        root = Path(folder)
        local, input_path, out = root / SOURCE.name, root / FIXTURE.name, root / "ribbon-animated.glb"
        with local.open("xb") as f:
            f.write(script)
        with input_path.open("xb") as f:
            f.write(fixture)

        def invoke(src, dest):
            return subprocess.run(["node", str(local), str(src), str(dest)], cwd=root,
                                  capture_output=True, timeout=60)

        result = invoke(input_path, out)
        assert result.returncode == 0, result.stderr.decode(errors="replace")
        assert not result.stderr
        actual, exported = json.loads(result.stdout), out.read_bytes()
        verify_glb(exported)
        assert actual["scope"] == "Original ribbon fixture, Node CPU retained-clip export and reopen"
        assert actual["sourceSha256"] == H(fixture) and actual["sourceBytes"] == len(fixture)
        assert (actual["outputBytes"], actual["outputSha256"]) == (len(exported), H(exported))
        assert actual["clip"] == "Lift and billow"
        assert actual["skinJoints"] == 2 and actual["viewport"] == [192,144]
        assert actual["staticExportHasAnimations"] is False and actual["deterministicExport"] is True
        assert actual["channels"] == [
            {"node":"Lift","path":"translation","interpolation":"LINEAR","times":[0,1]},
            {"node":"Ribbon","path":"weights","interpolation":"LINEAR","times":[0,1]},
        ]
        expected_sizes = [[2,1,0],[2,1.5,.5],[2,2,1]]
        assert [(p["time"],p["height"],p["bounds"]["size"]) for p in actual["poses"]] == [
            (t,t,s) for t,s in zip((0,.5,1),expected_sizes)]
        assert all(p["exactReopenedRGBA"] is True and re.fullmatch(r"[0-9a-f]{64}",p["rgbaSha256"])
                   for p in actual["poses"])
        assert len({p["rgbaSha256"] for p in actual["poses"]}) == 3
        second= root / "repeat.glb"
        repeat=invoke(input_path, second)
        assert repeat.returncode == 0 and not repeat.stderr and repeat.stdout == result.stdout
        assert second.read_bytes() == exported
        occupied = root / "occupied.glb"
        sentinel=b"existing user output; preserve exactly"
        occupied.write_bytes(sentinel)
        cases = [("missingInput",root/"missing.glb",root/"unexpected.glb",b"ENOENT",None),
                 ("occupiedOutput",input_path,occupied,b"EEXIST",sentinel),
                 ("sameInputAndOutput",input_path,input_path,b"EEXIST",fixture),
                 ("alreadyExported",input_path,out,b"EEXIST",exported)]
        denied={}
        for label,src,dest,error,old in cases:
            p=invoke(src,dest)
            assert p.returncode != 0 and error in p.stderr and not p.stdout, label
            assert not dest.exists() if old is None else dest.read_bytes()==old, label
            assert input_path.read_bytes()==fixture
            denied[label]={"exit":p.returncode,"error":error.decode(),"unchanged":True}
        assert local.read_bytes()==script and input_path.read_bytes()==fixture
    after = inventory(consumer,report)
    assert after == before
    return {"scope":"One separate actual installed Node CPU retained-animation export/reopen lesson",
            "archiveSha256":report["archiveSha256"],"packageMembers":70,
            "inventoryBefore":before,"inventoryAfter":after,
            "scriptBytes":len(script),"scriptSha256":H(script),
            "nativeNodeVersion":subprocess.check_output(["node","--version"],text=True).strip(),
            "witness":actual,"denials":denied,"repeatedOutputExact":True}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("consumer",type=Path)
    parser.add_argument("report",type=Path)
    args=parser.parse_args()
    print(json.dumps(run(args.consumer,json.loads(args.report.read_bytes())),indent=2))
