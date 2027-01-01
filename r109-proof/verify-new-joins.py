#!/usr/bin/env python3
"""Pure actual R109 NEW native/Web receipt joins to admitted immutable actual OLD controls."""
import argparse,hashlib,json
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest()
PIN="db97ff71f489a91b1ec1c3d696152035b7461e546dfad9791927e8cc353c1156"
def receipt(path):
    raw=path.read_bytes();r=json.loads(raw);assert r["status"]=="PASS" and r["phase"]=="green" and r["exit"]==0
    return r,sha(raw)
def native(a,b,old):
    assert a["nativeRows"]==b["nativeRows"]==58 and a["modelRows"]==b["modelRows"]==5 and a["oldValues"]==b["oldValues"]==0
    assert a["markerSha256"]==b["markerSha256"] and a["rows"]==b["rows"] and a["modelRowsRaw"]==b["modelRowsRaw"] and a["terminalRows"]==b["terminalRows"]
    assert set(a["rows"])==set(old["nativeRows"])
    retained=[];changed=[]
    for name,r in a["rows"].items():
        previous=old["nativeRows"][name]
        if previous["old"]=="false":
            assert r==previous;retained.append(name)
        else:
            assert r["old"]=="false" and r["group"].startswith("target")
            assert {k:v for k,v in r.items() if k not in ("old","rgba","error")}=={k:v for k,v in previous.items() if k not in ("old","rgba","error")}
            changed.append(name)
    assert len(retained)==33 and len(changed)==25
    model_retained=[];model_changed=[]
    for name,r in a["modelRowsRaw"].items():
        previous=old["nativeModelRows"][name]
        if previous["old"]=="false":assert r==previous;model_retained.append(name)
        else:
            assert r["old"]=="false" and r["wire"]==previous["wire"] and r["rgba"]==previous["reference_rgba"] and r["reference_exact"]==r["roundtrip_exact"]==r["owned"]=="true"
            model_changed.append(name)
    assert len(model_retained)==1 and len(model_changed)==4
    for name,row in old["officialRows"].items():
        actual=a["rows"][name];assert actual["rgba"]==row["rawRgba"] and actual["wire"]==row["wire"] and row["opaque"] and row["rawParity"]
    assert len(old["officialRows"])==20
    return {"nativeRows":58,"modelRows":5,"retainedNative":retained,"changedNative":changed,"retainedModel":model_retained,"changedModel":model_changed,"nativeMarkerSha256":a["markerSha256"],"officialJoinedLiteralRows":20,"literalDebugReleaseExact":True}
def web(a,b,old):
    assert a["webRows"]==b["webRows"]==55 and a["oldValues"]==b["oldValues"]==0
    assert a["rawMarkerRows"]==b["rawMarkerRows"] and a["markerSha256"]==b["markerSha256"]
    prior={json.loads(s)["case"]:(s,json.loads(s)) for s in old["webLiteralRows"]}
    current={json.loads(s)["case"]:(s,json.loads(s)) for s in a["rawMarkerRows"]}
    assert len(prior)==len(current)==55 and set(prior)==set(current)
    retained=[];legal=[];typed=[]
    for name,(literal,row) in current.items():
        old_literal,previous=prior[name]
        if previous["old"] is False:
            assert literal==old_literal;retained.append(literal)
        else:
            assert row["old"] is False and all(row[k]==previous[k] for k in ("case","group","wire","owned"))
            if previous["group"]=="target-legal":
                assert row["referenceExact"] and row["roundtripExact"];legal.append(name)
            else:
                assert row["group"]=="target-denial"
                assert {k:v for k,v in row.items() if k not in ("old","error")}=={k:v for k,v in previous.items() if k not in ("old","error")}
                typed.append(name)
    assert len(retained)==33 and len(legal)==len(typed)==11
    count=0
    for name,row in old["officialRows"].items():
        if name not in current:assert name=="bgrx-all-reserved-byte-values";continue
        actual=current[name][1];assert actual["rgba"]==row["rawRgba"] and actual["wire"]==row["wire"] and row["opaque"] and row["rawParity"];count+=1
    assert count==19
    data="\n".join(retained).encode()
    return {"webRows":55,"retainedLiteralRows":33,"retainedMarkerSha256":sha(data),"retainedMarkerBytes":len(data),"legalTargets":legal,"typedTargets":typed,"markerSha256":a["markerSha256"],"literalSourceInstalledExact":True,"officialJoinedLiteralRows":count}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--scope",choices=["native","web"],required=True)
    for k in ("old-controls","first","second"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();raw=a.old_controls.read_bytes();assert sha(raw)==PIN
    old=json.loads(raw);assert old["status"]=="ACTUAL_OLD_ADMITTED_SCOPED" and old["mixedWebOverallFailurePreserved"]
    first,h1=receipt(a.first);second,h2=receipt(a.second)
    r=(native if a.scope=="native" else web)(first,second,old)
    print(json.dumps({"status":"PASS","phase":"green","scope":a.scope,"oldControlsSha256":PIN,"oldNativeArtifact":old["nativeArtifact"],"oldMixedWebArtifact":old["mixedWebArtifact"],"officialActualOldMarkerSha256":old["officialMarkerSHA256"],"firstReceiptSha256":h1,"secondReceiptSha256":h2,**r},sort_keys=True,separators=(",",":")))
