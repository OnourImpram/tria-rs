#!/usr/bin/env python3
"""Preserve actual R65 full outputs; remove only four exact R65 target blocks for R64 replay."""
import argparse
import hashlib
import json
import re
from pathlib import Path

P = Path
H = lambda b: hashlib.sha256(b).hexdigest()
D = lambda rows: H("\n".join(sorted(rows)).encode())
R64_GUARD_SHA = "fc6107254b227d026bbac4a8fc228c9c115e01321d4657fd537e1c4f96e75fba"
R63_GUARD_SHA = "8ad7caa7540d061dc39c6ee975da3dc3e691c6f71f4be47ad0dd5a12f5ceb2ff"
SUMMARY = r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
TEST = r'(?m)^test (.+?) \.\.\. [^\n]*$'
R65_MARKER = r'R65[_ /][^\n]+'
PRIOR_MARKER = r'R(?:[1-5]\d|6[0-4]|[1-9])[_ /][^\n]+'
PRIOR = {
    "debug-full": {"counts": [1452,0,13,0,0], "groups": 278, "named": 277, "markers": 154},
    "release-six": {"counts": [841,0,12,0,0], "groups": 172, "named": 171, "markers": 150},
}
TARGETS = {
    ("tria-assets", "tests/r65_mtl_emissive_map.rs"):
        ("r65-mtl-asset", False, 7, 35, "8a534ffef8656f072b7bf26b63e1168bdf00b609245de707e0c2574d914a5a8d",
         ["r65_prior_diffuse_and_omitted_emissive_options", "r65_desired_independent_slots_and_literal_names",
          "r65_desired_complete_triplet_transforms", "r65_desired_unresolved_and_zero_factor",
          "r65_desired_replacement_is_slot_local", "r65_desired_malformed_triplets_reject_before_resolver",
          "r65_desired_mixed_map_resource_limits"]),
    ("tria", "tests/r65_mtl_emissive_map.rs"):
        ("r65-mtl-facade", False, 3, 4, None,
         ["r65_prior_independent_baked_and_white_cpu_glb", "r65_prior_zero_emission_is_not_promoted_by_map",
          "r65_desired_emissive_cpu_and_glb_match_baked"]),
    ("tria-physics", "tests/r65_ordered_raycast_legacy.rs"):
        ("r65-ray-legacy", True, 4, 25, "d651eb76324105213a13d86c8bb9ee7da5a7014846f549984ebdd49bc155eb56",
         ["r65_legacy_ordered_raycast_"+s for s in ("ordinary","numeric_ties","long_cutoff","domain_state")]),
    ("tria-physics", "tests/r65_ordered_raycast_desired.rs"):
        ("r65-ray-desired", True, 4, 25, "5f4cb3e8dbe4eb2e8787b8f0717e08de0ca515d17b9a624bafa50c9c28711655",
         ["r65_desired_ordered_raycast_"+s for s in ("ordinary","numeric_ties","long_cutoff","domain_state")]),
}
R56 = {
    ("tria-assets", "tests/r56_mtl_map_transform.rs"): ("r65-prior-r56-mtl-asset",7,38,"618c6c2992370fb4425bc669ff13ffc3d1eaad7c712dbbbb73e0f7d64e603421"),
    ("tria", "tests/r56_mtl_map_transform.rs"): ("r65-prior-r56-mtl-facade",2,6,"6bb60f186d1e4eb4b2a0852c40872cca43c46edf5d9790dcb7ec9cf7c568a834"),
}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("log",type=P); p.add_argument("exit",type=P)
    p.add_argument("--profile",choices=tuple(PRIOR),required=True)
    p.add_argument("--extract",type=P,required=True); p.add_argument("--prior-view",type=P,required=True)
    p.add_argument("--receipt",type=P,required=True)
    p.add_argument("--r63-guard",type=P,required=True); p.add_argument("--r64-guard",type=P,required=True)
    a=p.parse_args()
    assert a.log.resolve()!=a.prior_view.resolve() and not a.prior_view.exists()
    assert a.exit.read_bytes()==b"0\n"
    g63=a.r63_guard.read_bytes(); g64=a.r64_guard.read_bytes()
    assert H(g63)==R63_GUARD_SHA and H(g64)==R64_GUARD_SHA
    ns={"__name__":"retained_r63"}; exec(compile(g63,str(a.r63_guard),"exec"),ns)
    counts,split=ns["counts"],ns["split"]
    raw=a.log.read_bytes(); s=raw.decode()
    release=a.profile=="release-six"; label="release" if release else "debug"
    prior=PRIOR[a.profile]; expect={k:v for k,v in TARGETS.items() if not release or v[1]}
    added=sum(v[2] for v in expect.values()); wanted_rows=sum(v[3] for v in expect.values())
    assert (added,len(expect),wanted_rows)==((8,2,50) if release else (18,4,89))
    current_counts,groups=counts(s); wanted=prior["counts"].copy(); wanted[0]+=added
    assert (current_counts,groups)==(wanted,prior["groups"]+len(expect)),(current_counts,groups)
    prefix,blocks,order=split(s)
    assert len(blocks)==prior["named"]+len(expect) and set(expect)<=set(blocks)
    assert (set(R56)&set(blocks))==(set() if release else set(R56))
    all_new=re.findall(R65_MARKER,s); assert len(all_new)==wanted_rows
    old_rows=re.findall(PRIOR_MARKER,s)
    r64_rows=re.findall(r"R64[_ /][^\n]+",s)
    assert len(r64_rows)==prior["markers"]
    a.extract.mkdir(parents=True,exist_ok=True)
    receipts={}; retained={}; seen=[]; parts=[prefix]
    for k in order:
        b=blocks[k]
        if k in expect:
            name,_,passed,n,digest,names=expect[k]
            assert re.findall(SUMMARY,b)==[("ok",str(passed),"0","0","0","0")],k
            assert sorted(re.findall(TEST,b))==sorted(names),k
            assert not re.findall(PRIOR_MARKER,b),k
            rows=re.findall(R65_MARKER,b); assert len(rows)==n,k
            if digest is not None: assert D(rows)==digest,(k,D(rows),digest)
            else:
                # Exact prior CPU coverage from original independent actual old.
                assert set(rows)>={"R65_MTL_CPU_PRIOR coverage=2400 white_diff=2400 endpoints_exact=true workers_exact=true glb_exact=true",
                      "R65_MTL_CPU_ZERO coverage=2400 no_factor_promotion=true rgba_depth_exact=true glb_exact=true",
                      "R65_MTL_CPU_TARGET old=false selected=true coverage=2400 baked_diff=0 plain_diff=2400 depth_exact=true"}
                assert len([r for r in rows if re.fullmatch(r"R65_MTL_CPU_EXACT glb_bytes=[1-9]\d* four_emissive_slots=true transform_exact=true workers_exact=true rgba_depth_exact=true",r)])==1
            data=b.encode(); assert raw.count(data)==1
            out=a.extract/f"{label}-{name}.log"; assert not out.exists(); out.write_bytes(data)
            receipts[name]={"passed":passed,"markers":n,"marker_sha":D(rows),"raw_bytes":len(data),"raw_sha":H(data),"independent_owner_guard_required":True}
            seen+=rows
        else:
            assert not re.findall(R65_MARKER,b),k
            parts.append(b)
            if k in R56:
                name,passed,n,digest=R56[k]; rows=re.findall(r"R56 [^\r\n]+",b)
                assert re.findall(SUMMARY,b)==[("ok",str(passed),"0","0","0","0")],k
                assert len(rows)==n and D(rows)==digest,k
                data=b.encode(); assert raw.count(data)==1
                out=a.extract/f"{label}-{name}.log"; assert not out.exists(); out.write_bytes(data)
                retained[name]={"passed":passed,"markers":n,"marker_sha":D(rows),"raw_bytes":len(data),"raw_sha":H(data)}
    assert sorted(seen)==sorted(all_new)
    old="".join(parts); data=old.encode()
    assert counts(old)==(prior["counts"],prior["groups"])
    assert len(split(old)[1])==prior["named"]
    assert not re.findall(R65_MARKER,old) and re.findall(PRIOR_MARKER,old)==old_rows
    assert a.log.read_bytes()==raw
    a.prior_view.write_bytes(data)
    ans={"schema":"tria-r65-native-full-exact-prior-view-v1","classification":"exact_r64_prior_and_r65_named_inventory","profile":a.profile,
         "actual_raw_sha256":H(raw),"actual_raw_bytes":len(raw),"actual_exit":0,"full_counts":current_counts,"full_groups":groups,"full_named":len(blocks),
         "new_passed":added,"new_markers":wanted_rows,"new_marker_sha":D(all_new),"new_targets":receipts,"retained_r56_targets":retained,
         "prior_actual":{"run":51903659720,"artifact":17895510128,"archive_sha256":"2eadd56f204ff57bb56b48b7bed3109c8330f16ee33fa2ec972836abbff8b035"},
         "prior_view_sha256":H(data),"prior_view_bytes":len(data),"prior_counts":prior["counts"],"prior_groups":prior["groups"],"prior_named":prior["named"],
         "prior_r64_marker_count":len(r64_rows),"prior_r64_marker_sha":D(r64_rows),"retained_r63_guard_sha256":H(g63),"retained_r64_guard_sha256":H(g64),
         "scope":"Only exact new R65 integration targets removed; R64 view is derived, not historical execution. Raw actual R65 and complete extracted blocks unchanged. Retained R64/R63/R62 and all owner guards must pass."}
    a.receipt.write_text(json.dumps(ans,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in ans.items() if k not in ("new_targets","retained_r56_targets")},sort_keys=True))

if __name__=="__main__":
    main()
