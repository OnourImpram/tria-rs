#!/usr/bin/env python3
"""Independent actual native old/corrected world point evidence, no native execution."""
import argparse,hashlib,json,re,math
from pathlib import Path
from fractions import Fraction as F
import importlib.util
spec=importlib.util.spec_from_file_location("independent_oracle",Path(__file__).with_name("oracle.py"))
o=importlib.util.module_from_spec(spec);spec.loader.exec_module(o)
H=lambda b:hashlib.sha256(b).hexdigest()
def row(b):return {"bytes":len(b),"sha256":H(b)}
RETAINED={
 "r75":{"r75_widened_direct_point_on_near_layer","r75_bruteforce_selects_true_nearer_triangle_before_narrowing","r75_split_bvh_selects_true_nearer_triangle_before_narrowing","r75_near_first_preserves_selected_attributes_and_true_point","r75_healthy_true_ties_and_resolvable_depth","r75_healthy_closed_triangle_contacts","r75_healthy_misses_and_generic_bounds_callback"},
 "r76-legacy":{"r76_legacy_nearest_and_individual_triangle_contacts"},
 "r76-all":{"r76_desired_ordered_all_triangle_contacts"},
 "r76-max-legacy":{"r76_legacy_representable_distance_rounding_boundary"},
 "r76-max":{"r76_desired_all_hit_representable_distance_rounding_boundary"},
 "r76-mid-legacy":{"r76_legacy_weighted_midpoint_rounds_finite"},
 "r76-mid":{"r76_desired_all_hit_weighted_midpoint_rounds_finite"},
 "bvh":{"bvh::tests::relative_world_inverse_retains_inverse_only_contract_and_transformed_hit","bvh::tests::relative_origin_preserves_extreme_cancellation_residuals","bvh::tests::relative_origin_preserves_row_cancellation_residuals","bvh::tests::relative_origin_checks_final_finite_coordinate"},
 "spatial":{"all_shapes_have_outward_winding_visible_seams_and_nondegenerate_faces","dimensions_and_tessellation_are_checked_before_allocation","vertex_attributes_are_preserved_and_all_finite_even_outside_the_index_buffer","tiny_triangles_and_near_parallel_slabs_are_not_discarded","bvh_matches_brute_force_for_seeded_oblique_rays_hit_and_miss","ties_empty_mesh_and_transformed_hit_coordinates_are_stable","webgpu_frustum_uses_zero_near_depth_and_conservative_boxes","transformed_bounds_cover_all_corners_and_reject_projection","bounds_hierarchy_prunes_far_groups_and_ignores_invalid_callback_distances","bvh_group_pairs_match_filtered_unrestricted_traversal","precise_bvh_entry_orders_true_parameters_and_prunes_far_branches"},
 "r49":{"r49_relative_ray_origin_matches_independent_baked_triangle_and_viewport"},
}
PREFIXES=("R75 ","R76_","R76 ","R49_")
def actual_result(raw,want,passed,failed,filtered=None):
    text=raw.decode()
    summaries=re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;[^\n]*$',text)
    assert len(summaries)==1
    status,p,f,ig,me,fi=summaries[0]
    assert (status,int(p),int(f),int(ig),int(me))==("FAILED" if failed else "ok",passed,failed,0,0)
    if filtered is not None:assert int(fi)==filtered
    assert re.findall(r'(?m)^running (\d+) tests?\s*$',text)==[str(passed+failed)]
    names=re.findall(r'(?m)^test ([\w:]+) \.\.\. ',text)
    assert len(names)==len(set(names))==len(want) and set(names)==set(want),(names,want)
    return {"actualLog":row(raw),"passed":passed,"failed":failed,"ignored":0,"filtered":int(fi),"names":sorted(names)}
def parse_markers(raw,prefixes=("R81_",)):
    out=[]
    for line in raw.decode().splitlines():
        at=[line.index(p) for p in prefixes if p in line]
        if at:out.append(line[min(at):].strip())
    return out
def check_markers(actual,expected):
    assert len(actual)==len(set(actual))==len(expected),("marker cardinality",len(actual),len(set(actual)),len(expected))
    assert sorted(actual)==sorted(expected),("mismatches",sorted(set(expected)-set(actual))[:3],sorted(set(actual)-set(expected))[:3])
