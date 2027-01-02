#!/usr/bin/env python3
"""Pure observer of actual R114 standalone TAP. Never invokes runtime."""
import hashlib
import json
from pathlib import Path
import re
import sys

TAG="# R114_ORTHOGRAPHIC_FIT "
ENTRIES=("CPU","GPU module")
KINDS=("healthy","fit","atomic")
TITLES=("healthy historical fit and independent analytic orthographic projection",
        "explicit fit keeps symmetric and asymmetric authored projection",
        "explicit fit rejects invalid requests atomically and emptiness returns false")
EXPECTED_OLD_SHA="94723bcbd0bf2ceb5e2c613db95b504699abfb1c044402d2c47a207ab7bac1f1"
def digest(b): return hashlib.sha256(b).hexdigest()
def literal(rows): return ("\n".join(rows)+"\n").encode()
def expected(entry,kind,phase):
    if kind=="healthy":
        return {"entry":entry,"kind":kind,"legacyOrthographicRejected":True,
            "independentProjectedCorners":8,"selectedBounds":[[2,-3,5],[6,1,9]],
            "wholeBounds":[[-7,-3,-3],[6,6,9]],"hiddenIncluded":True,
            "resizeRetainsBounds":True,"perspectiveFit":True}
    if phase=="old":
        return {"entry":entry,"kind":kind,"capability":"absent","wrapper":"undefined",
            "native":"undefined","stateUnchanged":True}
    if kind=="fit":
        return {"entry":entry,"kind":kind,"capability":"present","selectedAndWhole":True,
            "symmetricAndAsymmetric":True,"projectedCorners":48,"orientation":True,
            "hiddenIncluded":True,"rawParity":True,"noSceneEdit":True}
    return {"entry":entry,"kind":kind,"capability":"present","emptyFalse":True,
        "malformedMargins":5,"staleDenied":True,"defaultParity":True,
        "perspectiveDenied":True,"stateUnchanged":True}

def verify(raw,stderr,code,phase):
    assert phase in ("old","new")
    assert not stderr and code==(1 if phase=="old" else 0)
    lines=raw.decode("utf-8",errors="strict").splitlines()
    assert lines[0]=="TAP version 13"
    assert [x for x in lines if re.fullmatch(r"\d+\.\.\d+",x)]==["1..6"]
    good=2 if phase=="old" else 6
    for key,value in {"tests":6,"suites":0,"pass":good,"fail":6-good,"cancelled":0,"skipped":0,"todo":0}.items():
        assert [x for x in lines if x.startswith("# "+key+" ")]==[f"# {key} {value}"]
    cases=[(e,k,title) for e in ENTRIES for k,title in zip(KINDS,TITLES,strict=True)]
    titles=[f"R114 {e} {title}" for e,_,title in cases]
    assert [x.removeprefix("# Subtest: ") for x in lines if x.startswith("# Subtest: ")]==titles
    expected_results=[f"{'not ok' if phase=='old' and kind!='healthy' else 'ok'} {i} - {title}"
       for i,((_,kind,_),title) in enumerate(zip(cases,titles,strict=True),1)]
    assert [x for x in lines if re.match(r"(?:not )?ok \d+ - ",x)]==expected_results
    assert [x.strip() for x in lines if "R114_ORTHOGRAPHIC_FIT_REQUIRED" in x]==(
        ["error: 'R114_ORTHOGRAPHIC_FIT_REQUIRED'"]*4 if phase=="old" else [])
    assert sum(x.strip()=="code: 'ERR_ASSERTION'" for x in lines)==6-good
    assert sum(x.strip()=="name: 'AssertionError'" for x in lines)==6-good
    assert sum(x.strip()=="operator: 'fail'" for x in lines)==6-good
    actual=[x.removeprefix(TAG) for x in lines if x.startswith(TAG)]
    assert len(actual)==len(set(actual))==sum("R114_ORTHOGRAPHIC_FIT {" in x for x in lines)==6
    want=[json.dumps(expected(e,k,phase),separators=(",",":")) for e,k,_ in cases]
    assert actual==want, "all complete literal rows must be correct"
    healthy=[x for x,(_,k,_) in zip(actual,cases,strict=True) if k=="healthy"]
    old=[json.dumps(expected(e,k,"old"),separators=(",",":")) for e,k,_ in cases]
    return {"phase":phase,"exit":code,"tests":6,"pass":good,"fail":6-good,
            "actualRawSha256":digest(raw),"actualRawBytes":len(raw),"stderrBytes":len(stderr),
            "markerSha256":digest(literal(actual)),"healthyMarkerSha256":digest(literal(healthy)),
            "oldExpectedMarkerSha256":digest(literal(old)),
            "healthy":2,"target":4,"literalRows":actual}
if __name__=="__main__":
    phase,stdout,stderr,exit_file=sys.argv[1:]
    result=verify(Path(stdout).read_bytes(),Path(stderr).read_bytes(),int(Path(exit_file).read_text()),phase)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
