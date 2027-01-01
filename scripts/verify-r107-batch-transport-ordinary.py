#!/usr/bin/env python3
"""Join actual ordinary source and installed R107 existing packed batch transport receipts without replay."""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "scripts/verify-r107-batch-transport.py"
GUARD_SHA = "19a7ca7d08a3b6bbde505494e3e1680d4e2c3df60dca161e5f8c18ce421b4bf1"
GREEN = "f91fe2f1090bf9e4c5324beee7fc2de16f735eb51ec4dd60b6f68bd6699a027b"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_observation(stdout, guard):
    # Use the already executed aggregate source suite, not a synthetic scoped
    # TAP log or a second runtime. Long or split marker payloads fail closed.
    lines = stdout.splitlines()
    spec = [line for line in lines if line.startswith("ℹ tests ")]
    tap = [line for line in lines if line.startswith("# tests ")]
    assert len(spec) + len(tap) == 1
    summary = "ℹ " if spec else "# "
    total_line = (spec or tap)[0]
    assert re.fullmatch(re.escape(summary) + r"tests [1-9][0-9]*", total_line)
    total = int(total_line.split()[-1])
    assert total >= 14
    for key, count in (("suites", 0), ("pass", total), ("fail", 0),
                       ("cancelled", 0), ("skipped", 0), ("todo", 0)):
        assert [line for line in lines if line.startswith(summary+key+" ")] == [f"{summary}{key} {count}"], key
    titles = guard["TITLES"]
    assert len(titles) == len(set(titles)) == 14
    own = "|".join(re.escape(name) for name in titles)
    if spec:
        pattern = re.compile(r"✔ ("+own+r") \([0-9]+(?:\.[0-9]+)?ms\)")
    else:
        assert lines.count("TAP version 13") == lines.count(f"1..{total}") == 1
        pattern = re.compile(r"ok [1-9][0-9]* - ("+own+r")")
        assert [line.removeprefix("# Subtest: ") for line in lines
                if line.startswith("# Subtest: ") and line.removeprefix("# Subtest: ") in titles] == titles
    assert [match[1] for line in lines if (match := pattern.fullmatch(line))] == titles
    prefix = "R107_BATCH_TRANSPORT " if spec else guard["PREFIX"]
    raw = [line.removeprefix(prefix) for line in lines if line.startswith(prefix)]
    assert len(raw) == sum("R107_BATCH_TRANSPORT " in line for line in lines) == 14
    assert not any("R107_BATCH_TRANSPORT_REQUIRED " in line for line in lines)
    assert sha("\n".join(raw).encode()) == GREEN
    expected = guard["expected"]("new")
    rows = [guard["strict_json"](row) for row in raw]
    assert rows == expected and raw == [guard["literal"](row) for row in expected]
    return {"reporter": "spec" if spec else "tap", "aggregateTests": total,
            "aggregatePasses": total, "tests": 14, "passed": 14, "markerRows": 14,
            "markerSha256": GREEN, "literalRows": raw, "sourceFixtureSha256": guard["SOURCE_SHA"]}


def join(source_log, report, fixture):
    assert sha(GUARD.read_bytes()) == GUARD_SHA
    guard = runpy.run_path(str(GUARD))
    assert sha(fixture.read_bytes()) == guard["SOURCE_SHA"]
    assert sha(fixture.with_name("r107-batch-transport.types.ts").read_bytes()) == guard["SOURCE_TYPE_SHA"]
    source = source_observation(source_log.read_text(encoding="utf-8"), guard)
    packed = json.loads(report.read_text(encoding="utf-8"))["batchTransportWitness"]
    expected = {"sourceFixtureSha256": guard["SOURCE_SHA"],
                "installedFixtureSha256": guard["INSTALLED_SHA"],
                "literalReplacements": 6, "inverseExact": True,
                "phase": "new", "tests": 14, "passed": 14, "requiredRed": 0,
                "markerRows": 14, "markerSha256": GREEN, "literalRows": source["literalRows"],
                "sourceTypeFixtureSha256": guard["SOURCE_TYPE_SHA"],
                "installedTypeFixtureSha256": guard["INSTALLED_TYPE_SHA"],
                "sourceTypeResolutions": ["Bundler", "NodeNext"],
                "sourceTypeChecks": {mode: {"exit": 0, "stdoutBytes": 0, "stdoutSha256": sha(b""),
                                            "stderrBytes": 0, "stderrSha256": sha(b"")}
                                     for mode in ("Bundler", "NodeNext")},
                "typeLiteralReplacements": 2, "typeInverseExact": True,
                "types": {"fixtureSha256": guard["INSTALLED_TYPE_SHA"], "resolutions": ["Bundler", "NodeNext"]}}
    actual_meta={k:packed[k] for k in ("exit","stdoutBytes","stdoutSha256","stderrBytes","stderrSha256")}
    assert actual_meta["exit"]==0 and type(actual_meta["stdoutBytes"]) is int and actual_meta["stdoutBytes"]>0
    assert re.fullmatch(r"[a-f0-9]{64}",actual_meta["stdoutSha256"])
    assert actual_meta["stderrBytes"]==0 and actual_meta["stderrSha256"]==sha(b"")
    assert packed == {**expected,**actual_meta}
    return {"schema": "tria-r107-batch-transport-ordinary-source-installed-v1",
            "source": source, "installed": packed,
            "sourceLogSha256": sha(source_log.read_bytes()),
            "packageReportSha256": sha(report.read_bytes()),
            "sourceInstalledMarkerDigestExact": True, "sourceInstalledMarkerRowsExact": True,
            "sourceAndInstalledStrictTypeResolutions": ["Bundler", "NodeNext"], "noRepeatedRuntime": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("source-log", "package-report", "source-fixture"):
        parser.add_argument("--"+argument, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(join(args.source_log, args.package_report, args.source_fixture), sort_keys=True, separators=(",", ":")))
