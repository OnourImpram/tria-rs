#!/usr/bin/env python3
"""R86 exact old runtime-red/healthy/raw verifier. No native rerun in replay."""
import collections,hashlib,json,math,pathlib,re,shlex,struct,sys
if not __debug__:raise RuntimeError("strict assertions mandatory")
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{"bytes":len(b),"sha256":H(b)}
WORD=r'[0-9a-f]{8}';TRIPLE=WORD+r','+WORD+r','+WORD
MARK=re.compile(r'R86_CLOSEST case=([a-z0-9_]+) route=(direct|borrowed|owned|world_identity|world_transform) query=('+TRIPLE+r') cutoff=('+WORD+r') observed=(none|tri:\d+;point:'+TRIPLE+r';distance:'+WORD+r';bary:'+TRIPLE+r')$')
SOURCE=re.compile(r'R86_SOURCE case=([a-z0-9_]+) triangles=(\d+) nodes=(\d+) source_exact=true$')
WORLD=re.compile(r'R86_WORLD_SOURCE case=([a-z0-9_]+) source_exact=true$')
SUMMARY=re.compile(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;[^\n]*$')
TEST_NAMES=[
 'r63_surface_face_edge_vertex_winding_and_cutoff','r63_surface_branched_ties_precise_nearer_and_unused',
 'r63_surface_degenerate_segments_and_points','r63_surface_domain_translation_scale_and_wide',
 'r63_legacy_analytic_reference_and_existing_ray','r63_legacy_branched_ray_and_unused_vertex',
 'r63_surface_rational_zero_face_and_strict_adjacent_misses','r63_surface_rational_zero_segment_and_strict_adjacent_misses',
 'r71_world_metric_nonuniform_winner_tie_and_closed_cutoff','r71_world_affine_rotation_reflection_translation_shear',
 'r71_world_collapsed_and_rational_closed_surface','r71_world_invalid_domains_and_complete_referenced_preflight',
 'r71_legacy_nonuniform_inverse_query_uses_local_metric','r71_legacy_manual_world_affine_geometry_controls',
]
TARGETS=['r63_closest_surface','r63_closest_surface_legacy','r63_closest_surface_rational','r71_world_surface_desired','r71_world_surface_legacy']
def word(x):return struct.pack('>f',float(x)+0.0).hex()
def words(p):return ','.join(map(word,p))
def retained_markers():
 cases=[
 ('face-positive',[1,1,0],[.5,.25,.25],9),('face-negative',[1,1,0],[.5,.25,.25],4),
 ('edge-ab',[2,0,0],[.5,.5,0],1),('edge-ac',[0,2,0],[.5,0,.5],1),
 ('edge-bc',[2,2,0],[0,.5,.5],2),('vertex-a',[0,0,0],[1,0,0],25),
 ('vertex-b',[4,0,0],[0,1,0],5),('vertex-c',[0,4,0],[0,0,1],5),
 ('zero-face',[1,1,0],[.5,.25,.25],0),('zero-edge',[.5,0,0],[.875,.125,0],0),
 ('slant-face',[1,.75,1],[.5,.25,.25],25),('slant-edge',[2,0,0],[.5,.5,0],25),
 ('slant-vertex',[0,3,4],[0,0,1],25),
 ]
 want=[]
 for name,p,w,d2 in cases:
  want.extend([f'R63_SURFACE_REFERENCE case={name} point={words(p)} bary={words(w)} distance={word(math.sqrt(d2))} triangle=0',
               f'R63_SURFACE_RESULT case={name} point={words(p)} bary={words(w)} distance={word(math.sqrt(d2))} triangle=0',
               f'R63_SURFACE_PERMUTE case={name} permutations=6 direct_bvh=true position_bary_exact=true'])
 want.extend([
 'R63_SURFACE_CUTOFF inclusive=true below_ulp=true zero_exact=true positive_dyadic_miss=true aabb_empty_corner_miss=true',
 'R63_SURFACE_TIE lower_positive=false original_lower_id=true nearer_not_tie=true cutoff=true unused_exact=true source_exact=true',
 'R63_SURFACE_TIE lower_positive=true original_lower_id=true nearer_not_tie=true cutoff=true unused_exact=true source_exact=true',
 'R63_SURFACE_DEGENERATE segment=true repeated=true reversed_position=true zero=true',
 'R63_SURFACE_DOMAIN invalid_point=true invalid_limit=true empty=true raw_topologies=true finite_max=true',
 *[f'R63_SURFACE_TRANSFORM name={n} exact=true' for n in ('translation-pos','translation-neg','scale-small','wide-finite')],
 'R63_SURFACE_LEGACY ray_exact=true aabb_empty_corner_ray_miss=true analytic_certificates=13',
 'R63_SURFACE_LEGACY_BVH branches=true ray_direction_distinct=true unused_not_queried=true source_exact=true',
 'R63_SURFACE_RATIONAL face_zero=exact reverse=exact positive_inclusive=true below_ulp_miss=true outside_miss=true ambiguous_outside_miss=true',
 'R63_SURFACE_RATIONAL segment_zero=exact reverse=exact positive_radius=true one_ulp_off_miss=true outside_miss=true ambiguous_outside_miss=true',
 'R71_WORLD_METRIC triangle=1 distance=2 local_winner=0 inclusive=true below_ulp_miss=true identity_exact=true tie_forward=0 tie_reordered=0 source_exact=true',
 'R71_WORLD_AFFINE rotation_reflection_translation=exact triangle=1 distance=2 shear_face=exact shear_distance=3 strict_ulp=true source_exact=true',
 'R71_WORLD_CLOSED segment=exact first_boundary=BC point=exact rational_face=exact reverse=exact signed_zero=true positive_inclusive=true one_ulp_miss=true source_exact=true',
 'R71_WORLD_INVALID query=5 matrices=2 topology=3 referenced_overflow_atomic=true unused_overflow_ignored=true source_exact=true',
 'R71_WORLD_LEGACY metric local_triangle=0 local_distance=1 mapped_world_distance=4 baked_triangle=1 baked_distance=2 strict_ulp=true source_exact=true',
 'R71_WORLD_LEGACY affine reflected_world=exact shear_face=exact tie_original_order=true strict_ulp=true'])
 assert len(want)==58
 return sorted(want)
def strict(b):
 def pairs(items):
  out={}
  for k,v in items:assert k not in out;out[k]=v
  return out
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def command_expected(profile,name):
 args=['cargo','test','--locked','--offline','-p','tria-geometry','--all-features']
 if profile=='release':args+=['--release']
 if name=='retained':
  for target in TARGETS:args+=['--test',target]
  return args+['--','--nocapture','--test-threads=1']
 return args+['--test','r86_closest_surface_exact_zero','--',name,'--exact','--nocapture','--test-threads=1']
def parse_observation(text):
 rows={};sources={}
 for line in text.splitlines():
  if 'R86_CLOSEST ' in line:
   m=MARK.search(line);assert m,line
   case,route,query,cutoff,observed=m.groups()
   key=f'{case} {route} {cutoff}';assert key not in rows
   rows[key]={'query':query,'observed':observed}
  elif 'R86_SOURCE ' in line:
   m=SOURCE.search(line);assert m,line
   case,t,n=m.groups();assert case not in sources
   sources[case]={'group':'mesh','triangles':int(t),'nodes':int(n),'source_exact':True}
  elif 'R86_WORLD_SOURCE ' in line:
   m=WORLD.search(line);assert m,line
   case=m[1];assert case not in sources
   sources[case]={'group':'world','source_exact':True}
 return rows,sources
def check_old(e,oracle):
 tests=sorted(oracle['test_rows']);assert len(tests)==9 and len(oracle['rows'])==274 and len(oracle['cases'])==len(oracle['source_markers'])==41
 source=strict((e/'source.log').read_bytes())
 assert source['source_all_paths_exact'] and source['native_prior_entries']==89 and source['native_current_entries']==90 and source['fixture_sha256']=='ba21537634bba12c320730bfd250ed60351f394e9add6d7d91322356388ea5e4' and source['oracle_sha256']=='8dee8f431862886de5912c1fac6585082fc385338ea36e4e6a89c61c6f2824fe'
 assert source['base']=='3f928c115d7b200ce60cceada805025ab216a18b' and source['base_tree']=='e3b972e1166dc280f12ffde8afb1cb370a3fd9de'
 assert set(source)=={'base','base_tree','canonical','canonical_tree','actual_helper','actual_helper_tree','native_prior_entries','native_prior_sha256','native_current_entries','native_current_sha256','source_pin_manifest','fixture_sha256','oracle_sha256','source_all_paths_exact','helper_only_delta'}
 cmds={}
 for line in (e/'commands.log').read_text().splitlines():
  key,cmd=line.split('\t',1);assert key not in cmds
  cmds[key]=shlex.split(cmd)
 assert list(cmds)==['source','versions','fetch','official']+[f'{p}-{t}' for p in ('debug','release') for t in tests+['retained']]+['guard']
 assert cmds['source'][:2]==['python3','-B'] and cmds['source'][2].endswith('/verify-source.py')
 assert cmds['fetch']==['cargo','fetch','--locked']
 assert cmds['official'][0]=='node' and cmds['official'][1].endswith('/official.mjs')
 assert cmds['guard'][:2]==['python3','-B'] and cmds['guard'][2].endswith('/verify-old.py')
 versions=(e/'versions.log').read_text();assert all(s in versions for s in ('rustc 1.101.0 (4fe83d837 2026-12-22)','cargo 1.101.0 (6b5fa4792 2026-12-16)','rustfmt 1.','clippy 0.1.101','v24.22.3'))
 for key in ('source','versions','fetch','official-archive','official'):assert (e/(key+'.exit')).read_bytes()==b'0\n'
 assert (e/'official-archive.log').read_text().strip().endswith('three-0.188.0.tgz: OK')
 official=strict((e/'official.log').read_bytes())
 assert official=={'revision':'188','scope':'ordinary finite nondegenerate triangle projection references; no extreme exact certificate or API parity claim','outputs':[
 {'name':'face','point':[1,1,0],'barycentric':[.5,.25,.25],'distanceSquared':0},
 {'name':'edge','point':[1,0,0],'barycentric':[.75,.25,0],'distanceSquared':0},
 {'name':'vertex','point':[0,0,0],'barycentric':[1,0,0],'distanceSquared':0},
 {'name':'positive','point':[1,1,0],'barycentric':[.5,.25,.25],'distanceSquared':.0625},
 {'name':'outside-nearest','point':[2,2,0],'barycentric':[0,.5,.5],'distanceSquared':2},
 {'name':'face-reverse','point':[1,1,0],'barycentric':[.5,.25,.25],'distanceSquared':0}]}
 profiles={}
 for profile in ('debug','release'):
  allrows={};allsource={};commands={}
  for test in tests:
   key=f'{profile}-{test}';assert cmds[key]==command_expected(profile,test)
   want_exit=101 if test.startswith('r86_desired_') else 0
   assert (e/(key+'.exit')).read_bytes()==f'{want_exit}\n'.encode()
   raw=(e/(key+'.log')).read_bytes();text=raw.decode()
   assert not re.search(r'error\[E\d+\]|could not compile',text)
   assert re.findall(r'(?m)^running (\d+) tests?\s*$',text)==['1']
   assert re.findall(r'(?m)^test ([A-Za-z0-9_]+) \.\.\. ',text)==[test]
   sums=SUMMARY.findall(text)
   assert sums==[('FAILED','0','1','0','0','8')] if want_exit else sums==[('ok','1','0','0','0','8')]
   if want_exit:
    assert text.count('R86_EXACT_MEMBERSHIP case=')==1 and re.search(r"thread '"+test+r"' .*panicked at ",text)
    assert re.search(r'left: None\s+right: Some\(Wire',text) and 'error: test failed' in text
   else:assert 'R86_EXACT_MEMBERSHIP case=' not in text and 'panicked at ' not in text
   rows,sources=parse_observation(text)
   keys={k for k in oracle['rows'] if oracle['cases'][k.split(' ',1)[0]]['test']==test}
   cs={c for c,x in oracle['cases'].items() if x['test']==test}
   assert set(rows)==keys and len(rows)==oracle['test_rows'][test] and set(sources)==cs
   for k,row in rows.items():
    want=oracle['rows'][k];assert row=={'query':want['query'],'observed':want['old_predicted']},(key,k,row,want)
   for c,row in sources.items():
    want=oracle['source_markers'][c]
    if want['group']=='world':want={k:want[k] for k in ('group','source_exact')}
    assert row==want,(key,c,row,want)
   assert not set(allrows)&set(rows) and not set(allsource)&set(sources)
   allrows.update(rows);allsource.update(sources)
   commands[test]={'exit':want_exit,'rows':len(rows),**R(raw)}
  key=f'{profile}-retained';assert cmds[key]==command_expected(profile,'retained') and (e/(key+'.exit')).read_bytes()==b'0\n'
  raw=(e/(key+'.log')).read_bytes();text=raw.decode()
  assert sorted(re.findall(r'(?m)^test ([A-Za-z0-9_]+) \.\.\. ',text))==sorted(TEST_NAMES)
  sums=SUMMARY.findall(text);assert len(sums)==5 and sorted(int(s[1]) for s in sums)==[2,2,2,4,4] and all(s[0]=='ok' and all(x=='0' for x in s[2:]) for s in sums)
  retained=sorted(re.findall(r'(R63_SURFACE_[^\r\n]+|R71_WORLD_[^\r\n]+)',text))
  assert retained==retained_markers(),(profile,retained)
  assert len(allrows)==274 and len(allsource)==41
  profiles[profile]={'actual_runtime_reds':6,'actual_healthy_tests':3,'actual_retained_tests':14,'exact_rows':allrows,'source_markers':allsource,'raw_named_commands':commands,'retained_markers':retained,'retained_log':R(raw)}
 assert profiles['debug']['exact_rows']==profiles['release']['exact_rows'] and profiles['debug']['source_markers']==profiles['release']['source_markers'] and profiles['debug']['retained_markers']==profiles['release']['retained_markers']
 return {'classification':'R86_actual_old_exact_zero_recovery_runtime_gap','source':source,'oracle':{'bytes':99926,'sha256':'8dee8f431862886de5912c1fac6585082fc385338ea36e4e6a89c61c6f2824fe'},'official':official,'profiles':profiles,'scope':'Existing public fail-closed unresolved-zero policy omits the six specifically certified cases. All 106 intended new hit rows were old misses, all 168 healthy rows and 58 retained marker rows exact per profile; no arbitrary precision, positive cutoff, world exact-real transform or general comparison claim.'}
def main():
 e=pathlib.Path(sys.argv[1]);oracle_b=pathlib.Path(sys.argv[2]).read_bytes();out=pathlib.Path(sys.argv[3])
 assert R(oracle_b)=={'bytes':99926,'sha256':'8dee8f431862886de5912c1fac6585082fc385338ea36e4e6a89c61c6f2824fe'}
 result=check_old(e,strict(oracle_b));assert not out.exists()
 out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
