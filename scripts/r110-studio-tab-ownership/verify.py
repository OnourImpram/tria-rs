#!/usr/bin/env python3
"""Independent exact-current Studio tab witness. No browser invocation."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

IDS = ("tab-scenes", "tab-inspector", "tab-tree")
PANES = ("pane-scenes", "pane-inspector", "pane-tree")
FIXTURE = "scripts/r110-studio-tab-modifier-ownership.test.cjs"
FIXTURE_SHA = "2dab90d78cbab807732654af266f42da470fe120a739749bec2195d26795d0da"
HANDLER_SHA = "3a76e26ac43549e46316bcad988b7003580cd34812bf651bdf1a711ef247e4fe"
S = "scripts/r110-studio-tab-ownership/"
SCOPE = "trusted page-delivered Chromium keyboard and mouse, real Studio DOM/focus/ARIA, no OS navigation/AT/physical GPU claim"
MATRIX = (
    ("alt-left", 1, "Alt+ArrowLeft", "ArrowLeft", [True, False, False, False], 1, False),
    ("alt-right", 1, "Alt+ArrowRight", "ArrowRight", [True, False, False, False], 1, False),
    ("ctrl-home", 1, "Control+Home", "Home", [False, True, False, False], 1, False),
    ("meta-end", 1, "Meta+End", "End", [False, False, True, False], 1, False),
    ("ctrl-meta-left", 1, "Control+Meta+ArrowLeft", "ArrowLeft", [False, True, True, False], 1, False),
    ("left-wrap", 0, "ArrowLeft", "ArrowLeft", [False, False, False, False], 2, True),
    ("right-wrap", 2, "ArrowRight", "ArrowRight", [False, False, False, False], 0, True),
    ("home", 1, "Home", "Home", [False, False, False, False], 0, True),
    ("end", 1, "End", "End", [False, False, False, False], 2, True),
    ("left", 1, "ArrowLeft", "ArrowLeft", [False, False, False, False], 0, True),
    ("right", 1, "ArrowRight", "ArrowRight", [False, False, False, False], 2, True),
    ("shift-only", 1, "Shift+ArrowRight", "ArrowRight", [False, False, False, True], 2, True),
    ("enter", 1, "Enter", "Enter", [False, False, False, False], 1, False),
    ("space", 1, "Space", " ", [False, False, False, False], 1, False),
    ("escape", 1, "Escape", "Escape", [False, False, False, False], 1, False),
    ("letter", 1, "a", "a", [False, False, False, False], 1, False),
    ("click", 1, None, None, None, 2, False),
)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def meta(b):
    return {"bytes": len(b), "sha256": sha(b)}


def read(p):
    assert p.is_file() and p.resolve() == p and not p.is_symlink(), p
    return p.read_bytes()


def load(p):
    return json.loads(read(p))


def handler(b):
    first, last = b"function setActiveTab(paneId) {", b"function updateContextPanels() {"
    assert b.count(first) == b.count(last) == 1 and b.index(first) < b.index(last)
    return b[b.index(first):b.index(last)]


def current(root, pages, binding, evidence):
    git = lambda *a: subprocess.check_output(["git", "-C", str(root), *a])
    commit, tree = git("rev-parse", "HEAD", "HEAD^{tree}").decode().splitlines()
    assert commit == os.environ["GITHUB_SHA"] and not git("status", "--porcelain", "--untracked-files=no")
    runner = {"run": int(os.environ["GITHUB_RUN_ID"]), "attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]), "job": os.environ["GITHUB_JOB"]}
    assert runner["run"] > 0 and runner["attempt"] > 0 and runner["job"] == "build"
    files = [FIXTURE, S+"browser.cjs", S+"verify.py", S+"run-ordinary.sh", S+"ORDINARY.md", "apps/studio/index.html"]
    pins = {}
    for name in files:
        b = read(root / name)
        assert b == git("show", "HEAD:"+name), name
        pins[name] = meta(b)
    assert pins[FIXTURE]["sha256"] == FIXTURE_SHA
    source = read(root / "apps/studio/index.html")
    html = read(pages / "studio/index.html")
    assert sha(handler(source)) == HANDLER_SHA and handler(source) == handler(html)
    prep = load(evidence / "prepare.stdout")
    assert prep["schema"] == "tria-r109-studio-metallic-ordinary-v1"
    assert prep["source"] == {"commit": commit, "tree": tree}
    assert prep["runner"] == prep["compileOrigin"] == runner and prep["reusedCurrentPagesBuild"] is True
    assert prep["binding"] == meta(read(binding)) and prep["studio"] == meta(html)
    assert len(prep["pagesFiles"]) == 37
    assert prep["sourcePins"]["apps/studio/index.html"] == pins["apps/studio/index.html"]
    for name, h in prep["pagesFiles"].items():
        assert meta(read(pages / name)) == h, name
    return {"source": prep["source"], "runner": runner, "studio": meta(html), "fixture": pins[FIXTURE],
            "handlerSha256": HANDLER_SHA, "sourcePins": pins, "prepared": meta(read(evidence / "prepare.stdout")), "reusedCurrentPagesBuild": True, "pagesFiles": 37}


def tabs(index):
    return [{"id": name, "role": "tab", "controls": PANES[i], "selected": str(i == index).lower(),
             "tabIndex": 0 if i == index else -1} for i, name in enumerate(IDS)]


def panes(index):
    return [{"id": name, "role": "tabpanel", "labelledBy": IDS[i], "hidden": i != index}
            for i, name in enumerate(PANES)]


def check_state(state, index, url):
    assert set(state) == {"focus", "tabs", "panes", "address", "runtime"}
    assert state["focus"] == IDS[index] and state["tabs"] == tabs(index) and state["panes"] == panes(index)
    a, r = state["address"], state["runtime"]
    assert set(a) == {"url", "timeOrigin", "historyLength", "navigations"} and a["url"] == url
    assert type(a["historyLength"]) is int and a["historyLength"] > 0 and a["navigations"] == 1
    assert isinstance(a["timeOrigin"], (float, int)) and a["timeOrigin"] > 0
    assert set(r) == {"ready", "backend", "forcedCpu", "scene", "visible", "serial"}
    assert r["ready"] is r["forcedCpu"] is r["visible"] is True and r["backend"] == "CPU · Rust/WASM" and r["scene"] == 0
    assert type(r["serial"]) is int and r["serial"] > 0


def check_record(row, spec, url):
    rid, initial, chord, key, mods, target, prevented = spec
    assert set(row) == {"id", "initial", "chord", "key", "mods", "target", "prevented", "before", "after", "keys", "clicks", "principal"}
    assert [row[n] for n in ("id", "initial", "chord", "key", "mods", "target", "prevented")] == list(spec)
    check_state(row["before"], initial, url)
    check_state(row["after"], target, url)
    assert row["before"]["address"] == row["after"]["address"]
    assert row["before"]["runtime"]["scene"] == row["after"]["runtime"]["scene"]
    keys = row["keys"]
    principal = [e for e in keys if e["key"] == key]
    assert principal == row["principal"]
    assert all(e["trusted"] is True and e["repeat"] is False for e in keys)
    if chord:
        principal_expected = {"key": key, "id": IDS[initial], "trusted": True, "repeat": False, "prevented": prevented,
                              "alt": mods[0], "ctrl": mods[1], "meta": mods[2], "shift": mods[3], "altGraph": False}
        assert principal == [principal_expected]
        names = ("Alt", "Control", "Meta", "Shift")
        active = [False] * 4
        extra = []
        for i, name in enumerate(names):
            if mods[i]:
                active[i] = True
                extra.append({"key": name, "id": IDS[initial], "trusted": True, "repeat": False, "prevented": False,
                              "alt": active[0], "ctrl": active[1], "meta": active[2], "shift": active[3], "altGraph": False})
        assert keys == extra + [principal_expected]
    else:
        assert keys == []
    assert row["clicks"] == ([{"id": IDS[target], "trusted": True}] if rid in ("enter", "space", "click") else [])


def verify_pure(source, e):
    assert read(e / "pure.exit") == b"0\n" and not read(e / "pure.stderr")
    text = read(e / "pure.stdout").decode()
    marker = re.findall(r"^# R110_STUDIO_TAB_SOURCE (.+)$", text, re.M)
    assert len(marker) == 1 and json.loads(marker[0]) == {"sourceSha256": source["sourcePins"]["apps/studio/index.html"]["sha256"],
                                                           "handlerSha256": HANDLER_SHA, "tabs": [list(x) for x in zip(IDS, PANES)]}
    assert text.splitlines().count("TAP version 13") == 1
    results = re.findall(r"^(ok|not ok) (\d+) - (R110_(REQUIRED|POSITIVE) .+)$", text, re.M)
    assert len(results) == 14 and [int(x[1]) for x in results] == list(range(1, 15))
    assert all(x[0] == "ok" for x in results) and len({x[2] for x in results}) == 14
    labels = (
        "R110_REQUIRED Alt+Left browser-back chord is not owned by Studio tabs",
        "R110_REQUIRED Alt+Right browser-forward chord is not owned by Studio tabs",
        "R110_REQUIRED Ctrl+Home document-navigation chord is not owned by Studio tabs",
        "R110_REQUIRED Meta+End document-navigation chord is not owned by Studio tabs",
        "R110_REQUIRED AltGraph navigation event is not owned by Studio tabs",
        "R110_REQUIRED mixed Ctrl+Meta navigation chord is not owned by Studio tabs",
        "R110_POSITIVE plain Left wraps first to last and updates aria/panes/focus",
        "R110_POSITIVE plain Right wraps last to first and updates aria/panes/focus",
        "R110_POSITIVE plain Home selects first tab",
        "R110_POSITIVE plain End selects last tab",
        "R110_POSITIVE plain Left from middle selects previous tab",
        "R110_POSITIVE plain Right from middle selects next tab",
        "R110_POSITIVE Enter/Space/non-navigation keys are not consumed",
        "R110_POSITIVE click route still updates only selected tab and pane",
    )
    assert tuple(x[2] for x in results) == labels
    assert tuple(re.findall(r"^# Subtest: (.+)$", text, re.M)) == labels
    assert [x[3] for x in results].count("REQUIRED") == 6 and [x[3] for x in results].count("POSITIVE") == 8
    for n, count in (("tests", 14), ("suites", 0), ("pass", 14), ("fail", 0), ("cancelled", 0), ("skipped", 0), ("todo", 0)):
        assert re.findall(rf"^# {n} (\d+)$", text, re.M) == [str(count)]
    assert re.findall(r"^1\.\.(\d+)$", text, re.M) == ["14"]
    return {"required": 6, "healthy": 8, "raw": meta(read(e / "pure.stdout"))}


def verify(root, pages, binding, e):
    source = current(root, pages, binding, e)
    assert source == load(e / "current.stdout")
    pure = verify_pure(source, e)
    assert read(e / "browser.exit") == b"0\n" and not read(e / "browser.stderr")
    b = load(e / "browser.stdout")
    assert b["schema"] == "tria-r110-studio-tab-browser-v1" and b["scope"] == SCOPE
    for n in ("source", "runner", "studio", "prepared"):
        assert b[n] == source[n]
    assert b["browser"] == "151.0.7922.34" and b["playwright"] == "1.62.1"
    assert b["modified"] == 5 and b["healthy"] == 12 and b["controlledOnly"] == ["AltGraph"]
    assert b["signals"] == {k: [] for k in ("pageErrors", "consoleErrors", "external", "requestFailed", "http", "unexpectedNavigation")}
    nav = b["history"]
    assert nav["currentIndex"] == nav["finalCurrentIndex"] == 0 and nav["entries"] == nav["finalEntries"] and len(nav["entries"]) == 1
    entry_id, url = nav["entries"][0]
    assert type(entry_id) is int and entry_id > 0
    assert re.fullmatch(r"http://127\.0\.0\.1:[1-9]\d*/tria-rs/studio/\?scene=gltf-pbr-gallery&keep=r110-tab-ownership#cpu", url)
    records = b["records"]
    assert [x["id"] for x in records] == [x[0] for x in MATRIX]
    assert {p.name for p in (e / "raw").iterdir()} == {x[0]+".json" for x in MATRIX}
    for spec, entry in zip(MATRIX, records):
        filename = spec[0]+".json"
        raw = read(e / "raw" / filename)
        assert entry == {"id": spec[0], "raw": {"file": filename, **meta(raw)}}
        check_record(json.loads(raw), spec, url)
    return {"schema": "tria-r110-studio-tab-independent-v1", "source": source, "controlled": pure,
            "browser": {"modified": 5, "healthy": 12, "rawFiles": 17, "controlledOnly": ["AltGraph"], "receipt": meta(read(e / "browser.stdout"))},
            "scope": SCOPE}


if __name__ == "__main__":
    assert len(sys.argv) == 6 and sys.argv[1] in ("current", "verify")
    args = tuple(Path(x).resolve() for x in sys.argv[2:])
    result = current(*args) if sys.argv[1] == "current" else verify(*args)
    print(json.dumps(result, sort_keys=True, indent=2))
