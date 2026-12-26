#!/usr/bin/env python3
"""Strict R60 corrected native desired runtime oracle; legacy raw oracle separate."""
import argparse
import hashlib
import json
import math
import re
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--log", type=Path, required=True)
parser.add_argument("--exit", type=Path, required=True)
parser.add_argument("--receipt", type=Path, required=True)
args = parser.parse_args()
assert args.exit.read_text().strip() == "0", "desired runtime must exit zero"
log = args.log.read_text()
assert len(re.findall(r"test result: ok\. 6 passed; 0 failed; 0 ignored;", log)) == 1, "exact desired test count"
names = [
    "bounded_world_radius_picks_raw_line_and_point_source_identity",
    "parallel_collinear_zero_length_and_equal_distance_ties_are_deterministic",
    "world_radius_uses_represented_nonuniform_model_and_raw_pose",
    "radius_query_ignores_alpha_but_retains_topology_and_layer_scope",
    "near_parallel_nonaxis_and_invalid_settings_controls",
    "exact_rational_zero_crossing_and_shifted_line",
]
for name in names:
    assert len(re.findall(r"test " + name + r"(?: \.\.\. | .*? )ok", log)) == 1 or (
        name in log and len(re.findall(r"(?m)^test " + name + r"\s", log)) == 1
    ), name
# libtest may prefix a marker with a test name; parse the marker itself.
rows = re.findall(r"R60_RAW_RAY_(RESULT|NONAXIS|INVALID|RATIONAL) ([^\r\n]+)", log)
by = {}
for kind, row in rows:
    by.setdefault(kind, []).append(row)
assert {k: len(v) for k, v in by.items()} == {"RESULT": 30, "NONAXIS": 6, "INVALID": 1, "RATIONAL": 14}
def named(kind):
    out = {}
    for row in by[kind]:
        name, value = row.split(" ", 1)
        assert name not in out, ("duplicate", kind, name)
        out[name] = value
    return out

# Expected independent dyadic geometry and its original index/UV identity.
def line(draw, seg, ids, xyz, uv, t, sep, u):
    return (draw, f"Line {{ segment: {seg}, vertices: [{ids[0]}, {ids[1]}] }}", xyz, uv, t, sep, u)
def point(draw, occ, vertex, xyz, uv, t, sep):
    return (draw, f"Point {{ occurrence: {occ}, vertex: {vertex} }}", xyz, uv, t, sep, None)
def common_line(t, sep):
    return line(0, 1, (2, 0), (0., .125, .375), (.5, .5), t, sep, .5)
def common_point(t, sep):
    return point(1, 1, 1, (.125, 0., .25), (.375, .625), t, sep)
diag = math.sqrt(2) * .125
expected = {
    "radius-boundary": common_point(.25, .125),
    "radius-one-ulp-below": None,
    "unindexed-raw-point": None,
    "unindexed-raw-line-vertex": None,
    "line-exact-zero-radius": common_line(.375, 0.),
    "point-exact-zero-radius": common_point(.25, 0.),
    "closed-zero-length-interval": common_line(.375, .125),
    "near-cap-inclusive": common_line(.5, diag),
    "near-cap-reject": None,
    "far-cap-inclusive": common_point(.125, diag),
    "far-cap-reject": None,
    "collinear-zero-radius": line(0, 0, (0, 1), (0., 0., .25), (.125, .25), .25, 0., 0.),
    "zero-length-line-first-draw": line(0, 0, (1, 0), (.125, 0., .25), (.625, .75), .25, .125, 0.),
    "duplicate-point-first-draw": point(0, 0, 0, (.0625, 0., .25), (.125, .25), .25, .0625),
    "nonuniform-world-radius": line(0, 0, (0, 1), (0., .125, .375), (.5, .5), .375, .125, .5),
    "nonuniform-radius-one-ulp-below": None,
    "raw-point-pose": point(0, 0, 0, (.125, 0., .25), (.375, .625), .25, .125),
    "geometric-alpha-layer-styled-shadow-triangle-scope": common_point(.25, .125),
    "off-viewport-retained-raw-point": point(1, 0, 0, (-2., 0., .25), (0., 0.), .25, 0.),
    "near-parallel-interior": line(0, 0, (0, 1), (0., 0., .5), (.5, .5), .5, 0., .5),
    "behind-outside-radius": None,
    "origin-cap-inclusive": point(0, 0, 0, (0., 0., -.125), (.5, .5), 0., .125),
}
for rev in (False, True):
    n = "reverse" if rev else "forward"
    ids = (1, 0) if rev else (0, 1)
    expected["parallel-" + n] = line(0, 0, ids, (.125, 0., .25), (.125, .25), .25, .125, float(rev))
    expected["parallel-near-" + n] = line(0, 0, ids, (.125, 0., .5), (.375, .5), .5, .125, .5)
