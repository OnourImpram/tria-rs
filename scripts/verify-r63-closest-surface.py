#!/usr/bin/env python3
"""R63 actual legacy reference / missing API or corrected nearest surface guard."""
import argparse,collections,hashlib,json,math,re,struct
from pathlib import Path
CASES=[
 ('face-positive',(1,1,0),(.5,.25,.25),9),('face-negative',(1,1,0),(.5,.25,.25),4),
 ('edge-ab',(2,0,0),(.5,.5,0),1),('edge-ac',(0,2,0),(.5,0,.5),1),('edge-bc',(2,2,0),(0,.5,.5),2),
 ('vertex-a',(0,0,0),(1,0,0),25),('vertex-b',(4,0,0),(0,1,0),5),('vertex-c',(0,4,0),(0,0,1),5),
 ('zero-face',(1,1,0),(.5,.25,.25),0),('zero-edge',(.5,0,0),(.875,.125,0),0),
 ('slant-face',(1,.75,1),(.5,.25,.25),25),('slant-edge',(2,0,0),(.5,.5,0),25),
 ('slant-vertex',(0,3,4),(0,0,1),25),
]
NAMES={
 'legacy':{'r63_legacy_analytic_reference_and_existing_ray','r63_legacy_branched_ray_and_unused_vertex'},
 'desired':{'r63_surface_face_edge_vertex_winding_and_cutoff','r63_surface_branched_ties_precise_nearer_and_unused','r63_surface_degenerate_segments_and_points','r63_surface_domain_translation_scale_and_wide'},
}
def H(b):return hashlib.sha256(b).hexdigest()
def w(x):return struct.pack('>f',x+0.).hex()
def expected_reference():
    return [{'case':n,'point':','.join(map(w,p)),'bary':','.join(map(w,b)),'distance':w(math.sqrt(d)),'triangle':0} for n,p,b,d in CASES]
def expected_markers(phase):
    kind='REFERENCE' if phase=='legacy' else 'RESULT'
    rows=[f'R63_SURFACE_{kind} case={r["case"]} point={r["point"]} bary={r["bary"]} distance={r["distance"]} triangle=0' for r in expected_reference()]
    if phase=='legacy':
        rows+=['R63_SURFACE_LEGACY ray_exact=true aabb_empty_corner_ray_miss=true analytic_certificates=13',
               'R63_SURFACE_LEGACY_BVH branches=true ray_direction_distinct=true unused_not_queried=true source_exact=true']
    else:
        rows += [f'R63_SURFACE_PERMUTE case={n} permutations=6 direct_bvh=true position_bary_exact=true' for n,*_ in CASES]
        rows += ['R63_SURFACE_CUTOFF inclusive=true below_ulp=true zero_exact=true positive_dyadic_miss=true aabb_empty_corner_miss=true']
        rows += [f'R63_SURFACE_TIE lower_positive={v} original_lower_id=true nearer_not_tie=true cutoff=true unused_exact=true source_exact=true' for v in ('false','true')]
        rows += ['R63_SURFACE_DEGENERATE segment=true repeated=true reversed_position=true zero=true',
                 'R63_SURFACE_DOMAIN invalid_point=true invalid_limit=true empty=true raw_topologies=true finite_max=true']
        rows += [f'R63_SURFACE_TRANSFORM name={n} exact=true' for n in ('translation-pos','translation-neg','scale-small','wide-finite')]
    return rows
