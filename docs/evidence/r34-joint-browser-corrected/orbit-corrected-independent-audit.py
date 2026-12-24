#!/usr/bin/env python3
"""Read-only independent audit of the corrected R34 joint browser evidence.
Usage: python3 audit-orbit-corrected.py CORRECTED.zip ORIGINAL_R33_FRESH.zip EXACT_CORRECTED_PARSER.py
Use "-" for the parser file to read its exact bytes from stdin. No extraction,
product/browser execution, compilation, or network. Corrected emitted hashes
are CI receipts; this independently verifies those receipts and original tar
bytes, not a separate recompile or a second actual browser run.
"""
import hashlib
import json
import re
import sys
import tarfile
import zipfile
from io import BytesIO
from pathlib import Path

raw = Path(sys.argv[1]).read_bytes()
original_raw = Path(sys.argv[2]).read_bytes()
parser = sys.stdin.buffer.read() if sys.argv[3] == "-" else Path(sys.argv[3]).read_bytes()
digest = lambda b: hashlib.sha256(b).hexdigest()
assert len(raw) == 122267 and digest(raw) == "0db1f1d868ecd89f0e5dce3efc48ecbae4656e9c129e5f9c3fff82f24ee4a2eb"
assert digest(original_raw) == "e636013a08206adc908f42e8d46971948d88214a2d3dfaf32c6d4a3ea0493e99"
assert len(parser) == 16945 and digest(parser) == "ff5cde9199df733713f3c4673ca627cfe6327d93f91ded53f4514ce4adb710c9"
z = zipfile.ZipFile(BytesIO(raw))
files = z.namelist()
assert len(files) == len(set(files)) == 90 and z.testzip() is None
manifest = {}
for line in z.read("SHA256SUMS").decode().splitlines():
    d, n = line.split("  ", 1)
    assert n not in manifest and re.fullmatch("[0-9a-f]{64}", d)
    manifest[n] = d
assert set(manifest) == set(files) - {"SHA256SUMS"} and len(manifest) == 89
for n, d in manifest.items():
    assert digest(z.read(n)) == d

# Independently read the original audited R33 package, not just the new
# compile receipt's claimed original inventory.
original_zip = zipfile.ZipFile(BytesIO(original_raw))
npm = original_zip.read("npm/tria-rs-web-1.0.0.tgz")
assert len(npm) == 2412035 and digest(npm) == "fd756c096b89a607ae0a689325fb3ad2f7065285c8616d94dcd60bd25fd1f52b"
tar = tarfile.open(fileobj=BytesIO(npm), mode="r:gz")
original_inventory = {}
for m in tar.getmembers():
    if m.isdir():
        continue
    assert m.isfile() and m.name.startswith("package/")
    n = m.name.removeprefix("package/")
    assert n not in original_inventory
    b = tar.extractfile(m).read()
    original_inventory[n] = {"bytes": len(b), "sha256": digest(b)}
assert len(original_inventory) == 65

c = json.loads(z.read("compile-receipt.json"))
joint = json.loads(z.read("joint-receipt.json"))
assert c["schema"] == 1 and c["strictSingleEmission"] is True
assert c["correctedCommit"] == "d6525df317d3167b90aeca771b3cca11b731350b"
assert c["correctedTree"] == "1dbe4071195290346b70370f15b2d2598d5a0ee0"
assert c["originalNpmArchiveSha256"] == digest(npm)
assert c["originalBindingSha256"] == "2adf1bd4358a617d0fbc9b1489eb1b7e9b276a96b82f32765c1470e1deab16ab"
assert c["originalInventory"] == original_inventory
assert c["typescript"] == "Version 6.0.2" and "Version 6.0.2" in z.read("strict-tsc.log").decode()
assert c["tscLogSha256"] == digest(z.read("strict-tsc.log"))
combined = c["combinedInventory"]
assert set(combined) == set(original_inventory)
changes = {
    "canvas": ["dist/engine.js", "dist/engine.js.map", "src/engine.ts"],
    "orbit": ["dist/controls.js", "dist/controls.js.map", "src/controls.ts"],
}
assert c["combinedChanges"] == sorted(changes["canvas"] + changes["orbit"])
assert {k for k, v in combined.items() if v != original_inventory[k]} == set(c["combinedChanges"])
assert combined["src/controls.ts"] == {"bytes": 11747, "sha256": "681b5004dc0d2b55cc9f3f6d2f206b6e73ec67ac96080bfe003e1d4cfe22fe3c"}
assert combined["src/engine.ts"] == {"bytes": 66494, "sha256": "5e4c7cbef1688482b915e993750db31c8e2accfcc7ff83acc14b354ff2b2883c"}
assert combined["dist/controls.js"] == {"bytes": 11810, "sha256": "77418399bb0bca65e4a7974326349b69dc65e94199249c371d5af663ddb63000"}
assert set(c["views"]) == {"canvas", "orbit"}
for lane, delta in changes.items():
    v = c["views"][lane]
    assert v["changes"] == delta
    assert v["inventory"] == {k: combined[k] if k in delta else original_inventory[k] for k in original_inventory}
