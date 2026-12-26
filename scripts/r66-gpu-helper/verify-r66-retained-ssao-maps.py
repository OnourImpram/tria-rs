#!/usr/bin/env python3
"""Only two specifically accepted full native SSAO maps; never per-file mixing."""
import argparse,copy,hashlib,json,re
from pathlib import Path
PIN="28a2bf6834764d4fdfbb41aec5bd36bf2f9c37008de0fb8a52c80217a4642e7f"
def h(b):return hashlib.sha256(b).hexdigest()
def need(x,m):
    if not x:raise AssertionError(m)
def pinned(path):
    b=path.read_bytes();need(h(b)==PIN,"exact accepted dual full-map input pin")
    a=json.loads(b)
    need(a["acceptedIndependentPairReceiptSha256"]=="a00d5df2eb55153000b55e30b0fd15ba1831dbcf3745e17c95aff2b6b7ccbc01" and
         a["pairArtifactId"]==17898907559 and a["pairArtifactSha256"]=="42b26ca6e3f5d50e15dbfa07e2da93b2920ec2fccd394b4ee3042a92fa581aa5" and
         a["pairSameRunnerExact"]==a["pairObservedR65AnchorBothExact"]==36 and a["historicalAcceptedR64Exact"]==30 and
         a["pairGuardReplaysByteIdentical"] is True,"exact prior accepted actual same-host pair provenance")
    return a
def compare(a,v,actual):
    need(v["verified"] is True and v["scope"]=="gpu" and v["classification"]=="green" and v["rawFiles"]==v["rowCount"]==36 and
         v["redModes"]==v["actualExit"]==v["pureExit"]==0,"complete actual current SSAO primary green")
    need(actual==v["raw"] and len(actual)==36 and all(x["bytes"]==65536 and re.fullmatch("[0-9a-f]{64}",x["sha256"]) for x in actual.values()),"all complete actual raw rehash")
    maps={k:x["raw"] for k,x in a["anchors"].items()}
    need(set(maps)=={"accepted_r64","observed_r65"} and all(set(m)==set(actual) for m in maps.values()),"exact two complete prior accepted map inventories")
    need(sum(maps["accepted_r64"][n]!=maps["observed_r65"][n] for n in actual)==6,"exact old map difference inventory")
    comparisons={}
    got={n:x["sha256"] for n,x in actual.items()}
    for name,want in maps.items():
        diff=[dict(path=n,expected=want[n],actual=got[n]) for n in sorted(got) if want[n]!=got[n]]
        comparisons[name]=dict(exactCount=36-len(diff),unexpected=diff)
    matched=[k for k,v in comparisons.items() if not v["unexpected"]]
    return dict(verified=len(matched)==1,matchedWholeMap=matched,rawCount=36,exactFullMap=len(matched)==1,
                comparisons=comparisons,anchorSha256=PIN,priorPairReceiptSha256=a["acceptedIndependentPairReceiptSha256"],
                scope="Exact previously admitted current R64 or previously accepted same-host R64/R65 full corrected map, never a per-file mixture. Original historical guard still reported separately.")
def selftest(a):
    maps={k:x["raw"] for k,x in a["anchors"].items()}
    def fixture(m):
        raw={n:dict(bytes=65536,sha256=v) for n,v in m.items()}
        return dict(verified=True,scope="gpu",classification="green",rawFiles=36,rowCount=36,redModes=0,actualExit=0,pureExit=0,raw=raw),raw
    for name,m in maps.items():
        v,raw=fixture(m);need(compare(a,v,raw)["matchedWholeMap"]==[name],"positive whole map")
    m=copy.deepcopy(maps["accepted_r64"])
    n=next(n for n in m if m[n]!=maps["observed_r65"][n]);m[n]=maps["observed_r65"][n]
    v,raw=fixture(m);need(not compare(a,v,raw)["verified"],"mixed map rejected")
    m[n]="0"*64;v,raw=fixture(m);need(not compare(a,v,raw)["verified"],"unknown pixel hash rejected")
    v,raw=fixture(maps["accepted_r64"]);del raw[n]
    try:compare(a,v,raw)
    except AssertionError:pass
    else:raise AssertionError("missing path accepted")
    print("R66_SSAO_DUAL_MAP_SYNTHETIC_PASS 2 positive 3 negatives; not native evidence")
def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true")
    for n in ("anchor","raw","guard","receipt"):p.add_argument("--"+n,type=Path)
    x=p.parse_args();a=pinned(x.anchor)
    if x.self_test:selftest(a);return 0
    try:
        files=list(x.raw.iterdir());need(all(f.is_file() and not f.is_symlink() and f.suffix==".rgba" for f in files),"exact native raw path types")
        raw={f.name:dict(bytes=len(b),sha256=h(b)) for f in files for b in [f.read_bytes()]}
        result=compare(a,json.loads(x.guard.read_bytes()),raw)
        result["guardSha256"]=h(x.guard.read_bytes())
    except Exception as e: result=dict(verified=False,error=str(e))
    x.receipt.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("R66_SSAO_EXACT_WHOLE_MAP",result.get("verified"),result.get("matchedWholeMap"))
    return 0 if result["verified"] else 2
if __name__=="__main__":raise SystemExit(main())
