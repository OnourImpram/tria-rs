#!/usr/bin/env python3
"""Independent raw browser/source verification; never launches a browser."""
import hashlib
import json
import pathlib
import subprocess
import sys

SEGMENTS = (
    ("scenes", b"const SCENES = [", b"// Exact scene-builder file"),
    ("replacement", b"function resetCamera() {", b"function resetGpuCanvas() {"),
    ("pointer", b"const pointers = new Map();", b"// Wire controls"),
    ("keyboard", b"// Keyboard shortcuts (1-9, 0 switch scenes;", b"new ResizeObserver("),
)
OLD_SOURCE = "8fd3e213bb5dd48ab51506f6296b9219ba15ed5ec3ffff44fa5ec24d337d445d"


def h(b):
    return hashlib.sha256(b).hexdigest()


def meta(b):
    return {"bytes": len(b), "sha256": h(b)}


def read(p):
    assert p.is_file() and p.resolve() == p and not p.is_symlink(), p
    return p.read_bytes()


def load(p):
    return json.loads(read(p))


def segments(b):
    ans = {}
    for name, start, end in SEGMENTS:
        assert b.count(start) == b.count(end) == 1 and b.index(start) < b.index(end)
        ans[name] = b[b.index(start):b.index(end)]
    return ans


def frame(evidence, expected_name, record):
    assert set(record) == {"state", "rgba"}
    ref = record["rgba"]
    assert ref["file"] == expected_name + ".rgba"
    raw = read(evidence / ref["file"])
    assert ref == {"file": expected_name + ".rgba", **meta(raw)}
    state = record["state"]
    run = state["runtime"]
    assert run["backend"] == "CPU · Rust/WASM" and run["visible"] is run["forcedCpu"] is True
    assert run["renderedScene"] == str(state["scene"]) and run["serial"] > 0 and not state["camera"]["playing"]
    assert len(raw) == run["width"] * run["height"] * 4 and run["width"] > 0 and run["height"] > 0
    assert all(x == 255 for x in raw[3::4])
    assert any(raw[i:i+4] != raw[:4] for i in range(4, len(raw), 4)), "flat non-scene frame"
    assert state["selection"] == [{"id": n["id"], "name": n["name"]} for n in state["tree"] if n.get("selected") is True]
    return state, ref["sha256"]


def principal_key(events, key):
    actual = [x for x in events if x["type"] == "keydown"]
    assert actual == [{"type": "keydown", "trusted": True, "key": key, "target": "viewport", "prevented": True,
                       "alt": False, "ctrl": False, "meta": False, "shift": False}]


def down(events):
    d = [x for x in events if x["type"] == "pointerdown"]
    assert len(d) == 1 and d[0]["trusted"] is True and d[0]["pointerType"] == "mouse" and d[0]["buttons"] == 1 and d[0]["target"] == "cpu"
    return d[0]["pointerId"]


def up(events, pointer):
    d = [x for x in events if x["type"] == "pointerup"]
    assert len(d) == 1 and d[0]["trusted"] is True and d[0]["pointerType"] == "mouse" and d[0]["buttons"] == 0 and d[0]["pointerId"] == pointer


def move(events, pointer):
    assert any(x["type"] == "pointermove" and x["trusted"] is True and x["buttons"] == 1 and x["pointerId"] == pointer for x in events)


def held(s, pointer):
    assert s["pointers"] == s["captured"] == [pointer] and s["gizmoOwner"] is None and s["focus"] == "viewport"


def replaced(before, after, target):
    assert before["studio"] != after["studio"] and after["scene"] == target and after["focus"] == "viewport"
    assert after["gizmoOwner"] is None and after["runtime"]["serial"] > before["runtime"]["serial"]
    assert before["address"] == after["address"] and after["selection"] == [] and after["picked"] == "—"
    assert after["history"]["undoCount"] == after["history"]["redoCount"] == 0


def camera_selection(s):
    return {k: s[k] for k in ("camera", "tree", "selection", "selectedName", "picked", "history")}


def cross_instance_selection(s):
    # Only for cross-Exhibit comparison. Strict same-instance identity stays
    # in camera_selection, and each raw selection still resolves its own IDs.
    ids = [n["id"] for n in s["tree"]]
    assert all(type(i) is int and abs(i) <= 2**53-1 for i in ids)
    assert len(set(ids)) == len(ids)
    tree = [{k: n[k] for k in ("name", "depth", "visible", "selected")} for n in s["tree"]]
    selection = []
    for n in s["selection"]:
        i = ids.index(n["id"])
        assert s["tree"][i]["name"] == n["name"] and s["tree"][i]["selected"] is True
        selection.append(i)
    assert selection == [i for i, n in enumerate(tree) if n["selected"] is True]
    return {"tree": tree, "selection": selection}


