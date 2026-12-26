#!/usr/bin/env python3
"""Strict compatible mesh merge baseline or additive correction guard. No synthesized product execution."""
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
        "r62_legacy_rejects_morphs_and_manual_join_is_exact",
        "r62_legacy_mixed_attribute_defaults_and_drop_are_unchanged",
    },
    "geometry-desired": {
        "r62_compatible_merge_preserves_all_occurrences_and_morph_streams",
        "r62_checked_budgets_reject_before_output",
        "r62_incompatible_topology_optional_streams_and_skin_reject",
        "r62_incompatible_morph_names_order_streams_and_counts_reject",
        "r62_raw_topology_and_empty_matching_schema_preserve_indices_and_presence",
    },
    "render-legacy": {"r62_legacy_manual_join_matches_separate_draws"},
    "render-desired": {"r62_additive_compatible_join_matches_separate_draws"},
}
BOOL = ("false", "true")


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
    return [line[line.index("R62_MERGE_"):] for line in log.splitlines() if "R62_MERGE_" in line]


def expected_streams():
    # Independent dyadic input words, exact concatenate in original order.
    base = [
        [(-.75,-.25,.25),(-.25,-.25,.25),(-.75,.25,.25),(-.875,.75,.5)],
        [(.25,-.25,.25),(.75,-.25,.25),(.25,.25,.25)],
    ]
    streams = {}
    def add(name,rows): streams.setdefault(name,[]).extend(rows)
    for right,positions in enumerate(base):
        n=len(positions)
        add("position",positions)
        add("normal",[(0.,0.,1.)]*n)
        add("uv",[(i/8.,.75 if right else -0.) for i in range(n)])
        add("tangent",[(1.,-0.,0.,-1. if right else 1.)]*n)
        add("uv1",[(i/16.,.5) for i in range(n)])
        add("source_uv0",[(.25,i/8.) for i in range(n)])
        add("color",[(.5 if right else .25,i/8.,.75,.5 if right else 1.) for i in range(n)])
        add("morph0.position",[(-.125 if right else .125,0.,0.)]*n)
        add("morph0.normal",[(0.,-.125,0.) if right else (.125,0.,0.)]*n)
        add("morph0.tangent",[(0.,-.125 if right else .125,0.)]*n)
        add("morph1.position",[(0.,(i%2)*.0625,.0625 if right else .125) for i in range(n)])
    out={key:words(values) for key,values in streams.items()}
    out["index"]=",".join(f"{x:08x}" for x in (0,1,2,6,4,5))
    return out


def expected_geo(phase):
    out=[f"R62_MERGE_STREAM name={key} words={value}" for key,value in expected_streams().items()]
    out += [f"R62_MERGE_POSE state={state} conservative=true exact=true" for state in range(4)]
    if phase == "legacy":
        out += ["R62_MERGE_LEGACY old_morph_reject=true manual_exact=true old_plain_exact=true source_exact=true",
                "R62_MERGE_OLD_MIXED documented_fill=true documented_drop=true source_exact=true"]
    else:
        out += ["R62_MERGE_DESIRED all_streams=true indices=true unused=true old_plain_exact=true source_exact=true",
                "R62_MERGE_BUDGET vertex_rejected=true index_rejected=true empty_slice=true exact_fit=true source_exact=true",
                "R62_MERGE_REJECT topology=true exact=true",
                "R62_MERGE_EMPTY matching_presence=true mismatch_reject=true source_exact=true"]
        out += [f"R62_MERGE_REJECT optional={x} exact=true" for x in ("tangent","uv1","source_uv0","color")]
        out += [f"R62_MERGE_REJECT joints={j} weights={w} exact=true" for j,w in (("true","false"),("false","true"),("true","true"))]
        out += [f"R62_MERGE_REJECT empty_skin_joints={j} exact=true" for j in BOOL]
        out += [f"R62_MERGE_REJECT morph={x} exact=true" for x in ("count","name","order","position","normal","tangent","present_zero")]
        out += [f"R62_MERGE_RAW topology={x} exact=true" for x in ("LineList","PointList")]
    return out


def guard_runtime(directory, target, profile):
    prefix = f"{target}-{profile}"
    require((directory / f"{prefix}.exit").read_text().strip() == "0", f"{prefix}: exit")
    log = (directory / f"{prefix}.log").read_text()
    names = re.findall(r"^test (r62_[a-z0-9_]+) \.\.\.", log, re.M)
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
        match = re.fullmatch(r"R62_MERGE_RENDER phase=(legacy|desired) state=([0-3]) covered=(\d+) rgba=([0-9a-f]{16}) depth=([0-9a-f]{16}) bounds=true picks=true workers=true exact=true", row)
        require(match is not None, f"{prefix}: render grammar")
        p, state, count, rgba_fnv, depth_fnv = match.groups()
        require(p == phase and state not in by_state, f"{prefix}: repeat/wrong phase")
        rgba = (rawdir / f"{phase}-{state}.rgba").read_bytes()
        depth = (rawdir / f"{phase}-{state}.depth-f32le").read_bytes()
        require(len(rgba) == len(depth) == 129 * 97 * 4, f"{prefix}: exact full buffers")
        z = [x[0] for x in struct.iter_unpack("<f", depth)]
        require(all(math.isfinite(value) and 0 <= value <= 1 for value in z), f"{prefix}: depth range")
        cover = sum(value < 1 for value in z)
        require(cover == int(count) > 200, f"{prefix}: actual coverage")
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
    require(msg.get("code", {}).get("code") == "E0425" and "merge_meshes_compatible" in msg.get("message", ""), f"{prefix}: exact E0425 method")
    require(error["target"]["name"] == "r62_compatible_merge" and "test" in error["target"]["kind"], f"{prefix}: test-only target")
    spans = [span for span in msg["spans"] if span["is_primary"]]
    expected_suffix = f"crates/tria-{lane}/tests/r62_compatible_merge.rs"
    require(error["target"]["src_path"].replace("\\", "/").endswith(expected_suffix), f"{prefix}: exact target source")
    span_file = spans[0]["file_name"].replace("\\", "/") if len(spans) == 1 else ""
    require(len(spans) == 1 and (span_file.endswith(expected_suffix) or span_file == "tests/r62_compatible_merge.rs"), f"{prefix}: exact fixture span")
    require(any("merge_meshes_compatible" in item["text"] for item in spans[0]["text"]), f"{prefix}: exact source method")
    stderr = (directory / f"{prefix}.stderr").read_bytes()
    require(b"could not compile" in stderr, f"{prefix}: cargo terminal summary")
    return {"exit": 101, "errors": ["E0425"], "file": expected_suffix, "stdout_sha256": sha(raw), "stderr_sha256": sha(stderr)}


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
