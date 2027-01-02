#!/usr/bin/env python3
"""Join actual R111 source/installed self-stop witnesses in the existing consumer."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from r110_orbit_ordinary import (ROOT, PACKAGE, archive_inventory, current_origin,
                                  emit, measure, read, sha, strict_json, write)

SCOPE = "actual SDK and tracked candidate WASM under Node synthetic EventTarget/RAF; no browser or physical GPU"
NAME = "r111-animation-self-stop.test.mjs"
SOURCE = "fde0840cd503e6d2542bbf340de9a5d1a5bb084f41e5e2b4fb80302e524ea0c9"
INSTALLED = "31a30b16a711f55f63bc01bf04c7807cdb66af2cc0529f8560e53597fae3db3b"
# Historical R111 isolated and ordinary receipts retain this exact source pin.
HISTORICAL_ENGINE = "9930e645609074575e8bca18e59ff612a83bcc8ba81bb09c96a12bb9623d08c7"
# Accepted R112 ordinary receipts retain their exact source pin too.
HISTORICAL_R112_ENGINE = "f94f6f5fbda2b1ee334b57d24339e6a07ad6b6e7ad98ec8e164e95e94dfda03a"
# Historical R113 receipts retain primitive admission ordering and its source pin.
HISTORICAL_R113_ENGINE = "34cff697551ebbf03bf4d4cc7e5939d3ef247e6b8f7db6b9a02d717b5a3fb65d"
# Current R114 adds only explicit orthographic fit alongside legacy fit.
CURRENT_ENGINE = "f3982020999d142010d18ed65e73418527566a9205be783bba3f29894538349c"
OLD_MARKERS = "7108bf2327d5ee2857c3291909bbf1e3958fa91fa0196a17f8f725c6bc1cb311"
NEW_MARKERS = "c8adf0b8b90106865230faaa03c2a5b37e46167d841300ba04a54b4aa1392a1d"
TAG = "R111_ANIMATION_SELF_STOP "
REPLACEMENTS = (
    (b'"../src/index.ts"', b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
    (b'"../wasm/tria_wasm_bg.wasm"', b'"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"'),
    (b'"../wasm/tria_wasm_gpu_bg.wasm"', b'"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"'),
)
ENTRIES = ("CPU", "GPU module")
KINDS = ("stop", "dispose", "replacement", "healthy-external-stop", "healthy-disposal-exception-freed")
TITLES = [f"R111 {entry} {title}" for entry in ENTRIES for title in (
    "self-stop stop prevents stale draw",
    "self-stop dispose prevents stale draw",
    "self-stop replacement prevents stale draw",
    "healthy ordered draw, independent owner and external stop",
    "healthy callback disposal, exception and preframe freed renderer",
)]
COMMAND = ["node", "--test", "--test-reporter=tap", NAME]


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
    literal = [line.removeprefix(prefix+TAG) for line in lines if line.startswith(prefix+TAG)]
    assert len(literal) == len(set(literal)) == sum(TAG in line for line in lines) == 10
    assert sha(marker_bytes(literal)) == NEW_MARKERS
    old_rows = []
    corrected = retained = 0
    for raw, (entry, kind) in zip(literal, ((e,k) for e in ENTRIES for k in KINDS)):
        row = strict_json(raw)
        assert row["entry"] == entry and row["kind"] == kind
        if kind.startswith("healthy"):
            old_rows.append(raw); retained += 1
        else:
            # Inverse exact historical OLD transition only: stopped renderer
            # got its second state read and stale draw once, not any other change.
            assert set(row) == {"entry","kind","first","second","final"}
            for key in ("first","second","final"):
                snapshot = row[key]
                assert snapshot["old"] == [1,0] and snapshot["oldRunning"] is False
                assert snapshot["trace"][:3] == ["old:state","update","old:callback"]
                assert "old:draw" not in snapshot["trace"]
                snapshot["trace"][3:3] = ["old:state","old:draw"]
                snapshot["old"] = [2,1]
            old_rows.append(json.dumps(row, separators=(",",":"), ensure_ascii=False))
            corrected += 1
    assert corrected == 6 and retained == 4
    assert sha(marker_bytes(old_rows)) == OLD_MARKERS
    return {"rawRows": literal,"markerSha256": NEW_MARKERS,"inverseOldMarkerSha256": OLD_MARKERS,
            "correctedRows": corrected,"retainedRows": retained}


def source_observation(raw):
    lines = raw.decode("utf8", errors="strict").splitlines()
    totals = [line for line in lines if line.startswith("ℹ tests ")]
    assert len(totals) == 1 and re.fullmatch(r"ℹ tests [1-9][0-9]*",totals[0])
    total = int(totals[0].split()[-1])
    assert total >= 1240 + 10 + 4
    for name, value in {"pass":total,"suites":0,"fail":0,"cancelled":0,"skipped":0,"todo":0}.items():
        assert [line for line in lines if line.startswith("ℹ "+name+" ")] == [f"ℹ {name} {value}"]
    pattern = re.compile(r"✔ ("+"|".join(re.escape(t) for t in TITLES)+r") \([0-9]+(?:\.[0-9]+)?ms\)")
    assert [m[1] for line in lines if (m:=pattern.fullmatch(line))] == TITLES
    assert sum(any(t in line for t in TITLES) for line in lines) == 10
    return {"reporter":"spec","aggregateTests":total,"aggregatePasses":total,
            "tests":10,"passed":10,"titles":TITLES,**marker_observation(lines,"")}


def tap_observation(raw, stderr, code):
    assert code == 0 and not stderr
    lines = raw.decode("utf8", errors="strict").splitlines()
    assert lines.count("TAP version 13") == 1
    assert [line for line in lines if re.fullmatch(r"1\.\.[0-9]+",line)] == ["1..10"]
    assert [line.removeprefix("# Subtest: ") for line in lines if line.startswith("# Subtest: ")] == TITLES
    actual = [(m[1],int(m[2]),m[3]) for line in lines if (m:=re.fullmatch(r"(ok|not ok) ([1-9][0-9]*) - (.+)",line))]
    assert actual == [("ok",i,title) for i,title in enumerate(TITLES,1)]
    for name,value in {"tests":10,"pass":10,"suites":0,"fail":0,"cancelled":0,"skipped":0,"todo":0}.items():
        assert [line for line in lines if line.startswith("# "+name+" ")] == [f"# {name} {value}"]
    return {"reporter":"tap","tests":10,"passed":10,"titles":TITLES,**marker_observation(lines,"# ")}


def origin_for(archive, report, members):
    # Reuse the audited canonical origin verifier on the same existing package;
    # current candidate source+WASM and all compiled output inventory must match.
    origin = current_origin(archive,report,members)
    assert sha(read(PACKAGE/"src/engine.ts")) == CURRENT_ENGINE
    assert origin["sourceAndWasmMembers"]["src/engine.ts"]["sha256"] == CURRENT_ENGINE
    assert "dist/engine.js" in origin["compiledMembers"]
    return origin


def check_packed_animation(stage, consumer, archive, report, evidence):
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
    value = {"schema":"tria-r111-animation-ordinary-installed-v1","status":"PASS","scope":SCOPE,
             "origin":origin,"fixture":{"source":measure(source),"installed":measure(installed),
                                        "literalReplacements":4,"inverseExact":True},
             "run":{"exit":code,"stdout":measure(stdout),"stderr":measure(stderr),
                    "actualTapStdout":stdout.decode("utf8",errors="strict"),**observed}}
    emit(evidence/"installed-receipt.json",value)
    return value


def join(source_log, package_report, archive, evidence):
    raw_report = read(package_report)
    report = strict_json(raw_report)
    packed = report["animationSelfStopWitness"]
    assert set(packed)=={"schema","status","scope","origin","fixture","run"}
    assert packed["schema"]=="tria-r111-animation-ordinary-installed-v1"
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
    return {"schema":"tria-r111-animation-ordinary-source-installed-v1","status":"PASS","scope":SCOPE,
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
