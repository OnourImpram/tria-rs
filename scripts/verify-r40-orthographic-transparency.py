"""R40 strict actual orthographic transparency test-only classifier."""
import json
import pathlib
import re
import sys

P = "R40_ORTHO_TRANSPARENCY_"
TEST = "canonical_orthographic_transparency_is_view_depth_ordered"
TERMINAL = "R40 orthographic transparent camera pan changed depth order"
ADAPTERS = {("WebGpuFull", "1"), ("WebGpuFull", "4"), ("WebGl2Downlevel", "1")}
GPU_MODES = {f"GPU {tier} samples={samples}" for tier, samples in ADAPTERS}
ORDERS = ("blue_red", "red_blue")
MODE = r"(CPU|GPU (?:WebGpuFull|WebGl2Downlevel) samples=[14])"
KEY = MODE + r" path=(direct|stage) camera=(\w+) order=(blue_red|red_blue) repeats=(\d+)"
RGBA = r"(\[\d+, \d+, \d+, \d+\])"
WITNESS = re.compile(P + "WITNESS " + KEY
    + r" pair_diff=(\d+) diff=(\d+) legacy_diff=(\d+) separation=(\d+) coverage=(\d+) actual="
    + RGBA + r" desired=" + RGBA + r" legacy=" + RGBA
    + r" sorting=(blue_red|red_blue|na) depth=(exact|na) worker=(exact|na)")
CONTROL = re.compile(P + "CONTROL " + KEY
    + r" reference=(desired|legacy|tie|opaque) diff=(\d+) coverage=(\d+) center="
    + RGBA + r" sorting=(blue_red|red_blue|na) depth=(exact|na) worker=(exact|na)")
ADAPTER = re.compile(P + r"ADAPTER (WebGpuFull|WebGl2Downlevel) samples=([14]) hdr=(\w+) (AdapterInfo \{.*\})")
SUMMARY = re.compile(P + r"SUMMARY (CPU|GPU) witnesses=(\d+) controls=(\d+) differing=(\d+)")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def rgba(s):
    p = tuple(json.loads(s))
    require(len(p) == 4 and all(type(v) is int and 0 <= v <= 255 for v in p)
            and p[1] == 0 and p[3] == 255, "opaque red/blue probe")
    return p


def expected_probe(p, near_last):
    a, b = (188, 137) if near_last else (137, 188)
    require(abs(p[0] - a) <= 1 and abs(p[2] - b) <= 1,
            "independent analytic linear-premultiplied display probe")


