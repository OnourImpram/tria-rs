#!/usr/bin/env python3
"""Pure synthetic parser tests. Never actual old or corrected Rust evidence."""
import copy,json,runpy,struct
from pathlib import Path
D=Path(__file__).resolve().parent
G=runpy.run_path(str(D/'verify-r79-polygon.py'))
O=G['oracle'](D/'oracle.expected.json')
OFF=json.loads((D/'official.expected.json').read_bytes())
F=G['F'];points=G['points'];f64word=G['f64word']
ix={r['case']:[i for t in r['indices'] for i in t] for r in OFF['cases'] if r['validInput']}
def flat(vals):return ','.join(struct.pack('>f',float(x)).hex() for v in vals for x in v)
def idx(I):return ','.join(map(str,I))
def inputrow(n,c):return 'R79_POLYGON_INPUT case='+n+' api='+c['api']+' outer='+','.join(c['outer'])+' holes='+(';'.join(','.join(h) for h in c['holes']) or '-')
def tri(n,c,I):return 'R79_POLYGON_TRI case='+n+' indices='+idx(I)+' area2_bits='+c['area2Bits']
def cross(n,c):return 'R79_POLYGON_CROSS case='+n+' pairs='+','.join(f"{r['pair'][0]}:{r['pair'][1]}" for r in c['crossings'])+' signed_area2_bits='+c['signedArea2Bits']
def denial(n,error='InvalidPrimitive'):return f'R79_POLYGON_DENIAL case={n} error={error}'
def mesh(n,p,norm,uv,I):
    bound=[tuple(min(q[i] for q in p) for i in range(3)),tuple(max(q[i] for q in p) for i in range(3))]
    return f'R79_POLYGON_MESH case={n} vertices={len(p)} positions={flat(p)} normals={flat(norm)} uv={flat(uv)} indices={idx(I)} bounds={flat(bound)}'
def shape(n,c,I,ply=False):
    q=points(c['outer'])+[x for h in c['holes'] for x in points(h)]
    return mesh(n,[(*p,0) for p in q],[(0,0,1)]*len(q),[(0,0)]*len(q) if ply else q,I)
def extrude(n,c,I):
    rings=[points(c['outer'])]+[points(h) for h in c['holes']];q=[v for r in rings for v in r];k=len(q)
    p=[(*v,2) for v in q]+[(*v,0) for v in q];norm=[(0,0,1)]*k+[(0,0,-1)]*k;uv=q+q
    indices=I+[i for a,b,c0 in zip(I[::3],I[1::3],I[2::3]) for i in (a+k,c0+k,b+k)]
    for r in rings:
        for a,b in zip(r,r[1:]+r[:1]):
            start=len(p);p.extend([(*a,0),(*b,0),(*a,2),(*b,2)]);norm.extend([(1,0,0)]*4);uv.extend([(0,0)]*4)
            indices.extend([start,start+1,start+3,start,start+3,start+2])
    return mesh(n,p,norm,uv,indices)
def fake(phase,mode):
    old=phase=='desired' and mode=='old'
    tests=G['PRIOR_TESTS'] if phase=='prior' else ['r79_desired_'+n.replace('-','_') for n in sorted(O['desired'])]
    output=[f'running {len(tests)} tests']
    def emit(name,markers,panic=None):
        output.append('test '+name+' ... '+markers[0]);output.extend(markers[1:])
        if panic:
            line,n=panic;output.extend([f"thread '{name}' (1) panicked at crates/tria-geometry/tests/r79_polygon_crossings.rs:{line}:5:",f'R79 proper boundary crossing must be rejected: {n}','FAILED'])
        else:output.append('ok')
    if phase=='prior':
        n='large-parabola';c=O['prior'][n]
        emit(tests[0],[inputrow(n,c),tri(n,c,ix[n])]+[denial(n) for n in O['priorDenials']]+[denial('vertex-cap','TooManyVertices')])
        c=O['desired']['cross-base'];I=c['oldSourcePredictedIndices']
        emit(tests[1],[shape('private-ply-legacy',c,I,True),shape('private-ply-bounded',c,I,True),denial('private-ply-corner-cap','PLY_polygon_corner_limit_exceeded')])
        rows=[]
        for n in O['priorOrder']:
            c=O['prior'][n];rows.extend([inputrow(n,c),tri(n,c,ix[n])])
        c=O['prior']['one-hole'];rows.extend([shape('valid-shape-hole',c,ix['one-hole']),extrude('valid-extrude-hole',c,ix['one-hole']),'R79_POLYGON_VOLUME case=valid-extrude-hole volume6_bits='+f64word(264)+' closed=true'])
        emit(tests[2],rows)
    else:
        for n,c in sorted(O['desired'].items()):
            I=c['oldSourcePredictedIndices']
            last=denial(n) if not old else shape(n,c,I) if c['api']=='shape' else extrude(n,c,I) if c['api']=='extrude_shape' else tri(n,c,I)
            emit('r79_desired_'+n.replace('-','_'),[inputrow(n,c),cross(n,c),last],(c['oldPanicLine'],n) if old else None)
    output.append(f"test result: {'FAILED' if old else 'ok'}. {0 if old else len(tests)} passed; {len(tests) if old else 0} failed; 0 ignored; 0 measured; {10-len(tests)} filtered out; finished in 0.00s")
    return ('\n'.join(output)+'\n').encode(),101 if old else 0
for phase in ('prior','desired'):
    for mode in ('old','corrected'):
        b,rc=fake(phase,mode);G['selected'](b,rc,phase,mode,O)
b,rc=fake('desired','old');g,_=fake('prior','old')
bad=[
 (b,0,'desired','old'),
 (b.replace(b':262:5',b':260:5',1),rc,'desired','old'),
 (b.replace(b'pairs=0:2,',b'pairs=0:1,',1),rc,'desired','old'),
 (b.replace(b'7 failed;',b'6 failed;',1),rc,'desired','old'),
 (b.replace(b'indices=5,0,1,',b'indices=5,0,2,',1),rc,'desired','old'),
 (b+b'error[E0001]: unrelated\n',rc,'desired','old'),
 (g.replace(b'case=private-ply-corner-cap error=PLY_polygon_corner_limit_exceeded',b'case=private-ply-corner-cap error=InvalidPrimitive',1),0,'prior','old'),
 (g.replace(b'closed=true',b'closed=false',1),0,'prior','old'),
 (g.replace(b'case=large-parabola api=triangulate',b'case=large-parabola api=shape',1),0,'prior','old'),
]
for b,r,phase,mode in bad:
    try:G['selected'](b,r,phase,mode,O)
    except (AssertionError,IndexError):pass
    else:raise AssertionError('malformed synthetic observation accepted')
print('Parser-only: four positives, nine malformed observations rejected; no native runtime claim.')
