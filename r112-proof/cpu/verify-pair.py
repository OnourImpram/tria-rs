#!/usr/bin/env python3
"""Compare actual frozen guarded OLD receipt to a separately obtained NEW receipt."""
import hashlib
import json
from pathlib import Path
import re
import sys

old_path, new_path = map(Path, sys.argv[1:])
old_bytes = old_path.read_bytes()
assert hashlib.sha256(old_bytes).hexdigest() == "f263f3ac04f36b0c232e0d12cb37d7820f06a792ddeb038f70a3ef24824b12e9"
a, b = json.loads(old_bytes), json.loads(new_path.read_bytes())
assert (a["phase"], b["phase"]) == ("old", "new")
assert (a["nativeExit"], b["nativeExit"]) == (101, 0)
assert (a["passed"], a["intendedFailed"], b["passed"], b["intendedFailed"]) == (1, 2, 3, 0)
for key in ("namedTests", "directRows", "rasterRows", "rawFiles", "rawBytes", "literalIndependentPixelDepthOracle"):
    assert a[key] == b[key]
assert a["rawFiles"] == 108 and a["rawBytes"] == 442368
old, new = a["rawSHA256"], b["rawSHA256"]
assert len(old) == len(new) == 108 and set(old) == set(new)
changed = []
retained = []
for name in sorted(old):
    assert re.fullmatch(r"[0-9a-f]{64}", old[name]) and re.fullmatch(r"[0-9a-f]{64}", new[name])
    kind, side, route, workers, ext = re.fullmatch(
        r"(target|reverse|ordinary)-(left|right)-(raw|debug-scene|debug-overlay)-w(1|4|16)\.(rgba|depth)", name
    ).groups()
    differs = kind == "target" and (ext == "rgba" or route == "raw")
    assert (old[name] != new[name]) == differs, name
    (changed if differs else retained).append(name)
assert len(changed) == 24 and len(retained) == 84
print(json.dumps({"oldReceiptSha256": hashlib.sha256(old_bytes).hexdigest(), "newReceiptSha256": hashlib.sha256(new_path.read_bytes()).hexdigest(),
                  "literalRawPairs":108,"changed":changed,"retained":retained,
                  "changedCount":24,"retainedCount":84,"qualification":"actual native frozen guard receipts; no timing/RSS/GPU claim"}, sort_keys=True))
