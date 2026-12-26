#!/usr/bin/env python3
"""R71 actual native old positive + sole compile-red / corrected green classifier."""
import argparse,collections,hashlib,json,pathlib,re
H=lambda b:hashlib.sha256(b).hexdigest()
LEGACY={
 'r71_legacy_nonuniform_inverse_query_uses_local_metric':'R71_WORLD_LEGACY metric local_triangle=0 local_distance=1 mapped_world_distance=4 baked_triangle=1 baked_distance=2 strict_ulp=true source_exact=true',
 'r71_legacy_manual_world_affine_geometry_controls':'R71_WORLD_LEGACY affine reflected_world=exact shear_face=exact tie_original_order=true strict_ulp=true',
}
DESIRED={
 'r71_world_metric_nonuniform_winner_tie_and_closed_cutoff':'R71_WORLD_METRIC triangle=1 distance=2 local_winner=0 inclusive=true below_ulp_miss=true identity_exact=true tie_forward=0 tie_reordered=0 source_exact=true',
 'r71_world_affine_rotation_reflection_translation_shear':'R71_WORLD_AFFINE rotation_reflection_translation=exact triangle=1 distance=2 shear_face=exact shear_distance=3 strict_ulp=true source_exact=true',
 'r71_world_collapsed_and_rational_closed_surface':'R71_WORLD_CLOSED segment=exact first_boundary=BC point=exact rational_face=exact reverse=exact signed_zero=true positive_inclusive=true one_ulp_miss=true source_exact=true',
 'r71_world_invalid_domains_and_complete_referenced_preflight':'R71_WORLD_INVALID query=5 matrices=2 topology=3 referenced_overflow_atomic=true unused_overflow_ignored=true source_exact=true',
}
ANALYTIC='9df8367fd5de2483936416ded33346eabebd05adb32363402651f2054b941ce9'
def marker_hash(rows):return H('\n'.join(sorted(rows)).encode())
def positive(raw,expected):
 s=raw.decode();tests=list(re.finditer(r'(?m)^test (r71_[a-z0-9_]+) \.\.\. ',s))
 assert collections.Counter(x[1] for x in tests)==collections.Counter(expected.keys())
 assert len(re.findall(r'(?m)^test .+? \.\.\. ',s))==len(expected)
 allrows=re.findall(r'R71_WORLD_[^\r\n]+',s)
 assert collections.Counter(allrows)==collections.Counter(expected.values())
 for i,m in enumerate(tests):
  block=s[m.start():tests[i+1].start() if i+1<len(tests) else len(s)]
  assert re.findall(r'R71_WORLD_[^\r\n]+',block)==[expected[m[1]]]
  assert re.findall(r'(?m)^(ok|FAILED)$',block)==['ok']
 assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)==[('ok',str(len(expected)),'0','0','0','0')]
 assert not re.search(r'(?m)^thread .* panicked at |^error\[E\d+\]:',s) and 'could not compile' not in s
 return {'tests':len(expected),'passed':len(expected),'failed':0,'markers':len(allrows),'markers_sha256_sorted_no_terminal_lf':marker_hash(allrows),'raw_sha256':H(raw),'named_tests':sorted(expected)}
def compile_red(raw):
 s=raw.decode()
 errors=re.findall(r'(?m)^error\[(E\d+)\]: ([^\n]+)$',s)
 assert len(errors)==1 and errors[0][0]=='E0599' and "no method named `closest_surface_point_world`" in errors[0][1],errors
 assert re.findall(r'(?m)^\s*--> crates/tria-geometry/tests/r71_world_surface_desired\.rs:(\d+):(\d+)',s)==[('12','10')]
 assert re.search(r'(?m)^error: could not compile `tria-geometry` \(test "r71_world_surface_desired"\) due to 1 previous error',s)
 assert not re.search(r'(?m)^test result:|^thread .* panicked at |R71_WORLD_',s)
 return {'compile_exit':101,'sole_diagnostic':'E0599 missing closest_surface_point_world','diagnostic_source':'crates/tria-geometry/tests/r71_world_surface_desired.rs:12:10','actual_runtime_tests':0,'raw_sha256':H(raw)}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=('baseline','corrected'),required=True);p.add_argument('--dir',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 e=a.dir;assert H((e/'analytic-fraction.json').read_bytes())==ANALYTIC
 assert json.loads((e/'analytic-fraction.json').read_bytes())['classification']=='independent_exact_fraction_oracle_pass_no_native_runtime'
 profiles={}
 for mode in ('debug','release'):
  assert (e/f'{mode}-legacy.exit').read_bytes()==b'0\n'
  old=positive((e/f'{mode}-legacy.log').read_bytes(),LEGACY)
  raw=(e/f'{mode}-desired.log').read_bytes()
  if a.mode=='baseline':
   assert (e/f'{mode}-desired.exit').read_bytes()==b'101\n';desired=compile_red(raw)
  else:
   assert (e/f'{mode}-desired.exit').read_bytes()==b'0\n';desired=positive(raw,DESIRED)
  profiles[mode]={'legacy':old,'desired':desired}
 assert profiles['debug']['legacy']['markers_sha256_sorted_no_terminal_lf']==profiles['release']['legacy']['markers_sha256_sorted_no_terminal_lf']
 if a.mode=='corrected':assert profiles['debug']['desired']['markers_sha256_sorted_no_terminal_lf']==profiles['release']['desired']['markers_sha256_sorted_no_terminal_lf']
 out={'classification':'actual_old_local_controls_and_additive_missing_world_metric_API' if a.mode=='baseline' else 'actual_corrected_static_world_surface_metric_controls_pass','mode':a.mode,'profiles':profiles,'analytic_fraction_sha256':ANALYTIC,'scope':'One-off static represented affine world triangle surface; local/BVH APIs unchanged, no GPU or pose claim. Old additivity is missing API, not old local metric defect.'}
 a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
