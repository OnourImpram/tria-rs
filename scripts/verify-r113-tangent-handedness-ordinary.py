#!/usr/bin/env python3
"""Join the single broad Web source spec run to one actual installed R113 glTF tangent witness."""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

from r110_orbit_ordinary import archive_inventory, current_origin

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = "packages/tria-web/test/r113-tangent-handedness.test.mjs"
CORPUS = "crates/tria/tests/r113-tangent-handedness.tsv"
NATIVE = "crates/tria/tests/r113_tangent_handedness.rs"
GUARD = "scripts/verify-r113-tangent-handedness.py"
SOURCE_SHA = "7fb7b8e4b76eba3ca99dbd326f457f072149a5c9f3cdc2f87de0427ec5d98e5e"
INSTALLED_SHA = "0e5f25a761160de3bd6b380e300ad40848268ae8e455a395f48cf043fb2b9e86"
CORPUS_SHA = "c72edc153cec6322e733bfc17b7a09c11b4f3211c46a3f1e2ca552d163db4aac"
FROZEN_GUARD_SHA = "601bef5df3e6e9efb580053f6898618ba2ef3842dc21b1ecae750a605c7eb354"
NATIVE_FROZEN_SHA = "b31c6d591526835a987112114125cdb0bb8db5df512398b85fe1c60acfad3acc"
# Only current (not immutable OLD) source pins may be updated after the actual
# canonical formatter reports a semantic-preserving byte change.
NATIVE_CURRENT_SHA = "5b0612e5a3af3268228683cd48e4b45b533577a5846ace6baa9c8eb0a9eabb0d"
PRODUCT_CURRENT = {
    "crates/tria-assets/src/gltf/geometry.rs": "a10e1a466e66341b2724043f313e17b52ca9127c4ff602de577c27ad0a8e88bf",
    "crates/tria-assets/src/gltf/draco.rs": "7bbe7db77ba9eedb1330df2d9d9eb400a482a20c0afead39def2676bb845c4af",
}
OLD_CANONICAL_MARKERS = "18a2bbd2c36652cc62bc5b57ebbd26c4d30493bdc17f39d74c592a397eceea89"
OLD_TAP_MARKERS = "ec304e2462ca4779b488c14f368b5c17476497018806cd23a5ebb56dcbcfa321"
# Expected current markers are the independent frozen desired oracle, not a
# claim of a completed new runtime. Actual source and installed must match.
NEW_CANONICAL_MARKERS = "c7dd365013dcce2609388b75bbf34ae13d82f4dfd24e9755231f59146791ed67"
NEW_TAP_MARKERS = "a9f6c0fdc0148d095314d96e1c47b296e86be005ef7859a7acd63d1a6619859f"
TAG = "R113_TANGENT_WEB "
COMMAND = ["node", "--test", "--test-reporter=tap", "r113-tangent-handedness.test.mjs"]
TAP_SEPARATOR = chr(92) * 2 + "t"

def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            assert key not in result
            result[key] = value
        return result
    return json.loads(text, object_pairs_hook=pairs)


def frozen(root):
    path = root / GUARD
    assert sha(path.read_bytes()) == FROZEN_GUARD_SHA
    g = runpy.run_path(str(path), run_name="r113_tangent_frozen_guard")
    assert g["CORPUS_SHA"] == CORPUS_SHA and g["SOURCE_SHA"] == SOURCE_SHA
    assert g["INSTALLED_SHA"] == INSTALLED_SHA and g["NATIVE_SHA"] == NATIVE_FROZEN_SHA
    assert sha((root / NATIVE).read_bytes()) == NATIVE_CURRENT_SHA
    assert all(sha((root / n).read_bytes()) == h for n,h in PRODUCT_CURRENT.items())
    return g


def corpus(root):
    guard = frozen(root)
    guard["fixtures"](root)
    data = (root / CORPUS).read_bytes()
    assert sha(data) == CORPUS_SHA
    return data


def transformed(source, root):
    guard = frozen(root)
    assert sha(source) == SOURCE_SHA
    installed = guard["transform"](source)
    assert sha(installed) == INSTALLED_SHA
    return installed


