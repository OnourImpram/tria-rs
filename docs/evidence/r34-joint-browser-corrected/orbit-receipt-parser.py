#!/usr/bin/env python3
"""Independently classify the corrected R34 actual orbit witness. Strict green only."""
import hashlib
import json
import math
import re
import sys
from pathlib import Path

ENTRIES = ("cpu", "asset-module")
CASES = (
    "rejected-replacement-normal-up", "explicit-dispose",
    "different-element-replacement", "same-element-replacement", "engine-dispose",
)
EXPECTED_FILES = {
    "package.json": (1455, "ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840"),
    "src/controls.ts": (11270, "d12c36375b084dfa1539dfe03aa12610e8f8abc7a51b561fb9b32ce6adc1e374"),
    "dist/controls.js": (11243, "de4355f5a564800a32411db0c71988fbc015aed3f7d173dad2397994525cf150"),
    "dist/engine.js": (62573, "7d58b9798217934494758f5256777d3e35fcf3c799718f231f4a83ceac9289e9"),
    "dist/index.js": (6330, "cd94d5ce8d3df85d4ca290e903635651459d07a5a7f2cb41a64e4a75fa9fc04c"),
    "dist/gpu.js": (16288, "fda1983dc956e7414a80be13c0336918514c9c6add4f5b646ab797174e7a8dcb"),
    "wasm/BUILD_BINDING.json": (25912, "2adf1bd4358a617d0fbc9b1489eb1b7e9b276a96b82f32765c1470e1deab16ab"),
    "wasm/SOURCES.sha256": (21736, "81e5efde9bb011dafaa1c85f1c92095ba35db70e0dc698283edaec3d6ac39668"),
    "wasm/tria_wasm.js": (74730, "40ffdfd499f22586b2088a3028cee028ffccdcbdc07a38c0d02e217b3d2d4ad9"),
    "wasm/tria_wasm_gpu.js": (251010, "c938dc7f33949289566c3df1d8243172cd66d61714181de359d963a40f69a968"),
    "wasm/tria_wasm_bg.wasm": (1529154, "43d1be13dd688b937d9d43fbc760100e744972b5bd1a2bd188bbfce2fc59b01c"),
    "wasm/tria_wasm_gpu_bg.wasm": (4682930, "c825ab6a4617e99fede9172f04ef06f9be6e634094f2bb8101b647296d98bac2"),
}
REFERENCE = {
    "commit": "24bcced9a118e8e28f3cd8eefd10a0324347a1a2",
    "tree": "c4ba52bca66eb2f57af3b8b81946d25cc8683bb2",
    "controlsBlob": "0f6169e43a378f4930d2d4b83b1a8b753a88917e",
    "distControlsSha256": EXPECTED_FILES["dist/controls.js"][1],
    "freshRun": 51647747491, "freshJob": 159645814208, "artifactId": 17792872916,
    "archiveSha256": "e636013a08206adc908f42e8d46971948d88214a2d3dfaf32c6d4a3ea0493e99",
    "npmSha256": "fd756c096b89a607ae0a689325fb3ad2f7065285c8616d94dcd60bd25fd1f52b",
    "bindingInputs": "dd03a5b72f237ad8c376a58390e271397328e5e03300a2e2916a34c0cbe413ad",
    "cpuWasm": EXPECTED_FILES["wasm/tria_wasm_bg.wasm"][1],
    "assetWasm": EXPECTED_FILES["wasm/tria_wasm_gpu_bg.wasm"][1],
    "unchangedPackageFiles": {
        k: EXPECTED_FILES[k][1] for k in (
            "package.json", "dist/engine.js", "dist/index.js", "dist/gpu.js",
            "wasm/BUILD_BINDING.json", "wasm/SOURCES.sha256",
            "wasm/tria_wasm.js", "wasm/tria_wasm_gpu.js",
        )
    },
}
POINTS = {"A": (100, 90), "B": (330, 90)}
TYPES = {"pointerdown", "pointermove", "pointerup", "pointercancel",
         "gotpointercapture", "lostpointercapture"}

def digest(b):
    return hashlib.sha256(b).hexdigest()

def number(x):
    return type(x) in (int, float) and math.isfinite(x)

def flags(s, a, b):
    assert s["captures"] == {"A": a, "B": b}
    assert all(type(s["captures"][k]) is bool for k in ("A", "B"))

def styles(s, a, b):
    assert s["styles"] == {"A": a, "B": b}

def pose(p):
    assert set(p) == {"eye", "target", "fovY", "near", "far"}
    assert len(p["eye"]) == len(p["target"]) == 3
    assert all(number(x) for x in p["eye"] + p["target"] + [p["fovY"], p["near"], p["far"]])

