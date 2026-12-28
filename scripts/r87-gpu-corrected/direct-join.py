#!/usr/bin/env python3
"""Direct current/old complete raw comparisons after independent actual guards."""
import hashlib
import json
from pathlib import Path
import sys

SKIP = ("repeat", "recolor", "jitter", "repeat-cull", "resize", "warm-after-fault-and-portable-denial")


def record(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    assert len(sys.argv) == 4
    a, b, out = map(Path, sys.argv[1:])
    assert not out.exists()
    old = json.loads((a / "independent-receipt.json").read_bytes())
    new = json.loads((b / "independent-receipt.json").read_bytes())
    old_r65 = json.loads((a / "retained-r65.json").read_bytes())
    new_r65 = json.loads((b / "retained-r65.json").read_bytes())
    assert old["phase"] == "old" and new["phase"] == "corrected"
    assert (old["runtime_exit"], new["runtime_exit"]) == (101, 0)
    assert old["adapter"] == new["adapter"] == old_r65["adapter"] == new_r65["adapter"]
    assert old["actual_modes"] == {"full1": {"index_bytes": 14137348, "index_calls": 13}, "full4": {"index_bytes": 14137348, "index_calls": 13}, "tier1": {"index_bytes": 14155792, "index_calls": 13}}
    assert new["actual_modes"] == {"full1": {"index_bytes": 7068676, "index_calls": 7}, "full4": {"index_bytes": 7068676, "index_calls": 7}, "tier1": {"index_bytes": 14155792, "index_calls": 13}}
    assert old["actual_raw_bytes"] == 44126600 and new["actual_raw_bytes"] == 29989256
    assert old["actual_backend_callbacks"] == new["actual_backend_callbacks"] == 3
    assert old["actual_portable_denials"] == new["actual_portable_denials"] == 3
    assert set(old["raw"]) == set(new["raw"]) and len(old["raw"]) == 156
    changed = {f"{mode}/{phase}-indices.upload" for mode in ("full1", "full4") for phase in SKIP}
    same = []
    removed = {}
    for n, before in old["raw"].items():
        x, y = (a / "raw" / n).read_bytes(), (b / "raw" / n).read_bytes()
        assert record(x) == before and record(y) == new["raw"][n], n
        if n in changed:
            assert x and y == b"", n
            removed[n] = {"old": before, "new": new["raw"][n]}
        else:
            assert x == y, n
            same.append(n)
    assert len(same) == 144 and len(removed) == 12
    assert sum(x["old"]["bytes"] for x in removed.values()) == 14137344
    assert old_r65["allExact"] and new_r65["allExact"]
    assert (old_r65["rows"], old_r65["targets"], old_r65["controls"], old_r65["red"]) == (66, 42, 24, 0)
    assert (new_r65["rows"], new_r65["targets"], new_r65["controls"], new_r65["red"]) == (66, 42, 24, 0)
    assert set(old_r65["raw"]) == set(new_r65["raw"]) and len(old_r65["raw"]) == 264
    for n, before in old_r65["raw"].items():
        x = (a / "retained-r65-raw" / n).read_bytes()
        y = (b / "retained-r65-raw" / n).read_bytes()
        assert record(x) == before and record(y) == new_r65["raw"][n] and x == y, n
    assert old_r65["raw_bytes"] == new_r65["raw_bytes"] == 69747744
    result = {"schema": "tria-r87-gpu-old-corrected-direct-join-v1",
              "adapter": new["adapter"], "primary_complete": 156,
              "primary_literal_retained": sorted(same), "primary_changed_complete_omissions": removed,
              "retained_r65_literal_same": sorted(new_r65["raw"]),
              "removed_native_queue_payload_bytes": 14137344,
              "old_modes": old["actual_modes"], "corrected_modes": new["actual_modes"],
              "physical_speed_claim": False}
    out.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print("R87_DIRECT_RAW_JOIN_PASS current=156 old=156 changed=12 retained=144 r65_literal=264 removed_bytes=14137344")


if __name__ == "__main__":
    main()