def phase(path,scope,mode,oracle):
    raw=(path/(scope+".log")).read_bytes();rc=int((path/(scope+".exit")).read_text())
    if scope in ("prior","desired"):
        prior=scope=="prior";old_red=not prior and mode=="old"
        tests=set(oracle["priorTests"] if prior else oracle["desiredTests"])
        assert rc==(101 if old_red else 0)
        r=actual_result(raw,tests,0 if old_red else len(tests),len(tests) if old_red else 0,6 if prior else 4)
        markers=parse_markers(raw);expected=oracle["priorMarkers" if prior else "oldDesiredMarkers" if old_red else "correctedDesiredMarkers"]
        check_markers(markers,expected)
        text=raw.decode()
        panics=re.findall(r'(?m)^R81 intended world point mismatch case=([\w-]+)\s*$',text)
        failures=re.findall(r'(?m)^    (r81_desired_\w+)\s*$',text)
        assert sorted(panics)==sorted(oracle["desiredTests"].values()) if old_red else not panics
        assert sorted(failures)==sorted(tests) if old_red else not failures
    else:
        tests=RETAINED[scope];assert rc==0
        r=actual_result(raw,tests,len(tests),0)
        markers=parse_markers(raw,PREFIXES)
        if scope=="r49":
            assert len(markers)==10 and markers[-1]=="R49_RELATIVE_RAY_SUMMARY witnesses=4 controls=5 gaps=0"
            assert all("matched=6/6" in m and "rgba_exact=true depth_exact=true viewport_exact=true misses_exact=true filters_exact=true" in m for m in markers[:-1])
        if scope=="r75":assert len(markers)>10
    r.update(exit=rc,markers=len(markers),markerSHA256=H(("\n".join(markers)+"\n").encode()))
    return r
def verify_official(raw,oracle):
    r=json.loads(raw)
    assert r["classification"]=="actual_official_r188_world_ray_hits" and r["revision"]=="188"
    assert r["scope"]=="static authored axis ray; official Number distance, compared to Tria rounded f32 separately"
    expected={(e["name"],e["variant"]):e for e in oracle["official"]};seen=set()
    c={x[0]:x for x in o.CASES+[o.ORDINARY]}
    for m in r["samples"]:
        k=m["case"],m["variant"]
        assert k in expected and k not in seen and m["nearestMatchesIndependent"] is True and len(m["hits"])==2;seen.add(k)
        case=c[k[0]];z=F(1) if k[1]=="tie" else o.NEAR if k[1]=="near" else o.RESOLVED
        far=o.calc(case,F(1),False);near=o.calc(case,z,True)
        answers=[far,near] if k[1]=="tie" else [near,far]
        for hit,e in zip(m["hits"],answers,strict=True):
            assert set(hit)=={"triangle","distance","point","uv","distanceF32","pointF32","uvF32"}
            assert hit["triangle"]==e["triangle"] and hit["distanceF32"]==e["distance"]==o.word(hit["distance"])
            assert hit["pointF32"]==e["point"]==o.words(hit["point"]) and hit["uvF32"]==e["uv"]==o.words(hit["uv"])
            assert len(hit["point"])==3 and len(hit["uv"])==2 and all(math.isfinite(x) for x in [hit["distance"],*hit["point"],*hit["uv"]])
            assert abs(hit["distance"]-float(F(*e["worldParameter"])))<=1e-9
            x,y,t=map(F,case[3]);position=(x,y,t+F(case[2][2])*case[1]*z if e["triangle"] else t+F(case[2][2])*case[1])
            assert all(abs(x-float(y))<=1e-9 for x,y in zip(hit["point"],position,strict=True))
    assert seen==set(expected) and len(seen)==20
    return {"actual":row(raw),"revision":"188","cases":20,"completeTwoHitRows":40,"localOfficialSHA256":"fd1e0df3b3534b806328f021dd9861c947b90049357f7b8ff978b86dca716b3d","localOfficialCompleteBytesExact":H(raw)=="fd1e0df3b3534b806328f021dd9861c947b90049357f7b8ff978b86dca716b3d"}
def joined(root,oracle,mode,old=None):
    profiles={p:{scope:phase(root/p,scope,mode,oracle) for scope in ("prior","desired",*RETAINED)} for p in ("debug","release")}
    for n in ("prior","desired",*RETAINED):
        assert profiles["debug"][n]["markerSHA256"]==profiles["release"][n]["markerSHA256"]
        if mode=="corrected" and n!="desired":
            assert old is not None and all(profiles[p][n]["markerSHA256"]==old["profiles"][p][n]["markerSHA256"] for p in profiles)
    off=verify_official((root/"official.actual.json").read_bytes(),oracle)
    return {"classification":"actual_old_world_ray_point_defect" if mode=="old" else "actual_corrected_world_ray_point","mode":mode,"profiles":profiles,"official":off,"allCrossProfileMarkersExact":True,"oldHealthyRawRetained":mode=="corrected"}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--oracle",type=Path,required=True);p.add_argument("--mode",choices=("old","corrected"),required=True);p.add_argument("--old",type=Path);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=joined(a.root,json.loads(a.oracle.read_bytes()),a.mode,json.loads(a.old.read_bytes()) if a.old else None)
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n");print("PASS actual world ray raw guard",a.mode,len(r["profiles"]),r["official"]["cases"])
