"""Independent guard for the R41 finite box-plane correction hypothesis.

No solver is executed here. Reconstruct original represented cubic geometry,
ordinary-position correction arithmetic, and the baseline/corrected predicates
from the original native log. Inconclusive anything outside the exact inventory.
"""
import hashlib
import itertools
import json
import math
import re
import struct
import sys
from pathlib import Path

TEST = "box_plane_position_correction_does_not_eject_finite_box"
TOL = 1e-5
CASES = {
    "shallow": (0.25, 0.5, False, False, False),
    "ordinary": (-0.125, 0.5, False, False, False),
    "full_nonover": (-0.75, 0.5, False, False, False),
    "deep_1": (-1.0, 0.5, False, False, True),
    "deep_1_5": (-1.5, 0.5, False, False, True),
    "deep_2": (-2.0, 0.5, False, False, True),
    "clear": (0.75, 0.5, False, False, False),
    "sensor": (-1.5, 0.5, True, False, False),
    "static": (-1.5, 0.5, False, True, False),
    "small": (-0.125, 0.03125, False, False, False),
}
AXES = ("positive_y", "negative_y", "positive_x", "positive_z")
OFFSETS = ("-4", "0", "4")
REVERSE = ("false", "true")
KEYS = list(itertools.product(CASES, AXES, OFFSETS, REVERSE))
NUM = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
ROW = re.compile(
    r"R41_BOX_PLANE_ROW case=(\w+) axis=(\w+) offset=(-4|0|4) reverse=(false|true) "
    r"contacts=(\d+) deepest=(" + NUM + r") shallowest=(" + NUM + r") "
    r"initial=(" + NUM + r") legacy=(" + NUM + r") first=(" + NUM + r") second=(" + NUM + r") "
    r"second_contacts=(\d+) first_triggers=(\d+) second_triggers=(\d+) quiet=true fault=(false|true)$",
    re.M,
)


def need(value, label):
    if not value:
        raise ValueError(label)


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def close(a, b, tolerance=TOL):
    return math.isfinite(a) and math.isfinite(b) and abs(a - b) <= tolerance


def sha_rows(rows):
    return hashlib.sha256((json.dumps(rows, indent=2) + "\n").encode()).hexdigest()


def oracle(key):
    case, axis, offset, reverse = key
    need(axis in AXES and reverse in REVERSE, "invalid oracle role")
    offset = float(offset)
    center, half, sensor, immovable, candidate = CASES[case]
    start = f32(offset + center)
    signed_center = start - offset
    initial = signed_center - half
    depths = []
    if not (sensor or immovable):
        for signed_corner in [signed_center - half, signed_center + half]:
            if signed_corner < 0:
                depths.extend([f32(-signed_corner)] * 4)
    deepest, shallowest = (depths[0], depths[-1]) if depths else (0.0, 0.0)
    legacy_axis = start
    # Positive inverse mass one against the fixed plane; each operation
    # rounds separately as f32, including SLOP and PERCENT constants.
    for d in depths:
        correction = f32(max(f32(d - f32(0.005)), 0.0) * f32(0.2))
        legacy_axis = f32(legacy_axis + correction)
    legacy = (
        -half * f32(0.05) if case == "small" else legacy_axis - offset - half
    )
    deepest_rows = 4.0 * f32(f32(deepest - f32(0.005)) * f32(0.2))
    return {
        "contacts": len(depths),
        "deepest": deepest,
        "shallowest": shallowest,
        "initial": initial,
        "legacy": legacy,
        "half": half,
        "sensor": sensor,
        "immovable": immovable,
        "candidate": candidate,
        "min_progress": deepest_rows,
    }


def classify(log, rc):
    try:
        return _classify(log, rc)
    except (ValueError, TypeError, KeyError, OverflowError, struct.error) as err:
        return {"verdict": "inconclusive", "rc": rc, "reason": str(err)}