def origin(root):
    # Actual previous native V2 and Web OLD observations are distinct. V1
    # native was not admitted, and its immutable original failure is retained.
    assert sha((root / NATIVE).read_bytes()) == NATIVE_CURRENT_SHA
    return {
        "base": "5c8f6df580a7ec0de5c11ef91f217d457dc209e2",
        "baseTree": "aedba1285cc0ff9d21ed8fe21987e50e21efc95f",
        "nativeFrozenFixtureSha256": NATIVE_FROZEN_SHA, "nativeCurrentFixtureSha256": NATIVE_CURRENT_SHA,
        "nativeOldV1NotAdmitted": {
            "archiveSha256": "aec37870732255fc82ae9afdb054cb3f30a9910f584c6684845495c2b6148eac",
            "laneCommit": "8d611f508ec19b3a27bc98195d19a1f7e6ec7ff1",
            "laneTree": "981d25ae557f78b8ae613e7107d80e5568d1a743",
            "markerSha256": "0e20aa1ecb2a613e68d3fee503a8c054ae7fb43eca561bcc936be338ce43d633",
            "rows": 34, "reason": "healthy morph expected authoring targets from documented baked Imported Stage"},
        "nativeOldV2": {
            "run": 53244646616, "job": 164887676201, "artifact": 18442949954,
            "archiveSha256": "f16b2867c5f770e51ed55e202992df8e94a8b8e9cee9f5e036a541d97b9e02f0",
            "hostCommit": "17679b2afe39b4797e4c04f316fd6879b5a7a371",
            "hostTree": "3b564d4c29fe6d63c441e01e2b2379c567bbb0e2",
            "laneCommit": "69b811e46e7fda234763e936ba8bd9cb2261a5fd",
            "laneTree": "f2e5ee4cc873334da9da34dee9bcfd7981c578d1",
            "debugReleaseReceiptSha256": "64aa6befb7142a05ea0e208ad49ebefc07f65c6078c5a40ae4ec320abec720f3",
            "markerSha256": "ee2dce943ac9a66b7b3c958065fd49b14fcbc262c09e1ef93bf3fe49d65600c2",
            "testsPerProfile": 3, "passed": 2, "failed": 1, "rows": 37, "divergences": 14, "retained": 23},
        "webOld": {
            "archiveSha256": "1dc22286f94e7b744fe0da3e8f046d2beec12e2f99e44f91ec8b85471bb75091",
            "canonicalSha256": "21c335dd873baf360377ec92ec7a5ae48b0a264a5642b58ff28ea3dd7735bf51",
            "sourceStdoutSha256": "26a357b3f1ec3a67d67edc3b31499ef6adc4f3bc13405b1d16d43ba9e9fef916",
            "sourceReceiptSha256": "73d05c8fdf037b5e88416161be0b4eac017b9cf28f36d4758aa9fdf42890a9c9",
            "installedStdoutSha256": "c15e1d505e3d2475d7a973a979613bec1e76364121b6f152015711ee846f9ac6",
            "installedReceiptSha256": "07c80d7389ab362a3565bfec3fbbe7915936afdf85ef10991a358736aa7b6b84",
            "rawMarkerSha256": OLD_TAP_MARKERS, "canonicalMarkerSha256": OLD_CANONICAL_MARKERS,
            "testsPerRoute": 3, "passed": 2, "failed": 1, "rows": 37, "divergences": 14, "retained": 23},
    }


def stream(rows):
    return "\n".join(rows).encode()


def marker_rows(stdout, prefix):
    lines = stdout.splitlines()
    rows = [line.removeprefix(prefix) for line in lines if line.startswith(prefix)]
    assert len(rows) == sum(TAG in line for line in lines) == 37
    return rows


