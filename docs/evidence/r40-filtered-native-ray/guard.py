"""Classify R40 legacy runtime and expected missing additive native API.

Baseline capability absence is a compile/API observation, not a legacy
runtime failure. Corrected mode requires the same positive legacy controls,
actual feature compilation and all new executable acceptance tests.
"""
import hashlib
import itertools
import json
import math
import re
import struct
import sys
from pathlib import Path

LEGACY_TESTS = (
    "legacy_controller_self_hit_and_support_geometry",
    "legacy_precise_ray_selection_and_cutoff",
    "legacy_two_sided_surface_and_invalid_queries",
)
FEATURE_TESTS = (
    "filtered_body_ties_sensor_and_predicate_roles",
    "filtered_controller_self_exclusion_returns_support",
    "filtered_invalid_queries_do_not_invoke_predicate",
    "filtered_rotated_mesh_and_two_sided_plane_keep_exact_hit",
    "filtered_seeded_mixed_precise_nearest_oracle",
)
FEATURE_TARGET = "r40_filtered_raycast"
FEATURE_PATH = "crates/tria-physics/tests/r40_filtered_raycast.rs"
API_CALL = "    world.raycast_filtered(origin, direction, limit, include)"
API_LINE = 15


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def inventory(rows, expected, label):
    need(len(rows) == len(set(rows)) == len(expected), label + " count/duplicates")
    need(set(rows) == set(expected), label + " inventory")


def runtime(log, rc, names):
    need(rc == 0, "runtime exit")
    need(
        re.findall(r"(?m)^test (\w+) \.\.\.", log) == list(names),
        "native named runtime inventory/order",
    )
    results = re.findall(
        r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; "
        r"(\d+) measured; (\d+) filtered out; finished in [0-9.]+s\s*$",
        log,
    )
    need(results == [("ok", str(len(names)), "0", "0", "0", "0")], "native result")
    need("panicked at" not in log and "NOT RUN" not in log, "unexpected runtime failure")


def controller(log, prefix, filtered):
    suffix = r" unchanged=true" if filtered else ""
    rows = re.findall(
        prefix
        + r"_CONTROLLER shape=(sphere|box|capsule) kinematic=(true|false) "
        r"reverse=(true|false) overlap=(true|false) self=0 support=(0\.75|0\.6875) ground=1"
        + suffix
        + r"$",
        log,
        re.M,
    )
    expected = [
        (shape, kin, reverse, overlap, "0.6875" if overlap == "true" else "0.75")
        for shape, kin, reverse, overlap in itertools.product(
            ("sphere", "box", "capsule"), ("false", "true"), ("false", "true"), ("false", "true")
        )
    ]
    inventory(rows, expected, "controller")
    need(log.count(prefix + "_CONTROLLER ") == 24, "extra controller row")
    need(
        re.findall(prefix + r"_CONTROLLER_SUMMARY rows=(\d+)$", log, re.M) == ["24"]
        and log.count(prefix + "_CONTROLLER_SUMMARY ") == 1,
        "controller summary",
    )
    return rows


def legacy(log, rc):
    runtime(log, rc, LEGACY_TESTS)
    rows = controller(log, "R40_LEGACY", False)
    precise = re.findall(r"R40_LEGACY_PRECISE ([^\n]+)$", log, re.M)
    need(
        precise
        == [
            "rounded_tie=true true_nearer=true",
            "true_past_cutoff=true",
            "exact_tie_first_id=true",
        ],
        "legacy precise control inventory",
    )
    surfaces = re.findall(
        r"R40_LEGACY_SURFACE mesh=(false|true) side=(-1|1) distance=2$", log, re.M
    )
    inventory(surfaces, list(itertools.product(("false", "true"), ("-1", "1"))), "surface")
    need(log.count("R40_LEGACY_SURFACE ") == 4, "extra surface row")
    need(
        re.findall(r"R40_LEGACY_SURFACE_INVALID mesh=(false|true) rejected=3$", log, re.M)
        == ["false", "true"]
        and log.count("R40_LEGACY_SURFACE_INVALID ") == 2,
        "legacy invalid controls",
    )
    need(log.count("R40_LEGACY_PRECISE ") == 3, "extra precise row")
    return {
        "runtime_exit": rc,
        "tests": list(LEGACY_TESTS),
        "controller_rows": rows,
        "precise_controls": precise,
        "surface_rows": surfaces,
        "invalid_controls": 6,
        "raw_log_sha256": digest(log),
    }


def target_ok(event):
    target = event.get("target", {})
    return (
        target.get("name") == FEATURE_TARGET
        and target.get("kind") == ["test"]
        and target.get("src_path", "").replace("\\", "/").endswith("/" + FEATURE_PATH)
        and "/tria-physics" in event.get("package_id", "").replace("\\", "/")
    )


