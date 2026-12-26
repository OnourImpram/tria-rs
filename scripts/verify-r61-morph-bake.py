#!/usr/bin/env python3
"""Strict runtime/compile baseline or additive correction guard. No synthesized product execution."""
import argparse
import collections
import hashlib
import json
import math
import re
import struct
from pathlib import Path

PROFILES = ("debug", "release")
NAMES = {
    "geometry-legacy": {
        "r61_legacy_manual_bake_preserves_pose_and_old_base_transform",
        "r61_legacy_rejects_present_morphs_even_when_empty",
    },
    "geometry-desired": {
        "r61_bakes_position_morphs_without_translation_into_deltas",
        "r61_rejects_all_present_skin_and_dependent_morph_streams",
        "r61_invalid_or_unrepresentable_transform_rejects_atomically",
        "r61_morph_free_empty_and_raw_topologies_preserve_existing_semantics",
    },
    "render-legacy": {"r61_legacy_manual_affine_bake_matches_cpu_pose"},
    "render-desired": {"r61_additive_affine_bake_matches_cpu_pose"},
}
BOOL = ("false", "true")
WORDS = {
    "false": (
        [[-.25, -.375, .25], [.25, -.375, .25], [0, .125, .25]],
        [[.0625, 0, .0625]] * 3 + [[.03125, .0625, 0], [.0625, 0, 0], [-.03125, -.0625, .0625]],
    ),
    "true": (
        [[.25, -.375, .25], [-.25, -.375, .25], [.5, .125, .25]],
        [[-.0625, 0, .0625]] * 3 + [[.03125, .0625, 0], [-.0625, 0, 0], [-.03125, -.0625, .0625]],
    ),
}


def require(ok, label):
    if not ok:
        raise AssertionError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def words(rows):
    return ",".join(struct.pack(">f", x).hex() for row in rows for x in row)


def fnv(raw):
    result = 0xcbf29ce484222325
    for byte in raw:
        result = ((result ^ byte) * 0x100000001b3) & 0xffffffffffffffff
    return f"{result:016x}"


def markers(log):
    return [line[line.index("R61_AFFINE_"):] for line in log.splitlines() if "R61_AFFINE_" in line]


def expected_geo(phase):
    out = [f"R61_AFFINE_POSE reflected={reflected} state={state} exact=true conservative=true"
           for reflected in BOOL for state in range(4)]
    out += [f"R61_AFFINE_WORDS reflected={r} base={words(a)} deltas={words(b)}"
            for r, (a, b) in WORDS.items()]
    if phase == "legacy":
        out += ["R61_AFFINE_LEGACY manual=true old_base_exact=true source_exact=true",
                "R61_AFFINE_OLD_REJECT position=true named_empty=true unchanged=true"]
    else:
        out += ["R61_AFFINE_DESIRED rich=true old_base_exact=true source_exact=true",
                "R61_AFFINE_EMPTY named_empty=true streams_exact=true",
                "R61_AFFINE_REJECT delta_overflow=true base_finite=true exact=true",
                "R61_AFFINE_REJECT base_overflow=true exact=true"]
        out += [f"R61_AFFINE_REJECT skin_joints={j} skin_weights={w} exact=true"
                for j, w in (("true", "false"), ("false", "true"), ("true", "true"))]
        out += [f"R61_AFFINE_REJECT normal_delta={n} zero_present=true exact=true" for n in BOOL]
        out += [f"R61_AFFINE_REJECT empty_skin_joints={n} exact=true" for n in BOOL]
        out += [f"R61_AFFINE_REJECT transform={x} exact=true" for x in ("projective", "nonfinite", "singular")]
        out += [f"R61_AFFINE_RAW topology={x} exact=true" for x in ("LineList", "PointList")]
    return out


