#!/usr/bin/env python3
"""Join actual R113 legacy primitive placement admission witnesses in the existing npm consumer."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from r110_orbit_ordinary import (PACKAGE, archive_inventory, current_origin,
                                 emit, measure, read, sha, strict_json, write)

SCOPE = "actual SDK and candidate WASM under Node controlled EventTarget; no browser or physical GPU"
NAME = "r113-primitive-admission.test.mjs"
SOURCE = "f5a779bb2e5bbe5bb5f1648f6fdab33633a2f5f526f94028002c6bcf9be41db2"
INSTALLED = "4547cd72386153a5c8ab697146186b12b6b6450f4c6b893694b6861ddcd28e49"
HISTORICAL_ENGINE = "34cff697551ebbf03bf4d4cc7e5939d3ef247e6b8f7db6b9a02d717b5a3fb65d"
CURRENT_ENGINE = "f3982020999d142010d18ed65e73418527566a9205be783bba3f29894538349c"
OLD_MARKERS = "fb365925ccb3edabbebb71e4ccfde7e78f3ce6c245a4bb032bdd833c47e827da"
NEW_MARKERS = "c31e848c86dd6c02a220f6dc5066e59e16e23e739bee70a36b0ebe76955ff0d7"
TAG = "R113_PRIMITIVE_ADMISSION "
REPLACEMENTS = (
    (b'"../src/index.ts"', b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
    (b'"../wasm/tria_wasm_bg.wasm"', b'"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"'),
    (b'"../wasm/tria_wasm_gpu_bg.wasm"', b'"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"'),
)
ENTRIES = ("CPU", "GPU module")
KINDS = ("healthy-valid", "healthy-structural", "position", "scale")
TITLES = [f"R113 {entry} {title}" for entry in ENTRIES for title in (
    "healthy valid positional, typed and NodeOptions placement sharing",
    "healthy structural rejected placement retains public geometry IDs",
    "rejected legacy position must not allocate cached geometry",
    "rejected legacy typed scale must not allocate cached geometry",
)]
COMMAND = ["node", "--test", "--test-reporter=tap", NAME]

# Literal actual OLD source/installed and healthy rows; each targeted legacy
# validation error formerly interned sphere, exchanging public next IDs.
HEALTHY_MARKERS = "9d44a50cd8d1a8d09445f1c38204044563b669ec9794e7ccafde07ef1fe18dbe"
OLD_ACTUAL = [2,1]
CURRENT_ACTUAL = [1,2]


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


def marker_observation(lines, prefix):
    literal = [line.removeprefix(prefix + TAG) for line in lines if line.startswith(prefix + TAG)]
    assert len(literal) == len(set(literal)) == sum(TAG in line for line in lines) == 8
    assert sha(marker_bytes(literal)) == NEW_MARKERS
    old_rows, healthy = [], []
    corrected = retained = 0
    for raw, (entry, kind) in zip(literal, ((e,k) for e in ENTRIES for k in KINDS), strict=True):
        row = strict_json(raw)
        assert row["entry"] == entry and row["kind"] == kind
        if kind == "healthy-valid":
            assert row == {"entry":entry,"kind":kind,"shapes":[[0]]*5,"next":1,
                           "positions":[[0,0,0],[2,3,4],[1,2,3],[0,0,0],[1,2,3]],
                           "sizes":[[1,1,1],[2,3,4],[3,3,3],[2,2,2],[3,3,3]]}
            healthy.append(raw)
            old_rows.append(raw)
            retained += 1
            continue
        assert row == {"entry":entry,"kind":kind,"actual":CURRENT_ACTUAL,"reference":[1,2]}
        if kind == "healthy-structural":
            healthy.append(raw)
            old_rows.append(raw)
            retained += 1
            continue
        row["actual"] = OLD_ACTUAL
        old_rows.append(json.dumps(row, separators=(",",":"), ensure_ascii=False))
        corrected += 1
    assert corrected == 4 and retained == 4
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
    # Accepted R112 1266; R113 SDK eight and asset three new cases.
    assert total >= 1266 + 8 + 3
    assert not any(line.startswith("# tests ") for line in lines)
    for name, value in {"pass":total,"suites":0,"fail":0,"cancelled":0,"skipped":0,"todo":0}.items():
        assert [line for line in lines if line.startswith("ℹ " + name + " ")] == [f"ℹ {name} {value}"]
    pattern = re.compile(r"✔ (" + "|".join(re.escape(t) for t in TITLES) + r") \([0-9]+(?:\.[0-9]+)?ms\)")
    assert [m[1] for line in lines if (m := pattern.fullmatch(line))] == TITLES
    assert sum(any(t in line for t in TITLES) for line in lines) == 8
    return {"reporter":"spec","aggregateTests":total,"aggregatePasses":total,
            "tests":8,"passed":8,"titles":TITLES,**marker_observation(lines,"")}


def tap_observation(raw, stderr, code):
    assert code == 0 and not stderr
    lines = raw.decode("utf8", errors="strict").splitlines()
    assert lines.count("TAP version 13") == 1
    assert [line for line in lines if re.fullmatch(r"1\.\.[0-9]+",line)] == ["1..8"]
    assert [line.removeprefix("# Subtest: ") for line in lines if line.startswith("# Subtest: ")] == TITLES
    actual = [(m[1],int(m[2]),m[3]) for line in lines if (m:=re.fullmatch(r"(ok|not ok) ([1-9][0-9]*) - (.+)",line))]
    assert actual == [("ok",i,title) for i,title in enumerate(TITLES,1)]
    for name,value in {"tests":8,"pass":8,"suites":0,"fail":0,"cancelled":0,"skipped":0,"todo":0}.items():
        assert [line for line in lines if line.startswith("# " + name + " ")] == [f"# {name} {value}"]
    return {"reporter":"tap","tests":8,"passed":8,"titles":TITLES,**marker_observation(lines,"# ")}


def origin_for(archive, report, members):
    origin = current_origin(archive,report,members)
    assert sha(read(PACKAGE/"src/engine.ts")) == CURRENT_ENGINE
    assert origin["sourceAndWasmMembers"]["src/engine.ts"]["sha256"] == CURRENT_ENGINE
    assert "dist/engine.js" in origin["compiledMembers"]
    return origin


def check_packed_primitive_admission(stage, consumer, archive, report, evidence):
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
    value = {"schema":"tria-r113-primitive-admission-ordinary-installed-v1","status":"PASS","scope":SCOPE,
             "origin":origin,"fixture":{"source":measure(source),"installed":measure(installed),
                                        "literalReplacements":4,"inverseExact":True},
             "run":{"exit":code,"stdout":measure(stdout),"stderr":measure(stderr),
                    "actualTapStdout":stdout.decode("utf8",errors="strict"),**observed}}
    emit(evidence/"installed-receipt.json",value)
    return value


def join(source_log, package_report, archive, evidence):
    raw_report = read(package_report)
    report = strict_json(raw_report)
    packed = report["primitivePlacementAdmissionWitness"]
    assert set(packed)=={"schema","status","scope","origin","fixture","run"}
    assert packed["schema"]=="tria-r113-primitive-admission-ordinary-installed-v1"
    assert packed["status"]=="PASS" and packed["scope"]==SCOPE
    assert strict_json(read(evidence/"installed-receipt.json")) == packed
    assert origin_for(archive,report,archive_inventory(archive,report)) == packed["origin"]
    source = read(PACKAGE/"test"/NAME)
    installed = transform(source)
    assert read(evidence/("source-"+NAME))==source and read(evidence/("installed-"+NAME))==installed
    assert packed["fixture"]=={"source":measure(source),"installed":measure(installed),"literalReplacements":4,"inverseExact":True}
    assert strict_json(read(evidence/"installed.command.json"))==COMMAND
    stdout,stderr = read(evidence/"installed.stdout"),read(evidence/"installed.stderr")
    assert read(evidence/"installed.exit")==b"0\n"
    observed = tap_observation(stdout,stderr,0)
    assert packed["run"]=={"exit":0,"stdout":measure(stdout),"stderr":measure(stderr),
                           "actualTapStdout":stdout.decode("utf8",errors="strict"),**observed}
    raw_source = read(source_log)
    source_observed = source_observation(raw_source)
    assert source_observed["titles"]==observed["titles"] and source_observed["rawRows"]==observed["rawRows"]
    return {"schema":"tria-r113-primitive-admission-ordinary-source-installed-v1","status":"PASS","scope":SCOPE,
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