def compile_api(stdout, stderr, rc, mode):
    events = [json.loads(line) for line in stdout.splitlines() if line.strip()]
    need(all(isinstance(e, dict) and "reason" in e for e in events), "malformed Cargo JSON")
    completed = [e for e in events if e["reason"] == "build-finished"]
    need(len(completed) == 1, "missing/duplicate Cargo completion")
    errors = [
        e
        for e in events
        if e["reason"] == "compiler-message"
        and e.get("message", {}).get("level") == "error"
    ]
    cargo_errors = [line for line in stderr.splitlines() if line.startswith("error")]
    artifacts = [
        e for e in events
        if e["reason"] == "compiler-artifact" and target_ok(e) and e.get("executable")
    ]
    if mode == "baseline":
        need(rc == 101 and completed[0].get("success") is False, "expected missing API compile exit")
        need(not artifacts, "unexpected executable for absent API")
        summaries = [
            e for e in errors
            if target_ok(e)
            and e["message"].get("message") == "aborting due to 1 previous error"
            and e["message"].get("code") is None
            and not e["message"].get("spans")
        ]
        primary_errors = [e for e in errors if e not in summaries]
        need(len(primary_errors) == 1 and len(summaries) <= 1,
             "must be exactly the missing-method compiler diagnostic")
        event = primary_errors[0]
        message = event["message"]
        need(target_ok(event), "missing-method diagnostic belongs to wrong Cargo target")
        need((message.get("code") or {}).get("code") == "E0599", "unexpected compiler error code")
        need(
            message.get("message") in (
                "no method named `raycast_filtered` found for reference `&PhysicsWorld` in the current scope",
                "no method named `raycast_filtered` found for reference `&tria_physics::PhysicsWorld` in the current scope",
            ),
            "unexpected missing-method diagnostic",
        )
        primary = [s for s in message.get("spans", []) if s.get("is_primary")]
        need(len(primary) == 1, "missing/duplicate primary API call span")
        span = primary[0]
        path = span.get("file_name", "").replace("\\", "/")
        need(
            path == FEATURE_PATH or path == "tests/r40_filtered_raycast.rs"
            or path.endswith("/" + FEATURE_PATH),
            "wrong API call span path",
        )
        need(span.get("line_start") == span.get("line_end") == API_LINE, "wrong API call line")
        need(
            [row.get("text") for row in span.get("text", [])] == [API_CALL],
            "wrong represented API call",
        )
        allowed = 'error: could not compile `tria-physics` (test "r40_filtered_raycast") due to 1 previous error'
        need(cargo_errors in ([], [allowed]), "unrelated Cargo error")
        return {
            "exit": rc,
            "status": "expected_additive_method_absent",
            "code": "E0599",
            "primary_line": API_LINE,
            "probe_target": FEATURE_TARGET,
            "raw_stdout_sha256": digest(stdout),
            "raw_stderr_sha256": digest(stderr),
        }
    need(mode == "corrected", "unknown mode")
    need(rc == 0 and completed[0].get("success") is True, "corrected API compile exit")
    need(not errors and not cargo_errors and len(artifacts) == 1, "missing/failed API executable")
    return {
        "exit": rc,
        "status": "additive_method_compiles",
        "probe_target": FEATURE_TARGET,
        "raw_stdout_sha256": digest(stdout),
        "raw_stderr_sha256": digest(stderr),
    }


