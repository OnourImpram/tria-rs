#!/usr/bin/env python3
"""R106 frozen OLD-only and future NEW selected-local-TRS batch proof; no test replay."""
from pathlib import Path
import argparse
import hashlib
import json
import re

SOURCE_SHA="85ce18f92db1d5656f35f4cf6cfc6319f3b14aea40492d430694fe13be5a8777"
INSTALLED_SHA="5526a9f5c7161c7b029c68b73d29f8b9c0d63e0de89406ce8e085c9d4cde0478"
SOURCE_TYPE_SHA="e39b5e3b8037703ddb4a1e7869361276a705ab889c5a90e5d6d4a0758b3ec48d"
INSTALLED_TYPE_SHA="132e891f305dd0791497bba90ad1af75008df8e22256510c76c84091033703ae"
NATIVE_SOURCE_SHA="fc1cf16b79f50ed9b26e09660090929bcd7fa6f1568bd3338a7b61c62b1c2f8a"
OLD_RAW_SHA="1840c1ae860ff6c234f0af667c4ee6ff91dd017695c60a270314823f0046f088"
PREFIX="# R106_TRANSFORM_BATCH "
ENTRIES=("CPU","GPU-capable CPU")
CASES=("control","local-only-control","ordered","bounded","denials")
TITLE_SUFFIXES=(
    "retained authored local values packed edit round trip and point frame",
    "retained local values remain legal beneath invalid authored world",
    "selected local transform batch order duplicate identity and owned restore",
    "bounded sparse authored selection through invalid world and stale records",
    "strict input liveness and exact owned uint32 packet transport",
)
TITLES=[entry+": R106 "+title for entry in ENTRIES for title in TITLE_SUFFIXES]
GOLD={"zeroId":True,"signedZero":True,"nonunitQuaternion":True,"negativeScale":True,
      "zeroScale":True,"hiddenChild":True,"roundTrip":True,
      "rgba":"03f221aa20aa3fbfc4ea1c509685ed8568e73072e7a8159393f1c8dcda06149b"}
LOCAL_WORDS=[2147483648,1077936128,1082130432,0,0,0,1073741824,1073741824,1065353216,1065353216]
RUNTIME_REPLACEMENTS=[
    ("../src/index.ts","@tria-rs/web"),("../src/gpu.ts","@tria-rs/web/gpu"),
    ("../wasm/tria_wasm.js","@tria-rs/web/wasm/tria_wasm.js"),
    ("../wasm/tria_wasm_gpu.js","@tria-rs/web/wasm/tria_wasm_gpu.js"),
    ('new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)','new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    ('new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)','new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
]
TYPE_REPLACEMENTS=RUNTIME_REPLACEMENTS[:2]
LEGACY_NATIVE_NAMES=[
    "r106_existing_local_bits_and_packed_update_controls",
    "r106_existing_local_values_do_not_require_valid_world",
]
LEGACY_NATIVE_MARKERS=[
    "R106_TRANSFORM_BATCH_NATIVE_LEGACY local_words=20 signed_zero=true nonunit=true duplicate_update=true round_trip=true id_zero=true unchanged=true no_absent_symbol=true",
    "R106_TRANSFORM_BATCH_NATIVE_LEGACY world_denied=true hierarchy_denied=true local_valid=true stale_denied=true id_zero=true no_absent_symbol=true",
]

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
    return json.loads(s,object_pairs_hook=pairs,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))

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
    assert phase in ("old","new")
    old=phase=="old"
    rows=[]
    for entry in ENTRIES:
        for case in CASES:
            row={"entry":entry,"case":case}
            if case=="local-only-control":
                row.update(localWords=LOCAL_WORDS,parent=0,worldDenied=True,
                           hierarchyDenied=True,staleDenied=True)
            else:
                row.update(gold=GOLD)
                if case=="control":
                    pass
                elif old:
                    row.update(case=case+"-absent",types=["undefined","undefined"],
                               missingFacadeInvocations=1,unchanged=True)
                elif case=="ordered":
                    row.update(records=3,duplicateOrder=True,ownedAfterInputAndOwner=True,
                               noRenderRead=True,roundTrip=True,completeFrame=True)
                elif case=="bounded":
                    row.update(selectedRecords=1024,distinctSelected=256,payload=45056,
                               capExact=True,capBelowDenied=True,emptyZero=True,staleLaterDenied=True,
                               unknownLaterDenied=True,invalidWorldLocal=True,sceneUnchanged=True)
                else:
                    assert case=="denials"
                    row.update(invalidInputs=27,invalidCaps=11,rawBeforeInputValidation=0,
                               coercions=0,readOnce=True,metadataReads=0,iteratorReads=0,
                               malformedPackets=15,foreignOffsetOwned=True,nativeDenials=5,
                               disposedBeforeRaw=4,disposedAfterRaw=1,laterReadsAfterDispose=0,
                               sceneUnchanged=True,completeFrame=True)
            rows.append(row)
    return rows

