#!/usr/bin/env python3
"""Strict R66 PLY old-red/new-green log classifier; never accept setup failures."""
import argparse, hashlib, json, re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
SUMMARY=r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$'
TEST=r'(?m)^test (r66_[a-z0-9_]+) \.\.\. '
PANIC=r"(?m)^thread '(r66_[a-z0-9_]+)'(?: \([^\n]*\))? panicked at [^\n]+:\n"
MARK=r'R66_PLY_[^\r\n]+'
P1='r66_prior_vertex_color_plain_points_and_strips'
P2='r66_prior_partial_and_unsupported_color_schema'
P3='r66_prior_uv_chart_smooth_normals'
E='r66_desired_face_color_all_encodings_and_order'
A='r66_desired_color_alias_and_unused_vertex'
Q='r66_desired_quad_color_and_native_ply_flattening'
C='r66_desired_combined_uv_and_normal_color_seams'
M='r66_desired_vertex_override_and_mixed_face_fallback'
D='r66_desired_selected_domain_and_limits'
FP='r66_prior_plain_ply_cpu_glb'
FT='r66_desired_face_ply_cpu_glb_matches_independent_bake'
PANICS={
 E:('R66 explicit face colors must survive all encodings and property orders',12),
 A:('R66 face RGBA aliases must split only different corner colors',2),
 Q:('R66 complete face colors must cover every triangulated polygon corner',None),
 C:('R66 face colors must compose with existing UV charts and normals',2),
 M:('R66 selected face color overrides only its own corners',None),
 D:('R66 selected face colors must enforce declared scalar/index domain and item limits',9),
 FT:('R66 authored face PLY colors must match independently baked CPU reference',None)
}
def geometry(green):
 old,sel=('false','true') if green else ('true','false'); state=f'old={old} selected={sel}'
 x={
 P1:['R66_PLY_PRIOR plain=true vertex_rgba=true point_rgba=true strip_face_color_ignored=true'],
 P2:[f'R66_PLY_PRIOR schema={n} legacy_exact=true' for n in ('partial','float','alias')],
 P3:['R66_PLY_PRIOR uv_chart=true smooth_shared=true old_split=6'],
 E:[f'R66_PLY_ENCODINGS encoding={enc} color_first={rev} alpha={a} {state} geometry_exact=true' for enc in ('ascii','binary_little_endian','binary_big_endian') for rev in ('false','true') for a in ('false','true')],
 A:[f'R66_PLY_ALIAS case={n} {state} same_color_alias=true unused_position=true' for n in ('alpha_seam','same_rgba')],
 Q:[f'R66_PLY_QUAD {state} fan=true no_extra_vertices=true ply_flattened=true'],
 C:[f'R66_PLY_COMBINED authored_normals={a} {state} uv_normal_exact=true no_extra_split=true' for a in ('false','true')],
 M:[f'R66_PLY_MIXED {state} original_geometry=true vertex_fallback_rgba=true'],
 D:[f'R66_PLY_DOMAIN case={n} {state} typed_or_old_plain=true' for n in ('negative','overflow','fraction','nonfinite','alpha','fraction_count','fraction_index','duplicate')]+[f'R66_PLY_DOMAIN case=aggregate_vertices {state} before_allocation=true']}
 return {k:[re.escape(v) for v in rows] for k,rows in x.items()}
def facade(green):
 old,sel=('false','true') if green else ('true','false')
 return {
 FP:[r'R66_PLY_CPU_PRIOR coverage=(\d+) glb_bytes=(\d+) vertices=4 indices=6 colors=false workers_exact=true rgba_depth_exact=true'],
 FT:[r'R66_PLY_CPU_BAKED coverage=(\d+) red=(\d+) blue=(\d+) plain_diff=(\d+)',
     rf'R66_PLY_CPU_TARGET old={old} selected={sel} coverage=(\d+) baked_diff=(\d+) geometry_depth_exact=true']+
     ([r'R66_PLY_CPU_EXACT coverage=(\d+) red=(\d+) blue=(\d+) glb_bytes=(\d+) vertices=6 indices=6 workers_exact=true rgba_depth_exact=true'] if green else [])}
