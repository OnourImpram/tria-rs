#!/usr/bin/env python3
"""Join distinct actual R114 source and installed NEW TAP to admitted literal OLD."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy

OLD_SHA = "00a58c58571b23dbd4214e1977277873a795b1beaad7be46af2c1faebbc2eac2"
OLD_MARKERS = "fa73af9209975d27d9f1fe78419e5a9e75a55e9811d4ce01f0b6d82397d658bd"
RETAINED = "2b434bad1bfc9585d1e08cd7c305182214c960191a9dc11c4338fa1d670f250f"
GUARD_SHA = "aeac2528c9541fac29cb1afe1a1a8ea866c62357fcb4d4b4c76fd867d966812a"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def controls(root, old_path):
    gpath = root / "scripts/verify-r114-mtl-mapd.py"
    assert sha(gpath.read_bytes()) == GUARD_SHA
    g = runpy.run_path(str(gpath), run_name="r114_frozen_guard")
    old_wire = old_path.read_bytes()
    assert sha(old_wire) == OLD_SHA
    old = g["unique_json"](old_wire)
    literal = old["literal"]
    assert len(literal) == len(set(literal)) == 19
    assert sha("\n".join(literal).encode()) == OLD_MARKERS == old["markerSha256"]
    rec = [g["unique_json"](line) for line in literal]
    assert g["check_rows"](rec.copy(), g["fixtures"](root), True, True) == 8
    retained = [s for s, row in zip(literal, rec, strict=True) if row["group"] != "target"]
    assert len(retained) == 11 and sha("\n".join(retained).encode()) == RETAINED == old["retainedSha256"]
    return g, old, rec


def current_route(g, old, old_records, root, route, stdout, stderr, exit_path, executed, receipt_path):
    raw, err = stdout.read_bytes(), stderr.read_bytes()
    assert exit_path.read_bytes() == b"0\n" and not err
    result = g["web"](root, raw.decode("utf8", errors="strict"), "", 0, False, route, executed)
    receipt = (json.dumps(result, sort_keys=True) + "\n").encode()
    assert receipt_path.read_bytes() == receipt
    assert result["tests"] == result["passed"] == 4 and result["failed"] == result["divergences"] == 0
    assert result["rows"] == 19 and result["retained"] == 11
    literal, records = g["raw_records"](raw.decode(), "R114_MAPD_WEB ", False)
    assert len(literal) == len(set(literal)) == 19
    corrected, kept = 0, []
    for before, after, prev, now in zip(old["literal"], literal, old_records, records, strict=True):
        assert prev["case"] == now["case"] and prev["group"] == now["group"]
        if prev["group"] == "target":
            assert prev["observed"] == "none" and now["observed"] != "none" and before != after
            corrected += 1
        else:
            assert before == after
            kept.append(after)
    assert corrected == 8 and len(kept) == 11 and sha("\n".join(kept).encode()) == RETAINED
    return literal, {"route": route, "exit": 0, "stdoutBytes": len(raw), "stdoutSha256": sha(raw),
                     "stderrBytes": 0, "stderrSha256": sha(err), "receiptSha256": sha(receipt),
                     "markerSha256": result["markerSha256"], "executedFixtureSha256": result["executedFixtureSha256"],
                     "corrected": corrected, "literalRetained": len(kept), "retainedSha256": RETAINED}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--old-controls", type=Path, required=True)
    for route in ("source", "installed"):
        for name in ("stdout", "stderr", "exit", "fixture", "receipt"):
            p.add_argument(f"--{route}-{name}", type=Path, required=True)
    a = p.parse_args()
    g, old, records = controls(a.root, a.old_controls)
    results = []
    marker_streams = []
    args = vars(a)
    for route in ("source", "installed"):
        literal, result = current_route(g, old, records, a.root, route, *[
            args[f"{route}_{key}"] for key in ("stdout", "stderr", "exit", "fixture", "receipt")
        ])
        marker_streams.append(literal)
        results.append(result)
    assert marker_streams[0] == marker_streams[1]
    print(json.dumps({"oldControlsSha256": OLD_SHA, "frozenGuardSha256": GUARD_SHA,
                      "oldMarkerSha256": OLD_MARKERS, "oldRetainedSha256": RETAINED,
                      "literalCurrentSourceInstalledEqual": True, "corrected": 8, "retained": 11,
                      "routes": results, "scope": "actual raw TAP pair; fresh binding/canonical origin independently required"},
                     sort_keys=True))


if __name__ == "__main__":
    main()
