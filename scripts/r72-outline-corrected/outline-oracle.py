#!/usr/bin/env python3
"""Independent exact represented positions and old IEEE f32 face-admission model."""
import argparse
from fractions import Fraction as F
import json, math, struct

def f32(x):
    try:
        return struct.unpack("<f",struct.pack("<f",float(x)))[0]
    except OverflowError:
        return math.copysign(math.inf,x)

def vec(x,y,z=0.0):
    return (float(x),float(y),float(z))

def square(s):
    return [vec(0,0),vec(s,0),vec(s,s),vec(0,s)]

def fold(s):
    return [vec(0,0),vec(s,0),vec(0,s),vec(0,0,s)]

QUAD=[(0,1,2),(0,2,3)]
FOLD=[(0,1,2),(1,0,3)]
SEAM=[vec(-0.0,0.0),vec(1,-0.0),vec(1,1,-0.0),vec(0.0,-0.0),vec(1,1),vec(-0.0,1)]
SLIVER=[vec(0,0),vec(8192,8191),vec(8193,8192),vec(1,1)]

def exact_area(a,b,c):
    p=[tuple(F(x) for x in v) for v in (a,b,c)]
    a,b,c=p
    u=[x-y for x,y in zip(b,a)]
    v=[x-y for x,y in zip(c,a)]
    return (u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])

def old_area(a,b,c):
    u=[f32(x-y) for x,y in zip(b,a)]
    v=[f32(x-y) for x,y in zip(c,a)]
    return tuple(f32(f32(u[i]*v[j])-f32(u[j]*v[i])) for i,j in [(1,2),(2,0),(0,1)])

def bits(p):
    return ",".join(f"{int.from_bytes(struct.pack('<f',x),'little'):08x}" for x in p)

def encode(points,pairs):
    return ";".join(f"{bits(points[a])}>{bits(points[b])}" for a,b in pairs) or "-"

def derive(points,triangles,selection,phase):
    # Independent exact Fraction cross proves represented noncollinearity.
    # IEEE f32 old cross is used *only* for the modeled prior admission;
    # these fixtures have axis-aligned normals where orientation is exact.
    face_rows=[]
    for tri in triangles:
        p=[points[i] for i in tri]
        cross=exact_area(*p)
        old=old_area(*p)
        admitted=any(cross) if phase=="corrected" else all(math.isfinite(x) for x in old) and any(x!=0.0 for x in old)
        if admitted:
            axis=[i for i,x in enumerate(cross) if x]
            assert len(axis)==1, (tri,cross)
            normal=tuple(0 if not x else (1 if x>0 else -1) for x in cross)
            face_rows.append((tri,normal))
    # Fraction keys collapse both signs of zero exactly. Preserve first raw
    # occurrence by explicit pair ordering, and count face incidence.
    edge_rows={}
    for tri,normal in face_rows:
        for a,b in zip(tri,tri[1:]+tri[:1]):
            key=tuple(sorted(tuple(F(x) for x in points[i]) for i in (a,b)))
            edge_rows.setdefault(key,{"pair":(a,b),"normals":[]})["normals"].append(normal)
    wire=[];sharp=[]
    for edge in edge_rows.values():
        pair=edge["pair"];normals=edge["normals"]
        wire.append(pair)
        if len(normals)!=2:
            sharp.append(pair)
            continue
        dot=sum(x*y for x,y in zip(*normals))
        # The exact angles here are safely away from all decision boundaries:
        # 0.02 and 0.5 admit perpendicular/opposed normals; 2.0 admits only
        # opposed normals; pi has threshold -1 so no two-face edge is sharp.
        if (selection=="low" and dot<=0) or (selection=="high" and dot<0):
            sharp.append(pair)
    return wire,sharp

def row(case,points,wire,sharp):
    return f"R72_OUTLINE_ROW case={case} wire={len(wire)} sharp={len(sharp)} wire_bits={encode(points,wire)} sharp_bits={encode(points,sharp)} line_layout=true source_exact=true"

