#!/usr/bin/env python3
"""Pure independent pre-runtime witness oracle; exact dyadic distances and f32 legacy words."""
import argparse
import json
import math
import struct
from fractions import Fraction as F
from pathlib import Path

def f(w):
    return struct.unpack(">f", struct.pack(">I", w))[0]

def f32(x):
    try:
        return struct.unpack(">f", struct.pack(">f", x))[0]
    except OverflowError:
        return math.copysign(math.inf, x)

def w(x):
    return 0x7fc00000 if math.isnan(x) else struct.unpack(">I", struct.pack(">f", f32(x)))[0]

def af(a, b):
    return f32(a + b)

def sf(a, b):
    return f32(a - b)

def mf(a, b):
    return f32(a * b)

def dot_squared(v):
    x, y, z = (mf(a, a) for a in v)
    return af(af(x, y), z)

def vec(ws):
    return tuple(map(f, ws))

def all_finite(ws):
    return all(math.isfinite(f(x)) for x in ws)

def delta_sq(a, b):
    return sum(((F(f(x))-F(f(y)))**2 for x,y in zip(a,b)), F(0))

def maybe_error(kind, context):
    return {"error":kind, "context":context}

def legacy_construct(points):
    if not points:
        return {"error":"InsufficientPoints","min":1,"got":0}
    if any(not all_finite(p) for p in points):
        return maybe_error("NonFiniteInput","BoundingSphere::from_points")
    vs=list(map(vec,points))
    lo=[min(p[i] for p in vs) for i in range(3)]
    hi=[max(p[i] for p in vs) for i in range(3)]
    c=[mf(af(a,b),0.5) for a,b in zip(lo,hi)]
    r=0.0
    for p in vs:
        r=max(r,dot_squared([sf(a,b) for a,b in zip(p,c)]))
    return [*map(w,c),w(f32(math.sqrt(r)))]

def nearest_binary32(x):
    """Independent exact nearest-even against the adjacent binary32 candidates."""
    if x<0:
        return nearest_binary32(-x)|0x80000000
    nearest=w(float(x))
    assert nearest<=0x7f7fffff
    candidates=[n for n in (nearest-1,nearest,nearest+1) if 0<=n<=0x7f7fffff]
    return min(candidates,key=lambda n:(abs(F(f(n))-x),n&1))

def ceil_radius(squared):
    """Smallest finite nonnegative binary32 r with exact r²≥squared."""
    if F(f(0x7f7fffff))**2 < squared:
        return None
    l,h=0,0x7f7fffff
    while l<h:
        m=(l+h)//2
        if F(f(m))**2 < squared:
            l=m+1
        else:
            h=m
    assert F(f(l))**2>=squared and (l==0 or F(f(l-1))**2<squared)
    return l

def frac(x):
    return [str(x.numerator),str(x.denominator)]

def constructor(row):
    p=row["points"]
    actual_old=legacy_construct(p)
    assert actual_old==row["old"],row["name"]
    exact=None;expected=actual_old;reason="old_typed_denial"
    if isinstance(actual_old,list):
        fs=[tuple(F(f(x)) for x in v)for v in p]
        center_exact=[(min(v[i]for v in fs)+max(v[i]for v in fs))/2 for i in range(3)]
        center=[nearest_binary32(x)for x in center_exact]
        distinct=any(v!=fs[0]for v in fs)
        retry=not all_finite(actual_old) or (f(actual_old[3])==0.0 and distinct)
        if retry:
            max_sq=max(delta_sq(q,center)for q in p)
            r=ceil_radius(max_sq)
            expected=maybe_error("InvalidRange","BoundingSphere::from_points") if r is None else [*center,r]
            reason="unrepresentable_retry" if r is None else "finite_enclosure_retry"
        else:
            center=actual_old[:3]
            max_sq=max(delta_sq(q,center)for q in p)
            r=actual_old[3];reason="ordinary_legacy_retained"
        exact={"exactMidpoint":list(map(frac,center_exact)),"representedCenter":center,
               "maxSquaredDistance":frac(max_sq),"outwardRadiusWord":ceil_radius(max_sq),
               "returnedRadiusCovers":None if r is None else F(f(r))**2>=max_sq,
               "retry":retry}
    assert expected==row["required"],(row["name"],expected,row["required"])
    assert (actual_old!=expected)==(reason in ("unrepresentable_retry","finite_enclosure_retry"))
    return {**row,"exact":exact,"classification":reason}

EPS=F(f(w(1e-6)))

