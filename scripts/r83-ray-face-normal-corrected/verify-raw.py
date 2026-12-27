#!/usr/bin/env python3
"""Frozen R83 complete-native-marker and official reference proof; no engine execution."""
import argparse,collections,hashlib,json,math,re,struct
from pathlib import Path

if not __debug__: raise RuntimeError('strict proof assertions must remain enabled')
HERE=Path(__file__).resolve().parent
ORACLE=json.loads((HERE/'oracle.json').read_bytes())
RETAIN={
 'r72_outline_legacy':['r72_legacy_degenerate_empty_and_topology','r72_legacy_ordinary_cube_and_ordered_square','r72_legacy_seams_creases_and_nonmanifold'],
 'r72_outline_desired':['r72_desired_huge_finite_areas_retain_borders_and_crease','r72_desired_noncollinear_cancellation_retains_borders','r72_desired_tiny_finite_areas_retain_borders_and_crease'],
 'r76_all_triangle_ray_legacy':['r76_legacy_nearest_and_individual_triangle_contacts'],
 'r76_all_triangle_ray_desired':['r76_desired_ordered_all_triangle_contacts'],
 'r76_all_ray_max_distance_legacy':['r76_legacy_representable_distance_rounding_boundary'],
 'r76_all_ray_max_distance_desired':['r76_desired_all_hit_representable_distance_rounding_boundary'],
 'r76_all_ray_midpoint_legacy':['r76_legacy_weighted_midpoint_rounds_finite'],
 'r76_all_ray_midpoint_desired':['r76_desired_all_hit_weighted_midpoint_rounds_finite'],
 'r81_world_ray_point':['r81_desired_anisotropic_negative','r81_desired_identity_negative','r81_desired_identity_positive','r81_desired_reflected','r81_desired_scaled','r81_desired_translated','r81_prior_misses_and_invalid_transforms','r81_prior_non_dyadic_exact_local_parameter','r81_prior_object_space_nearest_and_all','r81_prior_world_ties_and_resolvable_layers']}
TARGET='r83_ray_hit_face_normal'
RED={
 'r83_desired_huge_forward':'huge-forward','r83_desired_huge_reverse':'huge-reverse',
 'r83_desired_sliver_forward':'sliver-forward','r83_desired_sliver_reverse':'sliver-reverse',
 'r83_desired_tilted_huge_forward':'tilted-huge-forward','r83_desired_tilted_huge_reverse':'tilted-huge-reverse'}
HEALTHY={
 'r83_prior_face_fallback_and_winding':['ordinary-front','ordinary-back','ordinary-reverse','tiny-face','ordinary-tilted'],
 'r83_prior_shading_precedes_fallback':['sliver-authored','huge-authored','ordinary-cancel'],
 'r83_prior_shared_ties_and_denials':['shared-tie']}
ORDER=[RED[k] for k in sorted(RED)]+[c for k in sorted(HEALTHY) for c in HEALTHY[k]]
DENIED=['degenerate','empty','lines','points','ordinary-miss']
assert len(ORDER)==15 and set(ORDER)==set(ORACLE['cases']) and set(DENIED)==set(ORACLE['denied'])
assert sum(map(len,RETAIN.values()))==22

def R(data):return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
def fw(x):return struct.pack('>f',x).hex()
def unpack_words(value,k):
 bits=value.split(',');assert len(bits)==k and all(re.fullmatch('[0-9a-f]{8}',x) for x in bits),value
 result=[struct.unpack('>f',bytes.fromhex(x))[0] for x in bits];assert all(math.isfinite(x) for x in result)
 return result
def same_word_value(a,b,k):
 # Analytic zero may carry either sign; raw exact words are retained in the
 # evidence and no signed-zero alteration is allowed in the old/new join.
 return unpack_words(a,k)==unpack_words(b,k)
def direction_matches(actual,want,bound=2e-6):
 if all(abs(x)==1 or x==0 for x in want):return actual==want
 return all(abs(a-b)<=bound for a,b in zip(actual,want)) and abs(sum(x*x for x in actual)-1)<=2*bound

