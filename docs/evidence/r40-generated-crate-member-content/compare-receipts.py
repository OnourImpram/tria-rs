#!/usr/bin/env python3
"""Independent read-only R40 saved baseline/corrected receipt comparison."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import zipfile

def sha(b):
    return hashlib.sha256(b).hexdigest()

def digest(obj):
    return sha(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode())

p, original = (Path(x).resolve() for x in sys.argv[1:3])
assert len(sys.argv) == 3
before = p / "actual"
after = p / "corrected-actual"
red_raw = (before / "receipt.json").read_bytes()
green_raw = (after / "receipt.json").read_bytes()
assert sha(red_raw) == "d62c979ee80b5dfe949af2e4813b990203b7378c6ce4f882ab9e8b71c3d22f24"
assert sha(green_raw) == "f3a1f6c498563eab3956d6d67f14fabeba8f332a3268b8f9a61cc71120df7d9a"
assert (p / "actual.exit").read_bytes() == b"1\n" and (p / "actual.log").read_bytes() == red_raw
assert (p / "corrected-actual.exit").read_bytes() == b"0\n"
overlay_raw = (p / "corrected-overlay-receipt.json").read_bytes()
assert (p / "corrected-actual.log").read_bytes() == green_raw + overlay_raw
overlay = json.loads(overlay_raw)
assert overlay["receiptSha256"] == sha(green_raw) and overlay["actualOriginalGuardExit"] == 0
old, new = json.loads(red_raw), json.loads(green_raw)
assert old["classification"] == "confirmed_guarded_red" and new["classification"] == "no_gap_observed"
assert old["classificationVerified"] == new["classificationVerified"] is True
assert old["targetPass"] is False and new["targetPass"] is True
assert set(old) == set(new)
assert {k for k in old if old[k] != new[k]} == {"classification", "targetPass", "cases"}
assert old["originalInnerUnchanged"] and old["allRestoredOriginalInventory"]
assert old["originalGate"]["accepted"] and old["originalGate"]["count"] == 22
shared = ["exact-source-member-rows.json", "staged-original-manifest-rows.json", "original-crate-check.json"]
for f in shared:
    assert (before / f).read_bytes() == (after / f).read_bytes()
rows = json.loads((before / shared[0]).read_bytes())
stage = json.loads((before / shared[1]).read_bytes())
assert len(rows) == 469 and digest(rows) == old["completeOriginalByteRowsSha256"]
assert len(stage) == 19 and sum(r["insertions"] for r in stage) == 66 and digest(stage) == old["stageManifestRowsSha256"]
prior = [r for r in rows if r["category"] != "staged-original-manifest"]
assert len(prior) == 450 and digest(prior) == old["originalR39ByteRowsSha256"]
original_hash = sha(original.read_bytes())
assert original_hash == old["innerSha256"] == "4859a90cc1665e4d290f3cce4252e6fede515ec547e51b8b81730ab78ae6da0b"
assert original.stat().st_size == old["innerBytes"] == 25611546
original_report = (before / shared[2]).read_bytes()
assert sha(original_report) == old["originalReport"]["sha256"] and original_report.count(old["originalNested"]["sha256"].encode()) == 2
members = []
with zipfile.ZipFile(original) as z:
    nested = z.read("tria-rs/dist/crates/tria-physics-1.0.0.crate")
    assert sha(nested) == old["originalNested"]["sha256"] and original_report == z.read("tria-rs/dist/crate-check.json")
    with tarfile.open(fileobj=io.BytesIO(nested), mode="r:gz") as tar:
        assert len(tar.getmembers()) == old["nestedMemberCount"] == 53
        for a, b in zip(old["cases"], new["cases"], strict=True):
            k = a["member"]
            assert set(a) == set(b) and {f for f in a if a[f] != b[f]} == {"mutantGate"}
            assert a["restoredGate"] == b["restoredGate"] == old["originalGate"]
            assert a["mutantGate"] == old["originalGate"] and b["mutantGate"] == {
                "accepted": False, "type": "ValueError",
                "message": "Generated crate member bytes differ in tria-physics-1.0.0.crate: " + k}
            assert len(a["mismatch"]) == 1 and a["mismatch"][0]["member"] == k
            proof = a["mismatch"][0]
            data = tar.extractfile("tria-physics-1.0.0/" + k).read()
            x, y = a["originalAnchor"].encode(), a["mutantAnchor"].encode()
            assert len(x) == len(y) and data.count(x) == 1 and data.count(y) == 0
            changed = data.replace(x, y)
            assert sha(data) == proof["expectedSha256"] and sha(changed) == proof["actualSha256"]
            assert len(data) == len(changed) == proof["expectedBytes"] == proof["actualBytes"]
            projected = [proof if r["archive"] == proof["archive"] and r["member"] == k else r for r in rows]
            assert sum(a != b for a, b in zip(rows, projected)) == 1 and digest(projected) == a["mutantByteRowsSha256"]
            report_name = k + "-mutant-crate-check.json"
            report = (before / report_name).read_bytes()
            assert report == (after / report_name).read_bytes()
            assert report == original_report.replace(old["originalNested"]["sha256"].encode(),
                                                    a["mutantNested"]["sha256"].encode())
            assert sha(report) == a["mutantReport"]["sha256"]
            members.append({"member": k, "sameLength": len(data), "exactWitness": True,
                            "exactReport": sha(report), "actualDenial": b["mutantGate"]["message"]})
            shared.append(report_name)
assert [m["member"] for m in members] == ["LICENSE-MIT", "LICENSE-APACHE", "README.md", "Cargo.toml.orig"]
assert sha(original.read_bytes()) == original_hash
print(json.dumps({"scope": "read-only independent receipt, witness and original archive byte comparisons; no mutation, compiler or runtime",
                  "baselineReceiptSha256": sha(red_raw), "correctedReceiptSha256": sha(green_raw),
                  "originalInnerSha256": original_hash, "preservedExactByteRows": len(rows),
                  "priorR39Rows": len(prior), "stagedManifestRows": len(stage),
                  "allSevenSharedFilesByteIdentical": len(shared) == 7,
                  "allNonTargetReceiptFieldsExact": True, "fourTargetDenials": members,
                  "originalRestoredInventoryExact": True}, indent=2))