def runtime(directory,phase,profile):
    stem=f'{phase}-{profile}';raw=(directory/f'{stem}.log').read_bytes();s=raw.decode()
    assert (directory/f'{stem}.exit').read_text().strip()=='0'
    names=re.findall(r'^test (r63_[a-z0-9_]+) \.\.\.',s,re.M)
    assert collections.Counter(names)==collections.Counter(NAMES[phase]),(stem,names)
    summary=re.findall(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s,re.M)
    assert summary==[('ok',str(len(NAMES[phase])),'0','0','0','0')],(stem,summary)
    rows=re.findall(r'R63_SURFACE_[^\r\n]+',s)
    expected=expected_markers(phase)
    assert collections.Counter(rows)==collections.Counter(expected),(stem,collections.Counter(expected)-collections.Counter(rows),collections.Counter(rows)-collections.Counter(expected))
    official_raw=(directory/f'official-{phase}-{profile}.json').read_bytes()
    assert (directory/f'official-{phase}-{profile}.exit').read_text().strip()=='0'
    official=json.loads(official_raw)
    assert official=={'revision':'188','scope':'ordinary nondegenerate local triangle closest point and barycentric data only','cases':13,'exact_common_words':91,'rows':expected_reference()}
    return {'passed':len(names),'markers':len(rows),'marker_sha256':H('\n'.join(sorted(rows)).encode()),'actual_log_sha256':H(raw),'official_receipt_sha256':H(official_raw)}
def missing(directory,profile,fixture):
    stem=f'desired-check-{profile}'
    assert (directory/f'{stem}.exit').read_text().strip()=='101'
    raw=(directory/f'{stem}.jsonl').read_bytes();logs=[json.loads(x) for x in raw.splitlines()]
    errors=[x for x in logs if x.get('reason')=='compiler-message' and x['message']['level']=='error']
    assert len(errors)==2 and [x['success'] for x in logs if x.get('reason')=='build-finished']==[False]
    expected={i for i,line in enumerate(fixture.read_text().splitlines(),1) if '.closest_surface_point(' in line}
    assert len(expected)==2
    found=set();types=set()
    for row in errors:
        msg=row['message'];text=msg['message']
        assert msg.get('code',{}).get('code')=='E0599' and 'no method named' in text and 'closest_surface_point' in text
        if 'MeshData' in text:types.add('MeshData')
        if 'MeshBvh' in text:types.add('MeshBvh')
        t=row['target'];assert t['name']=='r63_closest_surface' and 'test' in t['kind']
        path='crates/tria-geometry/tests/r63_closest_surface.rs';assert t['src_path'].replace('\\','/').endswith(path)
        spans=[s for s in msg['spans'] if s['is_primary']]
        assert len(spans)==1 and spans[0]['line_start'] not in found
        file=spans[0]['file_name'].replace('\\','/')
        assert file==str(Path(path).relative_to('crates/tria-geometry')) or file.endswith(path)
        assert any('.closest_surface_point(' in x['text'] for x in spans[0]['text'])
        found.add(spans[0]['line_start'])
    assert found==expected and types=={'MeshData','MeshBvh'}
    stderr=(directory/f'{stem}.stderr').read_bytes();assert b'could not compile' in stderr
    return {'exit':101,'errors':['E0599','E0599'],'lines':sorted(found),'types':sorted(types),'stdout_sha256':H(raw),'stderr_sha256':H(stderr),'fixture_sha256':H(fixture.read_bytes())}
def main():
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=['baseline','corrected'],required=True);p.add_argument('--dir',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    assert len(expected_markers('legacy'))==15 and len(expected_markers('desired'))==35
    profiles={}
    for profile in ('debug','release'):
        row={'legacy':runtime(a.dir,'legacy',profile)}
        if a.mode=='baseline':row['missing']=missing(a.dir,profile,a.fixture)
        else:row['desired']=runtime(a.dir,'desired',profile)
        profiles[profile]=row
    phases=('legacy',) if a.mode=='baseline' else ('legacy','desired')
    for phase in phases:
        assert profiles['debug'][phase]['marker_sha256']==profiles['release'][phase]['marker_sha256']
        assert profiles['debug'][phase]['official_receipt_sha256']==profiles['release'][phase]['official_receipt_sha256']
    if a.mode=='corrected':
        assert profiles['debug']['legacy']['official_receipt_sha256']==profiles['debug']['desired']['official_receipt_sha256']
    a.out.write_text(json.dumps({'classification':'guarded_missing_additive_api' if a.mode=='baseline' else 'additive_controls_pass','profiles':profiles,'mode':a.mode},indent=2,sort_keys=True)+'\n')
if __name__=='__main__':main()
