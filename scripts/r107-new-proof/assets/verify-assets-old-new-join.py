#!/usr/bin/env python3
"""Join current frozen guard receipts to literal admitted R107 OLD row projections."""
import argparse,hashlib,json
from collections import Counter
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest()
canon=lambda v:json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
OLD_CONTROLS="571c3e400a52e1eab32dfef0ae7e69aa60367feb352a4a455bf7c6f8c96eac5a"
BASE="0e579d037f6efdcce8376e1d4838f16261943333"
def verify(controls,scope,first,second,official=None):
    assert controls["schema"]==1 and controls["base"]==BASE
    od=controls[scope]
    wanted={"native":{"healthy":8,"retained":13,"target-legal":18,"target-denial":16},
            "web":{"healthy":7,"retained":10,"target-legal":15,"target-denial":14,"base":1}}[scope]
    expected_marker=57 if scope=="native" else 47
    assert first["rows"]==second["rows"] and first["markerSha256"]==second["markerSha256"]
    if scope=="web":
        assert first["rawMarkerRows"]==second["rawMarkerRows"]
    else:
        assert first["terminalRows"]==second["terminalRows"]
    for r in (first,second):
        tests=3 if scope=="native" else 4
        assert (r["status"],r["phase"],r["exit"],r["tests"],r["passed"],r["requiredRed"],r["markerRows"],r["oldValues"])==(
            "PASS","green",0,tests,tests,0,expected_marker,0)
        assert r["rows"].keys()==od["rows"].keys()
        assert Counter(x["group"] for x in r["rows"].values())==wanted
        if scope=="web":assert r["stderrBytes"]==0 and r["stderrSHA256"]==sha(b"")
    counts=Counter()
    for k,prev in od["rows"].items():
        now=first["rows"][k];group=prev["group"]
        assert now["case"]==k and now["group"]==group
        assert now["old"]==("false" if scope=="native" else False)
        common=["case","group","wire","deps","owned"]
        if scope=="native":common.append("calls")
        if group=="base":common=["case","group","modelFree","owned"]
        assert sha(canon({key:now[key] for key in common}))==prev["commonSHA256"],(k,"immutable wire/dependencies")
        if group in ("healthy","retained","base"):
            assert sha(canon(now))==prev["rowSHA256"],(k,"healthy/retained literal drift")
            counts["retainedLiteral"]+=1
        else:
            assert sha(canon(now))!=prev["rowSHA256"]
            error=prev["newError"]
            if group=="target-legal":
                assert error=="OK"
                if scope=="native":
                    assert now["error"]=="-" and now["reference_exact"]==now["roundtrip_exact"]=="true"
                else:
                    assert "error" not in now and now["referenceExact"] is now["roundtripExact"] is True
                counts["newLegal"]+=1
            else:
                if scope=="native":
                    new=error.encode().hex()
                else:
                    new={"I":"invalid asset","U":"unsupported asset feature","L":"asset limit exceeded"}[error[0]]+": "+error[2:]
                    assert now["before"]==now["after"] and now["atomic"] is now["recovered"] is True
                assert now["error"]==new!=prev["oldError"],(k,"typed error")
                counts["newTypedDenial"]+=1
    assert counts==({"retainedLiteral":21,"newLegal":18,"newTypedDenial":16} if scope=="native" else
                   {"retainedLiteral":18,"newLegal":15,"newTypedDenial":14})
    if scope=="native":
        assert official is not None
        assert official["status"]=="PASS" and official["exit"]==0 and official["stderrBytes"]==0
        assert official["officialRows"]==18 and official["imageDecodeOrRendererParity"] is False
        assert official["markerSha256"]==controls["official"]["markerSHA256"] and sha(canon(official["rows"]))==controls["official"]["rowsSHA256"]
    else:assert official is None
    return {"status":"PASS","scope":scope,"oldMarkerSHA256":od["markerSHA256"],
            "newMarkerSHA256":first["markerSha256"],"markerRows":expected_marker,
            "oldValues":od["oldValues"],"newValues":0,"comparison":dict(counts),
            "currentLiteralEqual":True,"officialLiteralEqual":scope=="native"}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scope",choices=("native","web"),required=True)
    for n in ("controls","first","second"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--official",type=Path)
    a=p.parse_args();b=a.controls.read_bytes();assert sha(b)==OLD_CONTROLS
    first=a.first.read_bytes();second=a.second.read_bytes()
    official=a.official.read_bytes() if a.official else None
    rec=verify(json.loads(b),a.scope,json.loads(first),json.loads(second),json.loads(official) if official else None)
    rec.update({"oldControlsSHA256":sha(b),"currentFirstReceiptSHA256":sha(first),"currentSecondReceiptSHA256":sha(second),"officialReceiptSHA256":sha(official) if official else None})
    print(json.dumps(rec,sort_keys=True,separators=(",",":")))
