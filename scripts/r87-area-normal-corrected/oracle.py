#!/usr/bin/env python3
"""Independent represented-position/area oracle. No Rust or Three.js runtime."""
import json
import math
import struct
from fractions import Fraction

ABSENT = 0xffffffff
AUTHORED = (-0.0, 1.0, -0.0)
ZERO = (0.0, 0.0, 0.0)
TERMS = [(30, 1, 'z'), (0, 1, 'z'), (30, -1, 'z')]
TILTED = [(30, 1, 'tilt'), (0, 1, 'tilt'), (30, -1, 'tilt')]
CASES = [
    ('lost_axis_plus', 'r87_desired_lost_axis_positive', 0, TERMS, True),
    ('lost_axis_minus', 'r87_desired_lost_axis_negative', 0, [(p, -sign, axis) for p, sign, axis in TERMS], True),
    ('lost_tilt', 'r87_desired_lost_tilt', 0, TILTED, True),
    ('lost_tilt_small', 'r87_desired_lost_tilt_tiny', -100, TILTED, True),
    ('lost_tilt_huge', 'r87_desired_lost_tilt_huge', 60, TILTED, True),
    ('already_certified_reordered', 'r87_prior_reordered_and_nonzero_retention', 0, [TILTED[i] for i in (0, 2, 1)], False),
    ('nonzero_kept', 'r87_prior_reordered_and_nonzero_retention', 0, [(30, 1, 'y'), (0, 1, 'y'), (30, -1, 'y'), (0, 1, 'z')], False),
    ('ordinary_face', 'r87_prior_reordered_and_nonzero_retention', 0, [(0, 1, 'tilt')], False),
    ('true_zero_simple', 'r87_prior_true_zero_and_uncertain_secondary_retention', 0, [TILTED[i] for i in (0, 2)], False),
    ('true_zero_uncertain_low_sum', 'r87_prior_true_zero_and_uncertain_secondary_retention', 0, [(60, 1, 'z'), (30, 1, 'z'), (0, 1, 'z'), (30, -1, 'z'), (0, -1, 'z'), (60, -1, 'z')], False),
    ('unresolved_nonzero', 'r87_prior_true_zero_and_uncertain_secondary_retention', 0, [(60, 1, 'z'), (30, 1, 'z'), (0, 1, 'z'), (30, -1, 'z'), (60, -1, 'z')], False),
    ('degenerate_only', 'r87_prior_true_zero_and_uncertain_secondary_retention', 0, [], False),
]
OFFICIAL = {
    'lost_axis_plus', 'lost_axis_minus', 'lost_tilt', 'already_certified_reordered',
    'nonzero_kept', 'ordinary_face', 'true_zero_simple', 'degenerate_only',
}

def f32(x):
    return struct.unpack('>f', struct.pack('>f', x))[0]

def word(x):
    return struct.unpack('>I', struct.pack('>f', x))[0]

def words(seq):
    return [word(x) for x in seq]

def cross(a,b):
    return tuple(a[(i+1)%3]*b[(i+2)%3]-a[(i+2)%3]*b[(i+1)%3] for i in range(3))

def normal(v):
    # Independent analytic vectors have only axis, or exact 3:4 components.
    if not any(v):
        return None
    norm = math.hypot(*(float(x) for x in v))
    return tuple(f32(float(x)/norm) for x in v)

def two_sum(a,b):
    s = a+b
    v = s-a
    return s, (a-(s-v))+(b-v)

def fan(shift,terms):
    positions = [ZERO]
    indices = []
    for i,(power,sign,axis) in enumerate(terms):
        size = 2.**(shift+power)
        direction = 1 if i == 0 else -1
        x = direction*size
        t = direction*sign*size
        b = (x,0.,0.)
        c = {'z':(0.,t,0.),'y':(0.,0.,-t),'tilt':(0.,4*t,-3*t)}[axis]
        k = len(positions)
        positions.extend([tuple(map(f32,b)),tuple(map(f32,c))])
        indices.extend([0,k,k+1])
    k = len(positions)
    positions.extend([ZERO]*3)
    indices.extend([k,k+1,k+1])
    return positions,indices

