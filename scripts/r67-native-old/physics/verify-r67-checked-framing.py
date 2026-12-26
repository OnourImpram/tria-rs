#!/usr/bin/env python3
"""R67 checked perspective framing: strict old additive admission and corrected runtime."""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

METHOD = "frame_aabb_checked"
FIXTURE = "crates/tria-camera/tests/r67_checked_framing_desired.rs"
TARGET = "r67_checked_framing_desired"
MARKER = r"R67_FRAME_[^\r\n]+"
LEGACY = {
    "ordinary": (0, 0),
    "far-cube": (0, 4),
    "elongated-depth": (0, 4),
    "narrow-viewport": (8, 0),
}
POSE = (
    "translated-landscape", "oblique-3-4", "vertical-portrait", "point", "plane",
)
REJECT = (
    "zero-direction", "nan-direction", "positive-inf-direction", "negative-inf-direction",
    "negative-padding", "negative-zero-padding", "zero-padding", "small-padding",
    "nan-padding", "positive-inf-padding", "negative-inf-padding",
    "impossible-depth", "impossible-xy", "unrepresentable-eye",
)


def H(data):
    return hashlib.sha256(data).hexdigest()


def expected(phase):
    if phase == "legacy":
        return {
            "r67_legacy_ordinary_and_clipped_bounds": [
                f"R67_FRAME_LEGACY case={case} corners=8 outside_xy={xy} outside_depth={z} "
                "target=exact projection=exact shake=exact"
                for case, (xy, z) in LEGACY.items()
            ],
        }

    def fit(case):
        return (
            f"R67_FRAME_DESIRED case={case} corners=8 homogeneous=exact depth=exact "
            "analytic_interval=checked near_tight=true target=exact direction=aligned "
            "projection=exact shake=exact repeat=exact"
        )

    return {
        "r67_desired_checked_ordinary_and_clipped_bounds": [fit(c) for c in LEGACY],
        "r67_desired_checked_pose_padding_and_degenerate": [fit(c) for c in POSE],
        "r67_desired_checked_rejects_invalid_and_impossible_atomically": [
            f"R67_FRAME_REJECT case={c} rejected=true camera=exact shake=exact" for c in REJECT
        ],
    }


def runtime(directory, profile, phase):
    stem = f"{phase}-{profile}"
    assert (directory / f"{stem}.exit").read_bytes() == b"0\n", stem
    data = (directory / f"{stem}.log").read_bytes()
    raw = data.decode()
    want = expected(phase)
    names = list(re.finditer(r"(?m)^test (r67_[a-z0-9_]+) \.\.\. ", raw))
    assert collections.Counter(m[1] for m in names) == collections.Counter(want.keys()), (stem, names)
    assert re.findall(
        r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out",
        raw,
    ) == [("ok", str(len(want)), "0", "0", "0", "0")], stem
    rows = re.findall(MARKER, raw)
    assert collections.Counter(rows) == collections.Counter(
        item for group in want.values() for item in group
    ), (stem, rows)
    for i, match in enumerate(names):
        end = names[i + 1].start() if i + 1 < len(names) else len(raw)
        section = re.findall(MARKER, raw[match.start():end])
        assert collections.Counter(section) == collections.Counter(want[match[1]]), (stem, match[1])
    # Reject unaffiliated named test rows, even if the exact summary was forged.
    assert len(re.findall(r"(?m)^test .+? \.\.\. ", raw)) == len(want)
    return {
        "actual_log_sha256": H(data),
        "tests": len(want), "markers": len(rows),
        "marker_sha256": H("\n".join(sorted(rows)).encode()),
        "named_rows": {name: len(values) for name, values in sorted(want.items())},
    }


def missing(directory, profile, fixture):
    stem = f"desired-check-{profile}"
    assert (directory / f"{stem}.exit").read_bytes() == b"101\n", stem
    data = (directory / f"{stem}.jsonl").read_bytes()
    rows = [json.loads(line) for line in data.splitlines()]
    errors = [
        row for row in rows
        if row.get("reason") == "compiler-message" and row["message"]["level"] == "error"
    ]
    assert len(errors) == 1
    assert [r["success"] for r in rows if r.get("reason") == "build-finished"] == [False]
    error = errors[0]
    message = error["message"]
    assert message.get("code", {}).get("code") == "E0599"
    assert all(s in message["message"] for s in ("no method named", METHOD, "CameraRig"))
    assert error["target"]["name"] == TARGET and "test" in error["target"]["kind"]
    assert error["target"]["src_path"].replace("\\", "/").endswith(FIXTURE)
    lines = [
        i for i, line in enumerate(fixture.read_text().splitlines(), 1)
        if f".{METHOD}(" in line
    ]
    spans = [s for s in message["spans"] if s["is_primary"]]
    assert len(spans) == len(lines) == 1 and spans[0]["line_start"] == lines[0]
    path = spans[0]["file_name"].replace("\\", "/")
    assert path == "tests/r67_checked_framing_desired.rs" or path.endswith(FIXTURE)
    assert any(f".{METHOD}(" in row["text"] for row in spans[0]["text"])
    stderr = (directory / f"{stem}.stderr").read_bytes()
    assert b"could not compile" in stderr
    return {
        "exit": 101, "diagnostic": "E0599", "method": METHOD, "receiver": "CameraRig",
        "line": lines[0], "fixture_sha256": H(fixture.read_bytes()),
        "stdout_sha256": H(data), "stderr_sha256": H(stderr),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("baseline", "corrected"), required=True)
    parser.add_argument("--dir", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    profiles = {}
    for profile in ("debug", "release"):
        evidence = {"legacy": runtime(a.dir, profile, "legacy")}
        evidence["missing" if a.mode == "baseline" else "desired"] = (
            missing(a.dir, profile, a.fixture) if a.mode == "baseline"
            else runtime(a.dir, profile, "desired")
        )
        profiles[profile] = evidence
    phases = ("legacy",) if a.mode == "baseline" else ("legacy", "desired")
    for phase in phases:
        assert profiles["debug"][phase]["marker_sha256"] == profiles["release"][phase]["marker_sha256"]
    a.out.write_text(json.dumps({
        "classification": (
            "guarded_missing_additive_checked_framing" if a.mode == "baseline"
            else "checked_perspective_framing_controls_pass"
        ),
        "mode": a.mode,
        "profiles": profiles,
        "scope": (
            "Native perspective AABB framing with fixed projection and shake, represented strict "
            "homogeneous/depth bounds, independent analytic intervals, and atomic failure. "
            "Existing frame_aabb characterized separately; no pixel or generalized camera-fit guarantee."
        ),
    }, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
