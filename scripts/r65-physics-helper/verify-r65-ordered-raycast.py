#!/usr/bin/env python3
"""Strict R65 ordered collider ray old/additive corrected runtime guard."""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

TARGETS = {"legacy": "r65_ordered_raycast_legacy", "desired": "r65_ordered_raycast_desired"}
SUFFIXES = ("ordinary", "numeric_ties", "long_cutoff", "domain_state")


def H(raw):
    return hashlib.sha256(raw).hexdigest()


def expected_rows(phase):
    rows = {f"r65_{phase}_ordered_raycast_{name}": [] for name in SUFFIXES}
    for mirrored in ("false", "true"):
        for reverse in ("false", "true"):
            for scale in range(4):
                rows[f"r65_{phase}_ordered_raycast_ordinary"].append(
                    f"R65_RAY_ALL_ORDINARY phase={phase} mirrored={mirrored} reverse={reverse} scale={scale} all=6 mesh_once=true shorter=5 inclusive=2 just_short=1 zero=1 role_filter=2 sensor_excluded=true legacy_bits=true state_exact=true"
                )
            rows[f"r65_{phase}_ordered_raycast_numeric_ties"].append(
                f"R65_RAY_ALL_TIES phase={phase} mirrored={mirrored} reverse={reverse} signed_zero_bits=00000000,80000000 numeric_zero_tie=id positive_tie=id zero_count=2 all=4 legacy_bits=true state_exact=true"
            )
            rows[f"r65_{phase}_ordered_raycast_long_cutoff"].append(
                f"R65_RAY_ALL_LONG phase={phase} mirrored={mirrored} reverse={reverse} public_ties=4 precise_order=plane,plane,mesh,sphere equal_true_tie=id past_cutoff_excluded=true past_public_rounded=true extended=5 legacy_bits=true state_exact=true"
            )
    rows[f"r65_{phase}_ordered_raycast_domain_state"].append(
        f"R65_RAY_ALL_DOMAIN phase={phase} invalid_queries=8 callbacks=0 empty_world=true actual_trigger_snapshot=exact accumulator=exact sensor_excluded=true immediate_edit=true state_exact=true"
    )
    assert sorted(map(len, rows.values())) == [1, 4, 4, 16]
    return rows


def all_rows(phase):
    return [row for block in expected_rows(phase).values() for row in block]


def runtime(directory, phase, profile):
    stem = f"{phase}-{profile}"
    raw = (directory / f"{stem}.log").read_bytes()
    assert (directory / f"{stem}.exit").read_text().strip() == "0", stem
    text = raw.decode()
    blocks = list(re.finditer(r"(?m)^test (r65_[a-z0-9_]+) \.\.\.", text))
    names = [block[1] for block in blocks]
    expected = expected_rows(phase)
    assert collections.Counter(names) == collections.Counter(expected.keys()), (stem, names)
    summaries = re.findall(
        r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out",
        text, re.M,
    )
    assert summaries == [("ok", "4", "0", "0", "0", "0")], (stem, summaries)
    marker = r"R65_RAY_ALL_[^\r\n]+"
    actual = re.findall(marker, text)
    wanted = all_rows(phase)
    assert collections.Counter(actual) == collections.Counter(wanted), (
        stem, collections.Counter(wanted) - collections.Counter(actual),
        collections.Counter(actual) - collections.Counter(wanted),
    )
    for i, block in enumerate(blocks):
        end = blocks[i + 1].start() if i + 1 < len(blocks) else len(text)
        observed = re.findall(marker, text[block.start():end])
        assert collections.Counter(observed) == collections.Counter(expected[block[1]]), (
            stem, block[1], observed,
        )
    return {
        "actual_log_sha256": H(raw),
        "passed": 4,
        "markers": 25,
        "marker_sha256": H("\n".join(sorted(actual)).encode()),
        "target_rows": {name: len(rows) for name, rows in sorted(expected.items())},
    }


def missing(directory, profile, fixture):
    stem = f"desired-check-{profile}"
    assert (directory / f"{stem}.exit").read_text().strip() == "101", stem
    raw = (directory / f"{stem}.jsonl").read_bytes()
    logs = [json.loads(line) for line in raw.splitlines()]
    errors = [
        item for item in logs
        if item.get("reason") == "compiler-message" and item["message"]["level"] == "error"
    ]
    assert len(errors) == 1 and [
        item["success"] for item in logs if item.get("reason") == "build-finished"
    ] == [False], stem
    row = errors[0]
    msg = row["message"]
    assert msg.get("code", {}).get("code") == "E0599"
    assert all(
        text in msg["message"] for text in ("no method named", "raycast_all_filtered", "PhysicsWorld")
    )
    target = row["target"]
    path = "crates/tria-physics/tests/r65_ordered_raycast_desired.rs"
    assert target["name"] == TARGETS["desired"] and "test" in target["kind"]
    assert target["src_path"].replace("\\", "/").endswith(path)
    spans = [span for span in msg["spans"] if span["is_primary"]]
    lines = [
        i for i, line in enumerate(fixture.read_text().splitlines(), 1)
        if ".raycast_all_filtered(" in line
    ]
    assert len(spans) == len(lines) == 1 and spans[0]["line_start"] == lines[0]
    file = spans[0]["file_name"].replace("\\", "/")
    assert file == "tests/r65_ordered_raycast_desired.rs" or file.endswith(path)
    assert any(".raycast_all_filtered(" in line["text"] for line in spans[0]["text"])
    stderr = (directory / f"{stem}.stderr").read_bytes()
    assert b"could not compile" in stderr
    return {
        "exit": 101,
        "error": "E0599",
        "method": "raycast_all_filtered",
        "type": "PhysicsWorld",
        "line": lines[0],
        "stdout_sha256": H(raw),
        "stderr_sha256": H(stderr),
        "fixture_sha256": H(fixture.read_bytes()),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["baseline", "corrected"], required=True)
    parser.add_argument("--dir", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    profiles = {}
    for profile in ("debug", "release"):
        entry = {"legacy": runtime(args.dir, "legacy", profile)}
        if args.mode == "baseline":
            entry["missing"] = missing(args.dir, profile, args.fixture)
        else:
            entry["desired"] = runtime(args.dir, "desired", profile)
        profiles[profile] = entry
    phases = ("legacy",) if args.mode == "baseline" else ("legacy", "desired")
    for phase in phases:
        assert profiles["debug"][phase]["marker_sha256"] == profiles["release"][phase]["marker_sha256"]
    args.out.write_text(json.dumps({
        "classification": "guarded_missing_additive_api" if args.mode == "baseline" else "ordered_additive_controls_pass",
        "mode": args.mode,
        "profiles": profiles,
        "scope": "Existing non-sensor collider intersections, one nearest entry per body, numeric widened-distance then BodyId ordering; no all-surface or simulation claim",
    }, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
