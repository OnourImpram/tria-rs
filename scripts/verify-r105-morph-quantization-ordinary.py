#!/usr/bin/env python3
"""Join actual aggregate source and installed R105 quantized morph witnesses without replay."""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD_SHA = "8337dcc30bfbdef47a21ed064c2d700f7e5bc1f533e5da813ce389795b6dd2cc"
CORPUS_SHA = "70918259bbf91686b6fae9076459009d84fa40d9d9e07e11d2c53793c9bf0f98"
SOURCE_SHA = "5cb87e1576538fb5049e458449b395d9be67cd01356491964d20de8e97833441"
INSTALLED_SHA = "d333ae29b2ad9b1232838e98e306610ca033793998049e58398ee38ed9b918f4"
# The OLD-derived expected pin exactly matches the independently verified
# actual isolated NEW source and installed artifact 18361534643, outer SHA256
# 1c656ffe0663ccac0ecd04bda8c68624d6130c39263cf5702fe8f7c43202214b.
GREEN = "6b3297d123aa96560a53316edb389745d39a7acf03b57786aeea39042e8d92c6"
RETAINED = "74f41ee5f9179a0c357efef4917624b1606bdeeb143025c55d3521c712b01f8b"
OLD = "1bc4fd3c19f8a86f25e7382682c2f79440896fc9f63c04fce654de7d7c60fa66"
OLD_ARTIFACT = 18362205429
OLD_ARCHIVE_SHA = "10b67c519c7ceff68fea2a611ec703a121226805ac08895d9401347e53d456e3"
CORPUS_PATH = "crates/tria-assets/fixtures/r105-morph-quantization.json"
REPLACEMENTS = (
    (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',
     b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
    (b'"../../../crates/tria-assets/fixtures/r105-morph-quantization.json"',
     b'"./r105-morph-quantization.json"'),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def guard_module(root):
    guard = root / "scripts/verify-r105-morph-quantization.py"
    assert sha(guard.read_bytes()) == GUARD_SHA
    return runpy.run_path(str(guard), run_name="r105_ordinary_asset_guard")


def installed_fixture(source):
    assert sha(source) == SOURCE_SHA
    installed = source
    for before, after in REPLACEMENTS:
        assert installed.count(before) == 1 and installed.count(after) == 0
        installed = installed.replace(before, after, 1)
    assert sha(installed) == INSTALLED_SHA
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
    expected = [c for status in guard["STATUS_WEB"] for c in cases
                if c["status"] == status and "caps" not in c]
    assert len(literal) == len(expected) == 90
    # This covers the exact healthy GLB and denial output, not only a count.
    raw = "\n".join(literal).encode()
    assert len(raw) == 33495 and sha(raw) == GREEN
    retained = []
    changed = 0
    for line, case in zip(literal, expected):
        row = guard["load_json"](line)
        expect = {"case": case["case"], "semantic": case["semantic"],
                  "status": case["status"], "wireSha256": sha(bytes.fromhex(case["bin"])),
                  "wireBytes": len(bytes.fromhex(case["bin"]))}
        result = row["result"]
        if case["status"] == "legal":
            assert isinstance(result["bytes"], int) and 1024 < result["bytes"] < 4096
            assert re.fullmatch(r"[0-9a-f]{64}", result["sha256"])
            expect["result"] = {"accepted": True, "baseBits": case["baseBits"],
                                "deltaBits": case["deltaBits"], "bytes": result["bytes"],
                                "sha256": result["sha256"], "floatReferenceExact": True}
        else:
            expect["result"] = {"accepted": False, "error": "Error: " + case["expectedError"],
                                "unchanged": True}
        assert row == expect
        if case["status"] == "old-accept":
            changed += 1
        else:
            retained.append(line)
    assert changed == 35 and len(retained) == 55
    assert sha("\n".join(retained).encode()) == RETAINED
    return {"literalMarkerSha256": GREEN, "literalMarkerRows": literal,
            "markerRows": 90, "desiredTypedDenials": changed,
            "literalRetainedRows": len(retained), "retainedMarkerSha256": RETAINED}


def installed_observation(root, stdout, stderr, exitcode):
    guard = guard_module(root)
    cases = guard["fixtures"](root)
    receipt, literal = guard["check_raw"](cases, "new", "web", stdout, stderr, exitcode)
    assert receipt["passed"] == 3 and receipt["failed"] == 0
    assert receipt["admitted"] == 35 and receipt["oldTargetCases"] == 35
    assert receipt["rawSha256"] == GREEN and receipt["rawBytes"] == 33495
    stderr_bytes = stderr.encode("utf-8")
    receipt.update(exit=exitcode, stderrBytes=len(stderr_bytes),
                   stderrSha256=sha(stderr_bytes))
    return {"sourceFixtureSha256": SOURCE_SHA, "installedFixtureSha256": INSTALLED_SHA,
            "corpusSha256": CORPUS_SHA, "literalReplacements": 3, "inverseExact": True,
            "priorActualOldArtifact": OLD_ARTIFACT, "priorActualOldArchiveSha256": OLD_ARCHIVE_SHA,
            "priorActualOldMarkerSha256": OLD, "actualStderrEmpty": True, **receipt,
            **raw_rows(guard, cases, literal)}


def source_observation(stdout, guard, cases):
    # Read complete original aggregate reporter records, not manufactured TAP.
    lines = stdout.splitlines()
    spec = [line for line in lines if line.startswith("ℹ tests ")]
    tap = [line for line in lines if line.startswith("# tests ")]
    assert len(spec) + len(tap) == 1
    prefix = "ℹ " if spec else "# "
    total_line = (spec or tap)[0]
    assert re.fullmatch(re.escape(prefix) + r"tests [1-9][0-9]*", total_line)
    total = int(total_line.split()[-1])
    assert total >= 3
    for key, count in (("suites", 0), ("pass", total), ("fail", 0),
                       ("cancelled", 0), ("skipped", 0), ("todo", 0)):
        assert [line for line in lines if line.startswith(prefix + key + " ")] == [f"{prefix}{key} {count}"], key
    titles = list(guard["NAMES_WEB"])
    assert len(titles) == len(set(titles)) == 3
    own = "|".join(re.escape(t) for t in titles)
    if spec:
        pattern = re.compile(r"✔ (" + own + r") \([0-9]+(?:\.[0-9]+)?ms\)")
    else:
        assert lines.count("TAP version 13") == lines.count(f"1..{total}") == 1
        pattern = re.compile(r"ok [1-9][0-9]* - (" + own + r")")
        assert [line.removeprefix("# Subtest: ") for line in lines
                if line.startswith("# Subtest: ") and line.removeprefix("# Subtest: ") in titles] == titles
    assert [match[1] for line in lines if (match := pattern.fullmatch(line))] == titles
    assert not any("R105_MORPH_SEMANTIC_REQUIRED" in line for line in lines)
    marker = "R105_MORPH_QUANT_WEB " if spec else "# R105_MORPH_QUANT_WEB "
    literal = [line.removeprefix(marker) for line in lines if line.startswith(marker)]
    assert len(literal) == sum("R105_MORPH_QUANT_WEB " in line for line in lines) == 90
    return {"reporter": "spec" if spec else "tap", "aggregateTests": total,
            "aggregatePasses": total, "tests": 3, "passes": 3,
            "sourceFixtureSha256": SOURCE_SHA, "corpusSha256": CORPUS_SHA,
            **raw_rows(guard, cases, literal)}


def join(source_log, report, fixture, root=ROOT):
    guard = guard_module(root)
    cases = guard["fixtures"](root)
    assert sha(fixture.read_bytes()) == SOURCE_SHA
    source_bytes = source_log.read_bytes()
    report_bytes = report.read_bytes()
    source = source_observation(source_bytes.decode("utf-8"), guard, cases)
    installed = guard["load_json"](report_bytes)["morphQuantizationWitness"]
    expected = {"phase": "new", "mode": "web", "sourceFixtureSha256": SOURCE_SHA,
                "installedFixtureSha256": INSTALLED_SHA, "corpusSha256": CORPUS_SHA,
                "literalReplacements": 3, "inverseExact": True, "actualStderrEmpty": True,
                "passed": 3, "failed": 0, "exit": 0, "cases": 90, "admitted": 35,
                "rawBytes": 33495, "rawSha256": GREEN, "stderrBytes": 0,
                "stderrSha256": sha(b""), "oldTargetCases": 35,
                "priorActualOldArtifact": OLD_ARTIFACT,
                "priorActualOldArchiveSha256": OLD_ARCHIVE_SHA,
                "priorActualOldMarkerSha256": OLD}
    assert all(installed.get(key) == value for key, value in expected.items())
    assert installed["literalMarkerRows"] == source["literalMarkerRows"]
    comparison = raw_rows(guard, cases, installed["literalMarkerRows"])
    assert all(installed.get(k) == v for k, v in comparison.items())
    return {"schema": "tria-r105-morph-quantization-ordinary-source-installed-v1",
            "sourceLogBytes": len(source_bytes), "sourceLogSha256": sha(source_bytes),
            "packageReportBytes": len(report_bytes), "packageReportSha256": sha(report_bytes),
            "source": source, "installed": {k: installed[k] for k in expected},
            "actualSourceAndInstalledLiteralEqual": True,
            "oldMarkerSha256": OLD, "currentMarkerSha256": GREEN,
            "retainedMarkerSha256": RETAINED, "desiredTypedDenials": 35,
            "runtimeReplays": 0}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-log", type=Path, required=True)
    ap.add_argument("--package-report", type=Path, required=True)
    ap.add_argument("--source-fixture", type=Path, required=True)
    a = ap.parse_args()
    print(json.dumps(join(a.source_log, a.package_report, a.source_fixture), sort_keys=True))
