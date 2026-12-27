#!/usr/bin/env python3
"""R82 exact raw proof. Independently verify every represented mesh occurrence and actual test status."""
import argparse, hashlib, json, math, re, struct
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{'bytes':len(b),'sha256':H(b)}
CANON=lambda x:json.dumps(x,sort_keys=True,separators=(',',':')).encode()
ORACLE='b36081267178371a3fb53846f0417652f6932cea3672383ff9c283191658e31b'
OFFICIAL_LOCAL='6aadc3a4ad2ea378f88fc869e25ce19ffc351aad016d7de984bd4afc0ccf351a'
PROFILES=('debug','release');SCOPES=('prior','desired','extrude','facing','tube','polygon')
RETAINED={
 'extrude':{'extrude::tests::bevels_are_closed_with_the_exact_volume_and_size','extrude::tests::sharp_corners_are_cut_short','extrude::tests::bevels_that_close_gaps_and_wrong_settings_are_errors','extrude::tests::steps_add_rows_and_side_uvs_measure_lengths','extrude::tests::shapes_follow_curves_without_turning_around_them'},
 'facing':{'every_primitive_faces_outward'},
 'tube':{'r80_prior_straight_frame','r80_prior_fine_circle_frame','r80_prior_exact_antipodal_sample','r80_prior_ordinary_spatial_frame','r80_prior_typed_denials','r80_desired_axis90_frame','r80_desired_mirror90_frame','r80_desired_near90_acute_frame','r80_desired_near90_obtuse_frame','r80_desired_near180_frame','r80_desired_near180_wide_dot_rounds'},
 'polygon':{'r79_prior_valid_polygons_and_extrusions','r79_prior_large_valid_and_typed_denials','r79_prior_private_ply_cut_policy','r79_desired_cross_base','r79_desired_cross_reversed','r79_desired_cross_mirrored','r79_desired_cross_scaled','r79_desired_cross_translated','r79_desired_cross_shape','r79_desired_cross_extrude'},
}
TEST_HEADER=re.compile(r'^test ([A-Za-z0-9_:]+) \.\.\. ',re.M)
RESULT=re.compile(r'^test result: (ok|FAILED)[.] (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;',re.M)
PREFIX=re.compile(r'^(?:test [A-Za-z0-9_:]+ \.\.\. )?')
WORD=r'[0-9a-f]{8}';V3=WORD+','+WORD+','+WORD;V2=WORD+','+WORD;NAME=r'[a-z0-9_]+'
PAT={
 'CASE':re.compile(r'R82_SWEEP_CASE case=(?P<case>'+NAME+r') samples=3 vertices=32 indices=60 triangles=20 point_calls=3 tangent_calls=3'),
 'INPUT':re.compile(r'R82_SWEEP_INPUT case=(?P<case>'+NAME+r') level=(?P<level>[0-2]) p=(?P<p>'+V3+r') t=(?P<t>'+V3+r')'),
 'INDEX':re.compile(r'R82_SWEEP_INDEX case=(?P<case>'+NAME+r') data=(?P<data>\d+(?:,\d+){59})'),
 'VERTEX':re.compile(r'R82_SWEEP_VERTEX case=(?P<case>'+NAME+r') i=(?P<i>\d+) level=(?P<level>[0-2]) corner=(?P<corner>[0-3]) p=(?P<p>'+V3+r') n=(?P<n>'+V3+r') uv=(?P<uv>'+V2+r')'),
 'BOUNDS':re.compile(r'R82_SWEEP_BOUNDS case=(?P<case>'+NAME+r') min=(?P<lo>'+V3+r') max=(?P<hi>'+V3+r')'),
 'RESULT':re.compile(r'R82_SWEEP_RESULT case=(?P<case>'+NAME+r') geometry=true point_mismatch=(?P<p>\d+) normal_mismatch=(?P<n>\d+)'),
 'DENIAL':re.compile(r'R82_SWEEP_DENIAL case=(?P<case>'+NAME+r') error=(?P<error>[A-Za-z]+) point_calls=(?P<point>[03]) tangent_calls=(?P<tangent>[03])'),
}
def vector(s):
 v=tuple(struct.unpack('>f',bytes.fromhex(x))[0] for x in s.split(','));assert all(math.isfinite(x) for x in v);return v
def near(a,b,t):
 return len(a)==len(b) and all(math.isfinite(x) and math.isfinite(y) and abs(x-y)<=t for x,y in zip(a,b))
def marker_rows(raw,prefix):
 out=[]
 for line in raw.decode().splitlines():
  if prefix not in line:continue
  assert line.count(prefix)==1
  pos=line.index(prefix);assert re.fullmatch(PREFIX,line[:pos]),('unexpected marker prefix',line);out.append(line[pos:])
 return out
