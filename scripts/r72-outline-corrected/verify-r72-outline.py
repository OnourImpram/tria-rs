#!/usr/bin/env python3
"""Fail-closed actual R72 old/new topological outline runtime proof."""
import argparse,collections,hashlib,json,pathlib,re
H=lambda b:hashlib.sha256(b).hexdigest()
ORACLE='30fc02661556f859640b9afba9b6d97ddf1dc11c80fe8163eea3098e346bfc53'
LEGACY={
 'r72_legacy_ordinary_cube_and_ordered_square':('cube','unit'),
 'r72_legacy_seams_creases_and_nonmanifold':('seam','fold_low','fold_high','nonmanifold'),
 'r72_legacy_degenerate_empty_and_topology':('degenerate','mixed','empty','domain'),
}
DESIRED={
 'r72_desired_noncollinear_cancellation_retains_borders':('sliver',('sliver',)),
 'r72_desired_tiny_finite_areas_retain_borders_and_crease':('tiny',('tiny_square','tiny_fold')),
 'r72_desired_huge_finite_areas_retain_borders_and_crease':('huge',('huge_square','huge_fold')),
}
CUBE='R72_OUTLINE_CUBE wire=18 sharp=12 source_exact=true'
DOMAIN='R72_OUTLINE_DOMAIN unsupported_raw_topologies=2 typed=true source_exact=true'
def marker_hash(rows):return H('\n'.join(sorted(rows)).encode())
def runtime(raw,phase,kind,cases):
 s=raw.decode();is_red=phase=='old' and kind=='desired'
 expected={n:list(labels) for n,labels in LEGACY.items()} if kind=='legacy' else {n:list(v[1]) for n,v in DESIRED.items()}
 assert len(re.findall(r'(?m)^\s*Running tests/r72_outline_'+kind+r'\.rs \(',s))==1
 assert re.findall(r'(?m)^running (\d+) tests?\s*$',s)==['3']
 test_headers=list(re.finditer(r'(?m)^test (r72_[a-z0-9_]+) \.\.\. ',s))
 assert collections.Counter(m[1] for m in test_headers)==collections.Counter(expected.keys())
 assert len(re.findall(r'(?m)^test .+? \.\.\. ',s))==3
 assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)==[('FAILED' if is_red else 'ok','0' if is_red else '3','3' if is_red else '0','0','0','0')]
 assert not re.search(r'(?m)^error\[E\d+\]:',s) and 'could not compile' not in s
 rows=[];panics=[]
 for i,m in enumerate(test_headers):
  b=s[m.start():test_headers[i+1].start() if i+1<len(test_headers) else len(s)]
  actual=re.findall(r'R72_OUTLINE_(?:ROW|CUBE|DOMAIN) [^\r\n]+',b)
  wanted=[CUBE if label=='cube' else DOMAIN if label=='domain' else cases[label]['old' if phase=='old' else 'corrected'] for label in expected[m[1]]]
  assert actual==wanted,(m[1],actual,wanted)
  assert re.findall(r'(?m)^(ok|FAILED)$',b)==['FAILED' if is_red else 'ok']
  diagnostic=re.findall(r"(?m)^thread '([^']+)'[^\n]* panicked at ([^:\n]+):(\d+):(\d+):\s*\n(R72_OUTLINE_CONTRACT group=[a-z]+)\s*$",b)
  if is_red:
   assert len(diagnostic)==1 and diagnostic[0][0]==m[1] and diagnostic[0][1].endswith('crates/tria-geometry/tests/r72_outline_desired.rs')
   assert diagnostic[0][4]=='R72_OUTLINE_CONTRACT group='+DESIRED[m[1]][0]
   panics.append({'test':m[1],'source':diagnostic[0][1],'line':int(diagnostic[0][2]),'column':int(diagnostic[0][3]),'message':diagnostic[0][4]})
  else:assert not diagnostic and 'panicked at' not in b and 'R72_OUTLINE_CONTRACT' not in b
  rows.extend(actual)
 assert rows and sorted(rows)==sorted(re.findall(r'R72_OUTLINE_(?:ROW|CUBE|DOMAIN) [^\r\n]+',s))
 assert len(re.findall(r'(?m)^thread .* panicked at ',s))==(3 if is_red else 0)
 if is_red:
  assert re.findall(r'(?m)^error: test failed, to rerun pass .+$',s) and len(panics)==3
  assert len(re.findall(r'(?m)^failures:\s*$',s))==2
 else:assert not re.search(r'(?m)^error:|^failures:',s)
 return {'tests':3,'passed':0 if is_red else 3,'failed':3 if is_red else 0,'markers':len(rows),'marker_sha256_sorted_no_terminal_lf':marker_hash(rows),'marker_rows':sorted(rows),'named_tests':sorted(expected),'expected_runtime_assertion_failures':sorted(panics,key=lambda x:x['test']),'raw_sha256':H(raw)}
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--phase',choices=('old','corrected'),required=True)
 p.add_argument('--dir',type=pathlib.Path,required=True)
 p.add_argument('--out',type=pathlib.Path,required=True)
 a=p.parse_args();e=a.dir;b=(e/'analytic.json').read_bytes();assert H(b)==ORACLE
 oracle=json.loads(b);assert oracle['classification']=='independent_fraction_and_ieee_f32_model_no_native_runtime';cases=oracle['cases']
 profiles={}
 for profile in ('debug','release'):
  row={}
  for kind in ('legacy','desired'):
   expected_exit=101 if a.phase=='old' and kind=='desired' else 0
   assert (e/f'{profile}-{kind}.exit').read_bytes()==f'{expected_exit}\n'.encode()
   row[kind]=runtime((e/f'{profile}-{kind}.log').read_bytes(),a.phase,kind,cases)
   row[kind]['actual_exit']=expected_exit
  profiles[profile]=row
 for kind in ('legacy','desired'):
  p0,p1=(profiles[mode][kind] for mode in ('debug','release'))
  assert p0['marker_rows']==p1['marker_rows'] and p0['named_tests']==p1['named_tests']
  assert p0['expected_runtime_assertion_failures']==p1['expected_runtime_assertion_failures']
 assert profiles['debug']['legacy']['markers']==10 and profiles['debug']['desired']['markers']==5
 out={'classification':'actual_old_outline_lost_valid_faces_runtime_red_confirmed' if a.phase=='old' else 'actual_corrected_outline_face_admission_pass','phase':a.phase,'profiles':profiles,'analytic_sha256':ORACLE,'scope':'Actual represented indexed static geometry: legacy signed-zero seam, order, fold, nonmanifold, degenerate, empty and typed topology controls; three intended runtime-red tests, five analytically modeled adversarial rows. No native runtime is implied by the Fraction oracle itself. No physics solver or universal exact arithmetic claim.'}
 a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
