#!/usr/bin/env python3
"""Independent represented rational geometry and necessary-limit count oracle.

No Rust execution, native result or performance claim is derived from this file.
The hosted frozen probe prints the actual callee count and exact public result.
"""
import argparse
from fractions import Fraction as F
import json
import math
import pathlib
import struct

ZERO = F(0)
U = F(1, 2**149)
EPS = 2.0**-52
MARGIN = 32.0 * EPS


def vec(x, y, z):
    return tuple(F(q) for q in (x, y, z))


def sub(a, b):
    return tuple(x-y for x, y in zip(a, b, strict=True))


def dot(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))


def add(a, b):
    return tuple(x+y for x, y in zip(a, b, strict=True))


def times(a, s):
    return tuple(x*s for x in a)


def f32_word(x):
    if x == "negative-zero":
        return "80000000"
    return struct.pack(">f", float(x)).hex()


def f32_value(word):
    return F(struct.unpack(">f", bytes.fromhex(word))[0])


def f64_word(x):
    return struct.pack(">d", x).hex()


def exact_sqrt(x):
    a, b = math.isqrt(x.numerator), math.isqrt(x.denominator)
    assert a*a == x.numerator and b*b == x.denominator
    return F(a, b)


def triangle_candidate(tri, q):
    """Independent exact Gram/segment projection, deterministic closed-edge ties."""
    a, b, c = tri
    candidates = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        edge = sub(tri[j], tri[i])
        length = dot(edge, edge)
        t = min(F(1), max(ZERO, dot(sub(q, tri[i]), edge)/length)) if length else ZERO
        w = [ZERO]*3
        w[i], w[j] = 1-t, t
        position = add(tri[i], times(edge, t))
        d = sub(q, position)
        candidates.append((dot(d, d), position, tuple(w)))
    ab, ac, aq = sub(b, a), sub(c, a), sub(q, a)
    d00, d01, d11 = dot(ab, ab), dot(ab, ac), dot(ac, ac)
    determinant = d00*d11-d01*d01
    if determinant:
        u = (dot(aq, ab)*d11-dot(aq, ac)*d01)/determinant
        v = (dot(aq, ac)*d00-dot(aq, ab)*d01)/determinant
        weights = (1-u-v, u, v)
        if all(0 <= t <= 1 for t in weights):
            position = add(add(a, times(ab, u)), times(ac, v))
            d = sub(q, position)
            candidates.append((dot(d, d), position, weights))
    return min(candidates, key=lambda x: x[0])


def box_vertices(tris):
    corners = [v for t in tris for v in t]
    return tuple(min(v[i] for v in corners) for i in range(3)), tuple(max(v[i] for v in corners) for i in range(3))


def exact_box_square(box, q):
    lo, hi = box
    gaps = [max(a-x, x-b, ZERO) for a,b,x in zip(lo,hi,q,strict=True)]
    return dot(gaps, gaps)


def represented_lower(box, q):
    """Independent binary64 check of the existing documented padded lower.
    This is not a replacement for exact rational geometry.
    """
    lo, hi = box
    deltas = []
    for a,b,x in zip(map(float,lo),map(float,hi),map(float,q),strict=True):
        outside = max(a-x, x-b, 0.0)
        margin = 128.*EPS*(max(abs(a),abs(b))+abs(x))
        deltas.append(max(outside-margin, 0.0))
    a,b,c = deltas
    return a*a+b*b+c*c


def expand(limit):
    return limit + MARGIN*max(limit, 1.0)


def wire(i, candidate, signed=()):
    squared, pos, weights = candidate
    if squared > 0 and squared < (U/2)**2:
        # This internal nearest is positive but rounds to public distance zero.
        return None
    dist = exact_sqrt(squared)
    p = list(pos)
    if not squared:
        for j in signed:
            assert not p[j]
            p[j] = "negative-zero"
    return [str(i), f32_word(dist), ",".join(map(f32_word,p)), ",".join(map(f32_word,weights))]


def expected_query(tris, q, radius, signed=(), mode="linear"):
    limit = radius*radius
    whole = [(i, triangle_candidate(t,q)) for i,t in enumerate(tris)]
    eligible = [(i,c) for i,c in whole if c[0] <= limit]
    winner = min(eligible,key=lambda x:x[1][0]) if eligible else None
    expected = wire(*winner,signed=signed) if winner else None
    if mode == "leaf":
        # Only one leaf (at most four triangles) and the existing root bound.
        if not tris or represented_lower(box_vertices(tris),q) > expand(float(limit)):
            return 0,0,expected
        assert len(tris) <= 4
        return len(tris), sum(represented_lower(box_vertices([t]),q) <= expand(float(limit)) for t in tris), expected
    cap = float(limit)
    count = 0
    for i,t in enumerate(tris):
        if represented_lower(box_vertices([t]),q) > expand(cap):
            continue
        count += 1
        actual = whole[i][1][0]
        if float(actual) <= cap:
            cap = min(cap, float(actual))
    return len(tris),count,expected


