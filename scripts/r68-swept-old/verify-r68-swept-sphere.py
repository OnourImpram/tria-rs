#!/usr/bin/env python3
"""Strict R68 actual old additive or corrected native runtime classification."""
import argparse,collections,hashlib,json,re
from pathlib import Path
METHOD='overlap_swept_sphere_primitives_filtered'
FIXTURE='crates/tria-physics/tests/r68_swept_sphere_desired.rs'
TARGET='r68_swept_sphere_desired'
MARKER=r'R68_SWEEP_[^\r\n]+'
H=lambda b:hashlib.sha256(b).hexdigest()

def expected(phase,ref):
    rows=ref['rows'];assert ref['row_count']==24 and len(rows)==24 and ref['hits']==15 and ref['misses']==9
    def case(r,kind):return f"R68_SWEEP_{kind} case={r['name']} shape={r['shape']} overlap={str(r['expected']).lower()} witness={r['witness']} analytic=exact"
    if phase=='legacy':
        return {'r68_legacy_sweep_reference_and_endpoint_limits': [case(r,'REFERENCE') for r in rows]+[
            f'R68_SWEEP_LEGACY_GAP case={name} endpoint_misses=2 center_ray_miss=true static_positive=true ray_positive=true state_exact=true' for name in ('box-edge-crossing','box-interior-minimizer','sphere-rational-tangent')]+[
            'R68_SWEEP_LEGACY_SUMMARY references=24 old_endpoint_and_ray_limits=3 no_old_defect=true'],
            'r68_legacy_snapshot_and_static_ray_controls':['R68_SWEEP_LEGACY_STATE contacts=true triggers=true accumulator=true unchanged=true ordered_ray_exact=true static_sensor=true static_tangent=true empty=true']}
    return {'r68_swept_sphere_closed_geometry_reversal_and_split':[case(r,'RESULT') for r in rows]+['R68_SWEEP_CLOSED_SUMMARY rows=24 insertion_orders=2 reversal=true split_union=true callbacks_exact=true state_exact=true signed_zero_radius=true'],
            'r68_swept_sphere_roles_order_filter_current_poses':[f'R68_SWEEP_ROLES reverse={b} all=5 filtered=2 callbacks=5 sensors=true sleeping=true kinematic=true planes_meshes_excluded=true immediate_edit=true state_exact=true' for b in ('false','true')],
            'r68_swept_sphere_invalid_and_stepped_state':['R68_SWEEP_INVALID invalid_queries=7 callback_calls=0 invalid_primitives=6 empty=true contacts=true triggers=true accumulator=true state_exact=true'],
            'r68_swept_sphere_zero_segment_retains_exact_static_wide':['R68_SWEEP_ZERO wide_rows=40 ordinary_rows=2 exact_static=true callback_order=true signed_zero=true state_exact=true']}

def runtime(directory,profile,phase,ref):
    stem=f'{phase}-{profile}'; assert (directory/f'{stem}.exit').read_bytes()==b'0\n',stem
    data=(directory/f'{stem}.log').read_bytes();raw=data.decode();want=expected(phase,ref)
    names=list(re.finditer(r'(?m)^test (r68_[a-z0-9_]+) \.\.\. ',raw))
    assert collections.Counter(n[1] for n in names)==collections.Counter(want.keys()),stem
    assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',raw)==[('ok',str(len(want)),'0','0','0','0')],stem
    markers=re.findall(MARKER,raw)
    assert collections.Counter(markers)==collections.Counter(m for group in want.values() for m in group),stem
    for i,n in enumerate(names):
        end=names[i+1].start() if i+1<len(names) else len(raw);block=raw[n.start():end]
        assert re.findall(MARKER,block)==want[n[1]],(stem,n[1])
        assert re.search(r'(?m)^ok$',block), (stem,n[1],'actual libtest terminal ok after marker output')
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
    assert spans[0]['file_name'].replace('\\','/')=='tests/r68_swept_sphere_desired.rs' or spans[0]['file_name'].replace('\\','/').endswith(FIXTURE)
    assert any(f'.{METHOD}(' in r['text'] for r in spans[0]['text'])
    stderr=(directory/f'{stem}.stderr').read_bytes();assert b'could not compile' in stderr
    return {'exit':101,'diagnostic':'E0599','method':METHOD,'receiver':'PhysicsWorld','line':lines[0],'fixture_sha256':H(fixture.read_bytes()),'stdout_sha256':H(data),'stderr_sha256':H(stderr)}

def main():
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=('baseline','corrected'),required=True);p.add_argument('--dir',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True);p.add_argument('--reference',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    ref=json.loads(a.reference.read_bytes());assert ref['classification']=='pure_exact_fraction_fixture_only_no_native_execution'
    profiles={}
    for profile in ('debug','release'):
        r={'legacy':runtime(a.dir,profile,'legacy',ref)}
        r['missing' if a.mode=='baseline' else 'desired']=missing(a.dir,profile,a.fixture) if a.mode=='baseline' else runtime(a.dir,profile,'desired',ref)
        profiles[profile]=r
    for phase in (('legacy',) if a.mode=='baseline' else ('legacy','desired')):
        assert profiles['debug'][phase]['marker_sha256_sorted_no_terminal_lf']==profiles['release'][phase]['marker_sha256_sorted_no_terminal_lf']
    a.out.write_text(json.dumps({'classification':'guarded_missing_additive_swept_sphere_query' if a.mode=='baseline' else 'swept_sphere_primitive_occupancy_controls_pass','mode':a.mode,'profiles':profiles,'reference_sha256':H(a.reference.read_bytes()),'scope':'Read-only closed finite segment sphere volume vs supported current primitive poses; not TOI, solver, CCD, plane/mesh or generalized exact geometry.'},indent=2,sort_keys=True)+'\n')
if __name__=='__main__':main()
