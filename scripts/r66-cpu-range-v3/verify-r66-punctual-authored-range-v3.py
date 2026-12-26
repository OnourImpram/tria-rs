#!/usr/bin/env python3
"""Exact finite authored point/spot support witness. Old GPU red is specific;
CPU and all healthy controls must be fully correct. No tolerance or timing."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct

SIZE = 257
LENGTH = SIZE * SIZE * 4
TINY = 1 / 2048
OUTSIDE = 3 / 4096
INSIDE = 1 / 4096
ROLES = ("dark", "reference", "all", "all-repeat", "clustered", "clustered-repeat")
CASES = {
    "zero": (0., OUTSIDE, False, False),
    "negative": (-TINY, OUTSIDE, False, False),
    "tiny_outside": (TINY, OUTSIDE, False, False),
    "tiny_inside": (TINY, INSIDE, False, True),
    "floor": (.001, OUTSIDE, False, True),
    "normal": (.004, OUTSIDE, False, True),
    "jitter_outside": (TINY, OUTSIDE, True, False),
    "jitter_inside": (TINY, INSIDE, True, True),
}
KINDS = ("point", "spot")
MODES = {"full1": ("WebGpuFull", 1), "full4": ("WebGpuFull", 4), "tier1": ("WebGl2Downlevel", 1)}
FAIL = "R66 GPU punctual light exceeds the finite authored range"


def need(b, why):
    if not b:
        raise AssertionError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def bits(x):
    return "%08x" % struct.unpack("<I", struct.pack("<f", x))[0]


def analytic(name):
    radius, axial, jitter, lit = CASES[name]
    radius = f32(radius)
    axial = f32(axial)
    # Independent ordinary symmetric 90 degree projection at z=-2.
    pix = (120 if jitter else 128, 128)
    shift = (.125, -.125) if jitter else (0., 0.)
    st = tuple(p + .5 - s for p, s in zip(pix, shift))
    represented = (f32((2 * st[0] / SIZE - 1) * 2),
                   f32((1 - 2 * st[1] / SIZE) * 2),
                   -2.)
    light = (represented[0], represented[1], f32(-2 + axial))
    actual_dist = math.dist(represented, light)
    need(actual_dist == axial and 1e-5 < axial < f32(.001), name + " exact represented depth/distance")
    need((0 < radius and axial < radius) == lit, name + " exact authored support")
    # The old shader's effective-radius window is strictly positive.
    q = axial / max(radius, f32(.001))
    old_window = (1 - q ** 4) ** 2 / (axial * axial + 1)
    need(old_window > .5, name + " legacy positive radial bound")
    # Whole plane intersection of the larger ordinary-radius positive reference
    # lies within a single known physical pixel; all other radii are <= it.
    half_support = f32(.004) * SIZE / 4
    need(half_support + .0002 < .5, "one pixel max reference support")
    cell = tuple(math.floor(x * n / SIZE) for x, n in zip(st, (16, 9)))
    raw = tuple(math.floor((x + .5) * n / SIZE) for x, n in zip(pix, (16, 9)))
    need(raw == cell and 0 <= cell[0] < 16 and 0 <= cell[1] < 9, name + " actual stable cell")
    z = math.floor(16 * math.log(2 / .1) / math.log(20 / .1))
    need(z == 9, "depth slice")
    if jitter:
        for x, n in zip(st, (16, 9)):
            u = x * n / SIZE
            need(.1 < u - math.floor(u) < .9, "strict stable interior")
    return dict(radius=radius, axial=axial, jitter=jitter, lit=lit, pix=pix,
                tile=cell, z=z, member=radius > 0., old_cluster_lit=radius > 0.)


def markers(log, label):
    out = []
    for line in log.splitlines():
        if label not in line:
            continue
        need(line.count(label) == 1, "duplicate " + label)
        out.append(line.split(label, 1)[1].strip())
    return out


def row(body):
    result = {}
    for x in body.split():
        need("=" in x, "non-key row field")
        k, v = x.split("=", 1)
        need(k and v and k not in result, "duplicate row field")
        result[k] = v
    return result


def exact_fields(got, wanted):
    need(got == {k: str(v) for k, v in wanted.items()}, (got, wanted))


def libtest(log, expected_red):
    all_lines = [l for l in log.splitlines() if l.startswith("test result:")]
    need(len(all_lines) == 1, "exact libtest result count")
    line = all_lines[0]
    want = ("FAILED.", "0 passed;", "1 failed;") if expected_red else ("ok.", "1 passed;", "0 failed;")
    need(all(w in line for w in (*want, "0 ignored;", "0 measured;", "2 filtered out;")), line)


def read_analytic(log):
    modes = [(k, c) for k in KINDS for c in CASES]
    rs = markers(log, "R66_RANGE_GEOMETRY ")
    need(len(rs) == len(modes) == 16, "complete independent analytic cases")
    for line, (kind, case) in zip(rs, modes):
        g = analytic(case)
        exact_fields(row(line), dict(
            kind=kind, case=case, range_bits=bits(g["radius"]), offset_bits=bits(g["axial"]),
            lit=int(g["lit"]), x=g["pix"][0], y=g["pix"][1], tx=g["tile"][0], ty=g["tile"][1],
            tz=g["z"], jitter=int(g["jitter"]), member=int(g["member"]),
            one_pixel="true", cpu_exact="true"))
    need(markers(log, "R66_RANGE_ANALYTIC_DONE ") == ["rows=16 outside=8 inside=8"], "analytic terminal")
    libtest(log, False)


def classify(files, name, old_gpu):
    g = analytic(name)
    need(set(files) == set(ROLES) and all(len(x) == LENGTH for x in files.values()), "full raw size/inventory")
    i = 4 * (g["pix"][1] * SIZE + g["pix"][0])
    dark, ref = files["dark"], files["reference"]
    base, pos = dark[i:i+4], ref[i:i+4]
    need(base[0] > 0 and base[1:] == bytes((0, 0, 255)), "real covered red panel")
    need(dark == base * SIZE ** 2, "complete uniform geometry")
    need(pos == bytes((base[0], 255, 0, 255)), "ordinary-radius saturated actual positive")
    need(ref == dark[:i] + pos + dark[i+4:], "exact one-pixel support")
    need(files["all"] == files["all-repeat"] and files["clustered"] == files["clustered-repeat"], "exact live repeats")
    red = old_gpu and not g["lit"]
    want_all = ref if g["lit"] or red else dark
    want_clustered = ref if g["lit"] or red and g["old_cluster_lit"] else dark
    need(files["all"] == want_all and files["clustered"] == want_clustered, "complete exact authored/old arm class " + name)
    return dict(dark_g=base[1], reference_g=pos[1], all_g=files["all"][i+1], clustered_g=files["clustered"][i+1], old=int(red))


def actual(log, raw, scope, old_gpu):
    modes = ("cpu",) if scope == "cpu" else tuple(MODES)
    rows = [(m, k, c) for m in modes for k in KINDS for c in CASES]
    expected = {f"{m}-{k}-{c}-{r}.rgba" for m, k, c in rows for r in ROLES}
    need(raw.is_dir() and {p.name for p in raw.iterdir()} == expected and all(p.is_file() and not p.is_symlink() for p in raw.iterdir()), "complete unique raw inventory " + scope)
    a = markers(log, "R66_RANGE_ADAPTER ")
    need(len(a) == (0 if scope == "cpu" else 3), "actual adapter count")
    for line, (m, (tier, samples)) in zip(a, MODES.items()):
        need(line.startswith(f"mode={m} tier={tier} samples={samples} hdr=Rgba16Float ") and "llvmpipe" in line.lower() and "device_type: Cpu" in line and "backend: Vulkan" in line, "real native software Vulkan mode")
    rs = markers(log, "R66_RANGE_ROW ")
    need(len(rs) == len(rows), "all actual case rows")
    controls = markers(log, "R66_RANGE_CONTROL ")
    need(len(controls) == (0 if scope == "cpu" else len(rows)), "actual GPU state guard count")
    vp_rows = markers(log, "R66_RANGE_CPU_EFFECTIVE_VP ")
    need(len(vp_rows) == (len(rows) if scope == "cpu" else 0), "exact effective CPU VP evidence count")
    inventory = {}
    report = []
    for i, (line, (m, k, c)) in enumerate(zip(rs, rows)):
        data = {}
        for r in ROLES:
            name = f"{m}-{k}-{c}-{r}.rgba"
            b = (raw / name).read_bytes()
            inventory[name] = dict(bytes=len(b), sha256=sha(b))
            data[r] = b
        result = classify(data, c, old_gpu)
        g = analytic(c)
        if scope == "cpu":
            vp = row(vp_rows[i])
            names = ("dark", "reference", "all", "clustered")
            need(set(vp) == {"kind", "case", "jitter_baked", *names}, "complete CPU effective VP marker")
            need(vp["kind"] == k and vp["case"] == c and vp["jitter_baked"] == str(int(g["jitter"])), "CPU authored off-axis scope")
            need(len({vp[x] for x in names}) == 1, "all actual effective CPU VP bits equal")
            words = vp["all"].split(",")
            need(len(words) == 16 and all(len(w) == 8 and all(c in "0123456789abcdef" for c in w) for w in words), "exact represented CPU VP words")
            vals = [struct.unpack("<f", struct.pack("<I", int(w, 16)))[0] for w in words]
            need(all(math.isfinite(v) for v in vals) and vals[0] > 0. and vals[5] > 0. and vals[11] == -1. and vals[15] == 0., "finite perspective effective CPU VP")
            displacement = f32(-.25 / SIZE) if g["jitter"] else 0.
            need(vals[8] == vals[9] == displacement, "actual expected authored CPU shifted projection")
        exact_fields(row(line), dict(
            mode=m, kind=k, case=c, lit=int(g["lit"]), x=g["pix"][0], y=g["pix"][1], bytes=LENGTH,
            **result, repeat_exact="true", all_full_exact="true", clustered_full_exact="true"))
        if scope == "gpu":
            exact_fields(row(controls[i]), dict(mode=m, kind=k, case=c, stats_exact="true", graph_exact="true", native_readback="true"))
        report.append(dict(mode=m, kind=k, case=c, lit=g["lit"], **result))
        if scope == "cpu":
            report[-1]["effectiveVp"] = vp["all"]
            report[-1]["jitterBaked"] = g["jitter"]
    red = 24 if old_gpu else 0
    n = len(rows)
    need(markers(log, "R66_RANGE_DONE ") == [f"scope={scope} rows={n} targets={n // 2} controls={n // 2} red={red}"], "exact actual terminal")
    need((FAIL in log) == old_gpu, "precise desired old assertion")
    need(sum(x["old"] for x in report) == red, "exact old/new classified rows")
    libtest(log, old_gpu)
    return inventory, report, a


def verify(args):
    old_gpu = args.phase == "old"
    need(args.analytic_exit == args.cpu_exit == 0 and args.gpu_exit == (101 if old_gpu else 0), "exact selected process exits")
    read_analytic(args.analytic_log.read_text())
    cpu, cr, _ = actual(args.cpu_log.read_text(), args.cpu_raw, "cpu", False)
    gpu, gr, adapters = actual(args.gpu_log.read_text(), args.gpu_raw, "gpu", old_gpu)
    need(len(cpu) == 96 and len(gpu) == 288 and not set(cpu) & set(gpu), "exact all384 complete native raw")
    expected_changes = []
    for m in MODES:
        for k in KINDS:
            for c in CASES:
                g = analytic(c)
                if not g["lit"]:
                    roles = ("all", "all-repeat")
                    if g["old_cluster_lit"]:
                        roles += ("clustered", "clustered-repeat")
                    expected_changes.extend(f"{m}-{k}-{c}-{r}.rgba" for r in roles)
    need(len(expected_changes) == 72, "exact prospective changed raw inventory")
    return dict(verified=True, phase=args.phase, analyticRows=16, cpuRows=16, gpuRows=48,
                gpuTargetRows=24, gpuControls=24, gpuRedRows=24 if old_gpu else 0,
                rawCount=384, rawBytes=LENGTH * 384, raw={**cpu, **gpu},
                expectedChangedOnCorrection=sorted(expected_changes), expectedRetained=312,
                cpu=cr, gpu=gr, adapters=adapters,
                qualification="Scoped finite authored point/spot ranges, genuine same-backend native full buffers; no timing, physical GPU, nonfinite or coincident-distance claim.")


def verify_cpu_only(args):
    # Separate setup correction lane, never substitutes for the complete
    # independent GPU baseline or the full three-selector join.
    need(args.phase == "old" and args.analytic_exit == args.cpu_exit == 0,
         "exact CPU-only old process exits")
    need(args.gpu_log is None and args.gpu_raw is None and args.gpu_exit is None,
         "CPU-only receipt cannot assert a GPU result")
    read_analytic(args.analytic_log.read_text())
    cpu, rows, _ = actual(args.cpu_log.read_text(), args.cpu_raw, "cpu", False)
    need(len(cpu) == 96 and len(rows) == 16, "all actual effective-VP CPU controls")
    return dict(verified=True, phase="old", scope="cpu-only-effective-projection",
                analyticRows=16, cpuRows=16, rawCount=96, rawBytes=LENGTH * 96,
                raw=cpu, cpu=rows, gpuEvidenceRequiredSeparately=True,
                qualification="Actual CPU authored-range controls at an identical effective VP. This is not the GPU baseline or a waiver of the previously failed V2 CPU setup.")


def self_test():
    # Synthetic parser-only byte-class proof, not native evidence.
    for c in CASES:
        g = analytic(c)
        dark = bytes((47, 0, 0, 255)) * SIZE ** 2
        i = 4 * (g["pix"][1] * SIZE + g["pix"][0])
        ref = dark[:i] + bytes((47, 255, 0, 255)) + dark[i+4:]
        for old in (False, True):
            red = old and not g["lit"]
            all_pic = ref if red or g["lit"] else dark
            cluster = ref if g["lit"] or red and g["old_cluster_lit"] else dark
            files = dict(zip(ROLES, (dark, ref, all_pic, all_pic, cluster, cluster)))
            need(classify(files, c, old)["old"] == int(red), "synthetic case")
            bad = dict(files); bad["clustered-repeat"] = bytes((1,)) + cluster[1:]
            try:
                classify(bad, c, old)
            except AssertionError:
                pass
            else:
                raise AssertionError("negative repeat mutation accepted")
            bad = dict(files); bad["reference"] = ref[:-4] + bytes((48, 0, 0, 255))
            try:
                classify(bad, c, old)
            except AssertionError:
                pass
            else:
                raise AssertionError("negative reference geometry mutation accepted")
    g = analytic("zero")
    d = bytes((47, 0, 0, 255)) * SIZE ** 2
    i = 4 * (g["pix"][1] * SIZE + g["pix"][0])
    ref = d[:i] + bytes((47, 255, 0, 255)) + d[i+4:]
    wrong = dict(zip(ROLES, (d, ref, ref, ref, ref, ref)))
    try:
        classify(wrong, "zero", True)  # Old host must exclude nonpositive radius.
    except AssertionError:
        pass
    else:
        raise AssertionError("wrong old clustered classification accepted")
    print("R66_RANGE_SYNTHETIC_GUARD_PASS 16 positives 33 negatives; not native evidence")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--cpu-only", action="store_true")
    p.add_argument("--phase", choices=("old", "corrected"))
    for k in ("analytic-log", "cpu-log", "gpu-log", "cpu-raw", "gpu-raw", "receipt"):
        p.add_argument("--" + k, type=Path)
    for k in ("analytic-exit", "cpu-exit", "gpu-exit"):
        p.add_argument("--" + k, type=int)
    a = p.parse_args()
    if a.self_test:
        self_test()
    elif a.cpu_only:
        r = verify_cpu_only(a)
        a.receipt.write_text(json.dumps(r, sort_keys=True, indent=2) + "\n")
        print("R66_RANGE_CPU_ONLY_INDEPENDENT_PASS", r["rawCount"])
    else:
        r = verify(a)
        a.receipt.write_text(json.dumps(r, sort_keys=True, indent=2) + "\n")
        print("R66_RANGE_INDEPENDENT_PASS", r["phase"], r["gpuRedRows"], r["rawCount"])
