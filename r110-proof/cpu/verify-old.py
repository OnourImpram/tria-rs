#!/usr/bin/env python3
"""Strict runtime-independent reader for exact R110 raw-point rest fixture evidence."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

WORKERS = (1, 4, 16)
CASES = ("dense", "dormant", "posed")
WIDTH, HEIGHT = 128, 256
N = 32774
TARGET = "R110_RAW_POINT_REST_TARGET: dense ordinary raw points requested redundant deformation storage"
ROW = re.compile(r"^(?:test raster::r110_raw_point_rest_stream_tests::(?:healthy_dormant_and_posed_raw_points_retain_legacy_path|dense_raw_points_do_not_allocate_deformation_tuples) \.\.\. )?R110_RAW_POINT_REST case=(dense|dormant|posed) workers=(1|4|16) buffers=(\d+) tuples=(\d+) capacity=(\d+) prepared=(\d+) corners=(\d+) flat=(\d+)$", re.M)


def expected(case):
    rgba = bytearray()
    depth = bytearray()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            if case == "dense" and (x, y) == (0, 0):
                color, z = (0, 255, 0, 255), 0.5
            elif case == "dense" or (x, y) == ((3 if case == "posed" else 2), 3):
                color, z = (255, 0, 0, 255), 0.5
            else:
                color, z = (0, 0, 0, 255), 1.0
            rgba.extend(color)
            depth.extend(struct.pack("<f", z))
    return {"rgba": bytes(rgba), "depth": bytes(depth)}


def verify(root, phase):
    result = {}
    for profile in ("debug", "release"):
        base = root / profile
        rows = {}
        for mode in ("healthy", "target"):
            text = (base / f"{mode}.log").read_text()
            rc = (base / f"{mode}.exit").read_text().strip()
            red = mode == "target" and phase == "old"
            assert rc == ("101" if red else "0"), (profile, mode, rc)
            assert text.count("running 1 test") == 1, (profile, mode)
            assert text.count(TARGET) == int(red), (profile, mode)
            assert text.count("R110_RAW_POINT_REST_COMPLETE cases=3") == int(mode == "target")
            summary = "test result: FAILED. 0 passed; 1 failed;" if red else "test result: ok. 1 passed; 0 failed;"
            assert text.count(summary) == 1, (profile, mode)
            assert "error[E" not in text and "could not compile" not in text
            selected = ("dense",) if mode == "target" else ("dormant", "posed")
            matches = ROW.findall(text)
            assert len(matches) == len(selected) * len(WORKERS)
            assert text.count("R110_RAW_POINT_REST case=") == len(matches)
            for case, worker, *numeric in matches:
                key = (case, int(worker))
                assert case in selected and key not in rows
                buffers, tuples, capacity, prepared, corners, flat = map(int, numeric)
                n = N if case == "dense" else 1
                assert (prepared, corners, flat) == (1, n, 0)
                if case == "dense" and phase == "new":
                    assert (buffers, tuples, capacity) == (0, 0, 0)
                else:
                    assert (buffers, tuples) == (1, n) and capacity >= n
                rows[key] = [buffers, tuples, capacity, prepared, corners, flat]
        assert set(rows) == {(c, w) for c in CASES for w in WORKERS}
        files = {f"{case}-w{w}.{suffix}" for case in CASES for w in WORKERS for suffix in ("rgba", "depth")}
        assert {p.name for p in (base / "raw").iterdir()} == files
        digests = {}
        for case in CASES:
            oracle = expected(case)
            for w in WORKERS:
                for suffix, data in oracle.items():
                    name = f"{case}-w{w}.{suffix}"
                    actual = (base / "raw" / name).read_bytes()
                    assert actual == data, (profile, name)
                    digests[name] = hashlib.sha256(actual).hexdigest()
        result[profile] = {"work": {f"{c}/{w}": row for (c, w), row in rows.items()}, "raw": digests}
    assert result["debug"]["raw"] == result["release"]["raw"]
    return {"phase": phase, "scope": "actual native logical tuple count, no time/RSS claim", "profiles": result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--phase", choices=("old", "new"), required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.evidence, args.phase), sort_keys=True))
