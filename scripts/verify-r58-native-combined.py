#!/usr/bin/env python3
"""Strict actual native R58 CPU marker verifier. CLI LOG EXIT_FILE. Linux actual runtime only."""
import hashlib,json,re,sys
from pathlib import Path
raw=Path(sys.argv[1]).read_bytes()
s=raw.decode()
rc=int(Path(sys.argv[2]).read_text())
assert rc==0, f"actual native exit {rc}"
results=re.findall(r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)
assert results and all(row[0]=='ok' for row in results),results
counts=[sum(int(row[i]) for row in results) for i in range(1,6)]
assert counts[1]==0 and counts[3:]==[0,0],counts
digest=lambda rows:hashlib.sha256('\n'.join(sorted(rows)).encode()).hexdigest()
old=[m for m in re.findall(r'R(?:[1-5]\d|[1-9])[_ /][^\n]+',s) if not m.startswith(('R54_', 'R55', 'R56', 'R57', 'R58'))]
new=re.findall(r'R54_[^\n]+',s)
r55=re.findall(r'R55[_ /][^\n]+',s)
r56=re.findall(r'R56[_ /][^\n]+',s)
r57=re.findall(r'R57[_ /][^\n]+',s)
assert len(r55)==74 and digest(r55)=='506e887c66e197de07373dc36005ba4ba83a1e368e72392fe45daa48886d3a46',(len(r55),digest(r55))
assert counts[0]==1297 and counts[2]==13 and len(results)==231,(counts,len(results))
assert len(r56)==91 and digest(r56)=='566c1f2014bb88a63a5886724965249114412e74c96e94f353ba19b5b78eb2ae',(len(r56),digest(r56))
assert len(r57)==69 and digest(r57)=='d49679b2a7b98ea2d5e11f6dcc41d0fd4ffe201ae0bebdf1519b37417e02b20f',(len(r57),digest(r57))
for prefix,count in (('R57_CPU_TONE name=',22),('R57_CPU_POLE name=',7),('R57_CPU_GUARD name=',5),('R57_CPU_INDEPENDENT ',1)):
    assert sum(m.startswith(prefix) for m in r57)==count, (prefix,r57)

assert any('R56_BATCH_REJECT cases=16 exact_rollback=16' in m for m in r56),r56
for prefix,count in (('R56_CPU_SKY name=',16),('R56_CPU_FOREGROUND name=',3),('R56_CPU_GLASS name=',2),('R56_CPU_FALLBACK name=',11),('R56_CPU_INDEPENDENT_STATUS ',1)):
    assert sum(m.startswith(prefix) for m in r56)==count, (prefix, r56)
assert any('R56 corrected unlit analytic' in m for m in r56),r56
assert any('R55_REMAP_RAW tracks=9 sample_channels=378' in m for m in r55),r55
for name in ('raw_keys_and_samples_are_identical_for_all_channel_modes','duplicated_hierarchy_can_play_independently_direct_override_and_additive','malformed_variant_metadata_is_rejected_before_any_resource_resolution','selected_ordinals_match_baked_render_pick_and_primary_uv_with_shared_geometry'):
    assert name in s, name
sub=[m for m in new if m.startswith(('R54_STAGE_', 'R54_SCENE_', 'R54_LEGACY_COPY '))]
glass=[m for m in new if m not in sub]
assert len(old)==5182 and digest(old)=='04e31c5a676bfda9feace5afcd9a785c480be1a9513858dd6a0799f8fe96156b',(len(old),digest(old))
assert len(new)==len(set(new))==48 and digest(new)=='9a58204dce895298220de771ea304d7842bca06988c50a32e046914796fabe47',(len(new),digest(new))
assert len(sub)==7 and digest(sub)=='6a5b5be1cd6fb00346b1bc2b18b55fe8654df38e84b93a93710a807bc25f7f14'
assert len(glass)==41 and digest(glass)=='9b6daf284af5e7889f015e5ce09d7a119726c128a4856cf3cb6766105782ddaa'
for name in ('id_ranges_reserve_atomically_with_single_insert_and_exhaustion_controls','duplicate_unskinned_subtree_preserves_private_state_on_failure_and_resource_revisions','checked_snapshot_budget_never_needs_an_extreme_allocation'):
    assert name+' ... ok' in s, name
