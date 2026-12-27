#!/usr/bin/env python3
"""Independent exact authored samples from dyadic ratios, not old transport."""
import argparse, json, struct
from decimal import Decimal as D, localcontext
from pathlib import Path

def word(value):
    return struct.pack(">f", float(value)).hex()

def sample(p, t):
    return {"p": [word(x) for x in p], "t": [word(x) for x in t]}

def circle(x, z):
    with localcontext() as ctx:
        ctx.prec = 100
        x, z = D(x), D(z)
        den = x*x + z*z
        h = den.sqrt()
        return [
            sample((0, 0, 0), (0, 0, 1)),
            sample((2*(1-z/h), 0, 2*x/h), (x, 0, z)),
            sample((4*x*x/den, 0, 4*x*z/den), (2*x*z/den, 0, (z*z-x*x)/den)),
        ]

def oracle():
    eps = D(1)/D(4096)
    tiny = D(1)/D(1073741824)
    cases = {}
    for name, x, z, geometry in [
        ("axis90", 1, 0, False),
        ("mirror90", -1, 0, False),
        ("near90acute", 1, eps, False),
        ("near90obtuse", 1, -eps, False),
        ("near180", eps, -1, True),
        ("near180_wide_dot_rounds", tiny, -1, True),
    ]:
        rows = circle(x,z)
        if name == "mirror90":
            # Reflect the actual forward circle across X, not reverse
            # traversal. Canonical initial zero remains the authored +0.
            rows = circle(1,0)
            for sample_row in rows[1:]:
                for field in ("p","t"):
                    sample_row[field][0] = f"{int(sample_row[field][0],16)^0x80000000:08x}"
        cases[name] = {"samples": rows, "phase":"planar", "oldGeometry":geometry, "oldPhase":False}
    cases["anti"] = {"samples": circle(0,-1), "phase":"antipodal", "oldGeometry":True, "oldPhase":True}
    cases["straight"] = {"samples":[sample((0,0,z),(0,0,1)) for z in (0,1,2)], "phase":"planar", "oldGeometry":True,"oldPhase":True}
    with localcontext() as ctx:
        ctx.prec=100
        root=D(2).sqrt()
        cases["fine"] = {"samples":[
            sample((0,0,0),(0,0,1)),
            sample((2-root,0,root),(1,0,1)),
            sample((2,0,2),(1,0,0)),
            sample((2+root,0,root),(1,0,-1)),
            sample((4,0,0),(-0.0,-0.0,-1)),
        ], "phase":"planar","oldGeometry":True,"oldPhase":True}
    cases["spatial"] = {"samples":[sample((t*t,t*t*t,2*t),(2*t,3*t*t,2)) for t in (D(0),D(".25"),D(".5"),D(".75"),D(1))], "phase":"spatial","oldGeometry":True,"oldPhase":True}
    return {
        "classification":"independent_analytic_authored_samples_not_native_runtime",
        "radiusWord":word(.25),"radialSegments":4,"tolerance":4.0e-6,
        "cases":cases,
        "desired":{"r80_desired_axis90_frame":"axis90","r80_desired_mirror90_frame":"mirror90","r80_desired_near90_acute_frame":"near90acute","r80_desired_near90_obtuse_frame":"near90obtuse","r80_desired_near180_frame":"near180","r80_desired_near180_wide_dot_rounds":"near180_wide_dot_rounds"},
        "prior":{"r80_prior_straight_frame":"straight","r80_prior_fine_circle_frame":"fine","r80_prior_exact_antipodal_sample":"anti","r80_prior_ordinary_spatial_frame":"spatial","r80_prior_typed_denials":"denials"},
        "denials":{**{n:"InvalidPrimitive" for n in ("nan","inf","negative_inf","zero","negative_zero","negative","short","radial")},**{n:"TooManyVertices" for n in ("tubular_budget","radial_budget","product_budget")},"nonfinite_center":"NonFiniteVertex"},
        "official":["axis90","mirror90","near90acute","near90obtuse","near180","near180_wide_dot_rounds","anti"],
    }

if __name__ == "__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    a.out.write_text(json.dumps(oracle(),sort_keys=True,indent=2)+"\n")