def verify(root, html, binding, evidence, phase):
    template = read(root / "apps/studio/index.html")
    built = read(html)
    a, z = segments(template), segments(built)
    assert a == z
    if phase == "old":
        assert h(template) == OLD_SOURCE
    source = {"template": meta(template), "studio": meta(built), "segments": {k: h(v) for k, v in a.items()}}
    sys.path.insert(0, str(root / "scripts"))
    from artifact_inputs import input_snapshot, verify_binding
    from package import validate_studio, STUDIO
    names = set(subprocess.check_output(["git", "-C", str(root), "ls-files", "-z"]).decode().rstrip("\0").split("\0"))
    record = load(binding)
    assert record["mode"] == "fresh_build" and record["inputs"] == input_snapshot(root, names, "studio")
    verify_binding(root, names, "studio", record, {STUDIO: html})
    assert record["embedded_wasm_sha256"] == validate_studio(html)
    assert all(h(read(root / n)) == v for n, v in record["inputs"]["files"].items())
    receipt = load(evidence / "receipt.json")
    assert receipt["schema"] == "tria-r111-studio-scene-pointer-browser-v2" and receipt["phase"] == phase
    assert receipt["source"] == source and receipt["browser"] == "151.0.7922.34" and receipt["playwright"] == "1.62.1"
    assert receipt["oldRed"] == (2 if phase == "old" else 0) and receipt["fixed"] == (2 if phase == "new" else 0) and receipt["healthy"] == 2
    assert receipt["signals"] == {k: [] for k in ("pageErrors", "consoleErrors", "external", "requestFailed", "http")}
    assert receipt["scope"] == "genuine trusted page-delivered mouse and keyboard, actual paused CPU/WASM camera and selection; no OS or physical GPU claim"
    assert [x["kind"] for x in receipt["cases"]] == ["move", "release"]
    expected_files = {"receipt.json"}
    for kind, entry in zip(("move", "release"), receipt["cases"]):
        filename = kind + ".json"
        raw = read(evidence / filename)
        assert entry == {"kind": kind, "raw": {"file": filename, **meta(raw)}, "status": "expected_old_red" if phase == "old" else "desired_green"}
        q = json.loads(raw)
        assert q["kind"] == kind and q["phase"] == phase
        expected_files.add(filename)
        target = 1 if kind == "move" else 0
        key = str(target + 1)
        states = {}
        for field, suffix in (("first","initial"),("before","replacement-before"),("after","replacement-after"),
                              ("controlBefore","healthy-before"),("controlAfter","healthy-after")):
            name = kind+"-"+suffix
            states[field] = frame(evidence, name, q[field])
            expected_files.add(name+".rgba")
        first, _ = states["first"]
        before, before_rgba = states["before"]
        after, after_rgba = states["after"]
        control_before, control_before_rgba = states["controlBefore"]
        control_after, control_after_rgba = states["controlAfter"]
        pointer = down(q["downEvents"])
        assert q["id"] == pointer
        assert first["scene"] == 1-target and not first["selection"] and first["picked"] == "—"
        assert q["held"]["studio"] == first["studio"]
        held(q["held"], pointer)
        principal_key(q["keyEvents"], key)
        replaced(q["held"], before, target)
        up(q["actionEvents"], pointer)
        if kind == "move":
            move(q["actionEvents"], pointer)
        assert after["studio"] == before["studio"] and after["address"] == before["address"]
        assert after["pointers"] == after["captured"] == []
        principal_key(q["resetEvents"], key)
        replaced(after, control_before, target)
        healthy_pointer = down(q["healthyEvents"])
        held(q["healthyHeld"], healthy_pointer)
        up(q["healthyEvents"], healthy_pointer)
        assert control_after["studio"] == control_before["studio"] and control_after["pointers"] == control_after["captured"] == []
        if kind == "move":
            move(q["healthyEvents"], healthy_pointer)
            assert control_after["camera"] != control_before["camera"] and control_after_rgba != control_before_rgba
            assert control_after["selection"] == control_before["selection"]
        else:
            assert len(control_after["selection"]) == 1 and control_after["picked"] != "—"
            assert control_after["picked"] == control_after["selectedName"] and control_after["camera"] == control_before["camera"]
        if phase == "new":
            assert before["pointers"] == before["captured"] == []
            assert camera_selection(after) == camera_selection(before) and after_rgba == before_rgba
        else:
            assert before["pointers"] == before["captured"] == [pointer]
            if kind == "move":
                assert after["camera"] != before["camera"] and after_rgba != before_rgba
                assert after["selection"] == before["selection"] and after["history"] == before["history"]
                assert after["camera"] == control_after["camera"]
            else:
                assert after["camera"] == before["camera"] and len(after["selection"]) == 1
                assert after["studio"] != control_after["studio"]
                assert cross_instance_selection(after) == cross_instance_selection(control_after)
                assert after["picked"] == control_after["picked"]
                assert after_rgba == control_after_rgba and before_rgba == control_before_rgba
                assert after["history"] == before["history"]
    assert {p.name for p in evidence.iterdir()} == expected_files and len(expected_files) == 13
    return {"schema":"tria-r111-studio-scene-pointer-independent-v2","phase":phase,"oldRed":receipt["oldRed"],"fixed":receipt["fixed"],
            "healthy":2,"rawFiles":13,"source":source,"binding":meta(read(binding)),"compilerInputs":len(record["inputs"]["files"]),
            "compilerInputSha256":record["inputs"]["sha256"],"receipt":meta(read(evidence/"receipt.json")),"scope":receipt["scope"]}


if __name__ == "__main__":
    assert len(sys.argv) == 6 and sys.argv[5] in ("old", "new")
    print(json.dumps(verify(*(pathlib.Path(x).resolve() for x in sys.argv[1:5]),sys.argv[5]),sort_keys=True,indent=2))
