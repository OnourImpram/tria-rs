#!/usr/bin/env python3
"""Independent Fraction UV-chart derivatives and exact source-gate model.

Used charts below are orthogonal dyadic UV inputs (plus an actual shared
vertex with rational 3/5, 4/5 tangent). The predicted old output is not a
Tria run; actual Rust logs must replay independently.
"""
import argparse,json,math,struct
from fractions import Fraction as Q
from pathlib import Path

def f32(x):
    try:return struct.unpack(">f",struct.pack(">f",float(x)))[0]
    except OverflowError:return math.copysign(math.inf,x)

def word(x):return f"{struct.unpack('>I',struct.pack('>f',f32(x)))[0]:08x}"
def words(rows):return ",".join(word(x) for row in rows for x in row) or "-"
def ixwords(indices):return ",".join(f"{i:08x}" for i in indices) or "-"
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(a,k):return tuple(x*k for x in a)
def dot(a,b):return sum((x*y for x,y in zip(a,b)),Q(0))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def frac(a):return tuple(Q(x) for x in a)
def sqrt_exact(q):
    p,d=math.isqrt(q.numerator),math.isqrt(q.denominator)
    assert p*p==q.numerator and d*d==q.denominator
    return Q(p,d)
ZERO=(0.0,0.0,0.0);X=(1.0,0.0,0.0);Y=(0.0,1.0,0.0);Z=(0.0,0.0,1.0)
UV=((0.0,0.0),(1.0,0.0),(0.0,1.0));SMALL=2.0**-14;BIG=2.0**70;THIN=2.0**-40;LONG=2.0**10
P={}
def case(name,positions,uv,indices,prior=False):
    P[name]={"positions":positions,"uv":uv,"indices":indices,"prior":prior}
def tri(name,uv,prior=False):case(name,(ZERO,X,Y),uv,(0,1,2),prior)
def quad(name,s,prior=False):case(name,(ZERO,X,(1.0,1.0,0.0),Y),((0.,0.),(s,0.),(s,s),(0.,s)),(0,1,2,0,2,3),prior)
tri("ordinary",UV,True)
tri("ordinary-mirrored",((0.,0.),(1.,0.),(0.,-1.)),True)
tri("ordinary-swapped",((0.,0.),(0.,1.),(1.,0.)),True)
quad("ordinary-quad",1.,True)
tri("zero-uv",((0.,0.),)*3,True)
case("no-triangles",(ZERO,X,Y),UV,(),True)
case("unused-vertex",(ZERO,X,Y,(8.,8.,8.)),UV+((.5,.5),),(0,1,2),True)
case("empty",(),(),(),True)
tri("atlas-positive",((0.,0.),(SMALL,0.),(0.,SMALL)))
tri("atlas-mirrored",((0.,0.),(SMALL,0.),(0.,-SMALL)))
tri("atlas-swapped",((0.,0.),(0.,SMALL),(SMALL,0.)))
tri("large-uv-positive",((0.,0.),(BIG,0.),(0.,BIG)))
tri("large-uv-mirrored",((0.,0.),(BIG,0.),(0.,-BIG)))
tri("anisotropic-uv",((0.,0.),(THIN,0.),(0.,LONG)))
tri("offset-atlas-mirrored",((.5,.625),(.5+SMALL,.625),(.5,.625-SMALL)))
quad("shared-atlas-quad",SMALL)
# Original Rust last position X*(-SMALL) deliberately carries negative zero
# in Y/Z. Preserve input bits; the exact Fraction metric normalizes zero.
case("mixed-incident-charts",(ZERO,(3.,0.,0.),Y,(0.,4*SMALL,0.),(-SMALL,-0.,-0.)),((0.,0.),(1.,0.),(0.,1.),(SMALL,0.),(0.,SMALL)),(0,1,2,0,3,4))

DENIALS={"nonfinite-position":"NonFiniteVertex","nonfinite-normal":"NonFiniteVertex","nonfinite-uv":"NonFiniteVertex","nonfinite-unused-uv":"NonFiniteVertex","index-count":"NonTriangularIndexCount","index-range":"IndexOutOfBounds"}

def old_det(du,dv):
    # Model the source's represented f32 differences, individual products,
    # and subtraction. All input values here are already exactly f32.
    du,dv=tuple(f32(x) for x in du),tuple(f32(x) for x in dv)
    return f32(f32(du[0]*dv[1])-f32(dv[0]*du[1]))

def normalized(t,b):
    n=(Q(0),Q(0),Q(1));o=sub(t,mul(n,dot(n,t)))
    if o==(0,0,0):return (Q(-1),Q(0),Q(0),Q(1))
    direction=mul(o,1/sqrt_exact(dot(o,o)))
    # The exact projected bitangent choice and handedness, not a determinant
    # sign assumption. This matters for the mixed incident chart.
    sign=-1 if dot(cross(n,t),b)<0 else 1
    return direction+(Q(sign),)

