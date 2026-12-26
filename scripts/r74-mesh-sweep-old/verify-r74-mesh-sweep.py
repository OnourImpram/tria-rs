#!/usr/bin/env python3
"""Strict R74 old additive compile-red / corrected runtime raw and retained R73."""
import argparse, collections, hashlib, json, pathlib, re
H=lambda b:hashlib.sha256(b).hexdigest()
MODEL='57be78303636ab6586330f2f294bcf1c1ae343b0e1fa8ba00f48a8556225a3c1'
METHOD='overlap_swept_sphere_mesh_surfaces_filtered'
MARKER=r'R74_MESH_SWEEP_[A-Z_]+ [^\r\n]+'
PRIOR={
 'r73_offcenter_impulse_legacy':({
  'r73_prior_ordinary_and_rotated_bit_exact_impulses','r73_prior_center_parallel_and_zero_impulses_wake','r73_prior_immovable_and_nonfinite_commands_are_noops'},9,'fe98c1059b8918b0b125dbbba56bcc3ae781b755ea89465d981bbc4fe77c65eb','R73_IMPULSE_ROW'),
 'r73_offcenter_impulse_desired':({
  'r73_desired_nonzero_torque_survives_rounded_product_cancellation','r73_desired_finite_results_survive_wide_arm_and_cross','r73_desired_locked_inertia_does_not_poison_linear_impulse','r73_desired_unrepresentable_result_leaves_complete_body_untouched'},7,'eac65acdc215a0dd44701db0298eccb2b3a850fd9105d1cd6de7370ab8e5f4f7','R73_IMPULSE_ROW'),
 'r73_impulse_linear_supplement':({
  'r73_supplement_linear_product_overflow_recovers_finite_final_sum','r73_supplement_unrepresentable_linear_rejects_finite_angular_response'},2,'1dcefea29769c631d9477a96a464597242e4403b961a2bd0f918c8bc01f9f7f8','R73_IMPULSE_LINEAR_ROW')
}
def shape(model):
 rows=model['cases'];suffix=[rows[n]['markerSuffix'] for n in model['rowOrder']]
 ref=['R74_MESH_SWEEP_REFERENCE '+s for s in suffix]
 result=['R74_MESH_SWEEP_RESULT '+s for s in suffix]
 gaps=['R74_MESH_SWEEP_LEGACY_GAP case='+n+' endpoints_miss=true center_ray_miss=true primitive_exclusion=true two_windings=true old_static_and_ray_positive=true state_exact=true' for n in ('face-tangent','parallel-edge-tangent','skew-edge-tangent','corner-rational-tangent')]
 old={
  'r74_legacy_exact_endpoint_and_center_ray_limits':ref+gaps+['R74_MESH_SWEEP_LEGACY_SUMMARY references=22 witnessed_api_limits=4 no_old_defect=true'],
  'r74_legacy_static_mesh_surface_primitive_and_state':['R74_MESH_SWEEP_LEGACY_STATE existing_static_closed=true shell_inside_miss=true primitive_sweep_positive=true contacts=true triggers=true joint=true accumulator=true state_exact=true']
 }
 new={
  'r74_mesh_sweep_closed_exact_features_and_adjacent_cutoffs':result+['R74_MESH_SWEEP_CLOSED rows=22 two_windings=true both_directions=true duplicate_triangles_deduped=true bvh_decoys=true callback_order_exact=true signed_zero=true state_exact=true'],
  'r74_mesh_sweep_current_pose_and_surface_not_solid':['R74_MESH_SWEEP_POSE quaternion_negative='+q+' eight_exact_paths=true both_directions=true cyclic=true translated=true state_exact=true' for q in ('false','true')]+['R74_MESH_SWEEP_SHELL hollow_inside_miss=true interior_radius_ulp_miss=true inner_tangent=true zero_surface_crossing=true nonadmitted_degenerate_unused_excluded=true state_exact=true'],
  'r74_mesh_sweep_roles_filter_order_and_invalid_state':['R74_MESH_SWEEP_ROLES reverse='+q+' matches=3 accepted=2 exclude_all_callback_exact=true both_directions=true invalid_queries=6 invalid_meshes=3 primitives_planes_excluded=true sensor_sleeping_kinematic=true immediate_pose=true contacts_triggers_joint_time_exact=true' for q in ('false','true')],
  'r74_mesh_sweep_zero_length_matches_static_exactly':['R74_MESH_SWEEP_ZERO_LENGTH six_centers=true signed_zero_endpoint=true static_ids_callbacks_exact=true state_exact=true']
 }
 assert sum(map(len,old.values()))==28 and sum(map(len,new.values()))==29
 return old,new
