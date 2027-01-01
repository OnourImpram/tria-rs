#!/usr/bin/env python3
"""Join actual aggregate source spec and actual installed TAP PLY witnesses without a second runtime."""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAG = "R110_PLY_HEADER "
FIXTURE = "packages/tria-web/test/r110-ply-header-terminator.test.mjs"
GUARD = "scripts/verify-r110-ply-header.py"
NATIVE = "crates/tria-geometry/tests/r110_ply_header_terminator.rs"
SOURCE_SHA = "2d1d93c65216d689653608bed0e6a96bb3346b1dfbfbee7568a7ec9e6fa81717"
INSTALLED_SHA = "b694a2fdd9d42757fcae985ef08dcafb0b29c34e131d337bad9bbecaadb303c5"
GUARD_SHA = "4c17fa8480348ef61ef4812ddd368fad18ca498e7309a1a5222c6cbb24ee9d2a"
NATIVE_FROZEN_SHA = "eccbaca48a34e07bdcbb3404cb3ac951dd9563a95efb390f33ea174803202c54"
# If canonical rustfmt normalizes the test source, update only this current-file
# pin after an independently verified format-only diff. Historical proof stays fixed.
NATIVE_CURRENT_SHA = "44e7fd8f68a2a4861d57c7934a42b8310c9b6ee8f78e4cf64b2284378f33eee1"
REPLACEMENTS = (
    (b'"../src/index.ts"', b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
    (b'"../wasm/tria_wasm_bg.wasm"', b'"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"'),
    (b'"../wasm/tria_wasm_gpu_bg.wasm"', b'"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"'),
)
OLD_WEB = "62e396fd8139fc53015bffea09b51a5444458d5cff426f77501bf1273ef9cda1"
OLD_BYTES = 21084
OLD_WEB_ARCHIVE = "b5c0251a6170e0374c46003e64eb8972370613f783716dea2274229a80954a05"
OLD_CANONICAL = "4221f49a6d588a4e9884cb7d49b4efda673995c1c5f0d8e966031c78d0612325"
# Oracle projected solely by the 60 specified status transitions in actual OLD
# literal rows. This is NOT a prior actual NEW Web execution or a producer claim.
EXPECTED_WEB = "d29757481ea806f48acb8ff39eb44e8bb24cb3b2cfb8b877f85c38f3fd0c78ea"
EXPECTED_BYTES = 20516
RETAINED = "f46c162f8a49da11b74b39594332fffdcdf463453ac17db39cfda0dd3799a96f"
RETAINED_BYTES = 8582
TITLES = tuple(f"R110 {entry} {title}" for entry in ("base", "asset") for title in (
    "real terminators and malformed controls",
    "literal marker in comment and obj_info",
    "fake marker cannot admit missing terminator",
    "bounded scan counts real terminator",
))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique_json(text):
    def pairs(entries):
        result = {}
        for key, value in entries:
            assert key not in result, key
            result[key] = value
        return result
    return json.loads(text, object_pairs_hook=pairs)


def guard_module(root):
    guard = root / GUARD
    assert sha(guard.read_bytes()) == GUARD_SHA
    return runpy.run_path(str(guard), run_name="r110_ordinary_ply_guard")


def native_origin(root):
    assert sha((root / NATIVE).read_bytes()) == NATIVE_CURRENT_SHA
    # Historical targeted native proof. Ordinary native core tests discover this
    # fixture in their existing aggregate. Do not execute a second native job here.
    return {
        "frozenFixtureSha256": NATIVE_FROZEN_SHA,
        "currentFixtureSha256": NATIVE_CURRENT_SHA,
        "old": {"run": 53173867272, "job": 164661880675, "artifact": 18414842424,
                "archiveSha256": "e531cbb406cac21a7dbf3331da2074f7290f275689d47b71633a41e16b5bcab3",
                "tree": "daf0c26478ed52e0acab1c4a0280856b46a30fde", "rows": 112,
                "divergences": 56, "literalRowsSha256": "2772d7bc5621c31072885527ed78b7b1963af420e86083c9872b249df721a36b"},
        "new": {"run": 53176151333, "job": 164669114950, "artifact": 18416656656,
                "archiveSha256": "9a3bbd87fbbeab30ccb2af5971b5f796540bc987d03152582464c1a8304bab82",
                "tree": "93347bb840a46e81624475724c7790282f8ecd46", "rows": 112,
                "divergences": 0, "literalRowsSha256": "ad1010347b2b9337d1b5f7ae707bb412b981bf3f2895cb64443cce55f7e81a59",
                "actualDebugReceiptSha256": "1d1644cec1dd8eb75ce6f786aaa415de9d1f22b237b042fefedecccb706fa539",
                "actualReleaseReceiptSha256": "1bf632489df2775354670aefb6cc49502b0cfa0012065c8a7631c63b5961f132"},
    }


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


def stream(literal):
    # Exact frozen standalone guard convention: prefix each actual marker,
    # include its newline, never reorder or regenerate the supplied raw row.
    return "".join(TAG + row + "\n" for row in literal).encode()


def raw_rows(guard, literal):
    assert len(literal) == len(set(literal)) == 104
    raw = stream(literal)
    assert len(raw) == EXPECTED_BYTES and sha(raw) == EXPECTED_WEB
    desired, previous = guard["expected"]("web", False), guard["expected"]("web", True)
    assert set(desired) == set(previous) and len(desired) == 104
    seen = set()
    historical, retained = [], []
    for line in literal:
        row = unique_json(line)
        assert list(row) == ["entry", "case", "enc", "nl", "header", "bytes", "sha", "got"]
        assert type(row["header"]) is type(row["bytes"]) is int
        key = (row["entry"], row["case"], row["enc"], row["nl"])
        assert key in desired and key not in seen, key
        seen.add(key)
        actual = (row["header"], row["bytes"], row["got"], row["sha"])
        assert actual == desired[key], (key, actual, desired[key])
        old_status = previous[key][2]
        if old_status == row["got"]:
            retained.append(line)
            historical.append(line)
        else:
            before = '"got":' + json.dumps(row["got"])
            after = '"got":' + json.dumps(old_status)
            assert line.count(before) == 1 and after not in line
            restored = line.replace(before, after, 1)
            old = unique_json(restored)
            assert (old["header"], old["bytes"], old["got"], old["sha"]) == previous[key]
            assert restored.replace(after, before, 1) == line
            historical.append(restored)
    assert seen == set(desired)
    assert len(retained) == 44 and len(historical) - len(retained) == 60
    assert len(stream(retained)) == RETAINED_BYTES and sha(stream(retained)) == RETAINED
    assert len(stream(historical)) == OLD_BYTES and sha(stream(historical)) == OLD_WEB
    return {"status": "PASS", "phase": "new", "rows": 104, "oldDivergences": 0,
            "retainedRows": 44, "correctedRows": 60,
            "literalRowsSha256": sha(raw), "literalRowsBytes": len(raw),
            "retainedRowsSha256": RETAINED, "inverseActualOldRowsSha256": OLD_WEB,
            "rawMarkerRows": literal}


def marker_rows(stdout, prefix):
    lines = stdout.splitlines()
    literal = [line.removeprefix(prefix) for line in lines if line.startswith(prefix)]
    assert len(literal) == sum(TAG in line for line in lines) == 104
    return literal


def expected_installed(root):
    assert sha(installed_fixture((root / FIXTURE).read_bytes())) == INSTALLED_SHA
    return {"schema": "tria-r110-ply-header-installed-v1", "sourceFixtureSha256": SOURCE_SHA,
            "installedFixtureSha256": INSTALLED_SHA, "frozenGuardSha256": GUARD_SHA,
            "priorActualOldArchiveSha256": OLD_WEB_ARCHIVE, "priorActualOldCanonicalSha256": OLD_CANONICAL,
            "priorActualOldRowsSha256": OLD_WEB, "nativeTargetedOrigin": native_origin(root),
            "reporter": "tap", "tests": 8, "passed": 8, "failed": 0,
            "exit": 0, "stderrBytes": 0, "stderrSha256": sha(b""), "actualStderrEmpty": True}


def installed_observation(root, stdout, stderr, exitcode):
    guard = guard_module(root)
    # Consume actual standalone installed TAP with the exact frozen observer.
    # The aggregate source spec log is never reconstructed into synthetic TAP.
    receipt = guard["verify"]("web", False, stdout, stderr, exitcode)
    assert receipt["rows"] == 104 and receipt["oldDivergences"] == 0
    assert receipt["literalRowsSha256"] == EXPECTED_WEB
    assert receipt["stdoutSha256"] == sha(stdout.encode()) and receipt["stderrSha256"] == sha(stderr.encode())
    assert exitcode == 0 and not stderr
    return {**expected_installed(root), "stdoutBytes": len(stdout.encode()),
            "stdoutSha256": receipt["stdoutSha256"],
            **raw_rows(guard, marker_rows(stdout, "# " + TAG))}


def source_observation(stdout, guard):
    lines = stdout.splitlines()
    # Ordinary CI runs the real source aggregate using Node's spec reporter.
    # A standalone TAP summary or selected-output transcript is NOT admissible.
    total_rows = [line for line in lines if line.startswith("ℹ tests ")]
    assert len(total_rows) == 1 and not any(line.startswith("# tests ") for line in lines)
    assert re.fullmatch(r"ℹ tests [1-9][0-9]*", total_rows[0])
    total = int(total_rows[0].split()[-1])
    # Actual accepted R109 aggregate had 1,218 tests; this unchanged R110
    # fixture adds eight. A selected successful eight-test spec is not the
    # ordinary aggregate, and cannot be admitted merely by changing reporter.
    assert total >= 1218 + len(TITLES)
    for title, count in (("suites", 0), ("pass", total), ("fail", 0),
                         ("cancelled", 0), ("skipped", 0), ("todo", 0)):
        assert [line for line in lines if line.startswith("ℹ " + title + " ")] == [f"ℹ {title} {count}"]
    pattern = re.compile(r"✔ (" + "|".join(re.escape(title) for title in TITLES) + r") \([0-9]+(?:\.[0-9]+)?ms\)")
    assert [m[1] for line in lines if (m := pattern.fullmatch(line))] == list(TITLES)
    assert sum(any(title in line for title in TITLES) for line in lines) == 8
    assert not any(re.search(r"R110_PLY_HEADER_(?:METADATA|STANDALONE|CAP)_REQUIRED", line) for line in lines)
    return {"reporter": "spec", "aggregateTests": total, "aggregatePasses": total,
            "tests": 8, "passed": 8, "sourceFixtureSha256": SOURCE_SHA,
            **raw_rows(guard, marker_rows(stdout, TAG))}


def join(source_log, report, fixture, root=ROOT):
    guard = guard_module(root)
    assert fixture.read_bytes() == (root / FIXTURE).read_bytes()
    assert sha(installed_fixture(fixture.read_bytes())) == INSTALLED_SHA
    source_bytes, report_bytes = source_log.read_bytes(), report.read_bytes()
    source = source_observation(source_bytes.decode(), guard)
    installed = unique_json(report_bytes.decode())["plyHeaderTerminatorWitness"]
    static = expected_installed(root)
    assert all(installed.get(key) == value for key, value in static.items())
    assert type(installed["stdoutBytes"]) is int and installed["stdoutBytes"] > EXPECTED_BYTES
    assert re.fullmatch(r"[0-9a-f]{64}", installed["stdoutSha256"])
    actual_rows = raw_rows(guard, installed["rawMarkerRows"])
    assert installed == {**static, "stdoutBytes": installed["stdoutBytes"],
                         "stdoutSha256": installed["stdoutSha256"], **actual_rows}
    assert source["rawMarkerRows"] == installed["rawMarkerRows"]
    return {"schema": "tria-r110-ply-header-ordinary-source-installed-v1", "status": "PASS",
            "sourceLogSha256": sha(source_bytes), "packageReportSha256": sha(report_bytes),
            "source": source, "installed": installed, "literalSourceInstalledEqual": True,
            "actualNewRows": 104, "actualRetainedRows": 44, "actualCorrectedRows": 60}


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--source-log", type=Path, required=True)
    args.add_argument("--package-report", type=Path, required=True)
    args.add_argument("--source-fixture", type=Path, required=True)
    a = args.parse_args()
    print(json.dumps(join(a.source_log, a.package_report, a.source_fixture), sort_keys=True))


if __name__ == "__main__":
    main()
