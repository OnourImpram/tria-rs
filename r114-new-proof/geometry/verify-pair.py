#!/usr/bin/env python3
"""Join frozen NEW raw receipts to SHA-pinned admitted actual OLD marker rows."""
import ast
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(path, digest):
    data = path.read_bytes()
    assert sha(data) == digest
    return data

folder = Path(__file__).resolve().parent
proof = Path(sys.argv[1])
assert len(sys.argv) == 2
old_bytes = read(folder / "old-pair.json", "c1277bef1703071b38c41272fe0af98684ecec039af3a4a78f35c7f5bfdf5029")
old = json.loads(old_bytes)
assert old["schema"] == "tria-r114-geometry-actual-old-pair-pin-v1"
assert old["source"] == {
    "commit": "5fdeb8a143c2a1fcc78a89b6cd6b0e37f9a1c1a3",
    "tree": "264fd9a8ca16dd4e157dc3430d8544e1526ef1ba",
    "parent": "216041ab156f258a369b1abb935aad893f6b170b",
}
assert old["origin"]["artifact"] == 18452902087
assert old["origin"]["sha256"] == "9139292ace95c81cf13adcee614a046a0244616d3fc0f4e2e50b9e1295b86061"
assert old["markerSha256"] == sha(("\n".join(old["markerRows"]) + "\n").encode()) == "7aebef3c5b493a663864b8c4ccfee69078d0435ef76f8bfde5a30ee225e4fe2d"
source = (proof / "source.txt").read_text().splitlines()
assert len(source) == 3 and re.fullmatch("[0-9a-f]{40}", source[0])
assert source[1:] == ["19da2a353b688183ec95cb62a75001cde2d79c05", old["source"]["parent"]]
assert source[0] != old["source"]["commit"]
guard = folder / "verify.py"
read(guard, "4e8c0bdc79853aa48a9e6fe334b1c55b31114b75b3341dfbb02e72fb0b0cfb8c")
reference = read(folder / "reference.json", "2462ccf66d2699f26f25e56c83ab6ea1c726054b6a62e923f179cc8acd6e9ebf")
check = runpy.run_path(str(guard))["check"]
profiles = {}
marker_rows = []
for profile, old_hash in (
    ("debug", "8729a8355b768f33c34d0342ba4cb504c4ec500b834d94a558fc6f8f9dfd2224"),
    ("release", "02047a8a0b391e989e084855ec27296d0e14e8a9a8177fa53a8087acd5390f3d"),
):
    prior = old["profileReceipts"][profile]
    assert sha((json.dumps(prior["receipt"], sort_keys=True) + "\n").encode()) == prior["sha256"] == old_hash
    current = proof / profile
    assert (current / "exit").read_bytes() == (current / "guard.exit").read_bytes() == b"0\n"
    assert not (current / "guard.stderr").read_bytes()
    stdout = (current / "stdout").read_bytes()
    stderr = (current / "stderr").read_bytes()
    observed = check("new", stdout, stderr, "0", reference)
    receipt = (current / "receipt.json").read_bytes()
    assert receipt == (json.dumps(observed, sort_keys=True) + "\n").encode()
    rows = re.findall(r"R114_QUERY [^\r\n]+", stdout.decode())
    assert len(rows) == len(old["markerRows"]) == 7
    assert rows[3:] == old["markerRows"][3:]
    for label, expected, before, after in zip(("baseline", "edited", "restored"), (480, 541, 480), old["markerRows"][:3], rows[:3]):
        def parse(row):
            m = re.fullmatch(r"R114_QUERY ([\w-]+) actual=(\[.*?\]) expected=(\[.*?\])", row)
            assert m and m[1] == label
            return ast.literal_eval(m[2]), ast.literal_eval(m[3])
        a, b = parse(before)
        c, d = parse(after)
        assert len(a) == 976 and len(c) == expected and a != c and b == c == d
    assert observed["counts"] == dict(baseline=480, edited=541, restored=480, **{
        "healthy-tag-layer": 2, "healthy-all-layers": 4, "healthy-no-layer": 0,
        "healthy-parent-sidecar": 4,
    })
    marker_rows.append(rows)
    profiles[profile] = {"oldReceiptSha256": old_hash, "newReceiptSha256": sha(receipt)}
assert marker_rows[0] == marker_rows[1]
print(json.dumps({
    "status": "PASS", "actualOldMarkerSha256": old["markerSha256"],
    "actualNewMarkerSha256": sha(("\n".join(marker_rows[0]) + "\n").encode()),
    "source": {"commit": source[0], "tree": source[1], "parent": source[2]},
    "profiles": profiles, "correctedRows": 3, "retainedHealthyRows": 4,
    "oldCounts": [976, 976, 976], "newCounts": [480, 541, 480],
    "scope": "native authored query visibility, exact DFS identities; no performance or physical claim",
}, sort_keys=True))
