#!/usr/bin/env python3
"""Join one broad R112 Web source spec run to one retained installed STL TAP witness."""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = "packages/tria-web/test/r112-stl-facet-boundaries.test.mjs"
CORPUS = "crates/tria-geometry/tests/r112-stl-facet-boundaries.tsv"
NATIVE = "crates/tria-geometry/tests/r112_stl_facet_boundaries.rs"
GUARD = "scripts/verify-r112-stl-facet-boundaries.py"
SOURCE_SHA = "96d1f4aa37f3bda12f3a346e0403ffd7c3823ba10ee21667ca8a40979590fd57"
INSTALLED_SHA = "39049352793e9be0988e60df14255c037dd6988eb4cc2f171476cfede1a246a9"
CORPUS_SHA = "0066a76d5d6ae8ea857f8af26dc884afa93ed3d1a4a4a2206618989f998939e6"
FROZEN_GUARD_SHA = "901ebfeb3e835577870b8ac2346a35fbf6c7a7b2a12c6a1e778a5da99694a421"
NATIVE_FROZEN_SHA = "67f72a970f7c992156955c536382619a658c375834babfd435e8901b16633a01"
# Only the current fixture pin may be updated following the actual canonical
# formatter; historical native evidence and immutable test semantics stay fixed.
NATIVE_CURRENT_SHA = "67f72a970f7c992156955c536382619a658c375834babfd435e8901b16633a01"
OLD_CANONICAL_MARKERS = "6bb346efa438122477536aefe2a6f6d9c613a195330c39099b06d5b4f79b8522"
OLD_TAP_MARKERS = "4f32879df1ba43bc46bc143de3e889d9ad4e1d72e4e76fa4c233ef87535acaea"
# Expected current marker stream is the frozen independently authored desired
# oracle, not a claim that a new compiled WASM runtime has already executed.
NEW_CANONICAL_MARKERS = "4e8320410e876ace67be35f72abcff616544381370cf5b4bc3574fde31aeba17"
NEW_TAP_MARKERS = "0f2e2768de071b25cecd39ffde0c5550eff707fa6cad4e8870c50b69cfa06190"
TAG = "R112_STL_WEB "
COMMAND = ["node", "--test", "--test-reporter=tap", "r112-stl-facet-boundaries.test.mjs"]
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
    g = runpy.run_path(str(path), run_name="r112_stl_frozen_guard")
    assert g["CORPUS_SHA"] == CORPUS_SHA and g["SOURCE_SHA"] == SOURCE_SHA
    assert g["INSTALLED_SHA"] == INSTALLED_SHA and g["NATIVE_SHA"] == NATIVE_FROZEN_SHA
    assert sha((root / NATIVE).read_bytes()) == NATIVE_CURRENT_SHA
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
    assert sha((root / NATIVE).read_bytes()) == NATIVE_CURRENT_SHA
    # Previous actual OLD provenance is fixed; neither receipt implies a new
    # execution. The ordinary native discovery gate checks current test names.
    return {
        "nativeFrozenFixtureSha256": NATIVE_FROZEN_SHA, "nativeCurrentFixtureSha256": NATIVE_CURRENT_SHA,
        "nativeOld": {"run":53218149137,"job":164802254673,"artifact":18432973168,
                      "archiveSha256":"07b9dec0be109f1c365fe115773447bbc98fdcd16f9dddabc96591f5d901e125",
                      "laneCommit":"7115298b20de5a81de3738a08a994b6918599ca9",
                      "laneTree":"16e981f76c9da6062e6d0055ac7c039e0e8a85a7",
                      "debugReleaseReceiptSha256":"a0eb32f822858a30a270c4984b6fde9c975bf591b6f07a856d1b2d64c6994c2c",
                      "markerSha256":"9f3b2cc768b8fbf3fd5e9b850f5ef43b968cfc6154154302e1673701a543a758",
                      "testsPerProfile":3,"passed":2,"failed":1,"rows":18,"divergences":6},
        "webOld": {"archiveSha256":"2e5b9c04aced782a3654ff9659eed949ea4eac5a53e4c636b686484fa7d1c2fc",
                   "canonicalSha256":"aa8406beb7ec9be4f6ad81a5ffd944ebca15a4f5739b0b21b653037a375c80b2",
                   "sourceStdoutSha256":"9cf3ceb889f04675e8c4a1cb2805da05f18043d76b21f27e39e40e6d959e3c84",
                   "sourceReceiptSha256":"91f176df11faeab0458c1e7801ff90199582ae0baaa64d4d2194bb34cb0c20c6",
                   "installedStdoutSha256":"53084d6542619798e722214bf56e03252f2f4a8f37d928e00c9b792c57b689c4",
                   "installedReceiptSha256":"689449452a78cd02cffa1933435800ae6bbfe3e608c9af86f1cfd5cfccf6aee3",
                   "rawMarkerSha256":OLD_TAP_MARKERS,"canonicalMarkerSha256":OLD_CANONICAL_MARKERS,
                   "testsPerRoute":6,"passed":4,"failed":2,"rows":36,"divergences":12,"retained":24},
    }


