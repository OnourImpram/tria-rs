#!/usr/bin/env python3
"""Strict replay of the sole immutable R67 old native actual extraction."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

MAP_SHA="04a3f1904c0304235c01e44a809f021c186ff23cf2f83c3d8ece58c62259b959"
OLD_TEST="b11485af3254bd2693e78420653e648a4bc44c1b"
OLD_HELPER="0ee8abadf1f18e93047dfa9b28106f545c653a8e"
OLD_JOIN="58e9f11c958bd94b5ccfb39e8d91e405bda1a7b6237c3759d1c25ffadaf91ab3"

def H(b):return hashlib.sha256(b).hexdigest()
def record(b):return {"bytes":len(b),"sha256":H(b)}
def require(v,why):
    if not v:raise AssertionError(why)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--old",type=pathlib.Path,required=True)
    p.add_argument("--helpers",type=pathlib.Path,required=True)
    p.add_argument("--map",type=pathlib.Path,required=True)
    a=p.parse_args(); old=a.old.resolve(); h=a.helpers.resolve()
    data=a.map.read_bytes()
    require(H(data)==MAP_SHA,"exact independent original member map")
    m=json.loads(data)
    require(m["schema"]=="tria-r67-native-old-actual-member-map-v1" and m["member_count"]==397 and
            m["original"]=={"artifact":17905205214,"run":51928907469,"job":160553176275,"bytes":225904,
                            "sha256":"20ea07da8d3f54e339e0cabcb19f9568d8f2062926d1c76d9edd77ddf18bda1d"},
            "sole immutable original provider scope")
    wanted=m["members"]
    found={}
    for path in old.rglob("*"):
        require(not path.is_symlink(),"no unexpected symlink in old extraction")
        if path.is_file():found[path.relative_to(old).as_posix()]=record(path.read_bytes())
        else:require(path.is_dir(),"regular old extraction")
    require(found==wanted and len(found)==397,"exact all old member bytes and inventory")
    exits={name:(old/name).read_bytes() for name in found if name.endswith(".exit")}
    red={"render/debug/desired.exit","render/release/desired.exit","physics/desired-check-debug.exit",
         "physics/desired-check-release.exit","assets/debug/desired.exit","assets/release/desired.exit"}
    require(len(exits)==29 and all(v==(b"101\n" if n in red else b"0\n") for n,v in exits.items()) and
            set(n for n,v in exits.items() if v==b"101\n")==red,"exact old six-red/23-zero inventory")
    joined=(old/"joined.json").read_bytes()
    require(H(joined)==OLD_JOIN,"exact original joined guard")
    s=json.loads((old/"source-binding.json").read_bytes())
    for key in ("helper","helper_tree","test_source","test_tree","accepted_main","accepted_tree"):
        require(s[key]==m["source"][key],"exact old source "+key)
    git=lambda *args:subprocess.check_output(["git",*args])
    require(git("rev-parse",OLD_HELPER+"^{tree}").decode().strip()==m["source"]["helper_tree"] and
            git("rev-parse",OLD_TEST+"^{tree}").decode().strip()==m["source"]["test_tree"] and
            git("rev-parse",OLD_HELPER+"^").decode().strip()==OLD_TEST,
            "direct immutable old source objects available")
    paths={"physics":"crates/tria-camera/tests/r67_checked_framing_desired.rs",
           "assets":"crates/tria/tests/r67_gltf_authored_camera_export_desired.rs"}
    guards={"render":h/"render/verify-r67-cpu-dof-odd.py",
            "physics":h/"physics/verify-r67-checked-framing.py",
            "assets":h/"assets/verify-r67-authored-camera-exchange.py"}
    for name,script in guards.items():
        old_rel="scripts/r67-native-old/"+name+"/"+script.name
        require(script.read_bytes()==git("show",OLD_HELPER+":"+old_rel),"exact original owner guard "+name)
    receipts={}
    with tempfile.TemporaryDirectory() as td:
        t=pathlib.Path(td)
        for profile in ("debug","release"):
            d=old/"render"/profile
            for phase in ("legacy","desired"):
                dest=t/f"{profile}-{phase}.json"
                args=["--legacy-receipt",str(d/"legacy-receipt.json")] if phase=="desired" else []
                q=subprocess.run([sys.executable,"-B",str(guards["render"]),"--phase","old-"+phase,
                    "--log",str(d/(phase+".log")),"--exit",str(d/(phase+".exit")),
                    "--raw",str(d/(phase+"-raw")),"--receipt",str(dest),*args],capture_output=True)
                actual=d/(phase+"-receipt.json")
                require(q.returncode==0 and q.stderr==b"" and q.stdout==(d/(phase+"-guard.log")).read_bytes() and
                        dest.read_bytes()==actual.read_bytes(),"exact raw old renderer replay")
                receipts["render/"+profile+"/"+phase]=H(actual.read_bytes())
        for name,rel in paths.items():
            frozen=git("show",OLD_TEST+":"+rel)
            require(record(frozen)=={k:s["test_changes"][rel][k] for k in ("bytes","sha256")},
                    "exact original compiler fixture source, not normalized corrected text")
            f=t/(name+"-old-fixture.rs");f.write_bytes(frozen)
            if name=="physics":
                dest=t/"physics-old.json"
                q=subprocess.run([sys.executable,"-B",str(guards[name]),"--mode","baseline","--dir",str(old/name),
                                  "--fixture",str(f),"--out",str(dest)],capture_output=True)
                require(q.returncode==0 and q.stdout+q.stderr==(old/name/"guard.log").read_bytes() and
                        dest.read_bytes()==(old/name/"guard.json").read_bytes(),"exact old camera missing/baseline replay")
                receipts[name]=H(dest.read_bytes())
            else:
                q=subprocess.run([sys.executable,"-B",str(guards[name]),"--phase","old","--dir",str(old/name),
                                  "--fixture",str(f)],capture_output=True)
                require(q.returncode==0 and not q.stderr and q.stdout==(old/name/"joined.json").read_bytes(),"exact old asset missing/baseline replay")
                receipts[name]=H(q.stdout)
    require(all(record((old/n).read_bytes())==v for n,v in wanted.items()),"old extraction still immutable")
    print(json.dumps({"classification":"exact_immutable_R67_old_native_actual_and_guard_replays",
        "original":m["original"],"source":m["source"],"member_map_sha256":MAP_SHA,"members_exact":397,
        "old_joined_sha256":OLD_JOIN,"old_actual_exit_records":29,"old_actual_expected_red_exits":6,
        "old_actual_healthy_exits":23,"old_prior_healthy_native_tests":52,
        "exact_owner_guard_replays":receipts,"scope":"Offline verification of actual prior native raw/diagnostics only; no native rerun."},sort_keys=True,indent=2))

if __name__=="__main__":main()
