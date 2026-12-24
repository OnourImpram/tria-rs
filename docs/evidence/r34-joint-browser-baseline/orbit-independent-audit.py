#!/usr/bin/env python3
"""Read-only independent audit of the original R34 joint browser evidence ZIP.
Usage: python3 audit-orbit-baseline.py ORIGINAL.zip EXACT_ORBIT_BASELINE_PARSER.py
No extraction, product execution, compilation, browser, or network.
"""
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

raw = Path(sys.argv[1]).read_bytes()
parser = Path(sys.argv[2]).read_bytes()
digest = lambda b: hashlib.sha256(b).hexdigest()
assert len(raw) == 114906 and digest(raw) == "b2cc523b431ee269c0a1c1f1c8e94518053605b7fbf3caea25750e833f7e48f3"
assert len(parser) == 15977 and digest(parser) == "8d3b5b4b360fff7a1f91bf5230b186c542f2568117d3317c587e10d7d15c42d5"
from io import BytesIO
z = zipfile.ZipFile(BytesIO(raw))
files = z.namelist()
assert len(files) == len(set(files)) == 85 and z.testzip() is None
manifest = {}
for line in z.read("SHA256SUMS").decode().splitlines():
    d, n = line.split("  ", 1)
    assert n not in manifest and re.fullmatch("[0-9a-f]{64}", d)
    manifest[n] = d
assert set(manifest) == set(files) - {"SHA256SUMS"} and len(manifest) == 84
for n, d in manifest.items():
    assert digest(z.read(n)) == d

ns = {"__name__": "independent_readonly"}
exec(compile(parser, "orbit_receipt", "exec"), ns)
r = json.loads(z.read("orbit/report.json"))
receipt = json.loads(z.read("orbit-receipt.json"))
assert r["reference"] == ns["REFERENCE"] == receipt["reference"]
assert r["files"] == {k: {"bytes": n, "sha256": d} for k, (n, d) in ns["EXPECTED_FILES"].items()}
assert receipt["classification"] == "confirmed_guarded_red" and receipt["classificationVerified"] is True and receipt["targetPass"] is False
assert z.read("orbit-exit.txt").strip() == b"1" and r["status"] == "OBSERVED_ORBIT_CAPTURE_RETAINED" and r["pass"] is False
assert set(receipt["fileSha256"]) == {x.removeprefix("orbit/") for x in files if x.startswith("orbit/")}
assert len(receipt["fileSha256"]) == 11
for n, d in receipt["fileSha256"].items():
    assert digest(z.read("orbit/" + n)) == d
rows = []
for row in r["rows"]:
    name = row["entry"] + "-" + row["name"] + ".json"
    case_file = z.read("orbit/" + name)
    assert row == json.loads(case_file)
    outcome = ns["validate_case"](row, r["origin"])
    move = next(e for e in row["cross"]["events"] if e["type"] == "pointermove")
    rows.append({
        "entry": row["entry"],
        "name": row["name"],
        "outcome": outcome,
        "immediateCapture": row["immediate"]["captures"],
        "afterHeldMoveCapture": row["cross"]["after"]["captures"],
        "physicalHit": move["hit"],
        "eventTarget": move["target"],
        "buttons": move["buttons"],
        "trusted": move["trusted"],
        "rawEvents": len(row["rawTrace"]),
        "sha256": digest(case_file),
    })
assert len(rows) == 10 and sum(x["outcome"] == "retained-old-capture" for x in rows) == 8
assert sum(x["outcome"] == "healthy-rejected-replacement" for x in rows) == 2
report = {
    "schema": 1,
    "classification": "confirmed_guarded_red",
    "verified": True,
    "targetPass": False,
    "qualification": "Independent read-only replay of all ten actual orbit raw case validators; no browser/runtime execution by auditor.",
    "sourceCommit": r["reference"]["commit"],
    "sourceTree": r["reference"]["tree"],
    "run": 51654300264,
    "job": 159667736517,
    "artifact": 17796630959,
    "originalZipBytes": len(raw),
    "originalZipSha256": digest(raw),
    "zipFiles": len(files),
    "manifestDigests": len(manifest),
    "exactOrbitRawFiles": len(receipt["fileSha256"]),
    "rawExit": receipt["originalExit"],
    "browser": receipt["browser"],
    "node": receipt["node"],
    "actualServerRequests": receipt["actualServerRequests"],
    "verifiedHealthyControls": receipt["independentControls"],
    "verifiedHeldTargets": receipt["heldTargets"],
    "orbitRawReportSha256": digest(z.read("orbit/report.json")),
    "orbitReceiptSha256": digest(z.read("orbit-receipt.json")),
    "orbitLogSha256": digest(z.read("orbit.log")),
    "jointReceiptSha256": digest(z.read("joint-receipt.json")),
    "baselineValidatorSha256": digest(parser),
    "cases": rows,
}
print(json.dumps(report, indent=2))
