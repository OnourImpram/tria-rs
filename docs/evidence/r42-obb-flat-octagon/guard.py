"""Independent R42 centered OBB-face manifold guard (offline, not a solver)."""
import hashlib
import itertools
import json
import math
import re
import struct
import sys
from pathlib import Path

TEST = "flat_octagon_contact_support_remains_centered"
GEOM_TOL = 3e-4
RESPONSE_TOL = 2e-3
DT = 1.0 / 64.0
CASES = {
    "candidate": (1.75, 1.0, 0.0, False, False, True),
    "aligned": (1.75, 1.0, 0.0, False, False, False),
    "half_turn": (1.75, 1.0, 0.0, False, False, False),
    "contained": (1.75, 0.5, 0.0, False, False, False),
    "clear": (2.25, 1.0, 0.0, False, False, False),
    "sensor": (1.75, 1.0, 0.0, True, False, False),
    "fixed": (1.75, 1.0, 0.0, False, True, False),
    "tilted_positive": (1.75, 1.0, 0.125, False, False, False),
    "tilted_negative": (1.75, 1.0, -0.125, False, False, False),
}
OFFSETS = {"origin": (0.0, 0.0), "positive": (4.0, -3.0), "negative": (-4.0, 3.0)}
KEYS = [
    (case, yaw, offset, reverse)
    for case in CASES
    for yaw in ([0] if case == "aligned" else [180] if case == "half_turn" else [-45, 45])
    for offset in OFFSETS
    for reverse in (False, True)
]
FIELDS = {
    "case", "yaw", "offset", "reverse", "actor_id", "fixed_id", "q", "initial",
    "end_pose", "contacts", "triggers", "oracle_vertices", "normal", "points",
    "depths", "margin", "one_side", "position", "velocity", "angular", "state", "fault",
}
STABLE_FIELDS = [
    "case", "yaw", "offset", "reverse", "actor_id", "fixed_id", "q", "initial",
    "end_pose", "contacts", "triggers", "oracle_vertices", "normal", "depths", "state",
]


def need(ok, label):
    if not ok:
        raise ValueError(label)


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def vec(value, n):
    need(type(value) is list and len(value) == n
         and all(type(x) in (int, float) and math.isfinite(x) for x in value), "finite vector")
    return [f32(x) for x in value]


def dist(a, b):
    return math.dist(a, b)


def close(a, b, tol=GEOM_TOL):
    return math.isfinite(a) and math.isfinite(b) and abs(a - b) <= tol


def q_expected(yaw, tilt):
    y = math.radians(yaw) * 0.5
    t = tilt * 0.5
    a, b, c, d = math.cos(t), math.sin(t), math.cos(y), math.sin(y)
    return [a * c, b * c, a * d, b * d]


def q_axes(q):
    length = math.hypot(*q)
    need(close(length, 1.0, 2e-6), "normalized authored rotation")
    w, x, y, z = [v / length for v in q]
    return [
        [1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)],
        [2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)],
        [2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)],
    ]


def polygon(basis, half, center_y):
    # Pairwise intersections of independent analytic half-plane boundaries,
    # never framebuffer/solver polygon order or its clipping traversal.
    planes = [(1., 0., 1.), (-1., 0., 1.), (0., 1., 1.), (0., -1., 1.)]
    for i, sign in itertools.product((0, 2), (-1., 1.)):
        x, y, z = basis[i]
        planes.append((sign * x, sign * z, half + sign * y * (center_y - 1.)))
    vertices = []
    for (a, b, d), (e, f, g) in itertools.combinations(planes, 2):
        determinant = a * f - b * e
        if abs(determinant) < 1e-12:
            continue
        p = [(d * f - b * g) / determinant, (a * g - d * e) / determinant]
        if (all(x * p[0] + z * p[1] <= c + 1e-9 for x, z, c in planes)
                and not any(dist(p, q) < 1e-7 for q in vertices)):
            vertices.append(p)
    return vertices


def penetration(p, axis, center_y):
    return 1. + axis[0] * p[0] + axis[1] * (1. - center_y) + axis[2] * p[1]


def margins(points):
    sx = sum(p[0] for p in points)
    sz = sum(p[1] for p in points)
    cx, cz = sx / len(points), sz / len(points)
    ordered = sorted(points, key=lambda p: math.atan2(p[1] - cz, p[0] - cx))
    hull_margin = min(
        ((b[1] - a[1]) * a[0] - (b[0] - a[0]) * a[1]) / dist(a, b)
        for a, b in zip(ordered, ordered[1:] + ordered[:1])
    )
    length = math.hypot(sx, sz)
    side = min((p[0] * sx + p[1] * sz) / length for p in points) if length >= 1e-12 else 0.
    return hull_margin, side


