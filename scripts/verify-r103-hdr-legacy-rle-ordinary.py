#!/usr/bin/env python3
"""Join one actual aggregate SDK source log with the real installed HDR receipt."""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "scripts/verify-r103-hdr-legacy-rle.py"
GUARD_SHA = "e0ac2e601b1e9fe6e6c99223b7017dee78384362d57136902a3815827b0672a2"
GREEN = "7bff1efb141973c4a82befb739e5d9fdca798fc942e7bdd9255588c3f84381ee"
OLD = "3f4805add2d14c29bb1014fad96e674785d7bab10839b84fc3646b7feb1388b7"
sha = lambda data: hashlib.sha256(data).hexdigest()


def source_observation(stdout, guard):
    # Do not manufacture scoped TAP. Admit the whole successful source reporter,
    # exact literal own result titles, and complete unchanged marker payloads.
    lines = stdout.splitlines()
    spec = [line for line in lines if line.startswith("ℹ tests ")]
    tap = [line for line in lines if line.startswith("# tests ")]
    assert len(spec) + len(tap) == 1
    prefix = "ℹ " if spec else "# "
    title = (spec or tap)[0]
    assert re.fullmatch(re.escape(prefix) + r"tests [1-9][0-9]*", title)
    total = int(title.split()[-1])
    assert total >= 10
    for k, count in (("suites",0),("pass",total),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        assert [line for line in lines if line.startswith(prefix+k+" ")] == [f"{prefix}{k} {count}"], k
    titles = [f"{entry}: R103 {name}" for entry in guard["ENTRIES"] for name in guard["WEB_TITLES"]]
    assert len(titles)==len(set(titles))==10
    own = "|".join(re.escape(t) for t in titles)
    if spec:
        pattern = re.compile(r"✔ ("+own+r") \([0-9]+(?:\.[0-9]+)?ms\)")
        cases = [match[1] for line in lines if (match := pattern.fullmatch(line))]
    else:
        assert lines.count("TAP version 13")==lines.count(f"1..{total}")==1
        pattern = re.compile(r"ok [1-9][0-9]* - ("+own+r")")
        cases = [match[1] for line in lines if (match := pattern.fullmatch(line))]
        assert [line.removeprefix("# Subtest: ") for line in lines if line.startswith("# Subtest: ") and line.removeprefix("# Subtest: ") in titles]==titles
    assert cases==titles
    marker_prefix = "R103_HDR_WEB " if spec else "# R103_HDR_WEB "
    raw = [line.removeprefix(marker_prefix) for line in lines if line.startswith(marker_prefix)]
    assert len(raw)==32 and sum("R103_HDR_WEB" in line for line in lines)==32
    assert sha("\n".join(raw).encode())==GREEN
    markers = [guard["parsed"](row, True) for row in raw]
    inverse = []
    for r, (entry, kind) in zip(markers, ((e,k) for e in guard["ENTRIES"] for k in guard["WEB_KINDS"])):
        assert (r["entry"],r["kind"])==(entry,kind)
        p = dict(r)
        p.update(guard["OLD_WEB_ACTUALS"][kind])
        inverse.append(guard["literal"](p))
    assert sha("\n".join(inverse).encode())==OLD==guard["OLD_WEB_SHA"]
    return {"reporter":"spec" if spec else "tap","aggregateTests":total,"aggregatePasses":total,
            "tests":10,"passes":10,"markerRows":32,"markerSha256":GREEN,
            "inverseOldMarkerSha256":OLD,"sourceFixtureSha256":guard["SOURCE_SHA"],
            "markers":markers}


def join(source_log, report, fixture):
    assert sha(GUARD.read_bytes())==GUARD_SHA
    guard = runpy.run_path(str(GUARD))
    assert sha(fixture.read_bytes())==guard["SOURCE_SHA"]
    source = source_observation(source_log.read_text(encoding="utf-8"), guard)
    packed = json.loads(report.read_text(encoding="utf-8"))["hdrLegacyRleWitness"]
    expected = {"sourceFixtureSha256":guard["SOURCE_SHA"],"installedFixtureSha256":guard["INSTALLED_SHA"],
                "literalReplacements":4,"inverseExact":True,"mode":"green","passed":10,"failed":0,
                "markerRows":32,"markerSha256":GREEN,"inverseOldMarkerSha256":OLD,
                "actualStderrEmpty":True,"markers":source["markers"]}
    assert packed==expected
    assert source["markerSha256"]==packed["markerSha256"]
    return {"schema":"tria-r103-hdr-legacy-rle-ordinary-source-installed-v1",
            "source":source,"installed":packed,"sourceLogSha256":sha(source_log.read_bytes()),
            "packageReportSha256":sha(report.read_bytes()),
            "sourceInstalledMarkerDigestExact":True,"sourceInstalledMarkerRowsExact":True,
            "noRepeatedRuntime":True}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("source-log","package-report","source-fixture"):
        parser.add_argument("--"+argument,type=Path,required=True)
    args = parser.parse_args()
    print(json.dumps(join(args.source_log,args.package_report,args.source_fixture),
                     sort_keys=True,separators=(",",":")))