def guard_runtime(directory, target, profile):
    prefix = f"{target}-{profile}"
    require((directory / f"{prefix}.exit").read_text().strip() == "0", f"{prefix}: exit")
    log = (directory / f"{prefix}.log").read_text()
    names = re.findall(r"^test (r61_[a-z0-9_]+) \.\.\.", log, re.M)
    require(collections.Counter(names) == collections.Counter(NAMES[target]), f"{prefix}: named tests")
    summaries = re.findall(r"^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out", log, re.M)
    require(summaries == [(str(len(NAMES[target])), "0", "0", "0", "0")], f"{prefix}: summary")
    rows = markers(log)
    receipt = {"log_sha256": sha(log.encode()), "passed": len(names), "markers": len(rows)}
    lane, phase = target.split("-")
    if lane == "geometry":
        require(collections.Counter(rows) == collections.Counter(expected_geo(phase)), f"{prefix}: exact markers")
        receipt["marker_sha256"] = sha("\n".join(sorted(rows)).encode())
        return receipt
    rawdir = directory / f"raw-{profile}"
    by_state = {}
    for row in rows:
        match = re.fullmatch(r"R61_AFFINE_RENDER phase=(legacy|desired) state=([0-3]) covered=(\d+) rgba=([0-9a-f]{16}) depth=([0-9a-f]{16}) bounds=true pick=true workers=true exact=true", row)
        require(match is not None, f"{prefix}: render grammar")
        p, state, count, rgba_fnv, depth_fnv = match.groups()
        require(p == phase and state not in by_state, f"{prefix}: repeat/wrong phase")
        rgba = (rawdir / f"{phase}-{state}.rgba").read_bytes()
        depth = (rawdir / f"{phase}-{state}.depth-f32le").read_bytes()
        require(len(rgba) == len(depth) == 129 * 97 * 4, f"{prefix}: exact full buffers")
        z = [x[0] for x in struct.iter_unpack("<f", depth)]
        require(all(math.isfinite(value) and 0 <= value <= 1 for value in z), f"{prefix}: depth range")
        cover = sum(value < 1 for value in z)
        require(cover == int(count) > 100, f"{prefix}: actual coverage")
        require(fnv(rgba) == rgba_fnv and fnv(depth) == depth_fnv, f"{prefix}: actual hashes")
        require(any(rgba[4 * i:4 * i + 4] != bytes((0, 0, 0, 255)) for i, value in enumerate(z) if value < 1), f"{prefix}: visible color")
        by_state[state] = {"covered": cover, "rgba_sha256": sha(rgba), "depth_sha256": sha(depth)}
    require(set(by_state) == set("0123") and len({(x["rgba_sha256"], x["depth_sha256"]) for x in by_state.values()}) == 4, f"{prefix}: distinct complete poses")
    receipt["states"] = by_state
    return receipt


def guard_compile(directory, lane, profile):
    prefix = f"{lane}-desired-check-{profile}"
    require((directory / f"{prefix}.exit").read_text().strip() == "101", f"{prefix}: exact missing method RC101")
    raw = (directory / f"{prefix}.jsonl").read_bytes()
    errors, finished = [], []
    for line in raw.splitlines():
        record = json.loads(line)
        if record.get("reason") == "build-finished":
            finished.append(record.get("success"))
        if record.get("reason") == "compiler-message" and record["message"]["level"] == "error":
            errors.append(record)
    require(finished == [False] and len(errors) == 1, f"{prefix}: one compiler error and failed build")
    error = errors[0]
    msg = error["message"]
    require(msg.get("code", {}).get("code") == "E0599" and "transformed_with_position_morphs" in msg.get("message", ""), f"{prefix}: exact E0599 method")
    require(error["target"]["name"] == "r61_position_morph_bake" and "test" in error["target"]["kind"], f"{prefix}: test-only target")
    spans = [span for span in msg["spans"] if span["is_primary"]]
    expected_suffix = f"crates/tria-{lane}/tests/r61_position_morph_bake.rs"
    require(error["target"]["src_path"].replace("\\", "/").endswith(expected_suffix), f"{prefix}: exact target source")
    span_file = spans[0]["file_name"].replace("\\", "/") if len(spans) == 1 else ""
    require(len(spans) == 1 and (span_file.endswith(expected_suffix) or span_file == "tests/r61_position_morph_bake.rs"), f"{prefix}: exact fixture span")
    require(any("transformed_with_position_morphs" in item["text"] for item in spans[0]["text"]), f"{prefix}: exact source method")
    stderr = (directory / f"{prefix}.stderr").read_bytes()
    require(b"could not compile" in stderr, f"{prefix}: cargo terminal summary")
    return {"exit": 101, "errors": ["E0599"], "file": expected_suffix, "stdout_sha256": sha(raw), "stderr_sha256": sha(stderr)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=("baseline", "corrected"), required=True)
    p.add_argument("--dir", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    records = {}
    phases = ("legacy",) if args.mode == "baseline" else ("legacy", "desired")
    for profile in PROFILES:
        records[profile] = {}
        for phase in phases:
            for lane in ("geometry", "render"):
                target = f"{lane}-{phase}"
                records[profile][target] = guard_runtime(args.dir, target, profile)
        if args.mode == "baseline":
            for lane in ("geometry", "render"):
                records[profile][f"{lane}-missing"] = guard_compile(args.dir, lane, profile)
        expected = {f"{phase}-{state}.{ext}" for phase in phases for state in range(4) for ext in ("rgba", "depth-f32le")}
        require({x.name for x in (args.dir / f"raw-{profile}").iterdir()} == expected, f"{profile}: exact raw inventory")
        if args.mode == "corrected":
            require(records[profile]["render-legacy"]["states"] == records[profile]["render-desired"]["states"], f"{profile}: exact old/desired full buffers")
    for phase in phases:
        require(records["debug"][f"geometry-{phase}"]["marker_sha256"] == records["release"][f"geometry-{phase}"]["marker_sha256"], f"{phase}: debug/release geometry")
        require(records["debug"][f"render-{phase}"]["states"] == records["release"][f"render-{phase}"]["states"], f"{phase}: debug/release raw")
    args.out.write_text(json.dumps({"mode": args.mode, "classification": "guarded_missing_additive_api" if args.mode == "baseline" else "additive_controls_pass", "profiles": records}, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
