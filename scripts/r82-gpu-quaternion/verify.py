#!/usr/bin/env python3
"""R82 native actual raw proof. No GPU execution or dependency in this auditor."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct

if not __debug__:
    raise RuntimeError("proof assertions may not be disabled")

SIZE = 129
MID = 64
ROW = 48
RGBA = SIZE * SIZE * 4
LONG, SHORT, ORTHO = 65.30390625, 1.31568603515625, 1040.3625
BLACK = (0, 0, 0, 255)
RED, BLUE = (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
MODES = (("full1", "WebGpuFull", 1), ("full4", "WebGpuFull", 4), ("tier1", "WebGl2Downlevel", 1))
H, V, C, O, E = "Horizontal", "Vertical", "Circle", "OrthoCircle", "Empty"
VAR = {H: (LONG, SHORT), V: (SHORT, LONG), C: (LONG, LONG), O: (ORTHO, ORTHO)}
# name, desired, independently predicted legacy, rows, opacity
CASES = (
    ("z-turn", V, H, 1, .5),
    ("z-negative", V, H, 1, .5),
    ("z-scaled", V, H, 1, .5),
    ("z-fallback", V, H, 1, .5),
    ("x-turn", H, V, 1, .5),
    ("identity", H, H, 1, .5),
    ("zero", H, H, 1, .5),
    ("projected-horizontal", H, H, 1, .5),
    ("projected-vertical", V, V, 1, .5),
    ("orthographic-identity", O, O, 1, .5),
    ("orthographic-rotated", O, O, 1, .5),
    ("isotropic-identity", C, C, 1, .5),
    ("below-opacity", E, E, 0, .5),
    ("above-opacity", H, H, 1, 1/128),
    ("clipped-only", E, E, 0, .5),
    ("tie-single", H, H, 2, .5),
    ("tie-split", H, H, 2, .5),
    ("tie-reversed", H, H, 2, .5),
    ("recovery", H, H, 1, .5),
)
R80_CASES = (
    "grid-single", "grid-split", "grid-empty", "jitter-single", "jitter-split",
    "tie-single", "tie-split", "tie-reversed", "unequal-single",
    "unequal-reversed", "ortho-single", "mixed",
)
R80_PREP = (
    "prep-large-single", "prep-large-split", "prep-large-empty",
    "prep-off-axis", "prep-combined-only", "prep-projected-only", "prep-empty-only",
)


def digest(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def inventory(root, expected):
    assert root.is_dir(), root
    members = {p.name for p in root.iterdir() if p.is_file() and not p.is_symlink()}
    assert len(list(root.iterdir())) == len(members)
    assert members == set(expected), (sorted(members-set(expected)), sorted(set(expected)-members))
    return {name: digest((root/name).read_bytes()) for name in sorted(members)}


def pixel(rgba, x, y):
    i = ((y+MID)*SIZE+x+MID)*4
    return tuple(rgba[i:i+4])


def inspect_packed(data, case):
    name, wanted, legacy, count, opacity = case
    assert len(data) == ROW*count
    if count == 0:
        return E
    colors = [BLUE, RED] if name == "tie-reversed" else [RED, BLUE][:count]
    found = set()
    for row, rgb in zip(struct.iter_unpack("<12f", data), colors):
        assert all(math.isfinite(x) for x in row)
        assert row[:2] == (0, 0)
        if row[6] > 32*row[4]:
            shape = H
        elif row[4] > 32*row[6]:
            shape = V
        elif name.startswith("orthographic-"):
            shape = O
        else:
            shape = C
        found.add(shape)
        depth = ((4-.125)/(8-.125) if shape == O else
                 (8*4-8*.125)/((8-.125)*4))
        assert abs(row[2]-depth) < 2e-6
        if shape == O:
            assert 96 < row[3] < 98
        else:
            assert row[3] == 25
        vx, vy = VAR[shape]
        assert abs(row[4]-1/vx) < 2e-6 and abs(row[5]) < 2e-6 and abs(row[6]-1/vy) < 2e-6
        assert row[4] > 0 and row[6] > 0 and row[4]*row[6] > row[5]*row[5]
        if shape in (C, O):
            assert row[4] == row[6]
        assert row[7] == opacity and row[8:] == (*rgb, 1.0)
    assert len(found) == 1
    return found.pop()


def inspect_rgba(data, case, shape):
    name, _, _, count, opacity = case
    assert len(data) == RGBA
    pixels = list(struct.iter_unpack("4B", data))
    assert len(pixels) == SIZE*SIZE and all(p[1] == 0 and p[3] == 255 for p in pixels)
    covered = sum(p[:3] != (0, 0, 0) for p in pixels)
    if shape == E:
        assert all(p == BLACK for p in pixels)
        return covered, len(pixels), 0
    center = pixel(data, 0, 0)
    if count == 2:
        r, _, b, _ = center
        assert r > 0 and b > 0 and covered > 0
        assert (r > b+20) if name == "tie-reversed" else (b > r+20)
        return covered, 0, 0
    assert center[0] > 0 and all(p[2] == 0 for p in pixels)
    vx, vy = VAR[shape]
    radius = 96 if shape == O else 25
    black = positive = 0
    for y in range(SIZE):
        for x in range(SIZE):
            ax, ay = abs(x-MID), abs(y-MID)
            nx, ny = max(ax-.5, 0), max(ay-.5, 0)
            fx, fy = ax+.5, ay+.5
            max_a = opacity*math.exp(-.5*(nx*nx/vx+ny*ny/vy))
            min_a = opacity*math.exp(-.5*(fx*fx/vx+fy*fy/vy))
            p = pixels[y*SIZE+x]
            if max_a < .002 or nx > radius+2 or ny > radius+2:
                assert p == BLACK, (name, "exterior", x, y, p)
                black += 1
            if min_a > .006 and fx < radius-1 and fy < radius-1:
                assert p[0] > 0, (name, "interior", x, y, p)
                positive += 1
    if shape == O:
        assert black == 0 and positive == len(pixels) and covered == len(pixels)
    else:
        assert black > 0 and positive > 0 and covered >= positive
    if name != "above-opacity":
        h = [pixel(data, x, 0)[0] for x in (-6, 6)]
        v = [pixel(data, 0, y)[0] for y in (-6, 6)]
        if shape == H:
            assert min(h) > 0 and v == [0, 0]
        elif shape == V:
            assert min(v) > 0 and h == [0, 0]
        else:
            assert min(h+v) > 0
    return covered, black, positive


def markers(log):
    rows = []
    for line in log.splitlines():
        if "R82_SPLAT_QUAT_" not in line:
            continue
        # libtest may append the first marker after an unfinished test name.
        assert line.count("R82_SPLAT_QUAT_") == 1, line
        rows.append(line[line.index("R82_SPLAT_QUAT_"):].strip())
    return rows


def terminal(log, old, code):
    if old:
        assert code == 101
        assert "R82 authored raw splat XYZW orientation" in log
        assert re.search(r"test result: FAILED\. 0 passed; 1 failed; 0 ignored;", log)
        failures = re.findall(r"^---- ([^\n]+) stdout ----$", log, re.M)
        # --nocapture writes panic immediately; the footer only has one
        # intended test failure, not a build or setup panic.
        assert len(failures) <= 1
        assert len(re.findall(r"panicked at", log)) == 1
    else:
        assert code == 0
        assert re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored;", log)
        assert "panicked at" not in log


def primary(root, old):
    expected = [f"{mode}-{c[0]}.{kind}" for mode, _, _ in MODES for c in CASES for kind in ("rgba", "packed")]
    members = inventory(root/"raw", expected)
    assert len(members) == 114
    log = (root/"primary.log").read_text()
    code = int((root/"primary.exit").read_text().strip())
    terminal(log, old, code)
    cursor = iter(markers(log))
    results = []
    for mode, tier, samples in MODES:
        adapter = next(cursor)
        assert adapter.startswith(f"R82_SPLAT_QUAT_ADAPTER mode={mode} tier={tier} samples={samples} ")
        assert 'name: "' in adapter and "llvmpipe" in adapter.lower()
        assert "device_type: Cpu" in adapter and "backend: Vulkan" in adapter
        data = {}
        gaps = 0
        for case in CASES:
            name, wanted, legacy, count, opacity = case
            if name == "recovery":
                for kind in ("rotation", "opacity", "model"):
                    assert next(cursor) == f"R82_SPLAT_QUAT_DENIED mode={mode} kind={kind} invalid_batch=true prepared=0"
            tag = f"{mode}-{name}"
            packed = (root/"raw"/f"{tag}.packed").read_bytes()
            rgba = (root/"raw"/f"{tag}.rgba").read_bytes()
            shape = inspect_packed(packed, case)
            assert shape == (legacy if old else wanted), (tag, shape, wanted, legacy)
            covered, black, positive = inspect_rgba(rgba, case, shape)
            intended = wanted != legacy
            unresolved = shape != wanted
            assert unresolved == (intended and old)
            gaps += int(unresolved)
            actual = next(cursor)
            expected = (f"R82_SPLAT_QUAT_ROW name={tag} target={str(intended).lower()} "
                        f"unresolved={str(unresolved).lower()} shape={shape} rows={count} prepared=1 "
                        f"packed_bytes={len(packed)} rgba_bytes={len(rgba)} covered={covered} "
                        f"guaranteed_black={black} guaranteed_positive={positive}")
            assert actual == expected, (actual, expected)
            data[name] = (rgba, packed)
            results.append({"mode": mode, "name": name, "shape": shape, "target": intended,
                            "unresolved": unresolved, "rows": count, "covered": covered,
                            "guaranteed_black": black, "guaranteed_positive": positive})
        for a, b in (("z-turn", "z-fallback"), ("orthographic-identity", "orthographic-rotated"),
                     ("tie-single", "tie-split"), ("identity", "recovery")):
            assert data[a] == data[b], (mode, a, b)
        assert data["tie-single"][0] != data["tie-reversed"][0]
        assert data["projected-horizontal"][0] != data["projected-vertical"][0]
        for case in CASES[:5]:
            name, wanted, legacy, _, _ = case
            opposite = "projected-vertical" if (legacy if old else wanted) == H else "projected-horizontal"
            assert data[name][0] != data[opposite][0]
        assert gaps == (5 if old else 0)
        assert next(cursor) == f"R82_SPLAT_QUAT_MODE mode={mode} targets=5 unresolved={gaps} healthy=14 denials=3 rgba=19 packed=19"
    unresolved = sum(int(r["unresolved"]) for r in results)
    assert unresolved == (15 if old else 0)
    assert next(cursor) == (f"R82_SPLAT_QUAT_DONE phase={'legacy' if old else 'desired'} targets=15 "
                            f"unresolved={unresolved} healthy=42 denials=9 rgba=57 packed=57 raw=114")
    assert next(cursor, None) is None
    return {"raw": members, "cases": results, "targets": 15, "unresolved": unresolved,
            "healthy": 42, "denials": 9, "exit": code, "log": digest(log.encode())}


def r80_expected(name):
    if name.startswith("prep-large-"):
        return [((i & 255)/256, (i >> 8)/256, .25)
                for depth in range(15, -1, -1)
                for j in range(65536)
                for i in ((257*j+13) & 65535,)
                if (73*i)&15 == depth and (i&63) >= 3]
    if name.startswith(("grid-", "jitter-")):
        return [((i & 255)/256, (i >> 8)/256, .25)
                for depth in range(15, -1, -1)
                for i in range(4096) if (73*i)&15 == depth]
    if name == "prep-empty-only":
        return []
    if name == "ortho-single":
        return [RED]
    if name == "tie-reversed":
        return [BLUE, RED]
    return [RED, BLUE]


def retained_r80(root):
    expected = [name+".packed" for name in R80_PREP]
    expected += [f"{mode}-{name}.{kind}" for mode, _, _ in MODES for name in R80_CASES for kind in ("rgba", "packed")]
    members = inventory(root/"r80-raw", expected)
    assert len(members) == 79
    log = (root/"r80.log").read_text()
    assert int((root/"r80.exit").read_text().strip()) == 0
    assert re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored;", log)
    assert log.count("R80_SPLAT_SORT_DONE phase=desired targets=20 unresolved=0 healthy=23 rgba=36 packed=43 raw=79") == 1
    for key in ["prep-large-single.packed", "prep-large-split.packed", "prep-large-empty.packed"]:
        assert members[key]["bytes"] == 62464*48
    assert members["prep-large-single.packed"] == members["prep-large-split.packed"] == members["prep-large-empty.packed"]
    for member in members:
        path = root/"r80-raw"/member
        data = path.read_bytes()
        if member.endswith(".rgba"):
            assert len(data) == 256*256*4
            px = list(struct.iter_unpack("4B", data))
            assert all(p[3] == 255 for p in px) and any(p[:3] != (0,0,0) for p in px)
            continue
        name = member.removesuffix(".packed")
        if not name.startswith("prep-"):
            name = name.split("-",1)[1]
        exp = r80_expected(name)
        assert len(data) == ROW*len(exp)
        for row, color in zip(struct.iter_unpack("<12f", data), exp):
            assert all(math.isfinite(x) for x in row)
            assert abs(row[0]) <= 1.3 and abs(row[1]) <= 1.3 and 0 <= row[2] <= 1
            assert 1 <= row[3] <= 256
            assert row[4] > 0 and row[6] > 0 and row[4]*row[6] > row[5]*row[5]
            assert row[7] == .5 and row[8:] == (*color, 1.0)
    for mode, _, _ in MODES:
        for a,b in (("grid-single","grid-split"),("grid-single","grid-empty"),
                    ("jitter-single","jitter-split"),("tie-single","tie-split"),
                    ("unequal-single","unequal-reversed")):
            for ext in ("rgba","packed"):
                assert members[f"{mode}-{a}.{ext}"] == members[f"{mode}-{b}.{ext}"]
        assert members[f"{mode}-tie-single.rgba"] != members[f"{mode}-tie-reversed.rgba"]
    return {"raw": members, "exit": 0, "log": digest(log.encode()), "retained": 79}


def retained_r14(root):
    log = (root/"r14.log").read_text()
    assert int((root/"r14.exit").read_text().strip()) == 0
    assert "panicked at" not in log
    assert re.search(r"test mixed_raw_projected_splats_use_the_same_depth_order_on_gpu \.\.\.", log)
    assert re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored;", log)
    rows = re.findall(r"(Vulkan · 1×|Vulkan · Tier1): (\d+) exact mixed raw/projected GPU ordering controls", log)
    assert rows == [("Vulkan · 1×", "24"), ("Vulkan · Tier1", "24")], rows
    return {"exit": 0, "tests": ["mixed_raw_projected_splats_use_the_same_depth_order_on_gpu"],
            "controls": 48, "log": digest(log.encode())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True, choices=("legacy", "desired"))
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--prior", type=Path)
    ap.add_argument("--historical-r80", type=Path,
                    help="optional previously admitted per-raw member digest map")
    args = ap.parse_args()
    old = args.phase == "legacy"
    result = {"phase": args.phase, "primary": primary(args.root, old),
              "r80": retained_r80(args.root), "r14": retained_r14(args.root)}
    if args.historical_r80:
        anchor = json.loads(args.historical_r80.read_text())
        assert anchor == result["r80"]["raw"]
        result["historical_r80"] = {"matched": len(anchor), "map": digest(args.historical_r80.read_bytes())}
    if args.prior:
        assert not old
        previous = primary(args.prior, True)
        current = result["primary"]["raw"]
        assert set(current) == set(previous["raw"])
        changed = {key for key in current if current[key] != previous["raw"][key]}
        wanted = {f"{mode}-{c[0]}.{ext}" for mode,_,_ in MODES for c in CASES[:5] for ext in ("rgba","packed")}
        assert changed == wanted, (changed-wanted,wanted-changed)
        assert result["r80"]["raw"] == retained_r80(args.prior)["raw"]
        assert result["r14"]["tests"] == retained_r14(args.prior)["tests"]
        result["old_current"] = {"primary_changed": 30, "primary_retained": 84, "r80_retained": 79}
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