def _classify(log, rc):
    need(rc in (0, 101), "unexpected native exit")
    need("NOT RUN" not in log, "explicit not run")
    need(re.findall(r"(?m)^test (\w+) \.\.\.", log) == [TEST], "exact named test")
    records = ROW.findall(log)
    need(len(records) == len(KEYS) == 240 and log.count("R41_BOX_PLANE_ROW ") == 240,
         "missing/extra/malformed row")
    need([r[:4] for r in records] == KEYS, "exact ordered row inventory")
    rows, controls, candidates, faults, stable = [], [], [], [], []
    for r, key in zip(records, KEYS):
        case, axis, offset, reverse = key
        contacts = int(r[4])
        deepest, shallowest, initial, legacy, first, second = map(float, r[5:11])
        second_contacts, first_triggers, second_triggers = map(int, r[11:14])
        fault = r[14] == "true"
        expected = oracle(key)
        need(contacts == expected["contacts"], "original geometric contact count")
        need(close(deepest, expected["deepest"]) and close(shallowest, expected["shallowest"]),
             "geometric penetration histogram extrema")
        need(close(initial, expected["initial"]) and close(legacy, expected["legacy"]),
             "represented coordinate/old arithmetic oracle")
        need(math.isfinite(first) and math.isfinite(second), "nonfinite observed position")
        trigger = 1 if expected["sensor"] else 0
        need(first_triggers == second_triggers == trigger, "sensor/static trigger invariant")
        need(second_contacts in (0, 4, 8), "second geometry contact count")
        if expected["candidate"]:
            need(contacts == 8 and legacy > 0.08, "candidate geometric overshoot premise")
            need(first - initial >= expected["min_progress"] - TOL, "suppressed deepest-row progress")
            if fault:
                need(first > 0.08 and close(first, expected["legacy"]),
                     "unexplained or non-material overshoot")
                need(second_contacts == 0 and close(second, first, 1e-9),
                     "spurious gap did not persist in quiet second step")
                faults.append(":".join(key))
            else:
                need(first <= TOL + 1e-9 and second <= TOL + 1e-9,
                     "non-ejecting correction left unintended air gap")
                need(second >= first - TOL, "second correction reversed normal progress")
        else:
            need(not fault and close(first, expected["legacy"]), "ordinary control changed")
            if expected["sensor"] or expected["immovable"] or case == "clear":
                need(second_contacts == 0 and close(first, initial, 1e-9)
                     and close(second, initial, 1e-9), "quiet filtered/clear control changed")
            else:
                need(second <= TOL and second >= first - TOL, "ordinary/small second step ejected")
        # Independent second-step geometry where the signed distances have
        # unambiguous margins. Near exactly zero retain the integer inventory
        # without overclaiming f32 corner rounding at a grazing boundary.
        if not (expected["sensor"] or expected["immovable"]):
            above = first + 2 * expected["half"]
            if abs(first) > TOL and abs(above) > TOL:
                second_expected = 4 * int(first < 0) + 4 * int(above < 0)
                need(second_contacts == second_expected, "second geometric contact inventory")
        stable.append([case, axis, offset, reverse, r[4], r[5], r[6], r[7], r[8],
                       r[12], r[13]])
        row = {
            "id": ":".join(key),
            "contacts": contacts,
            "deepest": deepest,
            "shallowest": shallowest,
            "initial": initial,
            "legacy": legacy,
            "first": first,
            "second": second,
            "second_contacts": second_contacts,
            "first_triggers": first_triggers,
            "second_triggers": second_triggers,
            "quiet": True,
            "fault": fault,
        }
        rows.append(row)
        (candidates if expected["candidate"] else controls).append(row)
    need(len(controls) == 168 and len(candidates) == 72, "guarded role counts")
    summary = re.findall(
        r"R41_BOX_PLANE_SUMMARY rows=(\d+) controls=(\d+) candidates=(\d+) faults=(\d+)$",
        log, re.M,
    )
    need(summary == [("240", "168", "72", str(len(faults)))]
         and log.count("R41_BOX_PLANE_SUMMARY ") == 1, "summary inventory")
    results = re.findall(
        r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; "
        r"(\d+) measured; (\d+) filtered out; finished in [0-9.]+s\s*$",
        log,
    )
    if faults:
        expected_faults = [":".join(key) for key in KEYS if oracle(key)["candidate"]]
        need(faults == expected_faults and rc == 101, "partial/unexpected baseline fault set")
        need(results == [("FAILED", "0", "1", "0", "0", "0")], "expected exact failing test result")
        panic = re.findall(r"(?m)^R41_BOX_PLANE_OVERSHOOT ([^\n]+)$", log)
        need(panic == [",".join(faults)] and log.count("panicked at") == 1,
             "wrong terminal panic/fault list")
        need(re.findall(r"(?m)^    (" + TEST + r")$", log) == [TEST],
             "unrelated failed native test")
        verdict = "confirmed_guarded_red"
    else:
        need(rc == 0 and results == [("ok", "1", "0", "0", "0", "0")], "no-gap result")
        need("R41_BOX_PLANE_OVERSHOOT " not in log and "panicked at" not in log,
             "unexpected no-gap panic")
        verdict = "confirmed_no_gap"
    return {
        "verdict": verdict,
        "rc": rc,
        "rows": rows,
        "row_count": 240,
        "controls": 168,
        "candidates": 72,
        "faults": faults,
        "control_rows_sha256": sha_rows(controls),
        "stable_inputs_sha256": sha_rows(stable),
        "rows_sha256": sha_rows(rows),
        "actual_max_candidate_gap": max(row["first"] for row in candidates),
    }


def main(argv):
    if len(argv) != 4:
        raise SystemExit("usage: guard.py LOG ACTUAL_EXIT RECEIPT")
    log = Path(argv[1]).read_bytes().decode("utf-8")
    result = classify(log, int(argv[2]))
    Path(argv[3]).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("rows", "faults")}, sort_keys=True))
    return 0 if result["verdict"] in ("confirmed_guarded_red", "confirmed_no_gap") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