def hash_rows(rows):
    return hashlib.sha256((json.dumps(rows, sort_keys=True, indent=2) + "\n").encode()).hexdigest()


def strict_pairs(pairs):
    obj = {}
    for k, v in pairs:
        need(k not in obj, "duplicate JSON key")
        obj[k] = v
    return obj


def label(key):
    case, yaw, offset, reverse = key
    return f"{case}:{yaw}:{offset}:{str(reverse).lower()}"


def flat_position(cy, depth, rows):
    value = f32(cy)
    correction = f32(max(f32(depth - f32(0.005)), 0.) * f32(0.2))
    for _ in range(rows):
        value = f32(value + correction)
    return value


def check_row(row, key):
    need(type(row) is dict and set(row) == FIELDS, "exact row fields")
    case, yaw, offset, reverse = key
    need((row["case"], row["yaw"], row["offset"], row["reverse"]) == key
         and type(row["yaw"]) is int and type(row["reverse"]) is bool, "exact ordered row roles")
    need(type(row["actor_id"]) is int and type(row["fixed_id"]) is int
         and (row["actor_id"], row["fixed_id"]) == ((1, 0) if reverse else (0, 1)), "body ordering")
    need(row["state"] is True and type(row["fault"]) is bool, "native state guard marker")
    y, half, tilt, sensor, fixed, candidate = CASES[case]
    x, z = OFFSETS[offset]
    q = vec(row["q"], 4)
    need(dist(q, q_expected(yaw, tilt)) < 2e-6, "authored yaw/tilt quaternion")
    basis = q_axes(q)
    initial = vec(row["initial"], 3)
    end = vec(row["end_pose"], 3)
    cy = f32(y - (0. if fixed else DT))
    need(initial == [x, y, z] and end == [x, cy, z], "exact independent end pose")
    poly = polygon(basis, half, cy)
    expected_vertices = 4 if case in ("aligned", "half_turn", "contained") else 8
    need(len(poly) == expected_vertices, "independent polygon inventory")
    no_solid = sensor or fixed or case == "clear"
    count = 0 if no_solid else 4
    need(type(row["contacts"]) is int and row["contacts"] == count
         and type(row["triggers"]) is int and row["triggers"] == int(sensor)
         and type(row["oracle_vertices"]) is int and row["oracle_vertices"] == expected_vertices,
         "actual contact/trigger/polygon inventory")
    normal = vec(row["normal"], 3)
    position = vec(row["position"], 3)
    velocity = vec(row["velocity"], 3)
    angular = vec(row["angular"], 3)
    omega = math.hypot(*angular)
    need(type(row["points"]) is list and len(row["points"]) == count
         and type(row["depths"]) is list and len(row["depths"]) == count, "contact witness inventory")
    pts = [vec(p, 3) for p in row["points"]]
    depth = vec(row["depths"], count)
    need(type(row["margin"]) in (int, float) and math.isfinite(row["margin"])
         and type(row["one_side"]) in (int, float) and math.isfinite(row["one_side"]), "finite support metrics")
    if no_solid:
        expected_velocity = [0., 0., 0.] if fixed else [0., -1., 0.]
        need(normal == [0., 0., 0.] and position == end and velocity == expected_velocity
             and angular == [0., 0., 0.] and row["margin"] == row["one_side"] == 0.
             and not row["fault"], "filtered/clear/fixed state")
        return
    actual_vertices = []
    for p, d in zip(pts, depth):
        need(d > 0., "positive overlap depth")
        if tilt == 0.:
            need(normal == [0., 1., 0.] and d == f32(2. - cy)
                 and close(p[1], cy * .5), "exact coplanar normal/depth and projected midpoint")
            witness = [p[0] - x, p[2] - z]
        else:
            need(dist(normal, basis[1]) < GEOM_TOL, "tilted reference normal")
            incident = [v + n * d * .5 for v, n in zip(p, normal)]
            need(close(incident[1], 1.), "tilted fixed face recovered witness")
            witness = [incident[0] - x, incident[2] - z]
            need(close(d, penetration(witness, basis[1], cy)), "tilted analytic penetration")
        need(any(dist(witness, q) < GEOM_TOL for q in poly)
             and not any(dist(witness, q) < GEOM_TOL for q in actual_vertices),
             "distinct true intersection vertices")
        actual_vertices.append(witness)
    if tilt != 0.:
        expected = sorted((penetration(p, basis[1], cy) for p in poly), reverse=True)
        need(expected[0] - expected[3] > .05
             and all(close(a, b) for a, b in zip(depth, expected)), "unchanged deepest nonflat contacts")
        need(math.hypot(*velocity) < 2. and omega < 2. and row["margin"] == row["one_side"] == 0.
             and not row["fault"], "finite nonflat control")
        return
    # All four old stage-5 corrections are equal and cannot eject this box;
    # the relevant fault concerns the contact set / velocity, not R41.
    need(position == [x, flat_position(cy, depth[0], count), z]
         and velocity[0] == velocity[2] == angular[1] == 0., "exact flat position/tangent state")
    hull, side = margins(actual_vertices)
    need(close(hull, row["margin"], 1e-5) and close(side, row["one_side"], 1e-5),
         "independent convex hull and half-space metrics")
    if row["fault"]:
        need(candidate and hull < -.2 and side > .3 and velocity[1] < -.12 and omega > .3,
             "one-sided support and significant actual spurious response")
    else:
        need(hull > .15 and abs(velocity[1]) < RESPONSE_TOL and omega < RESPONSE_TOL,
             "balanced center support and converged vertical/angular response")


