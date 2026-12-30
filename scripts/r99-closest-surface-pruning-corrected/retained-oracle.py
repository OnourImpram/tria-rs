#!/usr/bin/env python3
"""Frozen source-declared R63/R71/R86 same-host retained markers, not prior actual runtime."""
import argparse,json,math,pathlib,struct
def w(x):
    if isinstance(x,str): return x
    return struct.pack(">f",float(x)).hex()
def v(vals): return ",".join(w(x)for x in vals)
def row63(kind,c):
    name,point,bary,d2=c
    return f"R63_SURFACE_{kind} case={name} point={v(point)} bary={v(bary)} distance={w(math.sqrt(d2))} triangle=0"
def make():
    cases=[
      ("face-positive",[1,1,0],[.5,.25,.25],9),("face-negative",[1,1,0],[.5,.25,.25],4),
      ("edge-ab",[2,0,0],[.5,.5,0],1),("edge-ac",[0,2,0],[.5,0,.5],1),
      ("edge-bc",[2,2,0],[0,.5,.5],2),("vertex-a",[0,0,0],[1,0,0],25),
      ("vertex-b",[4,0,0],[0,1,0],5),("vertex-c",[0,4,0],[0,0,1],5),
      ("zero-face",[1,1,0],[.5,.25,.25],0),("zero-edge",[.5,0,0],[.875,.125,0],0),
      ("slant-face",[1,.75,1],[.5,.25,.25],25),("slant-edge",[2,0,0],[.5,.5,0],25),
      ("slant-vertex",[0,3,4],[0,0,1],25)]
    r63={}
    r63["r63_surface_face_edge_vertex_winding_and_cutoff"]=sum(
       ([row63("RESULT",c),f"R63_SURFACE_PERMUTE case={c[0]} permutations=6 direct_bvh=true position_bary_exact=true"]for c in cases),[])+[
       "R63_SURFACE_CUTOFF inclusive=true below_ulp=true zero_exact=true positive_dyadic_miss=true aabb_empty_corner_miss=true"]
    r63["r63_surface_branched_ties_precise_nearer_and_unused"]=[
      f"R63_SURFACE_TIE lower_positive={x} original_lower_id=true nearer_not_tie=true cutoff=true unused_exact=true source_exact=true"for x in ("false","true")]
    r63["r63_surface_degenerate_segments_and_points"]=["R63_SURFACE_DEGENERATE segment=true repeated=true reversed_position=true zero=true"]
    r63["r63_surface_domain_translation_scale_and_wide"]=["R63_SURFACE_DOMAIN invalid_point=true invalid_limit=true empty=true raw_topologies=true finite_max=true"]+[f"R63_SURFACE_TRANSFORM name={name} exact=true"for name in ("translation-pos","translation-neg","scale-small","wide-finite")]
    legacy63={
      "r63_legacy_analytic_reference_and_existing_ray":[row63("REFERENCE",c)for c in cases]+["R63_SURFACE_LEGACY ray_exact=true aabb_empty_corner_ray_miss=true analytic_certificates=13"],
      "r63_legacy_branched_ray_and_unused_vertex":["R63_SURFACE_LEGACY_BVH branches=true ray_direction_distinct=true unused_not_queried=true source_exact=true"]}
    rational={
       "r63_surface_rational_zero_face_and_strict_adjacent_misses":["R63_SURFACE_RATIONAL face_zero=exact reverse=exact positive_inclusive=true below_ulp_miss=true outside_miss=true ambiguous_outside_miss=true"],
       "r63_surface_rational_zero_segment_and_strict_adjacent_misses":["R63_SURFACE_RATIONAL segment_zero=exact reverse=exact positive_radius=true one_ulp_off_miss=true outside_miss=true ambiguous_outside_miss=true"]}
    r71={
      "r71_world_metric_nonuniform_winner_tie_and_closed_cutoff":["R71_WORLD_METRIC triangle=1 distance=2 local_winner=0 inclusive=true below_ulp_miss=true identity_exact=true tie_forward=0 tie_reordered=0 source_exact=true"],
      "r71_world_affine_rotation_reflection_translation_shear":["R71_WORLD_AFFINE rotation_reflection_translation=exact triangle=1 distance=2 shear_face=exact shear_distance=3 strict_ulp=true source_exact=true"],
      "r71_world_collapsed_and_rational_closed_surface":["R71_WORLD_CLOSED segment=exact first_boundary=BC point=exact rational_face=exact reverse=exact signed_zero=true positive_inclusive=true one_ulp_miss=true source_exact=true"],
      "r71_world_invalid_domains_and_complete_referenced_preflight":["R71_WORLD_INVALID query=5 matrices=2 topology=3 referenced_overflow_atomic=true unused_overflow_ignored=true source_exact=true"]}
    legacy71={
      "r71_legacy_nonuniform_inverse_query_uses_local_metric":["R71_WORLD_LEGACY metric local_triangle=0 local_distance=1 mapped_world_distance=4 baked_triangle=1 baked_distance=2 strict_ulp=true source_exact=true"],
      "r71_legacy_manual_world_affine_geometry_controls":["R71_WORLD_LEGACY affine reflected_world=exact shear_face=exact tie_original_order=true strict_ulp=true"]}
    r86={}
    def output(case,query,cutoffs,weights=None,triangle=0,position=None,distance=0,world=False,triangles=1,nodes=1):
        # Signed zero cutoffs and every explicit expected f32 result are
        # preserved. NAN32 denotes only the two source-authored NaN input
        # fields (query.x and cutoff), since payload/sign are unspecified.
        routes=("world_transform",)if world else ("direct","borrowed","owned","world_identity")
        obs="none" if weights is None else f"tri:{triangle};point:{v(query if position is None else position)};distance:{w(distance)};bary:{v(weights)}"
        z=[f"R86_CLOSEST case={case} route={r} query={v(query)} cutoff={w(c)} observed={obs}"for c in cutoffs for r in routes]
        z.append(f"R86_WORLD_SOURCE case={case} source_exact=true"if world else f"R86_SOURCE case={case} triangles={triangles} nodes={nodes} source_exact=true")
        return z
    cut=[0,"80000000"]
    def pos(case,q,weights,**kw):return output(case,q,cut,weights,**kw)
    r86["r86_desired_exact_diagonal_face"]=pos("diagonal_face",[1,1,.25],[.5,.25,.25])+pos("diagonal_face_reverse",[1,1,.25],[.5,.25,.25])+pos(
       "diagonal_face_world",[-2,2,9],[.5,.25,.25],world=True)+pos("diagonal_face_baked",[-2,2,9],[.5,.25,.25])
    r86["r86_desired_exact_diagonal_degenerate_segment"]=pos("diagonal_segment",[1,1,0],[.5,.5,0])
    r86["r86_desired_exact_axis_edge"]=pos("axis_edge",[1,0,0],[.5,.5,0])+pos("axis_edge_reverse",[1,0,0],[.5,0,.5])
    r86["r86_desired_exact_horizontal_face"]=pos("horizontal_face",[1,0,0],[.25,.25,.5])+pos("horizontal_face_reverse",[1,0,0],[.25,.5,.25])
    r86["r86_desired_exact_tilted_face_and_bvh_tie"]=pos("tilted_face",[1,0,1],[.25,.25,.5])+pos("tilted_face_reverse",[1,0,1],[.25,.5,.25])+pos("tilted_face_split_tie",[1,0,1],[.25,.25,.5],triangle=1,triangles=9,nodes=5)
    r86["r86_desired_exact_extreme_tilted_face"]=pos("extreme_face",["2b800000",0,"2b800000"],[.25,.25,.5])+pos("extreme_face_reverse",["2b800000",0,"2b800000"],[.25,.5,.25])
    r86["r86_prior_ambiguous_outside_certificates"]=[]
    for name,q in [("outside_diagonal_face",[1,0,.25]),("outside_diagonal_segment",[1,0,0]),("outside_tilted_plane",[1,0,2]),("outside_skew_edge",[1,2,0]),("outside_coplanar",[1,0,0])]:
        for n in (name,name+"_reverse"):r86["r86_prior_ambiguous_outside_certificates"]+=output(n,q,cut)
    r86["r86_prior_ordinary_zero_and_positive_cutoff"]=pos("ordinary_face",[1,1,0],[.5,.25,.25])+pos("ordinary_edge",[1,0,0],[.75,.25,0])+pos("ordinary_vertex",[0,0,0],[1,0,0])+output(
        "ordinary_positive",[1,1,.25],[.25],[.5,.25,.25],position=[1,1,0],distance=.25)+output("ordinary_below",[1,1,.25],[0,"3e7fffff"])+pos(
        "ordinary_segment",[1,1,0],[.5,.5,0])+pos("diagonal_segment_reverse_old_certified",[1,1,0],[0,1,"23800000"])
    invalid=output("invalid_nan_point",["NAN32",0,0],[0])+output("invalid_infinite_point",["7f800000",0,0],[0])+output(
        "invalid_cutoffs",[0,0,0],[-1,"NAN32","7f800000"])
    for name in ("empty","lines","points"):invalid+=output(name,[0,0,0],[0],triangles=0,nodes=0)
    for name in ("projective","nonfinite_model","referenced_overflow"):invalid+=output(name,[0,0,0],[0],world=True)
    invalid+=output("unused_overflow",[0,0,0],[0],[.25,.25,.5],world=True)
    r86["r86_prior_invalid_query_topology_and_world_preflight"]=invalid
    tests=[dict(test=k,markers=v,expectedTestCount=len(v),expectedMarkerCount=sum(map(len,v.values())))for k,v in [
       ("r63_closest_surface",r63),("r63_closest_surface_legacy",legacy63),("r63_closest_surface_rational",rational),
       ("r71_world_surface_desired",r71),("r71_world_surface_legacy",legacy71),("r86_closest_surface_exact_zero",r86)]]
    assert [x["expectedMarkerCount"]for x in tests]==[35,15,2,4,2,315]
    assert sum(x["expectedTestCount"]for x in tests)==23 and sum(x["expectedMarkerCount"]for x in tests)==373
    assert sum(s.count("NAN32")for x in tests for rows in x["markers"].values()for s in rows)==8
    return tests
def main():
    p=argparse.ArgumentParser();p.add_argument("--check",type=pathlib.Path);n=p.parse_args()
    data=(json.dumps(make(),indent=2,sort_keys=True)+"\n").encode()
    if n.check:
        assert n.check.read_bytes()==data
        print("R99_RETAINED_SOURCE_MODEL_PASS 6 23 373")
    else: print(data.decode(),end="")
if __name__=="__main__":main()
