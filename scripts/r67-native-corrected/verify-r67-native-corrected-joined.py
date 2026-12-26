#!/usr/bin/env python3
"""Join actual corrected R67 native owner proofs against the immutable old original."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

RENDER_GUARD="8b1df6a68d86fa113e038140a58c4e6e7cef5eb2ca7c7f3489dc480bc511d152"
PHYSICS_GUARD="a69e6c2c8de2ae8728c5eb3fc0af88ec57717b7896ac5985f3e7c8d8a3f2a3a0"
ASSET_GUARD="468a7a6c3aaa52254943fefe532c1054839bb9eb5e3563999223d7707a8533da"
ASSET_OLD_NEW="eac839b3d009c84eb996c96770801ded7de7a5ba31502da471160a2f8ce44c18"
OLD_MAP="04a3f1904c0304235c01e44a809f021c186ff23cf2f83c3d8ece58c62259b959"

def H(b):return hashlib.sha256(b).hexdigest()
def require(ok,why):
    if not ok:raise AssertionError(why)
def load(p):return json.loads(p.read_bytes())
def call(p,*args):return subprocess.run([sys.executable,"-B",str(p),*map(str,args)],capture_output=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=pathlib.Path,required=True)
    p.add_argument("--old",type=pathlib.Path,required=True)
    p.add_argument("--helpers",type=pathlib.Path,required=True)
    a=p.parse_args();E,O,Hdir=a.root.resolve(),a.old.resolve(),a.helpers.resolve()
    expected={name+"-owner.exit" for name in ("render","physics","assets")}
    expected|={"render/joined.exit","physics/guard.exit","assets/official.exit"}
    for profile in ("debug","release"):
        for phase in ("legacy","desired"):
            expected|={f"render/{profile}/{phase}.exit",f"render/{profile}/{phase}-guard.exit",f"physics/{phase}-{profile}.exit"}
        for label in ("legacy","desired","r44-asset","r44-native","r53-native"):
            expected.add(f"assets/{profile}/{label}.exit")
    found={p.relative_to(E).as_posix():p.read_bytes() for p in E.rglob("*.exit")}
    require(len(expected)==28 and set(found)==expected and all(x==b"0\n" for x in found.values()),
            "all 28 actual corrected scoped exits green before own join")
    source=load(E/"corrected-source-binding.json")
    require(source["classification"]=="exact_normalized_R67_corrected_source_and_fixtures" and
        len(source["fixture_pins"])==9,"exact source and nine normalized fixture pins")
    ref=load(E/"official-source.json")
    require(ref==load(O/"official-source.json"),"exact single official r188 archive and member receipt as prior")
    oldmap=Hdir/"r67-native-old-actual-map.json"
    require(H(oldmap.read_bytes())==OLD_MAP,"exact old member map pin")
    oldguard=Hdir/"verify-r67-native-old-retained.py"
    q=call(oldguard,"--old",O,"--helpers",Hdir,"--map",oldmap)
    require(q.returncode==0 and q.stderr==b"" and q.stdout==(E/"old-binding.json").read_bytes(),
            "all old member hashes and exact old raw/diagnostic guards replay after current runtime")
    oldbinding=load(E/"old-binding.json")
    require(oldbinding["classification"]=="exact_immutable_R67_old_native_actual_and_guard_replays" and
        oldbinding["members_exact"]==397 and oldbinding["old_prior_healthy_native_tests"]==52,"old original scope")
    g_render=Hdir/"render/verify-r67-cpu-dof-odd.py"
    g_physics=Hdir/"physics/verify-r67-checked-framing.py"
    g_assets=Hdir/"assets/verify-r67-authored-camera-exchange.py"
    g_asset_old_new=Hdir/"assets/verify-r67-authored-camera-old-new.py"
    require(tuple(H(x.read_bytes()) for x in (g_render,g_physics,g_assets,g_asset_old_new))==
            (RENDER_GUARD,PHYSICS_GUARD,ASSET_GUARD,ASSET_OLD_NEW),"exact frozen owner guards")
    outputs={}
    with tempfile.TemporaryDirectory() as td:
        t=pathlib.Path(td)
        raw={};profiles={}
        for profile in ("debug","release"):
            D=E/"render"/profile;before=O/"render"/profile
            for phase,n,mc,size,changed in (("legacy",72,37,2121792,0),("desired",84,49,2455632,6)):
                dest=t/f"render-{profile}-{phase}.json"
                extra=["--legacy-receipt",D/"legacy-receipt.json"] if phase=="desired" else []
                q=call(g_render,"--phase","corrected-"+phase,"--log",D/(phase+".log"),
                      "--exit",D/(phase+".exit"),"--raw",D/(phase+"-raw"),
                      "--old-receipt",before/(phase+"-receipt.json"),"--receipt",dest,*extra)
                actual=D/(phase+"-receipt.json")
                require(q.returncode==0 and q.stderr==b"" and q.stdout==(D/(phase+"-guard.log")).read_bytes() and
                        dest.read_bytes()==actual.read_bytes(),"corrected DoF strict raw receipt replay")
                current=load(actual);prior=load(before/(phase+"-receipt.json"))
                require(current["classification"]=="confirmed_corrected" and current["exit"]==0 and
                        len(current["raw"])==n and current["markers"]==mc and current["captures"]==n//2,
                        "corrected complete DoF scope")
                files={k:(D/(phase+"-raw")/k).read_bytes() for k in current["raw"]}
                previous={k:(before/(phase+"-raw")/k).read_bytes() for k in prior["raw"]}
                delta={k for k,v in files.items() if v!=previous[k]}
                expected_delta={f"{case}-target-blur-w{workers}.rgba" for case in
                    ("odd-column","odd-row","both-odd-pixel") for workers in (1,4)} if phase=="desired" else set()
                require(set(files)==set(previous) and delta==expected_delta and len(delta)==changed and
                        sum(map(len,files.values()))==size,"absolute old/new complete byte scope")
                if phase=="desired":
                    require(len(current["pairs"])==6 and all(x["gap"]==0 and x["outside_diff"]==0 and
                        x["target_near_red"]>0 and x["reference_outside_red"]==prior["pairs"][k]["reference_outside_red"]
                        for k,x in current["pairs"].items()),"all six previously absent near objects restored")
                    require(current["same_phase_legacy"]["unchanged"]==72,"same-run legacy control exact")
                raw[profile,phase]=files
                profiles[profile+"-"+phase]={"receipt_sha256":H(actual.read_bytes()),"raw_files":n,"raw_bytes":size,
                    "markers":mc,"marker_sha256":current["marker_sha256_sorted_no_terminal_lf"],
                    "historical_unchanged":n-changed,"historical_changed":sorted(delta),"pairs":current["pairs"]}
        require(all(raw["debug",phase]==raw["release",phase] for phase in ("legacy","desired")),"exact corrected DoF complete profile bytes")
        require(load(E/"render/joined.log")["classification"]=="confirmed_corrected_odd_footprint_both_profiles","actual corrected DoF owner join")
        outputs["render"]={"actual_corrected_tests":4,"retained_legacy_tests":2,"raw_files":312,"raw_bytes":9154848,
            "corrected_target_pair_gaps":0,"restored_target_rows":12,"raw_debug_release_exact":True,
            "profiles":profiles,"owner_join_sha256":H((E/"render/joined.log").read_bytes())}
        fixture=pathlib.Path("crates/tria-camera/tests/r67_checked_framing_desired.rs")
        dest=t/"physics.json"
        q=call(g_physics,"--mode","corrected","--dir",E/"physics","--fixture",fixture,"--out",dest)
        actual=E/"physics/guard.json"
        require(q.returncode==0 and q.stdout+q.stderr==(E/"physics/guard.log").read_bytes() and dest.read_bytes()==actual.read_bytes(),
                "exact current camera guard replay")
        ph=load(actual);prior=load(O/"physics/guard.json")
        require(ph["classification"]=="checked_perspective_framing_controls_pass" and ph["mode"]=="corrected" and
            prior["classification"]=="guarded_missing_additive_checked_framing","exact old/new camera scope")
        for profile,row in ph["profiles"].items():
            current=row["legacy"];old=prior["profiles"][profile]["legacy"]
            require(all(current[k]==old[k] for k in ("tests","markers","marker_sha256","named_rows")) and
                (current["tests"],current["markers"],current["marker_sha256"])==(1,4,"00dc2509f4512d2aadd1db14a9d1420bc2a1b7478d4e14ac02a5091ead8397ed"),
                "exact current/old camera legacy test identities and markers")
            require((row["desired"]["tests"],row["desired"]["markers"],row["desired"]["marker_sha256"])==
                (3,23,"b108f70e671ab91865efa454f9ae3c0434e0cfdac144870d155a658a382f326e"),"exact new 23 checked-framing witnesses")
        outputs["physics"]={"actual_corrected_tests":8,"retained_legacy_tests":2,"profiles":ph["profiles"],
            "old_guard_sha256":H((O/"physics/guard.json").read_bytes()),"owner_guard_sha256":H(actual.read_bytes())}
        # Original owner supplied strict old-new replay performs a second
        # source/GLB/marker/reference verification and requires all 9 new
        # full raw files exactly equal across profiles. Read actual old
        # receipt directly from the verified immutable extraction.
        asset_report=t/"asset-old-new.json"
        q=call(g_asset_old_new,"--old-receipt",O/"assets/joined.json","--dir",E/"assets",
               "--fixture",pathlib.Path("crates/tria/tests/r67_gltf_authored_camera_export_desired.rs"),
               "--guard",g_assets,"--out",asset_report)
        require(q.returncode==0 and q.stderr==b"", "exact asset authored-camera old/new strict guard: "+q.stdout.decode(errors="replace"))
        ar=load(asset_report)
        require(ar["classification"]=="authored_camera_exchange_old_new_exact" and
            ar["actual_healthy_legacy_and_retained"]==48 and ar["actual_new_test_count"]==6 and
            ar["old_new_legacy_raw_exact_count"]==10 and ar["corrected_debug_release_complete_raw_exact_count"]==9 and
            ar["official_reference_unchanged"] is True,"exact full asset old/new scope")
        require((E/"assets/official.log").read_bytes()==(O/"assets/official.log").read_bytes(),"exact actual official reference output")
        for profile in ("debug","release"):
            current=E/"assets"/profile/"raw";prior=O/"assets"/profile/"raw"
            require(len(list(prior.iterdir()))==5 and len(list(current.iterdir()))==9 and
                    all((current/n.name).read_bytes()==n.read_bytes() for n in prior.iterdir()),"actual old asset raw bytes exact")
        outputs["assets"]={"actual_corrected_tests":54,"retained_legacy_and_prior_tests":48,"old_new":ar,
            "old_new_receipt_sha256":H(asset_report.read_bytes()),"owner_guard_sha256":H((E/"assets/joined.json").read_bytes())}
    print(json.dumps({"schema":"tria-r67-native-corrected-actual-joined-v1",
        "classification":"all_r67_native_corrected_and_exact_retained_controls",
        "scope":"Scoped native CPU DoF, camera framing, and native authored GLB camera export; no whole-workspace or GPU/Web parity claim.",
        "actual_exit_records_before_own_join":28,"all_actual_scoped_exits_zero":True,
        "actual_corrected_scoped_native_tests":66,"actual_healthy_old_native_tests_retained":52,
        "actual_desired_scoped_native_tests":14,
        "old_original_binding_sha256":H((E/"old-binding.json").read_bytes()),
        "current_source_binding_sha256":H((E/"corrected-source-binding.json").read_bytes()),
        "single_official_source_sha256":H((E/"official-source.json").read_bytes()),"owners":outputs},
        sort_keys=True,indent=2))

if __name__=="__main__":main()