def canonical_rows(root, guard, actual):
    fixtures = guard["fixtures"](root)
    expected = guard["expected_rows"](fixtures, False, True)
    old = guard["expected_rows"](fixtures, True, True)
    assert actual == expected and len(set(actual)) == 37
    assert sha(stream(actual)) == NEW_CANONICAL_MARKERS
    assert sha(stream([row.replace("\t", TAP_SEPARATOR) for row in actual])) == NEW_TAP_MARKERS
    # Invert only the final observation column for target cases. Every wire,
    # case, route, length and digest must match the actual old scope.
    restored, retained = [], []
    changed = 0
    for current, historical in zip(actual, old, strict=True):
        cur = current.split("\t")
        prev = historical.split("\t")
        assert len(cur) == len(prev) == 5 and cur[:-1] == prev[:-1]
        if cur[1] == "target":
            assert cur[4] == "deny:invalid tangent handedness" and prev[4].startswith("ok:")
            changed += 1
            restored.append("\t".join(cur[:-1] + [prev[4]]))
        else:
            assert current == historical
            retained.append(current)
            restored.append(current)
    assert changed == 14 and len(retained) == 23 and restored == old
    assert sha(stream(restored)) == OLD_CANONICAL_MARKERS
    assert sha(stream([row.replace("\t", TAP_SEPARATOR) for row in restored])) == OLD_TAP_MARKERS
    return {"status":"PASS","rows":37,"correctedRows":14,"retainedRows":23,"oldDivergences":0,
            "canonicalMarkerSha256":sha(stream(actual)),"retainedMarkerSha256":sha(stream(retained)),
            "inverseActualOldCanonicalMarkerSha256":OLD_CANONICAL_MARKERS,
            "inverseActualOldTapMarkerSha256":OLD_TAP_MARKERS,"canonicalMarkerRows":actual}


