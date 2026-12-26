#!/usr/bin/env python3
"""Independent exact Fraction and IEEE f32 supplemental linear/atomic proof."""
import argparse,hashlib,json,math,pathlib,re,struct
from fractions import Fraction as F
H=lambda b:hashlib.sha256(b).hexdigest()
def f32(v):
 try:return struct.unpack('<f',struct.pack('<f',float(v)))[0]
 except OverflowError:return math.copysign(math.inf,v)
def word(v):
 if math.isnan(v):return 'nan'
 if math.isinf(v):return 'inf' if v>0 else '-inf'
 return f'{int.from_bytes(struct.pack("<f",v),"little"):08x}'
def words(v):return ','.join(map(word,v))
def row(label,v,w,sleep,timer):
 return f'R73_IMPULSE_LINEAR_ROW case={label} linear={words(v)} angular={words(w)} sleeping={str(sleep).lower()} timer={word(timer)} other_state_exact=true'
def model():
 s=F(2)**127;j=s;inverse_mass=F(2);inverse_inertia=F(3);arm=F(2)**-100
 recoverable=-s+j*inverse_mass;linear=j*inverse_mass;angular=-arm*j*inverse_inertia
 assert recoverable==s and math.isfinite(f32(recoverable)) and math.isinf(f32(linear))
 assert angular==-402653184 and f32(angular)==angular
 ordinary_w=(.25,-.5,.75);z=(0.,0.,0.)
 return {
 'r73_supplement_linear_product_overflow_recovers_finite_final_sum':{
 'label':'recoverable-linear','group':'recoverable','exact_final_linear':str(recoverable),
 'old':row('recoverable-linear',(f32(f32(j*inverse_mass)+f32(-s)),0.,0.),ordinary_w,False,0.),
 'corrected':row('recoverable-linear',(f32(recoverable),0.,0.),ordinary_w,False,0.)},
 'r73_supplement_unrepresentable_linear_rejects_finite_angular_response':{
 'label':'unrepresentable-linear','group':'atomic','exact_final_linear':str(linear),'exact_final_angular_z':str(angular),
 'old':row('unrepresentable-linear',(f32(linear),0.,0.),(0.,0.,f32(angular)),False,0.),
 'corrected':row('unrepresentable-linear',z,z,True,.75)}}
def runtime(raw,mode,rc):
 s=raw.decode();red=mode=='old';m=model();expected=list(m)
 assert rc==(101 if red else 0)
 assert len(re.findall(r'(?m)^\s*Running tests/r73_impulse_linear_supplement\.rs \(',s))==1
 assert re.findall(r'(?m)^running (\d+) tests?\s*$',s)==['2']
 assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)==[('FAILED','0','2','0','0','0') if red else ('ok','2','0','0','0','0')]
 assert not re.search(r'(?m)^error\[E\d+\]:',s) and 'could not compile' not in s
 heads=list(re.finditer(r'(?m)^test (r73_[a-z0-9_]+) \.\.\. ',s));assert sorted(h[1] for h in heads)==sorted(expected) and len(re.findall(r'(?m)^test .+? \.\.\. ',s))==2
 rows=[];panics=[]
 for i,h in enumerate(heads):
  b=s[h.start():heads[i+1].start() if i+1<len(heads) else len(s)]
  actual=re.findall(r'R73_IMPULSE_LINEAR_ROW [^\r\n]+',b);assert actual==[m[h[1]][mode]]
  assert re.findall(r'(?m)^(ok|FAILED)$',b)==['FAILED' if red else 'ok']
  d=re.findall(r"(?m)^thread '([^']+)'[^\n]* panicked at ([^:\n]+):(\d+):(\d+):\s*\n(R73_IMPULSE_LINEAR_CONTRACT group=[a-z]+)\s*$",b)
  if red:
   assert len(d)==1 and d[0][0]==h[1] and d[0][1].endswith('crates/tria-physics/tests/r73_impulse_linear_supplement.rs') and d[0][4]=='R73_IMPULSE_LINEAR_CONTRACT group='+m[h[1]]['group']
   panics.append({'test':h[1],'source':d[0][1],'line':int(d[0][2]),'column':int(d[0][3]),'message':d[0][4]})
  else:assert not d and 'panicked at' not in b and 'R73_IMPULSE_LINEAR_CONTRACT' not in b
  rows.extend(actual)
 assert len(rows)==2 and sorted(rows)==sorted(re.findall(r'R73_IMPULSE_LINEAR_ROW [^\r\n]+',s))
 assert len(re.findall(r'(?m)^thread .* panicked at ',s))==(2 if red else 0)
 if red:assert len(re.findall(r'(?m)^failures:\s*$',s))==2 and re.findall(r'(?m)^error: test failed, to rerun pass .+$',s)
 else:assert not re.search(r'(?m)^error:|^failures:',s)
 return {'actual_exit':rc,'passed':0 if red else 2,'failed':2 if red else 0,'marker_rows':sorted(rows),'marker_sha256_sorted_no_terminal_lf':H('\n'.join(sorted(rows)).encode()),'expected_runtime_assertions':sorted(panics,key=lambda x:x['test']),'raw_sha256':H(raw)}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('model','old','corrected'),required=True);p.add_argument('--dir',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 if a.phase=='model':out={'classification':'independent_Fraction_and_IEEE_f32_model_only','cases':model()}
 else:
  assert a.dir
  rows={ph:runtime((a.dir/(ph+'.log')).read_bytes(),a.phase,int((a.dir/(ph+'.exit')).read_bytes())) for ph in ('debug','release')}
  assert {k:v for k,v in rows['debug'].items() if k!='raw_sha256'}=={k:v for k,v in rows['release'].items() if k!='raw_sha256'}
  out={'classification':'actual_R73_linear_supplement_'+('old_runtime_red' if a.phase=='old' else 'corrected_pass'),'phase':a.phase,'profiles':rows,'scope':'Independent supplemental actual linear-only recovery and atomic converse, no original R73 fixture edit or broader solver claim.'}
 a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