def stream(rows):
    return "\n".join(rows).encode()


def marker_rows(stdout, prefix):
    lines = stdout.splitlines()
    rows = [line.removeprefix(prefix) for line in lines if line.startswith(prefix)]
    assert len(rows) == sum(TAG in line for line in lines) == 36
    return rows


def canonical_rows(root, guard, actual):
    fixtures = guard["fixtures"](root)
    expected = [line for e in guard["ENTRIES"] for line in guard["expected_rows"](fixtures, False, e)]
    old = [line for e in guard["ENTRIES"] for line in guard["expected_rows"](fixtures, True, e)]
    assert actual == expected and len(set(actual)) == 36
    assert sha(stream(actual)) == NEW_CANONICAL_MARKERS
    assert sha(stream([row.replace("\t", TAP_SEPARATOR) for row in actual])) == NEW_TAP_MARKERS
    # Invert only the final observation column for target cases. Every wire,
    # case, route, length and digest must match the actual old scope.
    restored, retained = [], []
    changed = 0
    for current, historical in zip(actual, old, strict=True):
        cur = current.split("\t")
        prev = historical.split("\t")
        assert len(cur) == len(prev) == 6 and cur[:-1] == prev[:-1]
        if cur[2] == "target":
            assert cur[5].startswith("deny:") and prev[5].startswith("mesh:")
            changed += 1
            restored.append("\t".join(cur[:-1] + [prev[5]]))
        else:
            assert current == historical
            retained.append(current)
            restored.append(current)
    assert changed == 12 and len(retained) == 24 and restored == old
    assert sha(stream(restored)) == OLD_CANONICAL_MARKERS
    assert sha(stream([row.replace("\t", TAP_SEPARATOR) for row in restored])) == OLD_TAP_MARKERS
    return {"status":"PASS","rows":36,"correctedRows":12,"retainedRows":24,"oldDivergences":0,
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
    # Prior accepted R111 aggregate 1254 + six STL and six SDK tests.
    assert total >= 1266
    for key,count in (("suites",0),("pass",total),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        assert [line for line in lines if line.startswith("ℹ " + key + " ")] == [f"ℹ {key} {count}"]
    titles = guard["TITLES"]
    pattern = re.compile(r"✔ (" + "|".join(re.escape(x) for x in titles) + r") \([0-9]+(?:\.[0-9]+)?ms\)")
    assert [m[1] for line in lines if (m := pattern.fullmatch(line))] == list(titles)
    assert sum(any(title in line for title in titles) for line in lines) == len(titles)
    assert "R112_STL_WEB_BOUNDARY_REQUIRED" not in stdout
    rows = marker_rows(stdout, TAG)
    return {"reporter":"spec","aggregateTests":total,"aggregatePasses":total,"tests":6,"passed":6,
            "sourceFixtureSha256":SOURCE_SHA,**canonical_rows(root,guard,rows)}


def installed_observation(root, stdout, stderr, exitcode, executed):
    guard = frozen(root)
    receipt = guard["web"](root,stdout,stderr,exitcode,False,"installed",executed)
    assert receipt == {"tests":6,"passed":6,"failed":0,"rows":36,"divergences":0,"retained":24,
                       "markerSha256":NEW_TAP_MARKERS,"canonicalMarkerSha256":NEW_CANONICAL_MARKERS,
                       "sourceFixtureSha256":SOURCE_SHA,"executedFixtureSha256":INSTALLED_SHA,
                       "route":"installed","literalReplacements":5}
    raw = marker_rows(stdout, "# "+TAG)
    canonical = [row.replace(TAP_SEPARATOR,"\t") for row in raw]
    assert exitcode == 0 and not stderr
    return {"schema":"tria-r112-stl-facet-boundary-installed-v1","reporter":"tap",
            **receipt,"corpusSha256":CORPUS_SHA,"frozenGuardSha256":FROZEN_GUARD_SHA,"inverseExact":True,
            "exit":0,"stderrBytes":0,"stderrSha256":sha(b""),"stdoutBytes":len(stdout.encode()),
            "stdoutSha256":sha(stdout.encode()),"actualStderrEmpty":True,"historicalOrigin":origin(root),
            "literalTapMarkerRows":raw,**canonical_rows(root,guard,canonical)}


def regular_file(p):
    assert p.is_file() and not p.is_symlink()
    return p.read_bytes()


def actual_installed_evidence(root, evidence, fixture, reported):
    assert evidence.is_dir() and not evidence.is_symlink()
    source_path = evidence / "source-r112-stl-facet-boundaries.test.mjs"
    installed_path = evidence / "installed-r112-stl-facet-boundaries.test.mjs"
    assert regular_file(source_path) == fixture
    assert regular_file(installed_path) == transformed(fixture,root)
    assert regular_file(evidence / "r112-stl-facet-boundaries.tsv") == corpus(root)
    assert unique_json(regular_file(evidence / "installed.command.json").decode()) == COMMAND
    raw,err = (regular_file(evidence / x) for x in ("installed.stdout","installed.stderr"))
    assert regular_file(evidence / "installed.exit") == b"0\n"
    replay = installed_observation(root,raw.decode("utf8",errors="strict"),err.decode("utf8",errors="strict"),0,installed_path)
    assert replay == unique_json(regular_file(evidence/"installed-receipt.json").decode()) == reported
    return {"command":COMMAND,"exit":0,"stdoutBytes":len(raw),"stdoutSha256":sha(raw),
            "stderrBytes":len(err),"stderrSha256":sha(err),"actualRawTapReplayed":True,
            "sourceFixtureSha256":SOURCE_SHA,"installedFixtureSha256":INSTALLED_SHA,"corpusSha256":CORPUS_SHA}


def join(source_log, report, fixture, evidence, root=ROOT):
    fixture_bytes = fixture.read_bytes()
    assert fixture_bytes == (root / FIXTURE).read_bytes()
    transformed(fixture_bytes,root)
    source_raw, report_raw = source_log.read_bytes(), report.read_bytes()
    source = source_observation(root,source_raw.decode("utf8",errors="strict"))
    installed = unique_json(report_raw.decode("utf8",errors="strict"))["stlFacetBoundaryWitness"]
    raw = actual_installed_evidence(root,evidence,fixture_bytes,installed)
    assert source["canonicalMarkerRows"] == installed["canonicalMarkerRows"]
    return {"schema":"tria-r112-stl-facet-boundary-ordinary-source-installed-v1","status":"PASS",
            "sourceLogSha256":sha(source_raw),"packageReportSha256":sha(report_raw),
            "source":source,"installed":installed,"installedRaw":raw,
            "literalCanonicalSourceInstalledEqual":True,"noRepeatedRuntime":True,
            "actualNewRows":36,"actualCorrectedRows":12,"actualRetainedRows":24}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-log",type=Path,required=True)
    p.add_argument("--package-report",type=Path,required=True)
    p.add_argument("--source-fixture",type=Path,required=True)
    p.add_argument("--evidence",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(join(a.source_log,a.package_report,a.source_fixture,a.evidence),sort_keys=True))


if __name__ == "__main__":
    main()