def parse_target(root,profile,phase):
 file=root/f'{profile}-{TARGET}.log';data=file.read_bytes();log=data.decode()
 code=int((root/f'{profile}-{TARGET}.exit').read_text().strip());old=phase=='old'
 assert code==(101 if old else 0)
 names=re.findall(r'^test (r83_[a-z0-9_]+) \.\.\.',log,re.M)
 assert names==sorted([*RED,*HEALTHY]),names
 summary=re.findall(r'^test result: (?:ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;',log,re.M)
 assert summary==([('3','6','0','0','0')] if old else [('9','0','0','0','0')]),summary
 panics=re.findall(r'panicked at',log)
 if old:
  assert len(panics)==6
  gaps=re.findall(r'R83 intended geometric face normal mismatch case=([a-z-]+)',log)
  assert sorted(gaps)==sorted(RED.values()),gaps
  failed=re.findall(r'^    (r83_[a-z0-9_]+)$',log,re.M)
  assert sorted(failed)==sorted(RED),failed
 else:
  assert not panics and 'R83 intended geometric face normal mismatch' not in log
 markers=[]
 for line in log.splitlines():
  if 'R83_' not in line:continue
  assert line.count('R83_')==1
  markers.append(line[line.index('R83_'):])
 cursor=iter(markers);payloads={};sources={};results={}
 for case in ORDER:
  model=ORACLE['cases'][case];src=next(cursor)
  assert src=='R83_SOURCE case='+case+' '+model['source'],(case,'source snapshot')
  sources[case]=src;count=matches=0
  for route in ORACLE['routes']:
   hits=model['hits'] if route.endswith('-all') else model['hits'][:1]
   for slot,wanted in enumerate(hits):
    row=next(cursor);prefix=f'R83_PAYLOAD case={case} route={route} slot={slot} '
    assert row.startswith(prefix),row
    p=dict(part.split('=') for part in row[len(prefix):].split(' '))
    assert list(p)==['triangle','distance','point','bary','normal','uv'] and int(p['triangle'])==wanted['triangle']
    assert p['distance']==wanted['distance']
    for key,k in [('point',3),('bary',3),('uv',2)]:
     assert same_word_value(p[key],wanted[key],k),(case,route,key,p[key],wanted[key])
    actual=unpack_words(p['normal'],3);match=direction_matches(actual,wanted['normal'])
    assert match==(not (old and model['red'])),(case,route,actual,wanted['normal'])
    if old and model['red']:assert actual==[0.0,0.0,0.0]
    matches+=match;count+=1
    payloads[f'{case}/{route}/{slot}']=p
  result=next(cursor);assert result==f'R83_RESULT case={case} routes=13 hits={count} normal_matches={matches} source_exact=true'
  results[case]={'hits':count,'normal_matches':matches}
 deny=[]
 for case in DENIED:
  src=next(cursor);assert src=='R83_SOURCE case='+case+' '+ORACLE['denied'][case],(case,'denied source')
  sources[case]=src
  for route in ORACLE['routes']:
   value=next(cursor);assert value==f'R83_MISS case={case} route={route} hits=0';deny.append(value)
  value=next(cursor);assert value==f'R83_DENIED case={case} routes=13 hits=0 source_exact=true';deny.append(value)
 for case in ORACLE['invalid_rays']:
  value=next(cursor);assert value==f'R83_INVALID_RAY case={case} rejected=true';deny.append(value)
 assert next(cursor,None) is None
 assert len(payloads)==201 and len(sources)==20 and len(deny)==73 and sum(x['hits'] for x in results.values())==201
 assert sum(x['normal_matches'] for x in results.values())==(123 if old else 201)
 assert len(markers)==309
 return {'log':R(data),'exit':code,'names':names,'summary':summary[0],'source':sources,'payloads':payloads,'results':results,'denied':deny,'markers':R(('\n'.join(markers)+'\n').encode()),'counts':{'payloads':201,'red_payloads':78,'healthy_payloads':123,'normal_matches':123 if old else 201,'denied_routes':65,'invalid_rays':3}}

