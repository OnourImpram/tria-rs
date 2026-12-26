#!/usr/bin/env python3
"""Strict supplemental R63 rational-zero regression runtime receipt."""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

NAMES = (
    "r63_surface_rational_zero_face_and_strict_adjacent_misses",
    "r63_surface_rational_zero_segment_and_strict_adjacent_misses",
)
MARKERS = (
    "R63_SURFACE_RATIONAL face_zero=exact reverse=exact positive_inclusive=true below_ulp_miss=true outside_miss=true ambiguous_outside_miss=true",
    "R63_SURFACE_RATIONAL segment_zero=exact reverse=exact positive_radius=true one_ulp_off_miss=true outside_miss=true ambiguous_outside_miss=true",
)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def audit(log, rc):
    assert rc.strip() == "0", rc
    text = log.decode()
    names = re.findall(r"^test (r63_[a-z0-9_]+) \.\.\.", text, re.M)
    assert collections.Counter(names) == collections.Counter(NAMES), names
    summaries = re.findall(
        r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out",
        text,
        re.M,
    )
    assert summaries == [("ok", "2", "0", "0", "0", "0")], summaries
    rows = re.findall(r"R63_SURFACE_[^\r\n]+", text)
    assert collections.Counter(rows) == collections.Counter(MARKERS), rows
    return {
        "classification": "strict_rational_zero_controls_pass",
        "passed": 2,
        "failed": 0,
        "markers": 2,
        "marker_sha256": sha("\n".join(sorted(rows)).encode()),
        "actual_log_sha256": sha(log),
        "names": sorted(names),
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--exit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    receipt = audit(args.log.read_bytes(), args.exit.read_text())
    args.out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")

if __name__ == "__main__":
    main()
