#!/usr/bin/env python3
"""Frozen R105 exact OLD/NEW authored linear direction proof; never reruns a test."""
from pathlib import Path
import argparse
import hashlib
import json
import re

SOURCE_SHA="a1970bd6e3fb925af994714ddc0e09f2b663d32482b01218795381b79ea3d1ab"
INSTALLED_SHA="10556fd4b5c738d469ee6e2183aeeeefef1c410ee5d8539e2945b09c677cabb2"
SOURCE_TYPE_SHA="69cb484ba74bc61c61d83ac6b899edb8f240a9f932076b07a0c50dce543385bf"
INSTALLED_TYPE_SHA="14a0c7a21779bd48bb1379ca7120a2d519de0b26384e376f477e4d1277c23163"
OLD_RAW_SHA="0faa3ad12ec213922e41b848a331041fda2bd79fd5e1ba881da2c8010b2ad765"
PREFIX="# R105_NODE_DIRECTION "
ENTRIES=("CPU","GPU-capable CPU")
CASES=("control","linear","extremes","denials")
TITLES=[entry+": R105 "+title for entry in ENTRIES for title in (
    "retained point normal and authored matrix controls expose lost direction",
    "linear unit direction through reflection hierarchy shear and translation",
    "finite extrema and nonzero singular forward direction",
    "checked direction transport owned output and malformed input denials")]
GOLD={"rgba":"03f221aa20aa3fbfc4ea1c509685ed8568e73072e7a8159393f1c8dcda06149b",
      "lostPointDifference":True,"normalDistinct":True,"matrixOracle":True,
      "hidden":True,"legacyPoints":True}
RUNTIME_REPLACEMENTS=[
    ("../src/index.ts","@tria-rs/web"),("../src/gpu.ts","@tria-rs/web/gpu"),
    ("../wasm/tria_wasm.js","@tria-rs/web/wasm/tria_wasm.js"),
    ("../wasm/tria_wasm_gpu.js","@tria-rs/web/wasm/tria_wasm_gpu.js"),
    ('new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)','new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    ('new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)','new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))')]
TYPE_REPLACEMENTS=RUNTIME_REPLACEMENTS[:2]
TYPE_EXPECTED=[(6,43,"localDirectionToWorld"),(7,43,"worldDirectionToLocal"),
               (8,44,"localDirectionToWorld"),(9,44,"worldDirectionToLocal")]

def sha(b):
    return hashlib.sha256(b).hexdigest()

def literal(value):
    return json.dumps(value,separators=(",",":"),ensure_ascii=False,allow_nan=False)

def strict_json(s):
    def pairs(items):
        result={}
        for k,v in items:
            assert k not in result,"duplicate JSON key"
            result[k]=v
        return result
    return json.loads(s,object_pairs_hook=pairs,parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))

def convert(source,replacements):
    for a,b in replacements:
        assert source.count(a)==1 and b not in source,("wrong replacement",a)
        source=source.replace(a,b)
    return source

def installed(source,types=False):
    assert sha(source)==(SOURCE_TYPE_SHA if types else SOURCE_SHA)
    rr=TYPE_REPLACEMENTS if types else RUNTIME_REPLACEMENTS
    data=convert(source.decode("utf-8"),rr).encode("utf-8")
    assert sha(data)==(INSTALLED_TYPE_SHA if types else INSTALLED_SHA)
    assert convert(data.decode("utf-8"),[(b,a) for a,b in reversed(rr)]).encode("utf-8")==source
    return data

def expected(phase):
    assert phase in ("old","new","green")
    old=phase=="old"
    rows=[]
    for entry in ENTRIES:
        for case in CASES:
            row={"entry":entry,"case":case,"gold":GOLD}
            if case=="control":
                pass
            elif old:
                row.update(case=case+"-absent",types=["undefined"]*4,
                           missingFacadeInvocations=2,unchanged=True)
            elif case=="linear":
                row.update(referenceCases=4,inverseRoundTrips=True,liveParentScale=True,
                           translationIndependent=True,ordinaryNormalRetained=True,
                           owned=True,completeFrame=True,noRenderQuery=True)
            elif case=="extremes":
                row.update(extremeInputs=3,maxTranslationDirection=True,failedPointInverseRetained=True,
                           forwardCollapseNonzero=True,collapsedZeroDenied=True,singularInverseDenied=True,
                           tinyForward=True,tinyInverseDenied=True,sceneUnchanged=True)
            else:
                row.update(invalidJsDirections=40,invalidJsIds=18,invalidJsRawCalls=0,
                           coercions=0,readOnce=True,malformedPackets=24,metadataReads=0,
                           foreignOffsetOwned=True,nativeInputDenials=10,staleDenials=2,
                           singularRawDenials=2,disposedRawCalls=0,disposedDuringRawReturn=2,
                           laterGetterReadsAfterDispose=0,unchanged=True,completeFrame=True)
            rows.append(row)
    return rows

