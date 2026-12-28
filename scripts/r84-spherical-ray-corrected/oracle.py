#!/usr/bin/env python3
"""Independent exact represented ray-origin certificate, not an engine run."""
from fractions import Fraction as F
import json
import struct

ONE, ZERO = F(1), F(0)
EPS = F(1, 2**30)
GAP = EPS**2
P = GAP / 2
TESTS = {}
REFERENCE = []
RESIDUALS = {}


def word(x):
    return struct.pack(">f", float(x)).hex()


def vec(x, y=0, z=0):
    return tuple(map(F, (x, y, z)))


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def minus(a, b):
    return tuple(x-y for x, y in zip(a, b))


def raw(body, distance, point, normal):
    return str(body) + ":" + "/".join(map(word, (distance, *point, *normal)))


def join(hits):
    return ",".join(hits) or "-"


def add(test, key, wanted, old):
    roster = TESTS.setdefault(test, {})
    assert key not in roster
    roster[key] = {"corrected": join(wanted), "old": join(old)}


def root_bracket():
    # For perpendicular residual q(t)=(1-t)^2+EPS²-1 is strictly
    # decreasing for [0,1], so exact rational sign brackets its first root.
    q = lambda t: (ONE-t)**2 + GAP - ONE
    lower_f32_neighbor = F.from_float(struct.unpack(">f", bytes.fromhex("20ffffff"))[0])
    wanted = F.from_float(struct.unpack(">f", bytes.fromhex(word(P)))[0])
    bits = int(word(P), 16)
    # Derive the two neighbors from the computed target, not a magic bit.
    prev = F.from_float(struct.unpack(">f", (bits-1).to_bytes(4, "big"))[0])
    following = F.from_float(struct.unpack(">f", (bits+1).to_bytes(4, "big"))[0])
    assert lower_f32_neighbor == prev and wanted == P
    lo, hi = (prev+wanted)/2, (wanted+following)/2
    assert q(lo) > 0 and q(hi) < 0 and q(P) > 0
    assert q(P/2) > 0 and q(GAP) < 0
    return {"rounds_to": word(P), "rational_lower_midpoint": str(lo),
            "rational_upper_midpoint": str(hi), "strict_bound": str(GAP),
            "half_target_misses": True}


def geom(case, sign):
    if case == "orthogonal":
        return vec(0), vec(sign, EPS), vec(sign, EPS), P
    if case == "translated":
        return vec(sign*2**20), vec(sign*(2**20+1), EPS), vec(sign, EPS), P
    if case == "axial":
        return vec(-sign*GAP), vec(sign), vec(sign), GAP
    raise AssertionError(case)