def model(name,c):
    p,u,ix=c["positions"],c["uv"],c["indices"];n=len(p)
    assert all(float(f32(v))==v for row in p+u for v in row)
    exact_t=[(Q(0),)*3 for _ in p];exact_b=exact_t.copy()
    old_t=exact_t.copy();old_b=exact_t.copy();faces=[];used=set()
    for k in range(0,len(ix),3):
        a,i,j=ix[k:k+3];e1=sub(frac(p[i]),frac(p[a]));e2=sub(frac(p[j]),frac(p[a]))
        du=sub(frac(u[i]),frac(u[a]));dv=sub(frac(u[j]),frac(u[a]));det=du[0]*dv[1]-dv[0]*du[1]
        d32=old_det(du,dv);lost=abs(d32)<f32(1.0e-8) or not math.isfinite(d32)
        face={"indices":[a,i,j],"exactDeterminant":str(det),"oldF32DeterminantWord":word(d32),"oldGateOmitted":lost}
        if det!=0:
            t=mul(sub(mul(e1,dv[1]),mul(e2,du[1])),1/det)
            b=mul(sub(mul(e2,du[0]),mul(e1,dv[0])),1/det)
            # Deliberately orthogonal UV edges or a well-conditioned 45° quad
            # chart; exact rational determinant and nonzero geometry required.
            assert cross(e1,e2)!=(0,0,0)
            face.update({"tangentDerivative":list(map(str,t)),"bitangentDerivative":list(map(str,b))})
            for m in (a,i,j):
                exact_t[m]=add(exact_t[m],t);exact_b[m]=add(exact_b[m],b);used.add(m)
                if not lost:
                    # Every retained old face in this bounded corpus is an
                    # ordinary integer axis derivative, exactly representable.
                    assert all(x.denominator==1 and abs(x)<=4 for x in t+b)
                    old_t[m]=add(old_t[m],t);old_b[m]=add(old_b[m],b)
        else:assert lost
        faces.append(face)
    expected=[normalized(t,b) for t,b in zip(exact_t,exact_b)]
    legacy=[normalized(t,b) for t,b in zip(old_t,old_b)]
    # Retained old ordinary and fallback results are raw +0 in this corpus:
    # accumulation begins at +0, with no negative-zero sum of two negative
    # zero terms, and fallback Z×Y = (-1,+0,+0).
    target=[words([v]) for v in expected];old=[words([v]) for v in legacy]
    if c["prior"]:assert target==old and not any(f["oldGateOmitted"] and f["exactDeterminant"]!="0" for f in faces)
    else:
        assert target!=old and any(f["oldGateOmitted"] and f["exactDeterminant"]!="0" for f in faces)
        assert all(f["exactDeterminant"]!="0" for f in faces)
    return {"case":name,"phase":"prior" if c["prior"] else "desired","vertices":n,"triangles":len(ix)//3,
            "input":{"positions":words(p),"normals":words([Z]*n),"uv":words(u),"indices":ixwords(ix)},
            "target":target,"oldPredictedRaw":old,"oldPredictedMismatchVertices":[i for i,(t,o) in enumerate(zip(target,old)) if t!=o],
            "faces":faces,"officialUsedVertices":sorted(used)}

def build():
    out={n:model(n,c) for n,c in P.items()}
    counts={phase:{"cases":sum(r["phase"]==phase for r in out.values()),"vertices":sum(r["vertices"] for r in out.values() if r["phase"]==phase),"rows":sum(r["vertices"]+2 for r in out.values() if r["phase"]==phase)} for phase in ("prior","desired")}
    assert counts=={"prior":{"cases":8,"vertices":23,"rows":39},"desired":{"cases":9,"vertices":30,"rows":48}},counts
    assert sum(len(v["oldPredictedMismatchVertices"]) for v in out.values())==28
    assert out["mixed-incident-charts"]["target"]==["3f19999a,3f4ccccd,00000000,3f800000","3f800000,00000000,00000000,3f800000","3f800000,00000000,00000000,3f800000","00000000,3f800000,00000000,3f800000","00000000,3f800000,00000000,3f800000"]
    assert sum(bool(r["officialUsedVertices"]) for r in out.values())==14
    return {"qualification":"Independent Fraction expected exact geometry, source-gate f32 prediction only; no native runtime claim. Official only defined used vertices, no degenerate/unused/pose/group/MikkTSpace guarantee.","cases":out,"denials":DENIALS,"counts":counts,"totalVertices":53,"totalMarkerRows":93,"oldPredictedMismatchingVertices":28}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path);a=p.parse_args()
    b=json.dumps(build(),indent=2,sort_keys=True)+"\n"
    if a.out:a.out.write_text(b)
    else:print(b,end="")
