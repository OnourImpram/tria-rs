#!/usr/bin/env python3
"""Read-only independent audit of final R34 bound package actual orbit replay.
Usage: python3 audit-final-orbit.py FINAL_BROWSER.zip FRESH_WEB.zip ORIGINAL_RUNNER.cjs ORIGINAL_PARSER.py
Alternatively pass "-" for both original source arguments and provide JSON
{"runner": originalText, "parser": originalText} via stdin. No extraction,
recompile, browser execution, or network.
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
fresh = Path(sys.argv[2]).read_bytes()
if sys.argv[3:] == ["-", "-"]:
    sources = json.load(sys.stdin)
    original_runner, original_parser = sources["runner"].encode(), sources["parser"].encode()
else:
    original_runner, original_parser = Path(sys.argv[3]).read_bytes(), Path(sys.argv[4]).read_bytes()
digest = lambda b: hashlib.sha256(b).hexdigest()
assert len(raw) == 396907 and digest(raw) == "498eee94e372434cdf24c57301bfe3825d2dcea3e86eb098ed87c2d64d1eba9b"
assert len(fresh) == 4838628 and digest(fresh) == "3d4c8cb8f4ac172a8a92ba3b99b57f5c64d833a31a808dd2d75d5b7b1da4441f"
assert digest(original_runner) == "bf3b67a3086715ca9e0518107ee7b8d7285ed0d3c5402486afc6039e8d9a9320"
assert digest(original_parser) == "8d3b5b4b360fff7a1f91bf5230b186c542f2568117d3317c587e10d7d15c42d5"
z = zipfile.ZipFile(BytesIO(raw))
names = z.namelist()
assert len(names) == len(set(names)) == 327 and z.testzip() is None
manifest = {}
for line in z.read("SHA256SUMS").decode().splitlines():
    d, n = line.split("  ", 1)
    n = n.removeprefix("./")
    assert n not in manifest and re.fullmatch("[0-9a-f]{64}", d)
    manifest[n] = d
assert set(manifest) == set(names) - {"SHA256SUMS"} and len(manifest) == 326
for n, d in manifest.items():
    assert digest(z.read(n)) == d

web = zipfile.ZipFile(BytesIO(fresh))
npm = web.read("npm/tria-rs-web-1.0.0.tgz")
assert len(npm) == 2415282 and digest(npm) == "18c0a92cb9769fcce483d6dd3d143d493a787ef2e9d5c9c96f6597c38bf8ae15"
tar = tarfile.open(fileobj=BytesIO(npm), mode="r:gz")
inventory = {}
for m in tar.getmembers():
    if m.isdir():
        continue
    assert m.isfile() and m.name.startswith("package/")
    name = m.name.removeprefix("package/")
    assert name not in inventory
    b = tar.extractfile(m).read()
    inventory[name] = {"bytes": len(b), "sha256": digest(b)}
assert len(inventory) == 65
pkg = json.loads(z.read("npm-package-report.json"))
assert inventory == {r["path"]: {"bytes": r["bytes"], "sha256": r["sha256"]} for r in pkg["files"]}
binding = json.loads(web.read("wasm/BUILD_BINDING.json"))
assert binding["inputs"]["sha256"] == "893de6b9cb8209093bdd2190688164c87e22f2cebd47f4ad93d652e4e2c13d7a"
assert len(binding["inputs"]["files"]) == 208 and len(binding["outputs"]) == 11
assert inventory["wasm/BUILD_BINDING.json"]["sha256"] == digest(web.read("wasm/BUILD_BINDING.json"))

a = json.loads(z.read("orbit/adapter-receipt.json"))
adapted_runner = z.read("orbit/adapted-runner.cjs")
adapted_parser = z.read("orbit/adapted-parser.py")
ref = json.loads(z.read("orbit/reference.json"))
expected = json.loads(z.read("orbit/expected-files.json"))
assert a["boundCommit"] == "ec776386c8eb1feddf6d395c3bf2e114313c3489"
assert a["boundTree"] == "727e875c65cb1c00dbc0c08e90f29199ea2930cf"
assert a["artifactSha256"] == digest(fresh) and a["npmArchiveSha256"] == digest(npm)
assert a["bindingSha256"] == inventory["wasm/BUILD_BINDING.json"]["sha256"]
assert a["originalRunnerSha256"] == a["restoreRunnerSha256"] == digest(original_runner)
assert a["originalParserSha256"] == a["restoreParserSha256"] == digest(original_parser)
assert a["adaptedRunnerSha256"] == digest(adapted_runner) and a["adaptedParserSha256"] == digest(adapted_parser)
assert a["referenceSha256"] == digest(z.read("orbit/reference.json"))
assert a["expectedFilesSha256"] == digest(z.read("orbit/expected-files.json"))
assert a["countSubstitutions"] == 0 and a["bindingInputs"] == 208 and a["bindingOutputs"] == 11
assert a["verifiedMembers"] == 65 and a["recompiledInThisJob"] is False
assert a["reference"] == ref and a["expectedFiles"] == expected
assert expected == {k: inventory[k] for k in expected} and len(expected) == 12
assert ref["commit"] == a["boundCommit"] and ref["tree"] == a["boundTree"]
assert ref["controlsBlob"] == "17f42897f8044c6ce11e2307c65d4d5ae2d75eae"
assert ref["distControlsSha256"] == inventory["dist/controls.js"]["sha256"]
assert ref["bindingInputs"] == binding["inputs"]["sha256"]
assert ref["cpuWasm"] == inventory["wasm/tria_wasm_bg.wasm"]["sha256"]
assert ref["assetWasm"] == inventory["wasm/tria_wasm_gpu_bg.wasm"]["sha256"]
assert ref["unchangedPackageFiles"] == {k: inventory[k]["sha256"] for k in ref["unchangedPackageFiles"]}
assert ref["archiveSha256"] == digest(fresh) and ref["npmSha256"] == digest(npm)

# Independent reverse-splice. Only each reference region can differ;
# exact original bytes must be obtained, not merely same source line count.
def region(b, start, end):
    assert b.count(start) == b.count(end) == 1
    first = b.index(start)
    last = b.index(end, first)
    return first, last

rs, re_ = region(original_runner, b"const REFERENCE = ", b"\nconst hash = ")
as_, ae = region(adapted_runner, b"const REFERENCE = ", b"\nconst hash = ")
runner_ref_text = adapted_runner[as_:ae].removeprefix(b"const REFERENCE = ").strip()
assert runner_ref_text.endswith(b";") and json.loads(runner_ref_text[:-1]) == ref
assert adapted_runner[:as_] + original_runner[rs:re_] + adapted_runner[ae:] == original_runner
ps, pe = region(original_parser, b"EXPECTED_FILES = ", b"\nPOINTS = ")
aps, ape = region(adapted_parser, b"EXPECTED_FILES = ", b"\nPOINTS = ")
assert adapted_parser[:aps] + original_parser[ps:pe] + adapted_parser[ape:] == original_parser
ns = {"__name__": "independent_readonly"}
exec(compile(adapted_parser, "orbit_receipt", "exec"), ns)
assert ns["REFERENCE"] == ref
assert {n: {"bytes": b, "sha256": d} for n, (b, d) in ns["EXPECTED_FILES"].items()} == expected

r = json.loads(z.read("orbit/probe/report.json"))
receipt = json.loads(z.read("orbit/receipt.json"))
join = json.loads(z.read("replay-receipt.json"))
assert join["pass"] is True and all(out == "success" for out in join["outcomes"].values())
assert join["boundCommit"] == ref["commit"] and join["boundTree"] == ref["tree"]
assert join["verifiedInstalledMembersAfterAllLanes"] == 65
assert join["receipts"]["orbit"]["sha256"] == digest(z.read("orbit/receipt.json"))
assert join["receipts"]["orbit"]["adapterSha256"] == digest(z.read("orbit/adapter-receipt.json"))
assert r["reference"] == ref == receipt["reference"]
assert r["files"] == expected
assert receipt["classification"] == "no_gap_observed" and receipt["classificationVerified"] is True and receipt["targetPass"] is True
assert z.read("orbit/probe-exit.txt").strip() == b"0" and r["status"] == "ORBIT_CAPTURE_RELEASED" and r["pass"] is True
assert set(receipt["fileSha256"]) == {n.removeprefix("orbit/probe/") for n in names if n.startswith("orbit/probe/")}
assert len(receipt["fileSha256"]) == 11
for n, d in receipt["fileSha256"].items():
    assert digest(z.read("orbit/probe/" + n)) == d
rows = []
for row in r["rows"]:
    name = row["entry"] + "-" + row["name"] + ".json"
    raw_case = z.read("orbit/probe/" + name)
    assert row == json.loads(raw_case)
    outcome = ns["validate_case"](row, r["origin"])
    move = next(e for e in row["cross"]["events"] if e["type"] == "pointermove")
    rows.append({"entry": row["entry"], "name": row["name"], "outcome": outcome,
        "immediateCapture": row["immediate"]["captures"], "afterHeldMoveCapture": row["cross"]["after"]["captures"],
        "physicalHit": move["hit"], "eventTarget": move["target"], "buttons": move["buttons"],
        "trusted": move["trusted"], "rawEvents": len(row["rawTrace"]), "sha256": digest(raw_case)})
assert len(rows) == 10 and sum(x["outcome"] == "released-before-up" for x in rows) == 8
assert sum(x["outcome"] == "healthy-rejected-replacement" for x in rows) == 2
print(json.dumps({
    "schema": 1, "verified": True, "targetPass": True, "classification": "no_gap_observed_on_final_bound_package",
    "qualification": "Independent byte-only final actual orbit audit: reverse source pin substitutions exactly restored original runner/parser, all 10 actual raw case validators replayed; final audited freshly built 65-member npm, no independent browser/TS/WASM runtime or rebuild.",
    "commit": ref["commit"], "tree": ref["tree"], "run": 51660237950, "job": 159687406796, "artifact": 17798965735,
    "zipBytes": len(raw), "zipSha256": digest(raw), "zipFiles": len(names), "manifestDigests": len(manifest),
    "freshZipSha256": digest(fresh), "npmArchiveSha256": digest(npm), "npmFiles": len(inventory),
    "adapterSha256": digest(z.read("orbit/adapter-receipt.json")), "originalRunnerSha256": digest(original_runner),
    "originalParserSha256": digest(original_parser), "adaptedRunnerSha256": digest(adapted_runner),
    "adaptedParserSha256": digest(adapted_parser), "inverseRestoreExact": True, "countSubstitutions": 0,
    "orbitReportSha256": digest(z.read("orbit/probe/report.json")), "orbitReceiptSha256": digest(z.read("orbit/receipt.json")),
    "orbitLogSha256": digest(z.read("orbit/probe.log")), "joinReceiptSha256": digest(z.read("replay-receipt.json")),
    "orbitFiles": 11, "originalExit": receipt["originalExit"], "browser": receipt["browser"], "node": receipt["node"],
    "healthyControls": 2, "heldTargetsReleased": 8, "actualServerRequests": receipt["actualServerRequests"], "cases": rows,
}, indent=2))
