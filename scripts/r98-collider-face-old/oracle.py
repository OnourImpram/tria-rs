"""Independent exact dyadic oracle for the R98 static collider face fixture.
No product code, native invocation, or runtime evidence is used here.
"""
from fractions import Fraction as Q
from itertools import product
import struct,math,json

def bits(x):
    try: return struct.unpack('<I',struct.pack('<f',float(x)))[0]
    except OverflowError: return 0xff800000 if x<0 else 0x7f800000
def value(w): return struct.unpack('<f',struct.pack('<I',w))[0]
def f32(x): return value(bits(x))
def word(x): return 0x7fc00000 if math.isnan(x) else bits(x)
def q(x): return Q(x)
def pwr(n): return Q(2)**n
def w3(v): return [bits(x) for x in v]
def sub(a,b): return [x-y for x,y in zip(a,b)]
def add(a,b): return [x+y for x,y in zip(a,b)]
def mul(v,s): return [x*s for x in v]
def cross(a,b): return [a[(i+1)%3]*b[(i+2)%3]-a[(i+2)%3]*b[(i+1)%3] for i in range(3)]
def old_cross(p):
    a,b,c=[[value(bits(x)) for x in v] for v in p]
    u=[f32(x-y) for x,y in zip(b,a)]
    v=[f32(x-y) for x,y in zip(c,a)]
    return [f32(f32(u[(i+1)%3]*v[(i+2)%3])-f32(u[(i+2)%3]*v[(i+1)%3])) for i in range(3)]
def old_edges(p):
    return [[f32(float(x)-float(y)) for x,y in zip(p[(i+1)%3],p[i])] for i in range(3)]
def usable(e): return all(math.isfinite(x) for x in e) and any(x!=0 for x in e)
def exact_f64(x): return Q(float(x)) == x
def normal_public(c):
    length=math.sqrt(sum(float(x)**2 for x in c))
    n=[f32(float(x)/length) for x in c]
    sq=f32(f32(f32(n[0]*n[0])+f32(n[1]*n[1]))+f32(n[2]*n[2]))
    length32=f32(math.sqrt(sq))
    return [bits(f32(x/length32)) if x else 0 for x in n]
def negwords(n): return [v^0x80000000 if v else 0 for v in n]
def norm_facing(n, sign):
    # Actual two-sided admission flips even orthogonal normals, since
    # strict dot<0 is the old branch. Identity rotation may clear zero signs.
    z=value(n[2])
    return n if z*sign<0 else negwords(n)

O=(0,0,0); S=pwr(-80); H=pwr(70); X=pwr(127); A=pwr(-70); T=pwr(-149)
sl=[O,(4097,4098,0),(4096,4097,0)]
translated=[tuple(add(v,[8,-16,32])) for v in sl]
mirrored=[tuple([-v[0],v[1],v[2]]) for v in sl]
nonaxis=[O,(4097,4098,12293),(4096,4097,12290)]
inexact=[O,(4097,4098,12292),(4096,4097,12289)]
ordinary=[O,(4,0,0),(0,4,0)]
cases=[
 ('integer_sliver',sl,'recover',True,[0,1,0]),
 ('reverse_sliver',[sl[0],sl[2],sl[1]],'recover',True,[0,1,0]),
 ('translated_sliver',translated,'recover',True,[0,1,0]),
 ('mirrored_sliver',mirrored,'recover',True,[0,1,0]),
 ('nonaxis_sliver',nonaxis,'recover',True,[0,1,0]),
 ('tiny_right',[O,(S,0,0),(0,S,0)],'recover',True,[S/2,S/2,0]),
 ('huge_right',[O,(H,0,0),(0,H,0)],'recover',True,[H/2,H/2,0]),
 ('expanded_products',[(A,0,0),(H,H,0),(2*H,2*H,0)],'recover',False,None),
 ('ordinary',ordinary,'retain',True,[2,2,0]),
 ('inexact_some',inexact,'retain',True,[0,1,0]),
 ('collinear',[O,(1,1,0),(2,2,0)],'deny',False,None),
 ('overflow_collinear',[O,(H,H,0),(-H,-H,0)],'deny',False,None),
 ('duplicate',[O,O,(0,1,0)],'deny',False,None),
 ('overflow_edge',[(-X,0,0),(X,0,0),(0,1,0)],'deny',False,None),
 ('uncertified_tail',[(T,0,0),(X,0,0),(0,X,0)],'deny',False,None),
]
out=[]
for name,p,mode,probe,off in cases:
    p=[[q(x) for x in v] for v in p]
    assert all(q(value(bits(x)))==x for v in p for x in v)
    old=old_cross(p); edges=old_edges(p); edge_ok=all(usable(e) for e in edges)
    ex=cross(sub(p[1],p[0]),sub(p[2],p[0]))
    present_old=all(math.isfinite(x) for x in old) and any(x!=0 for x in old)
    cert=all(exact_f64(x)for x in ex)
    required=present_old or (edge_ok and any(ex) and cert)
    assert required==(mode!='deny') and present_old==(mode=='retain'),name
    if name=='expanded_products':
        wide_a,wide_b,wide_c=[[float(x) for x in v]for v in p]
        assert cross(sub(wide_b,wide_a),sub(wide_c,wide_a))==[0,0,0] and ex==[0,0,-1]
    if name=='nonaxis_sliver': assert ex==[-1,-2,1]
    if name=='inexact_some': assert ex==[-2,-1,1] and old==[-4,0,0]
    row=dict(name=name,points=[w3(v) for v in p],exactCross=list(map(str,ex)),exactCrossOneF64=cert,oldCross=[word(x)for x in old],oldSome=present_old,edgesUsable=edge_ok,required=required,mode=mode,probe=None)
    if probe:
        # Independent barycentric / x-y projected geometry; the projected
        # determinant is nonzero for these eight ray-selected inputs.
        center=add(mul(p[0],Q(1,2)),add(mul(p[1],Q(1,4)),mul(p[2],Q(1,4))))
        outside=add(center,off)
        det=ex[2]
        def weights(pos):
            u,v,w=sub(p[1],p[0]),sub(p[2],p[0]),sub(pos,p[0])
            b=(w[0]*v[1]-w[1]*v[0])/det
            c=(u[0]*w[1]-u[1]*w[0])/det
            return [1-b-c,b,c]
        assert weights(center)==[Q(1,2),Q(1,4),Q(1,4)]
        assert min(weights(outside))<0
        assert all(min(v[i]for v in p)<=outside[i]<=max(v[i]for v in p) for i in range(2))
        assert all(q(value(bits(x)))==x for v in [center,outside,add(center,[0,0,1]),add(center,[0,0,-1])] for x in v)
        normal=normal_public(old if present_old else ex)
        if name=='nonaxis_sliver': assert normal==[0xbed105ec,0xbf5105ec,0x3ed105ec]
        front=norm_facing(normal,-1); back=norm_facing(normal,1)
        row['probe']=dict(center=w3(center),outside=w3(outside),front=front,back=back,barycentric=['1/2','1/4','1/4'],outsideWeights=list(map(str,weights(outside))),distance=0x3f800000,shortCutoff=0x3f7fffff)
    out.append(row)
print(json.dumps(out,indent=2,sort_keys=True))
