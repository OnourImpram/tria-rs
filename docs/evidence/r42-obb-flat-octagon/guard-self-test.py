"""Synthetic parser boundary checks only: no native physics executed."""
import copy
import json
import math
import runpy
from pathlib import Path


def exercise(g):
    def row(key, red):
        case, yaw, offset, reverse = key
        y, half, tilt, sensor, fixed, candidate = g["CASES"][case]
        x, z = g["OFFSETS"][offset]
        f = g["f32"]
        q = list(map(f, g["q_expected"](yaw, tilt)))
        basis = g["q_axes"](q)
        cy = f(y - (0. if fixed else g["DT"]))
        poly = g["polygon"](basis, half, cy)
        no_solid = sensor or fixed or case == "clear"
        fault = red and candidate
        normal = [0., 0., 0.] if no_solid else list(map(f, basis[1])) if tilt else [0., 1., 0.]
        points, depths = [], []
        margin = one_side = 0.
        end = [x, cy, z]
        velocity = [0., 0., 0.] if fixed else [0., -1., 0.]
        angular = [0., 0., 0.]
        position = end.copy()
        if not no_solid:
            if tilt:
                selected = sorted(poly, key=lambda p: g["penetration"](p, basis[1], cy), reverse=True)[:4]
                for p in selected:
                    d = f(g["penetration"](p, basis[1], cy))
                    v = [p[0] + x, 1., p[1] + z]
                    points.append([f(a - n * d * .5) for a, n in zip(v, normal)])
                    depths.append(d)
                position = [f(a + n * .1) for a, n in zip(end, normal)]
                velocity, angular = [0., -.1, .01], [.03, 0., .02]
            else:
                cyclic = sorted(poly, key=lambda p: math.atan2(p[1], p[0]))
                if candidate:
                    selected = cyclic[:4] if fault else cyclic[::2]
                else:
                    selected = cyclic
                for p in selected:
                    points.append([f(p[0] + x), f(cy / 2.), f(p[1] + z)])
                    depths.append(f(2. - cy))
                margin, one_side = g["margins"]([[p[0] - x, p[2] - z] for p in points])
                position = [x, g["flat_position"](cy, depths[0], 4), z]
                velocity = [0., -.20468 if fault else 0., 0.]
                angular = [0., 0., .49414 if fault else 0.]
        return {
            "case": case, "yaw": yaw, "offset": offset, "reverse": reverse,
            "actor_id": int(reverse), "fixed_id": int(not reverse),
            "q": q, "initial": [x, y, z], "end_pose": end,
            "contacts": len(points), "triggers": int(sensor),
            "oracle_vertices": len(poly), "normal": normal,
            "points": points, "depths": depths, "margin": margin, "one_side": one_side,
            "position": position, "velocity": velocity, "angular": angular,
            "state": True, "fault": fault,
        }

    def synthetic(rows, exit):
        markers = ["test " + g["TEST"] + " ..."]
        markers.extend("R42_BOX_FACE_ROW " + json.dumps(r, separators=(",", ":")) for r in rows)
        faults = [g["label"](key) for row, key in zip(rows, g["KEYS"]) if row["fault"]]
        markers.append(f"R42_BOX_FACE_SUMMARY rows=96 controls=84 candidates=12 faults={len(faults)}")
        if exit == 101:
            markers.extend([
                "thread '" + g["TEST"] + "' panicked at synthetic:1:1:",
                "R42_BOX_FACE_UNBALANCED " + ",".join(faults),
                "FAILED",
                "failures:",
                "",
                "    " + g["TEST"],
                "test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s",
            ])
        else:
            markers.extend([
                "ok",
                "test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s",
            ])
        return "\n".join(markers) + "\n"

    red_rows = [row(k, True) for k in g["KEYS"]]
    green_rows = [row(k, False) for k in g["KEYS"]]
    red, green = synthetic(red_rows, 101), synthetic(green_rows, 0)
    classify = g["classify"]
    r, c = classify(red, 101), classify(green, 0)
    assert r["verdict"] == "confirmed_guarded_red", r
    assert c["verdict"] == "confirmed_no_gap", c
    assert r["control_rows_sha256"] == c["control_rows_sha256"]
    assert r["stable_inputs_sha256"] == c["stable_inputs_sha256"]
    negatives = {}
    def reject(name, log, rc):
        value = classify(log, rc)
        assert value["verdict"] == "inconclusive", (name, value["verdict"])
        negatives[name] = value["reason"]

    def changed(name, index, key, value, baseline=red_rows, rc=101):
        rows = copy.deepcopy(baseline)
        rows[index][key] = value
        reject(name, synthetic(rows, rc), rc)

    first = next(s for s in red.splitlines() if s.startswith("R42_BOX_FACE_ROW "))
    control = next(i for i, r in enumerate(red_rows) if r["case"] == "aligned")
    tilt = next(i for i, r in enumerate(red_rows) if r["case"] == "tilted_positive")
    sensor = next(i for i, r in enumerate(red_rows) if r["case"] == "sensor")
    reject("missing_row", red.replace(first + "\n", "", 1), 101)
    reject("duplicate_row", red + first + "\n", 101)
    reject("duplicate_field", red.replace('{"case":', '{"fault":true,"case":', 1), 101)
    reject("wrong_exit", red, 0)
    reject("wrong_test", red.replace("test " + g["TEST"], "test unrelated", 1), 101)
    reject("wrong_terminal", red.replace("R42_BOX_FACE_UNBALANCED ", "unrelated "), 101)
    reject("unknown_panic", red + "thread 'unrelated' panicked at synthetic:2:1:\n", 101)
    reject("wrong_summary", red.replace("faults=12", "faults=11"), 101)
    changed("wrong_body_role", 0, "actor_id", 1)
    changed("wrong_geometry", 0, "points", [[0., 0., 0.]] * 4)
    changed("wrong_depth", 0, "depths", [.5] * 4)
    changed("wrong_normal", 0, "normal", [0., -1., 0.])
    changed("wrong_margin", 0, "margin", .5)
    changed("artificial_response_absent", 0, "angular", [0., 0., 0.])
    changed("wrong_rotation", 0, "q", [1., 0., 0., 0.])
    changed("control_response", control, "angular", [0., 0., .5])
    changed("sensor_trigger_missing", sensor, "triggers", 0)
    changed("tilted_depth_priority", tilt, "depths", [.05] * 4)
    changed("nonfinite_state", 0, "velocity", [0., float("nan"), 0.])
    changed("false_green_marker", 0, "fault", False)
    changed("wrong_green_response", 0, "angular", [0., 0., .49], green_rows, 0)
    reject("green_wrong_exit", green, 101)
    return {
        "scope": "synthetic parser-only preflight; hypothetical responses, not native results",
        "rows": len(g["KEYS"]),
        "controls": 84,
        "candidates": 12,
        "positive": 2,
        "negative": len(negatives),
        "negative_cases": negatives,
        "synthetic_control_sha256": r["control_rows_sha256"],
        "synthetic_stable_sha256": r["stable_inputs_sha256"],
        "synthetic_red_margin": r["candidate_hull_margin_range"],
        "synthetic_green_margin": c["candidate_hull_margin_range"],
    }


if __name__ == "__main__":
    print(json.dumps(exercise(runpy.run_path(str(Path(__file__).with_name("guard.py")))), indent=2))
