#!/usr/bin/env python3
"""Join the actual aggregate Web SDK source log with the installed selected-UV edit receipt."""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "scripts/verify-r104-uv-range-update.py"
GUARD_SHA = "8b6197325e7b72670cb29586d0f34378296fe5f35330ce5cfac45650a3c24778"
GREEN = "3cf946512d039ef1cb694cbb7ddb8ad2d07ebd82a70b296e54096581313e305b"
sha = lambda data: hashlib.sha256(data).hexdigest()


def source_observation(stdout, guard):
    # The ordinary source suite is already executed once. Read its actual
    # successful aggregate spec or TAP output; never manufacture scoped TAP
    # or repair split marker payloads to create a synthetic result.
    lines = stdout.splitlines()
    spec = [line for line in lines if line.startswith("ℹ tests ")]
    tap = [line for line in lines if line.startswith("# tests ")]
    assert len(spec) + len(tap) == 1
    summary = "ℹ " if spec else "# "
    total_line = (spec or tap)[0]
    assert re.fullmatch(re.escape(summary) + r"tests [1-9][0-9]*", total_line)
    total = int(total_line.split()[-1])
    assert total >= 6
    for key, count in (("suites", 0), ("pass", total), ("fail", 0),
                       ("cancelled", 0), ("skipped", 0), ("todo", 0)):
        assert [line for line in lines if line.startswith(summary+key+" ")] == [f"{summary}{key} {count}"], key
    titles = guard["TITLES"]
    assert len(titles) == len(set(titles)) == 6
    own = "|".join(re.escape(name) for name in titles)
    if spec:
        result_pattern = re.compile(r"✔ ("+own+r") \([0-9]+(?:\.[0-9]+)?ms\)")
    else:
        assert lines.count("TAP version 13") == lines.count(f"1..{total}") == 1
        result_pattern = re.compile(r"ok [1-9][0-9]* - ("+own+r")")
        assert [line.removeprefix("# Subtest: ") for line in lines
                if line.startswith("# Subtest: ") and line.removeprefix("# Subtest: ") in titles] == titles
    assert [match[1] for line in lines if (match := result_pattern.fullmatch(line))] == titles
    prefix = "R104_UV_RANGE_UPDATE " if spec else guard["PREFIX"]
    raw = [line.removeprefix(prefix) for line in lines if line.startswith(prefix)]
    assert len(raw) == 6 and sum("R104_UV_RANGE_UPDATE " in line for line in lines) == 6
    assert sha("\n".join(raw).encode()) == GREEN
    rows = [guard["strict_json"](row) for row in raw]
    expected = guard["expected"]("green")
    assert rows == expected
    assert all(line == json.dumps(row, separators=(",", ":"), ensure_ascii=False)
               for line, row in zip(raw, expected))
    return {"reporter": "spec" if spec else "tap", "aggregateTests": total,
            "aggregatePasses": total, "tests": 6, "passes": 6,
            "markerRows": 6, "markerSha256": GREEN, "rows": rows,
            "sourceFixtureSha256": guard["SOURCE_SHA"]}


def join(source_log, report, fixture):
    assert sha(GUARD.read_bytes()) == GUARD_SHA
    guard = runpy.run_path(str(GUARD))
    assert sha(fixture.read_bytes()) == guard["SOURCE_SHA"]
    source = source_observation(source_log.read_text(encoding="utf-8"), guard)
    packed = json.loads(report.read_text(encoding="utf-8"))["uvRangeUpdateWitness"]
    expected = {"sourceFixtureSha256": guard["SOURCE_SHA"],
                "installedFixtureSha256": guard["INSTALLED_SHA"],
                "literalReplacements": 6, "inverseExact": True,
                "mode": "green", "tests": 6, "passes": 6, "requiredRed": 0,
                "markerSha256": GREEN, "rows": source["rows"],
                "sourceTypeResolutions": ["Bundler", "NodeNext"],
                "typeLiteralReplacements": 2, "typeInverseExact": True,
                "types": {"fixtureSha256": guard["INSTALLED_TYPE_SHA"],
                          "resolutions": ["Bundler", "NodeNext"]}}
    assert packed == expected
    assert source["markerSha256"] == packed["markerSha256"]
    return {"schema": "tria-r104-uv-range-update-ordinary-source-installed-v1",
            "source": source, "installed": packed,
            "sourceLogSha256": sha(source_log.read_bytes()),
            "packageReportSha256": sha(report.read_bytes()),
            "sourceInstalledMarkerDigestExact": True,
            "sourceInstalledMarkerRowsExact": True,
            "sourceAndInstalledStrictTypeResolutions": ["Bundler", "NodeNext"],
            "noRepeatedRuntime": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("source-log", "package-report", "source-fixture"):
        parser.add_argument("--"+argument, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(join(args.source_log, args.package_report, args.source_fixture),
                     sort_keys=True, separators=(",", ":")))
