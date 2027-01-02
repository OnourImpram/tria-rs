#!/usr/bin/env python3
"""Join actual R112 perspective camera witnesses in the existing npm consumer."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from r110_orbit_ordinary import (PACKAGE, archive_inventory, current_origin,
                                 emit, measure, read, sha, strict_json, write)

SCOPE = "actual SDK and candidate WASM under Node controlled EventTarget; no browser or physical GPU"
NAME = "r112-perspective-snapshot.test.mjs"
SOURCE = "0f13f72d3adde6a4df4bad49d38c325cacec3b8576f6481be4f8ee3d55b29c71"
INSTALLED = "7429baf9bf860d9ef23e71d8c14fc7f4cd22839c75429f764834ca7deb96bbd6"
# Accepted R112 isolated and ordinary receipts retain their exact historical source pin.
HISTORICAL_ENGINE = "f94f6f5fbda2b1ee334b57d24339e6a07ad6b6e7ad98ec8e164e95e94dfda03a"
HISTORICAL_R113_ENGINE = "34cff697551ebbf03bf4d4cc7e5939d3ef247e6b8f7db6b9a02d717b5a3fb65d"
CURRENT_ENGINE = "f3982020999d142010d18ed65e73418527566a9205be783bba3f29894538349c"
OLD_MARKERS = "20679f17120cd1efa04333f6852adfd05fdd2ae3a539d7141ba5eef282e22e1f"
NEW_MARKERS = "501ee4f45fa8a4d7b2c06bdbde692572306092a2082740df86ce2176518ab678"
TAG = "R112_PERSPECTIVE_SNAPSHOT "
REPLACEMENTS = (
    (b'"../src/index.ts"', b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
    (b'"../wasm/tria_wasm_bg.wasm"', b'"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"'),
    (b'"../wasm/tria_wasm_gpu_bg.wasm"', b'"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"'),
)
ENTRIES = ("CPU", "GPU module")
KINDS = ("healthy", "getter", "iterator")
TITLES = [f"R112 {entry} {title}" for entry in ENTRIES for title in (
    "healthy plain perspective and rejection atomicity",
    "perspective uses admitted indexed tuples not a second getter read",
    "perspective validates and uses one indexed tuple representation",
)]
COMMAND = ["node", "--test", "--test-reporter=tap", NAME]

# Exact observed OLD native camera snapshot, common to all four targeted
# getter/iterator rows. The distinct current reference remains unchanged.
OLD_ACTUAL = {'pose': {'eye': [4, 3, 9], 'target': [1, 1, 0], 'fovY': 0.8999999761581421, 'near': 0.25, 'far': 50}, 'up': [1, 0, 0], 'screen': {'x': 53.41187286376953, 'y': 40.89968490600586, 'depth': 0.9801042079925537, 'visible': True}, 'matrices': [0, 1.9685609340667725, -0.31098127365112305, -0.30942636728286743, -1.5156455039978027, -0.13895724713802338, -0.20732085406780243, -0.20628423988819122, 0.3368101119995117, -0.6253076195716858, -0.9329438209533691, -0.9282791018486023, 1.5156457424163818, -1.8296040296554565, 10.011126518249512, 10.21107006072998], 'ids': []}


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
    assert len(literal) == len(set(literal)) == sum(TAG in line for line in lines) == 6
    assert sha(marker_bytes(literal)) == NEW_MARKERS
    old_rows = []
    corrected = retained = 0
    for raw, (entry, kind) in zip(literal, ((e,k) for e in ENTRIES for k in KINDS), strict=True):
        row = strict_json(raw)
        assert row["entry"] == entry and row["kind"] == kind
        if kind == "healthy":
            assert row["invalid"] == 4 and row["orthoReturn"] is True and row["orbitActive"] is True
            old_rows.append(raw)
            retained += 1
            continue
        assert row["actual"] == row["expected"] and row["actual"] != OLD_ACTUAL
        if kind == "getter":
            assert set(row) == {"entry", "kind", "reads", "expected", "actual"}
            assert row["reads"] == [[1,1,1],[1,1,1],[1,1,1]]
            row["reads"] = [[2,2,2],[2,2,2],[2,2,2]]
        else:
            assert set(row) == {"entry", "kind", "calls", "expected", "actual"}
            assert row["calls"] == []
            row["calls"] = ["eye", "target", "up"]
        row["actual"] = OLD_ACTUAL
        old_rows.append(json.dumps(row, separators=(",", ":"), ensure_ascii=False))
        corrected += 1
    assert corrected == 4 and retained == 2
    assert sha(marker_bytes(old_rows)) == OLD_MARKERS
    return {"rawRows": literal, "markerSha256": NEW_MARKERS, "inverseOldMarkerSha256": OLD_MARKERS,
            "correctedRows": corrected, "retainedRows": retained}


def source_observation(raw):
    lines = raw.decode("utf8", errors="strict").splitlines()
    totals = [line for line in lines if line.startswith("ℹ tests ")]
    assert len(totals) == 1 and re.fullmatch(r"ℹ tests [1-9][0-9]*", totals[0])
    total = int(totals[0].split()[-1])
    # R111 1254 retained; R112 perspective6 and STL6 newly discovered.
    assert total >= 1254 + 6 + 6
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
    assert sha(read(PACKAGE/"src/engine.ts")) == CURRENT_ENGINE
    assert origin["sourceAndWasmMembers"]["src/engine.ts"]["sha256"] == CURRENT_ENGINE
    assert "dist/engine.js" in origin["compiledMembers"]
    return origin


def check_packed_perspective(stage, consumer, archive, report, evidence):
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
    value = {"schema":"tria-r112-perspective-ordinary-installed-v1","status":"PASS","scope":SCOPE,
             "origin":origin,"fixture":{"source":measure(source),"installed":measure(installed),
                                        "literalReplacements":4,"inverseExact":True},
             "run":{"exit":code,"stdout":measure(stdout),"stderr":measure(stderr),
                    "actualTapStdout":stdout.decode("utf8",errors="strict"),**observed}}
    emit(evidence/"installed-receipt.json",value)
    return value


def join(source_log, package_report, archive, evidence):
    raw_report = read(package_report)
    report = strict_json(raw_report)
    packed = report["perspectiveSnapshotWitness"]
    assert set(packed)=={"schema","status","scope","origin","fixture","run"}
    assert packed["schema"]=="tria-r112-perspective-ordinary-installed-v1"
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
    return {"schema":"tria-r112-perspective-ordinary-source-installed-v1","status":"PASS","scope":SCOPE,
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
