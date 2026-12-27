#!/usr/bin/env python3
"""Independent exact R80 native old/desired evidence classifier (no GPU execution)."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct

SIZE, GRID, LARGE, SURVIVORS, ROW = 256, 4096, 65536, 62464, 48
RED, BLUE = (1., 0., 0.), (0., 0., 1.)
TEST = "scene::r80_splat_sort_tests::r80_actual_single_perspective_splat_global_sort"
CASES = [
    ("grid-single", True), ("grid-split", False), ("grid-empty", True),
    ("jitter-single", False), ("jitter-split", False), ("tie-single", True),
    ("tie-split", False), ("tie-reversed", True), ("unequal-single", True),
    ("unequal-reversed", True), ("ortho-single", False), ("mixed", False),
]
MODES = [("full1", "WebGpuFull", 1), ("full4", "WebGpuFull", 4),
         ("tier1", "WebGl2Downlevel", 1)]
PREP = [
    ("prep-large-single", True), ("prep-large-split", False),
    ("prep-large-empty", True), ("prep-off-axis", False),
    ("prep-combined-only", False), ("prep-projected-only", False),
    ("prep-empty-only", False),
]
ROW_RE = re.compile(
    r"R80_SPLAT_SORT_ROW name=([a-z0-9-]+) target=(true|false)"
    r" rows=(\d+) sorts=(\d+) staged=(\d+) stride=(\d+) comparisons=(\d+)"
    r" staged_bytes=(\d+) prepared=(\d+) packed_bytes=(\d+)$"
)
IMAGE_RE = re.compile(
    r"R80_SPLAT_SORT_IMAGE name=([a-z0-9-]+) width=256 height=256"
    r" covered=(\d+) center_red=(\d+) center_blue=(\d+) rgba_bytes=(\d+)$"
)
ADAPTER_RE = re.compile(
    r'R80_SPLAT_SORT_ADAPTER mode=(full1|full4|tier1) tier=(WebGpuFull|WebGl2Downlevel)'
    r' samples=(1|4) (AdapterInfo \{ name: "llvmpipe[^"]*",.+device_type: Cpu,.+backend: Vulkan \})$'
)
KEYS = ("rows", "sorts", "staged", "stride", "comparisons", "staged_bytes",
        "prepared", "packed_bytes")


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def row(data):
    return {"bytes": len(data), "sha256": sha(data)}


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


# Independently represented projection depth formula with exact f32 roundings.
# No tolerance or source EWA reimplementation: the complete conic/radius bytes
# are captured and compared against a real prior run instead.
P10 = f32(8. / (.125 - 8.))
P14 = f32(.125 * P10)
O10 = f32(-1. / (8. - .125))
O14 = f32(-.125 / (8. - .125))


def z_persp(d):
    return f32(f32(f32(-d * P10) + P14) / d)


def z_ortho(d):
    return f32(f32(-d * O10) + O14)


def depth_code(i):
    return (73 * i) & 15


def color(i):
    return ((i & 255) / 256, (i >> 8) / 256, .25)


def grid_rows(large, jitter=False):
    # Independent bucket enumeration: original input ordinal is a tie key;
    # use no production sorter, and never supply expected raw bytes as actual.
    n = LARGE if large else GRID
    indices = [((257 * j + 13) & 65535) if large else j for j in range(n)]
    need(len(set(indices)) == n, "authored ID permutation")
    if large:
        need(sum(i & 63 == 0 for i in indices) == 1024, "opacity culled count")
        need(sum(i & 63 == 1 for i in indices) == 1024, "behind culled count")
        need(sum(i & 63 == 2 for i in indices) == 1024, "offscreen culled count")
    expected = []
    for k in range(15, -1, -1):
        for i in indices:
            if depth_code(i) != k or (large and (i & 63) < 3):
                continue
            d = 1. + k / 8
            if large:
                x, y = ((i & 31) - 15) / 32, (((i >> 5) & 31) - 15) / 32
            else:
                x, y = (i % 64 - 31.5) / 32, (i // 64 - 31.5) / 32
            if jitter:
                x, y = x + .03125, y - .015625
            expected.append((color(i), x, y, z_persp(d), False))
    need(len(expected) == (SURVIVORS if large else GRID), "independent survivor count")
    return expected


def centered(rgb, d, *, ortho=False, projected=False, x=0.):
    return (rgb, x, 0., z_ortho(d) if ortho else z_persp(d), projected)


def expected_cases():
    large = grid_rows(True)
    grid = grid_rows(False)
    jitter = grid_rows(False, True)
    prep = {
        "prep-large-single": large, "prep-large-split": large, "prep-large-empty": large,
        "prep-off-axis": [centered(RED, 4., x=-.125), centered(BLUE, 2., x=-.125)],
        "prep-combined-only": [centered(RED, 4.), centered(BLUE, 2.)],
        "prep-projected-only": [centered(RED, 4., projected=True),
                                centered(BLUE, 2., projected=True)],
        "prep-empty-only": [],
    }
    gpu = {
        "grid-single": grid, "grid-split": grid, "grid-empty": grid,
        "jitter-single": jitter, "jitter-split": jitter,
        "tie-single": [centered(RED, 2.), centered(BLUE, 2.)],
        "tie-split": [centered(RED, 2.), centered(BLUE, 2.)],
        "tie-reversed": [centered(BLUE, 2.), centered(RED, 2.)],
        "unequal-single": [centered(RED, 4.), centered(BLUE, 2.)],
        "unequal-reversed": [centered(RED, 4.), centered(BLUE, 2.)],
        "ortho-single": [centered(RED, 2., ortho=True)],
        "mixed": [centered(RED, 4.), centered(BLUE, 2., projected=True)],
    }
    return prep, gpu


def parse_row(line, name, target, count, old, gpu):
    hit = ROW_RE.fullmatch(line)
    need(hit is not None and hit.group(1) == name and
         hit.group(2) == str(target).lower(), f"exact row marker {name}")
    result = dict(zip(KEYS, map(int, hit.groups()[2:]), strict=True))
    need(result["rows"] == count and result["packed_bytes"] == ROW * count
         and result["prepared"] == int(gpu), f"actual packed/common preparation {name}")
    global_sort = not target or old
    need(result["sorts"] == int(global_sort), f"actual global sort route {name}")
    if global_sort:
        need(result["staged"] == count and result["stride"] >= 52
             and result["stride"] % 4 == 0
             and result["staged_bytes"] == count * result["stride"]
             and (result["comparisons"] > 0) == (count > 1),
             f"actual staged tuples/comparator witness {name}")
    else:
        need(all(result[k] == 0 for k in
                 ("staged", "stride", "comparisons", "staged_bytes")),
             f"no global tuple staging/comparator {name}")
    return {"name": name, "target": target, **result}


def validate_packed(data, expected, tag):
    need(len(data) == len(expected) * ROW, f"complete 48-byte rows {tag}")
    for pos, (actual, want) in enumerate(zip(struct.iter_unpack("<12f", data),
                                             expected, strict=True)):
        rgb, x, y, z, projected = want
        need(all(map(math.isfinite, actual)), f"finite packed row {tag}:{pos}")
        need(actual[:3] == (x, y, z), f"independent exact center/depth {tag}:{pos}")
        need(1. <= actual[3] <= SIZE and actual[4] > 0. and actual[6] > 0.
             and actual[4] * actual[6] > actual[5] * actual[5],
             f"finite positive covariance/radius {tag}:{pos}")
        need(actual[7] == .5 and actual[8:11] == rgb and actual[11] == 1.,
             f"exact independent authored ordinal/color/opacity {tag}:{pos}")
        if projected:
            need(actual[3:7] == (12., .0625, 0., .0625),
                 f"exact independent authored projected ellipse {tag}:{pos}")


def validate_image(line, tag, name, data):
    hit = IMAGE_RE.fullmatch(line)
    need(hit is not None and hit.group(1) == tag, f"exact image marker {tag}")
    covered, red, blue, count = map(int, hit.groups()[1:])
    need(count == len(data) == SIZE * SIZE * 4, f"complete full RGBA {tag}")
    need(all(a == 255 for a in data[3::4]), f"opaque clear alpha retained {tag}")
    actual_covered = sum(any(data[i:i+3]) for i in range(0, len(data), 4))
    center = 4 * ((SIZE // 2) * SIZE + SIZE // 2)
    need((covered, red, blue) == (actual_covered, data[center], data[center+2]),
         f"actual raw marker recomputed {tag}")
    if name.startswith(("grid-", "jitter-")):
        need(covered >= GRID, f"nonempty whole grid {tag}")
    else:
        need(covered > 0, f"positive visible splats {tag}")
        if name in ("tie-reversed", "ortho-single"):
            need(red > blue + 20, f"expected red-dominant center {tag}")
        else:
            need(blue > red + 20, f"expected blue-dominant center {tag}")
    return dict(covered=covered, center_red=red, center_blue=blue, **row(data))


def marker_lines(log):
    lines = []
    for line in log.splitlines():
        if "R80_SPLAT_SORT_" not in line:
            continue
        if line.startswith("test " + TEST + " ... "):
            line = line.removeprefix("test " + TEST + " ... ")
        need(line.startswith("R80_SPLAT_SORT_"), "unexpected prefixed marker")
        lines.append(line)
    return lines


def check_terminal(log, old, exit_code):
    need("error[E" not in log and "could not compile" not in log
         and "NOT RUN:" not in log and "adapter unavailable" not in log,
         "not a compilation or capability failure")
    need(exit_code == (101 if old else 0), "actual expected cargo exit")
    need(log.count("running 1 test") == 1, "one actual selected test")
    pattern = r"test result: (FAILED|ok)\. (\d+) passed; (\d+) failed; (\d+) ignored; 0 measured; \d+ filtered out;"
    need(re.findall(pattern, log) == ([("FAILED", "0", "1", "0")] if old
                                      else [("ok", "1", "0", "0")]),
         "exact one actual terminal test outcome")
    if old:
        need(log.count("assertion \u0060left == right\u0060 failed: R80 redundant single perspective raw splat global staging/sort") == 1
             and re.search(r"(?m)^\s*left:\s*20\s*$\n\s*right:\s*0\s*$", log)
             and log.count("panicked at") == 1
             and re.search(r"(?m)^    "+re.escape(TEST)+r"\s*$", log),
             "only intended terminal legacy red after evidence")
    else:
        need("panicked at" not in log and not re.search(r"(?m)^error:", log),
             "no corrected panic")


def verify(phase, logfile, exitfile, rawdir, out, prior, prior_raw):
    old = phase == "legacy"
    need(not out.exists(), "fresh verification output")
    log_bytes = logfile.read_bytes()
    log = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", log_bytes.decode())
    exit_bytes = exitfile.read_bytes()
    need(re.fullmatch(rb"\d+\n?", exit_bytes) is not None, "literal actual exit file")
    exit_code = int(exit_bytes)
    check_terminal(log, old, exit_code)
    marks = marker_lines(log)
    cursor = 0
    trace, images, adapters, members = [], {}, {}, {}
    prep, gpu = expected_cases()

    def take():
        nonlocal cursor
        need(cursor < len(marks), "missing actual marker")
        result = marks[cursor]
        cursor += 1
        return result

    def read(name, ext):
        full = f"{name}.{ext}"
        need(full not in members, f"duplicate raw member {full}")
        path = rawdir / full
        need(path.is_file() and not path.is_symlink(), f"literal raw member {full}")
        payload = path.read_bytes()
        members[full] = row(payload)
        return payload

    large_single = None
    for name, target in PREP:
        expected = prep[name]
        trace.append(parse_row(take(), name, target, len(expected), old, False))
        packed = read(name, "packed")
        validate_packed(packed, expected, name)
        if name == "prep-large-single":
            large_single = packed
        elif name.startswith("prep-large-"):
            need(packed == large_single, f"complete large native rows match {name}")

    need(take() == "R80_SPLAT_SORT_PREP source=65536 survivors=62464 row_bytes=48 culls=3072 targets=2 healthy=5 raw=7",
         "exact preparation summary")
    for mode, tier, samples in MODES:
        a = ADAPTER_RE.fullmatch(take())
        need(a is not None and a.groups()[:3] == (mode, tier, str(samples)),
             f"actual software Vulkan adapter {mode}")
        adapters[mode] = a.group(4)
        payloads = {}
        for name, target in CASES:
            tag = f"{mode}-{name}"
            expected = gpu[name]
            trace.append(parse_row(take(), tag, target, len(expected), old, True))
            rgba = read(tag, "rgba")
            images[tag] = validate_image(take(), tag, name, rgba)
            packed = read(tag, "packed")
            validate_packed(packed, expected, tag)
            payloads[name] = (packed, rgba)
        for left, right in (("grid-single", "grid-split"), ("grid-single", "grid-empty"),
                            ("jitter-single", "jitter-split"), ("tie-single", "tie-split"),
                            ("unequal-single", "unequal-reversed")):
            need(payloads[left] == payloads[right], f"literal full packed+RGBA pair {mode}:{left}/{right}")
        need(payloads["tie-single"][1] != payloads["tie-reversed"][1],
             f"nonvacuous complete reversed-tie image {mode}")
        need(take() == f"R80_SPLAT_SORT_MODE mode={mode} targets=6 unresolved={6 if old else 0} healthy=6 buffers=12 packed=12",
             f"exact actual mode summary {mode}")
    need(len(set(adapters.values())) == 1, "same software adapter identity all3 modes")
    need(take() == f"R80_SPLAT_SORT_DONE phase={phase} targets=20 unresolved={20 if old else 0} healthy=23 rgba=36 packed=43 raw=79"
         and cursor == len(marks), "exact final marker and no extra rows")
    need(len(trace) == 43 and sum(t["target"] for t in trace) == 20
         and sum(t["target"] and t["sorts"] != 0 for t in trace) == (20 if old else 0)
         and len(images) == 36 and len(members) == 79
         and {p.name for p in rawdir.iterdir()} == set(members),
         "complete unique actual row/packed/full RGBA inventory")
    need(len({t["stride"] for t in trace if t["sorts"]}) == 1,
         "actual tuple stride consistent for retained and legacy paths")
    receipt = dict(verified=True, phase=phase, actualExit=exit_code,
                   actualLog=row(log_bytes), actualExitFile=row(exit_bytes), adapters=adapters,
                   trace=trace, images=images, rawMembers=members,
                   totalRgbaBytes=sum(v["bytes"] for k,v in members.items() if k.endswith(".rgba")),
                   totalPackedBytes=sum(v["bytes"] for k,v in members.items() if k.endswith(".packed")),
                   targetRows=20, unresolved=20 if old else 0, healthyRows=23,
                   stagedRecords=sum(t["staged"] for t in trace),
                   stagedTupleLogicalBytes=sum(t["staged_bytes"] for t in trace),
                   actualGlobalComparatorCalls=sum(t["comparisons"] for t in trace),
                   qualification="Actual native LLVMpipe CPU software Vulkan only. Logical staged tuple bytes and actual comparator calls, not physical VRAM, allocation, speed or universal throughput.")
    if prior:
        need(not old and prior_raw is not None, "prior exact join only for desired and immutable raw")
        previous = prior.read_bytes()
        old_receipt = json.loads(previous)
        need(old_receipt["verified"] and old_receipt["phase"] == "legacy"
             and old_receipt["unresolved"] == 20 and old_receipt["actualExit"] == 101
             and old_receipt["rawMembers"] == members
             and old_receipt["adapters"] == adapters,
             "exact admitted old full RGBA/packed bytes and software identity")
        need(prior_raw.is_dir() and {p.name for p in prior_raw.iterdir()} == set(members),
             "complete prior original raw member inventory")
        for key, metadata in members.items():
            path = prior_raw / key
            need(path.is_file() and not path.is_symlink(), "regular prior literal raw member")
            old_bytes, new_bytes = path.read_bytes(), (rawdir / key).read_bytes()
            need(row(old_bytes) == row(new_bytes) == metadata and old_bytes == new_bytes,
                 f"literal independently read old/current full raw equality {key}")
        for left, right in zip(old_receipt["trace"], trace, strict=True):
            need(left["name"] == right["name"] and left["target"] == right["target"],
                 "prior exact trace identity")
            if right["target"]:
                need(left["sorts"] == 1 and left["staged"] == right["rows"]
                     and right["sorts"] == right["staged"] == right["comparisons"] == 0,
                     "sole targeted removal with identical packed rows")
            else:
                need(left == right, "exact retained global-sort control")
        receipt["priorExactRawAndRetainedTrace"] = row(previous)
    out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print("R80 guard PASS", phase, "43 actual trace rows, 79 full raw payloads",
          "targets=20", f"unresolved={receipt['unresolved']}",
          f"staged={receipt['stagedRecords']}", f"comparisons={receipt['actualGlobalComparatorCalls']}")


def selftest():
    prep, gpu = expected_cases()
    need(len(prep) == 7 and len(gpu) == 12 and len(prep["prep-large-single"]) == SURVIVORS,
         "independent expected case inventory")
    need(sum(t for _, t in PREP) + 3*sum(t for _, t in CASES) == 20,
         "target count")
    need(sum(not t for _,t in PREP) + 3*sum(not t for _,t in CASES) == 23,
         "healthy count")
    rowline = ("R80_SPLAT_SORT_ROW name=prep-large-single target=true rows=62464 "
               "sorts=1 staged=62464 stride=52 comparisons=62463 staged_bytes=3248128 "
               "prepared=0 packed_bytes=2998272")
    parse_row(rowline, "prep-large-single", True, SURVIVORS, True, False)
    negatives = [
        rowline.replace("target=true", "target=false"),
        rowline.replace("comparisons=62463", "comparisons=0"),
        rowline.replace("staged=62464", "staged=62463"),
        rowline.replace("stride=52", "stride=48"),
        rowline.replace("packed_bytes=2998272", "packed_bytes=0"),
        rowline.replace("prepared=0", "prepared=1"),
        rowline.replace("sorts=1", "sorts=0"),
        rowline.replace("staged_bytes=3248128", "staged_bytes=0"),
        rowline + " extra",
    ]
    for bad in negatives:
        try:
            parse_row(bad, "prep-large-single", True, SURVIVORS, True, False)
        except AssertionError:
            continue
        raise AssertionError("synthetic malformed row admitted")
    good = (RED, 0., 0., z_persp(4.), True)
    payload = struct.pack("<12f", 0., 0., good[3], 12., .0625, 0., .0625, .5, *RED, 1.)
    validate_packed(payload, [good], "synthetic-pure")
    for offset in (2, 3, 4, 7, 8, 11):
        malformed = bytearray(payload)
        struct.pack_into("<f", malformed, offset*4, 999.)
        try:
            validate_packed(malformed, [good], "synthetic-pure-negative")
        except AssertionError:
            continue
        raise AssertionError("synthetic malformed packed bytes admitted")
    print("R80 pure classifier controls PASS; no native runtime or actual red claimed")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--phase", choices=("legacy", "desired"))
    for name in ("log", "exit-file", "raw-dir", "out", "prior", "prior-raw-dir"):
        p.add_argument("--"+name, type=Path)
    a = p.parse_args()
    if a.selftest:
        need(not a.phase and not any((a.log,a.exit_file,a.raw_dir,a.out,a.prior,a.prior_raw_dir)),
             "selftest pure only")
        selftest()
    else:
        need(a.phase and all((a.log,a.exit_file,a.raw_dir,a.out)), "complete actual input flags")
        need((a.prior is None) == (a.prior_raw_dir is None), "both prior receipt and original raw directory or neither")
        verify(a.phase,a.log,a.exit_file,a.raw_dir,a.out,a.prior,a.prior_raw_dir)


if __name__ == "__main__":
    main()
