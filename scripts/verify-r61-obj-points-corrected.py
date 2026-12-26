#!/usr/bin/env python3
"""Bind corrected R61 OBJ targets to full native and focused release logs.
Uses the immutable test-first classifier; no simulated values are runtime proof.
"""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

def sha(b):
    return hashlib.sha256(b).hexdigest()

def marker_sha(markers):
    return sha("\n".join(sorted(markers)).encode())

GUARD_SHA = "87637e7d3259065fd4a4eb45f0b43196725bf924abd5cbf0b3a6278b3fc15368"
TARGETS = {
    "asset": ("tria-assets", "r61_obj_points", 8, 32,
              "93ac502b1a0fa6192fa8b2ca1287172baa8266352b8cd834c8bc183dc92e2e8c"),
    "facade": ("tria", "r61_obj_points", 2, 8, None),
}
LEGACY = {
    "asset": ("tria-assets", "r58_obj_lines", 8, 24,
              "aaf40792e84799df1dd9b6b4df7c2ec7b73fc108cc36e2ab4f52c57477eef169"),
    "facade": ("tria", "r58_obj_lines", 2, 7,
               "8b437f7251bdc84f15e00dc759b0de0a9782f851630af4b756190de7a77a7261"),
}
S = r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
RUN = r'(?m)^[ \t]*(?:Running (?:unittests|tests/)[^\n]*|Doc-tests [^\n]*)\n'
MARK = r'R(?:[1-5]\d|60|61|[1-9])[_ /][^\n]+'
OLD_NAME = "r58_prior_unsupported_points_and_empty_geometry_unchanged"
NEW_NAME = "r58_prior_vertex_only_and_freeform_unchanged"
OLD_MARK = "R58 prior point/freeform omission and face-only semantics exact"
NEW_MARK = "R58 prior vertex-only/freeform omission and face-only semantics exact"

def check_exit(path):
    assert path.read_bytes() == b"0\n", (path, "nonzero or missing actual command success")

def block(raw, profile, package, target):
    s = raw.decode("utf-8")
    headers = list(re.finditer(RUN, s))
    wanted = re.compile(
        rf"^[ \t]*Running tests/{re.escape(target)}\.rs "
        rf"\(target/{profile}/build/{re.escape(package)}/[^/\n]+/out/"
        rf"{re.escape(target)}-[^/\n]+\)\n$"
    )
    matches = [
        s[m.start():headers[i + 1].start() if i + 1 < len(headers) else len(s)]
        for i, m in enumerate(headers) if wanted.fullmatch(m.group(0))
    ]
    assert len(matches) == 1, (profile, package, target, len(matches))
    return matches[0]

def summary(s, count):
    assert re.findall(S, s) == [("ok", str(count), "0", "0", "0", "0")]

def corrected(s, lane, classify, expectations):
    _, _, count, markers, fixed = TARGETS[lane]
    summary(s, count)
    report = classify(s, 0, expectations)
    assert report["classification"] == "confirmed_no_gap", report
    assert (report["passed"], report["failed"], report["tests"], report["markers"]) == (
        count, 0, count, markers,
    )
    if fixed is not None:
        assert report["marker_sha_no_lf"] == fixed
    if lane == "facade":
        prior = report["rows"]["r61_prior_native_point_list_cpu_and_ordinary_glb_roundtrip"]["markers"]
        # Exact genuine old prior direct writer size from the guarded baseline;
        # desired OBJ writer size remains dynamic but must agree across profiles.
        assert prior[-1] == "R61 OBJ ordinary GLB bytes=1448 mode=0 indices=5 RGBA_positions_exact=true"
    return report

def legacy(s, lane):
    _, _, count, markers, fixed = LEGACY[lane]
    summary(s, count)
    actual = re.findall(MARK, s)
    assert len(actual) == markers and marker_sha(actual) == fixed
    if lane == "asset":
        names = re.findall(r"(?m)^test (r58_[a-z0-9_]+) \.\.\. ", s)
        assert len(names) == len(set(names)) == count
        assert names.count(NEW_NAME) == 1 and OLD_NAME not in names
        assert actual.count(NEW_MARK) == 1 and OLD_MARK not in actual
    return {"tests": count, "markers": markers, "marker_sha_no_lf": fixed,
            "block_sha256": sha(s.encode())}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--guard", type=Path, required=True)
    p.add_argument("--full-log", type=Path, required=True)
    p.add_argument("--full-exit", type=Path, required=True)
    for lane in TARGETS:
        p.add_argument(f"--{lane}-release-log", type=Path, required=True)
        p.add_argument(f"--{lane}-release-exit", type=Path, required=True)
        p.add_argument(f"--{lane}-legacy-release-log", type=Path)
        p.add_argument(f"--{lane}-legacy-release-exit", type=Path)
    a = p.parse_args()
    assert sha(a.guard.read_bytes()) == GUARD_SHA
    ns = runpy.run_path(str(a.guard), run_name="r61_immutable_obj_guard")
    check_exit(a.full_exit)
    full = a.full_log.read_bytes()
    result = {"full_log_bytes": len(full), "full_log_sha256": sha(full), "guard_sha256": GUARD_SHA}
    for lane, (package, target, *_rest) in TARGETS.items():
        focus_log = getattr(a, f"{lane}_release_log")
        focus_exit = getattr(a, f"{lane}_release_exit")
        check_exit(focus_exit)
        focus_raw = focus_log.read_bytes()
        d = block(full, "debug", package, target)
        r = block(focus_raw, "release", package, target)
        expected = ns["A" if lane == "asset" else "F"]
        debug, release = (corrected(s, lane, ns["classify"], expected) for s in (d, r))
        assert debug["rows"] == release["rows"] and debug["marker_sha_no_lf"] == release["marker_sha_no_lf"]
        lp, lt, *_ = LEGACY[lane]
        prior = legacy(block(full, "debug", lp, lt), lane)
        release_legacy_log = getattr(a, f"{lane}_legacy_release_log")
        release_legacy_exit = getattr(a, f"{lane}_legacy_release_exit")
        assert bool(release_legacy_log) == bool(release_legacy_exit)
        if release_legacy_log:
            check_exit(release_legacy_exit)
            prior["release"] = legacy(block(release_legacy_log.read_bytes(), "release", lp, lt), lane)
        result[lane] = {
            "tests_per_profile": debug["tests"],
            "markers_per_profile": debug["markers"],
            "marker_sha_no_lf": debug["marker_sha_no_lf"],
            "classification": debug["classification"],
            "debug_target_block_sha256": sha(d.encode()),
            "release_target_block_sha256": sha(r.encode()),
            "release_raw_sha256": sha(focus_raw),
            "rows_exact_across_profiles": True,
            "legacy": prior,
        }
    print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
