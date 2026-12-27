#!/usr/bin/env python3
"""Fail closed on exact R77 model, native intended old red or corrected results, and retained R61."""
import argparse,hashlib,json,math,pathlib,re,struct
H=lambda b:hashlib.sha256(b).hexdigest()
MODEL_SHA='20155307cb1aad5afd4f9988f0106ab6f5544e16f4452e44e53f66b97516593e'
TARGET='r77_reflected_affine_bake'
R61={
 'legacy':('r61_position_morph_bake_legacy',{'r61_legacy_manual_bake_preserves_pose_and_old_base_transform','r61_legacy_rejects_present_morphs_even_when_empty'}),
 'desired':('r61_position_morph_bake',{'r61_bakes_position_morphs_without_translation_into_deltas','r61_rejects_all_present_skin_and_dependent_morph_streams','r61_invalid_or_unrepresentable_transform_rejects_atomically','r61_morph_free_empty_and_raw_topologies_preserve_existing_semantics'}),
}
def words(text):
 a=text.split(',');assert len(a)==3 and all(re.fullmatch('[0-9a-f]{8}',x) for x in a)
 return [struct.unpack('>f',bytes.fromhex(x))[0] for x in a]
def direction(actual,wanted):
 assert len(actual)==len(wanted)==3 and all(math.isfinite(x) and abs(x-y)<=2e-6 for x,y in zip(actual,wanted))
 assert abs(sum(x*x for x in actual)-1)<=4e-6
def verify_rows(rows,expected,phase):
 assert len(rows)==len(expected) and len(rows)==len(set(rows))
 for text,exp in zip(rows,expected):
  fields=text.split()[1:];assert all(x.count('=')==1 for x in fields)
  q=dict(x.split('=',1) for x in fields);assert len(q)==len(fields)
  expect={**exp['common'],**exp[phase]}
  assert set(q)==set(expect)|{'normal','tangent'}
  assert {k:q[k] for k in expect}==expect,(q,expect)
  direction(words(q['normal']),exp['normal']);direction(words(q['tangent']),exp['tangent'])
 return dict(rows=len(rows),marker_sha256=H('\n'.join(rows).encode()),marker_rows=rows)
def runtime(raw,key,phase,m):
 s=raw.decode();name=m['targets'][key];old_red=phase=='old' and key!='healthy'
 assert len(re.findall(r'(?m)^\s*Running tests/'+TARGET+r'\.rs \(',s))==1
 assert re.findall(r'(?m)^running (\d+) tests?\s*$',s)==['1']
 assert re.findall(r'(?m)^test ([a-z0-9_]+) \.\.\. ',s)==[name]
 wanted=('FAILED','0','1','0','0','3') if old_red else ('ok','1','0','0','0','3')
 assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;',s)==[wanted]
 marks=re.findall(r'R77_AFFINE_BAKE [^\r\n]+',s)
 r=verify_rows(marks,m['groups'][key],phase)
 rejects=re.findall(r'R77_AFFINE_REJECT [^\r\n]+',s);assert rejects==(m['rejects'] if key=='healthy' else [])
 terminal=f'R77_AFFINE_TERMINAL case={key} rows={30 if key=="healthy" else 6} rejects={6 if key=="healthy" else 0} orientation={0 if old_red else 1}'
 assert re.findall(r'R77_AFFINE_TERMINAL [^\r\n]+',s)==[terminal]
 if old_red:
  assert re.findall(r'(?m)^R77_EXPECTED_REFLECTION_ORIENTATION case=([^\r\n]+)$',s)==[key]
  assert len(re.findall(r'(?m)^thread .+ panicked at ',s))==1
  assert not re.search(r'error\[E\d+\]:|R77_HEALTHY_ORIENTATION',s)
  assert len(re.findall(r'(?m)^error: test failed, to rerun pass .+$',s))==1
  assert re.findall(r'(?m)^FAILED$',s)==['FAILED']
 else:
  assert not re.search(r'(?m)^error(?:\[E\d+\])?:|panicked at|^failures:|^FAILED$',s)
  assert re.findall(r'(?m)^ok$',s)==['ok']
 return dict(r,tests=1,passed=0 if old_red else 1,failed=1 if old_red else 0,filtered=3,exit=101 if old_red else 0,rejects=rejects,terminal=terminal,raw_bytes=len(raw),raw_sha256=H(raw),classification='sole intended orientation aggregate assertion' if old_red else 'actual pass')