def statuses(raw,scope,phase,o):
 s=raw.decode();expected=RETAINED.get(scope,{n for n in o['tests'] if n.startswith('r82_'+scope+'_')})
 names=TEST_HEADER.findall(s);assert len(names)==len(set(names)) and set(names)==expected,(scope,names,expected)
 summaries=RESULT.findall(s);assert len(summaries)==1
 state,passed,failed,ignored,measured,filtered=summaries[0];passed,failed,ignored,measured,filtered=map(int,(passed,failed,ignored,measured,filtered))
 old_red=phase=='old' and scope=='desired';assert (state,passed,failed,ignored,measured)==(('FAILED',0,2,0,0) if old_red else ('ok',len(expected),0,0,0)),(scope,summaries)
 if scope in ('prior','desired'):assert filtered==6-len(expected)
 elif scope!='extrude':assert filtered==0
 assert 'error[E' not in s and 'could not compile' not in s and 'test result: FAILED' not in s if not old_red else 'error[E' not in s and 'could not compile' not in s
 if old_red:
  for case in ('negative_quarter','near_antipode'):assert s.count('R82 intended asymmetric section phase mismatch case='+case)==1
  assert s.count('R82 unrelated geometry or stream defect')==0
  assert len(re.findall(r'(?m)^test .+ \.\.\. FAILED$',s))<=2
 return {'names':sorted(expected),'passed':passed,'failed':failed,'ignored':ignored,'measured':measured,'filtered':filtered,'expected_old_runtime_failure':old_red}
def verify_mesh(raw,scope,phase,o):
 markers=marker_rows(raw,'R82_SWEEP_');expected_cases={c for n,cases in o['tests'].items() if n.startswith('r82_'+scope+'_') for c in cases}
 by={};denials={};t=o['tolerance']
 for s in markers:
  tag=s.split(' ',1)[0].removeprefix('R82_SWEEP_');assert tag in PAT;m=PAT[tag].fullmatch(s);assert m is not None,s;x=m.groupdict();case=x['case']
  if tag=='DENIAL':
   assert case not in denials and scope=='prior';denials[case]=s;want=o['denials'][case];assert x['error']==want['error'] and int(x['point'])==int(x['tangent'])==want['calls']
  else:
   assert case in expected_cases;by.setdefault(case,[]).append((tag,x,s))
 assert set(by)==expected_cases and set(denials)==(set(o['denials']) if scope=='prior' else set())
 assert len(markers)==39*len(expected_cases)+len(denials)
 cases={}
 for case,rows in sorted(by.items()):
  assert [tag for tag,_,_ in rows]==['CASE','INPUT','INPUT','INPUT','INDEX',*(['VERTEX']*32),'BOUNDS','RESULT']
  want=o['cases'][case];old=phase=='old';point_key='old_point' if old else 'point';normal_key='old_normal' if old else 'normal'
  for i,(_,x,s) in enumerate(rows[1:4]):
   r=want['samples'][i];assert int(x['level'])==i and x['p']==r['p_words'] and x['t']==r['t_words']
  assert list(map(int,rows[4][1]['data'].split(',')))==o['indices']
  vertices=[];pm=nm=0
  for i,(_,x,s) in enumerate(rows[5:37]):
   w=want['vertices'][i];assert tuple(int(x[k]) for k in ('i','level','corner'))==(i,w['level'],w['corner'])
   p,n,uv=map(vector,(x['p'],x['n'],x['uv']));assert near(p,w[point_key],t) and near(n,w[normal_key],t) and near(uv,w['uv'],t),(case,i,p,n,uv,w)
   # Cap U/V and side U are authored dyadics; preserve their exact raw words.
   exact_uv=tuple(struct.pack('>f',float(v)).hex() for v in w['uv'])
   assert x['uv'].split(',')[0]==exact_uv[0] and (w['edge'] is not None or x['uv'].split(',')[1]==exact_uv[1])
   pm+=int(not near(p,w['point'],t));nm+=int(not near(n,w['normal'],t));vertices.append({'i':i,'level':w['level'],'corner':w['corner'],'p':x['p'],'n':x['n'],'uv':x['uv'],'marker':s})
  actual_points=[vector(v['p']) for v in vertices]
  lo=tuple(min(p[i] for p in actual_points) for i in range(3));hi=tuple(max(p[i] for p in actual_points) for i in range(3))
  assert vector(rows[37][1]['lo'])==lo and vector(rows[37][1]['hi'])==hi
  expected_mismatch=want['old_mismatches' if old else 'corrected_mismatches'];assert [pm,nm]==expected_mismatch==[int(rows[38][1]['p']),int(rows[38][1]['n'])]
  cases[case]={'markers':[s for _,_,s in rows],'vertices':vertices,'actual_point_normal_mismatches':[pm,nm],'bounds':rows[37][2],'geometry_true':True}
 return {'cases':cases,'denials':dict(sorted(denials.items())),'markers_count':len(markers),'canonical_marker_sha256':H(CANON(sorted(markers)))}
