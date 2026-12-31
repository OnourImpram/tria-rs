#!/usr/bin/env python3
"""Read-only join of actual R102 source and canonical installed PCD NEW runtimes."""
import argparse,hashlib,io,json,runpy,zipfile
from pathlib import Path
OLD_WEB_ID=18309738476
OLD_WEB_BYTES=23321
OLD_WEB_SHA="9e6ecaf0439cbc67ebf3e1735286ddc217c0aa449e54a17678b9a8788548f0b2"
OLD_MARKERS="8d97b9930e15fc0d55fcd05b2b04b8e552fe3d15c7561f5cfb681b58aa82184b"
EXPECTED_NEW="18c5e36e41613cf53fb6d5f86fd016008ded48ff6ae2567fcb6a2d8254363666"
GUARD_SHA="d1ff6bb11a6ae60f8c4acc2a19e218f7a962fdbab6b49f65389f10b530d40b23"
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":H(b)}
def rows(data):
    return [l.removeprefix("# R102_PCD_RGBA_WEB ")for l in data.decode().splitlines()if l.startswith("# R102_PCD_RGBA_WEB ")]
def main(a):
    assert H(a.guard.read_bytes())==GUARD_SHA
    g=runpy.run_path(str(a.guard))
    assert a.installed_test.read_bytes()==g["installed_fixture"](a.source_test.read_bytes())
    old=a.old_web.read_bytes();assert len(old)==OLD_WEB_BYTES and H(old)==OLD_WEB_SHA
    with zipfile.ZipFile(fileobj=io.BytesIO(old))as z:
        records={}
        for info in z.infolist():
            assert not info.is_dir() and "/"not in info.filename and "\\"not in info.filename and info.filename not in records
            records[info.filename]=z.read(info)
        assert len(records)==40 and z.testzip()is None
    sums={}
    for line in records["ROOT-SHA256SUMS"].decode().splitlines():
        digest,n=line.split("  ");n=n.removeprefix("./");assert n not in sums and H(records[n])==digest
        sums[n]=digest
    assert set(sums)==set(records)-{"ROOT-SHA256SUMS"}
    assert records["host-source-origin.txt"].decode().splitlines()[:2]==["c772b76e6b25258448312b75deae327ab8ed5833","adfd70c3ddf88cb15800fbed109f328cb52390dc"]
    oldrows=[];newrows=[];old_receipts={};new_receipts={}
    for entry in ("source","installed"):
        pref="assets-"+entry
        data,stderr,code=records[pref+".stdout"],records[pref+".stderr"],int(records[pref+".exit"])
        o=g["web_guard"]("old",data.decode(),stderr.decode(),code)
        assert o["markerSha256"]==OLD_MARKERS and o==json.loads(records[pref+".receipt.json"])
        oldrows.append(rows(data));old_receipts[entry]=o
        p=a.output/pref
        data=p.with_suffix(".stdout").read_bytes();stderr=p.with_suffix(".stderr").read_bytes();code=int(p.with_suffix(".exit").read_text())
        n=g["web_guard"]("green",data.decode(),stderr.decode(),code)
        assert n["markerSha256"]==EXPECTED_NEW and n["inverseOldMarkerSha256"]==OLD_MARKERS and n["passes"]==52
        newrows.append(rows(data));new_receipts[entry]={"stdout":pair(data),"stderr":pair(stderr),"receipt":n}
    assert oldrows[0]==oldrows[1] and newrows[0]==newrows[1] and len(newrows[0])==52
    print(json.dumps({"schema":"tria-r102-pcd-rgba-actual-web-new-v1","sourceFixture":pair(a.source_test.read_bytes()),"installedFixture":pair(a.installed_test.read_bytes()),"oldProviderArtifact":{"id":OLD_WEB_ID,**pair(old)},"oldReceipts":old_receipts,"newReceipts":new_receipts,"actualMarkerRows":52,"actualSourceInstalledExact":True,"oldLiteralMarkerSha256":OLD_MARKERS,"newLiteralMarkerSha256":EXPECTED_NEW},sort_keys=True,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("source-test","installed-test","guard","old-web","output"):p.add_argument("--"+arg,type=Path,required=True)
    main(p.parse_args())