def validate(stdout,stderr,rc,phase):
    old=phase=="old"
    assert rc==(1 if old else 0) and stderr==""
    lines=stdout.splitlines()
    assert lines.count("TAP version 13")==lines.count("1..10")==1
    assert [l.removeprefix("# Subtest: ") for l in lines if l.startswith("# Subtest: ")]==TITLES
    results=[(i,l) for i,l in enumerate(lines) if re.match(r"^(ok|not ok) [1-9][0-9]* - ",l)]
    healthy=(1,2,6,7)
    want=[f"{'not ok' if old and i not in healthy else 'ok'} {i} - {title}"
          for i,title in enumerate(TITLES,1)]
    assert [l for i,l in results]==want
    for j,(i,l) in enumerate(results):
        tail=results[j+1][0] if j+1<len(results) else len(lines)
        block=lines[i:tail]
        issues=[x.strip() for x in block if x.strip().startswith(
            ("error:","code:","failureType:","name:","operator:"))]
        if old and j+1 not in healthy:
            case=CASES[j%5]
            assert issues==["failureType: 'testCodeFailure'",
                            f"error: 'R106_TRANSFORM_BATCH_REQUIRED {case}'",
                            "code: 'ERR_ASSERTION'","name: 'AssertionError'","operator: 'fail'"]
            assert any("requireApi (" in x and "r106-transform-batch.test.mjs:" in x for x in block)
        else:
            assert not issues
    assert [l for l in lines if l.startswith(("# tests ","# suites ","# pass ","# fail ","# cancelled ","# skipped ","# todo "))]==[
        "# tests 10","# suites 0",f"# pass {4 if old else 10}",f"# fail {6 if old else 0}",
        "# cancelled 0","# skipped 0","# todo 0"]
    raw=[l.removeprefix(PREFIX) for l in lines if l.startswith(PREFIX)]
    assert len(raw)==sum("R106_TRANSFORM_BATCH " in l for l in lines)==10
    rows=expected(phase)
    assert [strict_json(l) for l in raw]==rows
    assert raw==[literal(r) for r in rows],"literal marker drift"
    digest=sha("\n".join(raw).encode())
    assert sum("R106_TRANSFORM_BATCH_REQUIRED " in l for l in lines)==(6 if old else 0)
    if old:
        assert digest==OLD_RAW_SHA
    return {"phase":phase,"tests":10,"passed":4 if old else 10,
            "requiredRed":6 if old else 0,"markerRows":10,"markerSha256":digest,
            "literalRows":raw,"sourceFixtureSha256":SOURCE_SHA,
            "installedFixtureSha256":INSTALLED_SHA}

