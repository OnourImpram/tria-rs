#!/usr/bin/env python3
"""Verify actual old/corrected R100 work and complete ordinal outputs.

This helper does not run cargo or simulate an implementation. It checks
actual executed proof logs and original little-endian ordinal files.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import stat
import struct

# case: literal expected identities, old nodes, old clips, new nodes, new clips
CASES = {
    "inside_borrowed": (list(range(32768)), 16383, 32768, 1, 0),
    "inside_owned_reflection": (list(range(32768)), 16383, 32768, 1, 0),
    "mixed_interleaved": (list(range(0, 32768, 2)), 8193, 16384, 3, 0),
    "inside_perspective": (list(range(2048)), 1023, 2048, 1, 0),
    "interior_uncertain_siblings": ([0, 1, 2, 4, 5, 6], 3, 8, 3, 4),
    "outside_grid": ([], 1, 0, 1, 0),
    "tangent_and_corner": ([0, 1, 3], 1, 4, 1, 4),
    "crossing_duplicates_near": ([0, 2, 3], 1, 4, 1, 4),
    "multi_plane_uncertainty": ([0, 3], 1, 4, 1, 4),
    "large_translation_uncertain": ([0, 1], 1, 2, 1, 2),
    "empty_mesh": ([], 0, 0, 0, 0),
    "line_mesh": ([], 0, 0, 0, 0),
    "point_mesh": ([], 0, 0, 0, 0),
}
OLD_RED = {
    "r100_frustum_interior_borrowed_grid",
    "r100_frustum_interior_owned_reflected_affine_grid",
    "r100_frustum_mixed_interleaved_clusters",
    "r100_frustum_interior_perspective_grid",
    "r100_frustum_interior_and_uncertain_siblings",
}
MARKER = re.compile(
    r"(?:test [^\r\n]+ \.\.\. )?R100_FRUSTUM case=([a-z_]+) "
    r"ids=(\d+) nodes=(\d+) clips=(\d+) bytes=(\d+) fnv=([0-9a-f]{16})"
)

def require(condition, message):
    if not condition:
        raise ValueError(message)

def fnv(raw):
    value = 0xCBF29CE484222325
    for b in raw:
        value = ((value ^ b) * 0x100000001B3) & ((1 << 64) - 1)
    return f"{value:016x}"

def record(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def verify(mode, stdout, stderr, rc, directory):
    require(mode in {"old", "corrected"}, "known mode")
    require(rc == (101 if mode == "old" else 0), "actual cargo exit")
    require(not directory.is_symlink() and directory.is_dir(), "proof output directory")
    require({p.name for p in directory.iterdir()} == {c + ".ids" for c in CASES}, "complete original raw inventory")
    require("R100_FRUSTUM case=" not in stderr, "observations must appear in stdout")
    rows = {}
    for line in stdout.splitlines():
        if "R100_FRUSTUM case=" not in line:
            continue
        match = MARKER.fullmatch(line)
        require(match is not None, "malformed or split marker")
        case, count, nodes, clips, size, digest = match.groups()
        require(case in CASES and case not in rows, "duplicate or unknown case")
        expected, old_nodes, old_clips, new_nodes, new_clips = CASES[case]
        want = (old_nodes, old_clips) if mode == "old" else (new_nodes, new_clips)
        require((int(nodes), int(clips)) == want, f"{case}: actual call counts")
        p = directory / (case + ".ids")
        require(stat.S_ISREG(p.lstat().st_mode), "ordinary raw output file")
        raw = p.read_bytes()
        expected_bytes = b"".join(struct.pack("<I", i) for i in expected)
        require(raw == expected_bytes and len(raw) == int(size) == 4 * int(count), f"{case}: full sorted ordinal bytes")
        require(digest == fnv(raw), f"{case}: actual log/byte binding")
        rows[case] = {"ids": int(count), "nodes": int(nodes), "clips": int(clips),
                      "raw": record(raw)}
    require(set(rows) == set(CASES), "all exact observations")
    outcomes = re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; 0 ignored;", stdout)
    require(outcomes == ([("FAILED", "6", "5")] if mode == "old" else [("ok", "11", "0")]), "exact 11 test outcomes")
    red = set(re.findall(r"(?m)^    bvh::r100_frustum_subtree_tests::(r100_frustum_[a-z_]+)\r?$", stdout))
    require(red == (OLD_RED if mode == "old" else set()), "all and only intended old red tests")
    # libtest --nocapture leaves panic hooks free to emit on stderr. Preserve
    # both original channels, never stitch split markers, and demand one
    # correctly named failure per intended old test across the two channels.
    failures = [m for log in (stdout, stderr)
                for m in re.findall(r"R100_FRUSTUM_REQUIRED ([a-z_]+) narrow triangle calls", log)]
    expected_failures = ["inside_borrowed", "inside_owned_reflection", "mixed_interleaved",
                         "inside_perspective", "interior_uncertain_siblings"] if mode == "old" else []
    require(Counter(failures) == Counter(expected_failures), "exact old work-only panics once each")
    return {"mode": mode, "actualExit": rc, "tests": 11, "cases": rows,
            "totalClips": sum(x["clips"] for x in rows.values()),
            "totalNodeClassifications": sum(x["nodes"] for x in rows.values()),
            "scope": "actual call counts and original sorted triangle ordinals, not elapsed-time speed"}

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("old", "corrected"))
    p.add_argument("stdout", type=Path)
    p.add_argument("stderr", type=Path)
    p.add_argument("exit", type=Path)
    p.add_argument("raw_directory", type=Path)
    a = p.parse_args()
    out, err, exit_raw = a.stdout.read_bytes(), a.stderr.read_bytes(), a.exit.read_bytes()
    result = verify(a.mode, out.decode("utf-8"), err.decode("utf-8"),
                    int(exit_raw.strip()), a.raw_directory)
    result["providerLogs"] = {"stdout": record(out), "stderr": record(err), "exit": record(exit_raw)}
    print(json.dumps(result, indent=2, sort_keys=True))
