"""Synthetic guard-only preflight; no native execution or evidence claim."""
import copy
import itertools
import json
import runpy
from pathlib import Path


def exercise(g):
    def log(names, markers):
        return (
            "\n".join("test " + name + " ... ok" for name in names)
            + "\n".join(["", *markers, ""])
            + f"test result: ok. {len(names)} passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s\n"
        )

    def controller(prefix, filtered):
        result = []
        for shape, kin, reverse, overlap in itertools.product(
            ("sphere", "box", "capsule"), ("false", "true"), ("false", "true"), ("false", "true")
        ):
            distance = "0.6875" if overlap == "true" else "0.75"
            end = " unchanged=true" if filtered else ""
            result.append(
                f"{prefix}_CONTROLLER shape={shape} kinematic={kin} reverse={reverse} "
                f"overlap={overlap} self=0 support={distance} ground=1{end}"
            )
        return result + [prefix + "_CONTROLLER_SUMMARY rows=24"]

    legacy_markers = controller("R40_LEGACY", False) + [
        "R40_LEGACY_PRECISE rounded_tie=true true_nearer=true",
        "R40_LEGACY_PRECISE true_past_cutoff=true",
        "R40_LEGACY_PRECISE exact_tie_first_id=true",
    ]
    for mesh in ("false", "true"):
        for side in ("-1", "1"):
            legacy_markers.append(f"R40_LEGACY_SURFACE mesh={mesh} side={side} distance=2")
        legacy_markers.append(f"R40_LEGACY_SURFACE_INVALID mesh={mesh} rejected=3")
    old = log(g["LEGACY_TESTS"], legacy_markers)

    target = {
        "name": "r40_filtered_raycast",
        "kind": ["test"],
        "src_path": "/checkout/" + g["FEATURE_PATH"],
    }
    event = {
        "reason": "compiler-message",
        "package_id": "path+file:///checkout/crates/tria-physics#0.1.0",
        "target": target,
        "message": {
            "level": "error",
            "code": {"code": "E0599"},
            "message": "no method named `raycast_filtered` found for reference `&PhysicsWorld` in the current scope",
            "spans": [{
                "is_primary": True,
                "file_name": g["FEATURE_PATH"],
                "line_start": g["API_LINE"],
                "line_end": g["API_LINE"],
                "text": [{"text": g["API_CALL"]}],
            }],
        },
    }
    def jsonl(*events):
        return "".join(json.dumps(e) + "\n" for e in events)

    fail = {"reason": "build-finished", "success": False}
    ok = {"reason": "build-finished", "success": True}
    artifact = {
        "reason": "compiler-artifact",
        "package_id": event["package_id"],
        "target": target,
        "executable": "/checkout/target/debug/deps/r40_filtered_raycast-a",
    }
    absent = jsonl(event, fail)
    cargo_error = 'error: could not compile `tria-physics` (test "r40_filtered_raycast") due to 1 previous error\n'
    classify = g["classify"]
    check = lambda *args: classify(*args)["verdict"]
    assert check("baseline", old, 0, absent, cargo_error, 101) == "legacy_positive_api_absent"
    summary = copy.deepcopy(event)
    summary["message"] = {
        "level": "error", "code": None, "spans": [],
        "message": "aborting due to 1 previous error",
    }
    assert check("baseline", old, 0, jsonl(event, summary, fail), cargo_error, 101) == "legacy_positive_api_absent"

    negatives = {}
    def reject(label, *args):
        result = check(*args)
        assert result == "inconclusive", (label, result)
        negatives[label] = result

    for field, value in [
        ("code", {"code": "E0308"}),
        ("message", "no method named `other` found for reference `&PhysicsWorld` in the current scope"),
    ]:
        altered = copy.deepcopy(event)
        altered["message"][field] = value
        reject("wrong_" + field, "baseline", old, 0, jsonl(altered, fail), cargo_error, 101)
    altered = copy.deepcopy(event)
    altered["message"]["spans"][0]["line_start"] += 1
    reject("wrong_span", "baseline", old, 0, jsonl(altered, fail), cargo_error, 101)
    altered = copy.deepcopy(event)
    altered["target"]["name"] = "unrelated"
    reject("wrong_target", "baseline", old, 0, jsonl(altered, fail), cargo_error, 101)
    reject("duplicate_missing_api", "baseline", old, 0, jsonl(event, event, fail), cargo_error, 101)
    reject("unrelated_error", "baseline", old, 0, jsonl(event, fail), "error: another error", 101)
    reject("compile_success_is_not_absence", "baseline", old, 0, jsonl(artifact, ok), "", 0)
    reject("wrong_compile_exit", "baseline", old, 0, absent, cargo_error, 1)
    reject("missing_build_finish", "baseline", old, 0, jsonl(event), cargo_error, 101)
    reject("missing_legacy_control", "baseline", old.replace(legacy_markers[0] + "\n", "", 1),
           0, absent, cargo_error, 101)
    reject("legacy_exit_failure", "baseline", old, 101, absent, cargo_error, 101)
    reject("extra_legacy_control", "baseline", old + legacy_markers[0] + "\n",
           0, absent, cargo_error, 101)
    reject("wrong_legacy_result", "baseline", old.replace("3 passed", "2 passed"),
           0, absent, cargo_error, 101)

    new_markers = controller("R40_FILTER", True) + [
        "R40_FILTER_TIE own=0 sensor=1 low=2 high=3 visited=0,2,3 selected_low=2 selected_high=3 sensor_ignored=true",
        "R40_FILTER_INVALID rejected=8 invoked=0 empty=true inside_zero_controls=8",
    ]
    for mesh, side in itertools.product(("true", "false"), ("-1", "1")):
        new_markers.append(f"R40_FILTER_SURFACE mesh={mesh} side={side} reference_bits_exact=true")
    oracle, counts = g["seeded_oracle"]()
    for round_, kind, mask, hit, surface in oracle:
        x_bits = g["f32_bits"](surface) if surface is not None else 0
        distance_bits = g["f32_bits"](1_000_000.0 + surface) if surface is not None else 0
        new_markers.append(
            f"R40_FILTER_SEEDED round={round_} kind={kind} mask={mask} expected={hit} actual={hit} "
            f"x_bits={x_bits} distance_bits={distance_bits}"
        )
    new_markers.append("R40_FILTER_SEEDED_SUMMARY rows=240 hits=125 misses=115 excluded_nearest=32")
    new = log(g["FEATURE_TESTS"], new_markers)
    compiled = jsonl(artifact, ok)
    assert check("corrected", old, 0, compiled, "", 0, new, 0) == "additive_api_accepted"
    reject("corrected_missing_runtime", "corrected", old, 0, compiled, "", 0)
    reject("corrected_runtime_exit", "corrected", old, 0, compiled, "", 0, new, 101)
    reject("wrong_seeded_nearest", "corrected", old, 0, compiled, "", 0,
           new.replace("expected=0 actual=0", "expected=0 actual=1", 1), 0)
    reject("wrong_seeded_mask", "corrected", old, 0, compiled, "", 0,
           new.replace("kind=all mask=255", "kind=all mask=254", 1), 0)
    first_seeded = next(row for row in new_markers if row.startswith("R40_FILTER_SEEDED "))
    reject("duplicate_seeded", "corrected", old, 0, compiled, "", 0, new + first_seeded + "\n", 0)
    reject("wrong_numeric_payload", "corrected", old, 0, compiled, "", 0,
           new.replace("x_bits=0", "x_bits=1", 1), 0)
    reject("wrong_tie_role", "corrected", old, 0, compiled, "", 0,
           new.replace("visited=0,2,3", "visited=0,1,2,3", 1), 0)
    reject("sensor_controller_wrong", "corrected", old, 0, compiled, "", 0,
           new.replace("support=0.75", "support=0", 1), 0)
    reject("missing_compiled_artifact", "corrected", old, 0, jsonl(ok), "", 0, new, 0)
    return {
        "scope": "synthetic parser-only preflight; no Cargo/native invocation or actual result",
        "positive": 3,
        "negative": len(negatives),
        "negative_cases": negatives,
        "analytic_seeded_counts": counts,
    }


if __name__ == "__main__":
    print(json.dumps(exercise(runpy.run_path(str(Path(__file__).with_name("guard.py")))), indent=2))
