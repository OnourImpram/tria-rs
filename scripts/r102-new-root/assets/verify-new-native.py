#!/usr/bin/env python3
"""R102 NEW native join: exact candidate source, unchanged frozen observer and actual logs."""
import argparse
import hashlib
import json
import re
import runpy
import subprocess
import zipfile
import io
from pathlib import Path
BASE="b81ccdda7a5fadb7279e458c78d9221f6ff46bf8"
BASE_TREE="657013538b8b25164c4825a58be728d27a81737f"
LANE_TREE="84658d8ae87b7572e753e6a5a70e5198f6b8b8d6"
OLD_NATIVE_SHA="ed31eb16b1941a1c7f251374989e4c9e7efaf7f0b5e59decfaccf880b837b17e"
EXPECTED_NEW_SHA="2fa86abbdbfe364fcd3cc117948303028463a9efeb5f3e82d1cb49cd660ee997"
GUARD_SHA="d1ff6bb11a6ae60f8c4acc2a19e218f7a962fdbab6b49f65389f10b530d40b23"
PINS={
 "crates/tria-geometry/src/pcd.rs":"71c46b83c7efe44c91e9f4175647ca38c80396eee2826098fba49d6f86707c48",
 "docs/ASSETS.md":"20fed94e7e61a566bceb1b161b9d3da5e7a78b66ee86ed734dc28f81d8eac426",
 "docs/THREEJS_REFERENCE.md":"b4d98d9863788ab699eba845e90ba22a2f01ed3f79d9be1cbb675e812c358424",
 "packages/tria-web/README.md":"61bb4e0faefe0345ce140833ec85e421e64a795f37b449fee35213ee54d1ca0d",
 "crates/tria/tests/r102_pcd_rgba.rs":"775fedec42fcb936f8a06b49610db4e5cb361c4154176225f7c6e103bbefdcee",
 "packages/tria-web/test/r102-pcd-rgba.test.mjs":"b13564df878301c26944d47e6824c295cf11ed22f2c039769599a2af8a574f0f",
 "scripts/verify-r102-pcd-rgba.py":"1d751d1afe5a357f62caac7e6e2feedee89f7621a6c791661534dc651cc622ed",
}
OLD_ARCHIVES={
 "debug":(18310397595,4338,"50a60072c1f251be4d7b637412569458f0ceb5bc993075ac611c9a834592aa3a"),
 "release":(18311472184,4485,"fef9e3e7d3fa436442a4399433f6e2c9dafb5a6dc6d7468a02dbbe5b0956dde5"),
}
PRIOR={
 "geometry":{
  "r89_pcd_export_native_wire_roundtrip_and_lattice",
  "r89_pcd_export_native_typed_loss_and_caps",
  "r89_pcd_export_native_exact_250000_boundary",
  "r89_pcd_export_native_existing_import_wire",
  "r89_pcd_export_native_existing_mesh_exports",
  "r93_pcd_flat_existing_all_encodings",
  "r93_pcd_organized_ascii_row_major",
  "r93_pcd_organized_binary_row_major",
  "r93_pcd_organized_lzf_row_major",
  "r93_pcd_organized_retained_dimension_denials",
  "r93_pcd_organized_typed_body_denials",
  "r93_pcd_organized_exact_250000_boundary",
 },
 "facade":{
  "r78_pcd_desired_ordered_ascii_binary_and_native_exchange",
  "r78_pcd_desired_rejects_lossy_malformed_and_bounds",
  "r78_pcd_legacy_point_geometry_and_existing_formats",
  "r80_pcd_lzf_legacy_controls",
  "r80_pcd_lzf_desired_literal_u",
  "r80_pcd_lzf_desired_literal_f",
  "r80_pcd_lzf_desired_overlap",
  "r80_pcd_lzf_desired_window",
  "r80_pcd_lzf_desired_cap",
  "r80_pcd_lzf_legacy_malformed",
 }
}
sha=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":sha(b)}
def source(path):
    def git(*args):
        return subprocess.check_output(["git","-C",str(path),*args])
    commit,tree,parent=git("rev-parse","HEAD","HEAD^{tree}","HEAD^").decode().splitlines()
    assert tree==LANE_TREE and parent==BASE and git("rev-parse",BASE+"^{tree}").decode().strip()==BASE_TREE
    changed=set(git("diff","--name-only","-z",BASE,"HEAD").decode().split("\0")[:-1])
    assert changed==PINS.keys() and not git("status","--porcelain","--untracked-files=no")
    for n,h in PINS.items():
        b=(path/n).read_bytes()
        assert sha(b)==h and b==git("show","HEAD:"+n),n
    return {"commit":commit,"tree":tree,"parent":parent,"baseTree":BASE_TREE,"sourcePins":PINS}