def source_observation(root, stdout):
    guard = frozen(root)
    lines = stdout.splitlines()
    tests = [line for line in lines if line.startswith("ℹ tests ")]
    assert len(tests) == 1 and not any(line.startswith("# tests ") for line in lines)
    assert re.fullmatch(r"ℹ tests [1-9][0-9]*", tests[0])
    total = int(tests[0].split()[-1])
    # Prior accepted R112 aggregate 1266 + three tangent and eight SDK tests.
    assert total >= 1277
    for key,count in (("suites",0),("pass",total),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        assert [line for line in lines if line.startswith("ℹ " + key + " ")] == [f"ℹ {key} {count}"]
    titles = guard["TITLES"]
    pattern = re.compile(r"✔ (" + "|".join(re.escape(x) for x in titles) + r") \([0-9]+(?:\.[0-9]+)?ms\)")
    assert [m[1] for line in lines if (m := pattern.fullmatch(line))] == list(titles)
    assert sum(any(title in line for title in titles) for line in lines) == len(titles)
    assert "R113_TANGENT_SIGN_REQUIRED" not in stdout
    rows = marker_rows(stdout, TAG)
    return {"reporter":"spec","aggregateTests":total,"aggregatePasses":total,"tests":3,"passed":3,
            "sourceFixtureSha256":SOURCE_SHA,**canonical_rows(root,guard,rows)}


def installed_observation(root, stdout, stderr, exitcode, executed):
    guard = frozen(root)
    receipt = guard["web"](root,stdout,stderr,exitcode,False,"installed",executed)
    assert receipt == {"tests":3,"passed":3,"failed":0,"rows":37,"divergences":0,"retained":23,
                       "markerSha256":NEW_TAP_MARKERS,"canonicalMarkerSha256":NEW_CANONICAL_MARKERS,
                       "sourceFixtureSha256":SOURCE_SHA,"executedFixtureSha256":INSTALLED_SHA,
                       "route":"installed","literalReplacements":3,"specCommit":guard["SPEC_COMMIT"]}
    assert stdout.splitlines().count("TAP version 13") == 1
    assert [line.removeprefix("# Subtest: ") for line in stdout.splitlines()
            if line.startswith("# Subtest: ")] == list(guard["TITLES"])
    raw = marker_rows(stdout, "# "+TAG)
    canonical = [row.replace(TAP_SEPARATOR,"\t") for row in raw]
    assert exitcode == 0 and not stderr
    return {"schema":"tria-r113-tangent-handedness-installed-v1","reporter":"tap",
            **receipt,"corpusSha256":CORPUS_SHA,"frozenGuardSha256":FROZEN_GUARD_SHA,"inverseExact":True,
            "exit":0,"stderrBytes":0,"stderrSha256":sha(b""),"stdoutBytes":len(stdout.encode()),
            "stdoutSha256":sha(stdout.encode()),"actualStderrEmpty":True,"historicalOrigin":origin(root),
            "literalTapMarkerRows":raw,**canonical_rows(root,guard,canonical)}


def regular_file(p):
    assert p.is_file() and not p.is_symlink()
    return p.read_bytes()


def measured_members(members):
    return {n: {"bytes":len(v),"sha256":sha(v)} for n,v in members.items()}


def package_origin(root, archive, report):
    members = archive_inventory(archive,report)
    identity = current_origin(archive,report,members)
    binding = unique_json(members["wasm/BUILD_BINDING.json"].decode("utf8",errors="strict"))
    assert binding["mode"] == "fresh_build"
    for name,expected in PRODUCT_CURRENT.items():
        assert sha(regular_file(root/name)) == expected == binding["inputs"]["files"][name]
    return members,{"canonical":identity,"currentProductInputSha256":PRODUCT_CURRENT}


def installed_inventory(consumer, stage, members):
    actual_root = consumer / "node_modules/@tria-rs/web"
    assert actual_root.is_dir() and actual_root.resolve() == actual_root
    assert all(not path.is_symlink() for path in actual_root.rglob("*"))
    actual = {p.relative_to(actual_root).as_posix():regular_file(p) for p in actual_root.rglob("*") if p.is_file()}
    assert actual == members and all(regular_file(stage/n)==data for n,data in members.items())
    return measured_members(actual)


def actual_installed_evidence(root, evidence, fixture, reported, package_members, package_identity):
    assert evidence.is_dir() and not evidence.is_symlink()
    source_path = evidence / "source-r113-tangent-handedness.test.mjs"
    installed_path = evidence / "installed-r113-tangent-handedness.test.mjs"
    assert regular_file(source_path) == fixture
    assert regular_file(installed_path) == transformed(fixture,root)
    assert regular_file(evidence / "r113-tangent-handedness.tsv") == corpus(root)
    assert unique_json(regular_file(evidence / "installed.command.json").decode()) == COMMAND
    raw,err = (regular_file(evidence / x) for x in ("installed.stdout","installed.stderr"))
    assert regular_file(evidence / "installed.exit") == b"0\n"
    for phase in ("before","after"):
        actual = unique_json(regular_file(evidence/f"installed-package-members-{phase}.json").decode())
        assert actual == measured_members(package_members)
    replay = installed_observation(root,raw.decode("utf8",errors="strict"),err.decode("utf8",errors="strict"),0,installed_path)
    replay["currentPackageOrigin"] = package_identity
    assert replay == unique_json(regular_file(evidence/"installed-receipt.json").decode()) == reported
    return {"command":COMMAND,"exit":0,"stdoutBytes":len(raw),"stdoutSha256":sha(raw),
            "stderrBytes":len(err),"stderrSha256":sha(err),"actualRawTapReplayed":True,
            "sourceFixtureSha256":SOURCE_SHA,"installedFixtureSha256":INSTALLED_SHA,"corpusSha256":CORPUS_SHA,
            "literalInstalledMembersBeforeAfter":len(package_members)}


def join(source_log, report, archive, fixture, evidence, root=ROOT):
    fixture_bytes = regular_file(fixture)
    assert fixture_bytes == regular_file(root / FIXTURE)
    transformed(fixture_bytes,root)
    source_raw, report_raw = regular_file(source_log), regular_file(report)
    source = source_observation(root,source_raw.decode("utf8",errors="strict"))
    package_report = unique_json(report_raw.decode("utf8",errors="strict"))
    installed = package_report["tangentHandednessWitness"]
    members,identity = package_origin(root,archive,package_report)
    raw = actual_installed_evidence(root,evidence,fixture_bytes,installed,members,identity)
    assert source["canonicalMarkerRows"] == installed["canonicalMarkerRows"]
    return {"schema":"tria-r113-tangent-handedness-ordinary-source-installed-v1","status":"PASS",
            "sourceLogSha256":sha(source_raw),"packageReportSha256":sha(report_raw),
            "source":source,"installed":installed,"installedRaw":raw,
            "literalCanonicalSourceInstalledEqual":True,"noRepeatedRuntime":True,
            "actualNewRows":37,"actualCorrectedRows":14,"actualRetainedRows":23}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-log",type=Path,required=True)
    p.add_argument("--package-report",type=Path,required=True)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--source-fixture",type=Path,required=True)
    p.add_argument("--evidence",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(join(a.source_log,a.package_report,a.archive,a.source_fixture,a.evidence),sort_keys=True))


if __name__ == "__main__":
    main()
