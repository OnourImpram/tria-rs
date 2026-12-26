#!/usr/bin/env python3
"""Strict independent R65 geometry/native raw evidence admission.

Old: all 42 declared target rows must be complete no-light images, exact
one-pixel all-light references and 24 healthy rows. Corrected: all 66 rows
must be byte-identical to the independent same-VP all-light reference.
No pixel tolerance, no partial red, no timings. Synthetic self-test is not
native evidence.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct

SIZE = 257
TILES = (16, 9)
DEPTH = 2.
RANGE = .004
MODES = {"full1": ("WebGpuFull", 1), "full4": ("WebGpuFull", 4),
         "tier1": ("WebGl2Downlevel", 1)}
KINDS = ("point", "spot")
# Deliberately independent fixed analytical table (physical pixel, screen
# shift, light displacement relative to unjittered sample, declared class).
CASES = {
    "x_pos": ((128, 128), (.25, 0), (-.0021089494163424263, 0), True, False),
    "x_neg": ((144, 128), (-.375, 0), (.002, 0), True, False),
    "y_pos": ((128, 85), (0, -.375), (0, -.0025), True, False),
    "y_neg": ((128, 171), (0, .375), (0, .0025), True, False),
    "corner": ((128, 85), (.25, -.375), (-.0015, -.0022), True, False),
    "edge": ((0, 128), (.75, 0), (-.0021089494163424263, 0), True, False),
    "outer_corner": ((0, 0), (.75, .75), (-.0015, .0015), True, False),
    "interior": ((120, 128), (.25, -.25), (0, 0), False, False),
    "same_cell": ((127, 128), (.25, 0), (0, 0), False, False),
    "reset": ((120, 128), (0, 0), (0, 0), False, False),
    "ortho": ((128, 128), (0, 0), (0, 0), False, True),
}
ROLES = ("dark", "all", "clustered", "repeat")
FAIL = "R65 Forward+ jitter tile omitted a visible punctual light"


def require(condition, why):
    if not condition:
        raise AssertionError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def tiles(xy):
    return tuple(math.floor(x * n / SIZE) for x, n in zip(xy, TILES))


def analytic(case):
    pixel, shift, displacement, target, ortho = CASES[case]
    phys = tuple(p + .5 for p in pixel)
    stable = tuple(p - s for p, s in zip(phys, shift))
    world = ((2 * stable[0] / SIZE - 1) * DEPTH,
             (1 - 2 * stable[1] / SIZE) * DEPTH, -DEPTH)
    light = (f32(world[0] + displacement[0]),
             f32(world[1] + displacement[1]), f32(-1.998))
    radius = f32(RANGE)
    distance = math.dist(world, light)
    margin = radius - distance
    require(margin > .0005 and (light[2] - world[2]) / distance > .55, case)
    b = -light[2]
    q = radius / b
    # This derives tangent extrema independently in ordinary two-dimensional
    # planes. Padded union with the legacy radius ensures strict eligibility.
    intervals = []
    for a in light[:2]:
        if ortho:
            lo, hi = (a-radius)/2, (a+radius)/2
        else:
            t = a / b
            du = q * math.sqrt(t*t + 1-q*q)
            old = radius / (b-radius)
            lo = min(t-old, (t-du)/(1-q*q))
            hi = max(t+old, (t+du)/(1-q*q))
        intervals.append((lo-.00005, hi+.00005))
    x, y = intervals
    screen = (((x[0]*.5+.5)*SIZE, (x[1]*.5+.5)*SIZE),
              ((.5-y[1]*.5)*SIZE, (.5-y[0]*.5)*SIZE))
    shifted = tuple((lo+s, hi+s) for (lo, hi), s in zip(screen, shift))
    for i, (lo, hi) in enumerate(shifted):
        require(max(0, lo) >= pixel[i] and min(SIZE, hi) <= pixel[i]+1
                and lo < phys[i] < hi, f"{case} physical support")
    st, raw = tiles(stable), tiles(phys)
    require(all(0 <= t < n for t, n in zip(raw, TILES)), case)
    require((st != raw) == target, case)
    if target:
        require(any(hi < t*SIZE/n or lo > (t+1)*SIZE/n
                    for (lo, hi), t, n in zip(screen, raw, TILES)),
                f"{case} raw tile omitted")
    outside = not all(0 <= t < n for t, n in zip(st, TILES))
    if outside:
        require(target and any(hi < -1 or lo > 1 for lo, hi in intervals),
                f"{case} fully outside stable frustum")
    return dict(pixel=list(pixel), stable=list(st), raw=list(raw), margin=margin,
                target=target, ortho=ortho, outside=outside,
                world=world, represented_light=light, bounds=intervals,
                physical_support=shifted)


def markers(log, prefix):
    rows = []
    for ln in log.splitlines():
        if prefix not in ln:
            continue
        require(ln.count(prefix) == 1, f"duplicate marker {prefix}")
        body = ln.split(prefix, 1)[1].strip()
        rows.append(body)
    return rows


def fields(body):
    row = {}
    for field in body.split():
        require("=" in field, f"not key/value: {field}")
        key, value = field.split("=", 1)
        require(key and value and key not in row, "ambiguous field")
        row[key] = value
    return row


def exact_fields(actual, expected):
    require(actual == {k: str(v) for k, v in expected.items()}, (actual, expected))


def verify_analytic(log):
    expected = [(kind, case) for kind in KINDS for case in CASES]
    rows = markers(log, "R65_JITTER_GEOMETRY ")
    require(len(rows) == 22, "analytic count")
    for body, (kind, case) in zip(rows, expected):
        row = fields(body)
        g = analytic(case)
        observed = float(row.pop("margin"))
        require(math.isfinite(observed) and abs(observed-g["margin"]) < .000001,
                f"analytic margin {kind}/{case}")
        exact_fields(row, dict(kind=kind, case=case, target=int(g["target"]),
            ortho=int(g["ortho"]), x=g["pixel"][0], y=g["pixel"][1],
            sx=g["stable"][0], sy=g["stable"][1], rx=g["raw"][0], ry=g["raw"][1],
            support_one_pixel="true", stable_grid_exact="true"))
    require(markers(log, "R65_JITTER_ANALYTIC_DONE ") ==
            ["rows=22 targets=14 controls=8"], "analytic terminal")


def classify(dark, all_light, actual, repeat, size, pixel, want_red):
    count = size*size*4
    require(all(len(b) == count for b in (dark, all_light, actual, repeat)),
            "complete RGBA length")
    at = (pixel[1]*size + pixel[0])*4
    base = dark[at:at+4]
    lit = all_light[at:at+4]
    cur = actual[at:at+4]
    require(base[0] > 0 and base[1:] == bytes((0, 0, 255)), "visible red panel")
    require(dark == base*(size*size), "full uniform covered geometry")
    require(lit[1] > 24 and lit[0] == base[0] and lit[2:] == base[2:],
            "positive independent green punctual light")
    require(all_light == dark[:at]+lit+dark[at+4:], "exact single pixel")
    require(actual == repeat, "same-frame repeat")
    require(actual == (dark if want_red else all_light), "exact admitted class")
    return dict(dark=list(base), all=list(lit), actual=list(cur),
                separation=1, reference_diff=int(want_red))


def libtest(log, failed):
    lines = [l for l in log.splitlines() if l.startswith("test result:")]
    require(len(lines) == 1, "single selected libtest terminal")
    line = lines[0]
    expect = ["FAILED.", "0 passed;", "1 failed;"] if failed else ["ok.", "1 passed;", "0 failed;"]
    require(all(x in line for x in expect) and "0 ignored;" in line and "1 filtered out;" in line,
            f"wrong selected result {line}")
    return line


def verify(args):
    expect_red = args.phase == "old"
    require(args.analytic_exit == 0 and args.gpu_exit == (101 if expect_red else 0),
            "exact analytic and native process exit")
    analytic_log = args.analytic_log.read_text()
    gpu_log = args.gpu_log.read_text()
    verify_analytic(analytic_log)
    libtest(analytic_log, False)
    libtest(gpu_log, expect_red)
    require((FAIL in gpu_log) == expect_red, "expected precise native assertion")
    adapters = markers(gpu_log, "R65_JITTER_ADAPTER ")
    require(len(adapters) == 3, "real adapter count")
    for body, (mode, (tier, samples)) in zip(adapters, MODES.items()):
        prefix = f"mode={mode} tier={tier} samples={samples} hdr=Rgba16Float "
        require(body.startswith(prefix), f"adapter/source mode {mode}")
        require("llvmpipe" in body.lower() and "device_type: Cpu" in body
                and "backend: Vulkan" in body, f"genuine Vulkan CPU adapter {mode}")
    order = [(mode, kind, case) for mode in MODES for kind in KINDS for case in CASES]
    paths = {f"{m}-{k}-{c}-{role}.rgba" for m, k, c in order for role in ROLES}
    require({p.name for p in args.raw.iterdir()} == paths
            and all(p.is_file() and not p.is_symlink() for p in args.raw.iterdir()),
            "complete 264 unique native raw files")
    rows = markers(gpu_log, "R65_JITTER_ROW ")
    require(len(rows) == len(order) == 66, "native row count")
    inventory = {}
    observations = []
    for body, (mode, kind, case) in zip(rows, order):
        geo = analytic(case)
        data = {}
        for role in ROLES:
            name = f"{mode}-{kind}-{case}-{role}.rgba"
            b = (args.raw/name).read_bytes()
            inventory[name] = dict(bytes=len(b), sha256=sha(b))
            data[role] = b
        bad = expect_red and geo["target"]
        got = classify(data["dark"], data["all"], data["clustered"], data["repeat"],
                       SIZE, geo["pixel"], bad)
        expected = dict(mode=mode, kind=kind, case=case, target=int(geo["target"]),
            x=geo["pixel"][0], y=geo["pixel"][1], bytes=SIZE*SIZE*4,
            dark_g=got["dark"][1], all_g=got["all"][1], actual_g=got["actual"][1],
            separation=1, reference_diff=int(bad), repeat_exact="true",
            stats_exact="true", graph_exact="true")
        exact_fields(fields(body), expected)
        observations.append(dict(mode=mode, kind=kind, case=case, **got))
    red = 42 if expect_red else 0
    require(markers(gpu_log, "R65_JITTER_DONE ") ==
            [f"rows=66 targets=42 controls=24 red={red}"], "exact native terminal")
    report = dict(verified=True, phase=args.phase, analytic_rows=22, native_rows=66,
        targets=42, controls=24, exact_omissions=red, raw_count=len(inventory),
        raw_bytes=sum(v["bytes"] for v in inventory.values()),
        actual_adapters=adapters, analytic_log_sha256=sha(args.analytic_log.read_bytes()),
        gpu_log_sha256=sha(args.gpu_log.read_bytes()), analytic_exit=args.analytic_exit,
        gpu_exit=args.gpu_exit, geometry={c: analytic(c) for c in CASES},
        observations=observations, raw=inventory)
    args.receipt.write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")


def synthetic():
    for case in CASES:
        analytic(case)
    sz = 5
    pixel = (2, 1)
    i = (pixel[1]*sz+pixel[0])*4
    base = bytes((50, 0, 0, 255))*sz*sz
    lit = base[:i]+bytes((50, 185, 0, 255))+base[i+4:]
    classify(base, lit, base, base, sz, pixel, True)
    classify(base, lit, lit, lit, sz, pixel, False)
    def reject(fn):
        try:
            fn()
        except AssertionError:
            return
        raise AssertionError("synthetic negative unexpectedly admitted")
    reject(lambda: classify(base, lit, lit, lit, sz, pixel, True))
    reject(lambda: classify(base, lit, base, base, sz, pixel, False))
    reject(lambda: classify(base, lit, base, lit, sz, pixel, True))
    reject(lambda: classify(base, base, base, base, sz, pixel, True))
    reject(lambda: classify(base, lit[:4]+bytes((50, 2, 0, 255))+lit[8:], base, base, sz, pixel, True))
    reject(lambda: classify(base[:-1], lit, base, base, sz, pixel, True))
    lines = []
    for k in KINDS:
        for c in CASES:
            g = analytic(c)
            line = (f"R65_JITTER_GEOMETRY kind={k} case={c} target={int(g['target'])} "
                    f"ortho={int(g['ortho'])} x={g['pixel'][0]} y={g['pixel'][1]} "
                    f"sx={g['stable'][0]} sy={g['stable'][1]} rx={g['raw'][0]} ry={g['raw'][1]} "
                    f"margin={g['margin']:.9f} support_one_pixel=true stable_grid_exact=true")
            lines.append(line)
    lines.append("R65_JITTER_ANALYTIC_DONE rows=22 targets=14 controls=8")
    log = "\n".join(lines)
    verify_analytic(log)
    reject(lambda: verify_analytic(log.replace("case=x_pos target=1", "case=x_pos target=0", 1)))
    reject(lambda: verify_analytic("\n".join(lines[1:])))
    reject(lambda: verify_analytic(log.replace("support_one_pixel=true", "support_one_pixel=false", 1)))
    print("R65 pure guard self-test PASS (synthetic only): 11 analytics, 3 positive, 9 rejected controls")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--phase", choices=("old", "corrected"))
    p.add_argument("--analytic-log", type=Path)
    p.add_argument("--gpu-log", type=Path)
    p.add_argument("--analytic-exit", type=int)
    p.add_argument("--gpu-exit", type=int)
    p.add_argument("--raw", type=Path)
    p.add_argument("--receipt", type=Path)
    a = p.parse_args()
    if a.self_test:
        synthetic()
    else:
        require(all(v is not None for v in (a.phase, a.analytic_log, a.gpu_log,
                    a.analytic_exit, a.gpu_exit, a.raw, a.receipt)), "complete evidence inputs")
        verify(a)
        print("R65 independent native raw/analytic verification PASS")