def model():
    specs=[
        ("unit",square(1.0),QUAD,"low"),
        ("seam",SEAM,[(0,1,2),(3,4,5)],"low"),
        ("fold_low",fold(1.0),FOLD,"low"),
        ("fold_high",fold(1.0),FOLD,"high"),
        ("nonmanifold",fold(1.0)+[vec(-0.0,-1,-0.0)],FOLD+[(0,1,4)],"pi"),
        ("degenerate",[vec(0,0),vec(1,0),vec(2,0)],[(0,1,2),(0,0,1)],"low"),
        ("mixed",square(1.0),QUAD+[(0,2,0)],"low"),
        ("empty",[],[],"low"),
        ("sliver",SLIVER,QUAD,"low"),
        ("tiny_square",square(2.0**-80),QUAD,"low"),
        ("tiny_fold",fold(2.0**-80),FOLD,"low"),
        ("huge_square",square(2.0**80),QUAD,"low"),
        ("huge_fold",fold(2.0**80),FOLD,"low"),
    ]
    quad_wire=[(0,1),(1,2),(2,0),(2,3),(3,0)]
    quad_border=[(0,1),(1,2),(2,3),(3,0)]
    fold_wire=[(0,1),(1,2),(2,0),(0,3),(3,1)]
    seam_wire=[(0,1),(1,2),(2,0),(4,5),(5,3)]
    nonmanifold=fold_wire+[(1,4),(4,0)]
    expected={
        "unit":(quad_wire,quad_border),
        "seam":(seam_wire,[(0,1),(1,2),(4,5),(5,3)]),
        "fold_low":(fold_wire,fold_wire),
        "fold_high":(fold_wire,fold_wire[1:]),
        "nonmanifold":(nonmanifold,nonmanifold),
        "degenerate":([],[]),
        "mixed":(quad_wire,quad_border),
        "empty":([],[]),
        "sliver":(quad_wire,quad_border),
        "tiny_square":(quad_wire,quad_border),
        "tiny_fold":(fold_wire,fold_wire),
        "huge_square":(quad_wire,quad_border),
        "huge_fold":(fold_wire,fold_wire),
    }
    cases={}
    for case,points,triangles,selection in specs:
        exact=derive(points,triangles,selection,"corrected")
        assert exact==expected[case],(case,exact,expected[case])
        old=derive(points,triangles,selection,"old")
        wanted_old=exact
        if case=="sliver":
            old_half=[(0,2),(2,3),(3,0)]
            wanted_old=(old_half,old_half)
        elif case.startswith(("tiny_","huge_")):
            wanted_old=([],[])
        assert old==wanted_old,(case,old,wanted_old)
        cases[case]={
            "exact_crosses":[[str(x) for x in exact_area(*(points[i] for i in tri))] for tri in triangles],
            "old_crosses":[[("nan" if math.isnan(x) else "inf" if x>0 else "-inf") if not math.isfinite(x) else str(F(x)) for x in old_area(*(points[i] for i in tri))] for tri in triangles],
            "old":row(case,points,*old),
            "corrected":row(case,points,*exact),
        }
    assert cases["sliver"]["exact_crosses"]==[["0","0","1"],["0","0","1"]]
    assert cases["sliver"]["old_crosses"]==[["0","0","0"],["0","0","1"]]
    assert cases["tiny_square"]["exact_crosses"]==[["0","0",str(F(1,2**160))]]*2
    assert cases["huge_square"]["exact_crosses"]==[["0","0",str(F(2**160))]]*2
    return {"classification":"independent_fraction_and_ieee_f32_model_no_native_runtime","cases":cases,
            "scope":"Exact represented fixture arithmetic, old f32 admission modeled only. Native old runtime must independently fail before product implementation; no broad ideal arithmetic or physics solver claim."}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args()
    with open(a.out,"w") as f:
        json.dump(model(),f,sort_keys=True,indent=2);f.write("\n")
