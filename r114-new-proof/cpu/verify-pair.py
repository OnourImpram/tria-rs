#!/usr/bin/env python3
"""Join fresh frozen-guard NEW receipts to the immutable actual OLD provider receipt."""
import hashlib
import json
import sys
from pathlib import Path

def digest(data):
    return hashlib.sha256(data).hexdigest()

old, debug, release = (Path(p).read_bytes() for p in sys.argv[1:])
assert digest(old) == "641746eea7affa41aa4e66812cafdb40b317631da811733a9f8cf7d9a47552d1"
a = json.loads(old)
assert debug == release
b = json.loads(debug)
assert a == {
    "phase": "old", "status": 101, "selected": 2, "healthyTests": 1, "targetTests": 1,
    "controls": 18, "targets": 5, "denseVertices": 32775,
    "observedLogicalBytesPerDenseQuery": 4195200,
    "actualMarkerSha256": "1729e246efd9cbab8d1e4c8320e14b214e9a8801888557781f6e6cefa65e0575",
    "literalBehaviorSha256": "099403b31ecbd9fb70c4f77849602734caa5560ece4a4e6f025bf26e2d08212a",
}
expected = dict(a, phase="new", status=0, observedLogicalBytesPerDenseQuery=917700,
                actualMarkerSha256="2257aa1544d8c45d633f04bd960714be8d3a3283c52d941a06e708bfbb5b76ce")
assert b == expected
print(json.dumps({"status": "PASS", "oldReceiptSha256": digest(old),
                  "newReceiptSha256": digest(debug), "literalBehaviorSha256": b["literalBehaviorSha256"],
                  "oldObservedLogicalBytes": a["observedLogicalBytesPerDenseQuery"],
                  "newObservedLogicalBytes": b["observedLogicalBytesPerDenseQuery"],
                  "scope": "logical vector capacity only, both native profiles, no physical memory or timing"}, sort_keys=True))