def classify(log, rc, gpu):
    kind = "GPU" if gpu else "CPU"
    test = kind.lower() + "_" + TEST
    require(rc in (0, 101), "expected actual native cargo exit")
    require("NOT RUN" not in log and "could not compile" not in log and "error[E" not in log,
            "no missing adapter/compiler result")
    require(len(re.findall(r"(?m)^running 1 test\s*$", log)) == 1
            and re.search(r"(?m)^test " + test + r" \.\.\. ", log), "exact named test executed")
    modes = GPU_MODES if gpu else {"CPU"}
    want_w = {(m, "direct", c, o) for m in modes for c in ("axis", "rotated") for o in ORDERS}
    want_c = {(m, "direct", c, o) for m in modes
              for c in ("axis_shift", "rotated_shift", "combined", "custom", "perspective", "tie")
              for o in ORDERS}
    want_c |= {(m, "direct", c, "red_blue") for m in modes for c in ("opaque_axis", "opaque_shift")}
    if not gpu:
        want_w |= {("CPU", "stage", "axis", o) for o in ORDERS}
        want_c |= {("CPU", "stage", "axis_shift", o) for o in ORDERS}
    markers = [re.sub(r"^test \w+ \.\.\. ", "", l) for l in log.splitlines()]
    markers = [l for l in markers if l.startswith(P)]
    witnesses = {}
    controls = {}
    adapters = {}
    summaries = []
    geo = "na" if gpu else "exact"
    for line in markers:
        if (m := WITNESS.fullmatch(line)):
            mode, path, camera, order, repeats, pair, diff, old, sep, cov, actual, desired, legacy, sorting, depth, worker = m.groups()
            key = (mode, path, camera, order)
            require(key in want_w and key not in witnesses, "unique exact witness key")
            require(int(repeats) == (3 if path == "stage" else 1), "cold/settled/cull inventory")
            require(depth == worker == geo, "depth/worker guard")
            pair, diff, old, sep, cov = map(int, (pair, diff, old, sep, cov))
            require(pair == diff, "same-VP full-image pair equality/difference")
            require(sep == 128 and cov == 512, "independent overlap-only reference separation and union")
            actual, desired, legacy = rgba(actual), rgba(desired), rgba(legacy)
            expected_probe(desired, True)
            expected_probe(legacy, False)
            require(desired != legacy, "distinct live reference colors")
            if rc == 101:
                require(diff == sep and old == 0 and actual == legacy, "exact old distance-order image")
                require(sorting == ("na" if gpu else "red_blue"), "actual CPU Frame/Stage legacy order")
            else:
                require(diff == 0 and old == sep and actual == desired, "exact desired parallel-depth image")
                require(sorting == ("na" if gpu else "blue_red"), "actual CPU Frame/Stage depth order")
            witnesses[key] = {"key": list(key), "repeats": int(repeats), "diff": diff,
                "pair_diff": pair, "legacy_diff": old, "separation": sep, "coverage": cov, "actual": list(actual),
                "desired": list(desired), "legacy": list(legacy), "sorting": sorting,
                "depth": depth, "worker": worker}
        elif (m := CONTROL.fullmatch(line)):
            mode, path, camera, order, repeats, reference, diff, cov, center, sorting, depth, worker = m.groups()
            key = (mode, path, camera, order)
            require(key in want_c and key not in controls, "unique exact control key")
            require(int(repeats) == (3 if path == "stage" else 1), "stage extraction repeat inventory")
            require(depth == worker == geo and int(diff) == 0, "exact positive control image/depth/worker")
            cov = int(cov)
            center = rgba(center)
            if camera == "tie":
                require(reference == "tie" and cov == 384, "equal-both-metrics tie geometry")
                expected_probe(center, order == "blue_red")
                desired_sort = order
            elif camera.startswith("opaque_"):
                require(reference == "opaque" and cov == 512 and center == (255, 0, 0, 255),
                        "opaque near depth control")
                desired_sort = "na"
            elif camera in ("axis_shift", "rotated_shift"):
                require(reference == "desired" and cov == 512, "same-VP compensated control")
                expected_probe(center, True)
                desired_sort = "blue_red"
            else:
                require(camera in ("combined", "custom", "perspective") and reference == "legacy"
                        and cov == 512, "explicit legacy fallback scope")
                expected_probe(center, False)
                desired_sort = "red_blue"
            require(sorting == ("na" if gpu else desired_sort), "positive stable/legacy CPU sorting")
            controls[key] = {"key": list(key), "repeats": int(repeats), "reference": reference,
                "diff": 0, "coverage": cov, "center": list(center), "sorting": sorting,
                "depth": depth, "worker": worker}
        elif (m := ADAPTER.fullmatch(line)):
            tier, samples, hdr, info = m.groups()
            key = (tier, samples)
            require(gpu and key in ADAPTERS and key not in adapters, "unique actual adapter")
            require(hdr == "Rgba16Float" and "device_type: Cpu" in info and "backend: Vulkan" in info
                    and 'driver: "llvmpipe"' in info, "strict actual software Vulkan HDR adapter")
            adapters[key] = (hdr, info)
        elif (m := SUMMARY.fullmatch(line)):
            summaries.append((m[1], *map(int, m.groups()[1:])))
        else:
            raise ValueError("unknown/malformed marker: " + line[:180])
    require(set(witnesses) == want_w and set(controls) == want_c, "complete unique exact row inventory")
    require(set(adapters) == (ADAPTERS if gpu else set()), "complete exact adapter inventory")
    for (mode, path, camera, order), w in witnesses.items():
        c = controls[(mode, path, camera + "_shift", order)]
        require(c["center"] == w["desired"] and c["coverage"] == w["coverage"],
                "exact compensated same-VP control probe")
        require(c["repeats"] == w["repeats"], "matching Stage path inventory")
        if rc == 0:
            require(c["center"] == w["actual"], "corrected same-VP probe invariance")
    differing = len(want_w) if rc == 101 else 0
    require(summaries == [(kind, len(want_w), len(want_c), differing)]
            and SUMMARY.fullmatch(markers[-1]), "all rows precede terminal summary")
    actual_results = re.findall(
        r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; "
        r"(\d+) measured; (\d+) filtered out; finished in [0-9.]+s\s*$", log)
    expect = ("FAILED", "0", "1", "0", "0", "1") if rc == 101 else ("ok", "1", "0", "0", "0", "1")
    require(actual_results == [expect], "exact Rust named result")
    panics = re.findall(r"(?m)^thread '[^'\n]+'(?: \(\d+\))? panicked at [^\n]*$", log)
    if rc == 101:
        require(len(panics) == 1 and re.fullmatch(
            r"thread '" + test + r"'(?: \(\d+\))? panicked at "
            r"(?:crates/tria-wgpu/)?tests/r40_orthographic_transparency_order\.rs:\d+:\d+:",
            panics[0]), "only intended terminal panic")
        require(log.count(TERMINAL) == 1 and "assertion \x60left == right\x60 failed: " + TERMINAL in log,
                "exact terminal assertion")
        require(re.findall(r"(?m)^\s*left: (\d+)\s*$", log) == [str(differing)]
                and re.findall(r"(?m)^\s*right: (\d+)\s*$", log) == ["0"], "exact left/right")
        expected_errors = {f"{m} {p} {c} {o}" for m, p, c, o in want_w}
        errors = re.findall(r'(?m)^\s+"((?:CPU|GPU (?:WebGpuFull|WebGl2Downlevel) samples=[14]) '
            r'(?:direct|stage) (?:axis|rotated) (?:blue_red|red_blue))",?\s*$', log)
        require(len(errors) == len(set(errors)) == len(expected_errors) and set(errors) == expected_errors,
                "complete exact failure vector")
        require(log.index(markers[-1]) < log.index(panics[0]) < log.index(TERMINAL),
                "all real controls before terminal")
        status = "confirmed_guarded_red"
    else:
        require(not panics and TERMINAL not in log and re.search(r"(?m)^ok\s*$", log),
                "named successful completion")
        status = "confirmed_no_gap"
    return {"status": status, "cargo_exit": rc, "mode": kind, "test": test,
            "witnesses": len(want_w), "controls": len(want_c), "differing": differing,
            "summary": list(actual_results[0]), "witness_rows": list(witnesses.values()),
            "control_rows": list(controls.values()),
            "adapters": [[tier, samples, *info] for (tier, samples), info in adapters.items()],
            "scope": "ordinary finite conventional orthographic transparent center depth, exact same-VP "
                     "compensation and rotated camera, direct and Stage CPU and actual Vulkan independently; "
                     "legacy custom camera/combined/perspective and stable ties/opaque controls; no custom "
                     "shader material interleave, arbitrary triangle/OIT, physical GPU or performance claim"}


def main(argv):
    if len(argv) != 5 or argv[1] not in ("cpu", "gpu"):
        raise SystemExit("usage: guard.py cpu|gpu <raw-log> <cargo-exit> <receipt-json>")
    log = pathlib.Path(argv[2]).read_text(errors="replace")
    result = classify(log, int(argv[3]), argv[1] == "gpu")
    pathlib.Path(argv[4]).write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if not k.endswith("_rows")},sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