for sign in (1, -1):
    for case in ("orthogonal", "translated", "axial"):
        center, origin, normal, distance = geom(case, sign)
        delta = minus(origin, center)
        c = dot(delta, delta) - ONE
        assert c == (GAP if case != "axial" else 2*GAP+GAP**2) > 0
        # Literal old f64 arithmetic, including original relative
        # subtraction, is separate from exact Fraction classification.
        d64 = tuple(float(o)-float(p) for o, p in zip(origin, center))
        naive_c = sum(v*v for v in d64)-1.0
        assert naive_c == 0.0
        assert dot(delta, vec(sign)) > 0 and dot(delta, vec(0, 0, 1)) == 0
        assert dot(delta, vec(-sign)) < 0
        if case == "axial":
            assert dot(minus(delta, vec(sign*GAP)), minus(delta, vec(sign*GAP))) == ONE
            assert dot(minus(delta, vec(sign*GAP/2)), minus(delta, vec(sign*GAP/2))) > ONE
        RESIDUALS[f"{case}:{sign}"] = {"exact": str(c), "old_f64": naive_c,
            "relative": [str(x) for x in delta], "entry_word": word(distance)}
        # The positive true movement stays within the original f32 rounding
        # cell, including the very large translated origin.
        assert word(origin[0]-sign*GAP) == word(origin[0])
        for shape in ("sphere", "capsule"):
            test = f"r84_{shape}_{case}_origin_is_outside"
            old_hit = raw(0, ZERO, origin, normal)
            good_hit = raw(0, distance, origin, normal)
            for sample, entered in (
                ("away", False), ("away-zero", False), ("sideways", False),
                ("sideways-zero", False), ("toward-zero", False),
                ("toward-short", False), ("toward-bound", True), ("toward-long", True)
            ):
                add(test, f"{case}/{shape}:{sign}/{sample}",
                    [good_hit] if entered else [], [old_hit])
        # Official direct math has no cutoff and distinct inside semantics.
        # Its own represented-double computation can round the exact
        # outside start onto its sphere. This is measured separately; don't
        # use it to define the newly desired result.
        for sample, direction in (
            ("away", vec(sign)), ("sideways", vec(0, 0, 1)), ("toward", vec(-sign))
        ):
            REFERENCE.append({"key": f"{case}:{sign}/{sample}", "category": "represented-residual",
                "center": [float(x) for x in center], "origin": [float(x) for x in origin],
                "direction": [float(x) for x in direction], "point": [float(x) for x in origin],
                "note": "source-predicted direct r188 false boundary; not a Tria oracle"})
    for shape in ("sphere", "capsule"):
        test = "r84_false_zero_does_not_precede_true_plane_contact"
        origin = vec(sign, EPS)
        old_ball = raw(0, ZERO, origin, origin)
        for sample, toward, entered in (
            ("away", False, False), ("away-zero", False, False),
            ("toward-zero", True, False), ("toward-bound", True, True)
        ):
            plane = raw(1, ZERO, origin, vec(sign if toward else -sign))
            add(test, f"mixed/{shape}:{sign}/{sample}",
                [plane, raw(0, P, origin, origin)] if entered else [plane],
                [old_ball, plane])
        test = "r84_true_inside_and_boundary_keep_zero_entry"
        for case, center, origin in (
            ("boundary", vec(0), vec(sign)),
            ("axial-inside", vec(sign*GAP), vec(sign)),
            ("ordinary-inside", vec(0), vec(sign*F(1,2)))
        ):
            c = dot(minus(origin, center), minus(origin, center)) - ONE
            assert c <= 0
            if case == "axial-inside":
                assert c == -2*GAP+GAP**2 < 0
                assert (float(origin[0])-float(center[0]))**2-1.0 == 0.0
            entry = raw(0, ZERO, origin, vec(sign))
            for sample in ("away", "toward", "sideways"):
                add(test, f"{case}/{shape}:{sign}/{sample}", [entry], [entry])
        test = "r84_ordinary_entry_tangency_cutoff_and_nonunit_direction"
        for sample, wanted in (
            ("entry", [raw(0, ONE, vec(sign), vec(sign))]),
            ("entry-short", []), ("away", []), ("sideways", []),
            ("tangent", [raw(0, F(2), vec(0, 1), vec(0, 1))]),
            ("tangent-short", []), ("outside-tangent", [])
        ):
            add(test, f"ordinary/{shape}:{sign}/{sample}", wanted, wanted)
    # Independent genuine r188 comparisons where direct ray semantics overlap.
    for sample, origin, direction, max_distance, point in (
        ("entry", vec(2*sign), vec(-sign), F(1), vec(sign)),
        ("entry-short", vec(2*sign), vec(-sign),
            F.from_float(struct.unpack(">f", bytes.fromhex("3f7fffff"))[0]), None),
        ("away", vec(2*sign), vec(sign), F(3), None),
        ("sideways", vec(2*sign), vec(0, 0, 1), F(3), None),
        ("tangent", vec(2*sign,1), vec(-sign), F(2), vec(0, 1)),
        ("tangent-short", vec(2*sign,1), vec(-sign), F(1), None),
        ("outside-tangent", vec(2*sign,1+F(1,2**23)), vec(-sign), F(3), None),
        ("boundary", vec(sign), vec(sign), ZERO, vec(sign))
    ):
        REFERENCE.append({"key": f"ordinary:{sign}/{sample}", "category": "ordinary-compatible",
            "center": [0, 0, 0], "origin": [float(x) for x in origin],
            "direction": [float(x) for x in direction], "max": float(max_distance),
            "point": None if point is None else [float(x) for x in point]})

test = "r84_shape_center_fallback_invalid_inputs_and_positive_height"
for key, wanted in (
    ("center/sphere:1/center", [raw(0, ZERO, vec(0), vec(0,1))]),
    ("center/capsule:1/center", [raw(0, ZERO, vec(0), vec(1))]),
    ("positive-height/capsule:1/entry", [raw(0, ONE, vec(1,F(1,4)), vec(1))]),
    ("invalid/capsule:1/rotation", [])
):
    add(test, key, wanted, wanted)
TESTS["r84_exact_point_overlap_independent_of_ray_origin"] = {}
OVERLAP = {
    f"{case}/{shape}:{sign}": case in ("axial-inside","boundary")
    for shape in ("sphere","capsule") for sign in (1,-1)
    for case in ("orthogonal","translated","axial","axial-inside","boundary")
}
INVALID = ["zero-direction", "nonfinite-direction", "nonfinite-origin",
           "negative-cutoff", "nonfinite-cutoff"]
RED = sorted(test for test, rows in TESTS.items()
             if any(row["old"] != row["corrected"] for row in rows.values()))
HEALTHY = sorted(set(TESTS)-set(RED))
assert len(RED) == 7 and len(HEALTHY) == 4
assert sum(len(r) for r in TESTS.values()) == 180
assert sum(row["old"] != row["corrected"] for r in TESTS.values() for row in r.values()) == 112
assert len(OVERLAP) == 20 and len(INVALID) == 5
assert len(REFERENCE) == 34
print(json.dumps({"schema": 1, "tests": TESTS, "red": RED, "healthy": HEALTHY,
                  "overlap": OVERLAP, "invalid": INVALID, "residuals": RESIDUALS,
                  "root_bracket": root_bracket(), "reference": REFERENCE},
                 sort_keys=True, indent=2))
