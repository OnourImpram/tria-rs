#!/usr/bin/env python3
"""Join focused actual V2 native raw/asset evidence to the verified V1 full marker map."""
import argparse,hashlib,json,re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H("\n".join(sorted(rows)).encode())
S=r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
M=r'R63[_ /][^\n]+'
BASE_SHA="e77541f64c23a06c965254019783c6de9dc936ff0eb7fd8356e2f683721bb9f3"

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--v1-map",type=Path,required=True);a=p.parse_args()
    raw=a.v1_map.read_bytes();assert H(raw)==BASE_SHA;old=json.loads(raw)
    assert old["archive_sha256"]=="6c6b6a1ccab2d7b4a54e680f7f0cc9b28a3d972fc3791e2ab14e4acf67bf5d11"
    assert old["prior_native_raw_exact"]==1210 and old["normalized_lint_source"]=="c68ffdb348b72229adec4704c311289ce072938b"
    assert old["full"]["debug"]["passed"]==1430 and old["full"]["release"]["passed"]==821
    def read(name):return (a.root/name).read_bytes()
    def obj(name):return json.loads(read(name))
    def zero(name):assert read(name)==b"0\n",name
    bindings={}
    for mode in ("debug","release"):
        for phase,n in [("legacy",16),("desired",39)]:
            label=f"render/{mode}/{phase}";zero(label+".exit");zero(label+"-guard.exit")
            log=read(label+".log");s=log.decode();assert re.findall(S,s)==[("ok","1","0","0","0","0")]
            marker=re.findall(M,s);v=old["renderer"][mode+"-"+phase]
            assert len(marker)==n==v["markers"] and D(marker)==v["marker_sha"]
            r=obj(label+"-receipt.json");assert r["actual_log_sha256"]==H(log)
            bindings[mode+"-"+phase]={"v1_actual_full_log_sha":old["full"][mode]["sha256"],"v1_actual_target_sha":v["target_sha"],"v2_actual_focus_sha":H(log),"markers":n,"marker_sha":D(marker)}
        label=f"render/{mode}/parity";zero(label+".exit")
        r=obj(label+"-receipt.json");assert r["classification"]=="exact_legacy_and_explicit_baked_diffuse"
        assert [r[k] for k in ["historical_raw_exact","desired_main_raw_exact_old","desired_target_worker_rgba_changed","changed_pixel_occurrences","desired_atomic_raw_exact"]]==[120,98,22,21504,44]
        for phase in ("legacy","desired"):
            assert r[phase+"_receipt_sha256"]==H(read(f"render/{mode}/{phase}-receipt.json"))
    for phase,n in [("legacy",120),("desired",164)]:
        d=obj(f"render/debug/{phase}-receipt.json");r=obj(f"render/release/{phase}-receipt.json")
        assert d["raw_sha256"]==r["raw_sha256"] and len(d["raw_sha256"])==n
        for name,digest in d["raw_sha256"].items():
            l=read(f"render/debug/{phase}-raw/{name}");v=read(f"render/release/{phase}-raw/{name}")
            assert l==v and len(l)==16384 and H(l)==digest
    zero("obj-old-inputs.exit")
    for lane,n,m in [("asset",9,28),("facade",4,15)]:
        label=f"assets/{lane}-release";zero(label+".exit");zero(label+"-guard.exit")
        log=read(label+".log");r=obj(label+"-receipt.json");v=old["assets"][lane]
        assert r["classification"]=="confirmed_no_gap" and r["baseline_prior_rows_exact"] is True
        assert (r["tests"],r["passed"],r["failed"],r["markers"],r["exit"])==(n,n,0,m,0)
        assert r["raw_sha256"]==H(log) and len(log)==r["raw_bytes"]
        assert r["rows"]==v["rows"] and r["marker_sha_no_lf"]==v["marker_sha"] and len(re.findall(M,log.decode()))==m
        bindings["asset-"+lane]={"v1_debug_full_log_sha":old["full"]["debug"]["sha256"],"v1_debug_target_sha":v["target_sha"],"v2_release_focus_sha":H(log),"markers":m,"marker_sha":v["marker_sha"]}
    exits=list(a.root.rglob("*.exit"));assert len(exits)==15 and all(p.read_bytes()==b"0\n" for p in exits),len(exits)
    print(json.dumps({"schema":"tria-r63-native-focused-v2-actual-bind-v1","classification":"focused_actual_pass_exact_prior_full_markers",
      "v1_actual_original_sha":old["archive_sha256"],"v1_full_binding_map_sha":H(raw),
      "v1_full_debug_passed":1430,"v1_full_release_six_passed":821,"v1_prior_native_raw_exact":1210,
      "v2_actual_focused_runtime_commands":6,"v2_actual_focused_passed_tests":17,
      "v2_renderer_raw_per_profile":284,"v2_renderer_debug_release_raw_exact":284,
      "v2_asset_release_tests":13,"all_exit_files_zero":len(exits),"bindings":bindings,
      "scope":"V1 full native actual original remains separate. V2 runs only new focused raw renderer and missing asset release runtime; prior full/official/old-retained outputs are externally independently bound, not repeated."},indent=2,sort_keys=True))
if __name__=="__main__":main()
