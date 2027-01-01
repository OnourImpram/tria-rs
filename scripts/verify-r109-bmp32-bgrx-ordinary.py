#!/usr/bin/env python3
"""Join actual ordinary BMP32 source/installed witnesses; preserve the exact historical R87 source."""
import argparse
import hashlib
import json
import re
import runpy
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD_SHA = "9310ceeb12934d19d716d14d19b167c5e4945b9bbcfc4a9b86df4e321160a28e"
CORPUS_SHA = "e033bceda63f7a7411d476398c90603b1f4214c529a9fd17629e3c9b624652ef"
SOURCE_SHA = "a2840e8423cacbeb6bda60b11f200d69586865f94a8ade83254f738a009aa0da"
INSTALLED_SHA = "c221cdc724099ae43ddbc31724cf894deba360abc3b80d9e7efa42e715cf3049"
CORPUS_PATH = "crates/tria/tests/r109-bmp32-bgrx.tsv"
SOURCE_PATH = "packages/tria-web/test/r109-bmp32-bgrx.test.mjs"
R87_HISTORICAL = "091ffefd6f688f318d56224f26119048ded09ad0c19ec54466ee9c31caad389d"
R87_BRIDGE = "f747be65df5b57543314b8a7afaa383b34a20d559fea36b9e0a63469106e6db5"
R87_GUARD = "d7ec251f8bd2835f0cc8f9c2d8c9fb586d68d024c6d327fc99c59cdc7bd7ab9e"
R87_PATH = "crates/tria/tests/r87_bmp24.rs"
R87_SNAPSHOT = "docs/evidence/r109-bmp32/r87-bmp24-original.rs.txt"
OLD_ARTIFACT = 18394775674
OLD_ARCHIVE = "04316abe2b3e4ad939a430caacce0b0c892f89a5768668b8f72ebb19ff2f02c2"
OLD = "0dd757aeab4dc0f00e5c9b2c579615ddde9c435ed77f05706333fe86daa53174"
OLD_OFFICIAL = "2082ec2f2e9bc49f6615b1f55864cf101eaed481d069336a8cef4a200556b5cb"
# Only the actual BMP scope of combined V1 passed. V1 overall failed in other
# lanes; no fresh BMP execution is claimed for its subsequent recovery hosts.
NEW_ARTIFACT = 18398485052
NEW_ARCHIVE = "861fd85c96a62ee523caf71787d13dd094e5e550a3f4bd4320244d10d1bf18fa"
GREEN = "2f75171e7533c8277ba9dfb0b2c3904943af3c5a92089b5e61e3261d0202d77e"
GREEN_BYTES = 30116
RETAINED = "5b83ae89f400775145dc2dcce21248164bc03fc32061dd1bd465d0b5937d1329"
RETAINED_BYTES = 17792
REPLACEMENTS = (
    (b'"../src/index.ts"', b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
    (b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)',
     b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',
     b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
    (b'new URL("../../../crates/tria/tests/r109-bmp32-bgrx.tsv",import.meta.url)',
     b'new URL("./r109-bmp32-bgrx.tsv",import.meta.url)'),
)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def corpus(root):
    data = (root / CORPUS_PATH).read_bytes()
    assert sha(data) == CORPUS_SHA
    return data


def guard_module(root):
    p = root / "scripts/verify-r109-bmp32-bgrx.py"
    assert sha(p.read_bytes()) == GUARD_SHA
    assert sha((root / "scripts/verify-r87-bmp24.py").read_bytes()) == R87_GUARD
    return runpy.run_path(str(p), run_name="r109_ordinary_bmp_guard")


def fixtures(root, guard):
    # Scope the old fixture checker to the immutable historical source that it
    # pins, not the changed current compatibility fixture. Do not modify the
    # checkout or weaken the frozen checks.
    historic = (root / R87_SNAPSHOT).read_bytes()
    current = (root / R87_PATH).read_bytes()
    assert sha(historic) == R87_HISTORICAL and sha(current) == R87_BRIDGE
    assert historic != current
    with tempfile.TemporaryDirectory(prefix="r109-bmp-historical-fixtures-") as folder:
        pinned = Path(folder)
        for name, data in ((CORPUS_PATH, corpus(root)), (R87_PATH, historic)):
            path = pinned / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return guard["fixtures"](pinned)


def installed_fixture(source):
    assert sha(source) == SOURCE_SHA
    installed = source
    for before, after in REPLACEMENTS:
        assert installed.count(before) == 1 and after not in installed
        installed = installed.replace(before, after, 1)
    assert sha(installed) == INSTALLED_SHA
    inverse = installed
    for before, after in reversed(REPLACEMENTS):
        assert inverse.count(after) == 1 and before not in inverse
        inverse = inverse.replace(after, before, 1)
    assert inverse == source
    return installed


def raw_rows(guard, cases, literal):
    assert len(literal) == len(set(literal)) == 55
    data = "\n".join(literal).encode()
    assert len(data) == GREEN_BYTES and sha(data) == GREEN
    rows = guard["keyed"]([guard["unique_json"](line) for line in literal])
    expected = {c["case"]: c for c in cases if c["web"] == "1"}
    assert len(expected) == 54 and set(rows) == set(expected) | {"base"}
    assert rows["base"] == {"case": "base", "group": "base", "old": False,
                            "modelFree": True, "owned": True,
                            "rgba": expected["healthy-24-w3-bottom"]["rgba"]}
    for name, case in expected.items():
        row = rows[name]
        common = {"case": name, "group": case["group"], "old": False,
                  "wire": case["wire"], "owned": True}
        assert all(row[k] == v for k, v in common.items())
        assert row["old"] is False and row["owned"] is True
        if case["group"] in ("legacy", "target-legal"):
            assert set(row) == set(common) | {"ids", "frameSha256", "glbSha256",
                                               "glbBytes", "rgba", "referenceExact", "roundtripExact"}
            assert row["rgba"] == case["rgba"]
            assert row["referenceExact"] is row["roundtripExact"] is True
            assert type(row["glbBytes"]) is int and row["glbBytes"] > 100
            assert all(re.fullmatch(r"[0-9a-f]{64}", row[k]) for k in ("frameSha256", "glbSha256"))
            ids = row["ids"]
        else:
            assert set(row) == set(common) | {"error", "before", "after", "next", "atomic", "recovered"}
            assert row["error"] == guard["err"](case["newError"])
            assert row["atomic"] is row["recovered"] is True and row["before"] == row["after"]
            assert re.fullmatch(r"[0-9a-f]{64}", row["before"])
            ids = row["next"]
        assert set(ids) == {"root", "node", "geometry", "material", "texture"}
        assert all(type(v) is int and v >= 0 for v in ids.values())
    assert Counter(row["group"] for row in rows.values()) == {
        "base": 1, "legacy": 10, "retained-denial": 22, "target-legal": 11, "target-denial": 11}
    retained = [line for line in literal
                if guard["unique_json"](line)["group"] in ("base", "legacy", "retained-denial")]
    control_data = "\n".join(retained).encode()
    assert len(retained) == 33 and len(control_data) == RETAINED_BYTES and sha(control_data) == RETAINED
    return {"literalMarkerRows": literal, "literalMarkerSha256": GREEN,
            "literalMarkerBytes": GREEN_BYTES, "markerRows": 55,
            "legalTargetCases": 11, "typedTargetDenials": 11,
            "literalRetainedRows": 33, "retainedMarkerSha256": RETAINED,
            "retainedMarkerBytes": RETAINED_BYTES}


def expected_installed():
    return {"sourceFixtureSha256": SOURCE_SHA, "installedFixtureSha256": INSTALLED_SHA,
            "corpusSha256": CORPUS_SHA, "literalReplacements": 5, "inverseExact": True,
            "historicalR87SourceSha256": R87_HISTORICAL, "currentR87BridgeSha256": R87_BRIDGE,
            "historicalR87GuardSha256": R87_GUARD,
            "priorActualOldArtifact": OLD_ARTIFACT, "priorActualOldArchiveSha256": OLD_ARCHIVE,
            "priorActualOldMarkerSha256": OLD, "priorActualOldMixedOverallFailed": True,
            "priorActualOfficialMarkerSha256": OLD_OFFICIAL,
            "priorActualNewArtifact": NEW_ARTIFACT, "priorActualNewArchiveSha256": NEW_ARCHIVE,
            "priorActualNewMixedOverallFailed": True, "priorActualNewScope": "BMP only",
            "status": "PASS", "phase": "green", "webRows": 55, "oldValues": 0,
            "markerSha256": GREEN, "tests": 4, "passed": 4, "failed": 0,
            "exit": 0, "stderrBytes": 0, "stderrSHA256": sha(b""), "actualStderrEmpty": True}


def installed_observation(root, stdout, stderr, exitcode):
    guard = guard_module(root)
    cases = fixtures(root, guard)
    assert sha(installed_fixture((root / SOURCE_PATH).read_bytes())) == INSTALLED_SHA
    # Consume the exact original installed fixture TAP, not constructed TAP.
    receipt = guard["web"](cases, stdout, stderr, exitcode, False)
    assert (receipt["status"], receipt["phase"], receipt["webRows"],
            receipt["oldValues"], receipt["markerSha256"]) == ("PASS", "green", 55, 0, GREEN)
    assert exitcode == 0 and not stderr
    return {**expected_installed(), "stdoutBytes": len(stdout.encode()),
            "stdoutSHA256": sha(stdout.encode()),
            **raw_rows(guard, cases, receipt["rawMarkerRows"])}


def source_observation(stdout, guard, cases):
    # Aggregate source runner uses its real reporter and summary. Do not
    # manufacture a replacement standalone TAP transcript from selected rows.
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
    titles = list(guard["WEB"])
    assert len(titles) == len(set(titles)) == 4
    own = "|".join(re.escape(title) for title in titles)
    if spec:
        pattern = re.compile(r"✔ (" + own + r") \([0-9]+(?:\.[0-9]+)?ms\)")
    else:
        assert lines.count("TAP version 13") == 1
        # The aggregate TAP plan counts top-level tests; the final tests
        # summary also counts nested tests. Validate these independently.
        plan = [m for line in lines if (m := re.fullmatch(r"1\.\.([1-9][0-9]*)", line))]
        assert len(plan) == 1 and 4 <= int(plan[0][1]) <= total
        top = [int(m[1]) for line in lines
               if (m := re.fullmatch(r"ok ([1-9][0-9]*) - .+", line))]
        assert top == list(range(1, int(plan[0][1]) + 1))
        assert not any(re.match(r"not ok [1-9][0-9]* - ", line) for line in lines)
        pattern = re.compile(r"ok [1-9][0-9]* - (" + own + r")")
        assert [line.removeprefix("# Subtest: ") for line in lines
                if line.startswith("# Subtest: ") and line.removeprefix("# Subtest: ") in titles] == titles
    assert [match[1] for line in lines if (match := pattern.fullmatch(line))] == titles
    assert not any("R109_BMP32_BGRX_WEB_REQUIRED" in line for line in lines)
    marker = "R109_BMP_WEB " if spec else "# R109_BMP_WEB "
    literal = [line.removeprefix(marker) for line in lines if line.startswith(marker)]
    assert len(literal) == sum("R109_BMP_WEB " in line for line in lines) == 55
    return {"reporter": "spec" if spec else "tap", "aggregateTests": total,
            "aggregatePasses": total, "tests": 4, "passes": 4,
            "sourceFixtureSha256": SOURCE_SHA, "corpusSha256": CORPUS_SHA,
            **raw_rows(guard, cases, literal)}


def join(source_log, report, fixture, root=ROOT):
    guard = guard_module(root)
    cases = fixtures(root, guard)
    assert fixture.read_bytes() == (root / SOURCE_PATH).read_bytes()
    assert sha(installed_fixture(fixture.read_bytes())) == INSTALLED_SHA
    source_raw, report_raw = source_log.read_bytes(), report.read_bytes()
    source = source_observation(source_raw.decode(), guard, cases)
    installed = guard["unique_json"](report_raw)["bmp32BgrxWitness"]
    expected = expected_installed()
    assert all(installed.get(k) == v for k, v in expected.items())
    assert type(installed["stdoutBytes"]) is int and installed["stdoutBytes"] > GREEN_BYTES
    assert re.fullmatch(r"[0-9a-f]{64}", installed["stdoutSHA256"])
    assert installed["literalMarkerRows"] == source["literalMarkerRows"]
    comparison = raw_rows(guard, cases, installed["literalMarkerRows"])
    assert all(installed.get(k) == v for k, v in comparison.items())
    assert set(installed) == set(expected) | set(comparison) | {"stdoutBytes", "stdoutSHA256"}
    return {"schema": "tria-r109-bmp32-bgrx-ordinary-source-installed-v1",
            "sourceLogBytes": len(source_raw), "sourceLogSha256": sha(source_raw),
            "packageReportBytes": len(report_raw), "packageReportSha256": sha(report_raw),
            "source": source,
            "installed": {k: installed[k] for k in expected | {"stdoutBytes": None, "stdoutSHA256": None}},
            "actualSourceAndInstalledLiteralEqual": True, "oldMarkerSha256": OLD,
            "currentMarkerSha256": GREEN, "retainedMarkerSha256": RETAINED,
            "desiredValidCases": 11, "desiredTypedDenialCases": 11, "runtimeReplays": 0}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-log", type=Path, required=True)
    ap.add_argument("--package-report", type=Path, required=True)
    ap.add_argument("--source-fixture", type=Path, required=True)
    a = ap.parse_args()
    print(json.dumps(join(a.source_log, a.package_report, a.source_fixture), sort_keys=True))
