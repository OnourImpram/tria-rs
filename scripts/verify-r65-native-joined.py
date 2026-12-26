#!/usr/bin/env python3
"""Bind actual R65 complete runtime, derived prior views, immutable owner receipts."""
import argparse
import hashlib
import json
import re
from pathlib import Path

H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H("\n".join(sorted(rows)).encode())
M=r"R65[_ /][^\n]+"
SUMMARY=r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
R56_PINS={
    "asset":"618c6c2992370fb4425bc669ff13ffc3d1eaad7c712dbbbb73e0f7d64e603421",
    "facade":"6bb60f186d1e4eb4b2a0852c40872cca43c46edf5d9790dcb7ec9cf7c568a834",
}
R65_OLD={
    "asset-debug":"2d7fdefaf14cefb02d16d611143d177aa92b95c96c30461cd27b451bce08be1c",
    "asset-release":"b21add22434e7ba13233c94bc8b7bb171979ae510e2f6dc766b503bd98f09b59",
    "facade-debug":"9f4f04f772fd27f553b3f1ad5ed3013de796a7ccb94e743f1fd1713e6c2e9fe1",
    "facade-release":"fa0b5d1b74e5ad8bb055d96795b67eaca2a1a4bd7de595f01bbbd6c8972a6770",
}

def main():
    p=argparse.ArgumentParser(); p.add_argument("--root",type=Path,required=True); a=p.parse_args(); root=a.root
    def read(n):return (root/n).read_bytes()
    def obj(n):return json.loads(read(n))
    def zero(n):assert read(n)==b"0\n",n
    def markers(b):return re.findall(M,b.decode())
    def summary(b,passed):assert re.findall(SUMMARY,b.decode())==[("ok",str(passed),"0","0","0","0")]
    inventories={}
    for mode,raw,derived,passed,ignored,groups,new_n,prior,prior_groups in [
        ("debug","r65-actual","r64-actual",1470,13,282,89,1452,278),
        ("release","r65-release-six","r64-release-six",849,12,174,50,841,172)]:
        for n in (raw+".exit",derived+".exit",f"r65-{mode}-inventory.exit",f"r64-{mode}-inventory.exit"):zero(n)
        r=obj(f"r65-{mode}-inventory-receipt.json"); old=obj(f"r64-{mode}-inventory-receipt.json"); b=read(raw+".log")
        assert r["classification"]=="exact_r64_prior_and_r65_named_inventory"
        assert r["actual_raw_sha256"]==H(b) and r["actual_raw_bytes"]==len(b)
        assert r["full_counts"]==[passed,0,ignored,0,0] and r["full_groups"]==groups and r["new_markers"]==new_n
        assert r["new_marker_sha"]==D(markers(b)) and len(markers(b))==new_n
        assert r["prior_view_sha256"]==H(read(derived+".log"))==old["actual_raw_sha256"]
        assert r["prior_view_bytes"]==len(read(derived+".log"))==old["actual_raw_bytes"]
        assert r["prior_counts"]==old["full_counts"]==[prior,0,ignored,0,0] and r["prior_groups"]==old["full_groups"]==prior_groups
        assert r["prior_r64_marker_count"]==old["new_markers"] and r["prior_r64_marker_sha"]==old["new_marker_sha"]
        assert old["classification"]=="exact_r63_prior_and_r64_named_inventory"
        inventories[mode]=(r,b)
    zero("r64-joined-guard.exit")
    old=obj("r64-joined-guard.json")
    assert old["classification"]=="all_r64_native_exact_scoped_controls_pass"
    assert old["debug_passed"]==1452 and old["release_six_passed"]==841
    assert old["world_clip_raw_total"]==556 and old["ssao_cpu_focused_debug_raw_files"]==48 and old["ssao_cpu_both_full_profile_marker_exact"] is True
    assert old["stl_official_sha256"]=="0010b9fe64a1166883ec0b9b90d52f3daa21f283aff13254851ee364b46d5c94"
    assert old["retained_r63_joined_sha256"]==H(read("r63-joined-guard.json"))
    results={}
    def bind(mode,name,retained=False):
        inventory,whole=inventories[mode]
        r=inventory["retained_r56_targets" if retained else "new_targets"][name]
        b=read(f"targets/{mode}-{name}.log")
        assert whole.count(b)==1 and H(b)==r["raw_sha"] and len(b)==r["raw_bytes"],name
        return b,r
    zero("r65-physics-guard.exit")
    phys=obj("physics-r65/guard.json")
    assert phys["classification"]=="ordered_additive_controls_pass" and phys["mode"]=="corrected"
    for mode in ("debug","release"):
        for phase,digest in [("legacy","d651eb76324105213a13d86c8bb9ee7da5a7014846f549984ebdd49bc155eb56"),("desired","5f4cb3e8dbe4eb2e8787b8f0717e08de0ca515d17b9a624bafa50c9c28711655")]:
            target="r65-ray-"+phase; b,r=bind(mode,target); prefix=f"physics-r65/{phase}-{mode}"
            zero(prefix+".exit"); assert read(prefix+".log")==b; summary(b,4)
            receipt=phys["profiles"][mode][phase]
            assert receipt["actual_log_sha256"]==H(b) and receipt["passed"]==4 and receipt["markers"]==25
            assert receipt["marker_sha256"]==r["marker_sha"]==D(markers(b))==digest
            results[f"{mode}-{target}"]={"full_sha":H(b),"markers":25,"marker_sha":digest}
    zero("r65-mtl-official.exit"); zero("r65-mtl-corrected.exit"); zero("assets-r65/joined.exit")
    official=read("r65-mtl-official.log")
    assert official==read("assets-r65/official-reference.json") and H(official)=="50aa3ac92af7de179bf92589fa8d2758f5c869586f90bd86c0e97bea2aaaf651"
    ref=json.loads(official); assert ref["classification"]=="official_r188_scoped_mtl_emissive_reference" and len(ref["cases"])==9
    mtl=obj("assets-r65/joined.json")
    assert mtl["classification"]=="all_r65_mtl_corrected_and_exact_retained_r56_controls" and mtl["debug_uses_actual_full_target_blocks"] is True
    assert mtl["old_actual_artifact"]==17897895989 and mtl["old_archive_sha256"]=="154e562af1b9d99fa77464492540ecb581701aaa7f639213c4f6cace26f986ff"
    assert mtl["official_r188_sha256"]==H(official)
    for lane,passed,count,prior_passed,prior_count in [("asset",7,35,7,38),("facade",3,4,2,6)]:
        profiles={}
        for mode in ("debug","release"):
            label=f"{lane}-{mode}"; prefix=f"assets-r65/{label}"; retained=f"assets-r65/prior-{label}"
            for n in (prefix+".exit",prefix+"-receipt.exit",retained+".exit"):zero(n)
            b=read(prefix+".log"); pb=read(retained+".log"); summary(b,passed); summary(pb,prior_passed)
            report=obj(prefix+"-receipt.json"); r=mtl["results"][lane][mode]
            assert report["classification"]=="confirmed_no_gap" and report["baseline_prior_rows_exact"] is True and report["baseline_receipt_sha256"]==R65_OLD[label]
            assert (report["tests"],report["passed"],report["failed"],report["markers"],report["exit"])==(passed,passed,0,count,0)
            assert report["raw_sha256"]==r["new_raw_sha256"]==H(b) and report["raw_bytes"]==len(b)
            assert report["marker_sha_no_lf"]==r["new_marker_sha"]==D(markers(b)) and len(markers(b))==count
            assert report["rows"]==r["new_rows"] and r["guard_receipt_sha256"]==H(read(prefix+"-receipt.json")) and r["old_guard_receipt_sha256"]==R65_OLD[label]
            rows=re.findall(r"R56 [^\r\n]+",pb.decode())
            assert len(rows)==prior_count==r["prior_r56_markers"] and D(rows)==r["prior_r56_marker_sha"]==R56_PINS[lane] and H(pb)==r["prior_r56_raw_sha256"]
            if mode=="debug":
                full,fr=bind(mode,"r65-mtl-"+lane); prior,pr=bind(mode,"r65-prior-r56-mtl-"+lane,True)
                assert full==b and prior==pb and fr["marker_sha"]==r["new_marker_sha"] and pr["marker_sha"]==R56_PINS[lane]
            profiles[mode]=report
            results[f"{mode}-r65-mtl-{lane}"]={"raw_sha":H(b),"marker_sha":r["new_marker_sha"],"markers":count,"retained_r56_sha":H(pb),"retained_r56_marker_sha":D(rows)}
        assert profiles["debug"]["rows"]==profiles["release"]["rows"]
    exits=sorted(root.rglob("*.exit")); assert exits and all(p.read_bytes()==b"0\n" for p in exits)
    print(json.dumps({"schema":"tria-r65-native-combined-actual-joined-v1","classification":"all_r65_native_exact_scoped_controls_pass",
        "debug_passed":1470,"release_six_passed":849,"retained_r64_joined_sha256":H(read("r64-joined-guard.json")),
        "r65_mtl_official_sha256":H(official),"r65_physics_guard_sha256":H(read("physics-r65/guard.json")),
        "r65_new_markers_debug":89,"r65_new_markers_release_six":50,"all_exit_files_zero":len(exits),"bindings":results},sort_keys=True,indent=2))

if __name__=="__main__":
    main()
