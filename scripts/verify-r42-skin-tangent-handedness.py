#!/usr/bin/env python3
"""Strict R42 test-first native reflected skin tangent classifier."""
import itertools
import json
import math
import pathlib
import re
import sys

PREFIX = "R42_SKIN_TANGENT_"
TERMINAL = "R42 skin tangent handedness gap"
MOD = r"(CPU|GPU (?:WebGpuFull|WebGl2Downlevel) samples=[14])"
MODE_KEYS = {("WebGpuFull", "1"), ("WebGpuFull", "4"), ("WebGl2Downlevel", "1")}
CASE = r"([a-z_]+)"
HAND = r"(plus|minus|plus_zero|minus_zero|absent)"
APP = r"(Normal|Pbr|NoMap|ZeroScale)"
RGBA = r"(\[[0-9]+, [0-9]+, [0-9]+, [0-9]+\])"
GEOMETRY = r" depth=(exact|na) pick=(exact|na) worker=(exact|na)"
WITNESS = re.compile(
    PREFIX + r"WITNESS " + MOD + r" case=" + CASE + r" hand=" + HAND + r" appearance=" + APP
    + r" coverage=(\d+) desired_diff=(\d+) legacy_diff=(\d+) separation=(\d+)"
    + GEOMETRY + r" actual=" + RGBA + r" desired=" + RGBA + r" legacy=" + RGBA
)
CONTROL = re.compile(
    PREFIX + r"CONTROL " + MOD + r" case=" + CASE + r" hand=" + HAND + r" appearance=" + APP
    + r" coverage=(\d+) desired_diff=(\d+)" + GEOMETRY + r" center=" + RGBA
)
COMPAT = re.compile(
    PREFIX + r"COMPAT " + MOD + r" case=" + CASE + r" zero_pair_exact=true absent_diff=(\d+)"
)
ADAPTER = re.compile(
    PREFIX + r"ADAPTER (WebGpuFull|WebGl2Downlevel) samples=([14]) hdr=(\S+) (AdapterInfo \{[^\n]+\})"
)
SUMMARY = re.compile(
    PREFIX + r"SUMMARY (CPU|GPU) witnesses=(\d+) controls=(\d+) compat=(\d+) differing=(\d+)"
)
WITNESSES = {"single_reflect_x", "mixed_reflect_x", "single_reflect_y", "skin_model_reflect_x"}
POSITIVE = {
    "identity", "mixed_identity", "quarter_turn", "double_axis_skin", "model_only_reflect_x",
    "zero_weights", "tiny_weights", "unpaired_joints", "unpaired_weights", "unbound",
    "inactive_reflection",
}
PBR_POSITIVE = {"identity", "mixed_identity", "model_only_reflect_x"}
COMPAT_CASES = {"single_reflect_x", "skin_model_reflect_x"}
HANDS = {"plus", "minus"}
TEST = {
    "cpu": "cpu_reflected_skin_preserves_authored_tangent_handedness",
    "gpu": "gpu_reflected_skin_preserves_authored_tangent_handedness",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rgba(text):
    p = json.loads(text)
    require(type(p) is list and len(p) == 4 and all(type(x) is int and 0 <= x <= 255 for x in p)
            and p[3] == 255 and p != [0, 0, 0, 255], "opaque nonblack independent probe")
    return p


def axes(case):
    # Signed exact local-axis mappings independent of the live matrix path.
    if case in {"single_reflect_x", "mixed_reflect_x", "model_only_reflect_x"}:
        return (-1, 0), (0, 1)
    if case == "single_reflect_y":
        return (1, 0), (0, -1)
    if case == "double_axis_skin":
        return (-1, 0), (0, -1)
    if case == "quarter_turn":
        return (0, 1), (-1, 0)
    return (1, 0), (0, 1)


def expected_normal(case, hand, appearance, legacy=False):
    if appearance in {"NoMap", "ZeroScale"}:
        return [128, 128, 255, 255]
    t, y = axes(case)
    h = -1 if hand == "minus" else 1
    if hand == "absent":
        b = y
    elif hand in {"plus_zero", "minus_zero"}:
        b = (-t[1], t[0])
    elif legacy:
        model_parity = -1 if case in {"model_only_reflect_x", "skin_model_reflect_x"} else 1
        b = (-t[1] * h * model_parity, t[0] * h * model_parity)
    else:
        b = (y[0] * h, y[1] * h)
    d = (t[0] + 181 * b[0], t[1] + 181 * b[1], 181)
    length = math.sqrt(1 + 2 * 181 * 181)
    # CPU rounded Normal display code, independently derived from the
    # linear RGBA8 texel in integer tangent-space units.
    return [math.floor((v / length + 1) * 127.5 + 0.5) for v in d] + [255]


def normal_code(p, case, hand, appearance, gpu, legacy=False):
    expected = expected_normal(case, hand, appearance, legacy)
    require(all(abs(a - b) <= (1 if gpu else 0) for a, b in zip(p[:3], expected[:3]))
            and p[3] == 255, "independent analytic Normal color")


def gray(p):
    require(p[0] == p[1] == p[2] > 0, "neutral directional probe")
    return p[0]


def classify(log, rc, gpu):
    require(rc in (0, 101), "only actual success or intended assertion red")
    kind = "GPU" if gpu else "CPU"
    name = TEST[kind.lower()]
    require("NOT RUN" not in log and "could not compile" not in log, "actual runtime required")
    require(re.findall(r"(?m)^running (\d+) test(?:s)?\s*$", log) == ["1"], "exactly one named test")
    require(re.findall(r"(?m)^test (\w+) \.\.\.", log) == [name], "exact native test selector")
    modes = {f"GPU {a} samples={s}" for a, s in MODE_KEYS} if gpu else {"CPU"}
    witness_keys = set(itertools.product(modes, WITNESSES, HANDS, {"Normal", "Pbr"}))
    control_keys = set(itertools.product(modes, POSITIVE, HANDS, {"Normal"}))
    control_keys |= set(itertools.product(modes, PBR_POSITIVE, HANDS, {"Pbr"}))
    control_keys |= set(itertools.product(modes, COMPAT_CASES, {"plus"}, {"NoMap", "ZeroScale"}))
    control_keys |= set(itertools.product(modes, COMPAT_CASES, {"plus_zero", "minus_zero", "absent"}, {"Normal"}))
    compat_keys = set(itertools.product(modes, COMPAT_CASES))
    require((len(witness_keys), len(control_keys), len(compat_keys)) ==
            ((48, 114, 6) if gpu else (16, 38, 2)), "fixed independent inventory")
    markers = [line[line.index(PREFIX):].strip() for line in log.splitlines() if PREFIX in line]
    require(len(markers) == len(witness_keys) + len(control_keys) + len(compat_keys)
            + (3 if gpu else 0) + 1, "complete actual marker inventory")
    witnesses, controls, compatibility, adapters, summaries = {}, {}, {}, {}, []
    geo = "na" if gpu else "exact"
    for row in markers:
        if (m := WITNESS.fullmatch(row)):
            mode, case, hand, app, cov, diff, old, sep, depth, pick, worker, actual, desired, legacy = m.groups()
            key = (mode, case, hand, app)
            require(key in witness_keys and key not in witnesses, "unique named witness")
            require(int(cov) == int(sep) == 1024 and depth == pick == worker == geo, "exact square/separation and CPU geometry")
            actual, desired, legacy = map(rgba, (actual, desired, legacy))
            if app == "Normal":
                normal_code(desired, case, hand, app, gpu)
                normal_code(legacy, case, hand, app, gpu, True)
            else:
                good, wrong = gray(desired), gray(legacy)
                g = expected_normal(case, hand, "Normal")[1]
                o = expected_normal(case, hand, "Normal", True)[1]
                require((good - wrong if g > o else wrong - good) >= 20, "independent PBR directional contrast")
            if rc == 101:
                require(int(diff) == 1024 and int(old) == 0 and actual == legacy, "only exact old hand red")
            else:
                require(int(diff) == 0 and int(old) == 1024 and actual == desired, "exact corrected image")
            witnesses[key] = dict(key=list(key), coverage=1024, desired_diff=int(diff),
                                  legacy_diff=int(old), separation=1024, depth=depth, pick=pick,
                                  worker=worker, actual=actual, desired=desired, legacy=legacy)
        elif (m := CONTROL.fullmatch(row)):
            mode, case, hand, app, cov, diff, depth, pick, worker, center = m.groups()
            key = (mode, case, hand, app)
            require(key in control_keys and key not in controls, "unique positive control")
            require(int(cov) == 1024 and int(diff) == 0 and depth == pick == worker == geo,
                    "exact positive full-image/geometry control")
            center = rgba(center)
            if app == "Pbr":
                gray(center)
            else:
                normal_code(center, case, hand, app, gpu)
            controls[key] = dict(key=list(key), coverage=1024, desired_diff=0, depth=depth,
                                 pick=pick, worker=worker, center=center)
        elif (m := COMPAT.fullmatch(row)):
            mode, case, diff = m.groups()
            key = (mode, case)
            require(key in compat_keys and key not in compatibility, "unique signed-zero whole-image pair")
            diff = int(diff)
            # Reflected X absent derivative axes differ on every pixel;
            # double reflection's absent-vs-zero difference is diagnostic.
            require(diff == 1024 if case == "single_reflect_x" else 0 <= diff <= 1024,
                    "positive absent-tangent control")
            compatibility[key] = dict(key=list(key), zero_pair_exact=True, absent_diff=diff)
        elif (m := ADAPTER.fullmatch(row)):
            tier, samples, hdr, info = m.groups()
            key = (tier, samples)
            require(gpu and key in MODE_KEYS and key not in adapters, "unique actual native adapter")
            require(hdr == "Rgba16Float" and "device_type: Cpu" in info
                    and "backend: Vulkan" in info and 'driver: "llvmpipe"' in info,
                    "strict real software Vulkan HDR")
            adapters[key] = [tier, samples, hdr, info]
        elif (m := SUMMARY.fullmatch(row)):
            summaries.append((m[1], *map(int, m.groups()[1:])))
        else:
            raise ValueError("unknown actual marker " + row[:180])
    require(set(witnesses) == witness_keys and set(controls) == control_keys
            and set(compatibility) == compat_keys, "complete unique actual row inventories")
    require(set(adapters) == (MODE_KEYS if gpu else set()), "complete exact actual adapters")
    for mode in modes:
        for hand in HANDS:
            for app in ("Normal", "Pbr"):
                single = witnesses[(mode, "single_reflect_x", hand, app)]
                mixed = witnesses[(mode, "mixed_reflect_x", hand, app)]
                require({k: v for k, v in single.items() if k != "key"} ==
                        {k: v for k, v in mixed.items() if k != "key"},
                        "same represented mixed-parity reflected blend")
                require(single["desired"] == controls[(mode, "model_only_reflect_x", hand, app)]["center"],
                        "same baked orientation from model-only reflection")
                require(witnesses[(mode, "skin_model_reflect_x", hand, app)]["desired"] ==
                        controls[(mode, "identity", hand, app)]["center"], "two reflections restore authored hand")
                require(controls[(mode, "mixed_identity", hand, app)]["center"] ==
                        controls[(mode, "identity", hand, app)]["center"], "mixed-parity positive identity")
            for case in ("zero_weights", "tiny_weights", "unpaired_joints", "unpaired_weights",
                         "unbound", "inactive_reflection"):
                require(controls[(mode, case, hand, "Normal")]["center"] ==
                        controls[(mode, "identity", hand, "Normal")]["center"], "actual inactive/rest control")
        for case in COMPAT_CASES:
            require(controls[(mode, case, "plus_zero", "Normal")]["center"] ==
                    controls[(mode, case, "minus_zero", "Normal")]["center"], "signed-zero visual pair")
            require(controls[(mode, case, "plus", "NoMap")]["center"] ==
                    controls[(mode, case, "plus", "ZeroScale")]["center"], "normal map disabled equivalence")
    differing = len(witness_keys) if rc == 101 else 0
    require(summaries == [(kind, len(witness_keys), len(control_keys), len(compat_keys), differing)]
            and SUMMARY.fullmatch(markers[-1]), "exact complete terminal inventory")
    result = re.findall(
        r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; "
        r"(\d+) measured; (\d+) filtered out; finished in [0-9.]+s\s*$", log
    )
    expected_result = ("FAILED", "0", "1", "0", "0", "1") if rc == 101 else ("ok", "1", "0", "0", "0", "1")
    require(result == [expected_result], "exact named Rust terminal result")
    panics = re.findall(r"(?m)^thread '[^'\n]+'(?: \(\d+\))? panicked at [^\n]*$", log)
    if rc == 101:
        require(len(panics) == 1 and re.fullmatch(
            r"thread '" + name + r"'(?: \(\d+\))? panicked at "
            r"(?:crates/tria-wgpu/)?tests/r42_skin_tangent_handedness\.rs:\d+:\d+:", panics[0]),
            "only intended terminal panic")
        require(log.count(TERMINAL) == 1 and "assertion `left == right` failed: " + TERMINAL in log,
                "exact terminal assertion")
        require(re.findall(r"(?m)^\s*left: (\d+)\s*$", log) == [str(differing)]
                and re.findall(r"(?m)^\s*right: (\d+)\s*$", log) == ["0"], "exact terminal counts")
        errors = re.findall(r'(?m)^\s+"((?:CPU|GPU (?:WebGpuFull|WebGl2Downlevel) samples=[14]) '
                            r'case=(?:single_reflect_x|mixed_reflect_x|single_reflect_y|skin_model_reflect_x) '
                            r'hand=(?:plus|minus) appearance=(?:Normal|Pbr))",?\s*$', log)
        want_errors = {f"{m} case={c} hand={h} appearance={a}" for m,c,h,a in witness_keys}
        require(len(errors) == len(set(errors)) == len(want_errors) and set(errors) == want_errors,
                "complete intended named failure vector")
        require(log.index(markers[-1]) < log.index(panics[0]) < log.index(TERMINAL),
                "all guards before sole intended terminal assertion")
        status = "confirmed_guarded_red"
    else:
        require(not panics and TERMINAL not in log and re.search(r"(?m)^ok\s*$", log),
                "actual named successful completion")
        status = "confirmed_no_gap"
    return {
        "status": status, "cargo_exit": rc, "mode": kind, "test": name,
        "witnesses": len(witness_keys), "controls": len(control_keys),
        "compat": len(compat_keys), "differing": differing, "summary": list(result[0]),
        "witness_rows": list(witnesses.values()), "control_rows": list(controls.values()),
        "compat_rows": list(compatibility.values()), "adapters": list(adapters.values()),
        "scope": "Ordinary finite signed XY permutation blended skeletal tangent frame parity; "
                 "authored nonzero hand, exact same-backend whole-image comparison, independent normal/PBR "
                 "contrast, double-sided geometry, exact CPU depth/pick/requested workers and positive "
                 "signed-zero/absent visual controls. No reflected culling, arbitrary nonuniform or "
                 "projective/singular deformation, tangent synthesis, ABI, signed-zero storage-bit, "
                 "physical GPU or performance claim.",
    }


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] not in ("cpu", "gpu"):
        raise SystemExit("usage: verify-r42-skin-tangent-handedness.py cpu|gpu <raw-log> <actual-exit> <receipt-json>")
    log = pathlib.Path(sys.argv[2]).read_text(errors="replace")
    result = classify(log, int(sys.argv[3]), sys.argv[1] == "gpu")
    pathlib.Path(sys.argv[4]).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k:v for k,v in result.items() if not k.endswith("_rows")}, sort_keys=True))
