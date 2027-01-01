#!/usr/bin/env python3
"""Join actual ordinary aggregate source spec and actual installed TAP TGA32 evidence."""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAG = "R111_TGA_WEB "
FIXTURE = "packages/tria-web/test/r111-tga32-alpha.test.mjs"
CORPUS = "crates/tria/tests/r111-tga32-alpha.tsv"
GUARD = "scripts/verify-r111-tga32-alpha.py"
NATIVE = "crates/tria/tests/r111_tga32_alpha.rs"
SOURCE_SHA = "4bf3f3fd178a868fe30db20c3fdce9720001d468a4e2904abeab856ea9788db4"
INSTALLED_SHA = "49d896b1ae24f806a88f09b0bab725e2ce9bdd4be07ce773dbd52cb03df6ac95"
CORPUS_SHA = "adeb861a3159598615a58c6193c5ddef0146a470f52dae74749de87bd9e4ce26"
GUARD_SHA = "ba1db9cb2213aa9004b6f90ab042b46d7065834bdc6e3caa6f7e5d8a0de3e3b1"
NATIVE_FROZEN_SHA = "dc8c8c4a2f7e074f2b3243d2ff5adb5bd8292748bc1bedcda405c6236f08755c"
# Only this current fixture pin can change after an independently verified
# canonical formatter-only diff. Historical evidence remains immutable.
NATIVE_CURRENT_SHA = "7bbc6f549de47fea709bd6aa9fd67f61281e74fffc13a11c9520e828f98c08d7"
OLD_WEB_ARCHIVE = "0a7871b8e070733881663c1ab3d5f0f7b8e6716acc5f01897a6f3835ee4bdff6"
OLD_CANONICAL = "4c26e9a954ad5b565771715e68ca05c01ee5d9b06a9e474ef1cd6bccd17aa151"
OLD_WEB = "b3611ce531169649c1e3b93cfbdf48d7f5a181e06d8ce354c3d46e1a3e4cbcf3"
OLD_BYTES = 10876
# Oracle projected from actual OLD rows plus the actual prior opaque healthy
# GLB/frame control, not a prior NEW Web execution.
EXPECTED_WEB = "a5dcd2517ee9a2710368cc30b46e101b7694db9ea6285f6fe1c3de51d4cf14ce"
EXPECTED_BYTES = 10884
RETAINED = "71623e61147c060e8e9d17950786c64e1e9040000b53c8f71d07bfc5994cd5ec"
RETAINED_BYTES = 7324
COMMAND = ["node", "--test", "--test-reporter=tap", "r111-tga32-alpha.test.mjs"]
TITLES = (
    "R111 TGA32 base entry remains model-free",
    "R111 TGA32 declared alpha and legacy model controls",
    "R111 TGA32 absent attribute bits require opaque sidecar pixels",
    "R111 TGA32 malformed model imports remain atomic",
)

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
    assert sha((root / CORPUS).read_bytes()) == CORPUS_SHA
    g = runpy.run_path(str(guard), run_name="r111_ordinary_tga_guard")
    assert g["H"] == CORPUS_SHA and g["W"] == SOURCE_SHA and g["WEB"] == TITLES
    return g

def corpus(root):
    data = (root / CORPUS).read_bytes()
    assert sha(data) == CORPUS_SHA
    guard_module(root)["fixtures"](root)
    return data

def installed_fixture(source, root=ROOT):
    assert sha(source) == SOURCE_SHA
    transformed = guard_module(root)["transform"](source)
    assert sha(transformed) == INSTALLED_SHA
    return transformed