def f32_bits(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


def from_bits(bits):
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def seeded_oracle():
    # This generator is independent of any Rust-reported expected ID or hit.
    state = 3297

    def next_u32():
        nonlocal state
        state = (state * 1664525 + 1013904223) & 0xffffffff
        return state

    rows = []
    counts = [0, 0, 0]
    for round_ in range(48):
        base = (1 + next_u32() % 4) if round_ % 3 == 0 else (-65 + next_u32() % 49)
        lanes = list(range(8))
        for i in range(7, 0, -1):
            j = next_u32() % (i + 1)
            lanes[i], lanes[j] = lanes[j], lanes[i]
        units = []
        for lane in lanes:
            units.append(base + lane * 8 + next_u32() % 4)
            next_u32()  # radius, independent exact binary surface is already chosen
        need(len(set(units)) == 8, "oracle distinct surfaces")
        nearest = min(range(8), key=lambda i: units[i])
        random_mask = next_u32() & 255
        for kind, mask in [
            ("all", 255),
            ("alternate", 85 if round_ % 2 == 0 else 170),
            ("without_nearest", 255 ^ (1 << nearest)),
            ("none", 0),
            ("random", random_mask),
        ]:
            accepted = [i for i in range(8) if (mask & (1 << i)) and units[i] <= 0]
            best = min(accepted, key=lambda i: units[i]) if accepted else None
            if best is None:
                counts[1] += 1
            else:
                counts[0] += 1
                if kind == "without_nearest" and units[nearest] <= 0:
                    counts[2] += 1
            rows.append((round_, kind, mask, 0 if best is None else best + 1,
                         None if best is None else units[best] / 1024.0))
    need(counts == [125, 115, 32], "oracle nonvacuous counts")
    return rows, counts


def feature(log, rc):
    runtime(log, rc, FEATURE_TESTS)
    rows = controller(log, "R40_FILTER", True)
    tie = re.findall(r"R40_FILTER_TIE ([^\n]+)$", log, re.M)
    need(
        tie == [
            "own=0 sensor=1 low=2 high=3 visited=0,2,3 selected_low=2 selected_high=3 sensor_ignored=true"
        ],
        "accepted tie/role control",
    )
    surfaces = re.findall(
        r"R40_FILTER_SURFACE mesh=(true|false) side=(-1|1) reference_bits_exact=true$", log, re.M
    )
    inventory(surfaces, list(itertools.product(("false", "true"), ("-1", "1"))), "filtered surface")
    need(log.count("R40_FILTER_SURFACE ") == 4, "extra filtered surface row")
    need(
        re.findall(r"R40_FILTER_INVALID ([^\n]+)$", log, re.M)
        == ["rejected=8 invoked=0 empty=true inside_zero_controls=8"],
        "invalid/zero controls",
    )
    actual = re.findall(
        r"R40_FILTER_SEEDED round=(\d+) kind=(all|alternate|without_nearest|none|random) "
        r"mask=(\d+) expected=(\d+) actual=(\d+) x_bits=(\d+) distance_bits=(\d+)$",
        log,
        re.M,
    )
    expected, counts = seeded_oracle()
    need(len(actual) == len(expected) == 240, "seeded row count")
    need(log.count("R40_FILTER_SEEDED ") == 240, "extra seeded row")
    for row, oracle in zip(actual, expected):
        round_, kind, mask, claimed, hit, point_bits, distance_bits = row
        o_round, o_kind, o_mask, o_hit, surface = oracle
        need((int(round_), kind, int(mask)) == (o_round, o_kind, o_mask), "seeded row identity/mask/order")
        need(int(claimed) == int(hit) == o_hit, "independent seeded nearest ID mismatch")
        point_bits, distance_bits = int(point_bits), int(distance_bits)
        if surface is None:
            need(point_bits == distance_bits == 0, "seeded miss payload")
        else:
            need(0 <= point_bits <= 0xffffffff and 0 <= distance_bits <= 0xffffffff, "seeded bits")
            point = from_bits(point_bits)
            need(math.isfinite(point) and abs(point - surface) < 1e-6, "seeded surface point")
            need(distance_bits == f32_bits(1000000.0 + surface), "seeded rounded distance")
    need(
        re.findall(
            r"R40_FILTER_SEEDED_SUMMARY rows=(\d+) hits=(\d+) misses=(\d+) excluded_nearest=(\d+)$",
            log,
            re.M,
        )
        == [("240", "125", "115", "32")]
        and log.count("R40_FILTER_SEEDED_SUMMARY ") == 1,
        "seeded independent summary",
    )
    need(log.count("R40_FILTER_TIE ") == log.count("R40_FILTER_INVALID ") == 1, "extra control marker")
    return {
        "runtime_exit": rc,
        "tests": list(FEATURE_TESTS),
        "controller_rows": rows,
        "tie_sensor_predicate": tie,
        "surface_rows": surfaces,
        "invalid_controls": 8,
        "inside_zero_controls": 8,
        "seeded_rows": actual,
        "seeded_counts": {"hits": counts[0], "misses": counts[1], "excluded_nearest": counts[2]},
        "raw_log_sha256": digest(log),
    }


def classify(mode, legacy_log, legacy_rc, compile_stdout, compile_stderr, compile_rc,
             feature_log=None, feature_rc=None):
    try:
        need(mode in ("baseline", "corrected"), "unknown mode")
        out = {
            "legacy": legacy(legacy_log, legacy_rc),
            "api": compile_api(compile_stdout, compile_stderr, compile_rc, mode),
        }
        if mode == "baseline":
            need(feature_log is None and feature_rc is None, "unexpected feature runtime on baseline")
            out["verdict"] = "legacy_positive_api_absent"
        else:
            need(feature_log is not None and feature_rc is not None, "missing actual feature runtime")
            out["feature"] = feature(feature_log, feature_rc)
            out["verdict"] = "additive_api_accepted"
        return out
    except (ValueError, TypeError, KeyError, OverflowError, struct.error) as error:
        return {"verdict": "inconclusive", "reason": str(error)}


def main(argv):
    mode = argv[1]
    expected = 8 if mode == "baseline" else 10
    if mode not in ("baseline", "corrected") or len(argv) != expected:
        raise SystemExit(
            "usage: guard.py baseline LEGACY_LOG LEGACY_EXIT API_JSONL API_STDERR API_EXIT RECEIPT\n"
            "or: guard.py corrected LEGACY_LOG LEGACY_EXIT API_JSONL API_STDERR API_EXIT FEATURE_LOG FEATURE_EXIT RECEIPT"
        )
    read = lambda i: Path(argv[i]).read_bytes().decode("utf-8")
    out = classify(
        mode, read(2), int(read(3)), read(4), read(5), int(read(6)),
        read(7) if mode == "corrected" else None,
        int(read(8)) if mode == "corrected" else None,
    )
    Path(argv[-1]).write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k not in ("legacy", "feature")}, sort_keys=True))
    return 0 if out["verdict"] in ("legacy_positive_api_absent", "additive_api_accepted") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
