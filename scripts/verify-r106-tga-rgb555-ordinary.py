#!/usr/bin/env python3
"""Join actual aggregate source and installed R106 RGB555 witnesses without replay."""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD_SHA = "ee32f9211ecc283cb6d5f66bfd3cc722f72bdba84e67efe655add364805a98f1"
CORPUS_SHA = "53abe913bb805cc28ff319dd20e0218b3844055135781846baca2c831d18c037"
SOURCE_SHA = "a79f3af96aa2555ffc65829dbbc2101fd81d01e34dbc455493c5a8eabece18b0"
INSTALLED_SHA = "fbdc62fbe34a352929005776938564528ee305639ce9382c647f638bb4177e48"
# Ordinary formatting removes exactly the terminal empty line from the
# frozen JS, its installed transform and the original Python guard. Verify
# the inverse byte relation to the literal independently executed witnesses.
FROZEN_SOURCE_SHA = "884226ae5ebd304325e5ceabdf8b18daefa2facb06da7de90fde672f0f3c267d"
FROZEN_INSTALLED_SHA = "3a56aa2aa832a6cb7d9b04b801d2fd993ae6ee08782e0e5f11c095ad334dc7c9"
FROZEN_GUARD_SHA = "32399dea835f48e6d91091a4006798e1682b6073e5e576ad0432912a440fbc54"
OLD = "0c59c9f2df5a99d65ff56788afc612607043a045d07e6ee12dcf944142b05d8f"
RETAINED = "6b73dc699a47f00ec2e31e84968a16b2fcd87f6f0b81ad0289bf904c580d2119"
OLD_ARTIFACT = 18373130935
OLD_ARCHIVE_SHA = "3fdddae8356a29ea2f276207f580f437e5c11efe5d68e40d2732199208b49282"
# Independently observed actual isolated NEW source/installed parity.
# Actual V2 source/installed 44 literal rows passed the frozen OLD-to-NEW join.
NEW_ARTIFACT = 18373093503
NEW_ARCHIVE_SHA = "e51a0b7a433b793526f87f1a7f54060111dac1b4f00ccff1cf74bbb0b673c275"
GREEN = "647137fcadb357d5f9c5a14303619db30830847706a0502418b377c7a2d04823"
GREEN_BYTES = 23431
CORPUS_PATH = "crates/tria/tests/r106-tga-rgb555.tsv"
REPLACEMENTS = (
    (b"../src/index.ts", b"@tria-rs/web"),
    (b"../src/gpu.ts", b"@tria-rs/web/gpu"),
    (b"../wasm/tria_wasm_bg.wasm",
     b"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"),
    (b"../wasm/tria_wasm_gpu_bg.wasm",
     b"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"),
    (b"../../../crates/tria/tests/r106-tga-rgb555.tsv", b"./r106-tga-rgb555.tsv"),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def guard_module(root):
    guard = root / "scripts/verify-r106-tga-rgb555.py"
    data = guard.read_bytes()
    assert sha(data) == GUARD_SHA and sha(data + b"\n") == FROZEN_GUARD_SHA
    return runpy.run_path(str(guard), run_name="r106_ordinary_asset_guard")


def installed_fixture(source):
    assert sha(source) == SOURCE_SHA and sha(source + b"\n") == FROZEN_SOURCE_SHA
    installed = source
    for before, after in REPLACEMENTS:
        assert installed.count(before) == 1 and installed.count(after) == 0
        installed = installed.replace(before, after, 1)
    assert sha(installed) == INSTALLED_SHA and sha(installed + b"\n") == FROZEN_INSTALLED_SHA
    restored = installed
    for before, after in reversed(REPLACEMENTS):
        assert restored.count(after) == 1 and restored.count(before) == 0
        restored = restored.replace(after, before, 1)
    assert restored == source
    return installed


def corpus(root):
    data = (root / CORPUS_PATH).read_bytes()
    assert sha(data) == CORPUS_SHA
    return data


def raw_rows(guard, cases, literal):
    assert len(literal) == 44 and len(set(literal)) == 44
    data = "\n".join(literal).encode()
    assert sha(data) == GREEN and len(data) == GREEN_BYTES
    rows = guard["keyed"]([guard["unique_json"](line) for line in literal])
    expected = {c["case"]:c for c in cases if c["web"] == "1"}
    assert len(expected) == 43 and set(rows) == set(expected) | {"base"}
    assert rows["base"] == {"case":"base", "group":"base", "old":False,
                            "modelFree":True, "owned":True, "rgba":expected["healthy-rgb24"]["rgba"]}
    valid = denial = retained = 0
    for name, case in expected.items():
        row = rows[name]
        assert row["case"] == name and row["wire"] == case["wire"]
        assert row["group"] == case["group"] and row["old"] is False and row["owned"] is True
        if case["group"] in ("target-legal", "legacy"):
            assert row["rgba"] == case["rgba"] and row["referenceExact"] is True
            if case["group"] == "target-legal":
                valid += 1
            else:
                retained += 1
        else:
            assert row["error"] == guard["err"](case["newDetected"])
            assert row["atomic"] is row["recovered"] is True and row["before"] == row["after"]
            if case["group"] == "target-denial":
                denial += 1
            else:
                retained += 1
    controls = [line for line in literal if guard["unique_json"](line)["group"] in
                ("base","legacy","retained-denial")]
    assert (valid, denial, retained, len(controls)) == (15, 13, 15, 16)
    assert len("\n".join(controls).encode()) == 7681
    assert sha("\n".join(controls).encode()) == RETAINED
    return {"literalMarkerRows": literal, "literalMarkerSha256": GREEN,
            "literalMarkerBytes": GREEN_BYTES, "markerRows": 44,
            "validTargetCases": valid, "typedTargetDenials": denial,
            "literalRetainedRows": len(controls), "retainedMarkerSha256": RETAINED}


def installed_observation(root, stdout, stderr, exitcode):
    guard = guard_module(root)
    cases = guard["fixtures"](root)
    # Run the frozen observer on actual complete installed TAP, never on
    # constructed reporter records. Record exit and exact raw metadata.
    receipt = guard["web"](cases, stdout, stderr, exitcode, False)
    assert receipt["status"] == "PASS" and receipt["phase"] == "green"
    assert receipt["webRows"] == 44 and receipt["oldValues"] == 0 and receipt["markerSha256"] == GREEN
    stdout_raw = stdout.encode("utf-8")
    stderr_raw = stderr.encode("utf-8")
    assert exitcode == 0 and not stderr_raw
    return {"sourceFixtureSha256": SOURCE_SHA, "installedFixtureSha256": INSTALLED_SHA,
            "corpusSha256": CORPUS_SHA, "literalReplacements": 5, "inverseExact": True,
            "priorActualOldArtifact": OLD_ARTIFACT, "priorActualOldArchiveSha256": OLD_ARCHIVE_SHA,
            "priorActualOldMarkerSha256": OLD, "priorActualNewArtifact": NEW_ARTIFACT,
            "priorActualNewArchiveSha256": NEW_ARCHIVE_SHA,
            "status": receipt["status"], "phase": receipt["phase"], "webRows": receipt["webRows"],
            "oldValues": receipt["oldValues"], "markerSha256": receipt["markerSha256"],
            "tests": 4, "passed": 4, "failed": 0, "exit": exitcode,
            "stdoutBytes": len(stdout_raw), "stdoutSHA256": sha(stdout_raw),
            "stderrBytes": len(stderr_raw), "stderrSHA256": sha(stderr_raw),
            "actualStderrEmpty": True, **raw_rows(guard, cases, receipt["rawMarkerRows"])}


def source_observation(stdout, guard, cases):
    # Check actual aggregate reporter summaries and exactly the four source
    # subtests. Use original marker lines, not synthesized standalone TAP.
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
        assert [line for line in lines if line.startswith(prefix + key + " ")] == [f"{prefix}{key} {count}"], key
    titles = list(guard["NAMES_WEB"])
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
    assert not any("R106_TGA_RGB555_WEB_REQUIRED" in line for line in lines)
    marker = "R106_TGA_WEB " if spec else "# R106_TGA_WEB "
    literal = [line.removeprefix(marker) for line in lines if line.startswith(marker)]
    assert len(literal) == sum("R106_TGA_WEB " in line for line in lines) == 44
    return {"reporter": "spec" if spec else "tap", "aggregateTests": total,
            "aggregatePasses": total, "tests": 4, "passes": 4,
            "sourceFixtureSha256": SOURCE_SHA, "corpusSha256": CORPUS_SHA,
            **raw_rows(guard, cases, literal)}


def join(source_log, report, fixture, root=ROOT):
    guard = guard_module(root)
    cases = guard["fixtures"](root)
    assert sha(fixture.read_bytes()) == SOURCE_SHA
    assert sha(installed_fixture(fixture.read_bytes())) == INSTALLED_SHA
    source_raw = source_log.read_bytes()
    report_raw = report.read_bytes()
    source = source_observation(source_raw.decode("utf-8"), guard, cases)
    installed = guard["unique_json"](report_raw)["tgaRgb555Witness"]
    expected = {"sourceFixtureSha256": SOURCE_SHA, "installedFixtureSha256": INSTALLED_SHA,
                "corpusSha256": CORPUS_SHA, "literalReplacements": 5, "inverseExact": True,
                "priorActualOldArtifact": OLD_ARTIFACT, "priorActualOldArchiveSha256": OLD_ARCHIVE_SHA,
                "priorActualOldMarkerSha256": OLD, "priorActualNewArtifact": NEW_ARTIFACT,
                "priorActualNewArchiveSha256": NEW_ARCHIVE_SHA,
                "status": "PASS", "phase": "green", "webRows": 44, "oldValues": 0,
                "markerSha256": GREEN, "tests": 4, "passed": 4, "failed": 0, "exit": 0,
                "stderrBytes": 0, "stderrSHA256": sha(b""), "actualStderrEmpty": True}
    assert all(installed.get(key) == value for key, value in expected.items())
    assert type(installed["stdoutBytes"]) is int and installed["stdoutBytes"] > GREEN_BYTES
    assert re.fullmatch(r"[0-9a-f]{64}", installed["stdoutSHA256"])
    assert installed["literalMarkerRows"] == source["literalMarkerRows"]
    comparison = raw_rows(guard, cases, installed["literalMarkerRows"])
    assert all(installed.get(k) == v for k, v in comparison.items())
    return {"schema": "tria-r106-tga-rgb555-ordinary-source-installed-v1",
            "sourceLogBytes": len(source_raw), "sourceLogSha256": sha(source_raw),
            "packageReportBytes": len(report_raw), "packageReportSha256": sha(report_raw),
            "source": source, "installed": {k: installed[k] for k in expected | {"stdoutBytes":None,"stdoutSHA256":None}},
            "actualSourceAndInstalledLiteralEqual": True,
            "oldMarkerSha256": OLD, "currentMarkerSha256": GREEN,
            "retainedMarkerSha256": RETAINED, "desiredValidCases":15,
            "desiredTypedDenialCases":13, "runtimeReplays": 0}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-log", type=Path, required=True)
    ap.add_argument("--package-report", type=Path, required=True)
    ap.add_argument("--source-fixture", type=Path, required=True)
    a = ap.parse_args()
    print(json.dumps(join(a.source_log, a.package_report, a.source_fixture), sort_keys=True))