def retained(raw,key,m):
 s=raw.decode();target,names=R61[key];n=len(names)
 assert len(re.findall(r'(?m)^\s*Running tests/'+target+r'\.rs \(',s))==1
 assert re.findall(r'(?m)^running (\d+) tests?\s*$',s)==[str(n)]
 observed=re.findall(r'(?m)^test ([a-z0-9_]+) \.\.\. ',s)
 assert len(observed)==len(set(observed))==n and set(observed)==names
 assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;',s)==[('ok',str(n),'0','0','0','0')]
 assert not re.search(r'(?m)^error(?:\[E\d+\])?:|panicked at|^failures:',s)
 rows=sorted(re.findall(r'R61_AFFINE_[A-Z_]+ [^\r\n]+',s))
 assert rows==m['retained_r61'][key] and len(rows)==len(set(rows))==(12 if key=='legacy' else 26),(key,rows,m['retained_r61'][key])
 dig=H('\n'.join(rows).encode());assert dig==m['retained_r61_sha256'][key]
 return dict(passed=n,markers=len(rows),names=sorted(names),marker_rows=rows,marker_sha256=dig,raw_sha256=H(raw),raw_bytes=len(raw))
def official(raw,m):
 q=json.loads(raw);assert q['revision']=='188' and len(q['rows'])==8
 assert {x['key'] for x in q['rows']}==set(m['bases'])
 for x in q['rows']:
  b=m['bases'][x['key']]
  assert x['determinant']==b['determinant'] and x['positionsWords']==b['positions_words']
  direction(x['normal'],b['normal']);direction(x['tangent'],b['tangent'])
  assert x['threeIndicesUnchanged']==[0,1,2] and x['threeHandsUnchanged']==[1,-1,1]
 return dict(cases=8,vertices=24,sha256=H(raw),bytes=len(raw),limited_geometry_fields=True,not_winding_or_hand_parity=True)
def verify(root,phase):
 b=(root/'analytic.json').read_bytes();assert H(b)==MODEL_SHA;m=json.loads(b)
 assert (root/'official.exit').read_bytes()==b'0\n'
 assert re.findall(r'(?m)^R77_R188_REFERENCE revision=188 cases=8 vertices=24 limited=1$',(root/'official.log').read_text())==['R77_R188_REFERENCE revision=188 cases=8 vertices=24 limited=1']
 result=dict(phase=phase,analytic_sha256=MODEL_SHA,official=official((root/'official.json').read_bytes(),m),profiles={})
 for profile in ('debug','release'):
  def data(label,exit):
   n=profile+'-'+label
   assert (root/(n+'.exit')).read_bytes()==(str(exit)+'\n').encode()
   return (root/(n+'.log')).read_bytes()
  actual={k:runtime(data(k,101 if phase=='old' and k!='healthy' else 0),k,phase,m) for k in m['targets']}
  controls={k:retained(data('r61-'+k,0),k,m) for k in R61}
  result['profiles'][profile]=dict(tests=4,passed=1 if phase=='old' else 4,failed=3 if phase=='old' else 0,markers=48,actual=actual,retained_r61=controls)
 for key in m['targets']:
  assert result['profiles']['debug']['actual'][key]['marker_rows']==result['profiles']['release']['actual'][key]['marker_rows']
 result['classification']='R77_actual_old_three_reflected_orientation_runtime_failures' if phase=='old' else 'R77_actual_corrected_all_four_orientation_tests_pass'
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('old','corrected'),required=True);p.add_argument('--dir',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 a.out.write_text(json.dumps(verify(a.dir,a.phase),sort_keys=True,indent=2)+'\n')
