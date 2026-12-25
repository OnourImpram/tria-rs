#!/usr/bin/env python3
"""Strict R41 existing-PLY/unsupported-SPZ baseline oracle. Never calls Cargo.

A success confirms only the old supported PLY path and independently authored
fixture framing, not an SPZ decoder, not a product regression, not a renderer.
"""

import collections
import json
import pathlib
import re
import sys


EXPECTED = {
    "r41_self_authored_wire_has_exact_grouped_streams_and_gzip_framing": [
        f"R41_SPZ_BASELINE_WIRE degree={degree} decoded={size} gzip={size + 23}"
        for degree, size in enumerate((56, 74, 104, 146))
    ],
    "r41_independent_quantized_classic_ply_oracle_all_degrees": [
        f"R41_SPZ_BASELINE_PLY degree={degree} splats=2 sh=exact"
        for degree in range(4)
    ],
    "r41_existing_ply_accepts_opacity_endpoints_and_enforces_count": [
        "R41_SPZ_BASELINE_PLY_ENDPOINTS alpha=0,1 count_limit=checked"
    ],
    "r41_prior_strict_and_legacy_ply_intentionally_reject_spz_gzip": [
        f'R41_SPZ_BASELINE_UNSUPPORTED gzip_bytes={size} strict="unterminated ply header" legacy="unterminated ply header"'
        for size in (169, 94)
    ],
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def classify(log, cargo_exit):
    try:
        require(cargo_exit == 0, "native cargo did not exit zero")
        require(
            not re.search(r"panicked at|\bFAILED\b|^error(?:\[|:)", log, re.M),
            "panic/error/failure in actual log",
        )
        counts = re.findall(
            r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; "
            r"(\d+) ignored; (\d+) measured; (\d+) filtered out;",
            log,
        )
        require(counts == [("ok", "4", "0", "0", "0", "0")], "result count")
        rows = re.findall(
            r"(?ms)^test ([a-zA-Z0-9_:]+) \.\.\. (.*?)(?=^test |^test result:|\Z)",
            log,
        )
        require(
            collections.Counter(name for name, _ in rows)
            == collections.Counter(EXPECTED.keys()),
            "exact test inventory",
        )
        for name, segment in rows:
            lines = segment.strip().splitlines()
            require(lines[-1:] == ["ok"], name + " did not finish with ok")
            require(lines[:-1] == EXPECTED[name], name + " ordered marker mismatch")
        markers = re.findall(r"R41_SPZ_BASELINE_[^\n\r]+", log)
        expected_markers = sum(EXPECTED.values(), [])
        require(
            collections.Counter(markers) == collections.Counter(expected_markers),
            "global marker inventory",
        )
        return {
            "status": "confirmed_existing_ply_boundary",
            "cargo_exit": cargo_exit,
            "tests": len(rows),
            "wire_degrees": 4,
            "classic_ply_degrees": 4,
            "classic_ply_endpoint_count_controls": 1,
            "legacy_and_strict_gzip_rejections": 2,
            "markers": len(markers),
            "scope": "existing PLY controls only; additive SPZ decoder does not yet exist",
        }
    except (AssertionError, IndexError, ValueError) as exc:
        return {"status": "inconclusive", "cargo_exit": cargo_exit, "reason": str(exc)}


def self_test():
    summary = "test result: ok. 4 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n"
    valid = "running 4 tests\n" + "".join(
        "test " + name + " ... " + "\n".join(markers) + "\nok\n"
        for name, markers in EXPECTED.items()
    ) + "\n" + summary
    require(classify(valid, 0)["status"] == "confirmed_existing_ply_boundary", "positive")
    negatives = [
        (valid, 101),
        (valid.replace("4 passed", "3 passed"), 0),
        (valid.replace("0 ignored", "1 ignored"), 0),
        (valid.replace("degree=0 decoded=56", "degree=0 decoded=55"), 0),
        (valid.replace("sh=exact", "sh=wrong", 1), 0),
        (valid.replace('"unterminated ply header"', '"wrong cause"', 1), 0),
        (valid.replace("\nok\n", "\nFAILED\n", 1), 0),
        (valid.replace("test r41_existing_ply_accepts_opacity_endpoints_and_enforces_count", "test wrong"), 0),
        (valid + "R41_SPZ_BASELINE_WIRE degree=0 decoded=56 gzip=79\n", 0),
        (valid + "thread 'x' panicked at 'unexpected'\n", 0),
    ]
    for log, code in negatives:
        require(classify(log, code)["status"] == "inconclusive", "negative accepted")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
        print("R41_SPZ_BASELINE_PURE_GUARD synthetic_controls=11")
    else:
        if len(sys.argv) != 4:
            raise SystemExit("usage: verify-r41-spz-v3-baseline.py LOG CARGO_EXIT RECEIPT")
        log = pathlib.Path(sys.argv[1]).read_text()
        result = classify(log, int(sys.argv[2]))
        pathlib.Path(sys.argv[3]).write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result, sort_keys=True))
        raise SystemExit(0 if result["status"] == "confirmed_existing_ply_boundary" else 1)
