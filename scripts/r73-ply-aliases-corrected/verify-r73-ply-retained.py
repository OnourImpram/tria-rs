#!/usr/bin/env python3
"""Exact retained ordinary PLY targets; no old/desired classifier relaxation."""
import argparse,hashlib,json,re
from pathlib import Path

GEOMETRY={
"r57_ply_face_uv":("r57_prior_baked_vertex_uv_and_point_cloud","r57_prior_strip_concave_and_invalid_boundaries","r57_desired_triangle_corner_uvs_all_encodings_and_property_orders","r57_desired_polygon_corner_mapping_and_shared_no_seam","r57_desired_seam_split_preserves_source_normals_and_rgba","r57_desired_selected_corner_uv_malformed_records_reject","r57_desired_split_uv_survives_existing_vertex_ply_export"),
"r66_ply_face_colors":("r66_prior_vertex_color_plain_points_and_strips","r66_prior_partial_and_unsupported_color_schema","r66_prior_uv_chart_smooth_normals","r66_desired_face_color_all_encodings_and_order","r66_desired_color_alias_and_unused_vertex","r66_desired_quad_color_and_native_ply_flattening","r66_desired_combined_uv_and_normal_color_seams","r66_desired_vertex_override_and_mixed_face_fallback","r66_desired_selected_domain_and_limits"),
"r70_ply_edges":("r70_prior_plain_points_unknown_edges_and_zero_count","r70_prior_mixed_face_edge_strips_and_writers","r70_prior_truncated_binary_remains_exact_error","r70_desired_explicit_edge_occurrences_all_encodings","r70_desired_explicit_edge_typed_domains_and_schema","r70_desired_explicit_edge_aggregate_preflight")}
FACADE={
"r57_ply_face_uv":("r57_prior_independent_baked_chart_reference_renders_and_exports","r57_desired_face_corner_charts_match_baked_cpu_and_glb"),
"r66_ply_face_colors":("r66_prior_plain_ply_cpu_glb","r66_desired_face_ply_cpu_glb_matches_independent_bake"),
"r70_ply_edges":("r70_prior_manual_line_and_point_cpu_glb","r70_desired_edge_cpu_and_ordinary_glb_match_manual")}
def need(c,m):
    if not c:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def verify(out,err,exit_bytes,expected):
    need(exit_bytes==b"0\n","actual retained cargo RC0")
    need(not re.search(r"(?m)^error(?:\[|:)",out+"\n"+err) and "panicked at" not in out+err,"no hidden retained failures")
    blocks=list(re.finditer(r"(?m)^running (\d+) tests$|^running (\d+) test$",out))
    need(len(blocks)==3,"all three retained targets")
    results={}
    for i,b in enumerate(blocks):
        text=out[b.end():blocks[i+1].start() if i+1<len(blocks) else len(out)]
        names=re.findall(r"(?m)^test (\w+) \.\.\. ok$",text)
        need(len(names)==len(set(names)),"unique retained names")
        selected=[n for n,v in expected.items() if set(v)==set(names)]
        need(len(selected)==1 and selected[0] not in results,"exact retained target by names")
        k=selected[0];count=len(expected[k])
        need(int(b[1] or b[2])==count,"retained target count")
        need(re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$",text)==[(str(count),"0","0","0","0")],"actual retained target terminal")
        results[k]=dict(tests=sorted(names),passed=count)
    need(set(results)==set(expected),"all retained integration scopes")
    return results
def main():
    p=argparse.ArgumentParser();p.add_argument("--log-dir",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    profiles={}
    for scope,expected in (("geometry",GEOMETRY),("facade",FACADE)):
        for profile in ("debug","release"):
            label=f"retained-{scope}-{profile}"
            raw={k:(a.log_dir/f"{label}.{k}").read_bytes() for k in ("stdout","stderr","exit")}
            r=verify(raw["stdout"].decode(),raw["stderr"].decode(),raw["exit"],expected)
            profiles[label]={"targets":r,"passed":sum(v["passed"] for v in r.values()),"raw":{k:dict(bytes=len(b),sha256=sha(b)) for k,b in raw.items()}}
    for scope in ("geometry","facade"):
        need(profiles[f"retained-{scope}-debug"]["targets"]==profiles[f"retained-{scope}-release"]["targets"],"same exact retained profiles")
    need(sum(p["passed"] for p in profiles.values())==56,"56 actual retained tests")
    a.out.write_text(json.dumps(dict(classification="actual_R73_retained_R57_R66_R70_PLY_all_pass",profiles=profiles,actualPass=56),indent=2,sort_keys=True)+"\n")
if __name__=="__main__":main()
