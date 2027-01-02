#!/usr/bin/env python3
"""Join actual R114 explicit orthographic camera fit witnesses in the existing npm consumer."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from r110_orbit_ordinary import (PACKAGE, archive_inventory, current_origin,
                                 emit, measure, read, sha, strict_json, write)

SCOPE = "actual SDK and candidate WASM under Node; CPU paths in both entries; no browser or physical GPU"
NAME = "r114-orthographic-fit.test.mjs"
SOURCE = "4f5faeb7cb47ccf28238a3df9952616ca59156b32ae169620b2aa45508fa803b"
INSTALLED = "abc419d1f569823f35bba21c555f1131a3814714b2a52bcacd4095fd9f73fdcd"
ENGINE = "f3982020999d142010d18ed65e73418527566a9205be783bba3f29894538349c"
OLD_MARKERS = "96171c0703400f7ffe8ca2aa67be3276fbac50cb7e323156b5b5671e9fea8f30"
NEW_MARKERS = "002209d686e9df6d1fcf1b00a7957cd7936939c43e027f504edaf84a71b40076"
TAG = "R114_ORTHOGRAPHIC_FIT "
REPLACEMENTS = (
    (b'"../src/index.ts"', b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
    (b'"../wasm/tria_wasm.js"', b'"@tria-rs/web/wasm/tria_wasm.js"'),
    (b'"../wasm/tria_wasm_gpu.js"', b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
    (b'"../wasm/tria_wasm_bg.wasm"', b'"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"'),
    (b'"../wasm/tria_wasm_gpu_bg.wasm"', b'"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"'),
)
ENTRIES = ("CPU", "GPU module")
KINDS = ("healthy", "fit", "atomic")
TITLES = [f"R114 {entry} {title}" for entry in ENTRIES for title in (
    "healthy historical fit and independent analytic orthographic projection",
    "explicit fit keeps symmetric and asymmetric authored projection",
    "explicit fit rejects invalid requests atomically and emptiness returns false",
)]
COMMAND = ["node", "--test", "--test-reporter=tap", NAME]
# Exact actual targeted OLD and current 6-row streams, including literal healthy controls.
HEALTHY_MARKERS = "1a120d28a3b4950f22ed977af34d8e6abf7c348b830071651bffb3b37eae5da1"


def transform(source):
    assert sha(source) == SOURCE
    installed = source
    for old, new in REPLACEMENTS:
        assert installed.count(old) == 1 and new not in installed
        installed = installed.replace(old, new, 1)
    assert sha(installed) == INSTALLED
    inverse = installed
    for old, new in reversed(REPLACEMENTS):
        assert inverse.count(new) == 1 and old not in inverse
        inverse = inverse.replace(new, old, 1)
    assert inverse == source
    return installed


def marker_bytes(rows):
    return ("\n".join(rows) + "\n").encode()


def expected(entry, kind, phase):
    if kind == "healthy":
        return {"entry":entry,"kind":kind,"legacyOrthographicRejected":True,
                "independentProjectedCorners":8,"selectedBounds":[[2,-3,5],[6,1,9]],
                "wholeBounds":[[-7,-3,-3],[6,6,9]],"hiddenIncluded":True,
                "resizeRetainsBounds":True,"perspectiveFit":True}
    if phase == "old":
        return {"entry":entry,"kind":kind,"capability":"absent","wrapper":"undefined",
                "native":"undefined","stateUnchanged":True}
    if kind == "fit":
        return {"entry":entry,"kind":kind,"capability":"present","selectedAndWhole":True,
                "symmetricAndAsymmetric":True,"projectedCorners":48,"orientation":True,
                "hiddenIncluded":True,"rawParity":True,"noSceneEdit":True}
    return {"entry":entry,"kind":kind,"capability":"present","emptyFalse":True,
            "malformedMargins":5,"staleDenied":True,"defaultParity":True,
            "perspectiveDenied":True,"stateUnchanged":True}


def marker_observation(lines, prefix):
    literal = [line.removeprefix(prefix + TAG) for line in lines if line.startswith(prefix + TAG)]
    assert len(literal) == len(set(literal)) == sum(TAG in line for line in lines) == 6
    assert sha(marker_bytes(literal)) == NEW_MARKERS
    old_rows, healthy = [], []
    corrected = retained = 0
    for raw, (entry, kind) in zip(literal, ((e,k) for e in ENTRIES for k in KINDS), strict=True):
        row = strict_json(raw)
        assert row == expected(entry, kind, "new")
        if kind == "healthy":
            assert row == expected(entry, kind, "old")
            healthy.append(raw)
            old_rows.append(raw)
            retained += 1
        else:
            old_rows.append(json.dumps(expected(entry, kind, "old"), separators=(",",":")))
            corrected += 1
    assert corrected == 4 and retained == 2
    assert sha(marker_bytes(healthy)) == HEALTHY_MARKERS
    assert sha(marker_bytes(old_rows)) == OLD_MARKERS
    return {"rawRows": literal, "markerSha256": NEW_MARKERS,
            "inverseOldMarkerSha256": OLD_MARKERS, "healthyMarkerSha256":HEALTHY_MARKERS,
            "correctedRows": corrected, "retainedRows": retained}


def source_observation(raw):
    lines = raw.decode("utf8", errors="strict").splitlines()
    totals = [line for line in lines if line.startswith("ℹ tests ")]
    assert len(totals) == 1 and re.fullmatch(r"ℹ tests [1-9][0-9]*", totals[0])
    total = int(totals[0].split()[-1])
    # Accepted R113 1277; R114 SDK six and asset four new cases.
    assert total >= 1277 + 6 + 4
    assert not any(line.startswith("# tests ") for line in lines)
    for name, value in {"pass":total,"suites":0,"fail":0,"cancelled":0,"skipped":0,"todo":0}.items():
        assert [line for line in lines if line.startswith("ℹ " + name + " ")] == [f"ℹ {name} {value}"]
    pattern = re.compile(r"✔ (" + "|".join(re.escape(t) for t in TITLES) + r") \([0-9]+(?:\.[0-9]+)?ms\)")
    assert [m[1] for line in lines if (m := pattern.fullmatch(line))] == TITLES
    assert sum(any(t in line for t in TITLES) for line in lines) == 6
    return {"reporter":"spec","aggregateTests":total,"aggregatePasses":total,
            "tests":6,"passed":6,"titles":TITLES,**marker_observation(lines,"")}


def tap_observation(raw, stderr, code):
    assert code == 0 and not stderr
    lines = raw.decode("utf8", errors="strict").splitlines()
    assert lines.count("TAP version 13") == 1
    assert [line for line in lines if re.fullmatch(r"1\.\.[0-9]+",line)] == ["1..6"]
    assert [line.removeprefix("# Subtest: ") for line in lines if line.startswith("# Subtest: ")] == TITLES
    actual = [(m[1],int(m[2]),m[3]) for line in lines if (m:=re.fullmatch(r"(ok|not ok) ([1-9][0-9]*) - (.+)",line))]
    assert actual == [("ok",i,title) for i,title in enumerate(TITLES,1)]
    for name,value in {"tests":6,"pass":6,"suites":0,"fail":0,"cancelled":0,"skipped":0,"todo":0}.items():
        assert [line for line in lines if line.startswith("# " + name + " ")] == [f"# {name} {value}"]
    return {"reporter":"tap","tests":6,"passed":6,"titles":TITLES,**marker_observation(lines,"# ")}


def origin_for(archive, report, members):
    origin = current_origin(archive,report,members)
    assert sha(read(PACKAGE/"src/engine.ts")) == ENGINE
    assert origin["sourceAndWasmMembers"]["src/engine.ts"]["sha256"] == ENGINE
    assert "dist/engine.js" in origin["compiledMembers"]
    assert b"fitOrthographic(nodeId?: NodeId, margin?: number): boolean;" in members["dist/engine.d.ts"]
    for stem in ("tria_wasm", "tria_wasm_gpu"):
        assert b"fit_orthographic_camera(id: number | null | undefined, margin: number): boolean;" in members["wasm/" + stem + ".d.ts"]
    return origin


def check_packed_orthographic_fit(stage, consumer, archive, report, evidence):
    evidence.mkdir(parents=True)
    members = archive_inventory(archive,report)
    origin = origin_for(archive,report,members)
    actual_root = consumer/"node_modules/@tria-rs/web"
    assert actual_root.is_dir() and actual_root.resolve() == actual_root
    assert all(not p.is_symlink() for p in actual_root.rglob("*"))
    actual = {str(p.relative_to(actual_root)):read(p) for p in actual_root.rglob("*") if p.is_file()}
    assert actual == members and all(read(stage/name)==data for name,data in members.items())
    source = read(stage/"test"/NAME)
    assert source == read(PACKAGE/"test"/NAME)
    installed = transform(source)
    write(consumer/NAME,installed)
    write(evidence/("source-"+NAME),source)
    write(evidence/("installed-"+NAME),installed)
    emit(evidence/"installed.command.json",COMMAND)
    try:
        result = subprocess.run(COMMAND,cwd=consumer,capture_output=True,check=False,timeout=300)
        code,stdout,stderr = result.returncode,result.stdout,result.stderr
    except subprocess.TimeoutExpired as exc:
        code,stdout,stderr = 124,exc.stdout or b"",exc.stderr or b""
    write(evidence/"installed.stdout",stdout)
    write(evidence/"installed.stderr",stderr)
    write(evidence/"installed.exit",f"{code}\n".encode())
    observed = tap_observation(stdout,stderr,code)
    assert {str(p.relative_to(actual_root)):read(p) for p in actual_root.rglob("*") if p.is_file()} == members
    assert all(not p.is_symlink() for p in actual_root.rglob("*"))
    value = {"schema":"tria-r114-orthographic-fit-ordinary-installed-v1","status":"PASS","scope":SCOPE,
             "origin":origin,"fixture":{"source":measure(source),"installed":measure(installed),
                                        "literalReplacements":6,"inverseExact":True},
             "installedBytesUnchanged":True,
             "run":{"exit":code,"stdout":measure(stdout),"stderr":measure(stderr),
                    "actualTapStdout":stdout.decode("utf8",errors="strict"),**observed}}
    emit(evidence/"installed-receipt.json",value)
    return value


def join(source_log, package_report, archive, evidence):
    raw_report = read(package_report)
    report = strict_json(raw_report)
    packed = report["orthographicFitWitness"]
    assert set(packed)=={"schema","status","scope","origin","fixture","run","installedBytesUnchanged"}
    assert packed["schema"]=="tria-r114-orthographic-fit-ordinary-installed-v1"
    assert packed["status"]=="PASS" and packed["scope"]==SCOPE and packed["installedBytesUnchanged"] is True
    assert strict_json(read(evidence/"installed-receipt.json")) == packed
    assert origin_for(archive,report,archive_inventory(archive,report)) == packed["origin"]
    source = read(PACKAGE/"test"/NAME)
    installed = transform(source)
    assert read(evidence/("source-"+NAME))==source and read(evidence/("installed-"+NAME))==installed
    assert packed["fixture"]=={"source":measure(source),"installed":measure(installed),"literalReplacements":6,"inverseExact":True}
    assert strict_json(read(evidence/"installed.command.json"))==COMMAND
    stdout,stderr = read(evidence/"installed.stdout"),read(evidence/"installed.stderr")
    assert read(evidence/"installed.exit")==b"0\n"
    observed = tap_observation(stdout,stderr,0)
    assert packed["run"]=={"exit":0,"stdout":measure(stdout),"stderr":measure(stderr),
                           "actualTapStdout":stdout.decode("utf8",errors="strict"),**observed}
    raw_source = read(source_log)
    source_observed = source_observation(raw_source)
    assert source_observed["titles"]==observed["titles"] and source_observed["rawRows"]==observed["rawRows"]
    return {"schema":"tria-r114-orthographic-fit-ordinary-source-installed-v1","status":"PASS","scope":SCOPE,
            "origin":packed["origin"],"sourceLog":measure(raw_source),"packageReport":measure(raw_report),
            "source":source_observed,"installed":observed,"installedRaw":{"stdout":measure(stdout),"stderr":measure(stderr)},
            "literalSourceInstalledEqual":True,"noRepeatedRuntime":True}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("source-log","package-report","archive","evidence"):
        p.add_argument("--"+name,required=True,type=Path)
    a=p.parse_args()
    print(json.dumps(join(a.source_log,a.package_report,a.archive,a.evidence),sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main()