def step(x, moved, before, reconstruction=False):
    for k in ("before", "after", "settled"):
        pose(x[k])
    assert x["before"] == before and x["changed"] is moved
    assert x["drained"] is False and x["settled"] == x["after"]
    distance = math.dist(x["before"]["eye"], x["after"]["eye"])
    if moved:
        assert distance > .01
    elif reconstruction:
        assert distance <= 2e-5
        assert all(x["before"][k] == x["after"][k] for k in ("target", "fovY", "near", "far"))
    else:
        assert x["before"] == x["after"]
    return x["after"]

def exact_event(rows, kind):
    matched = [r for r in rows if r["type"] == kind]
    assert len(matched) == 1, (kind, len(matched))
    return matched[0]

def identity(rows, pointer):
    assert rows
    assert all(r["id"] == pointer for r in rows)

def no_lost(rows):
    assert not any(r["type"] == "lostpointercapture" for r in rows)

def validate_case(row, origin):
    entry, name = row["entry"], row["name"]
    assert row["completed"] is True and row["pageErrors"] == []
    assert not any(k in row for k in ("error", "cleanupError", "traceError", "disposeError"))
    req = row["requests"]
    assert req and all(u.startswith(origin + "/") for u in req)
    suffix, other = ("", "_gpu") if entry == "cpu" else ("_gpu", "")
    assert origin + "/dist/controls.js" in req
    assert origin + "/wasm/tria_wasm" + suffix + "_bg.wasm" in req
    assert origin + "/wasm/tria_wasm" + other + "_bg.wasm" not in req
    scope = row["scope"]
    assert scope["moduleVersion"] == "1.0.0" and scope["secureContext"] is True and scope["hidden"] is False
    assert scope["body"] == {"A": "A", "B": "B"}
    styles(scope, "none", "pan-x")
    pose(scope["camera"])
    assert scope["camera"]["eye"] == [0, 0, 4] and scope["camera"]["target"] == [0, 0, 0]

    trace = row["rawTrace"]
    assert trace and all(
        r["type"] in TYPES and r["trusted"] is True and r["pointerType"] == "mouse"
        and type(r["id"]) is int and r["id"] >= 0
        and type(r["buttons"]) is int and r["buttons"] in (0, 1)
        and number(r["x"]) and number(r["y"])
        and set(r["captures"]) == {"A", "B"} and all(type(v) is bool for v in r["captures"].values())
        for r in trace
    )
    covered = set()

    def section(start, end, claimed):
        assert type(start) is type(end) is int and 0 <= start < end <= len(trace)
        actual = trace[start:end]
        assert actual == claimed
        indices = set(range(start, end))
        assert covered.isdisjoint(indices)
        covered.update(indices)
        return actual

    def drag(x, target, cam):
        assert x["target"] == target
        p = x["id"]
        rows = section(x["offset"], x["after"]["events"], x["rows"])
        identity(rows, p)
        d = exact_event(rows, "pointerdown")
        g = exact_event(rows, "gotpointercapture")
        m = exact_event(rows, "pointermove")
        assert len(rows) == 3 and rows.index(d) < rows.index(g) < rows.index(m)
        assert all(e["target"] == target for e in (d, g, m))
        assert d["buttons"] == m["buttons"] == 1 and d["hit"] == m["hit"] == target
        assert (d["x"], d["y"]) == POINTS[target]
        assert (m["x"], m["y"]) == (POINTS[target][0] + 16, POINTS[target][1] + 7)
        assert m["captures"][target] is True
        assert x["offset"] < x["justDown"]["events"] <= x["after"]["events"]
        flags(x["justDown"], target == "A", target == "B")
        flags(x["after"], target == "A", target == "B")
        assert x["justDown"]["camera"] == x["after"]["camera"] == cam
        no_lost(rows)
        return p, step(x["update"], True, cam)

    def normal_up(x, p, capture_target, expect_loss, cam):
        assert x["expectLoss"] is expect_loss and x["captureTarget"] == capture_target
        rows = section(x["offset"], x["after"]["events"], x["rows"])
        identity(rows, p)
        u = exact_event(rows, "pointerup")
        m = exact_event(rows, "pointermove")
        assert u["buttons"] == 0 and u["target"] == capture_target
        assert (m["x"], m["y"], m["buttons"], m["target"], m["hit"]) == (333, 92, 0, "B", "B")
        if expect_loss:
            l = exact_event(rows, "lostpointercapture")
            assert len(rows) == 3 and l["target"] == capture_target
            assert rows.index(u) < rows.index(l)
        else:
            no_lost(rows)
            assert len(rows) == 2
        flags(x["after"], False, False)
        assert x["after"]["camera"] == cam

    p, prior = drag(row["initial"], "A", scope["camera"])
    immediate, cross = row["immediate"], row["cross"]
    assert row["initial"]["after"]["events"] <= immediate["events"] <= cross["after"]["events"]
    rows = section(row["initial"]["after"]["events"], cross["after"]["events"], cross["events"])
    identity(rows, p)
    m = exact_event(rows, "pointermove")
    assert (m["x"], m["y"], m["buttons"], m["hit"]) == (330, 90, 1, "B")
    assert not any(e["type"] in ("pointerdown", "pointerup", "pointercancel", "gotpointercapture") for e in rows)

    if name == CASES[0]:
        assert row["rejection"]["rejected"] is True
        assert "minDistance <= maxDistance" in row["rejection"]["error"]["message"]
        assert row["outcome"] == "healthy-rejected-replacement"
        flags(immediate, True, False)
        flags(cross["after"], True, False)
        styles(immediate, "none", "pan-x")
        assert immediate["camera"] == cross["after"]["camera"] == prior
        assert m["target"] == "A" and m["captures"] == {"A": True, "B": False}
        assert len(rows) == 1
        no_lost(rows)
        camera_after = step(cross["update"], True, prior)
        outcome = "healthy-rejected-replacement"
        normal_up(row["up"], p, "A", True, camera_after)
        fresh_target = "B"
    else:
        same, different = name == CASES[3], name == CASES[2]
        styles(immediate, "none" if same else "pan-y", "none" if different else "pan-x")
        assert immediate["camera"] == (None if name == CASES[4] else prior)
        assert cross["after"]["camera"] == immediate["camera"]
        a = immediate["captures"].get("A")
        if a is True:
            flags(immediate, True, False)
            flags(cross["after"], True, False)
            assert m["target"] == "A" and m["captures"] == {"A": True, "B": False}
            assert len(rows) == 1
            no_lost(rows)
            outcome = "retained-old-capture"
        elif a is False:
            flags(immediate, False, False)
            flags(cross["after"], False, False)
            l = exact_event(rows, "lostpointercapture")
            assert len(rows) == 2 and l["target"] == "A" and rows.index(l) < rows.index(m)
            assert m["target"] == "B" and m["captures"] == {"A": False, "B": False}
            outcome = "released-before-up"
        else:
            raise AssertionError("invalid immediate capture flag")
        assert row["outcome"] == outcome
        if name == CASES[4]:
            assert "update" not in cross
            camera_after = None
        else:
            camera_after = step(cross["update"], False, prior, reconstruction=same or different)
        retained = outcome == "retained-old-capture"
        normal_up(row["up"], p, "A" if retained else "B", retained, camera_after)
        fresh_target = "A" if same else "B"

    assert row["freshTarget"] == fresh_target
    flags(row["beforeFresh"], False, False)
    styles(row["beforeFresh"], "none" if fresh_target == "A" else "pan-y",
           "none" if fresh_target == "B" else "pan-x")
    fresh_camera = row["beforeFresh"]["camera"]
    if name == CASES[4]:
        assert fresh_camera == scope["camera"]  # independently initialized engine
    else:
        assert fresh_camera == camera_after
    f, after_fresh = drag(row["fresh"], fresh_target, fresh_camera)
    normal_up(row["freshUp"], f, fresh_target, True, after_fresh)
    assert row["finalStyles"] == {"A": "pan-y", "B": "pan-x"}
    # No hidden capture/down/up/cancel or held movement may occur outside one
    # of the exact independently verified slices. Idle position moves are fine.
    for i, event in enumerate(trace):
        if i not in covered:
            assert event["type"] == "pointermove" and event["buttons"] == 0
    return outcome

