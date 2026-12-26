#!/usr/bin/env python3
"""Join genuine R67 native owner old results; preserve expected red separately."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

ARCHIVE="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
ASSET_GUARD="468a7a6c3aaa52254943fefe532c1054839bb9eb5e3563999223d7707a8533da"
PHYSICS_GUARD="a69e6c2c8de2ae8728c5eb3fc0af88ec57717b7896ac5985f3e7c8d8a3f2a3a0"
RENDER_GUARD="8b1df6a68d86fa113e038140a58c4e6e7cef5eb2ca7c7f3489dc480bc511d152"
MEMBERS={
    "package/build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
    "package/build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
    "package/package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
    "package/LICENSE":"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc",
}

def H(data):
    return hashlib.sha256(data).hexdigest()

def require(ok, detail):
    if not ok:
        raise AssertionError(detail)

def call(script,*args):
    return subprocess.run([sys.executable,"-B",str(script),*map(str,args)],capture_output=True)

def load(path):
    return json.loads(path.read_bytes())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=pathlib.Path,required=True)
    p.add_argument("--helpers",type=pathlib.Path,required=True)
    a=p.parse_args()
    E,Hdir=a.root.resolve(),a.helpers.resolve()
    # There are exactly six intended old red command exits (two runtime and
    # four missing additive compiler APIs). Every wrapper, old control, and
    # strict raw/diagnostic guard must pass. No fake zero exit.
    expected={name+"-owner.exit":0 for name in ("render","physics","assets")}
    expected["render/joined.exit"]=0
    expected["physics/guard.exit"]=0
    expected["assets/official.exit"]=0
    for profile in ("debug","release"):
        for phase in ("legacy","desired"):
            expected[f"render/{profile}/{phase}.exit"]=101 if phase=="desired" else 0
            expected[f"render/{profile}/{phase}-guard.exit"]=0
        expected[f"physics/legacy-{profile}.exit"]=0
        expected[f"physics/desired-check-{profile}.exit"]=101
        for name in ("legacy","desired","r44-asset","r44-native","r53-native"):
            expected[f"assets/{profile}/{name}.exit"]=101 if name=="desired" else 0
    found={q.relative_to(E).as_posix():q.read_bytes() for q in E.rglob("*.exit")}
    require(len(expected)==28 and set(expected)==set(found),"exact scoped exit inventory")
    require(all(found[k]==f"{v}\n".encode() for k,v in expected.items()),"exact healthy/intentional-red exits")
    source=load(E/"source-binding.json")
    require(source["classification"]=="exact_accepted_parent_and_frozen_test_only_source" and
        len(source["test_changes"])==18 and len(source["unchanged_product_anchors"])==6 and
        source["source_map_sha256"]==H((Hdir/"test-only-source-map.json").read_bytes()),"exact pre-runtime source binding")
    ref=load(E/"official-source.json")
    require(ref["archive"]=={"bytes":4490394,"sha256":ARCHIVE} and
        set(ref["members"])==set(MEMBERS)|{"package/examples/jsm/exporters/GLTFExporter.js"},"one exact official r188 archive")
    require(all(ref["members"][k]["sha256"]==v for k,v in MEMBERS.items()) and
        ref["members"]["package/examples/jsm/exporters/GLTFExporter.js"]["git_blob"]=="0e39f51964593a4cc9e7a708b52c4a44cc02fc54","exact official code and exporter identity")
    render=Hdir/"render/verify-r67-cpu-dof-odd.py"
    physics=Hdir/"physics/verify-r67-checked-framing.py"
    assets=Hdir/"assets/verify-r67-authored-camera-exchange.py"
    require((H(render.read_bytes()),H(physics.read_bytes()),H(assets.read_bytes()))==
        (RENDER_GUARD,PHYSICS_GUARD,ASSET_GUARD),"exact three frozen owner guards")
    report={}
    with tempfile.TemporaryDirectory() as td:
        t=pathlib.Path(td)
        render_rows={}
        raw={}
        for profile in ("debug","release"):
            D=E/"render"/profile
            for phase,captures,n,m,size in (("legacy",36,72,37,2121792),("desired",42,84,49,2455632)):
                dest=t/f"render-{profile}-{phase}.json"
                opts=["--legacy-receipt",str(D/"legacy-receipt.json")] if phase=="desired" else []
                q=call(render,"--phase","old-"+phase,"--log",D/(phase+".log"),"--exit",D/(phase+".exit"),
                    "--raw",D/(phase+"-raw"),"--receipt",dest,*opts)
                actual=D/(phase+"-receipt.json")
                require(q.returncode==0 and q.stderr==b"" and q.stdout==(D/(phase+"-guard.log")).read_bytes()
                    and dest.read_bytes()==actual.read_bytes(),f"actual DoF strict replay {profile}/{phase}")
                row=load(actual)
                require(row["classification"]==("confirmed_controls" if phase=="legacy" else "confirmed_old_odd_footprint_gap")
                    and row["captures"]==captures and len(row["raw"])==n and row["markers"]==m,f"DoF complete proof {profile}/{phase}")
                if phase=="desired":
                    require(len(row["pairs"])==6 and all(x["gap"]==1 and x["target_near_red"]==0 and
                        x["reference_outside_red"]>0 and x["outside_diff"]==x["reference_outside_red"] for x in row["pairs"].values()),
                        "genuine old visual failure, healthy authored reference")
                    require(row["same_phase_legacy"]["unchanged"]==72,"same-profile healthy controls unchanged")
                f={name:(D/(phase+"-raw")/name).read_bytes() for name in row["raw"]}
                require(sum(map(len,f.values()))==size and all({"bytes":len(v),"sha256":H(v)}==row["raw"][k] for k,v in f.items()),"actual complete raw bytes")
                raw[profile,phase]=f
                render_rows[profile+"-"+phase]={"receipt_sha256":H(actual.read_bytes()),"captures":captures,"raw_files":n,
                    "raw_bytes":size,"markers":m,"marker_sha256":row["marker_sha256_sorted_no_terminal_lf"],
                    "classification":row["classification"],"pairs":row["pairs"]}
        require(all(raw["debug",phase]==raw["release",phase] for phase in ("legacy","desired")),"exact DoF debug/release whole raw equality")
        render_join=load(E/"render/joined.log")
        require(render_join["classification"]=="confirmed_old_odd_footprint_gap_both_profiles" and
            all(x["debug_release_full_raw_exact"] for x in render_join["profiles"].values()),"exact actual DoF owner join")
        report["render"]={"classification":render_join["classification"],"actual_raw_files":312,
            "actual_raw_bytes":9154848,"actual_old_target_pair_gaps":12,"profiles":render_rows,
            "owner_join_sha256":H((E/"render/joined.log").read_bytes())}
        phys_fixture=pathlib.Path("crates/tria-camera/tests/r67_checked_framing_desired.rs")
        d=t/"physics.json"
        q=call(physics,"--mode","baseline","--dir",E/"physics","--fixture",phys_fixture,"--out",d)
        actual=E/"physics/guard.json"
        require(q.returncode==0 and q.stdout+q.stderr==(E/"physics/guard.log").read_bytes() and d.read_bytes()==actual.read_bytes(),"actual physics guard replay")
        ph=load(actual)
        require(ph["classification"]=="guarded_missing_additive_checked_framing" and ph["mode"]=="baseline","genuine missing checked framing")
        for profile,row in ph["profiles"].items():
            require(row["legacy"]["tests"]==1 and row["legacy"]["markers"]==4 and
                row["legacy"]["marker_sha256"]=="00dc2509f4512d2aadd1db14a9d1420bc2a1b7478d4e14ac02a5091ead8397ed",
                "exact physics healthy legacy witness")
            require(row["missing"]["exit"]==101 and row["missing"]["diagnostic"]=="E0599" and
                row["missing"]["method"]=="frame_aabb_checked" and row["missing"]["receiver"]=="CameraRig","sole checked framing missing API")
        report["physics"]={"classification":ph["classification"],"profiles":ph["profiles"],"owner_guard_sha256":H(actual.read_bytes())}
        fixture=pathlib.Path("crates/tria/tests/r67_gltf_authored_camera_export_desired.rs")
        q=call(assets,"--phase","old","--dir",E/"assets","--fixture",fixture)
        actual=E/"assets/joined.json"
        require(q.returncode==0 and q.stderr==b"" and q.stdout==actual.read_bytes(),"actual asset guard replay")
        ar=load(actual)
        require(ar["classification"]=="guarded_missing_additive_camera_export","genuine missing authored camera export")
        for profile,row in ar["profiles"].items():
            require(row["legacy"]["tests"]==2 and row["legacy"]["markers"]==3 and row["legacy"]["marker_sha256"]==ar["legacy_marker_digest"],
                    "exact camera legacy runtime")
            require(row["desired"]["classification"]=="exact_missing_additive_api" and row["desired"]["code"]=="E0599" and
                "asset_cameras" in row["desired"]["message"],"sole authored camera export missing API")
            require({k:v["tests"] for k,v in row["retained"].items()}=={"r44-asset":8,"r44-native":10,"r53-native":4},"exact retained focused camera tests (no prior full suite)")
            require(row["raw"]["source_bytes"]==1687 and len(row["raw"]["glb"])==3 and
                row["raw"]["source_sha256"]=="ef4dec933ff5b43e1672743860397b2dacf5b0e4d3617238a684f5a0c369eeb1",
                "complete raw old camera exchange control")
        official=ar["official"]["reference"]
        require(official["archiveSha256"]==ref["archive"]["sha256"] and official["exporterSha256"]==
            ref["members"]["package/examples/jsm/exporters/GLTFExporter.js"]["sha256"] and
            official["exporterBlob"]=="0e39f51964593a4cc9e7a708b52c4a44cc02fc54",
            "actual official comparator uses single verified archive")
        report["assets"]={"classification":ar["classification"],"profiles":ar["profiles"],
            "actual_raw_files":10,"official_reference_sha256":ar["official"]["sha256"],
            "owner_guard_sha256":H(actual.read_bytes())}
    print(json.dumps({"schema":"tria-r67-native-old-actual-joined-v1",
        "classification":"all_r67_native_expected_old_gaps_and_healthy_controls",
        "scope":"Three scoped owners only, actual old DoF target loss and compiled missing additive APIs; no product change, corrected runtime, GPU/Web or whole Three parity claim.",
        "source_binding_sha256":H((E/"source-binding.json").read_bytes()),
        "single_official_source_sha256":H((E/"official-source.json").read_bytes()),
        "actual_exit_records_before_own_join":28,"healthy_exits":22,"expected_red_exits":6,
        "expected_red_commands":sorted(k for k,v in expected.items() if v==101),
        "actual_prior_scoped_native_controls_passed":52,"actual_old_visual_target_tests_failed_as_expected":2,
        "actual_missing_api_compile_checks_failed_as_expected":4,"owner_guard_replays_byte_exact":True,
        "owners":report},sort_keys=True,indent=2))

if __name__=="__main__":
    main()
