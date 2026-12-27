#!/usr/bin/env python3
"""Replay actual admitted old R80 original files, no old Rust rerun."""
import argparse,hashlib,json,re,runpy
from pathlib import Path,PurePosixPath
H=lambda b:hashlib.sha256(b).hexdigest()
def row(b):return {"bytes":len(b),"sha256":H(b)}
def verify(old,here):
    source=(here/"old-independent.actual.json").read_bytes()
    assert row(source)=={"bytes":31675,"sha256":"ca1020b7c61ea7ac36a087f3011a741454cd267dcb6c5b56b680d4e9f748f40c"}
    admitted=json.loads(source);assert admitted["classification"]=="independent_actual_old_R80_sampled_tube_transport_defect"
    p=admitted["provider"];assert p["run"]==52103142136 and p["job"]==161108681492 and p["artifact"]==17974040645 and p["archive"]=={"bytes":31936,"sha256":"cf5e508ab191bcf06ecae396a7edfbeddc278127d4daff9527368359da8e9858"}
    actual={}
    for f in old.rglob("*"):
        assert not f.is_symlink()
        if f.is_file():actual[f.relative_to(old).as_posix()]=row(f.read_bytes())
    assert len(actual)==46 and actual==admitted["allMembers"]
    manifest=(old/"SHA256SUMS").read_bytes();assert row(manifest)=={"bytes":3860,"sha256":"fefbde9c76638b1ac78bad9400c94f02849e299e9711b7b13b5131ef4a6fc0b0"}
    listed={}
    for l in manifest.decode().splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  \./(.+)",l);assert m
        path=PurePosixPath(m[2]);assert not path.is_absolute() and path.as_posix()==m[2] and ".." not in path.parts and m[2] not in listed
        listed[m[2]]=m[1]
    assert set(listed)==set(actual)-{"SHA256SUMS"} and all(actual[n]["sha256"]==h for n,h in listed.items())
    assert (old/"source-before.json").read_bytes()==(old/"source-after.json").read_bytes()
    assert H((old/"source-before.json").read_bytes())=="f79aec91444a0e3021290d3af96363756a28cdb81ecb2bb77eb065ae39d8696c"
    assert (old/"wrapper.exit").read_bytes()==(old/"guard.exit").read_bytes()==(old/"official.exit").read_bytes()==b"0\n"
    o=json.loads((here/"oracle.expected.json").read_bytes());assert o==json.loads((old/"oracle.actual.json").read_bytes())
    guard=runpy.run_path(str(here/"verify-r80-tube.py"));joined=guard["joined"](old,o,"old")
    b=(json.dumps(joined,sort_keys=True,indent=2)+"\n").encode()
    assert b==(old/"joined.json").read_bytes() and row(b)==admitted["joinedReplay"] and row(b)=={"bytes":17419,"sha256":"e18d772f88acf896f7a5740d6abc88f522b0c772cbfbd2d4b27d122997197ab5"}
    assert joined==admitted["actual"]
    return {"classification":"old_actual_exact_replayed_without_native_execution","provider":p,"independentReceipt":row(source),"oldManifest":row(manifest),"oldJoined":row(b),"oldActualAll46MemberBytesExact":True,"oldActualSource":admitted["source"],"oldActualOfficial":joined["official"],"oldActualMarkers":{n:{k:v[k]["markerSHA256"] for k in ("prior","desired")} for n,v in joined["profiles"].items()}}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--old",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args();r=verify(a.old,Path(__file__).resolve().parent)
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n");print("PASS exact 46 admitted old actual members, old raw guard replayed")
