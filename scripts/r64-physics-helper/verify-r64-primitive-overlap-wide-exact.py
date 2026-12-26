#!/usr/bin/env python3
"""Replay the separate R64 exact represented spherical boundary controls."""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

NAMES = {
    "r64_primitive_overlap_wide_spherical_exact_orthogonal_and_axial_boundary": "R64_PRIMITIVE_OVERLAP_EXACT_WIDE axial_and_orthogonal shapes=2 mirrored=2 rows=20 true_tangent=true true_inside=true axial_outside=false orthogonal_outside=false",
    "r64_primitive_overlap_wide_spherical_exact_combined_radius_residual": "R64_PRIMITIVE_OVERLAP_EXACT_WIDE radius_residual shapes=2 mirrored=2 rows=16 true_tangent=true true_inside=true excess_outside=false orthogonal_outside=false",
}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def audit(log, exit_file):
    raw = log.read_bytes()
    assert exit_file.read_text().strip() == "0"
    text = raw.decode()
    names = re.findall(r"^test (r64_[a-z0-9_]+) \.\.\.", text, re.M)
    assert collections.Counter(names) == collections.Counter(NAMES.keys())
    summaries = re.findall(
        r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out",
        text, re.M,
    )
    assert summaries == [("ok", "2", "0", "0", "0", "0")]
    rows = re.findall(r"R64_PRIMITIVE_OVERLAP_[^\r\n]+", text)
    assert collections.Counter(rows) == collections.Counter(NAMES.values())
    for name, row in NAMES.items():
        # Single-threaded --nocapture permits inline marker or separate line.
        match = re.search(r"^test " + name + r" \.\.\.([^\n]*\n(?:[^\n]*\n)*?)(?=^test |\Z)", text, re.M)
        assert match and row in match.group(1)
    return {"actual_log_sha256": digest(raw), "passed": 2, "markers": 2,
            "represented_controls": 36, "marker_sha256": digest("\n".join(sorted(rows)).encode())}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--exit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.log, args.exit)
    result["classification"] = "exact_spherical_boundary_controls_pass"
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")

if __name__ == "__main__":
    main()
