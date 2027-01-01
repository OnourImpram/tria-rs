#!/usr/bin/env python3
"""Verify exact current literal-source witness and scoped OLD/NEW raw markers."""
import hashlib
import json
from pathlib import Path
import re
import sys

OLD_SOURCE = "8fd3e213bb5dd48ab51506f6296b9219ba15ed5ec3ffff44fa5ec24d337d445d"
SEGMENTS = (
    ("scenes", b"const SCENES = [", b"// Exact scene-builder file"),
    ("replacement", b"function resetCamera() {", b"function resetGpuCanvas() {"),
    ("pointer", b"const pointers = new Map();", b"// Wire controls"),
    ("legacy-classification", b"let pendingLegacyImport = null;", b"function syncTexturedGltfControl() {"),
    ("legacy-request", b"async function loadAssetFiles(files) {", b"function chooseLocalTexturedTrio(files) {"),
    ("keyboard", b"// Keyboard shortcuts (1-9, 0 switch scenes;", b"new ResizeObserver("),
)
TITLES = (
    "R111_REQUIRED held ordinary move cannot orbit or pinch a replacement scene",
    "R111_REQUIRED unmodified pointer release cannot pick a replacement scene",
    "R111_POSITIVE ordinary down/up still picks the current scene",
    "R111_POSITIVE ordinary orbit still changes only the current camera",
    "R111_POSITIVE same-scene two-pointer pinch still changes zoom",
    "R111_POSITIVE fresh pointer after a replacement still picks the new scene",
    "R111_POSITIVE already owned gizmo capture is retired on replacement",
    "R111_POSITIVE a busy or rejected preset switch does not retire current ordinary pointer",
    "R111_POSITIVE in-place Radiance magic hydration retains ordinary gesture even with misleading file extension",
    "R111_POSITIVE failed local asset request retains ordinary gesture",
)


def h(b):
    return hashlib.sha256(b).hexdigest()


def meta(b):
    return {"bytes": len(b), "sha256": h(b)}


def source_marker(raw):
    result = {}
    for name, a, b in SEGMENTS:
        assert raw.count(a) == raw.count(b) == 1 and raw.index(a) < raw.index(b)
        result[name] = h(raw[raw.index(a):raw.index(b)])
    return {"sourceSha256": h(raw), "segments": result}


def same_view(a, b):
    return all(a[k] == b[k] for k in ("camera", "picks", "picked", "mode", "studio"))


def retired(state, ids):
    assert state["pointers"] == state["capture"] == [] and state["gizmo"] is None
    assert state["releases"] == [{"kind":"release","id":x,"pointers":[],"owner":None} for x in ids]


def verify(phase, source, stdout, stderr, status):
    old = phase == "old"
    assert status == (b"1\n" if old else b"0\n") and not stderr
    if old:
        assert h(source) == OLD_SOURCE
    text = stdout.decode()
    assert text.splitlines().count("TAP version 13") == 1
    m = re.findall(r"^# R111_STUDIO_POINTER_SOURCE (.+)$", text, re.M)
    assert len(m) == 1 and json.loads(m[0]) == source_marker(source)
    rows = re.findall(r"^(ok|not ok) (\d+) - (R111_.+)$", text, re.M)
    assert [(a,int(b),c) for a,b,c in rows] == [("not ok" if old and i<2 else "ok",i+1,n) for i,n in enumerate(TITLES)]
    assert tuple(re.findall(r"^# Subtest: (R111_.+)$", text, re.M)) == TITLES
    assert re.findall(r"^1\.\.(\d+)$", text, re.M) == ["10"]
    for n,v in (("tests",10),("suites",0),("pass",8 if old else 10),("fail",2 if old else 0),("cancelled",0),("skipped",0),("todo",0)):
        assert re.findall(rf"^# {n} (\d+)$",text,re.M) == [str(v)]
    marks = [json.loads(x) for x in re.findall(r"^# R111_POINTER_OWNERSHIP (.+)$",text,re.M)]
    assert [x["label"] for x in marks] == ["replacement-move"]*3+["replacement-release"]*2+["ordinary-pick","ordinary-orbit","ordinary-pinch","fresh-pick","legacy-gizmo-retirement","rejected-switch","rejected-switch","in-place-hdr","rejected-local"]
    move_oracles = [("preset",[7],[0.08,0.08,1,0],[-0.243,0.267,1,0]),
                    ("legacy",[7],[0.45,0.24,1,0],[0.127,0.427,1,0]),
                    ("preset",[7,8],[0.08,0.08,1,0],[0.08,0.08,3.0046260628866572,0])]
    for row,(route,ids,initial,diverged) in zip(marks[:3],move_oracles):
        a,b,c = row["before"],row["after"],row["final"]
        assert row["route"]==route and row["ids"]==ids and a["camera"]==initial and a["mode"]==(1 if route=="preset" else 10)
        assert a["picks"]==b["picks"]==c["picks"]==[] and a["picked"]==b["picked"]==c["picked"]=="—"
        assert a["studio"]==b["studio"]==c["studio"]==(2 if route=="preset" else 1)
        assert c["pointers"]==c["capture"]==[]
        if old:
            assert a["pointers"]==a["capture"]==ids and a["releases"]==[] and b["camera"]==c["camera"]==diverged
        else:
            retired(a,ids)
            assert same_view(a,b) and same_view(a,c)
    for row,route,initial in zip(marks[3:5],("preset","legacy"),([0.08,0.08,1,0],[0.45,0.24,1,0])):
        a,b=row["before"],row["after"]
        assert row["route"]==route and a["camera"]==b["camera"]==initial and a["picks"]==[] and a["picked"]=="—"
        assert a["studio"]==b["studio"]==(2 if route=="preset" else 1)
        assert b["pointers"]==b["capture"]==[]
        if old:
            assert a["pointers"]==a["capture"]==[7] and a["releases"]==[]
            assert b["picks"]==[[0,0]] and b["picked"]=="picked-"+str(b["studio"])
        else:
            retired(a,[7])
            assert same_view(a,b)
    # Independent named healthy raw outcomes: no reduced oracle/judgment.
    a,b,c,d,g,busy,rejected,hdr,failed=marks[5:]
    assert a["picks"]==[[0,0]] and a["picked"]=="picked-1" and a["pointers"]==[]
    assert b["camera"]==[0.327,0.467,1,0] and b["picks"]==[]
    assert c["camera"]==[0.65,0.28,3.0046260628866572,0] and c["picks"]==[]
    assert d["studio"]==2 and d["picks"]==[[0,0]] and d["picked"]=="picked-2"
    retired(g,[7]); assert g["studio"]==2 and g["gizmoEvents"]==[]
    assert busy["cause"]=="busy" and rejected["cause"]=="constructor"
    for q in (busy["after"],rejected["after"],hdr,failed):
        assert q["mode"]==0 and q["studio"]==1 and q["camera"]==[0.327,0.467,1,0] and q["picks"]==[]
    return {"schema":"tria-r111-studio-pointer-source-independent-v1","phase":phase,"scope":"literal source controlled VM with native spies; no browser, OS or physical GPU",
            "source":source_marker(source),"targets":2,"healthy":8,"oldRed":2 if old else 0,"fixed":0 if old else 2,
            "rawMarkers":14,"raw":meta(stdout),"stderr":meta(stderr),"exit":int(status)}


if __name__=="__main__":
    assert len(sys.argv)==6 and sys.argv[1] in ("old","new")
    print(json.dumps(verify(sys.argv[1],*(Path(x).read_bytes() for x in sys.argv[2:])),sort_keys=True,indent=2))
