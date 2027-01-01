#!/usr/bin/env python3
"""Join actual aggregate source and installed R107 data URI witnesses, no replay."""
import argparse
import hashlib
import json
import re
import runpy
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD_SHA = "7653d90f8ae7d5049a0a5dd205ba877e97716d1fa6d82cbe01adba0fa0ad0aee"
CORPUS_SHA = "f08695458233986bacffdac4d2ebb2f0e073f181c304209258b89cea72e99d29"
SOURCE_SHA = "41b5d626a3a6e82f2c01c92ecc9a3024e4dfc7255504b4bebe851f66e5842654"
INSTALLED_SHA = "4cae5a81b3ecf261e690d6a308d9d64b0cd008a1f072a8004592ff6b38d434da"
CORPUS_PATH = "crates/tria/tests/r107-escaped-data-uri.tsv"
OLD_ARTIFACT = 18380112155
OLD_ARCHIVE_SHA = "400ad977c8b346a8b6233365938d8c91ba6eaf4102d5d6189d2a6e34a8bab283"
OLD = "1727252f882ba39f6bbeba29c9f81853f66c333523ea8ece8dbbbcf6d37d5b83"
NEW_ARTIFACT = 18382001044
NEW_ARCHIVE_SHA = "c0e5b71d687b2435b4c481e20402eb23954bd6ca2b5ed0639c25cb031b43854d"
GREEN = "41ac3f1f05795e422d97473b8cd37f3e06dfb2d518fb93c812c1bb4fc337685b"
GREEN_BYTES = 97994
# Exact retained literal rows independently equal across actual OLD and NEW.
RETAINED = "617018ee43755d0caa2991882b5f3124a558eec0c05d8b279d2a0b448507f3b1"
RETAINED_BYTES = 35268
REPLACEMENTS = (
    (b"../src/index.ts", b"@tria-rs/web"),
    (b"../src/gpu.ts", b"@tria-rs/web/gpu"),
    (b"../wasm/tria_wasm_bg.wasm", b"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"),
    (b"../wasm/tria_wasm_gpu_bg.wasm", b"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"),
    (b"../../../crates/tria/tests/r107-escaped-data-uri.tsv", b"./r107-escaped-data-uri.tsv"),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def guard_module(root):
    guard = root / "scripts/verify-r107-escaped-data-uri.py"
    assert sha(guard.read_bytes()) == GUARD_SHA
    module = runpy.run_path(str(guard), run_name="r107_ordinary_asset_guard")
    assert module["REPLACE"] == REPLACEMENTS
    return module


def installed_fixture(source):
    assert sha(source) == SOURCE_SHA
    installed = source
    for before, after in REPLACEMENTS:
        assert installed.count(before) == 1 and after not in installed
        installed = installed.replace(before, after, 1)
    assert sha(installed) == INSTALLED_SHA
    restored = installed
    for before, after in reversed(REPLACEMENTS):
        assert restored.count(after) == 1 and before not in restored
        restored = restored.replace(after, before, 1)
    assert restored == source
    return installed


def corpus(root):
    data = (root / CORPUS_PATH).read_bytes()
    assert sha(data) == CORPUS_SHA
    return data


def raw_rows(guard, cases, literal):
    assert len(literal) == len(set(literal)) == 47
    data = "\n".join(literal).encode()
    assert len(data) == GREEN_BYTES and sha(data) == GREEN
    rows = guard["keyed"]([guard["unique_json"](line) for line in literal])
    expected = {c["case"]: c for c in cases if c["web"] == "1"}
    assert len(expected) == 46 and set(rows) == set(expected) | {"base"}
    assert rows["base"] == {"case": "base", "group": "base", "old": False,
                            "modelFree": True, "owned": True, "rgba": guard["PIXELS"].hex()}
    for name, case in expected.items():
        row = rows[name]
        common = {"case": name, "group": case["group"], "old": False,
                  "wire": case["doc"].encode().hex(), "deps": case["deps"], "owned": True}
        assert all(row[k] == v for k, v in common.items()) and row["old"] is False
        if case["new_error"] == "OK":
            assert set(row) == set(common) | {"ids", "frameSha256", "glbSha256", "glbBytes",
                                               "rgba", "referenceExact", "roundtripExact"}
            assert row["referenceExact"] is row["roundtripExact"] is True
            image = case["image"] == "1"
            assert row["rgba"] == (guard["PIXELS"].hex() if image else "-")
            guard["ids"](row["ids"], image)
            assert type(row["glbBytes"]) is int and row["glbBytes"] > 100
            assert all(re.fullmatch(r"[0-9a-f]{64}", row[k]) for k in ("frameSha256", "glbSha256"))
        else:
            assert set(row) == set(common) | {"error", "before", "after", "next", "atomic", "recovered"}
            assert row["error"] == guard["display"](case["new_error"])
            assert row["atomic"] is row["recovered"] is True and row["before"] == row["after"]
            assert re.fullmatch(r"[0-9a-f]{64}", row["before"])
            guard["ids"](row["next"], True)
    assert Counter(r["group"] for r in rows.values()) == {
        "base": 1, "healthy": 7, "retained": 10, "target-legal": 15, "target-denial": 14}
    controls = [line for line in literal if guard["unique_json"](line)["group"] in
                ("base", "healthy", "retained")]
    control_data = "\n".join(controls).encode()
    assert len(controls) == 18 and len(control_data) == RETAINED_BYTES and sha(control_data) == RETAINED
    return {"literalMarkerRows": literal, "literalMarkerSha256": GREEN, "literalMarkerBytes": GREEN_BYTES,
            "markerRows": 47, "validTargetCases": 15, "typedTargetDenials": 14,
            "literalRetainedRows": 18, "retainedMarkerSha256": RETAINED}


def expected_installed():
    return {"sourceFixtureSha256": SOURCE_SHA, "installedFixtureSha256": INSTALLED_SHA,
            "corpusSha256": CORPUS_SHA, "literalReplacements": 5, "inverseExact": True,
            "priorActualOldArtifact": OLD_ARTIFACT, "priorActualOldArchiveSha256": OLD_ARCHIVE_SHA,
            "priorActualOldMarkerSha256": OLD, "priorActualNewArtifact": NEW_ARTIFACT,
            "priorActualNewArchiveSha256": NEW_ARCHIVE_SHA,
            "status": "PASS", "phase": "green", "webRows": 46, "oldValues": 0,
            "markerSha256": GREEN, "tests": 4, "passed": 4, "failed": 0, "exit": 0,
            "stderrBytes": 0, "stderrSHA256": sha(b""), "actualStderrEmpty": True}


def installed_observation(root, stdout, stderr, exitcode):
    guard = guard_module(root)
    cases = guard["fixtures"](root)
    # The immutable frozen observer consumes the complete actual installed TAP.
    receipt = guard["web"](cases, stdout, stderr, exitcode, "green")
    assert (receipt["status"], receipt["phase"], receipt["webRows"], receipt["markerRows"],
            receipt["oldValues"], receipt["markerSha256"], receipt["tests"], receipt["passed"],
            receipt["requiredRed"]) == ("PASS", "green", 46, 47, 0, GREEN, 4, 4, 0)
    assert exitcode == 0 and not stderr
    return {**expected_installed(), "stdoutBytes": len(stdout.encode()),
            "stdoutSHA256": sha(stdout.encode()), **raw_rows(guard, cases, receipt["rawMarkerRows"])}


def source_observation(stdout, guard, cases):
    # Aggregate source reporter: retain real titles, summaries and marker rows.
    # Do not construct a fictitious standalone source TAP stream.
    lines = stdout.splitlines()
    spec = [line for line in lines if line.startswith("ℹ tests ")]
    tap = [line for line in lines if line.startswith("# tests ")]
    assert len(spec) + len(tap) == 1
    prefix = "ℹ " if spec else "# "
    total_line = (spec or tap)[0]
    assert re.fullmatch(re.escape(prefix) + r"tests [1-9][0-9]*", total_line)
    total = int(total_line.split()[-1])
    assert total >= 4
    for key, count in (("suites", 0), ("pass", total), ("fail", 0),
                       ("cancelled", 0), ("skipped", 0), ("todo", 0)):
        assert [line for line in lines if line.startswith(prefix + key + " ")] == [f"{prefix}{key} {count}"]
    titles = list(guard["WEB_NAMES"])
    assert len(titles) == len(set(titles)) == 4
    own = "|".join(re.escape(t) for t in titles)
    if spec:
        pattern = re.compile(r"✔ (" + own + r") \([0-9]+(?:\.[0-9]+)?ms\)")
    else:
        assert lines.count("TAP version 13") == lines.count(f"1..{total}") == 1
        pattern = re.compile(r"ok [1-9][0-9]* - (" + own + r")")
        assert [line.removeprefix("# Subtest: ") for line in lines
                if line.startswith("# Subtest: ") and line.removeprefix("# Subtest: ") in titles] == titles
    assert [match[1] for line in lines if (match := pattern.fullmatch(line))] == titles
    assert not any("R107_DATA_URI_WEB_REQUIRED" in line for line in lines)
    prefix = "R107_DATA_URI_WEB " if spec else "# R107_DATA_URI_WEB "
    literal = [line.removeprefix(prefix) for line in lines if line.startswith(prefix)]
    assert len(literal) == sum("R107_DATA_URI_WEB " in line for line in lines) == 47
    return {"reporter": "spec" if spec else "tap", "aggregateTests": total,
            "aggregatePasses": total, "tests": 4, "passes": 4,
            "sourceFixtureSha256": SOURCE_SHA, "corpusSha256": CORPUS_SHA,
            **raw_rows(guard, cases, literal)}


def join(source_log, report, fixture, root=ROOT):
    guard = guard_module(root)
    cases = guard["fixtures"](root)
    assert sha(installed_fixture(fixture.read_bytes())) == INSTALLED_SHA
    source_raw, report_raw = source_log.read_bytes(), report.read_bytes()
    source = source_observation(source_raw.decode(), guard, cases)
    installed = guard["unique_json"](report_raw)["escapedDataUriWitness"]
    expected = expected_installed()
    assert all(installed.get(k) == v for k, v in expected.items())
    assert type(installed["stdoutBytes"]) is int and installed["stdoutBytes"] > GREEN_BYTES
    assert re.fullmatch(r"[0-9a-f]{64}", installed["stdoutSHA256"])
    assert installed["literalMarkerRows"] == source["literalMarkerRows"]
    comparison = raw_rows(guard, cases, installed["literalMarkerRows"])
    assert all(installed.get(k) == v for k, v in comparison.items())
    return {"schema": "tria-r107-escaped-data-uri-ordinary-source-installed-v1",
            "sourceLogBytes": len(source_raw), "sourceLogSha256": sha(source_raw),
            "packageReportBytes": len(report_raw), "packageReportSha256": sha(report_raw),
            "source": source, "installed": {k: installed[k] for k in expected | {"stdoutBytes": None, "stdoutSHA256": None}},
            "actualSourceAndInstalledLiteralEqual": True, "oldMarkerSha256": OLD,
            "currentMarkerSha256": GREEN, "retainedMarkerSha256": RETAINED,
            "desiredValidCases": 15, "desiredTypedDenialCases": 14, "runtimeReplays": 0}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-log", type=Path, required=True)
    ap.add_argument("--package-report", type=Path, required=True)
    ap.add_argument("--source-fixture", type=Path, required=True)
    a = ap.parse_args()
    print(json.dumps(join(a.source_log, a.package_report, a.source_fixture), sort_keys=True))