def verify_official(p,o):
 b=p.read_bytes();j=json.loads(b);assert j['classification']=='actual_official_three_r188_extrude_geometry_position_reference_only' and j['revision']=='188' and j['phaseAlignment']=='(-v,u), starting tangent +Z'
 assert set(j['cases'])==set(o['official_cases']);t=o['tolerance']
 for case,r in j['cases'].items():
  expected=[v for ring in o['cases'][case]['rings'] for v in ring];assert r['positionCount']==len(r['positionWords'])==60 and r['pointCalls']==r['tangentCalls']==[0,.5,1] and r['allExpectedRings'] is True
  counts=[0]*12
  for s in r['positionWords']:
   assert re.fullmatch(V3,s);p=vector(s);matches=[i for i,v in enumerate(expected) if near(p,v,t)];assert len(matches)==1;counts[matches[0]]+=1
  assert counts==r['levelCornerOccurrences'] and all(v>0 for v in counts)
 return {'actual_reference':R(b),'official_local_byte_exact':H(b)==OFFICIAL_LOCAL,'revision':'188','cases':j['cases'],'actual_positions':360,'ring_corner_sets':72}
def verify_phase(e,phase,o,official):
 profiles={}
 for profile in PROFILES:
  scopes={}
  for scope in SCOPES:
   lp=e/f'{profile}-{scope}.log';ep=e/f'{profile}-{scope}.exit';raw=lp.read_bytes();expected_exit=101 if phase=='old' and scope=='desired' else 0;assert ep.read_bytes()==(str(expected_exit)+'\n').encode()
   st=statuses(raw,scope,phase,o);row={'log':R(raw),'exit':expected_exit,'actual_statuses':st}
   if scope in ('prior','desired'):row['raw']=verify_mesh(raw,scope,phase,o)
   elif scope in ('tube','polygon'):
    markers=marker_rows(raw,'R80_TUBE_' if scope=='tube' else 'R79_POLYGON_');assert markers and len(markers)==len(set(markers));row['retained_markers']=sorted(markers);row['retained_marker_sha256']=H(CANON(sorted(markers)))
   scopes[scope]=row
  profiles[profile]=scopes
 # Same actual selected named statuses, complete raw cases and retained markers
 # in both profiles, with only compiler/timing log bytes differing.
 for scope in SCOPES:
  a={k:v for k,v in profiles['debug'][scope].items() if k!='log'};b={k:v for k,v in profiles['release'][scope].items() if k!='log'};assert a==b,(scope,'profile differences')
 return {'classification':'R82_actual_native_intended_old_runtime_red_and_healthy' if phase=='old' else 'R82_actual_native_corrected_green','phase':phase,'profiles':profiles,'official':official,'raw_cases_per_profile':10,'raw_vertices_per_profile':320,'raw_markers_per_profile':396,'retained_tests_per_profile':27,'prior_r82_tests_per_profile':4,'desired_r82_tests_per_profile':2}
def retained(old,new):
 assert old['classification']=='R82_actual_native_intended_old_runtime_red_and_healthy' and old['phase']=='old'
 for profile in PROFILES:
  a=old['profiles'][profile];b=new['profiles'][profile]
  for scope in ('prior','extrude','facing','tube','polygon'):assert {k:v for k,v in a[scope].items() if k!='log'}=={k:v for k,v in b[scope].items() if k!='log'},(profile,scope)
  for name,x in a['desired']['raw']['cases'].items():
   y=b['desired']['raw']['cases'][name];assert x['actual_point_normal_mismatches']==[20,16] and y['actual_point_normal_mismatches']==[0,0]
   assert x['markers'][:5]==y['markers'][:5] # complete case, authored samples and index buffer
   for p,q in zip(x['vertices'],y['vertices']):
    assert (p['i'],p['level'],p['corner'],p['uv'])==(q['i'],q['level'],q['corner'],q['uv'])
    if p['level']==0:assert p==q
    if p['i']<8:assert p['n']==q['n'] # cap normals unaffected
 assert old['official']['cases']==new['official']['cases']
 return {'both_profiles_old_healthy_and_denials_byte_exact':True,'all_27_retained_named_status_and_raw_marker_rows_exact':True,'desired_all_inputs_indices_uv_first_ring_and_cap_normals_exact':True,'official_full_position_words_exact':True}
def main():
 p=argparse.ArgumentParser();p.add_argument('--phase',choices=('old','corrected'),required=True);p.add_argument('--evidence',type=Path,required=True);p.add_argument('--oracle',type=Path,required=True);p.add_argument('--official',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--baseline',type=Path);p.add_argument('--baseline-sha256');a=p.parse_args()
 b=a.oracle.read_bytes();assert H(b)==ORACLE;o=json.loads(b);off=verify_official(a.official,o);result=verify_phase(a.evidence,a.phase,o,off)
 if a.phase=='corrected':
  assert a.baseline and a.baseline_sha256;raw=a.baseline.read_bytes();assert H(raw)==a.baseline_sha256;result['baseline_actual']=R(raw);result['retention']=retained(json.loads(raw),result)
 else:assert a.baseline is None and a.baseline_sha256 is None
 assert not a.out.exists();a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 print(json.dumps({'phase':a.phase,'receipt':R(a.out.read_bytes()),'raw_vertices_per_profile':320,'raw_markers_per_profile':396,'retained_tests_per_profile':27,'actual_official_positions':360},sort_keys=True))
if __name__=='__main__':main()
