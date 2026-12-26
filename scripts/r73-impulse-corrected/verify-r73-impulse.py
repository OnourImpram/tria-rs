#!/usr/bin/env python3
"""R73 actual public off-center impulse red/green classification."""
import argparse,collections,hashlib,json,pathlib,re
H=lambda b:hashlib.sha256(b).hexdigest()
MODEL='3a8c57389c8fe79183bd7e7b52d35abc511ee921e470dc25ba642a058f62bbba'
LEGACY={
 'r73_prior_ordinary_and_rotated_bit_exact_impulses':('ordinary',('ordinary','rotated')),
 'r73_prior_center_parallel_and_zero_impulses_wake':('wake',('center','parallel','zero')),
 'r73_prior_immovable_and_nonfinite_commands_are_noops':('noop',('static','kinematic','invalid-impulse','invalid-point')),
}
DESIRED={
 'r73_desired_nonzero_torque_survives_rounded_product_cancellation':('cancellation',('sliver','partial','mirror-translated')),
 'r73_desired_finite_results_survive_wide_arm_and_cross':('wide',('wide-arm','wide-cross')),
 'r73_desired_locked_inertia_does_not_poison_linear_impulse':('lock',('locked',)),
 'r73_desired_unrepresentable_result_leaves_complete_body_untouched':('atomic',('unrepresentable',)),
}
MARKER=r'R73_IMPULSE_ROW [^\r\n]+'
def runtime(raw,phase,kind,cases):
 s=raw.decode();red=phase=='old' and kind=='desired'
 expected=LEGACY if kind=='legacy' else DESIRED;n=len(expected)
 assert len(re.findall(r'(?m)^\s*Running tests/r73_offcenter_impulse_'+kind+r'\.rs \(',s))==1
 assert re.findall(r'(?m)^running (\d+) tests?\s*$',s)==[str(n)]
 heads=list(re.finditer(r'(?m)^test (r73_[a-z0-9_]+) \.\.\. ',s))
 assert collections.Counter(m[1] for m in heads)==collections.Counter(expected.keys())
 assert len(re.findall(r'(?m)^test .+? \.\.\. ',s))==n
 assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)==[('FAILED' if red else 'ok','0' if red else str(n),str(n) if red else '0','0','0','0')]
 assert not re.search(r'(?m)^error\[E\d+\]:',s) and 'could not compile' not in s
 rows=[];panics=[]
 for i,m in enumerate(heads):
  b=s[m.start():heads[i+1].start() if i+1<len(heads) else len(s)]
  group,labels=expected[m[1]]
  actual=re.findall(MARKER,b);wanted=[cases[label][phase] for label in labels]
  assert actual==wanted,(m[1],actual,wanted)
  assert re.findall(r'(?m)^(ok|FAILED)$',b)==['FAILED' if red else 'ok']
  d=re.findall(r"(?m)^thread '([^']+)'[^\n]* panicked at ([^:\n]+):(\d+):(\d+):\s*\n(R73_IMPULSE_CONTRACT group=[a-z]+)\s*$",b)
  if red:
   assert len(d)==1 and d[0][0]==m[1] and d[0][1].endswith('crates/tria-physics/tests/r73_offcenter_impulse_desired.rs')
   assert d[0][4]=='R73_IMPULSE_CONTRACT group='+group
   panics.append({'test':m[1],'source':d[0][1],'line':int(d[0][2]),'column':int(d[0][3]),'message':d[0][4]})
  else:assert not d and 'panicked at' not in b and 'R73_IMPULSE_CONTRACT' not in b
  rows.extend(actual)
 assert rows and sorted(rows)==sorted(re.findall(MARKER,s))
 assert len(re.findall(r'(?m)^thread .* panicked at ',s))==(n if red else 0)
 if red:
  assert re.findall(r'(?m)^error: test failed, to rerun pass .+$',s) and len(panics)==n
  assert len(re.findall(r'(?m)^failures:\s*$',s))==2
 else:assert not re.search(r'(?m)^error:|^failures:',s)
 return {'tests':n,'passed':0 if red else n,'failed':n if red else 0,'markers':len(rows),'marker_sha256_sorted_no_terminal_lf':H('\n'.join(sorted(rows)).encode()),'marker_rows':sorted(rows),'named_tests':sorted(expected),'expected_runtime_assertion_failures':sorted(panics,key=lambda x:x['test']),'raw_sha256':H(raw)}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('old','corrected'),required=True);p.add_argument('--dir',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 e=a.dir;b=(e/'analytic.json').read_bytes();assert H(b)==MODEL
 model=json.loads(b);assert model['classification']=='independent_fraction_and_ieee_f32_model_no_native_runtime';cases=model['cases']
 profiles={}
 for profile in ('debug','release'):
  row={}
  for kind in ('legacy','desired'):
   exitcode=101 if a.phase=='old' and kind=='desired' else 0
   assert (e/f'{profile}-{kind}.exit').read_bytes()==f'{exitcode}\n'.encode()
   row[kind]=runtime((e/f'{profile}-{kind}.log').read_bytes(),a.phase,kind,cases)
   row[kind]['actual_exit']=exitcode
  profiles[profile]=row
 for kind in ('legacy','desired'):
  p0,p1=(profiles[mode][kind] for mode in ('debug','release'))
  for k in ('marker_rows','named_tests','expected_runtime_assertion_failures'):assert p0[k]==p1[k]
 assert profiles['debug']['legacy']['markers']==9 and profiles['debug']['desired']['markers']==7
 out={'classification':'actual_old_offcenter_impulse_runtime_red_confirmed' if a.phase=='old' else 'actual_corrected_offcenter_impulse_pass','phase':a.phase,'profiles':profiles,'analytic_sha256':MODEL,'scope':'Actual public off-center instantaneous impulse, checked primitive mass/shape fixture, ordinary f32 operation order, finite represented angular response, explicit locked inertia, atomic unrepresentable final velocity. No broader rigid-body solver, force, center impulse, GPU, exact real arithmetic or timing claim.'}
 a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