def areas(positions,indices):
    n = len(positions)
    exact = [[Fraction(0) for _ in range(3)] for _ in range(n)]
    old = [[0.]*3 for _ in range(n)]
    low = [[0.]*3 for _ in range(n)]
    cert = [True]*n
    face_areas = []
    for k in range(0,len(indices),3):
        abc = [tuple(map(Fraction,positions[j])) for j in indices[k:k+3]]
        a,b,c = abc
        ab,ac = (tuple(x-y for x,y in zip(v,a)) for v in [b,c])
        face = cross(ab,ac)
        face_areas.append([str(x) for x in face])
        # Each chosen represented cross is exact in binary64.
        aa,bb,cc = [positions[j] for j in indices[k:k+3]]
        float_face = cross(tuple(x-y for x,y in zip(bb,aa)),tuple(x-y for x,y in zip(cc,aa)))
        assert tuple(map(Fraction,float_face)) == face
        for j in indices[k:k+3]:
            for i,term in enumerate(face):
                exact[j][i] += term
                old[j][i], residual = two_sum(old[j][i],float(term))
                low[j][i], residual2 = two_sum(low[j][i],residual)
                cert[j] = cert[j] and residual2 == 0
    for j in range(n):
        if cert[j]:
            assert exact[j] == [Fraction(a)+Fraction(b) for a,b in zip(old[j],low[j])]
    old_normals = [normal(v) for v in old]
    desired_normals = [
        n if n is not None or not c else normal(e)
        for n,c,e in zip(old_normals,cert,exact)
    ]
    return face_areas,exact,old,low,cert,old_normals,desired_normals

def optional(rows, integer=False):
    if rows is None:
        return [ABSENT]
    return [len(rows)]+[x if integer else word(x) for row in rows for x in row]

def bound_word(positions,morphs,apply):
    if not positions:
        return [0]
    lo = [min(p[i] for p in positions) for i in range(3)]
    hi = [max(p[i] for p in positions) for i in range(3)]
    if apply:
        # Two authored targets. Empty target extent is exact signed-zero
        # product with its negative weight; no geometry-derived normals.
        for target,weight in zip(morphs,[.25,-.5]):
            delta=target['position']
            mn=[min(p[i] for p in delta) for i in range(3)] if delta else [0.]*3
            mx=[max(p[i] for p in delta) for i in range(3)] if delta else [0.]*3
            for i in range(3):
                a,b=f32(mn[i]*weight),f32(mx[i]*weight)
                lo[i]=f32(lo[i]+min(a,b))
                hi[i]=f32(hi[i]+max(a,b))
    return [1]+words(lo)+words(hi)

def rich_fields(n):
    return dict(
        uv=[(i/32,-0.) for i in range(n)], tangent=None,
        uv1=[(2+i/32,-0.) for i in range(n)],
        source_uv0=[(-.5+i/32,.25) for i in range(n)],
        colors=[(i/32,-0.,.5,.5 if i==0 else 1.) for i in range(n)],
        joints=[(i,99,7,0) for i in range(n)],
        weights=[(0.,-0.,0.,0.) if i==0 else (.25,.75,0.,-0.) for i in range(n)],
        morphs=[
            dict(name='dyadic',position=[(i/32,.125,.25) for i in range(n)],normal=[],tangent=[]),
            dict(name='empty',position=[],normal=[],tangent=[]),
        ],
    )

def plain_fields(n,uv=None):
    return dict(uv=[(0.,0.)]*n if uv is None else uv, tangent=None, uv1=None,
                source_uv0=None,colors=None,joints=None,weights=None,morphs=[])

def packet(positions,indices,normals,fields,topology=0):
    count=len(indices)//[3,2,1][topology]
    out=[topology,len(positions),count,count if topology==0 else 0,len(indices)]+indices
    for p,n,uv in zip(positions,normals,fields['uv']):
        out+=words(p)+words(n)+words(uv)
    for key in ['tangent','uv1','source_uv0','colors']:
        out+=optional(fields[key])
    out+=optional(fields['joints'],integer=True)+optional(fields['weights'])
    active=set()
    if fields['joints'] is not None and fields['weights'] is not None:
        for row,w in zip(fields['joints'],fields['weights']):
            if sum(w)>1e-5:
                active.update(j for j,x in zip(row,w) if x>0)
    out += [len(active)]+sorted(active)
    cs=fields['colors']
    ws=fields['weights']
    const=cs is None or len({word(c[3]) for c in cs})<=1
    full=ws is not None and all(sum(w)>1e-5 for w in ws)
    out += [int(const),int(full),len(fields['morphs'])]
    for m in fields['morphs']:
        name=m['name'].encode('utf-8')
        out += [len(name)]+list(name)
        for key in ['position','normal','tangent']:
            out += optional(m[key])
    out += bound_word(positions,fields['morphs'],False)
    out += bound_word(positions,fields['morphs'],True)
    return out

def official_words(positions,indices):
    # Independent expected literal words for the selected moderate finite
    # Three.js Float32Array accumulation. Actual npm r188 runtime mandatory.
    accum=[[0.]*3 for _ in positions]
    for k in range(0,len(indices),3):
        a,b,c=[positions[j] for j in indices[k:k+3]]
        cp=cross(tuple(c[i]-b[i] for i in range(3)),tuple(a[i]-b[i] for i in range(3)))
        for j in indices[k:k+3]:
            accum[j]=[f32(x+y) for x,y in zip(accum[j],cp)]
    # Three.js normalize divides via reciprocal multiply. All selected
    # vectors are zero, axis or exact dyadic multiple of (0,3,4).
    return [w for v in accum for w in words(normal(v) or ZERO)]