assert joint["auditVerified"] is True and joint["bothTargetsPass"] is True
assert all(v == "success" for v in joint["outcomes"].values())
assert joint["compileReceiptSha256"] == digest(z.read("compile-receipt.json"))
assert joint["verifiedAfterBrowserViews"] is True

node_log = z.read("node-controls.log").decode()
assert joint["nodeLogSha256"] == digest(z.read("node-controls.log")) and joint["nodeControls"] == 17
for summary in ("# tests 17", "# pass 17", "# fail 0", "# cancelled 0", "# skipped 0", "# todo 0"):
    assert node_log.splitlines().count(summary) == 1
for kind in ("CPU", "GPU module"):
    name = kind + ": orbit capture cleanup checks only tracked IDs, tolerates release failure, and preserves live owners"
    assert len(re.findall(r"^ok \d+ - " + re.escape(name) + "$", node_log, re.MULTILINE)) == 1

ns = {"__name__": "independent_readonly"}
exec(compile(parser, "orbit_receipt", "exec"), ns)
r = json.loads(z.read("orbit/report.json"))
receipt = json.loads(z.read("orbit-receipt.json"))
assert r["reference"] == ns["REFERENCE"] == receipt["reference"]
orbit_inventory = c["views"]["orbit"]["inventory"]
assert r["files"] == {k: orbit_inventory[k] for k in ns["EXPECTED_FILES"]}
assert r["controlsIdentity"] == {
    "sourceBlob": "17f42897f8044c6ce11e2307c65d4d5ae2d75eae",
    "expectedControlsBlob": "17f42897f8044c6ce11e2307c65d4d5ae2d75eae",
    "expectedDistControlsSha256": orbit_inventory["dist/controls.js"]["sha256"],
}
assert receipt["classification"] == "confirmed_corrected_green" and receipt["classificationVerified"] is True and receipt["targetPass"] is True
assert joint["lanes"]["orbit"]["receiptSha256"] == digest(z.read("orbit-receipt.json"))
assert z.read("orbit-exit.txt").strip() == b"0" and r["status"] == "ORBIT_CAPTURE_RELEASED" and r["pass"] is True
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
assert len(rows) == 10 and sum(x["outcome"] == "released-before-up" for x in rows) == 8
assert sum(x["outcome"] == "healthy-rejected-replacement" for x in rows) == 2
report = {
    "schema": 1,
    "classification": "confirmed_corrected_green",
    "verified": True,
    "targetPass": True,
    "qualification": "Independent read-only replay of all ten actual corrected orbit raw case validators; compiler/emitted digests and post-browser view integrity verified from actual CI receipts against independently read original 65-member npm archive. No independent recompile or browser/runtime execution by auditor.",
    "originalBoundCommit": r["reference"]["commit"],
    "correctedCommit": c["correctedCommit"],
    "correctedTree": c["correctedTree"],
    "run": 51656380628, "job": 159674670758, "artifact": 17796288393,
    "correctedZipBytes": len(raw),
    "correctedZipSha256": digest(raw),
    "zipFiles": len(files),
    "manifestDigests": len(manifest),
    "originalNpmArchiveSha256": digest(npm),
    "originalNpmFiles": len(original_inventory),
    "combinedChanges": c["combinedChanges"],
    "orbitViewChanges": changes["orbit"],
    "correctedControls": receipt["correctedControls"],
    "exactOrbitRawFiles": len(receipt["fileSha256"]),
    "rawExit": receipt["originalExit"],
    "browser": receipt["browser"],
    "node": receipt["node"],
    "actualServerRequests": receipt["actualServerRequests"],
    "verifiedHealthyControls": receipt["independentControls"],
    "verifiedHeldTargets": receipt["heldTargets"],
    "nodeControls": 17,
    "nodeControlsLogSha256": digest(z.read("node-controls.log")),
    "strictTscLogSha256": digest(z.read("strict-tsc.log")),
    "compileReceiptSha256": digest(z.read("compile-receipt.json")),
    "orbitRawReportSha256": digest(z.read("orbit/report.json")),
    "orbitReceiptSha256": digest(z.read("orbit-receipt.json")),
    "orbitLogSha256": digest(z.read("orbit.log")),
    "jointReceiptSha256": digest(z.read("joint-receipt.json")),
    "correctedValidatorSha256": digest(parser),
    "cases": rows,
}
print(json.dumps(report, indent=2))
