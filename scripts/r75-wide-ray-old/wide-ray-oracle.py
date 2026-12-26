#!/usr/bin/env python3
"""Independent Fraction plane/barycentric oracle; this is not a native run."""
import argparse
import json
import pathlib
import struct
from fractions import Fraction as F

FAR = F(1)
NEAR = FAR + F(1, 65536)
BARY = (F(1, 4), F(1, 4), F(1, 2))
DECOYS = (-64, -48, -32, -16, 16, 32, 48, 64)
NORMALS = {"far": (0, 0, 1), "near": (1, 0, 0)}
UVS = {
    "far": ((0, 0), (F(1, 4), 0), (0, F(1, 4))),
    "near": ((F(1, 2), F(1, 4)), (F(3, 4), F(1, 4)), (F(1, 2), F(3, 4))),
}


def f32(v):
    return struct.unpack("!f", struct.pack("!f", float(v)))[0]


def word(v):
    return "00000000" if v == 0 else struct.pack("!f", float(v)).hex()


def words(v):
    return ",".join(map(word, v))


def area(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def triangle(z, x=0, tag="far", reverse=False):
    p = [(F(x - 1), F(-1), F(z)), (F(x + 1), F(-1), F(z)), (F(x), F(1), F(z))]
    uv = list(UVS[tag])
    if reverse:
        p[0], p[1] = p[1], p[0]
        uv[0], uv[1] = uv[1], uv[0]
    return p, uv, NORMALS[tag]


def hit(tri, origin, dz):
    # Direct plane equation, then independent 2D oriented area ratios.
    p, uv, normal = tri
    assert all(v[2] == p[0][2] for v in p) and abs(dz) == 1
    t = (p[0][2] - origin[2]) / dz
    if t < 0:
        return None
    point = (origin[0], origin[1], p[0][2])
    d = area(*p)
    if not d:
        return None
    w = (area(point, p[1], p[2]) / d, area(p[0], point, p[2]) / d, area(p[0], p[1], point) / d)
    if min(w) < 0:
        return None
    assert sum(w) == 1
    assert tuple(sum(w[i] * p[i][j] for i in range(3)) for j in range(3)) == point
    tex = tuple(sum(w[i] * uv[i][j] for i in range(3)) for j in range(2))
    distance = f32(t)
    # Current native public point uses the rounded f32 distance via Ray::at.
    oldp = (origin[0], origin[1], f32(origin[2] + dz * F(distance)))
    return dict(t=t, distance=distance, exact_point=point, old_point=oldp, bary=w, uv=tex, normal=normal)


def marker(kind, label, h, old, ordinal=None):
    out = f"R75 {kind} {label}"
    if ordinal is not None:
        out += f" tri={ordinal}"
    out += f" distance={word(h['distance'])} p={words(h['old_point' if old else 'exact_point'])} bary={words(h['bary'])}"
    if ordinal is not None:
        out += f" normal={words(h['normal'])} uv={words(h['uv'])}"
    return out


def layered(sign, near, near_first, split, reverse):
    tris = [triangle(sign, tag="far", reverse=reverse), triangle(sign * near, tag="near", reverse=reverse)]
    if near_first:
        tris.reverse()
    if split:
        tris.extend(triangle(z, 4, reverse=reverse) for z in DECOYS)
        # For the close layers, the Z median separates original ordinals.
        zsort = sorted(range(len(tris)), key=lambda i: (tris[i][0][0][2], i))
        assert len(zsort) == 10 and ((0 in zsort[:5]) != (1 in zsort[:5]))
    return tris


def mesh_case(label, sign, near, near_first, split, reverse):
    tris = layered(sign, near, near_first, split, reverse)
    o = (F(0), F(0), F(1024 * sign))
    candidates = [(i, h) for i, tri in enumerate(tris) if (h := hit(tri, o, -sign)) is not None]
    assert [i for i, h in candidates] == [0, 1]
    assert all(h["bary"] == BARY for _, h in candidates)
    oldi, oldh = min(candidates, key=lambda pair: (pair[1]["distance"], pair[0]))
    newi, newh = min(candidates, key=lambda pair: (pair[1]["t"], pair[0]))
    return dict(
        label=label,
        old=marker("mesh", label, oldh, True, oldi),
        corrected=marker("mesh", label, newh, False, newi),
        exact_parameters=[str(h["t"]) for i, h in candidates],
        old_selected_ordinal=oldi,
        exact_selected_ordinal=newi,
    )


def direct_case(label, tri, origin, dz):
    h = hit(tri, tuple(map(F, origin)), dz)
    assert h is not None
    return dict(label=label, old=marker("direct", label, h, True), corrected=marker("direct", label, h, False), exact_parameter=str(h["t"]))


def build():
    groups = {}
    groups["r75_widened_direct_point_on_near_layer"] = [
        direct_case(f"{name}-{winding}", triangle(sign * NEAR, reverse=rev), (0, 0, sign * 1024), -sign)
        for sign, name in ((1, "positive"), (-1, "negative"))
        for rev, winding in ((False, "forward"), (True, "reverse"))
    ]
    groups["r75_bruteforce_selects_true_nearer_triangle_before_narrowing"] = [
        mesh_case(f"brute-{name}", sign, NEAR, False, False, sign < 0)
        for sign, name in ((1, "positive"), (-1, "negative"))
    ]
    groups["r75_split_bvh_selects_true_nearer_triangle_before_narrowing"] = [
        mesh_case(f"bvh-{kind}-{name}", sign, NEAR, False, True, sign < 0)
        for sign, name in ((1, "positive"), (-1, "negative"))
        for kind in ("borrowed", "owned")
    ]
    groups["r75_near_first_preserves_selected_attributes_and_true_point"] = [
        mesh_case(f"near-first-{kind}-{name}", sign, NEAR, True, True, sign > 0)
        for sign, name in ((1, "positive"), (-1, "negative"))
        for kind in ("brute", "bvh")
    ]
    groups["r75_healthy_true_ties_and_resolvable_depth"] = [
        mesh_case(f"{label}-{kind}-{name}", sign, z, False, True, sign < 0)
        for sign, name in ((1, "positive"), (-1, "negative"))
        for label, z in (("true-tie", FAR), ("separated", F(9, 8)))
        for kind in ("brute", "bvh")
    ]
    groups["r75_healthy_closed_triangle_contacts"] = [
        direct_case(label, triangle(1), (x, y, 8), -1)
        for label, x, y in (("ordinary", 0, 0), ("edge", 0, -1), ("vertex", -1, -1))
    ]
    control = "R75 controls misses=7 no_triangles=4 generic_id=2 generic_distance=447fc000"
    groups["r75_healthy_misses_and_generic_bounds_callback"] = [dict(label="controls", old=control, corrected=control)]
    red = sorted(name for name, rows in groups.items() if any(r["old"] != r["corrected"] for r in rows))
    assert len(groups) == 7 and len(red) == 4
    assert sum(len(rows) for rows in groups.values()) == 26
    assert sum(r["old"] != r["corrected"] for rows in groups.values() for r in rows) == 14
    assert F(1024) - NEAR == F(67043327, 65536)
    assert f32(F(1024) - NEAR) == f32(F(1024) - FAR) == 1023
    assert word(NEAR) == "3f800080"
    return {
        "classification": "independent_Fraction_plane_barycentric_IEEE_f32_predictions_no_native_runtime",
        "exact_far_parameter": "1023",
        "exact_near_parameter": "67043327/65536",
        "shared_public_distance_word": "447fc000",
        "cases_by_test": groups,
        "predicted_old_failed_tests": red,
        "predicted_old_healthy_tests": sorted(set(groups) - set(red)),
        "marker_rows_per_profile": 26,
        "changed_rows": 14,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=pathlib.Path, required=True)
    a = p.parse_args()
    a.out.write_text(json.dumps(build(), sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main()
