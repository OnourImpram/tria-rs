#!/usr/bin/env python3
"""Independent parser for exact native OLD/NEW scale-rotation regression logs."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import struct

TARGETS = {
    "small_normal": ("finite_small_normal_rotation", ((0, 1, 0), (-1, 0, 0), (0, 0, 1))),
    "smallest_subnormal": ("finite_smallest_subnormal_rotation", ((0, 1, 0), (-1, 0, 0), (0, 0, 1))),
    "large": ("finite_large_rotation", ((0, 1, 0), (-1, 0, 0), (0, 0, 1))),
    "large_negative": ("finite_large_negative_scale_rotation", ((1, 0, 0), (0, 0, 1), (0, -1, 0))),
}
CONTROLS = {"healthy_ordinary", "healthy_invalid"}
IDENTITY = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def require(value, context):
    if not value:
        raise ValueError(context)


def match_matrix(words, expected, tol):
    require(isinstance(words, list) and len(words) == 3, "matrix columns")
    for col, want in zip(words, expected):
        require(isinstance(col, list) and len(col) == 3, "matrix column size")
        for word, x in zip(col, want):
            require(type(word) is int and 0 <= word < 2**32, "f32 word")
            actual = struct.unpack(">f", struct.pack(">I", word))[0]
            require(abs(actual - x) <= tol, f"matrix word {word} != {x}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("old", "new"))
    ap.add_argument("stdout", type=Path)
    ap.add_argument("exit", type=Path)
    ap.add_argument("receipt", type=Path)
    a = ap.parse_args()
    old = a.mode == "old"
    log = a.stdout.read_bytes()
    text = log.decode("utf-8")
    require(a.exit.read_text().strip() == ("101" if old else "0"), "native exit")
    rows = {}
    for m in re.finditer(r"R105_MAT3 ([a-z_]+) (OK|ERR|PASS)([^\r\n]*)", text):
        name, status, suffix = m.groups()
        require(name not in rows, f"duplicate marker {name}")
        rows[name] = (status, suffix.strip())
    require(set(rows) == set(TARGETS) | CONTROLS, "marker inventory")
    for name in CONTROLS:
        require(rows[name] == ("PASS", ""), name)
        require(re.search(r"test " + name + r"\w* \.\.\.(?: R105_MAT3 [^\n]+\n)? ok", text)
                or re.search(r"test " + name + r"\w* \.\.\. R105_MAT3 [^\n]+\nok", text), name + " test")
    raw = {}
    for name, (test, expected) in TARGETS.items():
        status, suffix = rows[name]
        if old and name in {"small_normal", "smallest_subnormal"}:
            require(status == "ERR" and suffix == 'DegenerateInput { context: "Mat3::from_quat" }', name)
            raw[name] = suffix
        else:
            require(status == "OK", name + " matrix status")
            words = ast.literal_eval(suffix)
            match_matrix(words, IDENTITY if old else expected, 0 if old else 2e-6)
            raw[name] = words
        outcome = "FAILED" if old else "ok"
        require(re.search(r"test " + test + r" \.\.\.(?: R105_MAT3 [^\n]+\n)? *" + outcome, text),
                name + " test outcome")
    require(re.search(
        r"test result: " + (r"FAILED\. 2 passed; 4 failed" if old else r"ok\. 6 passed; 0 failed")
        + r"; 0 ignored; 0 measured; 0 filtered out", text), "native test summary")
    a.receipt.write_text(json.dumps({
        "mode": a.mode, "stdout_sha256": hashlib.sha256(log).hexdigest(),
        "target_rows": raw, "healthy_controls": sorted(CONTROLS), "verified": True,
    }, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main()