def retained(root,profile):
 out={}
 for target,names in RETAIN.items():
  data=(root/f'{profile}-{target}.log').read_bytes();log=data.decode();assert (root/f'{profile}-{target}.exit').read_bytes()==b'0\n'
  prefix=target[:3].upper()+'_'
  assert not re.findall(r'panicked at',log) and re.findall(r'^test (r[0-9]+_[a-z0-9_]+) \.\.\.',log,re.M)==names
  summaries=re.findall(r'^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;',log,re.M)
  assert summaries==[(str(len(names)),'0','0','0','0')]
  markers=[line[line.index(prefix):] for line in log.splitlines() if prefix in line]
  assert markers,(profile,target)
  out[target]={'names':names,'exit':0,'log':R(data),'markers':markers}
 return out

def official(path):
 data=path.read_bytes();actual=json.loads(data)
 assert actual['revision']=='188' and actual['comparison']=='Triangle.getNormal and Ray.intersectTriangle only'
 assert set(actual['rows'])==set(ORACLE['official']) and len(actual['rows'])==17
 for case,w in ORACLE['official'].items():
  x=actual['rows'][case]
  assert x['positions']==w['vertices'] and x['origin']==w['origin'] and x['direction']==w['direction']
  word_value=lambda v:[fw(a) for a in v]
  assert x['positionWords']==[word_value(v) for v in w['vertices']]
  assert x['originWords']==word_value(w['origin'])
  # JSON cannot retain negative zero but the recorded raw direction can.
  assert [float(struct.unpack('>f',bytes.fromhex(k))[0]) for k in x['directionWords']]==w['direction']
  assert x['point']==w['point'] and direction_matches(x['normal'],w['normal'],1e-15),(case,x)
  for k in ['normal','point']:
   words=x[k+'Words'];assert len(words)==3
   assert [struct.unpack('>d',bytes.fromhex(v))[0] for v in words]==x[k],(case,k)
 return {'raw':R(data),'rows':actual['rows'],'count':17}

def compare(older,current):
 # Complete byte-word equality except only the explicit affected normals
 # and their count marker. Independently checked both before this join.
 for k in ['source','denied','names']:assert older[k]==current[k],k
 changed=[]
 assert older['payloads'].keys()==current['payloads'].keys()
 for k,a in older['payloads'].items():
  b=current['payloads'][k];is_red=ORACLE['cases'][k.split('/')[0]]['red']
  assert {x:y for x,y in a.items() if x!='normal'}=={x:y for x,y in b.items() if x!='normal'},k
  assert (a['normal']!=b['normal'])==is_red,k
  if is_red:changed.append(k)
 assert len(changed)==78
 return {'normal_only_changed':changed,'healthy_exact':123,'non_normal_exact':201,'source_exact':20,'denial_rows_exact':73}

def main():
 p=argparse.ArgumentParser();p.add_argument('--phase',required=True,choices=['old','corrected']);p.add_argument('--root',required=True,type=Path);p.add_argument('--prior',type=Path);a=p.parse_args()
 assert (a.prior is not None)==(a.phase=='corrected')
 profiles={}
 for profile in ['debug','release']:
  profiles[profile]={'current':parse_target(a.root,profile,a.phase),'retained':retained(a.root,profile)}
  if a.prior:
   old=parse_target(a.prior,profile,'old');r=retained(a.prior,profile)
   profiles[profile]['join']=compare(old,profiles[profile]['current'])
   for name,q in r.items():
    now=profiles[profile]['retained'][name];assert q['names']==now['names'] and q['markers']==now['markers'],(profile,name)
 # All new complete payload and source bits must be identical across profiles.
 # Retained old profiles are separately frozen; do not infer equality of old
 # log timing or compiler output.
 left,right=(profiles[p]['current'] for p in ['debug','release'])
 for k in ['payloads','source','results','denied','names','summary','counts','markers']:assert left[k]==right[k],k
 official_now=official(a.root/'official.json')
 if a.prior:assert official(a.prior/'official.json')==official_now
 print(json.dumps({'phase':a.phase,'profiles':profiles,'official':official_now,'retained_named_each':22},sort_keys=True,indent=2))
if __name__=='__main__':main()
