#!/usr/bin/env python3
"""Hosted current-only exact R102 validation. Root joins OLD original ZIPs separately."""
import argparse,json,re,runpy
from pathlib import Path
v=runpy.run_path(str(Path(__file__).with_name("verify-new-native.py")))
def current(a):
    src=v["source"](a.source)
    sha,pair=v["sha"],v["pair"]
    assert sha(a.guard.read_bytes())==v["GUARD_SHA"]
    guard=runpy.run_path(str(a.guard));observed={}
    for p in ("debug","release"):
        stdout=(a.output/(p+".stdout")).read_bytes()
        stderr=(a.output/(p+".stderr")).read_bytes()
        code=int((a.output/(p+".exit")).read_text())
        result=guard["native_guard"]("green",stdout.decode()+"\n"+stderr.decode(),code,v["OLD_NATIVE_SHA"])
        assert result["markerSha256"]==v["EXPECTED_NEW_SHA"] and result["passes"]==6 and result["requiredRed"]==0
        assert json.loads((a.output/(p+"-receipt.json")).read_text())==result
        observed[p]={"stdout":pair(stdout),"stderr":pair(stderr),"receipt":result}
    for label,names in v["PRIOR"].items():
        stdout=(a.output/("prior-"+label+".stdout")).read_bytes()
        stderr=(a.output/("prior-"+label+".stderr")).read_bytes()
        code=int((a.output/("prior-"+label+".exit")).read_text())
        text=stdout.decode()
        tested=re.findall(r"(?m)^test ([a-z0-9_]+) \.\.\. ok$",text)
        results=re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; 0 filtered out",text)
        assert code==0 and len(tested)==len(names) and set(tested)==names and len(results)==3 and sum(map(int,results))==len(names)
        assert "FAILED" not in text
        observed["prior-"+label]={"tests":len(names),"testNames":sorted(names),"stdout":pair(stdout),"stderr":pair(stderr)}
    return {"schema":"tria-r102-pcd-rgba-actual-native-current-only-v1","source":src,"new":observed,"oldLiteralMarkerPin":v["OLD_NATIVE_SHA"],"newLiteralMarkerSha256":v["EXPECTED_NEW_SHA"],"oldOriginalArchivesVerifiedHere":False,"rootOldOriginalJoinRequired":True}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","guard","output"):p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(current(p.parse_args()),sort_keys=True,indent=2))
