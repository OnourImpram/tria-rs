#!/usr/bin/env python3
"""Strict separate R69 scaled-pose native actual baseline/corrected classifier."""
import argparse,hashlib,json,re
from pathlib import Path
METHOD='overlap_sphere_mesh_surfaces_filtered'
TARGET='r69_mesh_surface_scaled_pose'
FIXTURE='crates/tria-physics/tests/r69_mesh_surface_scaled_pose.rs'
H=lambda b:hashlib.sha256(b).hexdigest()
ROWS=[f'R69_MESH_SCALE exponent={e} quaternion_negative={n} rows=6 unit_exact=true analytic_exact=true ray_exact=true callbacks_exact=true state_exact=true' for e in (-16,1,16) for n in ('false','true')]+['R69_MESH_SCALE_SUMMARY variants=6 rows=36 canonical_rows=6 bounded_scales=true']
NAMED='r69_mesh_surface_scaled_pose_equivalence'

def missing(directory,profile,fixture):
    stem=f'scaled-check-{profile}';assert (directory/f'{stem}.exit').read_bytes()==b'101\n'
    raw=(directory/f'{stem}.jsonl').read_bytes();rows=[json.loads(l) for l in raw.splitlines()]
    errors=[r for r in rows if r.get('reason')=='compiler-message' and r['message']['level']=='error']
    assert len(errors)==1 and [r['success'] for r in rows if r.get('reason')=='build-finished']==[False]
    error=errors[0];message=error['message'];assert message.get('code',{}).get('code')=='E0599'
    assert all(k in message['message'] for k in ('no method named',METHOD,'PhysicsWorld'))
    assert error['target']['name']==TARGET and 'test' in error['target']['kind'] and error['target']['src_path'].replace('\\','/').endswith(FIXTURE)
    lines=[i for i,l in enumerate(fixture.read_text().splitlines(),1) if f'.{METHOD}(' in l]
    spans=[s for s in message['spans'] if s['is_primary']]
    assert len(spans)==len(lines)==1 and spans[0]['line_start']==lines[0]
    assert spans[0]['file_name'].replace('\\','/')=='tests/r69_mesh_surface_scaled_pose.rs' or spans[0]['file_name'].replace('\\','/').endswith(FIXTURE)
    assert any(f'.{METHOD}(' in t['text'] for t in spans[0]['text'])
    stderr=(directory/f'{stem}.stderr').read_bytes();assert b'could not compile' in stderr
    return {'exit':101,'diagnostic':'E0599','method':METHOD,'receiver':'PhysicsWorld','line':lines[0],'fixture_sha256':H(fixture.read_bytes()),'stdout_sha256':H(raw),'stderr_sha256':H(stderr)}

def actual(directory,profile):
    stem=f'scaled-{profile}';assert (directory/f'{stem}.exit').read_bytes()==b'0\n'
    raw=(directory/f'{stem}.log').read_bytes();s=raw.decode()
    names=list(re.finditer(r'(?m)^test (r69_[a-z0-9_]+) \.\.\. ',s))
    assert len(names)==1 and names[0][1]==NAMED and len(re.findall(r'(?m)^test .+? \.\.\. ',s))==1
    assert re.findall(r'R69_MESH_SCALE[^\r\n]*',s)==ROWS
    assert re.findall(r'R69_MESH_SCALE[^\r\n]*',s[names[0].start():])==ROWS
    assert re.search(r'(?m)^ok$',s[names[0].start():])
    assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)==[('ok','1','0','0','0','0')]
    return {'exit':0,'tests':1,'markers':len(ROWS),'marker_sha256_sorted_no_terminal_lf':H('\n'.join(sorted(ROWS)).encode()),'named_rows':{NAMED:len(ROWS)},'actual_log_sha256':H(raw)}

def main():
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=('baseline','corrected'),required=True);p.add_argument('--dir',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True);p.add_argument('--reference',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    assert H(a.reference.read_bytes())=='a88d44f030ba01c00c0b0c859c525ade37f89a0e5b07c1fbe81c355f28628a55'
    ref=json.loads(a.reference.read_bytes());assert len(ref['pose_rows'])==6
    profiles={p:missing(a.dir,p,a.fixture) if a.mode=='baseline' else actual(a.dir,p) for p in ('debug','release')}
    if a.mode=='corrected':assert profiles['debug']['marker_sha256_sorted_no_terminal_lf']==profiles['release']['marker_sha256_sorted_no_terminal_lf']
    a.out.write_text(json.dumps({'mode':a.mode,'classification':'guarded_missing_additive_scaled_mesh_surface_query' if a.mode=='baseline' else 'scaled_mesh_surface_pose_equivalence_pass','profiles':profiles,'fixture_sha256':H(a.fixture.read_bytes()),'reference_sha256':H(a.reference.read_bytes()),'scope':'Finite ordinary signed scaled cyclic quaternions, exact normalized current pose, not exhaustive rotation or closed-volume simulation.'},indent=2,sort_keys=True)+'\n')

if __name__=='__main__':main()
