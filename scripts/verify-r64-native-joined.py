#!/usr/bin/env python3
"""Bind actual R64 full logs, immutable R63 derived-view guards and all R64 owner scopes."""
import argparse
import hashlib
import json
import re
from pathlib import Path

H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H("\n".join(sorted(rows)).encode())
MARK=r"R64[_ /][^\n]+"
SUMMARY=r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
OLD_PINS={
 "geometry-debug":"5c00d01ec8d06cd7cc55573e030fe2137376342bf5cda6a29f0bfce8a5f937b9",
 "geometry-release":"9446b5d62a631d472433b71467117c5a47e767e5358320b90a61b35f49a3a35f",
 "facade-debug":"cf8af3fb62e3c7c870a98f9048f61332ad8b7fe5fcefb1840bb2a542dc860085",
 "facade-release":"72c1023d06bfc627049369f17c423451e082c575862f8319ca442b90677ad161",
}

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);a=p.parse_args();root=a.root
    def read(n):return (root/n).read_bytes()
    def obj(n):return json.loads(read(n))
    def zero(n):assert read(n)==b"0\n",n
    def markers(raw):return sorted(re.findall(MARK,raw.decode()))
    def summary(raw,passed,filtered=0):assert re.findall(SUMMARY,raw.decode())==[("ok",str(passed),"0","0","0",str(filtered))]
    inventories={}
    for mode,raw,derived,passed,ignored,groups,markers_n,prior in [
        ("debug","r64-actual","actual",1452,13,278,154,1430),
        ("release","r64-release-six","release-six",841,12,172,150,821)]:
        zero(raw+".exit");zero(derived+".exit");zero(f"r64-{mode}-inventory.exit");zero(f"r63-{mode}-inventory.exit")
        r=obj(f"r64-{mode}-inventory-receipt.json");old=obj(f"r63-{mode}-inventory-receipt.json")
        assert r["classification"]=="exact_r63_prior_and_r64_named_inventory"
        assert r["full_counts"]==[passed,0,ignored,0,0] and r["full_groups"]==groups and r["new_markers"]==markers_n
        assert r["actual_raw_sha256"]==H(read(raw+".log")) and r["actual_raw_bytes"]==len(read(raw+".log"))
        assert r["prior_view_sha256"]==H(read(derived+".log"))==old["actual_raw_sha256"]
        assert r["prior_counts"]==old["full_counts"] and r["prior_counts"][0]==prior
        assert r["prior_groups"]==old["full_groups"]
        assert old["classification"]=="exact_prior_canonical_and_new_target_inventory"
        inventories[mode]=(r,read(raw+".log"))
    zero("r63-joined-guard.exit")
    accepted=obj("r63-joined-guard.json")
    assert accepted["classification"]=="all_native_exact_scoped_controls_pass" and accepted["debug_passed"]==1430 and accepted["release_six_passed"]==821
    assert accepted["r62_retained_previous_raw_files"]==598 and accepted["r63_lightmap_debug_release_equal"]==284
    results={}
    def bind(mode,name):
        inventory,whole=inventories[mode];r=inventory["new_targets"][name]
        block=read(f"targets/{mode}-{name}{'-lib' if name=='r64-world-clip-private' else ''}.log")
        assert whole.count(block)==1 and H(block)==r["raw_sha"] and len(block)==r["raw_bytes"],name
        return block,r
    # World-cutaway focused evidence is necessary because legacy/desired raw
    # filenames overlap. Keep entire full target blocks separate and bind all
    # genuine focused markers, not just a terminal count.
    zero("r64-world-clip-corrected.exit")
    joined=obj("render-r64/joined.json")
    assert joined["classification"]=="confirmed_no_gap_with_exact_legacy_and_retained_bytes"
    assert joined["profiles_raw_exact"] is True and joined["raw_total"]==556 and joined["raw_per_profile"]==278
    for mode in ("debug","release"):
        for lane,phase,name,count in [
            ("main","legacy","r64-world-clip-legacy",16),("main","desired","r64-world-clip-desired",26),
            ("varying","legacy","r64-world-clip-varying-legacy",1),("varying","desired","r64-world-clip-varying-desired",1)]:
            prefix=f"render-r64/{lane}-{mode}-{phase}"
            zero(prefix+".exit");zero(prefix+"-guard.exit")
            block,r=bind(mode,name);focus=read(prefix+".log")
            summary(block,1);summary(focus,1)
            assert markers(block)==markers(focus) and len(markers(block))==count and D(markers(block))==r["marker_sha"]
            report=obj(prefix+".json")
            assert report["actual_log_sha256"]==H(focus)
            results[f"{mode}-{name}"]={"full_sha":H(block),"focused_sha":H(focus),"marker_sha":D(markers(block)),"markers":count}
        private,r=bind(mode,"r64-world-clip-private")
        assert len(re.findall(r"(?m)^test world_clip::tests::widened_halfspace_and_coplanar_perspective_weights \.\.\. ok$",private.decode()))==1
        results[f"{mode}-r64-world-clip-private"]={"full_sha":H(private),"passed_delta":1}
    # Physics has no separate raw bytes. Invoke exact owner guards over the
    # complete actual full target blocks, not duplicate native programs.
    zero("r64-physics-guard.exit")
    phys=obj("physics-r64/guard.json")
    assert phys["classification"]=="additive_controls_pass" and phys["mode"]=="corrected"
    for mode in ("debug","release"):
        for phase,name,passed,count in [("legacy","r64-primitive-overlap-legacy",2,30),("desired","r64-primitive-overlap-desired",3,32)]:
            block,r=bind(mode,name)
            p=f"physics-r64/{phase}-{mode}"
            zero(p+".exit");assert read(p+".log")==block
            report=phys["profiles"][mode][phase]
            assert report["actual_log_sha256"]==H(block) and report["passed"]==passed and report["markers"]==count
            assert report["marker_sha256"]==r["marker_sha"]==D(markers(block))
            results[f"{mode}-{name}"]={"full_sha":H(block),"marker_sha":r["marker_sha"],"markers":count}
        block,r=bind(mode,"r64-primitive-overlap-wide")
        zero(f"r64-physics-wide-{mode}-guard.exit")
        report=obj(f"physics-r64/wide-{mode}-receipt.json")
        assert report["classification"]=="exact_spherical_boundary_controls_pass" and report["actual_log_sha256"]==H(block)
        assert report["passed"]==2 and report["markers"]==2 and report["represented_controls"]==36
        assert report["marker_sha256"]==r["marker_sha"]
        results[f"{mode}-r64-primitive-overlap-wide"]={"full_sha":H(block),"marker_sha":r["marker_sha"],"markers":2}
    # STL genuine old profile receipts and independently executed pinned r188.
    zero("r64-stl-old-inputs.exit");zero("r64-stl-official.exit")
    official=read("r64-stl-official.log")
    assert H(official)=="0010b9fe64a1166883ec0b9b90d52f3daa21f283aff13254851ee364b46d5c94"
    assert json.loads(official)["classification"]=="official_r188_scoped_magics_stl_reference"
    for lane,passed,count in [("geometry",6,13),("facade",2,4)]:
        profiles={}
        for mode in ("debug","release"):
            prefix=f"assets-r64/{lane}-{mode}"
            zero(prefix+".exit");zero(prefix+"-receipt.exit")
            raw=read(prefix+".log");summary(raw,passed)
            report=obj(prefix+"-receipt.json")
            assert report["classification"]=="confirmed_no_gap" and report["baseline_prior_rows_exact"] is True
            assert report["baseline_receipt_sha256"]==OLD_PINS[f"{lane}-{mode}"]
            assert (report["tests"],report["passed"],report["failed"],report["markers"],report["exit"])==(passed,passed,0,count,0)
            assert report["raw_sha256"]==H(raw) and report["raw_bytes"]==len(raw) and len(markers(raw))==count
            assert report["marker_sha_no_lf"]==D(markers(raw))
            if lane=="geometry" or mode=="debug":
                block,r=bind(mode,"r64-stl-"+lane)
                assert raw==block and report["marker_sha_no_lf"]==r["marker_sha"]
            profiles[mode]=report
            results[f"{mode}-r64-stl-{lane}"]={"raw_sha":H(raw),"marker_sha":report["marker_sha_no_lf"],"markers":count}
        assert profiles["debug"]["rows"]==profiles["release"]["rows"]
    # CPU SSAO scoped external raw proof binds the complete actual debug and
    # release-six test marker inventories. Only a focused raw debug capture is
    # asserted here, not externally identical release buffers.
    zero("r64-ssao-cpu-corrected.exit")
    for n in ("pure","actual","guard","old-new"):zero(f"r64-ssao-cpu/{n}.exit")
    pure=read("r64-ssao-cpu/pure.log");actual=read("r64-ssao-cpu/actual.log")
    summary(pure,1,1);summary(actual,1,1)
    combined=sorted(markers(pure)+markers(actual));assert len(combined)==29
    verified=obj("r64-ssao-cpu/verified.json")
    assert verified["verified"] is True and verified["scope"]=="cpu" and verified["classification"]=="green"
    assert verified["redModes"]==0 and verified["rowCount"]==24 and verified["rawFiles"]==48
    raw_dir=root/"r64-ssao-cpu/raw"
    paths={p.name:p for p in raw_dir.iterdir()}
    assert set(paths)==set(verified["raw"]) and len(paths)==48
    for name,p in paths.items():
        data=p.read_bytes();r=verified["raw"][name]
        assert p.is_file() and not p.is_symlink() and len(data)==r["bytes"]==65536 and H(data)==r["sha256"]
    # The exact independent old/new guard is run by the owner helper.
    old_new=obj("r64-ssao-cpu/old-new.json")
    assert old_new["verified"] is True and old_new["scope"]=="cpu" and old_new["unexpected"]==[]
    assert (old_new["oldRawFiles"],old_new["currentRawFiles"],old_new["requiredExactRetained"],old_new["intendedChangedToCold"],old_new["genuineBlockerControls"])==(48,48,40,4,4)
    assert read("r64-ssao-cpu/terminal.txt")==b"R64_SSAO_CORRECTED_FAILURES scope=cpu count=0\n"
    for mode in ("debug","release"):
        block,r=bind(mode,"r64-ssao-cpu");summary(block,2)
        assert markers(block)==combined and r["marker_sha"]==D(combined)
        results[f"{mode}-r64-ssao-cpu"]={"full_sha":H(block),"focused_debug_marker_sha":D(combined),"markers":29}
    exits=sorted(root.rglob("*.exit"))
    assert exits and all(p.read_bytes()==b"0\n" for p in exits)
    print(json.dumps({"schema":"tria-r64-native-combined-actual-joined-v1","classification":"all_r64_native_exact_scoped_controls_pass",
        "debug_passed":1452,"release_six_passed":841,"retained_r63_joined_sha256":H(read("r63-joined-guard.json")),
        "world_clip_raw_total":556,"stl_official_sha256":H(official),"ssao_cpu_focused_debug_raw_files":48,
        "ssao_cpu_both_full_profile_marker_exact":True,"all_exit_files_zero":len(exits),"bindings":results},sort_keys=True,indent=2))
if __name__=="__main__":
    main()