def validate(stdout,stderr,rc,phase):
    old=phase=="old"
    assert rc==(1 if old else 0) and stderr==""
    lines=stdout.splitlines()
    assert lines.count("TAP version 13")==lines.count("1..8")==1
    assert [l.removeprefix("# Subtest: ") for l in lines if l.startswith("# Subtest: ")]==TITLES
    results=[(i,l) for i,l in enumerate(lines) if re.match(r"^(ok|not ok) [1-9][0-9]* - ",l)]
    want=[f"{'not ok' if old and i not in (1,5) else 'ok'} {i} - {title}" for i,title in enumerate(TITLES,1)]
    assert [l for i,l in results]==want
    for j,(i,l)in enumerate(results):
        tail=results[j+1][0] if j+1<len(results) else len(lines)
        block=lines[i:tail]
        issues=[x.strip()for x in block if x.strip().startswith(("error:","code:","failureType:","name:","operator:"))]
        if old and j not in (0,4):
            case=CASES[j%4]
            assert issues==["failureType: 'testCodeFailure'",
                            f"error: 'R105_NODE_DIRECTION_REQUIRED {case}'",
                            "code: 'ERR_ASSERTION'","name: 'AssertionError'","operator: 'fail'"]
            assert any("requireApi (" in x and "r105-node-direction.test.mjs:" in x for x in block)
        else:
            assert not issues
    assert [l for l in lines if l.startswith(("# tests ","# suites ","# pass ","# fail ","# cancelled ","# skipped ","# todo "))]==[
        "# tests 8","# suites 0",f"# pass {2 if old else 8}",f"# fail {6 if old else 0}",
        "# cancelled 0","# skipped 0","# todo 0"]
    raw=[l.removeprefix(PREFIX)for l in lines if l.startswith(PREFIX)]
    assert len(raw)==sum("R105_NODE_DIRECTION "in l for l in lines)==8
    rows=expected(phase)
    assert [strict_json(l)for l in raw]==rows
    assert raw==[literal(r)for r in rows],"literal marker drift"
    digest=sha("\n".join(raw).encode())
    assert sum("R105_NODE_DIRECTION_REQUIRED "in l for l in lines)==(6 if old else 0)
    if old:
        assert digest==OLD_RAW_SHA
    return {"phase":"old" if old else "new","tests":8,"passed":2 if old else 8,
            "requiredRed":6 if old else 0,"markerRows":8,"markerSha256":digest,
            "literalRows":raw,"sourceFixtureSha256":SOURCE_SHA,
            "installedFixtureSha256":INSTALLED_SHA}

def validate_types(stdout,stderr,rc,phase):
    old=phase=="old"
    assert (rc in (1,2) if old else rc==0) and stderr==""
    if not old:
        assert stdout==""
        return {"phase":"new","diagnostics":[]}
    rows=[]
    for l in stdout.splitlines():
        m=re.fullmatch(r".*r105-node-direction\.types\.ts\((\d+),(\d+)\): error TS(2339|2551): Property '(localDirectionToWorld|worldDirectionToLocal)' does not exist on type 'Scene'\.(.*)",l)
        assert m,l
        line,col,code,method,tail=m.groups()
        if code=="2339":
            assert tail=="",l
        else:
            # TypeScript may suggest the existing point/normal method; it is
            # still precisely the absent desired method, not a different error.
            suggestions={"localDirectionToWorld":("localToWorld","localNormalToWorld"),
                         "worldDirectionToLocal":("worldToLocal","worldNormalToLocal")}
            assert tail in tuple(f" Did you mean '{name}'?" for name in suggestions[method]),l
        rows.append((int(line),int(col),method,int(code)))
    assert [r[:3]for r in rows]==TYPE_EXPECTED
    return {"phase":"old","diagnostics":rows}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);sp=p.add_subparsers(dest="cmd",required=True)
    c=sp.add_parser("installed");c.add_argument("source",type=Path);c.add_argument("target",type=Path);c.add_argument("--types",action="store_true")
    for n in ("runtime","types"):
        q=sp.add_parser(n);q.add_argument("phase",choices=("old","new"));q.add_argument("stdout",type=Path);q.add_argument("stderr",type=Path);q.add_argument("exit",type=Path)
    a=p.parse_args()
    if a.cmd=="installed":
        a.target.write_bytes(installed(a.source.read_bytes(),a.types))
    else:
        fn=validate if a.cmd=="runtime"else validate_types
        print(json.dumps(fn(a.stdout.read_text(encoding="utf-8"),a.stderr.read_text(encoding="utf-8"),int(a.exit.read_text()),a.phase),sort_keys=True,separators=(",",":")))
