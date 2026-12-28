#!/usr/bin/env python3
"""Independent test-only R85 represented hull charts. Predictions only; no engine."""
import hashlib,json,math,struct
from fractions import Fraction as F

Q=1<<40
CUBE=tuple((x,y,z) for x in (0,1) for y in (0,1) for z in (0,1))
TETRA=((0,0,0),(1,0,0),(0,1,0),(0,0,1))
SHIFT=1<<23; HALF=1<<22; TINY=F(1,1<<20); HUGE=1<<40; HUGE_SHIFT=1<<63
word=lambda x:struct.pack('>f',float(x)).hex()
def value(w):
    v=struct.unpack('>f',bytes.fromhex(w))[0]
    return F(v) if math.isfinite(v) else None
def xyz(p):return tuple(word(x) for x in p)
def rows(p):return ','.join('/'.join(q) for q in p) or '-'
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def norm(a):return math.sqrt(dot(a,a))
def exact_points(o,s,shape):return [xyz(tuple(F(t)+F(s)*F(k) for t,k in zip(o,p))) for p in shape]
def old_certificate(points):
    a=[tuple(map(value,p)) for p in points]
    if any(x is None for p in a for x in p):return {'old':'NonFiniteVertex','relative_admits':False,'exact_grid':False}
    if not a:return {'old':'InvalidPrimitive','relative_admits':False,'exact_grid':False}
    lo=tuple(min(p[k] for p in a) for k in range(3));hi=tuple(max(p[k] for p in a) for k in range(3))
    size=max(sub(hi,lo))
    if not size:return {'old':'InvalidPrimitive','relative_admits':False,'exact_grid':True}
    exponent=math.ceil(math.log2(float(size)));scale=F(2)**(40-exponent)
    assert 0<scale and scale<=F(2)**189 and scale>=F(2)**-89
    # Model the actual promoted subtraction and power-of-two grid steps.
    steps=[];lost=[];noninteger=[]
    for i,p in enumerate(a):
        d=sub(p,lo);rounded=tuple(F(float(p[k])-float(lo[k])) for k in range(3))
        q=tuple(math.floor(float(t*scale)+0.5) for t in rounded)
        assert all(0<=v<=Q for v in q)
        for k in range(3):
            if d[k]!=rounded[k]:lost.append([i,k,str(d[k]-rounded[k])])
            if d[k]*scale!=q[k]:noninteger.append([i,k,str(d[k]*scale-q[k])])
        steps.append(q)
    # Last equal tie, with exact square/dot ranking; chart scores have
    # no uncertain near-equal order. No QuickHull implementation/reuse.
    pick=lambda f:max(range(len(steps)),key=lambda i:(f(steps[i]),i))
    i=pick(lambda p:-p[0]);j=pick(lambda p:dot(sub(p,steps[i]),sub(p,steps[i])))
    line=sub(steps[j],steps[i]);k=pick(lambda p:dot(cross(line,sub(p,steps[i])),cross(line,sub(p,steps[i]))))
    plane=cross(line,sub(steps[k],steps[i]))
    l=pick(lambda p:abs(dot(plane,sub(p,steps[i]))));above=abs(dot(plane,sub(steps[l],steps[i])))
    relative=norm(line)*1e-6
    absolute=float(max(abs(q) for p in (lo,hi) for q in p)*scale*4*F(1,1<<23))
    def passes(e):return norm(plane)>norm(line)*e and above>norm(plane)*e
    old=passes(max(relative,absolute))
    return {'old':'Ok' if old else 'InvalidPrimitive','relative_admits':passes(relative),'exact_grid':not lost and not noninteger,
      'size':str(size),'scale':str(scale),'simplex':[i,j,k,l],'line_square':dot(line,line),'plane_square':dot(plane,plane),'above':above,
      'relative_eps':relative,'absolute_eps':absolute,'lost_wide_subtractions':lost,'nonexact_grid_axes':noninteger}
