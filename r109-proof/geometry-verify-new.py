#!/usr/bin/env python3
"""Strict independent R109 retained extraction counters and raw image/scene pairs."""
import argparse
import hashlib
import json
import math
import re
import struct
from pathlib import Path

CASES = {
    "alternating": (1024, 256, 2, 1024),
    "palette-edit": (1024, 256, 2, 1024),
    "adjacent": (64, 256, 1, 1),
    "distinct": (64, 256, 64, 64),
    "morph": (64, 256, 64, 64),
    "small": (64, 7, 64, 64),
    "unknown": (64, 256, 1, 1),
    "unpaired": (64, 0, 64, 64),
    "recovery": (64, 256, 1, 1),
}
TESTS = {
    "r109_interleaved_shared_pose_work_is_bounded",
    "r109_adjacent_and_distinct_pose_controls",
    "r109_morph_small_unknown_unpaired_controls",
    "r109_typed_error_and_recovery_control",
}
TARGET = "r109_interleaved_shared_pose_work_is_bounded"
PIXELS = 128 * 96


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def scene(data, n):
    i = 0
    lists = []
    for _ in range(2):
        require(i + 4 <= len(data), "scene count truncated")
        count, = struct.unpack_from("<I", data, i)
        i += 4
        require(count <= n and i + count * 4 <= len(data), "scene ordinal bounds")
        ids = struct.unpack_from(f"<{count}I", data, i)
        i += count * 4
        require(len(set(ids)) == count and all(x < n for x in ids), "scene ordinal set")
        lists.append(ids)
    require(lists[0] and not set(lists[0]) & set(lists[1]), "visible/offscreen distinct")
    for _ in range(2):
        require(i < len(data) and data[i] in (0, 1), "bounds flag")
        present = data[i]
        i += 1
        if present:
            require(i + 24 <= len(data), "bounds bytes")
            box = struct.unpack_from("<6f", data, i)
            i += 24
            require(all(math.isfinite(x) for x in box) and all(a <= b for a, b in zip(box[:3], box[3:])), "finite ordered bounds")
    require(i == len(data), "scene exact byte consumption")
    return [len(x) for x in lists]


def verify(profile, stdout, stderr, status, raw, phase):
    log = stdout.read_text()
    errors = stderr.read_text()
    expected_exit = "101" if phase == "old" else "0"
    require(status.read_text().strip() == expected_exit, "actual exit")
    require(re.findall(r"^running (\d+) tests?$", log, re.M) == ["4"], "exact selected tests")
    selected = re.findall(r"^test (?:[\w]+::)*([\w]+) \.\.\. ", log, re.M)
    require(len(selected) == 4 and set(selected) == TESTS, "exact named test selection")
    expect = ("FAILED", "3", "1") if phase == "old" else ("ok", "4", "0")
    results = re.findall(r"^test result: (FAILED|ok)\. (\d+) passed; (\d+) failed; 0 ignored; 0 measured; (\d+) filtered out;", log, re.M)
    require(len(results) == 1 and results[0][:3] == expect and int(results[0][3]) > 0, "exact test summary")
    require("could not compile" not in errors and "error[E" not in errors, "unexpected compiler failure")
    if phase == "old":
        require(errors.count("panicked at") == 1 and TARGET in errors and "interleaved broad pose cache work" in errors, "only intended target panic")
        fail_names = re.findall(r"^    (?:[\w]+::)*([\w]+)$", log, re.M)
        require(fail_names.count(TARGET) == 1, "exact failing named test")
    else:
        require("panicked at" not in errors, "unexpected new panic")
    rows = {}
    for line in log.splitlines():
        if "R109_POSE case=" not in line:
            continue
        text = line.split("R109_POSE ", 1)[1]
        m = re.fullmatch(r"case=([\w-]+) calls=(\d+) joints=(\d+) reference_calls=(\d+) reference_joints=(\d+) visible=(\d+) shadow=(\d+) exact=true", text)
        require(m is not None, "malformed observation")
        label = m[1]
        require(label in CASES and label not in rows, "unexpected duplicate observation")
        calls, joints, rc, rj, visible, shadow = map(int, m.groups()[1:])
        n, per, new_calls, old_calls = CASES[label]
        target = old_calls if phase == "old" else new_calls
        require((calls, joints, rc, rj) == (target, target * per, n, n * per), f"{label}: actual local bounds/joint work")
        rows[label] = {"calls": calls, "joints": joints, "referenceCalls": rc, "referenceJoints": rj, "visible": visible, "shadow": shadow}
    require(set(rows) == set(CASES), "missing observation row")
    require(log.count("R109_POSE error=invalid_batch recovery=true") == 1, "typed error/recovery")
    expected = {f"{case}-{role}.{suffix}" for case in CASES for role in ("candidate", "reference") for suffix in ("rgba", "depth", "scene")}
    files = list(raw.iterdir())
    require(raw.is_dir() and not raw.is_symlink() and {p.name for p in files} == expected and len(files) == 54, "raw exact inventory")
    values = {}
    for p in files:
        require(p.is_file() and not p.is_symlink(), "regular raw file")
        values[p.name] = p.read_bytes()
    for case, (n, _, _, _) in CASES.items():
        for suffix in ("rgba", "depth", "scene"):
            a = values[f"{case}-candidate.{suffix}"]
            b = values[f"{case}-reference.{suffix}"]
            require(a == b, f"{case} exact {suffix}")
            if suffix == "scene":
                require(scene(a, n) == [rows[case]["visible"], rows[case]["shadow"]], "raw scene count join")
            else:
                require(len(a) == PIXELS * 4, "exact image bytes")
                if suffix == "depth":
                    depth = struct.unpack(f"<{PIXELS}f", a)
                    require(all(math.isfinite(d) and 0 <= d <= 1 for d in depth) and any(d < 1 for d in depth), "nonempty finite depth image")
                else:
                    require(len(set(zip(a[0::4], a[1::4], a[2::4], a[3::4]))) > 1, "nonblank color image")
    require(values["alternating-candidate.rgba"] != values["palette-edit-candidate.rgba"], "palette edit actually changes image")
    return {"status": "PASS", "profile": profile, "phase": phase, "rows": rows, "raw": {n: digest(b) for n,b in sorted(values.items())}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--phase", required=True, choices=("old", "new"))
    p.add_argument("--profile", required=True, choices=("debug", "release"))
    p.add_argument("--stdout", required=True, type=Path)
    p.add_argument("--stderr", required=True, type=Path)
    p.add_argument("--exit", required=True, type=Path)
    p.add_argument("--raw", required=True, type=Path)
    a = p.parse_args()
    print(json.dumps(verify(a.profile, a.stdout, a.stderr, a.exit, a.raw, a.phase), sort_keys=True))


if __name__ == "__main__":
    main()