def generate():
    cases={}
    tests={}
    official={}
    for case,test,shift,terms,red in CASES:
        p,idx=fan(shift,terms)
        fa,exact,old,low,cert,on,dn=areas(p,idx)
        field=rich_fields(len(p))
        src=packet(p,idx,[AUTHORED]*len(p),field)
        plain=plain_fields(len(p))
        def modes(norms):
            return {
                'source':src,'source_after':src,
                'constructor':packet(p,idx,[n or ZERO for n in norms],plain),
                'recomputed':packet(p,idx,[n or AUTHORED for n in norms],field),
            }
        om,dm=modes(on),modes(dn)
        # Desired rows differ only in center normal words on the two routes.
        if red:
            assert on[0] is None and dn[0] is not None and cert[0]
            for mode in ['constructor','recomputed']:
                changed=[i for i,(a,b) in enumerate(zip(om[mode],dm[mode])) if a!=b]
                assert changed and set(changed)<=set(range(5+len(idx)+3,5+len(idx)+6))
        else:
            assert om==dm
        assert on[1:]==dn[1:]
        if case=='true_zero_uncertain_low_sum':
            assert exact[0]==[0,0,0] and old[0]==[0.,0.,0.] and low[0]==[0.,0.,-1.] and not cert[0]
        if case=='unresolved_nonzero':
            assert exact[0]==[0,0,1] and old[0]==[0.,0.,0.] and not cert[0]
        if case=='nonzero_kept':
            assert exact[0]==[0,1,1] and old[0]==[0.,0.,1.] and on[0]==dn[0]==(0.,0.,1.)
        cases[case]=dict(test=test,red=red,shift=shift,terms=terms,
                         face_area_exact=fa,center_exact=[str(x) for x in exact[0]],
                         center_old_sum=old[0],center_secondary_sum=low[0],center_certificate=cert[0],
                         expected_old=om,expected_corrected=dm,
                         centers_old={'constructor':words(on[0] or ZERO),'recomputed':words(on[0] or AUTHORED)},
                         centers_corrected={'constructor':words(dn[0] or ZERO),'recomputed':words(dn[0] or AUTHORED)})
        tests[test]=101 if red else 0
        if case in OFFICIAL:
            official[case]=dict(positions=[word(x) for v in p for x in v],indices=idx,normal_words=official_words(p,idx))
    # Exact denials, including complete unchanged source packets.
    p,idx=fan(0,TERMS)
    f=rich_fields(len(p))
    auth=[AUTHORED]*len(p)
    denials={}
    def deny(case,q,ix,norm,field,top,error):
        data=packet(q,ix,norm,field,top)
        denials[case]=dict(error=error,raw={'denial_source':data,'denial_source_after':data})
    deny('lines',p,[0,1],auth,plain_fields(len(p),f['uv']),1,'InvalidIndexCount')
    deny('points',p,[0],auth,plain_fields(len(p),f['uv']),2,'InvalidIndexCount')
    t=rich_fields(len(p));t['tangent']=[(1.,0.,0.,1.)]*len(p)
    deny('tangents',p,idx,auth,t,0,'InvalidPrimitive')
    for key in ['normal','tangent']:
        t=rich_fields(len(p));t['morphs'][0][key]=[ZERO]*len(p)
        deny(key+'_morph',p,idx,auth,t,0,'InvalidPrimitive')
    t=plain_fields(0);t['tangent']=[]
    deny('empty_tangents',[],[],[],t,0,'InvalidPrimitive')
    tests['r87_prior_dependent_stream_and_nontriangle_denials']=0
    t=plain_fields(0);t['uv1']=[];t['colors']=[]
    t['morphs']=[dict(name='empty',position=[],normal=[],tangent=[])]
    e=packet([],[],[],t)
    e_modes=dict(source=e,source_after=e,recomputed=e,constructor=packet([],[],[],plain_fields(0)))
    for case,q,ix,error in [
        ('odd_count',[ZERO],[0],'NonTriangularIndexCount'),
        ('bad_index',[ZERO],[0,0,1],'IndexOutOfBounds'),
        ('nonfinite_unused',[ZERO,(1.,0.,0.),(0.,1.,0.),(math.inf,0.,0.)],[0,1,2],'NonFiniteVertex'),
    ]:
        denials[case]=dict(error=error,raw={'constructor_denial_input':[len(q),len(ix)]+ix+[word(x) for v in q for x in v]})
    tests['r87_prior_empty_and_constructor_denials']=0
    assert len(tests)==9 and list(tests.values()).count(101)==5
    return dict(classification='independent_analytic_fixture_oracle_not_rust_or_official_runtime',
                tests=tests,cases=cases,empty=e_modes,denials=denials,official=official,
                retained_cases=['r60_base_normals','r60_base_normals_legacy'])

if __name__=='__main__':
    print(json.dumps(generate(),sort_keys=True,separators=(',',':')))
