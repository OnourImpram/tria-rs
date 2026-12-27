#!/usr/bin/env python3
"""Fail-closed evidence grammar for healthy controls, absent API, corrected actual."""
import argparse,hashlib,json,pathlib,re
H=lambda b:hashlib.sha256(b).hexdigest()
MODEL_SHA='b0ddf8216e0e0dbd1ae3b59fbcc3dbbf79305ccb3669ff3bf52b297882fe2a0b'
MARKER_SHA={'legacy':'94b2f266c0fb5ab6de9a41bc28374bdf6c13a5bdc4bfebf6693f08ddc553822a','desired':'75eacb0537f33989e1f8fbab46188a0cb8a4016e5ee44e9662b91b9877491474'}
TARGET={'legacy':'r76_all_triangle_ray_legacy','desired':'r76_all_triangle_ray_desired'}
TEST={'legacy':'r76_legacy_nearest_and_individual_triangle_contacts','desired':'r76_desired_ordered_all_triangle_contacts'}
R75='aa1f68b63a755d7f6063f81a45818dc6b0467b6b04e2cfac6f1e3cae2fc098a7'
R75_NAMES={'r75_bruteforce_selects_true_nearer_triangle_before_narrowing','r75_healthy_closed_triangle_contacts','r75_healthy_misses_and_generic_bounds_callback','r75_healthy_true_ties_and_resolvable_depth','r75_near_first_preserves_selected_attributes_and_true_point','r75_split_bvh_selects_true_nearer_triangle_before_narrowing','r75_widened_direct_point_on_near_layer'}
def runtime(raw,kind,model):
 s=raw.decode()
 assert len(re.findall(r'(?m)^\s*Running tests/'+TARGET[kind]+r'\.rs \(',s))==1
 assert re.findall(r'(?m)^running (\d+) test[s]?\s*$',s)==['1']
 assert re.findall(r'(?m)^test ([a-z0-9_]+) \.\.\. ',s)==[TEST[kind]]
 assert re.findall(r'(?m)^(ok|FAILED)$',s)==['ok']
 assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)==[('ok','1','0','0','0','0')]
 assert not re.search(r'(?m)^error(?:\[E\d+\])?:|panicked at|^failures:',s)
 markers=re.findall(r'R76_ALL_RAY(?:_HIT|_TERMINAL)? [^\r\n]+',s)
 assert markers==model['markers'][kind] and len(markers)==len(set(markers))==30
 assert H('\n'.join(markers).encode())==MARKER_SHA[kind]
 return {'exit':0,'tests':1,'passed':1,'markers':30,'marker_sha256':MARKER_SHA[kind],'marker_rows':markers,'raw_sha256':H(raw),'raw_bytes':len(raw)}
def compile_missing(raw):
 s=raw.decode()
 assert not re.search(r'(?m)^\s*Running tests/|^running \d+ tests?|^test result:|R76_ALL_RAY|panicked at',s)
 errors=list(re.finditer(r'(?m)^error\[(E\d+)\]: ([^\n]+)$',s))
 assert len(errors)==2 and all(e[1]=='E0599' and 'no method named `intersect_all`' in e[2] for e in errors)
 types=[]
 for k,e in enumerate(errors):
  block=s[e.end():errors[k+1].start() if k+1<len(errors) else len(s)]
  typ='MeshBvh' if 'MeshBvh' in e[2] else 'MeshData' if 'MeshData' in e[2] else None
  assert typ is not None and typ not in types
  assert re.search(r'(?m)^\s*--> crates/tria-geometry/tests/r76_all_triangle_ray_desired\.rs:\d+:\d+\s*$',block)
  assert re.search(r'(?m)^\s*\d+\s*\|.*\.intersect_all\(ray\)',block)
  types.append(typ)
 assert set(types)=={'MeshData','MeshBvh'}
 assert re.findall(r'(?m)^error:.*$',s)==['error: could not compile `tria-geometry` (test "r76_all_triangle_ray_desired") due to 2 previous errors']
 return {'exit':101,'classification':'missing additive APIs only; no runtime desired result','diagnostics':[{ 'code':'E0599','type':x,'method':'intersect_all'} for x in sorted(types)],'raw_sha256':H(raw),'raw_bytes':len(raw)}
def retained_r75(raw):
 s=raw.decode()
 assert len(re.findall(r'(?m)^\s*Running tests/r75_wide_ray_nearest\.rs \(',s))==1
 assert re.findall(r'(?m)^running (\d+) tests?\s*$',s)==['7']
 assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)==[('ok','7','0','0','0','0')]
 names=re.findall(r'(?m)^test (r75_[a-z0-9_]+) \.\.\. ',s);assert len(names)==len(set(names))==7 and set(names)==R75_NAMES
 assert len(re.findall(r'(?m)^(ok|FAILED)$',s))==7 and not re.search(r'(?m)^FAILED$|^error(?:\[E\d+\])?:|panicked at|^failures:',s)
 rows=sorted(re.findall(r'R75 (?:direct|mesh|controls) [^\r\n]+',s))
 assert len(rows)==len(set(rows))==26 and H('\n'.join(rows).encode())==R75
 return {'exit':0,'passed':7,'marker_sha256':R75,'markers':26,'names':sorted(names),'raw_sha256':H(raw),'raw_bytes':len(raw)}
def official(raw,model):
 q=json.loads(raw);assert q['revision']=='188'
 cases=[c for c in model['cases'] if c['topology']=='triangles'];assert len(q['cases'])==len(cases)==9
 assert sum(len(c['hits']) for c in cases)==18
 for a,c in zip(q['cases'],cases):
  assert a['name']==c['name']
  assert a['hits']==[dict(triangle=h['triangle'],distance=h['distance'],point=h['position'],bary=h['bary'],uv=h['uv']) for h in c['hits']]
 return {'cases':9,'hits':18,'exact_geometry_fields':True,'official_sha256':H(raw),'official_raw_bytes':len(raw)}
def verify(root,phase):
 analytic=(root/'analytic.json').read_bytes();assert H(analytic)==MODEL_SHA
 model=json.loads(analytic);assert model['marker_sha256']==MARKER_SHA
 assert (root/'official.exit').read_bytes()==b'0\n' and re.findall(r'(?m)^R76_R188_REFERENCE revision=188 cases=9 hits=18 exact=1$',(root/'official.log').read_text())==['R76_R188_REFERENCE revision=188 cases=9 hits=18 exact=1']
 result={'phase':phase,'analytic_sha256':MODEL_SHA,'official':official((root/'official.json').read_bytes(),model),'profiles':{}}
 for p in ('debug','release'):
  def input(n,rc):
   q=p+'-'+n;assert (root/(q+'.exit')).read_bytes()==(str(rc)+'\n').encode()
   return (root/(q+'.log')).read_bytes()
  result['profiles'][p]={'legacy':runtime(input('legacy',0),'legacy',model),'desired':compile_missing(input('desired',101)) if phase=='old' else runtime(input('desired',0),'desired',model),'retained_r75':retained_r75(input('retained-r75',0))}
 result['classification']='R76_actual_healthy_old_plus_missing_additive_API' if phase=='old' else 'R76_actual_corrected_ordered_all_triangle_contacts'
 return result
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('old','corrected'),required=True);p.add_argument('--dir',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.write_text(json.dumps(verify(a.dir,a.phase),sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
