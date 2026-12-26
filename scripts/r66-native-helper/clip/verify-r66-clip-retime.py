#!/usr/bin/env python3
"""Exact R66 authored clip retime old additive API admission/corrected runtime guard."""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

FACTORS = ("3f000000", "3f800000", "3fc00000", "40000000")
FIXTURE = "crates/tria-animation/tests/r66_clip_retime_desired.rs"
TARGET = "r66_clip_retime_desired"

def H(raw):
    return hashlib.sha256(raw).hexdigest()

def expected(phase):
    rows = {
        f"r66_{phase}_retime_vectors": [
            f"R66_RETIME_VECTOR phase={phase} factor={factor} samples=21 step=6 key_bits=exact cubic_derivatives=checked scene=analytic prior_direct=true source_unchanged=true"
            for factor in FACTORS
        ],
        f"r66_{phase}_retime_rotations": [
            f"R66_RETIME_ROTATION phase={phase} factor={factor} basis=independent linear=5 antipodal=5 cubic_playback=9 hold=analytic scene=analytic key_bits=exact prior_direct=true source_unchanged=true"
            for factor in FACTORS
        ],
    }
    if phase == "desired":
        rows["r66_desired_retime_domain"] = [
            "R66_RETIME_DOMAIN invalid_factors=6 atomic=true",
            *[f"R66_RETIME_RANGE case={case} rejected=true atomic=true"
              for case in ("duration_overflow", "key_collapse", "derivative_overflow", "derivative_underflow")],
            "R66_RETIME_ZERO duration=zero factors=4 key_bits=exact sample=exact source_unchanged=true",
        ]
    return rows

def runtime(directory, profile, phase):
    stem = f"{phase}-{profile}"
    assert (directory / f"{stem}.exit").read_text().strip() == "0", stem
    raw = (directory / f"{stem}.log").read_bytes()
    s = raw.decode()
    want = expected(phase)
    tests = list(re.finditer(r"(?m)^test (r66_[a-z0-9_]+) \.\.\.", s))
    assert collections.Counter(m[1] for m in tests) == collections.Counter(want.keys()), (stem, tests)
    summaries = re.findall(
        r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out",
        s,
    )
    assert summaries == [("ok", str(len(want)), "0", "0", "0", "0")], (stem, summaries)
    marker = r"R66_RETIME_[^\r\n]+"
    all_rows = re.findall(marker, s)
    expected_rows = [m for group in want.values() for m in group]
    assert collections.Counter(all_rows) == collections.Counter(expected_rows), (stem, all_rows)
    for i, test in enumerate(tests):
        end = tests[i+1].start() if i+1 < len(tests) else len(s)
        region = re.findall(marker, s[test.start():end])
        assert collections.Counter(region) == collections.Counter(want[test[1]]), (stem, test[1], region)
    return {
        "actual_log_sha256": H(raw), "tests": len(want), "markers": len(all_rows),
        "marker_sha256": H("\n".join(sorted(all_rows)).encode()),
        "named_rows": {k: len(v) for k, v in sorted(want.items())},
    }

def missing(directory, profile, fixture):
    stem = f"desired-check-{profile}"
    assert (directory / f"{stem}.exit").read_text().strip() == "101", stem
    raw = (directory / f"{stem}.jsonl").read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    errors = [r for r in rows if r.get("reason") == "compiler-message" and r["message"]["level"] == "error"]
    assert len(errors) == 1 and [r["success"] for r in rows if r.get("reason") == "build-finished"] == [False]
    err = errors[0]
    msg = err["message"]
    assert msg.get("code", {}).get("code") == "E0599"
    assert all(x in msg["message"] for x in ("no method named", "retimed", "Clip")), msg["message"]
    assert err["target"]["name"] == TARGET and "test" in err["target"]["kind"]
    assert err["target"]["src_path"].replace("\\", "/").endswith(FIXTURE)
    spans = [s for s in msg["spans"] if s["is_primary"]]
    lines = [i for i, line in enumerate(fixture.read_text().splitlines(), 1) if ".retimed(scale)" in line]
    assert len(spans) == len(lines) == 1 and spans[0]["line_start"] == lines[0]
    path = spans[0]["file_name"].replace("\\", "/")
    assert path == "tests/r66_clip_retime_desired.rs" or path.endswith(FIXTURE)
    assert any(".retimed(scale)" in r["text"] for r in spans[0]["text"])
    stderr = (directory / f"{stem}.stderr").read_bytes()
    assert b"could not compile" in stderr
    return {
        "exit": 101, "error": "E0599", "method": "retimed", "type": "Clip", "line": lines[0],
        "fixture_sha256": H(fixture.read_bytes()), "stdout_sha256": H(raw), "stderr_sha256": H(stderr),
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("baseline", "corrected"), required=True)
    ap.add_argument("--dir", type=Path, required=True)
    ap.add_argument("--fixture", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    profiles = {}
    for profile in ("debug", "release"):
        result = {"legacy": runtime(args.dir, profile, "legacy")}
        if args.mode == "baseline":
            result["missing"] = missing(args.dir, profile, args.fixture)
        else:
            result["desired"] = runtime(args.dir, profile, "desired")
        profiles[profile] = result
    for phase in ("legacy",) if args.mode == "baseline" else ("legacy", "desired"):
        assert profiles["debug"][phase]["marker_sha256"] == profiles["release"][phase]["marker_sha256"], phase
    args.out.write_text(json.dumps({
        "mode": args.mode,
        "classification": "guarded_missing_additive_retime" if args.mode == "baseline" else "immutable_authored_retime_controls_pass",
        "profiles": profiles,
        "scope": "Native immutable uniform authored time scale, inverse derivative scaling, represented f32 validation and independent sampling controls; no morph/skin/SDK or generalized parity",
    }, indent=2, sort_keys=True) + "\n")

if __name__ == "__main__":
    main()