ignores=[line for line in s.splitlines() if ' ... ignored,' in line]
assert len(ignores)==counts[2] and all(any(x in line for x in ('timing','performance','work-count')) for line in ignores),ignores
# New groups must be the actual fixture binaries in the root workspace.
r58=re.findall(r'R58[_ /][^\n]+',s)
pick=[m for m in r58 if m.startswith('R58_')]
obj=[m for m in r58 if m.startswith(('R58 OBJ ', 'R58 prior ', 'R58 desired '))]
assert len(r58)==43 and digest(r58)=='cfc18111cf43bec8c19822b9d049fecde688c25f7d059bc7d68c101029e3abf1',(len(r58),digest(r58))
assert len(pick)==12 and digest(pick)=='b18bdfceccefeb06ba0ca8e92beed1a9693fb1d737ed20d33f884ff0d14a8c0e',(len(pick),digest(pick))
assert len(obj)==31 and digest(obj)=='455df7b4036f4c486f4f9bf825c1b6ac60cb41a5bbc7d1f05ac7a60d0a20bc2b',(len(obj),digest(obj))
wanted=[
    ('tria-render','r58_ordered_draw_hits.rs',["depth_list_retains_draw_identity_ties_and_original_geometric_filter","numeric_zero_ties_and_empty_culled_frame_are_stable","shared_current_pose_lists_remain_independent_under_repeated_filters","translated_nonuniform_draws_retain_relative_origin_and_precise_existing_hits"]),
    ('tria-render','r58_ordered_draw_hits_legacy.rs',["legacy_pose_and_translated_hits_are_already_exact","legacy_repeated_filter_recovers_all_depths_and_original_ties","legacy_zero_distance_and_retained_visibility_controls"]),
    ('tria-assets','r58_obj_lines.rs',["r58_desired_global_indices_vertices_and_batch_budgets","r58_desired_line_only_order_uv_colors_and_binding","r58_desired_line_seam_reuses_only_matching_corner","r58_desired_long_line_linear_expansion_without_polygon_cap","r58_desired_malformed_lines_are_not_silently_ignored","r58_desired_mixed_mesh_topologies_smoothing_and_materials","r58_prior_direct_line_and_polygon_controls","r58_prior_unsupported_points_and_empty_geometry_unchanged"]),
    ('tria','r58_obj_lines.rs',["r58_desired_obj_lines_render_and_export_as_ordinary_glb","r58_prior_independent_native_lines_render_and_glb_roundtrip"]),
]
heads=list(re.finditer(r'^\s*(?:Running (?:unittests|tests/).+|Doc-tests .+)$',s,re.M))
for crate,filename,tests in wanted:
    matches=[]
    for i,h in enumerate(heads):
        if 'Running tests/'+filename+' ' in h.group() and '/build/'+crate+'/' in h.group():
            body=s[h.end():heads[i+1].start() if i+1<len(heads) else len(s)]
            matches.append(body)
    assert len(matches)==1,(crate,filename,len(matches))
    body=matches[0]
    actual_names=re.findall(r'^test ([^\n]+?) \.\.\. ',body,re.M)
    assert sorted(actual_names)==sorted(tests),(crate,filename,actual_names)
    summaries=re.findall(r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',body)
    assert summaries==[('ok',str(len(tests)),'0','0','0','0')],(crate,filename,summaries)
expected_ignored=["test scale_mixed_morph_omission ... ignored, bounded fixture-specific timing benchmark; run explicitly in release mode","test active_contact_step_and_candidate_medians_replay_exactly ... ignored, opt-in release timing protocol; run serially on a pinned or quiet host","test static_fixture_raw_and_eligible_candidate_counts ... ignored, opt-in work-count evidence; dense public all-pair query uses memory","test realistic_hierarchy_checked_staging_medians ... ignored, opt-in bridge staging performance evidence","test active_spread_step_medians ... ignored, release performance baseline, run explicitly","test static_overlap_step_medians ... ignored, release performance baseline, run explicitly","test raster::r50_cpu_unlit_tests::r50_cpu_unlit_full_render_paired ... ignored, opt-in native release timing; no timing assertion","test raster::r53_local_light_tests::r53_local_light_full_render_paired ... ignored, opt-in native release timing, no timing assertion","test mip_generation_workload ... ignored, explicit native release timing probe","test active_skin_center_and_ingestion_workload ... ignored, explicit native release timing probe","test shared_pose_extraction_workload ... ignored, local optimized timing only, no CI time assertions","test viewport_picking_workload ... ignored, explicit non-CI timing probe","test band_raster_workload ... ignored, explicit native release timing probe"]
assert sorted(ignores)==sorted(expected_ignored),(ignores,expected_ignored)
print(json.dumps({'raw_bytes':len(raw),'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_exit':rc,'groups':len(results),'passed':counts[0],'failed':counts[1],'ignored':counts[2],'measured':counts[3],'filtered':counts[4],'retained_markers':len(old),'retained_sha256':digest(old),'new_markers':len(new),'new_sha256':digest(new),'subtree_markers':len(sub),'subtree_sha256':digest(sub),'refraction_markers':len(glass),'refraction_sha256':digest(glass),'ignored_tests':ignores,'r55_markers':len(r55),'r55_sha256':digest(r55),'r56_markers':len(r56),'r56_sha256':digest(r56),'r57_markers':len(r57),'r57_sha256':digest(r57),'r58_markers':len(r58),'r58_sha256':digest(r58),'r58_pick_markers':len(pick),'r58_pick_sha256':digest(pick),'r58_obj_markers':len(obj),'r58_obj_sha256':digest(obj),'r58_groups':4},sort_keys=True,indent=2))
