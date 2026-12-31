#!/usr/bin/env python3
"""Join the one ordinary aggregate SDK source runtime with the installed PCD receipt."""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "scripts/verify-r102-pcd-rgba-v2.py"
GUARD_SHA = "d1ff6bb11a6ae60f8c4acc2a19e218f7a962fdbab6b49f65389f10b530d40b23"
GREEN = "18c5e36e41613cf53fb6d5f86fd016008ded48ff6ae2567fcb6a2d8254363666"
OLD = "8d97b9930e15fc0d55fcd05b2b04b8e552fe3d15c7561f5cfb681b58aa82184b"
sha = lambda data: hashlib.sha256(data).hexdigest()


def source_observation(stdout, guard):
    # The existing broad runner uses Node's spec reporter in GitHub Actions.
    # Also admit Node's explicit TAP reporter through exact full-line patterns;
    # never repair or normalize any marker payload byte.
    lines = stdout.splitlines()
    spec = [line for line in lines if line.startswith("ℹ tests ")]
    tap = [line for line in lines if line.startswith("# tests ")]
    assert len(spec) + len(tap) == 1 and not (spec and tap)
    summary = "ℹ " if spec else "# "
    rows = [line for line in lines if line.startswith(summary+"tests ")]
    assert len(rows) == 1 and re.fullmatch(re.escape(summary)+r"tests [1-9][0-9]*", rows[0])
    total = int(rows[0].split()[-1])
    assert total >= 52
    for key, count in (("suites", 0), ("pass", total), ("fail", 0),
                       ("cancelled", 0), ("skipped", 0), ("todo", 0)):
        assert [line for line in lines if line.startswith(summary+key+" ")] == [f"{summary}{key} {count}"], key
    titles = []
    for entry in guard["ENTRIES"]:
        titles.append(entry+": R102 prior ordinary RGB U/F and plain unchanged")
        titles.extend(entry+f": R102 rgba {encoding} reverse={str(reverse).lower()} normals={str(normals).lower()} opaque={str(opaque).lower()}"
                      for encoding, reverse, normals, opaque in guard["FORMS"])
        titles.append(entry+": R102 rgba typed malformed domains and preserved limits")
    assert len(titles) == 52 == len(set(titles))
    title_start = r"(?:CPU|GPU-capable CPU): R102 (?:prior ordinary RGB U/F and plain unchanged|rgba .+)"
    if spec:
        pattern = re.compile(r"✔ ("+title_start+r") \([0-9]+(?:\.[0-9]+)?ms\)")
        cases = [match[1] for line in lines if (match := pattern.fullmatch(line))]
    else:
        assert lines.count("TAP version 13") == 1
        assert lines.count(f"1..{total}") == 1
        pattern = re.compile(r"ok [1-9][0-9]* - ("+title_start+r")")
        cases = [match[1] for line in lines if (match := pattern.fullmatch(line))]
        assert [line.removeprefix("# Subtest: ") for line in lines
                if line.startswith("# Subtest: ") and re.fullmatch(title_start,line.removeprefix("# Subtest: "))] == titles
    assert cases == titles
    prefix = "R102_PCD_RGBA_WEB " if spec else "# R102_PCD_RGBA_WEB "
    raw = [line.removeprefix(prefix) for line in lines if line.startswith(prefix)]
    # Exact literal whole-observation digest binds all valid/denied inputs,
    # retained RGB controls, PLY/GLB/accessor oracles and both CPU entries.
    assert len(raw) == 52 and sha("\n".join(raw).encode()) == GREEN
    for row in raw:
        guard["parse"](row)
    return {"reporter": "spec" if spec else "tap", "aggregateTests": total,
            "aggregatePasses": total, "tests": 52, "passes": 52,
            "markerRows": len(raw), "markerSha256": GREEN,
            "sourceFixtureSha256": guard["SOURCE_SHA"]}


def join(source_log, report, fixture):
    assert sha(GUARD.read_bytes()) == GUARD_SHA
    guard = runpy.run_path(str(GUARD))
    assert sha(fixture.read_bytes()) == guard["SOURCE_SHA"]
    source = source_observation(source_log.read_text(encoding="utf-8"), guard)
    packed = json.loads(report.read_text(encoding="utf-8"))["pcdRgbaWitness"]
    expected = {"mode": "green", "tests": 52, "passes": 52, "requiredRed": 0,
                "markerSha256": GREEN, "inverseOldMarkerSha256": OLD,
                "literalReplacements": 6, "inverseExact": True,
                "sourceFixtureSha256": guard["SOURCE_SHA"],
                "installedFixtureSha256": guard["INSTALLED_SHA"],
                "actualStderrEmpty": True}
    assert packed == expected
    assert source["markerSha256"] == packed["markerSha256"]
    return {"schema": "tria-r102-pcd-rgba-ordinary-source-installed-v1",
            "source": source, "installed": packed,
            "sourceLogSha256": sha(source_log.read_bytes()),
            "packageReportSha256": sha(report.read_bytes()),
            "sourceInstalledMarkerDigestExact": True,
            "noRepeatedRuntime": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("source-log", "package-report", "source-fixture"):
        parser.add_argument("--"+argument, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(join(args.source_log, args.package_report, args.source_fixture),
                     sort_keys=True, separators=(",", ":")))
