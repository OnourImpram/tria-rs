#!/usr/bin/env python3
"""Join one broad source spec run to one genuine installed R114 standalone MTL dissolve witness."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

from r110_orbit_ordinary import archive_inventory, current_origin

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = "packages/tria-web/test/r114-mtl-mapd.test.mjs"
CORPUS = "crates/tria/tests/r114-mtl-mapd.tsv"
NATIVE = "crates/tria/tests/r114_mtl_mapd.rs"
COMPAT = "crates/tria/tests/r114_mtl_mapd_compat.rs"
GUARD = "scripts/verify-r114-mtl-mapd.py"
SOURCE_SHA = "182a0d2d7059a7f4d6bb9b6427d2938997aa89605246e0f8a197ecc75bf1e0fa"
INSTALLED_SHA = "f126484060d9b943e9181ffb6b265bea7ebcef94cc65dbe69b803d5243a46bee"
CORPUS_SHA = "31fc2448caf6d6d9cf68c67c526ad2977ed862ff7a4f16466c4be8053f4346db"
FROZEN_GUARD_SHA = "aeac2528c9541fac29cb1afe1a1a8ea866c62357fcb4d4b4c76fd867d966812a"
NATIVE_FROZEN_SHA = "d93baeb2083c390b8fbd5b8ed6bb7a2359baaf96b8b4d2e17edac00456337f6e"
COMPAT_V1_SHA = "b521999e6aef330724a75a4115a293ea51d48b0e37c457f84871a4132639d14c"
COMPAT_V2_SHA = "6be3bdcb53cc4b52deb7551b3602b4695edfd70fe7ab8821132405363051832b"
# Only these current source pins may be changed after the actual canonical
# formatter returns a separately verified semantic-only whitespace delta.
NATIVE_CURRENT_SHA = "53f6b91662d5831a232ceb3f53ab4005539330f4cc5956dcbc665cc12b3b8e82"
COMPAT_CURRENT_SHA = "6161b6b1e5b1398278313d2de8f9d4a2bc7e8922244a7ac12297744945b37043"
PRODUCT_CURRENT = {
    "crates/tria-assets/src/gltf/material.rs": "4a7af9b15e3c778878b4ec2ff4783da8069e7f33c34c29cd35ad36ee382c70ad",
    "crates/tria-assets/src/model.rs": "e65f52f717b2546bd7557aad74e8cf85ce4d68513b53546ca527a5a1e63cd6df",
    "crates/tria-assets/src/obj/mod.rs": "d308f2beeeb7c123bffc3bf3ade4a10f2d44afee4ba2dff72d28cf2b1d434759",
    "crates/tria-assets/src/obj/mtl.rs": "d2f5ebd24064236c6cc504701f3256a4c8c338bd0665f4e0df30fabd948ffa61",
    "crates/tria/src/import.rs": "2ea44a5aedacecb2282454dcd643c528874633888cca103c6f8b77a014cb6fbd",
}
OLD_MARKERS = "fa73af9209975d27d9f1fe78419e5a9e75a55e9811d4ce01f0b6d82397d658bd"
RETAINED_MARKERS = "2b434bad1bfc9585d1e08cd7c305182214c960191a9dc11c4338fa1d670f250f"
# Genuine targeted NEW provider source and installed literal rows, independently replayed.
# Not an ordinary runtime receipt: ordinary source and installed must reproduce this exact stream.
NEW_MARKERS = "8106ca8a2e2784de0ef92db7d2e43a36318e62e2c1ab7f04afe44715470356b0"
TAG = "R114_MAPD_WEB "
COMMAND = ["node", "--test", "--test-reporter=tap", "r114-mtl-mapd.test.mjs"]
SOURCE_FLOOR = 1287  # accepted R113 1277 + six SDK + four R114 asset tests


def sha(data):
    return hashlib.sha256(data).hexdigest()


def regular(path):
    assert path.is_file() and not path.is_symlink()
    return path.read_bytes()


def unique_json(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            assert k not in result
            result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def frozen(root):
    path = root / GUARD
    assert sha(regular(path)) == FROZEN_GUARD_SHA
    g = runpy.run_path(str(path), run_name="r114_mapd_frozen_guard")
    assert (g["CORPUS_SHA"], g["SOURCE_SHA"], g["INSTALLED_SHA"], g["NATIVE_SHA"]) == (
        CORPUS_SHA, SOURCE_SHA, INSTALLED_SHA, NATIVE_FROZEN_SHA)
    assert sha(regular(root / NATIVE)) == NATIVE_CURRENT_SHA
    assert sha(regular(root / COMPAT)) == COMPAT_CURRENT_SHA
    assert all(sha(regular(root / name)) == digest for name, digest in PRODUCT_CURRENT.items())
    return g


def corpus(root):
    g = frozen(root)
    g["fixtures"](root)
    data = regular(root / CORPUS)
    assert sha(data) == CORPUS_SHA
    return data


def transformed(source, root):
    g = frozen(root)
    assert source == regular(root / FIXTURE) and sha(source) == SOURCE_SHA
    installed = g["transform"](source)
    assert sha(installed) == INSTALLED_SHA
    return installed


def historical_origin(root):
    # Native V1 supplemental compilation failed; frozen primary current V1,
    # supplemental-only V2, and targeted Web NEW were independently admitted
    # as separate actual scopes. This Web observer does not rerun native.
    return {
        "base": "216041ab156f258a369b1abb935aad893f6b170b",
        "baseTree": "74d0b1ee4c965c1f42ec7ac8c30ef1fec443cee1",
        "nativeFrozenFixtureSha256": NATIVE_FROZEN_SHA,
        "nativeCurrentFixtureSha256": NATIVE_CURRENT_SHA,
        "nativeOldV1NotAdmitted": {
            "archiveSha256": "9139292ace95c81cf13adcee614a046a0244616d3fc0f4e2e50b9e1295b86061",
            "laneTree": "bd8e0ba6396ad60b499b5e647bc3ccc52d9bdd19", "reason": "unresolved serde_json, compile only"},
        "nativeOldV2": {
            "run": 53267144136, "artifact": 18453835211,
            "archiveSha256":"5e35b20e9db661359f58ac4bcae9c0b0f6b0b99f9fbb76a617a747719e91a274",
            "laneCommit":"3d487e4876f7550e47b2d4a1b035e2f66a97503b","laneTree":"e0f6fdcfe93c2c90602171a93bdb984b0700bc26",
            "debugReleaseReceiptSha256":"f6cffe778ae7f90bb4a6283a2261a6d735a8017aba7f145c19165852891dabf6",
            "markerSha256":"0dc09c4f2b641e1bde6be4493c5ecd3c67aa3e3e5b9515618c6c62903c71bfbf",
            "testsPerProfile":3,"passed":2,"failed":1,"rows":23,"divergences":12,"retained":11},
        "nativeNewV1FrozenScope": {
            "run":53271330571,"hostCommit":"07e50fe488e706790e7c84121dae222742b2ffcb",
            "archiveSha256":"fa4f187d56e18c2ffb28ecd3014758acf315319db539f4dec8184e9083ebef88",
            "laneCommit":"4afdb53955c317cca8afd372fac4f98ded01f51f","laneTree":"094ebc6953643b73e60d12125f500e6105a9c2aa",
            "debugReleaseReceiptSha256":"3db1fd8fc2f98331596a62da1ed38e71d4ac16363492ea176ff106210dcc6872",
            "markerSha256":"8eb813651c1078c9724a404c0b8252dcd83da8cad127b810b13e9123aeebe57c",
            "independentScopedPairSha256":"2f46f9641e8aacc57c2661a8a21c241b6b7275639f70c329cce8925b15877a67",
            "testsPerProfile":3,"passed":3,"rows":23,"corrected":12,"retained":11,
            "providerAssetRunExit":1,"providerPairExit":"not-run","supplementV1Exit":101,"supplementV1FixtureSha256":COMPAT_V1_SHA},
        "nativeSupplementV2FixtureSha256":COMPAT_V2_SHA,
        "nativeSupplementV2": {
            "run":53275569448,"job":164986082953,"artifact":18457171302,
            "archiveSha256":"d4243dc708b1cbb79ae850516c842db236c44d66a224102907c72c04c0e57a8d",
            "hostCommit":"cefb2ce4714b27fa05a2ea72ffff8dc0339e00ba",
            "hostTree":"0acb4ef9d851a4cfc4480f38a63f1152b0153dc0",
            "laneCommit":"0bd83d111ea55ec4c467c84bcdd568f0d91f6d94",
            "laneTree":"da21999ea17d5eec561ab2252282a62fa789aef2",
            "fixtureSha256":COMPAT_V2_SHA,
            "receiptSha256":"79b5767c3c1249cdc5609a8cdc458886f2e1733afd1c3356c4a12a1b48f8c600",
            "markerSha256":"0d075f32c6efe86dac0b43e7a2a6787f8cb29e37a37a79365ab663e7a3fa00f7",
            "debugStdoutSha256":"3f8155618965abbd52ad74ce4f93abfc3691602485ea2e64eac77e954046a9e4",
            "releaseStdoutSha256":"b39ee4d39413c2741764585c516e75ee735a262994bd02639fa043cac8196bda",
            "testsPerProfile":2,"passed":2,"exit":0,"guardExit":0,
            "pairedLegacyCases":5,"cacheRoleOrders":2,"frozenPrimaryRerun":False,
            "scope":"actual separate supplemental-only V2; not ordinary runtime"},
        "nativeSupplementCurrentFixtureSha256":COMPAT_CURRENT_SHA,
        "webOldV1NotAdmitted": {"archiveSha256":"293c80ff98e33401df0227c8c993e8f25ff01ab30753a9e4f13c2ef76599b04e","reason":"observer read telemetry before render; non-admitted"},
        "webOldV2": {
            "sourceArchiveSha256":"555ddd7e698f179fa67cc9e9e3e91e440100abedaba7644729f596787ce5a450",
            "installedArchiveSha256":"cb42357000600534e7c1828fe797be31261bf7bbfab44902bbfe3901bc36c3de",
            "canonicalSha256":"ca994bb0a6ecf8b11637c765e639fedb9ca75d0fa345c26531c470260177953d",
            "sourceReceiptSha256":"3335e898aa7eea164a8b8cb284504cb0cb134eb76142b74575d764d136eebe74",
            "installedReceiptSha256":"3eb31959fa51fc2583602d639eb0126fc9e0f035029c4d3fd0efea11f6109e0d",
            "literalMarkerSha256":OLD_MARKERS,"retainedMarkerSha256":RETAINED_MARKERS,
            "testsPerRoute":4,"passed":3,"failed":1,"rows":19,"divergences":8,"retained":11},
        "webTargetedNew": {
            "run":53271330571,"archiveSha256":"a9910f542603b241edf94ee64b7f809b8bfb45ed7765a235af13e6cb3940b442",
            "laneCommit":"5d3768f4a876f4ad0b68d9d1815da260bc7522cc","laneTree":"857e3cd45db0778dac20be1571ffc60d6bca1e75",
            "canonicalSha256":"4c16ba5e56ab094ba42c9e5d7adc431f37927865943f7e410e5f587c0b45f488",
            "sourceReceiptSha256":"183f88a31d92b8459fd23d7c7f52c8bd78eba6c7b659568bc5059eb9448ca102",
            "installedReceiptSha256":"239804bd1d2c2efa41d2b2130cc797218afd28675346e398356402a64997e966",
            "pairReceiptSha256":"7e611c71b29299feb6b3bc16b092966e97f410bcf6ff32496951596c7b761361",
            "literalMarkerSha256":NEW_MARKERS,"testsPerRoute":4,"passed":4,"rows":19,"corrected":8,"retained":11,
            "scope":"actual targeted source and installed; not ordinary runtime"},
    }


def marker_rows(stdout, prefix):
    lines = stdout.splitlines()
    rows = [line.removeprefix(prefix) for line in lines if line.startswith(prefix)]
    assert len(rows) == len(set(rows)) == sum(TAG in line for line in lines) == 19
    return rows


def canonical_rows(root, g, rows):
    records = [g["unique_json"](line) for line in rows]
    assert len({x["case"] for x in records}) == 19
    assert g["check_rows"](records.copy(), g["fixtures"](root), False, True) == 8
    assert sha("\n".join(rows).encode()) == NEW_MARKERS
    retained = [s for s, row in zip(rows, records, strict=True) if row["group"] != "target"]
    assert len(retained) == 11 and sha("\n".join(retained).encode()) == RETAINED_MARKERS
    return {"status":"PASS","rows":19,"correctedRows":8,"retainedRows":11,"oldDivergences":0,
            "canonicalMarkerSha256":NEW_MARKERS,"retainedMarkerSha256":RETAINED_MARKERS,
            "historicalActualOldMarkerSha256":OLD_MARKERS,"canonicalMarkerRows":rows}


def source_observation(root, stdout):
    g = frozen(root)
    lines = stdout.splitlines()
    totals = [line for line in lines if line.startswith("ℹ tests ")]
    assert len(totals) == 1 and re.fullmatch(r"ℹ tests [1-9][0-9]*", totals[0])
    assert not any(line.startswith("# tests ") for line in lines)
    total = int(totals[0].split()[-1])
    assert total >= SOURCE_FLOOR
    for name, count in (("suites",0),("pass",total),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        assert [line for line in lines if line.startswith("ℹ "+name+" ")] == [f"ℹ {name} {count}"]
    titles = g["TITLES"]
    pattern = re.compile(r"✔ (" + "|".join(re.escape(t) for t in titles) + r") \([0-9]+(?:\.[0-9]+)?ms\)")
    assert [m[1] for line in lines if (m := pattern.fullmatch(line))] == list(titles)
    assert sum(any(t in line for t in titles) for line in lines) == len(titles)
    assert "R114_MAPD_REQUIRED" not in stdout
    return {"reporter":"spec","aggregateTests":total,"aggregatePasses":total,"tests":4,"passed":4,
            "sourceFixtureSha256":SOURCE_SHA,**canonical_rows(root,g,marker_rows(stdout,TAG))}


def installed_observation(root, stdout, stderr, exitcode, executed):
    g = frozen(root)
    result = g["web"](root,stdout,stderr,exitcode,False,"installed",executed)
    assert result == {"tests":4,"passed":4,"failed":0,"rows":19,"divergences":0,"retained":11,
                      "markerSha256":NEW_MARKERS,"canonicalMarkerSha256":NEW_MARKERS,
                      "sourceFixtureSha256":SOURCE_SHA,"executedFixtureSha256":INSTALLED_SHA,
                      "literalReplacements":5,"route":"installed","reference":g["REFERENCE"]}
    lines = stdout.splitlines()
    assert lines.count("TAP version 13") == 1
    assert [line.removeprefix("# Subtest: ") for line in lines if line.startswith("# Subtest: ")] == list(g["TITLES"])
    assert exitcode == 0 and not stderr
    return {"schema":"tria-r114-mtl-mapd-installed-v1","reporter":"tap",**result,
            "corpusSha256":CORPUS_SHA,"frozenGuardSha256":FROZEN_GUARD_SHA,"inverseExact":True,
            "exit":0,"stderrBytes":0,"stderrSha256":sha(b""),"stdoutBytes":len(stdout.encode()),
            "stdoutSha256":sha(stdout.encode()),"actualStderrEmpty":True,"historicalOrigin":historical_origin(root),
            **canonical_rows(root,g,marker_rows(stdout,"# "+TAG))}


def measured_members(members):
    return {name: {"bytes":len(raw),"sha256":sha(raw)} for name,raw in members.items()}


def package_origin(root, archive, report):
    members = archive_inventory(archive,report)
    identity = current_origin(archive,report,members)
    binding = unique_json(members["wasm/BUILD_BINDING.json"])
    assert binding["mode"] == "fresh_build"
    for name,digest in PRODUCT_CURRENT.items():
        assert sha(regular(root/name)) == digest == binding["inputs"]["files"][name]
    return members,{"canonical":identity,"currentProductInputSha256":PRODUCT_CURRENT}


def installed_inventory(consumer, stage, members):
    actual_root = consumer / "node_modules/@tria-rs/web"
    assert actual_root.is_dir() and actual_root.resolve() == actual_root
    assert all(not p.is_symlink() for p in actual_root.rglob("*"))
    actual = {p.relative_to(actual_root).as_posix():regular(p) for p in actual_root.rglob("*") if p.is_file()}
    assert actual == members and all(regular(stage/n)==b for n,b in members.items())
    return measured_members(actual)


def actual_installed_evidence(root, evidence, fixture, reported, package_members, package_identity):
    assert evidence.is_dir() and not evidence.is_symlink()
    source = evidence / "source-r114-mtl-mapd.test.mjs"
    installed = evidence / "installed-r114-mtl-mapd.test.mjs"
    assert regular(source) == fixture and regular(installed) == transformed(fixture,root)
    assert regular(evidence / "r114-mtl-mapd.tsv") == corpus(root)
    assert unique_json(regular(evidence/"installed.command.json")) == COMMAND
    raw, err = (regular(evidence/name) for name in ("installed.stdout","installed.stderr"))
    assert regular(evidence/"installed.exit") == b"0\n"
    for phase in ("before","after"):
        assert unique_json(regular(evidence/f"installed-package-members-{phase}.json")) == measured_members(package_members)
    replay = installed_observation(root,raw.decode("utf8",errors="strict"),err.decode("utf8",errors="strict"),0,installed)
    replay["currentPackageOrigin"] = package_identity
    assert replay == unique_json(regular(evidence/"installed-receipt.json")) == reported
    return {"command":COMMAND,"exit":0,"stdoutBytes":len(raw),"stdoutSha256":sha(raw),
            "stderrBytes":len(err),"stderrSha256":sha(err),"actualRawTapReplayed":True,
            "sourceFixtureSha256":SOURCE_SHA,"installedFixtureSha256":INSTALLED_SHA,
            "corpusSha256":CORPUS_SHA,"literalInstalledMembersBeforeAfter":len(package_members)}


def join(source_log, report, archive, fixture, evidence, root=ROOT):
    fixture_bytes = regular(fixture)
    assert fixture_bytes == regular(root/FIXTURE)
    transformed(fixture_bytes,root)
    raw, report_raw = regular(source_log),regular(report)
    source = source_observation(root,raw.decode("utf8",errors="strict"))
    package_report = unique_json(report_raw)
    installed = package_report["mtlMapdWitness"]
    members, identity = package_origin(root,archive,package_report)
    actual = actual_installed_evidence(root,evidence,fixture_bytes,installed,members,identity)
    assert source["canonicalMarkerRows"] == installed["canonicalMarkerRows"]
    return {"schema":"tria-r114-mtl-mapd-ordinary-source-installed-v1","status":"PASS",
            "sourceLogSha256":sha(raw),"packageReportSha256":sha(report_raw),
            "source":source,"installed":installed,"installedRaw":actual,
            "literalCanonicalSourceInstalledEqual":True,"noRepeatedRuntime":True,
            "actualNewRows":19,"actualCorrectedRows":8,"actualRetainedRows":11}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source-log","package-report","archive","source-fixture","evidence"):
        p.add_argument("--"+name,type=Path,required=True)
    a = p.parse_args()
    print(json.dumps(join(a.source_log,a.package_report,a.archive,a.source_fixture,a.evidence),sort_keys=True))


if __name__ == "__main__":
    main()
