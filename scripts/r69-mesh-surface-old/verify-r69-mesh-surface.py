#!/usr/bin/env python3
"""Strict R69 additive mesh-surface occupancy baseline/corrected native receipt."""
import argparse, collections, hashlib, json, re
from pathlib import Path
METHOD='overlap_sphere_mesh_surfaces_filtered'
TARGET='r69_mesh_surface_desired'
FIXTURE='crates/tria-physics/tests/r69_mesh_surface_desired.rs'
MARKER=r'R69_MESH_[^\r\n]+'
H=lambda b:hashlib.sha256(b).hexdigest()

def expected(phase,ref):
    rows=ref['rows']
    assert len(rows)==17 and len(set(r['name'] for r in rows))==17 and (ref['hits'],ref['misses'])==(9,8) and len(ref['pose_rows'])==6
    if phase=='legacy':
        return {'r69_legacy_mesh_ray_and_primitive_scope':[
            f'R69_MESH_LEGACY winding_reversed={b} old_primitive_excluded=true old_sweep_excluded=true parallel_ray_miss=true normal_ray_exact=true geometry_closest_exact=true state_exact=true' for b in ('false','true')]+[
            'R69_MESH_LEGACY_STATE primitive_tangent=true zero_sweep_exact=true contacts=true triggers=true accumulator=true state_exact=true no_old_defect=true']}
    return {
        'r69_mesh_surface_closed_face_edge_corner_and_cutoff':[
            f"R69_MESH_RESULT case={r['name']} hit={str(r['expected']).lower()} two_windings=true bvh_decoys=true callbacks_exact=true state_exact=true" for r in rows]+[
            'R69_MESH_CLOSED rows=17 duplicate_triangles_deduped=true two_insertions=true signed_zero=true'],
        'r69_mesh_surface_current_pose_and_shell_not_solid':[
            f'R69_MESH_POSE quaternion_negative={b} six_analytic_centers=true translated=true cyclic=true state_exact=true' for b in ('false','true')]+[
            'R69_MESH_SHELL hollow_interior=true closed_inner_outer_tangent=true surface_point=true unused_and_degenerate_excluded=true state_exact=true'],
        'r69_mesh_surface_filter_roles_and_invalid_current_state':[
            f'R69_MESH_ROLES reverse={b} matches=3 filtered=2 callback_order=true invalid_queries=5 invalid_meshes=3 primitives_planes_excluded=true sensor_sleeping_kinematic=true immediate_pose=true contacts_triggers_time_exact=true' for b in ('false','true')]
    }

def runtime(directory,profile,phase,ref):
    stem=f'{phase}-{profile}'; assert (directory/f'{stem}.exit').read_bytes()==b'0\n',stem
    data=(directory/f'{stem}.log').read_bytes();raw=data.decode();want=expected(phase,ref)
    names=list(re.finditer(r'(?m)^test (r69_[a-z0-9_]+) \.\.\. ',raw))
    assert collections.Counter(n[1] for n in names)==collections.Counter(want.keys()),stem
    assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',raw)==[('ok',str(len(want)),'0','0','0','0')],stem
    markers=re.findall(MARKER,raw)
    assert collections.Counter(markers)==collections.Counter(m for group in want.values() for m in group),stem
    for i,n in enumerate(names):
        end=names[i+1].start() if i+1<len(names) else len(raw);block=raw[n.start():end]
        assert re.findall(MARKER,block)==want[n[1]],(stem,n[1])
        assert re.search(r'(?m)^ok$',block),(stem,n[1])
    assert len(re.findall(r'(?m)^test .+? \.\.\. ',raw))==len(want),stem
    return {'actual_log_sha256':H(data),'tests':len(want),'markers':len(markers),'marker_sha256_sorted_no_terminal_lf':H('\n'.join(sorted(markers)).encode()),'named_rows':{n:len(rows) for n,rows in sorted(want.items())}}

def missing(directory,profile,fixture):
    stem=f'desired-check-{profile}';assert (directory/f'{stem}.exit').read_bytes()==b'101\n'
    data=(directory/f'{stem}.jsonl').read_bytes();rows=[json.loads(l) for l in data.splitlines()]
    errors=[r for r in rows if r.get('reason')=='compiler-message' and r['message']['level']=='error']
    assert len(errors)==1 and [r['success'] for r in rows if r.get('reason')=='build-finished']==[False]
    error=errors[0];message=error['message'];assert message.get('code',{}).get('code')=='E0599'
    assert all(s in message['message'] for s in ('no method named',METHOD,'PhysicsWorld'))
    assert error['target']['name']==TARGET and 'test' in error['target']['kind'] and error['target']['src_path'].replace('\\','/').endswith(FIXTURE)
    lines=[i for i,l in enumerate(fixture.read_text().splitlines(),1) if f'.{METHOD}(' in l]
    spans=[s for s in message['spans'] if s['is_primary']]
    assert len(spans)==len(lines)==1 and spans[0]['line_start']==lines[0]
    assert spans[0]['file_name'].replace('\\','/')=='tests/r69_mesh_surface_desired.rs' or spans[0]['file_name'].replace('\\','/').endswith(FIXTURE)
    assert any(f'.{METHOD}(' in r['text'] for r in spans[0]['text'])
    stderr=(directory/f'{stem}.stderr').read_bytes();assert b'could not compile' in stderr
    return {'exit':101,'diagnostic':'E0599','method':METHOD,'receiver':'PhysicsWorld','line':lines[0],'fixture_sha256':H(fixture.read_bytes()),'stdout_sha256':H(data),'stderr_sha256':H(stderr)}

def main():
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=('baseline','corrected'),required=True);p.add_argument('--dir',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True);p.add_argument('--reference',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    ref_raw=a.reference.read_bytes();assert H(ref_raw)=='a88d44f030ba01c00c0b0c859c525ade37f89a0e5b07c1fbe81c355f28628a55'
    ref=json.loads(ref_raw);assert ref['classification']=='pure_exact_fraction_fixture_only_no_native_execution'
    profiles={}
    for profile in ('debug','release'):
        r={'legacy':runtime(a.dir,profile,'legacy',ref)}
        r['missing' if a.mode=='baseline' else 'desired']=missing(a.dir,profile,a.fixture) if a.mode=='baseline' else runtime(a.dir,profile,'desired',ref)
        profiles[profile]=r
    for phase in (('legacy',) if a.mode=='baseline' else ('legacy','desired')):
        assert profiles['debug'][phase]['marker_sha256_sorted_no_terminal_lf']==profiles['release'][phase]['marker_sha256_sorted_no_terminal_lf']
    a.out.write_text(json.dumps({'classification':'guarded_missing_additive_mesh_surface_query' if a.mode=='baseline' else 'mesh_surface_sphere_occupancy_controls_pass','mode':a.mode,'profiles':profiles,'reference_sha256':H(a.reference.read_bytes()),'scope':'Current admitted two-sided closed triangle mesh surfaces only; not closed-mesh solid volume, plane or primitive query, contact, TOI, solver, CCD or generalized numerical exactness.'},indent=2,sort_keys=True)+'\n')

if __name__=='__main__':main()