def native_origin(root):
    # Actual isolated native OLD/NEW provenance, never a second native run.
    assert sha((root / NATIVE).read_bytes()) == NATIVE_CURRENT_SHA
    return {
        "frozenFixtureSha256": NATIVE_FROZEN_SHA, "currentFixtureSha256": NATIVE_CURRENT_SHA,
        "old": {"run": 53195538942, "archiveSha256": "6afcc116ec0d84deabe3a65ccf27e4210f967ad1e4c1f2dc7109ef9c9e86873e",
                "laneCommit": "51c888b2888464a17d14e9308168ad271e8d531a",
                "tree": "901f8965c27f140597886409eaa9678f160d367e", "tests": 5, "passed": 3, "failed": 2,
                "rows": 48, "divergences": 16, "literalRowsSha256": "e339f8fb3962e786e682ff5dd33227e26143ef510f6c42dd2bfbc12e71261651",
                "actualDebugReceiptSha256": "02995d4fc8d8768ada37db61ee465a328b9be1d92ff7254ad62de1191bb5ce7a",
                "actualReleaseReceiptSha256": "e9d55b9e5086f7ff5319581230fffbfb8e18a692b01b9f31227a2f4be5398b76"},
        "new": {"run": 53198122387, "archiveSha256": "a8b524d2fbf40c17335e81d5982a4296d362ec7cca45be4556666bed3006083c",
                "laneCommit": "6290ae56e6e95ed258cefa93b01f2b2efb6d09f0",
                "tree": "866d1e9d031760a3931d6971df4d1b4148770c54", "tests": 5, "passed": 5, "failed": 0,
                "rows": 48, "divergences": 0, "literalRowsSha256": "d2110ac45f44c118ea62dec0a6aee3e6c552e2657baca0c69a7e0de80a03278c",
                "actualDebugReceiptSha256": "e64aaeae1d5198ab081f4b9508771e63376b7b07d9d4f51ba994b936d7aa3cdd",
                "actualReleaseReceiptSha256": "3caf5465acc093a086bede5915e17a5cd10f5c941c543fa178995a064f2b5bd5"},
    }

def stream(literal):
    return "\n".join(literal).encode()

def raw_rows(root, guard, literal):
    assert len(literal) == len(set(literal)) == 26
    raw = stream(literal)
    assert len(raw) == EXPECTED_BYTES and sha(raw) == EXPECTED_WEB
    cases = {r["case"]: r for r in guard["fixtures"](root) if r["web"] == "1"}
    actual = [unique_json(line) for line in literal]
    keyed = {r["case"]: r for r in actual}
    assert len(keyed) == 26 and set(keyed) == set(cases) | {"base"}
    historical, retained = [], []
    opaque = keyed["rgb24-rle-ul"]
    for line, row in zip(literal, actual, strict=True):
        assert row["old"] is False and row["owned"] is True
        assert json.dumps(row, separators=(",", ":"), ensure_ascii=False) == line
        if row["case"] == "base":
            assert row == {"case": "base", "group": "base", "old": False,
                           "modelFree": True, "owned": True, "rgba": cases["rgb24-rle-ul"]["new_rgba"]}
        else:
            c = cases[row["case"]]
            assert row["group"] == c["group"] and row["wire"] == c["wire"]
            common = dict(case=c["case"], group=c["group"], old=False, wire=c["wire"], owned=True)
            if c["group"] == "deny":
                assert row == dict(**common, error="asset: decoding failed: " + c["detected"][2:],
                                   before=row["before"], after=row["after"], recovered=True, atomic=True)
                assert row["before"] == row["after"] and re.fullmatch(r"[0-9a-f]{64}", row["before"])
            else:
                assert row == dict(**common, rgba=c["new_rgba"], referenceExact=True,
                                   frameSha256=row["frameSha256"], glbSha256=row["glbSha256"], glbBytes=row["glbBytes"])
                assert all(re.fullmatch(r"[0-9a-f]{64}", row[k]) for k in ("frameSha256", "glbSha256"))
                assert type(row["glbBytes"]) is int and row["glbBytes"] > 20
            if c["group"] == "target":
                # Inverse from the observed explicit attr8 counterpart and opaque
                # healthy control. Exact historical digest proves all other fields.
                peer = keyed[c["case"].replace("attr0-", "attr8-", 1)]
                assert peer["rgba"] == c["old_rgba"] and opaque["rgba"] == row["rgba"]
                assert all(row[k] == opaque[k] for k in ("frameSha256", "glbSha256", "glbBytes"))
                previous = dict(row)
                previous.update(old=True, rgba=c["old_rgba"], frameSha256=peer["frameSha256"],
                                glbSha256=peer["glbSha256"], glbBytes=peer["glbBytes"])
                historical.append(json.dumps(previous, separators=(",", ":"), ensure_ascii=False))
                continue
        retained.append(line)
        historical.append(line)
    assert len(retained) == 18 and len(historical) - len(retained) == 8
    assert len(stream(retained)) == RETAINED_BYTES and sha(stream(retained)) == RETAINED
    assert len(stream(historical)) == OLD_BYTES and sha(stream(historical)) == OLD_WEB
    return {"status": "PASS", "rows": 26, "oldDivergences": 0,
            "correctedRows": 8, "retainedRows": 18, "literalRowsBytes": len(raw),
            "literalRowsSha256": sha(raw), "retainedRowsSha256": RETAINED,
            "inverseActualOldRowsSha256": OLD_WEB, "rawMarkerRows": literal}

