#!/usr/bin/env python3
"""Independent represented-f32 interval oracle. Synthetic math, not a GPU run.

The exact rational dot products are independent of the emulated f32
evaluation order. An admitted tile must contain the exact stable projection;
uncertain, nonfinite, near-zero W and exposed edges must fall back.
"""
import argparse
from fractions import Fraction
import itertools
import json
import math
from pathlib import Path
import random
import struct

EPS = 64 * 2.0**-23
TINY = 32 * 2.0**-126
MAX = 3.4e38
MODES = ("forward", "reverse", "pairwise", "fused")


def fl(x, ftz=False):
    try:
        x = struct.unpack("<f", struct.pack("<f", x))[0]
    except OverflowError:
        x = math.copysign(math.inf, x)
    if ftz and abs(x) < 2**-126:
        return math.copysign(0., x)
    return x


def candidate(rows, point, near, order, ftz, counts=(16, 9)):
    f = lambda x: fl(x, ftz)
    add = lambda x, y: f(x+y)
    mul = lambda x, y: f(x*y)
    def dot(a,b):
        a,b=tuple(map(f,a)),tuple(map(f,b))
        if order == "fused":
            value = f(0.)
            for x,y in zip(a,b):
                value=f(x*y+value)
            return value
        v=[mul(x,y) for x,y in zip(a,b)]
        if order=="reverse":v.reverse()
        if order=="pairwise":return add(add(v[0],v[1]),add(v[2],v[3]))
        return add(add(add(v[0],v[1]),v[2]),v[3])
    p=(*point,1.)
    clip=tuple(dot(row,p) for row in rows)
    mag=tuple(dot(tuple(map(abs,row)),tuple(map(abs,p))) for row in rows)
    err=tuple(add(mul(m,EPS),TINY) for m in mag)
    wl=f(clip[2]-err[2])
    if not(all(m<=f(MAX) for m in mag) and all(abs(v)<=f(MAX) for v in clip)
           and wl>max(mul(f(near),.25),f(1e-6))
           and all(abs(v)<clip[2] for v in clip[:2])):
        return None
    ndc=tuple(f(v/clip[2]) for v in clip[:2])
    errn=tuple(add(f(add(e,mul(abs(n),err[2]))/wl),mul(EPS,add(1.,abs(n))))
               for e,n in zip(err,ndc))
    unit=(add(mul(ndc[0],.5),.5), f(.5-mul(ndc[1],.5)))
    margin=tuple(mul(e,.5) for e in errn)
    lo=tuple(f(v-m) for v,m in zip(unit,margin))
    hi=tuple(add(v,m) for v,m in zip(unit,margin))
    if not(all(v>0. for v in lo) and all(v<1. for v in hi)):
        return None
    l=tuple(math.floor(mul(v,n)) for v,n in zip(lo,counts))
    h=tuple(math.floor(mul(v,n)) for v,n in zip(hi,counts))
    return l if l==h and all(0<=v<n for v,n in zip(l,counts)) else None


def exact(rows,point,counts=(16,9)):
    data=[*point,*itertools.chain.from_iterable(rows)]
    if not all(math.isfinite(v) for v in data):
        return None
    p=tuple(Fraction(v) for v in (*point,1.))
    x,y,w=(sum((Fraction(v)*p[i] for i,v in enumerate(row)),Fraction(0)) for row in rows)
    if w<=0 or abs(x)>=w or abs(y)>=w:
        return None
    uv=((x/w+1)/2,(1-y/w)/2)
    return tuple(math.floor(u*n) for u,n in zip(uv,counts))


def verify(out):
    ordinary=((1.,0.,0.,0.),(0.,1.,0.,0.),(0.,0.,-1.,0.))
    checks={
        "normal":(ordinary,(.15,.20,-2.),True),
        "internal-boundary":(ordinary,(0.,.20,-2.),False),
        "edge":(ordinary,(-2.,0.,-2.),False),
        "exposed-edge":(ordinary,(-2.003891,0.,-2.),False),
        "exposed-corner":(ordinary,(-2.003891,2.003891,-2.),False),
        "W-zero":(ordinary,(0.,0.,0.),False),
        "W-negative":(ordinary,(0.,0.,1.),False),
        "W-near-zero":(ordinary,(0.,0.,-1e-8),False),
        "W-uncertain-cancellation":(((1.,0.,0.,0.),ordinary[1],(1e30,-1e30,0.,1.)),(1.,1.,-2.),False),
        "overflow":(((3.3e38,0.,0.,0.),ordinary[1],ordinary[2]),(2.,0.,-2.),False),
        "NaN":(ordinary,(math.nan,0.,-2.),False),
        "infinity":(ordinary,(math.inf,0.,-2.),False),
        "x_pos":(ordinary,(-.0038910505836575737,0.,-2.),True),
        "x_neg":(ordinary,(.25486381322957197,0.,-2.),True),
        "y_pos":(ordinary,(0.,.6634241245136188,-2.),False),
        "y_neg":(ordinary,(0.,-.6634241245136185,-2.),False),
        "corner":(ordinary,(-.0038910505836575737,.6634241245136188,-2.),True),
    }
    variants=list(itertools.product(MODES,(False,True)))
    explicit={}
    for name,(rows,point,admit) in checks.items():
        rows=tuple(tuple(fl(v) for v in row) for row in rows);point=tuple(map(fl,point))
        e=exact(rows,point)
        actual=[candidate(rows,point,.1,order,ftz) for order,ftz in variants]
        assert all((v is not None)==admit and (v is None or v==e) for v in actual),(name,e,actual)
        explicit[name]={"expected_exact_tile":e,"admitted":admit,"variants":actual}
    rng=random.Random(65063)
    random_count=4096
    admitted=fallback=0
    for i in range(random_count):
        # Diverse represented rows, ordinary projection cases and
        # ill-conditioned/cancelling finite vectors. Selection itself must
        # never produce an incorrect tile if it admits a query.
        if i%3==0:
            z=-10**rng.uniform(-5,5)
            point=(rng.uniform(-1.1,1.1)*(-z),rng.uniform(-1.1,1.1)*(-z),z)
            rows=ordinary
        elif i%3==1:
            scale=10**rng.uniform(-15,15)
            rows=tuple(tuple(rng.uniform(-1,1)*scale for _ in range(4)) for _ in range(3))
            point=tuple(rng.uniform(-2,2)/scale for _ in range(3))
        else:
            scale=10**rng.uniform(-10,30)
            rows=((scale,-scale,0.,rng.uniform(-3,3)),
                  (0.,scale,-scale,rng.uniform(-3,3)),
                  (scale,-scale,-1.,rng.uniform(-3,3)))
            point=(1.,1.,rng.uniform(-2,2))
        rows=tuple(tuple(fl(v) for v in row) for row in rows);point=tuple(map(fl,point))
        e=exact(rows,point)
        for order,ftz in variants:
            v=candidate(rows,point,.1,order,ftz)
            if v is None:
                fallback+=1
            else:
                assert v==e, (i,order,ftz,point,rows,e,v)
                admitted+=1
    assert admitted>0 and fallback>0
    result={"scope":"synthetic represented-f32 math only; not GPU or proof of all inputs",
            "explicit":explicit,"random_inputs":random_count,"arithmetic_variants":len(variants),
            "admitted_exact":admitted,"conservative_fallback":fallback,"incorrect_admitted":0}
    out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print("R65 synthetic stable-tile oracle PASS",len(explicit),"explicit",admitted,"exact admitted",fallback,"fallbacks")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True)
    verify(p.parse_args().out)
