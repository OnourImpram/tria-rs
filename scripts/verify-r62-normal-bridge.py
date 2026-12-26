#!/usr/bin/env python3
"""Classify exact R62 baseline/corrected diagnostics. Raw logs are not rewritten.
This is a guard of the additive native/Web API, not a runtime substitute.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ENTRIES = ("CPU", "GPU-capable CPU")
CASES = ("control", "shared", "denials", "cache-policy")
TITLES = (
    "independent authored normals and existing edit controls",
    "recompute changes shared handles only with exact full normal streams",
    "malformed owner and dependent topology rejections are atomic",
    "primitive cache and existing explicit versus computed update policy",
)
ABSENT_MSG = "R62_NORMALS_REQUIRED: missing additive stored-base normal reconstruction"
HEX = re.compile(r"[a-f0-9]{64}")
MARKER = "# R62_RECOMPUTE_NORMALS "
STATUS = {"red": "confirmed_guarded_red", "green": "no_gap_observed"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def capture_row(row):
    require(set(row) == {"sha256", "probes"}, "capture schema")
    require(type(row["sha256"]) is str and HEX.fullmatch(row["sha256"]), "raw RGBA digest")
    probes = row["probes"]
    require(type(probes) is list and len(probes) == 3, "all 3 analytic picks")
    require(
        all(
            type(p) is list and len(p) == 4 and p[3] == 255
            and all(type(x) is int and 0 <= x <= 255 for x in p)
            for p in probes
        ),
        "complete opaque probe bytes",
    )
    return row


def contrast(before, after):
    require(before["sha256"] != after["sha256"], "explicit reference has no image change")
    require(
        all(after["probes"][i][0] > before["probes"][i][0] + 20 for i in (0, 1))
        and before["probes"][2] == after["probes"][2],
        "front-lit normal separation and unchanged independent peer",
    )


def classify_node(raw, rc, mode):
    text = raw.decode("utf8")
    lines = text.splitlines()
    require(lines[0] == "TAP version 13" and lines.count("1..8") == 1, "not exact TAP8")
    require(rc == (1 if mode == "red" else 0), "unexpected Node exit")
    passes = 2 if mode == "red" else 8
    for key, value in {
        "tests": 8, "suites": 0, "pass": passes, "fail": 8 - passes,
        "cancelled": 0, "skipped": 0, "todo": 0,
    }.items():
        require(re.findall(r"^# " + key + r" (\d+)$", text, re.M) == [str(value)], "TAP " + key)
    expected = [
        ("ok" if mode == "green" or case == "control" else "not ok", str(i * 4 + k + 1),
         entry + ": R62 " + title)
        for i, entry in enumerate(ENTRIES)
        for k, (case, title) in enumerate(zip(CASES, TITLES))
    ]
    require(
        re.findall(r"^(ok|not ok) (\d+) - (.+)$", text, re.M) == expected,
        "wrong exact test IDs/outcomes",
    )
    failures = re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)", text, re.M | re.S)
    require(len(failures) == (6 if mode == "red" else 0), "missing exact failure blocks")
    for body in failures:
        required = (
            "  failureType: 'testCodeFailure'", "  error: |-",
            "    " + ABSENT_MSG, "  code: 'ERR_ASSERTION'",
            "  name: 'AssertionError'", "  expected: 'function'",
            "  actual: 'undefined'", "  operator: 'strictEqual'",
        )
        require(all(body.splitlines().count(v) == 1 for v in required),
                "not the exact deliberate absence assertion")
        require(body.splitlines().count("    + 'undefined'") == 1
                and body.splitlines().count("    - 'function'") == 1,
                "unexpected strictEqual diagnostic")
    rows = [json.loads(line.removeprefix(MARKER)) for line in lines if line.startswith(MARKER)]
    require(len(rows) == 8, "expected one raw witness per test")
    controls = []
    for i, entry in enumerate(ENTRIES):
        control, *targets = rows[4 * i:4 * i + 4]
        require(
            set(control) == {"entry", "case", "before", "explicit", "analyticPicks",
                             "fullGlbStreams", "independentReferenceExact"},
            "control schema",
        )
        require(
            control["entry"] == entry and control["case"] == "control"
            and control["analyticPicks"] == 3 and control["fullGlbStreams"] is True
            and control["independentReferenceExact"] is True,
            "independent old positive control",
        )
        before = capture_row(control["before"])
        after = capture_row(control["explicit"])
        contrast(before, after)
        controls.append((before, after))
        for case, row in zip(CASES[1:], targets):
            require(row.get("entry") == entry and row.get("before") == before, "preflight controls differ")
            if mode == "red":
                require(row == {"entry": entry, "case": case + "-absent", "publicType": "undefined",
                                "rawType": "undefined", "before": before, "unchanged": True},
                        "unconfirmed old additive absence")
                continue
            require(row.get("case") == case, "wrong corrected witness")
            if case == "shared":
                require(
                    row == {"entry": entry, "case": case, "before": before, "after": after, "rawCalls": 1,
                            "sharedIdsRetained": True, "peerExact": True, "allGlbStreams": True,
                            "unusedNormalRetained": True, "idempotent": True, "independentReferenceExact": True},
                    "shared stored-base reference or identity differs",
                )
            elif case == "denials":
                require(
                    row == {"entry": entry, "case": case, "before": before, "malformedDenied": 10,
                            "rawRejections": 4, "stalePointerCalls": 0, "atomicSceneResourcesAndImage": True,
                            "noIdConsumption": True, "unrelatedOwnerHealthy": True,
                            "rejectedPrimitiveStillCached": True},
                    "denial/owner/atomicity witness differs",
                )
            else:
                require(
                    row == {"entry": entry, "case": case, "before": before, "after": after,
                            "successfulCacheRetired": True, "rejectedCacheRetained": True,
                            "oldAndNewPlaneExact": True, "authoredNormalPolicyRetained": True, "peerExact": True},
                    "primitive cache or prior normal update policy",
                )
    require(controls[0] == controls[1], "actual dual CPU entry references differ")
    return {"classification": STATUS[mode], "rc": rc, "tests": 8, "positive": passes,
            "guardedRed": 8 - passes, "witnesses": rows, "rawSha256": sha(raw), "rawBytes": len(raw)}


def classify_types(raw, rc, mode):
    text = raw.decode("utf8")
    if mode == "green":
        require(rc == 0 and not text.strip(), "strict installed declarations did not pass")
        diagnostics = []
    else:
        require(rc in (1, 2), "not an ordinary TypeScript diagnostic exit")
        rows = text.splitlines()
        pattern = re.compile(
            r"(?:.*[/\\])?r62-recompute-smooth-normals\.types\.ts"
            r"\((5|6),(\d+)\): error TS2339: Property 'recomputeSmoothNormals' "
            r"does not exist on type 'Geometries'\."
        )
        matches = [pattern.fullmatch(line) for line in rows]
        require(len(matches) == 2 and all(matches), "exactly two positive missing-method diagnostics required")
        require([m.group(1) for m in matches] == ["5", "6"], "both public entries required")
        diagnostics = [{"line": int(m.group(1)), "column": int(m.group(2)), "code": "TS2339"} for m in matches]
    return {"classification": STATUS[mode], "rc": rc, "diagnostics": diagnostics,
            "rawSha256": sha(raw), "rawBytes": len(raw)}


def classify_native(raw, rc, mode):
    """Cargo --lib --no-run --message-format=json stdout, not concatenated stderr."""
    rows = [json.loads(line) for line in raw.decode("utf8").splitlines()]
    require(rows and rows[-1].get("reason") == "build-finished", "missing exact build conclusion")
    reported = [r["message"] for r in rows if r.get("reason") == "compiler-message"]
    # rustc may emit a final abort summary without a code/span in addition to
    # the substantive root error. No other compiler errors are allowed.
    errors = [m for m in reported if m.get("level") == "error"]
    substantive = [m for m in errors if m.get("code") is not None or m.get("spans")]
    summaries = [m for m in errors if m not in substantive]
    if mode == "green":
        require(rc == 0 and rows[-1].get("success") is True and not errors, "native compile not green")
        diagnostics = []
    else:
        require(rc == 101 and rows[-1].get("success") is False, "not standard Cargo compile-red")
        require(len(substantive) == 1, "unrelated native diagnostics")
        require(len(summaries) <= 1 and all(re.fullmatch(r"aborting due to 1 previous error", m["message"])
                                            for m in summaries), "unexpected native error summary")
        error = substantive[0]
        require(error.get("code", {}).get("code") == "E0599", "wrong Rust diagnostic")
        require("no method named `recompute_geometry_smooth_normals`" in error["message"],
                "wrong missing raw method")
        span = [v for v in error["spans"] if v["is_primary"]]
        require(len(span) == 1 and span[0]["file_name"].endswith("src/geometry/r62_normals_tests.rs")
                and span[0]["line_start"] == span[0]["line_end"] == 53,
                "wrong exact compile-red source span")
        diagnostics = [{"code": "E0599", "span": span[0], "message": error["message"]}]
    return {"classification": STATUS[mode], "rc": rc, "diagnostics": diagnostics,
            "rawSha256": sha(raw), "rawBytes": len(raw)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("lane", choices=("node", "types", "native"))
    parser.add_argument("mode", choices=tuple(STATUS))
    parser.add_argument("raw", type=Path)
    parser.add_argument("exit_code", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    try:
        rc_text = args.exit_code.read_text().strip()
        require(re.fullmatch(r"\d+", rc_text), "missing process exit")
        result = globals()["classify_" + args.lane](args.raw.read_bytes(), int(rc_text), args.mode)
    except (ValueError, AssertionError, UnicodeError, KeyError, IndexError, TypeError) as error:
        result = {"classification": "inconclusive", "error": str(error)}
        args.receipt.write_text(json.dumps(result, indent=2) + "\n")
        return 2
    result["lane"] = args.lane
    result["mode"] = args.mode
    args.receipt.write_text(json.dumps(result, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
