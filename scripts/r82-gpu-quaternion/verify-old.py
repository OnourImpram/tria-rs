#!/usr/bin/env python3
"""Exact original member validation for the independently admitted R82 old artifact."""
import hashlib
import json
from pathlib import Path
import sys

root, anchor = map(Path, sys.argv[1:])
assert root.is_dir() and not root.is_symlink()
anchor_bytes = anchor.read_bytes()
expected = json.loads(anchor_bytes)
assert len(expected) == 219 and "MANIFEST.sha256" in expected
assert expected["MANIFEST.sha256"] == {
    "bytes": 20564,
    "sha256": "ca2b803f2c18fb605a1f25143199f5260213df6376b5e8d1a70651bd5b8729e4",
}
paths = sorted(root.rglob("*"))
assert all(not p.is_symlink() and (p.is_dir() or p.is_file()) for p in paths)
files = [p for p in paths if p.is_file()]
actual = {}
for p in files:
    with p.open("rb") as f:
        actual[p.relative_to(root).as_posix()] = {
            "bytes": p.stat().st_size,
            "sha256": hashlib.file_digest(f, "sha256").hexdigest(),
        }
assert actual == expected, (
    sorted(actual.keys() - expected.keys()),
    sorted(expected.keys() - actual.keys()),
    sorted(k for k in actual.keys() & expected.keys() if actual[k] != expected[k]),
)
old_manifest = "".join(
    f'{actual[p.relative_to(root).as_posix()]["sha256"]}  {p.relative_to(root).as_posix()}\n'
    for p in files if p.relative_to(root).as_posix() != "MANIFEST.sha256"
).encode()
assert old_manifest == (root / "MANIFEST.sha256").read_bytes()
assert len(old_manifest.splitlines()) == 218
assert (root / "primary.exit").read_bytes() == b"101\n"
for name in ("guard", "r80", "r14", "runner"):
    assert (root / (name + ".exit")).read_bytes() == b"0\n"
print(json.dumps({
    "run": 52152602874, "job": 161266796187, "artifact": 17993355989,
    "original_zip_sha256": "0d873edb23ba37d6958bd85ca595f1de8f6ae7ec75ea93cdd45bfef71510e8a6",
    "independent_receipt_sha256": "5febd98bf32b57b85cb7f607e18461ab723a1feed8aced3a5053bc1c4b711d58",
    "member_map_sha256": hashlib.sha256(anchor_bytes).hexdigest(),
    "members": len(actual), "manifest": len(old_manifest.splitlines()),
}, sort_keys=True, indent=2))