def classify(log,rc,lane):
 fn=geometry if lane=='geometry' else facade;names=set(fn(True));heads=list(re.finditer(TEST,log))
 if len(heads)!=len(names) or {m[1] for m in heads}!=names:return {'classification':'inconclusive','problem':'exact named test inventory'}
 if re.search(r'(?m)^error(?:\[E\d+\])?: (?!test failed,)',log):return {'classification':'inconclusive','problem':'compiler or setup error'}
 end=re.search(r'(?m)^(?:failures:|test result:)',log[heads[-1].end():])
 if not end:return {'classification':'inconclusive','problem':'missing summary'}
 stop=heads[-1].end()+end.start(); blocks={}
 for i,head in enumerate(heads):
  body=log[head.end():heads[i+1].start() if i+1<len(heads) else stop]
  rows=re.findall(MARK,body); statuses=re.findall(r'(?m)^(ok|FAILED)\s*$',body)
  if len(statuses)!=1:return {'classification':'inconclusive','problem':'ambiguous status','test':head[1]}
  blocks[head[1]]=(rows,statuses[0],body)
 if sum(len(v[0]) for v in blocks.values())!=len(re.findall(MARK,log)):return {'classification':'inconclusive','problem':'marker outside exact test blocks'}
 def candidate(green):
  expected=fn(green);fails=set() if green else names&set(PANICS)
  if rc!=(0 if green else 101):return None,'wrong exit'
  if re.findall(SUMMARY,log,re.M)!=[('ok' if green else 'FAILED',str(len(names)-len(fails)),str(len(fails)),'0','0','0')]:return None,'wrong summary'
  if sorted(re.findall(PANIC,log))!=sorted(fails):return None,'wrong panic inventory'
  for n,(rows,status,body) in blocks.items():
   wanted=expected[n]
   if len(rows)!=len(wanted) or any(re.fullmatch(p,v) is None for p,v in zip(wanted,rows)):return None,'wrong markers '+n
   if status!=('FAILED' if n in fails else 'ok'):return None,'wrong status '+n
   if n in fails:
    ps=list(re.finditer(PANIC,body));message,left=PANICS[n]
    if len(ps)!=1 or ps[0][1]!=n:return None,'wrong panic block '+n
    lines=body[ps[0].end():].splitlines()
    if not lines:return None,'missing message '+n
    if left is None:
     if lines[0]!=message:return None,'wrong panic message '+n
    elif lines[0]!=f"assertion `left == right` failed: {message}" or len(lines)<3 or lines[1].strip()!=f'left: {left}' or lines[2].strip()!='right: 0':return None,'wrong exact assertion '+n
  extra={}
  if lane=='facade':
   cov,pbytes=map(int,re.fullmatch(expected[FP][0],blocks[FP][0][0]).groups())
   n,r,b,ordinary=map(int,re.fullmatch(expected[FT][0],blocks[FT][0][0]).groups())
   actual,delta=map(int,re.fullmatch(expected[FT][1],blocks[FT][0][1]).groups())
   if not 1000<cov<=101*81 or pbytes<=0 or r<=100 or b<=100 or cov!=n or cov!=actual or r+b!=cov or ordinary!=cov or delta!=(0 if green else cov):return None,'vacuous or incorrect CPU reference'
   glb=None
   if green:
    n2,r2,b2,glb=map(int,re.fullmatch(expected[FT][2],blocks[FT][0][2]).groups())
    if (n2,r2,b2)!=(cov,r,b) or glb<=0:return None,'wrong GLB reference'
   extra={'coverage':cov,'red':r,'blue':b,'plain_glb_bytes':pbytes,'actual_glb_bytes':glb,'baked_diff':delta}
  rows={n:{'status':s,'markers':r} for n,(r,s,_) in blocks.items()}
  all_rows=[m for r in rows.values() for m in r['markers']]
  return {'classification':'confirmed_no_gap' if green else 'confirmed_guarded_red','tests':len(names),'passed':len(names)-len(fails),'failed':len(fails),'markers':len(all_rows),'marker_sha_no_lf':H('\n'.join(sorted(all_rows)).encode()),'rows':rows,'cpu_reference':extra},None
 old,p1=candidate(False)
 if old:return old
 new,p2=candidate(True)
 if new:return new
 return {'classification':'inconclusive','old_problem':p1,'new_problem':p2}
def main():
 p=argparse.ArgumentParser();p.add_argument('lane',choices=('geometry','facade'));p.add_argument('log',type=Path);p.add_argument('exit',type=int);p.add_argument('--baseline',type=Path);a=p.parse_args()
 raw=a.log.read_bytes();result=classify(raw.decode(),a.exit,a.lane);result.update({'lane':a.lane,'exit':a.exit,'raw_sha256':H(raw),'raw_bytes':len(raw)})
 if a.baseline:
  old=a.baseline.read_bytes();v=json.loads(old);assert v['classification']=='confirmed_guarded_red' and v['lane']==a.lane and v['exit']==101
  assert result['classification']=='confirmed_no_gap'
  assert set(v['rows'])==set(result['rows'])
  for n,r in v['rows'].items():
   if r['status']=='ok':assert result['rows'][n]==r
  if a.lane=='facade':
   x,y=v['cpu_reference'],result['cpu_reference']
   assert all(x[k]==y[k] for k in ('coverage','red','blue','plain_glb_bytes'))
  result.update({'baseline_prior_rows_exact':True,'baseline_receipt_sha256':H(old)})
 print(json.dumps(result,sort_keys=True,indent=2))
 if result['classification']=='inconclusive':raise SystemExit(1)
if __name__=='__main__':main()