def blocks(raw,target,names,pattern):
 s=raw.decode();n=len(names)
 assert len(re.findall(r'(?m)^\s*Running tests/'+re.escape(target)+r'\.rs \(',s))==1
 assert re.findall(r'(?m)^running (\d+) tests?\s*$',s)==[str(n)]
 heads=list(re.finditer(r'(?m)^test (r7[34]_[a-z0-9_]+) \.\.\. ',s))
 assert collections.Counter(x[1] for x in heads)==collections.Counter(names)
 assert len(re.findall(r'(?m)^test .+? \.\.\. ',s))==n
 assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)==[('ok',str(n),'0','0','0','0')]
 assert not re.search(r'(?m)^error:|^error\[|^failures:|panicked at',s)
 observed={}
 for i,m in enumerate(heads):
  b=s[m.start():heads[i+1].start() if i+1<len(heads) else len(s)]
  assert re.findall(r'(?m)^ok$',b)==['ok']
  observed[m[1]]=re.findall(pattern,b)
 rows=[row for name in sorted(observed) for row in observed[name]]
 assert sorted(rows)==sorted(re.findall(pattern,s))
 return observed,{'actual_exit':0,'tests':n,'passed':n,'failed':0,'ignored':0,'markers':len(rows),'marker_sha256_sorted_no_terminal_lf':H('\n'.join(sorted(rows)).encode()),'marker_rows':sorted(rows),'named_tests':sorted(names),'raw_bytes':len(raw),'raw_sha256':H(raw)}
def runtime(raw,target,expected):
 observed,r=blocks(raw,target,set(expected),MARKER)
 assert observed==expected,(target,observed,expected)
 return r
def prior(raw,target):
 names,n,sha,prefix=PRIOR[target]
 _,r=blocks(raw,target,names,re.escape(prefix)+r' [^\r\n]+')
 assert r['markers']==n and r['marker_sha256_sorted_no_terminal_lf']==sha
 return r
def compile_red(raw):
 s=raw.decode()
 errors=re.findall(r'(?m)^error\[(E\d+)\]: ([^\r\n]+)',s)
 assert len(errors)==1 and errors[0][0]=='E0599' and 'no method named `'+METHOD+'` found' in errors[0][1],errors
 loc=re.findall(r'(?m)^\s*--> (.*r74_mesh_sweep_desired\.rs):(\d+):(\d+)\s*$',s)
 assert len(loc)==1,loc
 assert len(re.findall(r'(?m)^\s*\d+\s*\|\s*world\.'+METHOD+r'\(',s))==1
 assert re.findall(r'(?m)^error: could not compile `tria-physics` \(test "r74_mesh_sweep_desired"\) due to 1 previous error\s*$',s)
 assert len(re.findall(r'(?m)^error:',s))==1
 assert not re.search(r'(?m)^\s*Running tests/|^running \d+ test|^test result:|panicked at|R74_MESH_SWEEP_RESULT ',s)
 return {'actual_exit':101,'desired_runtime_executed':False,'sole_error':errors[0][0],'message':errors[0][1],'source':loc[0][0],'line':int(loc[0][1]),'column':int(loc[0][2]),'raw_bytes':len(raw),'raw_sha256':H(raw)}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('old','corrected'),required=True);p.add_argument('--dir',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 e=a.dir;md=(e/'analytic.json').read_bytes();assert H(md)==MODEL
 model=json.loads(md);assert model['classification']=='independent_exact_Fraction_segment_triangle_support_certificates_no_native_runtime'
 legacy,desired=shape(model);profiles={}
 for profile in ('debug','release'):
  pre=f'{profile}-';assert (e/(pre+'legacy.exit')).read_bytes()==b'0\n'
  l=runtime((e/(pre+'legacy.log')).read_bytes(),'r74_mesh_sweep_legacy',legacy)
  expected_exit=101 if a.phase=='old' else 0
  assert (e/(pre+'desired.exit')).read_bytes()==f'{expected_exit}\n'.encode()
  raw=(e/(pre+'desired.log')).read_bytes();d=compile_red(raw) if a.phase=='old' else runtime(raw,'r74_mesh_sweep_desired',desired)
  prior_rows={}
  for target in PRIOR:
   key=pre+'prior-'+target;assert (e/(key+'.exit')).read_bytes()==b'0\n'
   prior_rows[target]=prior((e/(key+'.log')).read_bytes(),target)
  profiles[profile]={'legacy':l,'desired':d,'retained_R73':prior_rows}
 for row in ('legacy',):
  p0,p1=(profiles[x][row] for x in ('debug','release'))
  assert p0['marker_rows']==p1['marker_rows'] and p0['named_tests']==p1['named_tests']
 if a.phase=='old':
  p0,p1=(profiles[x]['desired'] for x in ('debug','release'))
  assert (p0['sole_error'],p0['source'],p0['line'],p0['column'],p0['message'])==(p1['sole_error'],p1['source'],p1['line'],p1['column'],p1['message'])
 else:
  assert profiles['debug']['desired']['marker_rows']==profiles['release']['desired']['marker_rows']
 for target in PRIOR:
  assert profiles['debug']['retained_R73'][target]['marker_rows']==profiles['release']['retained_R73'][target]['marker_rows']
 receipt={'classification':'actual_old_mesh_sweep_additive_missing_method_red_confirmed' if a.phase=='old' else 'actual_corrected_closed_mesh_surface_sweep_pass','phase':a.phase,'analytic_sha256':MODEL,'profiles':profiles,'scope':'Closed static swept sphere against admitted two-sided triangle surfaces in current represented pose; not moving mesh/solid interior/TOI/CCD/solver. Exact healthy old API controls and R73 impulse tests. No runtime or parity claim beyond actual scoped evidence.'}
 a.out.write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
