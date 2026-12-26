#!/usr/bin/env python3
"""Join actual R63 full, scoped raw, geometry, asset and retained R62 receipts."""
import argparse
import hashlib
import json
import re
from pathlib import Path

H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H("\n".join(sorted(rows)).encode())
MARK=r'R63[_ /][^\n]+'
SUMMARY=r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);a=p.parse_args();root=a.root
    def read(name):return (root/name).read_bytes()
    def obj(name):return json.loads(read(name))
    def zero(name):assert read(name)==b"0\n",name
    def markers(data):return sorted(re.findall(MARK,data.decode()))
    def bind_target(mode,name):
        whole="actual" if mode=="debug" else "release-six"
        zero(whole+".exit")
        raw=read(whole+".log")
        block=read(f"targets/{mode}-{name}.log")
        assert raw.count(block)==1,(mode,name)
        return raw,block
    for phase,profile,whole,view,old_guard,passed,groups,markers_n in [
        ("debug","debug-full","actual","r62-debug-derived-view.log","guard",1430,268,150),
        ("release","release-six","release-six","r62-release-derived-view.log","release-six-guard",821,163,107)]:
        zero(f"r63-{phase}-inventory.exit");zero(old_guard+".exit")
        inventory=obj(f"r63-{phase}-inventory-receipt.json")
        old=obj(old_guard+".json")
        assert inventory["classification"]=="exact_prior_canonical_and_new_target_inventory"
        assert inventory["profile"]==old["profile"]==profile
        assert inventory["full_counts"][0]==passed and inventory["full_groups"]==groups and inventory["new_markers"]==markers_n
        assert inventory["actual_raw_sha256"]==H(read(whole+".log"))
        assert inventory["prior_view_sha256"]==old["actual_raw_sha256"]==H(read(view))
        assert old["native_counts"]==inventory["prior_counts"] and old["summary_count"]==inventory["prior_groups"]
    zero("r62-old-new-bind.exit")
    old_new=obj("r62-old-new-bind.json")
    assert old_new["retained_R61_exact_raw_and_official_files"]==598
    assert old_new["guarded_R62_old_full_raw_files"]==16
    assert old_new["R62_desired_full_raw_files_equal_old"]==16 and old_new["R62_official_receipts_exact"]==4
    results={}
    for mode in ("debug","release"):
        render=root/"render-r63"/mode
        for phase,count in [("legacy",16),("desired",39)]:
            for label in (phase,phase+"-guard"):
                zero(f"render-r63/{mode}/{label}.exit")
            raw,block=bind_target(mode,"r63-lightmap-"+phase)
            focus=(render/f"{phase}.log").read_bytes()
            assert len(markers(block))==count and markers(block)==markers(focus)
            for b in (block,focus):assert re.findall(SUMMARY,b.decode())==[("ok","1","0","0","0","0")]
            report=obj(f"render-r63/{mode}/{phase}-receipt.json")
            assert report["actual_log_sha256"]==H(focus)
            results[f"{mode}-lightmap-{phase}"]={"full_log_sha":H(raw),"exact_target_sha":H(block),"focus_sha":H(focus),"markers":count,"marker_sha":D(markers(block))}
        raw,private=bind_target(mode,"r63-lightmap-private-lib")
        assert len(re.findall(r"(?m)^test baked_lightmap::tests::r63_baked_lightmap_transform_domain \.\.\. ok$",private.decode()))==1
        zero(f"render-r63/{mode}/parity.exit")
        r=obj(f"render-r63/{mode}/parity-receipt.json")
        assert r["classification"]=="exact_legacy_and_explicit_baked_diffuse"
        assert [r[k] for k in ["historical_raw_exact","desired_main_raw_exact_old","desired_target_worker_rgba_changed","changed_pixel_occurrences","desired_atomic_raw_exact"]]==[120,98,22,21504,44]
        assert r["legacy_receipt_sha256"]==H(read(f"render-r63/{mode}/legacy-receipt.json"))
        assert r["desired_receipt_sha256"]==H(read(f"render-r63/{mode}/desired-receipt.json"))
        for phase,n in [("legacy",15),("desired",35)]:
            raw,block=bind_target(mode,"r63-closest-"+phase)
            assert block==read(f"geometry-r63/{phase}-{mode}.log") and len(markers(block))==n
            zero(f"geometry-r63/{phase}-{mode}.exit");zero(f"{mode}-r63-three-{phase}.exit")
            official=read(f"geometry-r63/official-{phase}-{mode}.json")
            assert H(official)=="50176ab5a0ee9cfb5f82b512552c3fe9cf27fa09fba916d0562740cb9d936708"
            results[f"{mode}-closest-{phase}"]={"full_log_sha":H(raw),"exact_target_sha":H(block),"markers":n,"official_sha":H(official)}
        raw,block=bind_target(mode,"r63-closest-rational")
        zero(f"{mode}-r63-rational-guard.exit")
        rational=obj(f"geometry-r63/rational-{mode}-receipt.json")
        assert rational["classification"]=="strict_rational_zero_controls_pass" and rational["passed"]==2 and rational["markers"]==2
        assert rational["actual_log_sha256"]==H(block)
        results[f"{mode}-closest-rational"]={"full_log_sha":H(raw),"exact_target_sha":H(block),"markers":2,"marker_sha":rational["marker_sha256"]}
    # Same complete raw buffers across both actual Rust profiles.
    for phase,expected in [("legacy",120),("desired",164)]:
        l=obj(f"render-r63/debug/{phase}-receipt.json");r=obj(f"render-r63/release/{phase}-receipt.json")
        assert l["raw_sha256"]==r["raw_sha256"] and len(l["raw_sha256"])==expected
        for name,digest in l["raw_sha256"].items():
            left=read(f"render-r63/debug/{phase}-raw/{name}");right=read(f"render-r63/release/{phase}-raw/{name}")
            assert left==right and H(left)==digest and len(left)==16384
    zero("r63-geometry-guard.exit")
    geo=obj("geometry-r63/guard.json");assert geo["classification"]=="additive_controls_pass" and geo["mode"]=="corrected"
    for mode in ("debug","release"):
        for phase in ("legacy","desired"):
            assert geo["profiles"][mode][phase]["actual_log_sha256"]==results[f"{mode}-closest-{phase}"]["exact_target_sha"]
    zero("r63-obj-old-inputs.exit");zero("r63-obj-official.exit")
    off=read("r63-obj-official.log")
    assert H(off)=="cc1c6145f2a009a571b3dbe5a53e47e3fc6a2e402a211448ca7cf107a6c42a71"
    assert json.loads(off)["classification"]=="official_r188_scoped_reference_exact"
    for lane,n,m in [("asset",9,28),("facade",4,15)]:
        raw,block=bind_target("debug","r63-obj-"+lane)
        assert block==read(f"assets-r63/{lane}-debug.log")
        q=[]
        for mode in ("debug","release"):
            label=f"assets-r63/{lane}-{mode}"
            zero(label+".exit");zero(label+"-receipt.exit")
            r=obj(label+"-receipt.json")
            assert r["classification"]=="confirmed_no_gap" and r["baseline_prior_rows_exact"] is True
            assert (r["tests"],r["passed"],r["failed"],r["markers"],r["exit"])==(n,n,0,m,0)
            b=read(label+".log");assert H(b)==r["raw_sha256"] and len(b)==r["raw_bytes"]
            assert len(markers(b))==m and D(markers(b))==r["marker_sha_no_lf"]
            q.append(r)
        assert q[0]["rows"]==q[1]["rows"] and q[0]["marker_sha_no_lf"]==q[1]["marker_sha_no_lf"]
        results["obj-"+lane]={"full_log_sha":H(raw),"exact_debug_target_sha":H(block),"release_focus_sha":H(read(f"assets-r63/{lane}-release.log")),"markers_per_profile":m,"marker_sha":q[0]["marker_sha_no_lf"]}
    exits=sorted(root.rglob("*.exit"))
    assert exits and all(p.read_bytes()==b"0\n" for p in exits)
    print(json.dumps({"schema":"tria-r63-native-combined-actual-joined-v1","classification":"all_native_exact_scoped_controls_pass",
        "debug_passed":1430,"release_six_passed":821,"r62_retained_previous_raw_files":598,
        "r63_lightmap_raw_files_per_profile":284,"r63_lightmap_debug_release_equal":284,
        "r63_closest_official_common_words_per_profile_phase":91,"r63_obj_official_exact_prior_sha":H(off),
        "all_exit_files_zero":len(exits),"bindings":results},sort_keys=True,indent=2))

if __name__=="__main__":main()