def transform(tris, fn):
    return [tuple(fn(v) for v in t) for t in tris]


def out(label, old, current, value):
    return dict(label=label, old=old, required=current,
                wire=" ".join(value) if value is not None else "none")


def marker(row, state):
    return f"R99_SURFACE {row['label']} {row[state]} {row['wire']}"


def group(name, rows, bounds=()):
    old,required = [r["old"] for r in rows],[r["required"] for r in rows]
    return dict(name=name,oldStatus="red" if old!=required else "healthy",
                rows=rows,oldCounts=old,requiredCounts=required,boundRows=list(bounds))


def make():
    groups=[]
    facts={}
    unit=(vec(0,0,0),vec(1,0,0),vec(0,1,0))
    q=vec(F(1,4),F(1,8),F(1,2))
    world_q=vec(F(33,2),F(-127,16),F(9,2))
    model=lambda p:vec(2*p[0]+16,p[1]/2-8,4-p[2])
    wunit=transform([unit],model)[0]
    local_hit=wire(0,triangle_candidate(unit,q))
    world_hit=wire(0,triangle_candidate(wunit,world_q))
    assert local_hit==["0","3f000000","3e800000,3e000000,00000000","3f200000,3e800000,3e000000"]
    assert triangle_candidate(unit,q)[0]==triangle_candidate(wunit,world_q)[0]==F(1,4)

    # An independent all-panel bound proof. Both indexed triangles in each
    # square have the same AABB. The first actual answer is strictly nearer
    # than every other panel even at the wide original cutoff.
    far_min={}
    for route,fn,point,miss in (
        ("local",lambda v:v,q,vec(-1,-1,F(1,2))),
        ("world",model,world_q,vec(14,F(-17,2),F(9,2)))):
        survivors=0; rejected=[]; miss_survivors=0
        for y in range(128):
            for x in range(128):
                corners=tuple(fn(vec(4*x+i,4*y+j,0)) for i,j in ((0,0),(1,0),(0,1),(1,1)))
                box=box_vertices([corners])
                low=represented_lower(box,point)
                survivors+=2*int(low<=expand(0.25))
                if x or y:
                    rejected.append(exact_box_square(box,point))
                    assert low>expand(0.25)
                miss_survivors+=2*int(represented_lower(box,miss)<=expand(0.0625))
        assert survivors==2 and miss_survivors==0 and len(rejected)==16383
        far_min[route]=str(min(rejected))
    assert far_min=={"local":"229/16","world":"1025/256"}
    facts["lattice"]=dict(panels=16384,vertices=65536,indices=98304,triangles=32768,
        exactMinRejected=far_min,sixOldDistances=32768,finiteAndBestEvaluations=[2,2],missEvaluations=[0,0],
        noTimingClaim=True)
    groups.extend([
        group("r99_lattice_local_finite_radius",[out("lattice_local_finite",32768,2,local_hit)]),
        group("r99_lattice_world_finite_radius",[out("lattice_world_finite",32768,2,world_hit)]),
        group("r99_lattice_local_and_world_miss",[
            out("lattice_local_miss",32768,0,None),out("lattice_world_miss",32768,0,None)]),
        group("r99_lattice_local_best_cap",[out("lattice_local_wide",32768,2,local_hit)]),
        group("r99_lattice_world_best_cap",[out("lattice_world_wide",32768,2,world_hit)]),
    ])

    diagonal=(vec(F(5,8),F(5,8),F(1,2)),vec(F(7,8),F(5,8),F(1,2)),vec(F(5,8),F(7,8),F(1,2)))
    dq=vec(F(1,4),F(1,4),F(1,2))
    tris=[unit,diagonal]
    assert triangle_candidate(diagonal,dq)[0]==F(9,32)
    assert exact_box_square(box_vertices([diagonal]),dq)==F(9,32)
    facts["diagonal"]={
        "nearExact":str(triangle_candidate(unit,dq)[0]),
        "farExact":str(triangle_candidate(diagonal,dq)[0]),
        "nearLowerBinary64":f64_word(represented_lower(box_vertices([unit]),dq)),
        "farLowerBinary64":f64_word(represented_lower(box_vertices([diagonal]),dq)),
        "expandedLimitBinary64":f64_word(expand(0.25))}
    def row(label,ts,p,r,signed=(),mode="linear"):
        return out(label,*expected_query(ts,p,F(r),signed,mode))
    groups.append(group("r99_diagonal_bound_and_bvh_leaf",[
        row("diagonal_local",tris,dq,F(1,2)),row("diagonal_world",tris,dq,F(1,2)),
        row("diagonal_bvh_leaf",tris,dq,F(1,2),mode="leaf")]))
    groups.append(group("r99_diagonal_best_and_later_nearer",[
        row("diagonal_local_wide",tris,dq,4),row("diagonal_world_wide",tris,dq,4),
        row("later_nearer_local",list(reversed(tris)),dq,4),row("later_nearer_world",list(reversed(tris)),dq,4)]))

    origin=vec(0,0,0)
    d=f32_value("39800000")
    point=(vec(0,0,d),)*3
    two=f32_value("397ffffe")
    one=f32_value("397fffff")
    above=f32_value("39800001")
    b=represented_lower(box_vertices([point]),origin)
    assert b>expand(float(two*two)) and b>float(one*one) and b<expand(float(one*one))
    facts["cutoffWords"]={word:f64_word(expand(float(f32_value(word)**2)))for word in ("397ffffe","397fffff","39800000","39800001")}
    facts["cutoffWords"]["lower"]=f64_word(b)
    groups.append(group("r99_two_ulp_cutoff_proven_miss",[
        row("two_ulp_local",[point],origin,two),row("two_ulp_world",[point],origin,two),
        row("two_ulp_bvh_existing",[point],origin,two,mode="leaf")]))

    h,u=F(2**120),F(2**97)
    near=(vec(h,h,0),vec(h+4*u,h,0),vec(h,h+4*u,0))
    far=(vec(h+8*u,h+8*u,0),vec(h+12*u,h+8*u,0),vec(h+8*u,h+12*u,0))
    hugeq=vec(h+u,h+u,u);huge=[near,far]
    assert triangle_candidate(near,hugeq)[0]==u*u and triangle_candidate(far,hugeq)[0]==99*u*u
    assert f32_word(hugeq[0])=="7b800001" and f32_word(u)=="70000000"
    facts["huge"]={"nearRatio":"1","farRatio":"99","lowerNear":f64_word(represented_lower(box_vertices([near]),hugeq)),
                   "lowerFar":f64_word(represented_lower(box_vertices([far]),hugeq))}
    groups.append(group("r99_extreme_local_and_world_bounds",[
        row("extreme_local",huge,hugeq,u),row("extreme_world",huge,hugeq,u)]))

    halfpoint=(vec(0,0,F(1,2)),)*3
    low=represented_lower(box_vertices([halfpoint]),origin)
    eq=low-MARGIN;below=math.nextafter(eq, -math.inf)
    assert expand(eq)==low and expand(below)<low
    boundrows=[f"R99_BOUND strict_equal {f64_word(low)} {f64_word(expand(eq))}",
               f"R99_BOUND strict_below {f64_word(low)} {f64_word(expand(below))}"]
    groups.append(group("r99_private_strict_padded_boundary",[
        out("private_equal",1,1,None),out("private_below",1,0,None)],boundrows))
    small=(vec(0,0,F(1,2**26)),)*3
    assert 0<represented_lower(box_vertices([small]),origin)<MARGIN
    groups.append(group("r99_padded_allowance_retains_projections",[
        row("one_ulp_lower_local",[point],origin,one),row("one_ulp_lower_world",[point],origin,one),
        row("one_ulp_lower_bvh",[point],origin,one,mode="leaf"),
        row("cutoff_exact_local",[point],origin,d),row("cutoff_exact_world",[point],origin,d),
        row("cutoff_upper_local",[point],origin,above),row("zero_pad_local",[small],origin,0),
        row("zero_pad_world",[small],origin,0),row("zero_pad_bvh",[small],origin,0,mode="leaf")]))
    groups.append(group("r99_private_nonfinite_controls",[
        out("private_infinite",1,1,wire(0,triangle_candidate(halfpoint,origin))),out("private_nan",1,1,None)]))

    tiny=(origin,vec(4*U,U,0),vec(4*U,U,0))
    farther=(vec(U,U,0),)*3
    tinyq=vec(U,0,0);c=triangle_candidate(tiny,tinyq)
    assert c[0]==U*U/17 and 0<c[0]<(U/2)**2 and triangle_candidate(farther,tinyq)[0]==U*U
    assert c[1]==vec(16*U/17,4*U/17,0)
    facts["tinyInternalNearest"]="positive squared distance u^2/17 < (u/2)^2; farther public-representable u is never selected"
    rows=[]
    for name,ts in (("first",[tiny,farther]),("reversed",[farther,tiny])):
        for route in ("local","world","bvh"):
            rows.append(row(f"tiny_{name}_{route}",ts,tinyq,U,mode="leaf" if route=="bvh"else"linear"))
    groups.append(group("r99_internal_unrepresentable_nearest_stays_none",rows))

    preflight=[(vec(0,2,0),vec(0,2,1),vec(0,3,0))]
    p=vec(0,F(9,4),F(1,4));expected=wire(0,triangle_candidate(preflight[0],p))
    assert triangle_candidate(preflight[0],p)[0]==0
    k=2**127
    assert k*2==2**128>F(f32_value("7f7fffff"))
    facts["preflight"]={"wideRowExactValidX":0,"lateReferencedUnrepresentableX":str(k*2),"beforeAnyProjection":True}
    groups.append(group("r99_world_complete_referenced_preflight",[
        out("preflight_wide_valid",1,1,expected),out("preflight_wide_unused",1,1,expected),
        out("preflight_wide_invalid_late",0,0,None)]))

    tie=[unit,tuple(reversed(unit))]
    rows=[row("tie_local",tie,q,F(1,2)),row("tie_world",tie,q,F(1,2)),
          row("tie_bvh",tie,q,F(1,2),mode="leaf")]
    for i,order in enumerate(((0,1,2),(0,2,1),(1,0,2),(1,2,0),(2,0,1),(2,1,0))):
        ts=[tuple(unit[j]for j in order)]
        for route in ("local","world"):
            rows.append(row(f"winding_{i}_{route}",ts,q,F(1,2)))
    outside=vec(F(3,4),F(3,4),0)
    for route in ("local","world","bvh"):
        rows.append(row(f"empty_aabb_{route}",[unit],outside,0,mode="leaf" if route=="bvh"else"linear"))
    groups.append(group("r99_ties_winding_and_aabb_empty_corner",rows))

    segment=(origin,origin,vec(0,1,0));collapsed=(origin,)*3
    p=vec(0,F(1,4),0)
    shear=transform([unit],lambda p:vec(p[0]+2*p[1],p[1],p[2]))
    rot=transform([unit],lambda p:vec(8+p[1],-3+4*p[0],1+2*p[2]))
    groups.append(group("r99_singular_signed_zero_and_affine_controls",[
        row("collapsed_segment",[segment],p,0,signed=(2,)),
        row("collapsed_point",[collapsed],origin,0,signed=(0,2)),
        row("on_surface_signed_zero",[unit],vec(F(1,4),F(1,4),0),0,signed=(2,)),
        row("affine_shear",shear,vec(F(3,4),F(1,4),F(1,2)),F(1,2)),
        row("affine_rotation_reflection",rot,vec(F(33,4),-2,F(3,2)),F(1,2))]))
    rows=[]
    for i in range(5):
        rows.extend(out(f"invalid_{i}_{route}",0,0,None)for route in ("local","world","bvh"))
    for i in range(3):
        rows.extend(out(f"topology_{i}_{route}",0,0,None)for route in ("local","world","bvh"))
    rows.extend([out("invalid_projective",0,0,None),out("invalid_nonfinite_model",0,0,None)])
    groups.append(group("r99_invalid_domains_and_topology_no_projection",rows))
    all_rows=[r for g in groups for r in g["rows"]]
    assert len(groups)==17 and len(all_rows)==89 and len({r["label"]for r in all_rows})==89
    assert sum(g["oldStatus"]=="red"for g in groups)==10
    assert sum(r["old"]!=r["required"]for r in all_rows)==16
    return dict(schema="tria-r99-closest-surface-pruning-independent-oracle-v1",
        groups=groups,facts=facts,summary={"oldRedGroups":10,"healthyGroups":7,"rows":89,"changedWorkRows":16,"unchangedWorkRows":73,"boundRows":2},
        scope="Exact conditional work count and public geometry only; all real native observations mandatory, no timing or overall performance claim.")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",type=pathlib.Path)
    args=parser.parse_args()
    encoded=(json.dumps(make(),indent=2,sort_keys=True)+"\n").encode()
    if args.check:
        assert args.check.read_bytes()==encoded
        print("R99_ORACLE_PURE_PASS 17 89 16 73")
    else:
        print(encoded.decode(),end="")


if __name__=="__main__":
    main()