def marker_rows(stdout, prefix):
    lines = stdout.splitlines()
    literal = [line.removeprefix(prefix) for line in lines if line.startswith(prefix)]
    assert len(literal) == sum(TAG in line for line in lines) == 26
    return literal

def expected_installed(root):
    assert sha(installed_fixture((root / FIXTURE).read_bytes(), root)) == INSTALLED_SHA
    return {"schema": "tria-r111-tga32-alpha-installed-v1", "reporter": "tap",
            "sourceFixtureSha256": SOURCE_SHA, "installedFixtureSha256": INSTALLED_SHA,
            "corpusSha256": CORPUS_SHA, "frozenGuardSha256": GUARD_SHA, "inverseExact": True,
            "literalReplacements": 5, "priorActualOldArchiveSha256": OLD_WEB_ARCHIVE,
            "priorActualOldCanonicalSha256": OLD_CANONICAL, "nativeTargetedOrigin": native_origin(root),
            "tests": 4, "passed": 4, "failed": 0, "exit": 0,
            "stderrBytes": 0, "stderrSha256": sha(b""), "actualStderrEmpty": True}

def installed_observation(root, stdout, stderr, exitcode):
    guard = guard_module(root)
    receipt = guard["web"](guard["fixtures"](root), stdout, stderr, exitcode, False)
    assert receipt == {"tests": 4, "passed": 4, "failed": 0, "markers": 26,
                       "divergences": 0, "markerSha256": EXPECTED_WEB}
    assert exitcode == 0 and not stderr
    return {**expected_installed(root), "stdoutBytes": len(stdout.encode()),
            "stdoutSha256": sha(stdout.encode()),
            **raw_rows(root, guard, marker_rows(stdout, "# " + TAG))}

def source_observation(root, stdout, guard):
    lines = stdout.splitlines()
    tests = [line for line in lines if line.startswith("ℹ tests ")]
    assert len(tests) == 1 and not any(line.startswith("# tests ") for line in lines)
    assert re.fullmatch(r"ℹ tests [1-9][0-9]*", tests[0])
    total = int(tests[0].split()[-1])
    # Accepted R110 actual aggregate was 1240. Reject selected-only spec,
    # even if all four R111 tests and all target markers are present.
    assert total >= 1240 + len(TITLES)
    for key, count in (("suites", 0), ("pass", total), ("fail", 0),
                       ("cancelled", 0), ("skipped", 0), ("todo", 0)):
        assert [line for line in lines if line.startswith("ℹ " + key + " ")] == [f"ℹ {key} {count}"]
    pattern = re.compile(r"✔ (" + "|".join(re.escape(title) for title in TITLES) + r") \([0-9]+(?:\.[0-9]+)?ms\)")
    assert [m[1] for line in lines if (m := pattern.fullmatch(line))] == list(TITLES)
    assert sum(any(title in line for title in TITLES) for line in lines) == len(TITLES)
    assert "R111_TGA32_OPAQUE_WEB_REQUIRED" not in stdout
    return {"reporter": "spec", "aggregateTests": total, "aggregatePasses": total,
            "tests": 4, "passed": 4, "sourceFixtureSha256": SOURCE_SHA,
            **raw_rows(root, guard, marker_rows(stdout, TAG))}