def main():
    tests={}
    def solid(t,c,o,s,shape,points=None,desired=False):
        p=points if points is not None else exact_points(o,s,shape);cert=old_certificate(p)
        assert cert['old']==('InvalidPrimitive' if desired else 'Ok'),(c,cert)
        if desired:assert cert['relative_admits'] and cert['exact_grid'],(c,cert)
        tests.setdefault(t,[]).append({'case':c,'input':rows(p),'kind':'solid','old':cert['old'],'desired':'Ok',
          'origin':xyz(o),'side':word(s),'corners':exact_points(o,s,shape),'triangles':2*len(shape)-4,'closed_edges':3*len(shape)-6,
          'volume6x8':48 if shape==CUBE else 8,'certificate':cert})
    def deny(t,c,p,expected='InvalidPrimitive'):
        cert=old_certificate(p);assert cert['old']==expected,(c,cert)
        tests.setdefault(t,[]).append({'case':c,'input':rows(p),'kind':'deny','old':expected,'desired':expected,'certificate':cert})
    for name,case,o,s,shape in [
      ('cube_shift_x_2p22','cube-shift-x22',(HALF,0,0),1,CUBE),
      ('cube_shift_x_2p23','cube-shift-x23',(SHIFT,0,0),1,CUBE),
      ('cube_shift_negative_x_2p23','cube-shift-negative-x23',(-SHIFT,0,0),1,CUBE),
      ('cube_shift_all_2p22','cube-shift-all22',(HALF,HALF,HALF),1,CUBE),
      ('tiny_cube_shift_exact','tiny-shift',(8,0,0),TINY,CUBE),
      ('huge_cube_shift_exact','huge-shift',(HUGE_SHIFT,0,0),HUGE,CUBE),
      ('tetra_shift_x_2p23','tetra-shift-x23',(SHIFT,0,0),1,TETRA)]:
        solid('r85_desired_'+name,case,o,s,shape,desired=True)
    def duplicate(o):
        p=exact_points(o,1,CUBE)[::-1]
        return p+[xyz(tuple(F(x)+F(1,2) for x in o)),p[0],p[3]]
    solid('r85_desired_exact_shift_with_duplicates_and_interior','shift-duplicate-interior',(HALF,0,0),1,CUBE,duplicate((HALF,0,0)),True)
    t='r85_prior_ordinary_and_far_admitted_solids'
    for case,o,s,shape in [('cube-origin',(0,0,0),1,CUBE),('tetra-origin',(0,0,0),1,TETRA),
      ('cube-ordinary-shift',(1024,-512,128),1,CUBE),('tiny-origin',(0,0,0),TINY,CUBE),('huge-origin',(0,0,0),HUGE,CUBE)]:
        solid(t,case,o,s,shape)
    solid(t,'ordinary-duplicate-interior',(0,0,0),1,CUBE,duplicate((0,0,0)))
    t='r85_prior_nonexact_grid_still_admitted_on_ordinary_path'
    solid(t,'ordinary-nonexact-interior',(0,0,0),1,CUBE,exact_points((0,0,0),1,CUBE)+[xyz((F(1,2),F(1,1<<50),F(1,2)))])
    assert not tests[t][0]['certificate']['exact_grid']
    t='r85_prior_lossy_grid_and_subtraction_stay_rejected'
    deny(t,'nonexact-grid-step',exact_points((SHIFT,0,0),1,CUBE)+[xyz((SHIFT,F(1,1<<50),F(1,2)))])
    deny(t,'lost-subtraction-low-part',exact_points((SHIFT,-1,0),1,CUBE)+[xyz((SHIFT,-F(1,1<<60),F(1,2)))])
    assert tests[t][0]['certificate']['relative_admits'] and not tests[t][0]['certificate']['lost_wide_subtractions'] and tests[t][0]['certificate']['nonexact_grid_axes']
    assert tests[t][1]['certificate']['relative_admits'] and tests[t][1]['certificate']['lost_wide_subtractions']
    t='r85_prior_relative_degeneracy_and_invalid_geometry'
    deny(t,'relative-thin-exact-grid',[xyz((SHIFT+x,y,F(z,1<<24))) for x,y,z in CUBE])
    assert tests[t][0]['certificate']['exact_grid'] and not tests[t][0]['certificate']['relative_admits']
    deny(t,'translated-coplanar',[xyz((SHIFT+x,y,0)) for x,y,z in CUBE])
    deny(t,'translated-collinear',[xyz((SHIFT+x,0,0)) for x in range(4)])
    deny(t,'duplicates-only',[xyz((SHIFT,0,0))]*8)
    deny(t,'empty',[])
    deny(t,'fewer-than-four',[xyz((SHIFT,0,0)),xyz((SHIFT+1,0,0)),xyz((SHIFT,1,0))])
    deny(t,'extreme-mixed-grid-degenerate',[xyz((0,0,0)),('7f7fffff','00000000','00000000'),('00000000','00000001','00000000'),('00000000','00000000','00000001')])
    deny(t,'nonfinite-infinity',exact_points((0,0,0),1,CUBE)+[('7f800000','00000000','00000000')],'NonFiniteVertex')
    deny(t,'nonfinite-nan',exact_points((0,0,0),1,CUBE)+[('00000000','7fc00001','00000000')],'NonFiniteVertex')
    reds=[t for t in tests if t.startswith('r85_desired_')];healthy=[t for t in tests if t.startswith('r85_prior_')]
    assert len(reds)==8 and len(healthy)==4
    assert sum(len(v) for v in tests.values())==26
    print(json.dumps({'schema':'r85-convex-grid-independent-analytic-v1','classification':'pure mathematical source-predicted old and desired; no Rust runtime','red':sorted(reds),'healthy':sorted(healthy),'tests':tests},sort_keys=True,indent=2))
if __name__=='__main__':main()