def contains(row):
    c=row["sphere"][:3];r=row["sphere"][3];p=row["point"]
    d=[sf(f(a),f(b))for a,b in zip(p,c)]
    lhs=dot_squared(d);rhs=af(mf(f(r),f(r)),f32(1e-6));old=lhs<=rhs
    assert old==row["old"],(row["name"],old)
    exact=None;want=old;retry=False
    if all_finite([*c,r,*p]):
        squared=delta_sq(p,c);limit=F(f(r))**2+EPS
        exact={"squaredDistance":frac(squared),"squaredLimit":frac(limit),"inside":squared<=limit}
        retry=not(math.isfinite(lhs) and math.isfinite(rhs))
        if retry:
            want=squared<=limit
    assert want==row["required"],(row["name"],want)
    return {**row,"legacyRaw":[w(lhs),w(rhs)],"exact":exact,"retry":retry}

def overlap_one(a,b):
    r=af(f(a[3]),f(b[3]));d=[sf(f(y),f(x))for x,y in zip(a[:3],b[:3])]
    lhs=dot_squared(d);rhs=af(mf(r,r),f32(1e-6))
    return [w(r),w(lhs),w(rhs)],lhs<=rhs,not all(map(math.isfinite,(r,lhs,rhs)))

def overlap(row):
    a,b=row["left"],row["right"]
    ab,old_ab,retry_a=overlap_one(a,b);ba,old_ba,retry_b=overlap_one(b,a)
    assert retry_a==retry_b and [old_ab,old_ba]==row["old"],row["name"]
    exact_sq=delta_sq(a[:3],b[:3]);rsum=F(f(a[3]))+F(f(b[3]));limit=rsum**2+EPS
    want=[exact_sq<=limit]*2 if retry_a else [old_ab,old_ba]
    assert want==row["required"],(row["name"],want)
    return {**row,"legacyRaw":[ab,ba],"exact":{"squaredDistance":frac(exact_sq),"radiusSum":frac(rsum),"squaredLimit":frac(limit),"overlap":exact_sq<=limit},"retry":retry_a}

def direct_new(row):
    x=row["input"]
    if not all_finite(x):
        want=maybe_error("NonFiniteInput","BoundingSphere::new")
    elif f(x[3])<0:
        want=maybe_error("InvalidRange","BoundingSphere::new")
    else:
        want=x
    assert want==row["required"],row["name"]
    return row

def fixture_literals(data,rust):
    groups=[("ConstructCase",data["construct"],("points","old","required")),
            ("ContainsCase",data["contains"],("sphere","point","old","required")),
            ("OverlapCase",data["overlap"],("left","right","old","required")),
            ("NewCase",data["new"],("input","required"))]
    import re
    def words(s):
        return [int(x,16)for x in re.findall(r"0x([0-9a-f]{8})",s)]
    for typ,rows,fields in groups:
        blocks=re.findall(r"    "+typ+r" \{\n(.*?)\n    \},",rust,re.S)
        assert len(blocks)==len(rows)
        for b,row in zip(blocks,rows):
            assert f'name: "{row["name"]}",' in b
            for field in fields:
                m=re.search(r"(?m)^        "+field+r": (.*),$",b);assert m,(row["name"],field)
                value=row[field]
                if isinstance(value,dict):
                    assert "MathError::"+value["error"] in m[1]
                    if "context"in value:assert f'context: "{value["context"]}"' in m[1]
                    else:assert f'min: {value["min"]}, got: {value["got"]}'in m[1]
                elif type(value)is bool:assert m[1]==str(value).lower()
                elif value and type(value[0])is bool:assert m[1]=="["+", ".join(str(x).lower()for x in value)+"]"
                elif field=="points":assert words(m[1])==[v for p in value for v in p]
                else:assert words(m[1])==value
    names=re.findall(r"(?m)^#\[test\]\s*\nfn (\w+)\(",rust)
    expected=["r90_"+r["name"]for key,n in (("construct",10),("contains",4),("overlap",4))for r in data[key][:n]]+["r90_retained_finite_constructions","r90_retained_construct_admission","r90_retained_point_queries","r90_retained_sphere_queries","r90_retained_direct_new_admission"]
    assert names==expected and rust.count("#[test]")==23
    return names

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--inputs",type=Path,required=True);p.add_argument("--fixture",type=Path,required=True);a=p.parse_args()
    d=json.loads(a.inputs.read_bytes());assert d["schema"]=="tria-r90-bounding-sphere-independent-inputs-v1"
    named=fixture_literals(d,a.fixture.read_text())
    out={**d,"construct":[constructor(r)for r in d["construct"]],"contains":[contains(r)for r in d["contains"]],"overlap":[overlap(r)for r in d["overlap"]],"new":[direct_new(r)for r in d["new"]],"tests":named,"legacyToleranceWord":w(1e-6)}
    assert [len(out[k])for k in ("construct","contains","overlap","new")]==[22,16,12,7]
    assert [sum(x["old"]!=x["required"]for x in out[k])for k in ("construct","contains","overlap")]==[10,4,4]
    print(json.dumps(out,sort_keys=True,indent=2))
if __name__=="__main__":
    main()
