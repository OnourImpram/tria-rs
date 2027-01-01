#!/usr/bin/env python3
"""Compare the accepted literal OLD and fresh NEW GPU observer receipts."""
import hashlib
import json
import sys
from pathlib import Path

old, new = (Path(p).read_bytes() for p in sys.argv[1:])
assert hashlib.sha256(old).hexdigest() == "584a6c5d1ffc7df384b25e058a065dee69a95aed18403e36c86a73dd01e2043d"
a, b = json.loads(old), json.loads(new)
assert a["phase"] == "old" and a["exit"] == 101
assert b["phase"] == "new" and b["exit"] == 0
assert a["native_software_only"] is b["native_software_only"] is True
assert len(a["tiers"]) == len(b["tiers"]) == 2
expected = {"cold_empty": ((1, 1), (0, 0)), "repeat_empty": ((0, 1), (0, 0)),
            "activate": ((0, 1), (1, 1)), "mixed_distinct": ((2, 2), (1, 1))}
count = 0
for x, y, tier in zip(a["tiers"], b["tiers"], ("WebGpuFull", "WebGl2Downlevel"), strict=True):
    assert x["tier"] == y["tier"] == tier
    assert x["extent"] == y["extent"]
    assert len(x["rows"]) == len(y["rows"]) == 11
    for i, j in zip(x["rows"], y["rows"], strict=True):
        assert i[0] == j[0] and i[3:] == j[3:], (tier, i, j)
        if i[0] in expected:
            assert (tuple(i[1:3]), tuple(j[1:3])) == expected[i[0]]
            count += 1
        else:
            assert i == j
assert count == 8
print(json.dumps({"old_sha256": hashlib.sha256(old).hexdigest(),
                  "new_sha256": hashlib.sha256(new).hexdigest(),
                  "target_metric_transitions": count, "exact_pixel_hash_joins": 22,
                  "unchanged_healthy_metric_rows": 14, "typed_extent_equal": 2,
                  "native_software_only": True}, sort_keys=True))
