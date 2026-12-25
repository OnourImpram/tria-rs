"""R41 parser-only synthetic preflight, not native execution."""
import json
import re
import runpy
from pathlib import Path


def exercise(g):
    def synthetic(red):
        lines = ["test " + g["TEST"] + " ..."]
        faults = []
        for key in g["KEYS"]:
            case, axis, offset, reverse = key
            o = g["oracle"](key)
            fault = red and o["candidate"]
            first = o["legacy"] if not o["candidate"] or fault else -0.005
            if fault or o["sensor"] or o["immovable"] or case == "clear":
                second, contacts2 = first, 0
            else:
                second = first
                contacts2 = 4 * int(first < 0) + 4 * int(first + 2 * o["half"] < 0)
            if fault:
                faults.append(":".join(key))
            trigger = int(o["sensor"])
            lines.append(
                f"R41_BOX_PLANE_ROW case={case} axis={axis} offset={offset} reverse={reverse} "
                f"contacts={o['contacts']} deepest={o['deepest']:.9f} shallowest={o['shallowest']:.9f} "
                f"initial={o['initial']:.9f} legacy={o['legacy']:.9f} first={first:.9f} second={second:.9f} "
                f"second_contacts={contacts2} first_triggers={trigger} second_triggers={trigger} quiet=true "
                f"fault={str(fault).lower()}"
            )
        lines.append(
            f"R41_BOX_PLANE_SUMMARY rows=240 controls=168 candidates=72 faults={len(faults)}"
        )
        if red:
            lines += [
                "",
                "thread '" + g["TEST"] + "' panicked at synthetic:1:1:",
                "R41_BOX_PLANE_OVERSHOOT " + ",".join(faults),
                "FAILED",
                "failures:",
                "",
                "    " + g["TEST"],
                "",
                "test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s",
            ]
        else:
            lines += [
                "ok",
                "test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s",
            ]
        return "\n".join(lines) + "\n"

    red, green = synthetic(True), synthetic(False)
    classifier = g["classify"]
    r, c = classifier(red, 101), classifier(green, 0)
    assert r["verdict"] == "confirmed_guarded_red", r
    assert c["verdict"] == "confirmed_no_gap", c
    assert r["control_rows_sha256"] == c["control_rows_sha256"]
    assert r["stable_inputs_sha256"] == c["stable_inputs_sha256"]
    negatives = {}
    def reject(label, raw, rc):
        result = classifier(raw, rc)
        assert result["verdict"] == "inconclusive", (label, result.get("verdict"))
        negatives[label] = result["reason"]

    first = next(line for line in red.splitlines() if line.startswith("R41_BOX_PLANE_ROW "))
    deep = next(line for line in red.splitlines() if "case=deep_1 " in line)
    reject("missing_row", red.replace(first + "\n", "", 1), 101)
    reject("duplicate_row", red + first + "\n", 101)
    reject("wrong_depth_count", red.replace(first, first.replace("contacts=4", "contacts=8"), 1), 101)
    reject("wrong_geometric_depth", red.replace(first, first.replace("deepest=0.250000000", "deepest=0.500000000"), 1), 101)
    reject("wrong_legacy_oracle", red.replace(first, re.sub(r"legacy=[^ ]+", "legacy=7.0", first), 1), 101)
    reject("changed_positive", red.replace(first, re.sub(r"first=[^ ]+", "first=7.0", first), 1), 101)
    reject("unexpected_overshoot", red.replace(deep, re.sub(r"first=[^ ]+", "first=7.0", deep), 1), 101)
    reject("gap_does_not_persist", red.replace(deep, re.sub(r"second=[^ ]+", "second=7.0", deep), 1), 101)
    reject("candidate_fault_flag_missing", red.replace(deep, deep.replace("fault=true", "fault=false"), 1), 101)
    reject("quiet_marker_missing", red.replace(first, first.replace("quiet=true", "quiet=false"), 1), 101)
    reject("wrong_triggers", red.replace(first, first.replace("first_triggers=0", "first_triggers=1"), 1), 101)
    reject("wrong_second_geometry", red.replace(deep, deep.replace("second_contacts=0", "second_contacts=4"), 1), 101)
    reject("wrong_summary", red.replace("faults=72", "faults=71"), 101)
    reject("wrong_baseline_exit", red, 0)
    reject("wrong_green_exit", green, 101)
    reject("wrong_terminal_panic", red.replace("R41_BOX_PLANE_OVERSHOOT ", "unrelated "), 101)
    reject("unexpected_other_panic", red + "thread 'other' panicked at synthetic:2:1:\n", 101)
    reject("wrong_test", red.replace("test " + g["TEST"] + " ...", "test unrelated ...", 1), 101)
    reject("wrong_result", green.replace("1 passed", "0 passed"), 0)
    reject("wrong_role", red.replace(first, first.replace("reverse=false", "reverse=true"), 1), 101)
    return {
        "scope": "synthetic parser-only preflight; no Rust build or actual baseline outcome",
        "positive": 2,
        "negative": len(negatives),
        "negative_cases": negatives,
        "analytic_control_rows_sha256": r["control_rows_sha256"],
        "analytic_stable_inputs_sha256": r["stable_inputs_sha256"],
        "analytic_red_max_gap": r["actual_max_candidate_gap"],
        "synthetic_rows": r["row_count"],
        "synthetic_controls": r["controls"],
        "synthetic_candidates": r["candidates"],
        "synthetic_faults": len(r["faults"]),
    }


if __name__ == "__main__":
    print(json.dumps(exercise(runpy.run_path(str(Path(__file__).with_name("guard.py")))), indent=2))
