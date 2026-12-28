#!/usr/bin/env python3
"""Independent exact represented-f32 homogeneous-coordinate arithmetic.

This is a pure fixture oracle, not a Tria runtime, compiler, or reference
implementation. Exact rational rows and quotient facts decide the six desired
positives; the old API expression is separately rounded as f32 at each step.
The uncertain and old successful result cases deliberately stay out of a
universal exact-real promise.
"""
import json
import math
import struct
from fractions import Fraction as F
from pathlib import Path
import sys

def finite(v):
    w = int(v, 16)
    sign = -1 if w >> 31 else 1
    exp = (w >> 23) & 255
    mantissa = w & 0x7fffff
    if exp == 255:
        return None
    if exp:
        mantissa |= 1 << 23
    return sign * F(mantissa) * F(2) ** ((exp - 150) if exp else -149)

def f32(x):
    try:
        return struct.unpack(">f", struct.pack(">f", x))[0]
    except OverflowError:
        return math.copysign(math.inf, x)

def fp(v):
    return struct.unpack(">f", bytes.fromhex(v))[0]

def word(x):
    return "7fc00000" if math.isnan(x) else struct.pack(">f", f32(x)).hex()

def rational(x):
    return [str(x.numerator), str(x.denominator)]

def old_expression(m, p):
    a = [*map(fp, p), 1.0]
    mat = list(map(fp, m))
    raw = []
    for r in range(4):
        v = f32(mat[r] * a[0])
        for c in range(1, 4):
            v = f32(v + f32(mat[r + 4*c] * a[c]))
        raw.append(v)
    hit = None
    if raw[3] != 0 and math.isfinite(raw[3]):
        hit = [f32(x/raw[3]) for x in raw[:3]]
        if not all(map(math.isfinite, hit)):
            hit = None
    return [word(x) for x in raw], None if hit is None else [word(x) for x in hit]

def arithmetic(case):
    name, matrix, point = case["name"], case["matrix"], case["point"]
    m, p = list(map(finite, matrix)), list(map(finite, point)) + [F(1)]
    raw, old = old_expression(matrix, point)
    assert raw == case["rawWords"] and old == case["old"], name
    good = all(x is not None for x in m+p)
    affine = (all(x is not None for x in m) and [m[i] for i in (3,7,11,15)] == [0,0,0,1])
    assert affine == case["isAffine"]
    old_bound = old if affine and good else None
    new_bound = case["corrected"] if affine and good else None
    assert old_bound == case["oldBounds"] and new_bound == case["desiredBounds"]
    result = dict(name=name, rawWords=raw, expectedOld=old, expectedDesired=case["corrected"],
                  oldBounds=old_bound, desiredBounds=new_bound, affine=affine, allFinite=good)
    if not good:
        assert name.startswith("nonfinite_") and old is None and case["corrected"] is None
        return result
    terms = [[m[r+4*c] * p[c] for c in range(4)] for r in range(4)]
    exact = [sum(x, F(0)) for x in terms]
    result["terms"] = [[rational(x) for x in row] for row in terms]
    result["rows"] = [rational(x) for x in exact]
    want = case["corrected"]
    if exact[3] == 0:
        assert name == "true_w_zero" and old is None and want is None
        result["quotient"] = None
        return result
    quotient = [x / exact[3] for x in exact[:3]]
    result["quotient"] = [rational(x) for x in quotient]
    if old is None and want is not None:
        assert [finite(x) for x in want] == quotient
        # All four exact represented row sums and their quotients are
        # individually exactly f64 representable for these six dyadic cases.
        assert all(F(float(x)) == x for x in exact + quotient)
        result["exactPositive"] = True
    elif name == "unresolved_row":
        assert exact[3] == F(2)**60 + 1 and F(float(exact[3])) != exact[3] and want is None
        result["secondaryResidual"] = rational(F(1))
    elif name.startswith("unrepresentable_"):
        assert any(abs(x) > finite("7f7fffff") for x in quotient) and want is None
    elif name == "retained_ordinary_f32_loss":
        assert quotient[0] == 1 and old == want and finite(want[0]) == 0
    else:
        assert old == want and [finite(x) for x in want] == quotient, name
    return result

def main():
    doc = json.loads(Path(sys.argv[1]).read_bytes())
    rows = [arithmetic(x) for x in doc["cases"]]
    assert len(rows) == len({x["name"] for x in rows}) == 18
    assert sum(x.get("exactPositive", False) for x in rows) == 6
    assert sum(x["expectedOld"] is not None for x in rows) == 4
    assert sum(x["expectedDesired"] is None for x in rows) == 8
    print(json.dumps(dict(classification="pure_independent_rational_and_rounded_expression_only",
                          source=doc["source"], sourceTree=doc["sourceTree"],
                          runtimeExecuted=False, rows=rows), sort_keys=True, indent=2))

if __name__ == "__main__":
    main()