def read_evidence(evidence, name):
    p = evidence / name
    assert p.is_file() and not p.is_symlink()
    return p.read_bytes()


def actual_installed_evidence(root, evidence, source_fixture, report_witness):
    # No repeated process: consume the retained original installed subprocess
    # bytes, including the exact invocation and fixture/corpus provenance.
    assert evidence.is_dir() and not evidence.is_symlink()
    source = read_evidence(evidence, "source-r111-tga32-alpha.test.mjs")
    installed = read_evidence(evidence, "installed-r111-tga32-alpha.test.mjs")
    actual_corpus = read_evidence(evidence, "r111-tga32-alpha.tsv")
    assert source == source_fixture and installed == installed_fixture(source, root)
    assert actual_corpus == corpus(root)
    assert unique_json(read_evidence(evidence, "installed.command.json").decode()) == COMMAND
    stdout, stderr = (read_evidence(evidence, name) for name in ("installed.stdout", "installed.stderr"))
    assert read_evidence(evidence, "installed.exit") == b"0\n"
    replay = installed_observation(root, stdout.decode("utf8", errors="strict"),
                                   stderr.decode("utf8", errors="strict"), 0)
    retained = unique_json(read_evidence(evidence, "installed-receipt.json").decode())
    assert replay == retained == report_witness
    return {"exit": 0, "stdoutBytes": len(stdout), "stdoutSha256": sha(stdout),
            "stderrBytes": len(stderr), "stderrSha256": sha(stderr),
            "sourceFixtureSha256": sha(source), "installedFixtureSha256": sha(installed),
            "corpusSha256": sha(actual_corpus), "command": COMMAND,
            "actualRawTapReplayed": True}


def join(source_log, report, fixture, evidence, root=ROOT):
    guard = guard_module(root)
    assert fixture.read_bytes() == (root / FIXTURE).read_bytes()
    assert sha(installed_fixture(fixture.read_bytes(), root)) == INSTALLED_SHA
    source_bytes, report_bytes = source_log.read_bytes(), report.read_bytes()
    source = source_observation(root, source_bytes.decode(), guard)
    installed = unique_json(report_bytes.decode())["tga32AlphaWitness"]
    static = expected_installed(root)
    assert type(installed["stdoutBytes"]) is int and installed["stdoutBytes"] > EXPECTED_BYTES
    assert re.fullmatch(r"[0-9a-f]{64}", installed["stdoutSha256"])
    observed = raw_rows(root, guard, installed["rawMarkerRows"])
    assert installed == {**static, "stdoutBytes": installed["stdoutBytes"],
                         "stdoutSha256": installed["stdoutSha256"], **observed}
    assert source["rawMarkerRows"] == installed["rawMarkerRows"]
    installed_raw = actual_installed_evidence(root, evidence, fixture.read_bytes(), installed)
    return {"schema": "tria-r111-tga32-alpha-ordinary-source-installed-v1", "status": "PASS",
            "sourceLogSha256": sha(source_bytes), "packageReportSha256": sha(report_bytes),
            "source": source, "installed": installed, "installedRaw": installed_raw,
            "literalSourceInstalledEqual": True, "noRepeatedRuntime": True,
            "actualNewRows": 26, "actualCorrectedRows": 8, "actualRetainedRows": 18}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-log", type=Path, required=True)
    p.add_argument("--package-report", type=Path, required=True)
    p.add_argument("--source-fixture", type=Path, required=True)
    p.add_argument("--evidence", type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(join(args.source_log, args.package_report, args.source_fixture, args.evidence), sort_keys=True))

if __name__ == "__main__":
    main()
