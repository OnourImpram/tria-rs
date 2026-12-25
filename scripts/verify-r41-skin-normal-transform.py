#!/usr/bin/env python3
"""Strict R41 test-first native skin normal classifier; no renderer execution."""
import json
import pathlib
import re
import sys

PREFIX = "R41_SKIN_NORMAL_"
TERMINAL = "R41 skin normal inverse-transpose gap"
ADAPTERS = {("WebGpuFull", "1"), ("WebGpuFull", "4"), ("WebGl2Downlevel", "1")}
MOD = r"(CPU|GPU (?:WebGpuFull|WebGl2Downlevel) samples=[14])"
CASE = r"([a-z_]+)"
APP = r"(Normal|Pbr)"
RGBA = r"(\[[0-9]+, [0-9]+, [0-9]+, [0-9]+\])"
GEOMETRY = r" depth=(exact|na) pick=(exact|na) worker=(exact|na)"
WITNESS = re.compile(
    PREFIX + r"WITNESS " + MOD + r" case=" + CASE + r" appearance=" + APP
    + r" coverage=(\d+) desired_diff=(\d+) legacy_diff=(\d+) separation=(\d+)"
    + GEOMETRY + r" actual=" + RGBA + r" desired=" + RGBA + r" legacy=" + RGBA
)
CONTROL = re.compile(
    PREFIX + r"CONTROL " + MOD + r" case=" + CASE + r" appearance=" + APP
    + r" coverage=(\d+) desired_diff=(\d+)" + GEOMETRY + r" center=" + RGBA
)
ADAPTER = re.compile(
    PREFIX + r"ADAPTER (WebGpuFull|WebGl2Downlevel) samples=([14]) hdr=(\S+) (AdapterInfo \{[^\n]+\})"
)
SUMMARY = re.compile(PREFIX + r"SUMMARY (CPU|GPU) witnesses=(\d+) controls=(\d+) differing=(\d+)")
WITNESSES = {"nonuniform_single", "nonuniform_blend"}
CONTROLS = {
    "identity", "translation", "uniform_scale", "quarter_turn", "translation_blend",
    "zero_weights", "tiny_weights", "unpaired", "unbound",
}
COVERAGE = {
    "nonuniform_single": 256, "nonuniform_blend": 256, "identity": 128,
    "translation": 128, "uniform_scale": 512, "quarter_turn": 128,
    "translation_blend": 128, "zero_weights": 128, "tiny_weights": 128,
    "unpaired": 128, "unbound": 128,
}
APPEARANCES = {"Normal", "Pbr"}
TEST = {
    "cpu": "cpu_skinned_nonuniform_normals_match_baked_inverse_transpose",
    "gpu": "gpu_skinned_nonuniform_normals_match_baked_inverse_transpose",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rgba(text):
    pixel = json.loads(text)
    require(type(pixel) is list and len(pixel) == 4 and all(
        type(v) is int and 0 <= v <= 255 for v in pixel
    ) and pixel[3] == 255 and pixel != [0, 0, 0, 255], "real opaque nonblack center")
    return pixel


def normal_expected(case, legacy=False):
    if case in WITNESSES:
        return [251, 128, 158, 255] if legacy else [158, 128, 251, 255]
    if case == "quarter_turn":
        return [128, 218, 218, 255]
    return [218, 128, 218, 255]


def normal_code(pixel, case, gpu, legacy=False):
    expected = normal_expected(case, legacy)
    require(pixel[3] == 255 and all(
        abs(a - b) <= (1 if gpu else 0) for a, b in zip(pixel[:3], expected[:3])
    ), "independent analytic Normal color")


def grayscale(pixel):
    require(pixel[0] == pixel[1] == pixel[2] > 0, "neutral nonblack directional color")
    return pixel[0]


def classify(log, rc, gpu):
    require(rc in (0, 101), "only actual success or intended Rust assertion red exit")
    kind = "GPU" if gpu else "CPU"
    test = TEST[kind.lower()]
    require("NOT RUN" not in log and "could not compile" not in log, "actual runtime required")
    require(re.findall(r"(?m)^running (\d+) test(?:s)?\s*$", log) == ["1"], "one exact test ran")
    require(re.findall(r"(?m)^test (\w+) \.\.\.", log) == [test], "exact native test name")
    modes = {f"GPU {a} samples={s}" for a, s in ADAPTERS} if gpu else {"CPU"}
    want_w = {(m, c, a) for m in modes for c in WITNESSES for a in APPEARANCES}
    want_c = {(m, c, a) for m in modes for c in CONTROLS for a in APPEARANCES}
    markers = [line[line.index(PREFIX):].strip() for line in log.splitlines() if PREFIX in line]
    require(len(markers) == len(want_w) + len(want_c) + (3 if gpu else 0) + 1,
            "all exact real runtime markers")
    witnesses, controls, adapters, summaries = {}, {}, {}, []
    geo = "na" if gpu else "exact"
    for line in markers:
        if (m := WITNESS.fullmatch(line)):
            mode, case, app, cov, diff, old, sep, depth, pick, worker, actual, desired, legacy = m.groups()
            key = (mode, case, app)
            require(key in want_w and key not in witnesses, "unique exact witness key")
            cov, diff, old, sep = map(int, (cov, diff, old, sep))
            require(cov == COVERAGE[case] == sep > 0, "whole independent desired/legacy separation")
            require(depth == pick == worker == geo, "exact CPU geometry/pick/worker; GPU no depth claim")
            actual, desired, legacy = map(rgba, (actual, desired, legacy))
            if app == "Normal":
                normal_code(desired, case, gpu)
                normal_code(legacy, case, gpu, True)
            else:
                require(grayscale(desired) - grayscale(legacy) >= 20, "independent PBR directional contrast")
            if rc == 101:
                require(diff == sep and old == 0 and actual == legacy,
                        "exact old forward-normal image; no arbitrary failure")
            else:
                require(diff == 0 and old == sep and actual == desired, "exact desired image")
            witnesses[key] = {
                "key": list(key), "coverage": cov, "desired_diff": diff,
                "legacy_diff": old, "separation": sep, "depth": depth, "pick": pick,
                "worker": worker, "actual": actual, "desired": desired, "legacy": legacy,
            }
        elif (m := CONTROL.fullmatch(line)):
            mode, case, app, cov, diff, depth, pick, worker, center = m.groups()
            key = (mode, case, app)
            require(key in want_c and key not in controls, "unique exact positive control key")
            require(int(cov) == COVERAGE[case] and int(diff) == 0, "exact rectangle and same-backend control")
            require(depth == pick == worker == geo, "positive geometry/pick/worker")
            center = rgba(center)
            if app == "Normal":
                normal_code(center, case, gpu)
            else:
                grayscale(center)
            controls[key] = {
                "key": list(key), "coverage": int(cov), "desired_diff": 0,
                "depth": depth, "pick": pick, "worker": worker, "center": center,
            }
        elif (m := ADAPTER.fullmatch(line)):
            tier, samples, hdr, info = m.groups()
            key = (tier, samples)
            require(gpu and key in ADAPTERS and key not in adapters, "unique actual adapter")
            require(hdr == "Rgba16Float" and "device_type: Cpu" in info and "backend: Vulkan" in info
                    and 'driver: "llvmpipe"' in info, "strict real software Vulkan HDR adapter")
            adapters[key] = [tier, samples, hdr, info]
        elif (m := SUMMARY.fullmatch(line)):
            summaries.append((m[1], *map(int, m.groups()[1:])))
        else:
            raise ValueError("unknown or malformed marker: " + line[:160])
    require(set(witnesses) == want_w and set(controls) == want_c, "complete unique witnesses and controls")
    require(set(adapters) == (ADAPTERS if gpu else set()), "complete unique actual adapters")
    # Same actual linear matrix from one joint and from two individually
    # nonsingular joints with normalized positive unnormalized input weights.
    for mode in modes:
        for app in APPEARANCES:
            a = witnesses[(mode, "nonuniform_single", app)]
            b = witnesses[(mode, "nonuniform_blend", app)]
            require({k: v for k, v in a.items() if k != "key"} ==
                    {k: v for k, v in b.items() if k != "key"}, "exact identical represented blend")
            require(controls[(mode, "translation", app)]["center"] ==
                    controls[(mode, "translation_blend", app)]["center"], "exact positive blend control")
            for c in ("zero_weights", "tiny_weights", "unpaired", "unbound"):
                require(controls[(mode, c, app)]["center"] ==
                        controls[(mode, "identity", app)]["center"], "exact rest/unbound positive control")
    differing = len(want_w) if rc == 101 else 0
    require(summaries == [(kind, len(want_w), len(want_c), differing)]
            and SUMMARY.fullmatch(markers[-1]), "all guards before exact terminal summary")
    result = re.findall(
        r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; "
        r"(\d+) measured; (\d+) filtered out; finished in [0-9.]+s\s*$", log
    )
    expected = ("FAILED", "0", "1", "0", "0", "1") if rc == 101 else ("ok", "1", "0", "0", "0", "1")
    require(result == [expected], "exact named Rust result")
    panics = re.findall(r"(?m)^thread '[^'\n]+'(?: \(\d+\))? panicked at [^\n]*$", log)
    if rc == 101:
        require(len(panics) == 1 and re.fullmatch(
            r"thread '" + test + r"'(?: \(\d+\))? panicked at "
            r"(?:crates/tria-wgpu/)?tests/r41_skin_normal_transform\.rs:\d+:\d+:", panics[0]
        ), "only intended terminal panic")
        require(log.count(TERMINAL) == 1 and "assertion \x60left == right\x60 failed: " + TERMINAL in log,
                "exact terminal assertion")
        require(re.findall(r"(?m)^\s*left: (\d+)\s*$", log) == [str(differing)]
                and re.findall(r"(?m)^\s*right: (\d+)\s*$", log) == ["0"], "exact terminal counts")
        errors = re.findall(r'(?m)^\s+"((?:CPU|GPU (?:WebGpuFull|WebGl2Downlevel) samples=[14]) '
                            r'case=(?:nonuniform_single|nonuniform_blend) appearance=(?:Normal|Pbr))",?\s*$', log)
        expected_errors = {f"{m} case={c} appearance={a}" for m, c, a in want_w}
        require(len(errors) == len(set(errors)) == len(expected_errors) and set(errors) == expected_errors,
                "complete exact intended failure vector")
        require(log.index(markers[-1]) < log.index(panics[0]) < log.index(TERMINAL),
                "all actual guards completed before terminal panic")
        status = "confirmed_guarded_red"
    else:
        require(not panics and TERMINAL not in log and re.search(r"(?m)^ok\s*$", log),
                "named successful completion")
        status = "confirmed_no_gap"
    return {
        "status": status, "cargo_exit": rc, "mode": kind, "test": test,
        "witnesses": len(want_w), "controls": len(want_c), "differing": differing,
        "summary": list(result[0]), "witness_rows": list(witnesses.values()),
        "control_rows": list(controls.values()), "adapters": list(adapters.values()),
        "scope": "ordinary finite constant invertible positive-determinant blended joint normal transform; "
                 "independent baked geometry and Normal/PBR images on each native backend; exact CPU depth, "
                 "pixel pick and worker controls; actual software Vulkan GPU color only; no tangent, reflection, "
                 "singular/projective/extreme, arbitrary varying-pose, physical GPU or performance claim",
    }


def main(argv):
    if len(argv) != 5 or argv[1] not in ("cpu", "gpu"):
        raise SystemExit("usage: verify.py cpu|gpu <raw-log> <cargo-exit> <receipt-json>")
    log = pathlib.Path(argv[2]).read_text(errors="replace")
    result = classify(log, int(argv[3]), argv[1] == "gpu")
    pathlib.Path(argv[4]).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if not k.endswith("_rows")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