def validate_types(stdout,stderr,rc,phase):
    old=phase=="old"
    assert (rc in (1,2) if old else rc==0) and stderr==""
    if not old:
        assert stdout==""
        return {"phase":"new","diagnostics":[]}
    rows=[]
    for line in stdout.splitlines():
        m=re.fullmatch(r".*r106-transform-batch\.types\.ts\((\d+),(\d+)\): error TS(\d+): (.*)",line)
        assert m,line
        n,c,code,msg=m.groups();n,c,code=int(n),int(c),int(code)
        if (n,c) in ((1,40),(2,34)):
            modules=("../src/index.ts","@tria-rs/web") if n==1 else ("../src/gpu.ts","@tria-rs/web/gpu")
            assert code in (2305,2724),line
            if code==2305:
                assert msg in tuple(f"Module '\"{module}\"' has no exported member 'NodeTransformBatch'." for module in modules),line
            else:
                assert msg in tuple(f"'\"{module}\"' has no exported member named 'NodeTransformBatch'. Did you mean 'NodeTransform'?" for module in modules),line
            rows.append((n,c,code,"NodeTransformBatch"))
        else:
            assert (n,c) in ((6,39),(7,30)),line
            assert code in (2339,2551),line
            if code==2339:
                assert msg=="Property 'readTransformsBatch' does not exist on type 'Scene'.",line
            else:
                assert msg in tuple(f"Property 'readTransformsBatch' does not exist on type 'Scene'. Did you mean '{name}'?" for name in ("updateTransformsBatch","getTransform")),line
            rows.append((n,c,code,"readTransformsBatch"))
    assert [(n,c,name) for n,c,code,name in rows]==[
        (1,40,"NodeTransformBatch"),(2,34,"NodeTransformBatch"),
        (6,39,"readTransformsBatch"),(7,30,"readTransformsBatch")]
    return {"phase":"old","diagnostics":rows}

def validate_native(stdout,stderr,rc,phase):
    assert phase=="old" and rc==0
    assert not re.search(r"(^|\n)error(?:\[|:)",stderr)
    lines=stdout.splitlines()
    assert lines.count("running 2 tests")==1
    names=[];markers=[]
    for line in lines:
        m=re.fullmatch(r"test (r106_existing_local_[a-z_]+) \.\.\. (R106_TRANSFORM_BATCH_NATIVE_LEGACY .+)",line)
        if m:
            names.append(m[1]);markers.append(m[2])
        elif line.startswith("test r106_existing_local_"):
            m=re.fullmatch(r"test (r106_existing_local_[a-z_]+) \.\.\. (?:ok)?",line)
            assert m,line
            names.append(m[1])
        elif line.startswith("R106_TRANSFORM_BATCH_NATIVE_LEGACY "):
            markers.append(line)
    assert names==LEGACY_NATIVE_NAMES and markers==LEGACY_NATIVE_MARKERS
    assert sum("R106_TRANSFORM_BATCH_NATIVE_LEGACY " in line for line in lines)==2
    summaries=[l for l in lines if l.startswith("test result:")]
    assert len(summaries)==1 and re.fullmatch(
        r"test result: ok\. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [\d.]+s",
        summaries[0])
    return {"phase":"old","tests":2,"passed":2,"markers":markers,
            "markerSha256":sha("\n".join(markers).encode()),"nativeSourceSha256":NATIVE_SOURCE_SHA}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    sp=p.add_subparsers(dest="cmd",required=True)
    c=sp.add_parser("installed")
    c.add_argument("source",type=Path)
    c.add_argument("target",type=Path)
    c.add_argument("--types",action="store_true")
    for n in ("runtime","types","native"):
        q=sp.add_parser(n)
        q.add_argument("phase",choices=("old","new") if n!="native" else ("old",))
        q.add_argument("stdout",type=Path)
        q.add_argument("stderr",type=Path)
        q.add_argument("exit",type=Path)
    a=p.parse_args()
    if a.cmd=="installed":
        a.target.write_bytes(installed(a.source.read_bytes(),a.types))
    else:
        fn={"runtime":validate,"types":validate_types,"native":validate_native}[a.cmd]
        receipt=fn(a.stdout.read_text(encoding="utf-8"),a.stderr.read_text(encoding="utf-8"),
                   int(a.exit.read_text()),a.phase)
        print(json.dumps(receipt,sort_keys=True,separators=(",",":")))