def old_guard(profile,archive,guard):
    id,length,digest=OLD_ARCHIVES[profile]
    b=archive.read_bytes()
    assert len(b)==length and sha(b)==digest
    with zipfile.ZipFile(io.BytesIO(b))as z:
        records={i.filename:z.read(i)for i in z.infolist() if not i.is_dir()}
        assert len(records)==len(z.infolist())==6 and z.testzip()is None
    assert all("/"not in k and "\\"not in k for k in records)
    assert set(records)=={"ROOT-SHA256SUMS","host-source-origin.txt",profile+".stdout",profile+".stderr",profile+".exit",profile+"-receipt.json"}
    inventory={}
    for row in records["ROOT-SHA256SUMS"].decode().splitlines():
        h,n=row.split("  ");n=n.removeprefix("./");assert n not in inventory and sha(records[n])==h
        inventory[n]=h
    assert set(inventory)==set(records)-{"ROOT-SHA256SUMS"}
    raw=records[profile+".stdout"].decode()+"\n"+records[profile+".stderr"].decode()
    observed=guard["native_guard"]("old",raw,int(records[profile+".exit"]),OLD_NATIVE_SHA)
    if profile=="release":assert json.loads(records[profile+"-receipt.json"])==observed
    else:assert records[profile+"-receipt.json"]==b"" # original V1 verifier prefix defect; separate V2 replay
    return {"artifactId":id,"artifact":pair(b),"receipt":observed}
def new_proof(path,old_debug,old_release,guard_path,out):
    src=source(path)
    assert sha(guard_path.read_bytes())==GUARD_SHA
    guard=runpy.run_path(str(guard_path))
    origins={p:old_guard(p,a,guard)for p,a in (("debug",old_debug),("release",old_release))}
    observed={}
    for p in ("debug","release"):
        stdout=(out/(p+".stdout")).read_bytes();stderr=(out/(p+".stderr")).read_bytes();code=int((out/(p+".exit")).read_text())
        result=guard["native_guard"]("green",stdout.decode()+"\n"+stderr.decode(),code,OLD_NATIVE_SHA)
        assert result["markerSha256"]==EXPECTED_NEW_SHA and result["passes"]==6 and result["requiredRed"]==0
        assert json.loads((out/(p+"-receipt.json")).read_text())==result
        observed[p]={"stdout":pair(stdout),"stderr":pair(stderr),"receipt":result}
    for label,names in PRIOR.items():
        stdout=(out/("prior-"+label+".stdout")).read_bytes()
        stderr=(out/("prior-"+label+".stderr")).read_bytes()
        code=int((out/("prior-"+label+".exit")).read_text())
        text=stdout.decode()
        tested=re.findall(r"(?m)^test ([a-z0-9_]+) \.\.\. ok$",text)
        results=re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; 0 filtered out",text)
        assert code==0 and len(tested)==len(names) and set(tested)==names and len(results)==3 and sum(map(int,results))==len(names)
        assert "FAILED" not in text
        observed["prior-"+label]={"tests":len(names),"testNames":sorted(names),"stdout":pair(stdout),"stderr":pair(stderr)}
    return {"schema":"tria-r102-pcd-rgba-actual-native-new-v1","source":src,"old":origins,"new":observed,"oldMarkerSha256":OLD_NATIVE_SHA,"desiredMarkerSha256":EXPECTED_NEW_SHA}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--guard",type=Path)
    p.add_argument("--old-debug",type=Path)
    p.add_argument("--old-release",type=Path)
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    vals=(a.guard,a.old_debug,a.old_release,a.output)
    assert all(vals)or not any(vals)
    print(json.dumps(new_proof(a.source,*vals[1:3],a.guard,a.output)if all(vals)else source(a.source),sort_keys=True,indent=2))