def classify(log, rc):
    try:
        return _classify(log, rc)
    except (ValueError, TypeError, KeyError, OverflowError, ZeroDivisionError, struct.error) as error:
        return {"verdict": "inconclusive", "rc": rc, "reason": str(error)}


def _classify(log, rc):
    need(rc in (0, 101) and "NOT RUN" not in log, "unexpected native exit/no runtime")
    need(re.findall(r"(?m)^test (\w+) \.\.\.", log) == [TEST], "exact named test")
    raw = re.findall(r"R42_BOX_FACE_ROW (\{[^\n]+\})$", log, re.M)
    need(len(raw) == len(KEYS) == 96 and log.count("R42_BOX_FACE_ROW ") == 96,
         "missing/extra/malformed row")
    rows = [json.loads(r, object_pairs_hook=strict_pairs) for r in raw]
    controls, candidates, faults, stable = [], [], [], []
    for row, key in zip(rows, KEYS):
        check_row(row, key)
        (candidates if CASES[key[0]][5] else controls).append(row)
        if row["fault"]:
            faults.append(label(key))
        stable.append({k: row[k] for k in STABLE_FIELDS})
    need(len(controls) == 84 and len(candidates) == 12, "exact control/candidate inventory")
    summary = re.findall(r"R42_BOX_FACE_SUMMARY rows=(\d+) controls=(\d+) candidates=(\d+) faults=(\d+)$", log, re.M)
    need(summary == [("96", "84", "12", str(len(faults)))]
         and log.count("R42_BOX_FACE_SUMMARY ") == 1, "exact summary")
    results = re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s\s*$", log)
    if faults:
        need(rc == 101 and faults == [label(key) for key in KEYS if CASES[key[0]][5]],
             "partial or unrelated red")
        need(results == [("FAILED", "0", "1", "0", "0", "0")], "sole intended test failure")
        need(re.findall(r"(?m)^R42_BOX_FACE_UNBALANCED ([^\n]+)$", log) == [",".join(faults)]
             and log.count("panicked at") == 1
             and re.findall(r"(?m)^    (" + TEST + r")$", log) == [TEST], "exact terminal fault list")
        verdict = "confirmed_guarded_red"
    else:
        need(rc == 0 and results == [("ok", "1", "0", "0", "0", "0")]
             and "panicked at" not in log and "R42_BOX_FACE_UNBALANCED " not in log,
             "exact complete no-gap runtime")
        verdict = "confirmed_no_gap"
    return {
        "verdict": verdict,
        "rc": rc,
        "rows": rows,
        "row_count": len(rows),
        "controls": len(controls),
        "candidates": len(candidates),
        "faults": faults,
        "control_rows_sha256": hash_rows(controls),
        "stable_inputs_sha256": hash_rows(stable),
        "rows_sha256": hash_rows(rows),
        "candidate_hull_margin_range": [min(r["margin"] for r in candidates), max(r["margin"] for r in candidates)],
        "candidate_vertical_range": [min(r["velocity"][1] for r in candidates), max(r["velocity"][1] for r in candidates)],
        "candidate_omega_range": [min(math.hypot(*r["angular"]) for r in candidates), max(math.hypot(*r["angular"]) for r in candidates)],
    }


def main(argv):
    if len(argv) != 4:
        raise SystemExit("usage: guard.py LOG ACTUAL_EXIT RECEIPT")
    result = classify(Path(argv[1]).read_bytes().decode("utf-8"), int(argv[2]))
    Path(argv[3]).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("rows", "faults")}, sort_keys=True))
    return 0 if result["verdict"] in ("confirmed_guarded_red", "confirmed_no_gap") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