for n, y, z in [("rest", 0., .25), ("morph", .125, .25), ("skin", 0., .375), ("pose", .125, .375)]:
    expected["raw-line-" + n] = line(0, 0, (0, 1), (0., y, z), (.5, .5), z, y, .5)

fnum = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
result = named("RESULT")
assert result.keys() == expected.keys(), (result.keys() ^ expected.keys())
for name, oracle in expected.items():
    actual = result[name]
    if oracle is None:
        assert actual == "miss=1", name
        continue
    pattern = (r"draw=(\d+) primitive=(Line \{.*?\}|Point \{.*?\}) world=Vec3 \{ x: (" + fnum
        + r"), y: (" + fnum + r"), z: (" + fnum + r") \} uv=\[(" + fnum + r"), (" + fnum
        + r")\] ray_distance=(" + fnum + r") separation=(" + fnum + r") fraction=(None|Some\((" + fnum + r")\))")
    m = re.fullmatch(pattern, actual)
    assert m, (name, actual)
    draw, primitive, x, y, z, a, b, t, sep, frac, amount = m.groups()
    edraw, eprimitive, xyz, uv, et, esep, ef = oracle
    assert int(draw) == edraw and primitive == eprimitive, name
    assert tuple(map(float, (x, y, z))) == xyz and tuple(map(float, (a, b))) == uv, name
    assert abs(float(t) - et) <= 1e-12 and abs(float(sep) - esep) <= 1e-12, name
    assert (None if frac == "None" else float(amount)) == ef, name

# Independent exact represented direction and one-ULP perpendicular distance.
d_x, d_z = 0.6000000238418579, 0.800000011920929
off_x = 0.6000000834465027
length = math.hypot(d_x, d_z)
off_sep = (off_x - d_x) * d_z / length
off_t = (off_x * d_x + d_z * d_z) / length
# The one-ulp-off name repeats for two distinct radii; use full key instead.
nonaxis = {}
for row in by["NONAXIS"]:
    m = re.fullmatch(r"(\S+) radius=(0|1e-7) (.*)", row)
    assert m, row
    k = (m[1], m[2])
    assert k not in nonaxis, k
    nonaxis[k] = m[3]
assert len(nonaxis) == 6
for topo in ("line", "point"):
    for name, radius, token, t, sep in [
        ("exact", "0", "exact_hit", length, 0.),
        ("one-ulp-off", "0", "miss", None, None),
        ("one-ulp-off", "1e-7", "positive_hit", off_t, off_sep),
    ]:
        value = nonaxis[(name + "-" + topo, radius)]
        if t is None:
            assert value == "miss=1", value
        else:
            m = re.fullmatch(token + r"=1 ray_distance=(" + fnum + r") separation=(" + fnum + r")", value)
            assert m and abs(float(m[1]) - t) < 2e-14, value
            assert (float(m[2]) == 0.0 if sep == 0.0 else abs(float(m[2]) - sep) < 2e-15 and float(m[2]) > 0), value
assert by["INVALID"] == ["settings=8 zero_closed_valid=1 camera=1"]
rational = named("RATIONAL")
assert rational.keys() == {n + "-" + d for n in ("cross", "closed-cap", "translated", "one-ulp-off", "one-ulp-positive", "endpoint-zero", "endpoint-inclusive") for d in ("forward", "reverse")}
for name, value in rational.items():
    if name.startswith(("one-ulp-off", "endpoint-zero")):
        assert value == "miss=1", name
        continue
    m = re.fullmatch(r"hit=1 distance=(" + fnum + r") separation=(" + fnum + r") fraction=(" + fnum + r") x=(" + fnum + r")", value)
    assert m and float(m[1]) == 2.0, (name, value)
    if name.startswith("endpoint-inclusive"):
        assert float(m[2]) == 1.0 and float(m[4]) == 1.0, name
        assert float(m[3]) == (0.0 if name.endswith("reverse") else 1.0), name
        continue
    fraction = (48.0 if name.endswith("reverse") else 1.0) / 49.0
    assert abs(float(m[3]) - fraction) < 1e-15, name
    if name.startswith("one-ulp-positive"):
        assert float(m[2]) > 0 and abs(float(m[2]) - 2**-23) < 2e-15 and abs(float(m[4])) < 1e-12, name
    else:
        assert float(m[2]) == 0.0 and float(m[4]) == 0.0, name
receipt = {
    "schema": "tria-r60-raw-world-radius-corrected-independent-v1",
    "tests": 6,
    "result": {"hit": 23, "miss": 7},
    "nonaxis": {"hit": 4, "miss": 2},
    "invalid": 1,
    "rational": {"hit": 10, "miss": 4},
    "markers": 51,
    "marker_sha256": hashlib.sha256("\n".join(sorted("R60_RAW_RAY_" + k + " " + v for k, v in rows)).encode()).hexdigest(),
    "log_sha256": hashlib.sha256(args.log.read_bytes()).hexdigest(),
    "actual_exit": 0,
}
args.receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
print(json.dumps(receipt, sort_keys=True))
