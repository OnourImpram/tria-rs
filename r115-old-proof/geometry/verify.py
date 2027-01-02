#!/usr/bin/env python3
"""Verify captured native R115 query evidence, not a runtime substitute."""
import argparse
import hashlib
import json
from pathlib import Path
import re

EXPECTED = {
    "healthy-baseline": [0, 1, 5, 6],
    "healthy-local-filters": [1],
    "healthy-all-layers": [1, 5, 6],
    "healthy-no-layer": [],
    "healthy-reparent": [1, 4],
    "healthy-restored": [1],
    "hidden-root": [0, 1, 5, 6],
    "visible-root": [0, 1, 2, 3, 4, 5, 6],
    "hidden-overflow": [0, 1, 5, 6],
    "repaired": [0, 1, 5, 6],
}
TARGETS = {"hidden-root", "visible-root", "hidden-overflow"}
HEALTHY = "authored_query_retains_layer_tag_sidecar_and_order"
TARGET = "authored_query_survives_invalid_world_transforms"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def validate(mode, stdout, stderr, status):
    old = mode == "old"
    assert status == (101 if old else 0)
    text = stdout.decode()
    err = stderr.decode()
    rows = re.findall(r"R115_QUERY ([\w-]+) actual=(\[[\d, ]*\]) expected=(\[[\d, ]*\])", text)
    assert [label for label, _, _ in rows] == list(EXPECTED)
    assert text.count("R115_QUERY ") == len(rows)
    actual = {}
    for label, values, expectation in rows:
        assert json.loads(expectation) == EXPECTED[label]
        actual[label] = json.loads(values)
        assert actual[label] == ([0, 1] if old and label in TARGETS else EXPECTED[label])
    assert re.findall(r"^running (\d+) tests$", text, re.M) == ["2"]
    test_names = re.findall(r"^test (\w+) \.\.\. R115_QUERY ", text, re.M)
    assert test_names == [HEALTHY, TARGET]
    for name, first, last, outcome in [
        (HEALTHY, "healthy-baseline", "healthy-restored", "ok"),
        (TARGET, "hidden-root", "repaired", "FAILED" if old else "ok"),
    ]:
        start = text.index("test " + name + " ... R115_QUERY " + first)
        end = text.index("R115_QUERY " + last + " ", start)
        final_line_end = text.index("\n", end)
        assert text[final_line_end + 1:].splitlines()[0] == outcome
    expected_summary = (
        "test result: FAILED. 1 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out"
        if old else
        "test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out"
    )
    assert text.count(expected_summary) == 1
    assert text.count("test result:") == 1
    assert err.count("R115_STRUCTURAL_QUERY_REQUIRED") == int(old)
    assert err.count("panicked at") == int(old)
    if old:
        assert re.search(r"^failures:\n\s+" + TARGET + r"$", text, re.M)
        assert TARGET in err
    return {"mode": mode, "status": status, "stdoutSha256": digest(stdout),
            "stderrSha256": digest(stderr), "rows": actual,
            "targets": len(TARGETS), "retained": len(EXPECTED) - len(TARGETS)}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("old", "new"))
    parser.add_argument("stdout", type=Path)
    parser.add_argument("stderr", type=Path)
    parser.add_argument("status", type=int)
    args = parser.parse_args()
    print(json.dumps(validate(args.mode, args.stdout.read_bytes(), args.stderr.read_bytes(), args.status), sort_keys=True))
