#!/usr/bin/env python3
"""Strict replay of the exact two historical originals, then independent same-host pair."""
import collections
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys

HERE = Path(__file__).resolve().parent
FROZEN = runpy.run_path(str(HERE / "verify.py"))
MODES = ("full1", "full4", "tier1")
TARGETS = ("z-turn", "z-negative", "z-scaled", "z-fallback", "x-turn")
PRIOR = json.loads((HERE / "prior-actual.json").read_bytes())
ANCHOR = json.loads((HERE / "historical-r80.json").read_bytes())


def digest(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def files_exact(root, map_name):
    assert root.is_dir() and not root.is_symlink()
    paths = sorted(root.rglob("*"))
    assert all(not p.is_symlink() and (p.is_dir() or p.is_file()) for p in paths)
    actual = {p.relative_to(root).as_posix(): digest(p.read_bytes()) for p in paths if p.is_file()}
    expected = json.loads((HERE / map_name).read_bytes())
    assert actual == expected, (sorted(actual.keys() ^ expected.keys()),
        sorted(k for k in actual.keys() & expected.keys() if actual[k] != expected[k]))
    m = "".join(f'{actual[n]["sha256"]}  {n}\n'
                for n in sorted(actual, key=Path) if n != "MANIFEST.sha256").encode()
    assert m == (root / "MANIFEST.sha256").read_bytes()
    return actual


def evaluate(root, old):
    return {
        "primary": FROZEN["primary"](root, old),
        "r80": FROZEN["retained_r80"](root),
        "r14": FROZEN["retained_r14"](root),
    }


def differences(old, current, prefix):
    oa = {p.relative_to(old).as_posix(): p for p in (old / prefix).iterdir()}
    ca = {p.relative_to(current).as_posix(): p for p in (current / prefix).iterdir()}
    assert oa.keys() == ca.keys()
    result = {}
    for name in sorted(oa):
        a, b = oa[name].read_bytes(), ca[name].read_bytes()
        assert len(a) == len(b)
        if a != b:
            d = collections.Counter(y-x for x,y in zip(a,b) if x != y)
            result[name] = {"old": digest(a), "failed": digest(b), "differingBytes": sum(d.values()),
                            "minDelta": min(d), "maxDelta": max(d)}
    return result


def adapters(root):
    output = []
    for filename, marker in (("primary.log", "R82_SPLAT_QUAT_ADAPTER"),
                             ("r80.log", "R80_SPLAT_SORT_ADAPTER")):
        rows = re.findall(marker + r"[^\n]+", (root/filename).read_text())
        assert len(rows) == 3
        for row, mode in zip(rows, MODES):
            assert f"mode={mode} " in row and "llvmpipe" in row and "device_type: Cpu" in row
            assert "backend: Vulkan" in row
        output.extend(rows)
    return output


def reference(root, old):
    results = {}
    for mode in MODES:
        for name in TARGETS:
            # The independent authored reference is the opposite shape in the legacy path.
            vertical = name == "x-turn" if old else name != "x-turn"
            direction = "vertical" if vertical else "horizontal"
            target = (root/"raw"/f"{mode}-{name}.rgba").read_bytes()
            ref = (root/"raw"/f"{mode}-projected-{direction}.rgba").read_bytes()
            assert target == ref, (mode, name, direction)
            results[f"{mode}-{name}"] = {"reference": direction, **digest(target)}
    assert len(results) == 15
    return results


def historical(old, failed):
    om = files_exact(old, "old-members.json")
    fm = files_exact(failed, "failed-members.json")
    assert len(om) == 219 and len(fm) == 226
    a, b = evaluate(old, True), evaluate(failed, False)
    assert a["r80"]["raw"] == ANCHOR and b["r80"]["raw"] != ANCHOR
    assert (old/"primary.exit").read_bytes() == b"101\n"
    assert (failed/"primary.exit").read_bytes() == b"0\n"
    assert (failed/"guard.exit").read_bytes() == (failed/"runner.exit").read_bytes() == b"1\n"
    assert (failed/"verified.json").read_bytes() == b""
    assert 'assert anchor == result["r80"]["raw"]' in (failed/"guard.log").read_text()
    assert (failed/"old-guard-replayed.json").read_bytes() == (old/"verified.json").read_bytes()
    assert (failed/"old-manifest.sha256").read_bytes() == (old/"MANIFEST.sha256").read_bytes()
    assert adapters(old) == adapters(failed)
    primary = differences(old, failed, "raw")
    r80 = differences(old, failed, "r80-raw")
    assert primary == {**PRIOR["originalTargetChanges"], **PRIOR["originalUnexpectedPrimary"]}
    assert r80 == PRIOR["originalUnexpectedR80"]
    assert len(primary) == 48 and len(r80) == 21
    return {"old": PRIOR["priorOld"], "failed": PRIOR["priorFailed"],
            "primaryDifference": primary, "r80Difference": r80,
            "oldReferences": reference(old, True), "failedReferences": reference(failed, False),
            "oldManifest": om["MANIFEST.sha256"], "failedManifest": fm["MANIFEST.sha256"],
            "oldMemberCount": len(om), "failedMemberCount": len(fm),
            "adapterRows": adapters(old), "originalFailurePreserved": True}


def pair(old, current, prior_old, prior_failed):
    hist = historical(prior_old, prior_failed)
    a,b = evaluate(old, True),evaluate(current, False)
    assert adapters(old) == adapters(current) == hist["adapterRows"], "adapter changed"
    primary = differences(old, current, "raw")
    r80 = differences(old,current,"r80-raw")
    intended = {f"raw/{m}-{n}.{e}" for m in MODES for n in TARGETS for e in ("rgba","packed")}
    assert set(primary) == intended, (sorted(set(primary)-intended),sorted(intended-set(primary)))
    assert not r80, sorted(r80)
    assert a["r14"]["tests"] == b["r14"]["tests"] and a["r14"]["controls"] == b["r14"]["controls"] == 48
    return {"historicalOriginals":hist,"sameHost": {
        "primaryChanged":len(primary),"primaryRetained":len(a["primary"]["raw"])-len(primary),
        "r80Retained":len(a["r80"]["raw"]),"r14ControlsEach":48,
        "primaryDifference":primary,"oldReferences":reference(old,True),"desiredReferences":reference(current,False),
        "oldPrimary":a["primary"]["raw"],"currentPrimary":b["primary"]["raw"],
        "oldR80":a["r80"]["raw"],"currentR80":b["r80"]["raw"],
        "oldVsOriginalPrimary":differences(prior_old,old,"raw"),
        "oldVsOriginalR80":differences(prior_old,old,"r80-raw"),
        "currentVsFailedPrimary":differences(prior_failed,current,"raw"),
        "currentVsFailedR80":differences(prior_failed,current,"r80-raw"),
        "adapterRows":adapters(old)}}


command,*paths=sys.argv[1:]
paths=list(map(Path,paths))
if command=="historical" and len(paths)==2:
    result=historical(*paths)
elif command=="pair" and len(paths)==4:
    result=pair(*paths)
else:
    raise SystemExit("historical OLD FAILED or pair SAME_OLD SAME_CURRENT ORIGINAL_OLD ORIGINAL_FAILED")
print(json.dumps(result,indent=2,sort_keys=True))
