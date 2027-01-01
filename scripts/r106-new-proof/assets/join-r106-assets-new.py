#!/usr/bin/env python3
"""Join separately captured actual R106 current native and source/installed Web raw with admitted immutable OLD receipts."""
import argparse,hashlib,json,runpy
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
OLD_NATIVE="c4b0ec6ad88cdd5f4c52647b6b3a331cacfb58c474c378628387fe72d1b5e72f"
OLD_WEB="cad53e18bfdba589a757686a11b55476ce13829f58afee7c276835578ae19090"
GUARD="32399dea835f48e6d91091a4006798e1682b6073e5e576ad0432912a440fbc54"
def check(path,key):b=path.read_bytes();assert H(b)==key;return json.loads(b)
def replay(guard,cs,d,n,kind):
    stdout=(d/(n+".stdout")).read_bytes();stderr=(d/(n+".stderr")).read_bytes();rc=int((d/(n+".exit")).read_text())
    args=(cs,stdout.decode(),stderr.decode(),rc)
    r=guard["official"](*args) if kind=="official" else guard[kind](*args,False)
    r.update(stdoutSHA256=H(stdout),stderrSHA256=H(stderr),stdoutBytes=len(stdout),stderrBytes=len(stderr),exit=rc)
    assert r==json.loads((d/(n+".receipt.json")).read_text())
    return r
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("repo","old-native","old-web","new-native","new-web"):
        p.add_argument("--"+name,required=True,type=Path)
    a=p.parse_args()
    old_n=check(a.old_native,OLD_NATIVE);old_w=check(a.old_web,OLD_WEB)
    assert old_n["status"]=="STRICT_GO_ACTUAL_HOSTED_R106_ASSET_OLD_NATIVE_WEB_OFFICIAL"
    assert old_w["status"]=="STRICT_GO_ACTUAL_HOSTED_R106_ASSET_WEB_OLD"
    guard_path=a.repo/"scripts/verify-r106-tga-rgb555.py"
    assert H(guard_path.read_bytes())==GUARD
    guard=runpy.run_path(str(guard_path));cs=guard["fixtures"](a.repo)
    n={k:replay(guard,cs,a.new_native,k,"native") for k in ("debug","release")}
    official=replay(guard,cs,a.new_native,"official","official")
    w={k:replay(guard,cs,a.new_web,k,"web") for k in ("source","installed")}
    for k in ("rows","modelRowsRaw","terminalRows","nativeRows","modelRows","oldValues","markerSha256"):
        assert n["debug"][k]==n["release"][k],k
    assert w["source"]["rawMarkerRows"]==w["installed"]["rawMarkerRows"]
    assert official["rows"]==old_n["nativeReceipts"]["official"]["rows"]
    assert official["markerSha256"]==old_n["nativeReceipts"]["official"]["markerSha256"]
    N=n["debug"]["rows"];PN=old_n["nativeReceipts"]["debug"]["rows"]
    NM=n["debug"]["modelRowsRaw"];PM=old_n["nativeReceipts"]["debug"]["modelRowsRaw"]
    W=w["source"]["rows"];PW=old_w["actualRaw"]["source"]["rows"]
    assert W["base"]==PW["base"]
    native_retained=native_fixed=web_retained=web_fixed=model_fixed=model_retained=0
    for c in cs:
        name=c["case"];kind=c["group"];p=N[name];old=PN[name]
        assert p["case"]==old["case"]==name and p["wire"]==old["wire"]==c["wire"]
        if kind in ("legacy","retained-denial"):
            assert p==old;native_retained+=1
        else:
            assert p["old"]=="false" and old["old"]=="true"
            # Every unchanged field in the old witness remains exact. The
            # admitted transition is only old flag / actual diagnostic or RGBA.
            assert {k:v for k,v in p.items() if k not in ("old","rgba","direct","detected")}=={k:v for k,v in old.items() if k not in ("old","rgba","direct","detected")}
            native_fixed+=1
        if c["model"]=="1":
            q,r=NM[name],PM[name]
            if kind=="legacy":assert q==r;model_retained+=1
            else:
                assert r["old"]=="true" and q["old"]=="false" and r["reference_rgba"]==q["rgba"]==c["rgba"]
                assert r["wire"]==q["wire"] and q["reference_exact"]==q["owned"]==q["roundtrip_exact"]=="true"
                model_fixed+=1
        if c["web"]=="1":
            q,r=W[name],PW[name]
            assert q["wire"]==r["wire"]==p["wire"] and q["old"] is False
            if kind in ("legacy","retained-denial"):
                assert q==r;web_retained+=1
            else:
                assert r["old"] is True
                assert q["case"]==r["case"]==name and q["owned"] is r["owned"] is True
                if kind=="target-denial":
                    assert {k:v for k,v in q.items() if k not in ("old","error")}=={k:v for k,v in r.items() if k not in ("old","error")}
                else:
                    assert q["rgba"]==c["rgba"] and q["referenceExact"] is True and r["atomic"] is r["recovered"] is True
                web_fixed+=1
            if "rgba" in q:assert p["rgba"]==q["rgba"]
            else:assert q["error"]==guard["err"](bytes.fromhex(p["detected"]).decode())
        if kind=="target-legal":
            tria=bytes.fromhex(p["rgba"]);three=bytes.fromhex(official["rows"][name]["rawRgba"])
            assert len(tria)==len(three) and all((a>>3)==(b>>3) for i,(a,b) in enumerate(zip(tria,three)) if i%4!=3)
            assert all(tria[i]==255 for i in range(3,len(tria),4))
    assert (native_retained,native_fixed,web_retained,web_fixed,model_retained,model_fixed)==(16,31,15,28,2,3)
    assert n["debug"]["nativeRows"]==47 and n["debug"]["modelRows"]==5 and n["debug"]["oldValues"]==0
    assert w["source"]["webRows"]==44 and w["source"]["oldValues"]==0
    print(json.dumps({"status":"STRICT_GO_R106_CURRENT_NATIVE_WEB_OFFICIAL_JOIN","nativeRawMarkerSHA256":n["debug"]["markerSha256"],"webRawMarkerSHA256":w["source"]["markerSha256"],"officialRawMarkerSHA256":official["markerSha256"],"nativeRetained":16,"nativeFixed":31,"modelRetained":2,"modelFixed":3,"webRetainedIncludingBase":16,"webFixed":28,"nativeProfilesLiteralExact":True,"sourceInstalledLiteralExact":True,"officialOldNewRawExact":True,"actual43NativeWebWireAndConvertedResultJoin":True,"allRawOfficialFiveBitExact":True},sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()