def main():
    evidence, exit_file, receipt_file = map(Path, sys.argv[1:4])
    receipt = {"schema": 1, "classification": "inconclusive", "classificationVerified": False,
               "targetPass": False, "scope": "Actual Chromium held mouse capture in both R33 SDK modules with isolated corrected TS controls emission, CPU camera only",
               "reference": REFERENCE, "cases": [], "fileSha256": {}}
    try:
        # These pins must come from the independently verified strict combined
        # tsc/overlay preparation receipt BEFORE running the browser. They are
        # not learned from the runtime report being verified here.
        assert len(sys.argv) == 6
        emitted_bytes, emitted_sha256 = int(sys.argv[4]), sys.argv[5]
        assert emitted_bytes > 0 and re.fullmatch(r"[0-9a-f]{64}", emitted_sha256)
        assert emitted_sha256 != REFERENCE["distControlsSha256"]
        fixed_blob = "17f42897f8044c6ce11e2307c65d4d5ae2d75eae"
        runtime_files = dict(EXPECTED_FILES)
        runtime_files["src/controls.ts"] = (11747, "681b5004dc0d2b55cc9f3f6d2f206b6e73ec67ac96080bfe003e1d4cfe22fe3c")
        runtime_files["dist/controls.js"] = (emitted_bytes, emitted_sha256)
        receipt["correctedControls"] = {"sourceBlob": fixed_blob, "sourceBytes":11747,
            "sourceSha256":runtime_files["src/controls.ts"][1],
            "emittedBytes":emitted_bytes, "emittedSha256":emitted_sha256}
        code = int(exit_file.read_text().strip())
        receipt["originalExit"] = code
        expected_paths = {"report.json"} | {entry + "-" + case + ".json" for entry in ENTRIES for case in CASES}
        assert evidence.is_dir() and {x.name for x in evidence.iterdir()} == expected_paths
        for f in evidence.iterdir():
            assert f.is_file() and not f.is_symlink()
            receipt["fileSha256"][f.name] = digest(f.read_bytes())
        report = json.loads((evidence / "report.json").read_bytes())
        assert report["schema"] == 1 and report["reference"] == REFERENCE
        assert report["files"] == {k: {"bytes": n, "sha256": h} for k, (n, h) in runtime_files.items()}
        assert report["controlsIdentity"] == {
            "sourceBlob": fixed_blob, "expectedControlsBlob": fixed_blob,
            "expectedDistControlsSha256": emitted_sha256,
        }
        assert "error" not in report and "browserCloseError" not in report
        assert re.fullmatch(r"\d+\.\d+\.\d+\.\d+", report["browser"])
        assert re.fullmatch(r"v\d+\.\d+\.\d+", report["node"])
        receipt.update(browser=report["browser"], node=report["node"], rawStatus=report["status"])
        origin = report["origin"]
        assert re.fullmatch(r"http://127\.0\.0\.1:\d+", origin)
        expected_order = [(entry, case) for entry in ENTRIES for case in CASES]
        assert [(r["entry"], r["name"]) for r in report["rows"]] == expected_order
        outcomes = []
        for row in report["rows"]:
            name = row["entry"] + "-" + row["name"] + ".json"
            assert row == json.loads((evidence / name).read_bytes())
            outcome = validate_case(row, origin)
            outcomes.append(outcome)
            receipt["cases"].append({"entry": row["entry"], "name": row["name"], "outcome": outcome,
                                     "rawEvents": len(row["rawTrace"]), "sha256": receipt["fileSha256"][name]})
        traffic = report["serverRequests"]
        assert all(r["method"] == "GET" and (r["url"] in ("/", "/favicon.ico") or r["url"].startswith(("/dist/", "/wasm/"))) for r in traffic)
        assert sum(r["url"] == "/" for r in traffic) == 10
        assert sum(r["url"] == "/dist/controls.js" for r in traffic) == 10
        assert sum(r["url"] == "/wasm/tria_wasm_bg.wasm" for r in traffic) == 5
        assert sum(r["url"] == "/wasm/tria_wasm_gpu_bg.wasm" for r in traffic) == 5
        assert outcomes.count("healthy-rejected-replacement") == 2
        if outcomes.count("retained-old-capture") == 8:
            assert code == 1 and report["status"] == "OBSERVED_ORBIT_CAPTURE_RETAINED" and report["pass"] is False
            receipt.update(classification="correction_remains_guarded_red", classificationVerified=True, targetPass=False)
        elif outcomes.count("released-before-up") == 8:
            assert code == 0 and report["status"] == "ORBIT_CAPTURE_RELEASED" and report["pass"] is True
            receipt.update(classification="confirmed_corrected_green", classificationVerified=True, targetPass=True)
        else:
            raise AssertionError(("mixed/inconclusive", outcomes))
        receipt.update(actualCases=10, independentControls=2, heldTargets=8,
                       actualServerRequests=len(traffic), exactFiles=len(expected_paths))
    except Exception as error:
        receipt.update(classification="inconclusive", classificationVerified=False,
                       targetPass=False, validationError=str(error) or type(error).__name__)
    receipt_file.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2))
    # A repeat of the verified red is recorded but cannot pass the correction.
    return 0 if receipt["classificationVerified"] and receipt["targetPass"] else 1

if __name__ == "__main__":
    sys.exit(main())
