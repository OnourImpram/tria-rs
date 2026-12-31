#!/usr/bin/env python3
"""Join actual aggregate SDK source output and installed DDS BC2 receipt; no runtime replay."""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD_SHA = "8dd8a8fd0958485972c070e3afdf0b68381215ffbc643ba383e3bf9ce06b3436"
NATIVE_GUARD_SHA = "799ecb23c40f90f9b0028b08234370f9f4b59291fcc2c4f090439a29c1960af4"
SOURCE_SHA = "fe09a7c31b15f8c45af026c793737007b4ec20217a432701d3a3411bdbdcfd25"
INSTALLED_SHA = "9d63f7d6651c2272c8bfd8b0232b32e23a13d48b027e64c3709b9fa18c298e99"
GREEN = "0e43884b7a2260d3a7a2613baa728239db91c9866bfbdf049aa1eb86799e7e78"
OLD = "e6fa46e64b1489899053926f42b52967785a18b48c086d6d9f014e51b1f18a98"
OLD_ARTIFACT = 18351098198
OLD_ARCHIVE_SHA = "2bfd9d1a4caea64ba719601eb98e51181bdd38a3529b3a7c006a8eeb83fd9190"
sha = lambda data: hashlib.sha256(data).hexdigest()


def source_observation(stdout, guard, root):
    # Admit complete actual reporter records directly; never fabricate scoped
    # TAP from the aggregate or substitute selected output for a failing suite.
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
    titles = guard["TITLES"]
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
    assert not any("R104_BC2_WEB_REQUIRED" in line for line in lines)
    marker_prefix = "R104_BC2_WEB " if spec else "# R104_BC2_WEB "
    raw = [line.removeprefix(marker_prefix) for line in lines if line.startswith(marker_prefix)]
    assert len(raw) == sum("R104_BC2_WEB " in line for line in lines) == 21
    digest = sha("\n".join(raw).encode())
    # This exact marker pin comes from actual independently verified current
    # source/installed originals; it covers all authored wires, IDs, owned
    # pixels, frames, serialized GLB and six atomic/recovery denial records.
    assert digest == GREEN
    rows = [json.loads(row, object_pairs_hook=guard["unique"]) for row in raw]
    native = root / "scripts/verify-r104-dds-bc2.py"
    assert sha(native.read_bytes()) == NATIVE_GUARD_SHA
    oracle = runpy.run_path(str(native), run_name="r104_ordinary_asset_oracle")
    valid = oracle["valid_cases"](root)
    prior, _ = oracle["prior"](root, valid)
    keys = ["base"] + ["healthy-" + n for n in valid] + ["target-" + n for n in valid] + [
        "deny-" + n for n in ("short-header", "dxt2", "truncated-block", "wrong-linear-size", "zero-width", "huge-width")
    ]
    assert [row["case"] for row in rows] == keys
    by_case = {row["case"]: row for row in rows}
    controls = {}
    for name, (width, height, wire, rgba) in valid.items():
        healthy = by_case["healthy-" + name]
        assert by_case["target-" + name] == {**healthy, "case": "target-" + name,
                                             "wire": wire.hex(), "old": False, "referenceExact": True}
        glb = prior["binary"](healthy, "glb")
        controls[name] = prior["glb_info"](glb, width, height, rgba)
    return {"reporter": "spec" if spec else "tap", "aggregateTests": total,
            "aggregatePasses": total, "tests": 4, "passes": 4, "markerRows": 21,
            "literalMarkerSha256": digest, "literalMarkerRows": raw,
            "sourceFixtureSha256": SOURCE_SHA, "glbControls": controls}


def join(source_log, report, fixture, root=ROOT):
    guard_path = root / "scripts/verify-r104-dds-bc2-web.py"
    assert sha(guard_path.read_bytes()) == GUARD_SHA
    assert sha(fixture.read_bytes()) == SOURCE_SHA
    guard = runpy.run_path(str(guard_path), run_name="r104_ordinary_web_guard")
    source_bytes = source_log.read_bytes()
    report_bytes = report.read_bytes()
    source = source_observation(source_bytes.decode("utf-8"), guard, root)
    installed = json.loads(report_bytes, object_pairs_hook=guard["unique"])["ddsBc2Witness"]
    expected = {"sourceFixtureSha256": SOURCE_SHA, "installedFixtureSha256": INSTALLED_SHA,
                "literalReplacements": 4, "inverseExact": True, "priorActualOldArtifact": OLD_ARTIFACT,
                "priorActualOldMarkerSha256": OLD, "actualStderrEmpty": True, "phase": "new",
                "tests": 4, "passed": 4, "failed": 0, "markers": 21,
                "desiredTypedNegativeChanges": 4, "literalMarkerSha256": GREEN,
                "literalMarkerRows": source["literalMarkerRows"], "glbControls": source["glbControls"]}
    # Actual isolated installed log includes elapsed durations; don't pin its
    # overall log SHA, but require a valid nonempty actual log receipt.
    assert type(installed.get("rawLogBytes")) is int and installed["rawLogBytes"] > 65_866
    assert guard["hex64"](installed.get("rawLogSha256"))
    expected.update(rawLogBytes=installed["rawLogBytes"], rawLogSha256=installed["rawLogSha256"])
    assert installed == expected
    assert source["literalMarkerRows"] == installed["literalMarkerRows"]
    assert sha("\n".join(installed["literalMarkerRows"]).encode()) == GREEN
    return {"schema": "tria-r104-dds-bc2-ordinary-source-installed-v1",
            "source": source, "installed": installed,
            "sourceLogSha256": sha(source_bytes), "packageReportSha256": sha(report_bytes),
            "sourceInstalledMarkerDigestExact": True, "sourceInstalledMarkerRowsExact": True,
            "priorActualOldArtifact": OLD_ARTIFACT, "priorActualOldArchiveSha256": OLD_ARCHIVE_SHA,
            "priorActualOldMarkerSha256": OLD, "noRepeatedRuntime": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source-log", "package-report", "source-fixture"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(join(args.source_log, args.package_report, args.source_fixture),
                     sort_keys=True, separators=(",", ":"), ensure_ascii=False))
