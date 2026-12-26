#!/usr/bin/env python3
"""Test-first exact R61 native off-axis HDR subview actual evidence classifier."""
import argparse
import hashlib
import json
import math
import re
import struct
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--log", type=Path, required=True)
ap.add_argument("--exit", type=Path, required=True)
ap.add_argument("--raw", type=Path, required=True)
ap.add_argument("--receipt", type=Path, required=True)
ap.add_argument("--backend", choices=["cpu", "gpu"], required=True)
ap.add_argument("--phase", choices=["baseline", "corrected"], required=True)
a = ap.parse_args()
expected_rc = 101 if a.phase == "baseline" else 0
assert int(a.exit.read_text().strip()) == expected_rc
log = a.log.read_text()
summary = re.findall(r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", log)
assert summary == ([("FAILED", "0", "1", "0", "0", "0")] if expected_rc else [("ok", "1", "0", "0", "0", "0")]), summary
selector = "r61_cpu_hdr_offaxis_subviews" if a.backend == "cpu" else "r61_gpu_hdr_offaxis_subviews"
assert len(re.findall(r"(?m)^test " + selector + r"\s", log)) == 1
modes = ("cpu",) if a.backend == "cpu" else ("full1", "full4")
adapters = re.findall(r"R61_HDR_ADAPTER ([^\r\n]+)", log)
if a.backend == "cpu":
    assert adapters == []
else:
    assert len(adapters) == 2
    for row, mode, samples in zip(adapters, modes, (1, 4)):
        assert row.startswith(f"mode={mode} tier=WebGpuFull samples={samples} "), row
        assert "backend: Vulkan" in row and "device_type: Cpu" in row, row
        assert re.search(r"llvmpipe|lavapipe", row, re.I), row
H = lambda b: hashlib.sha256(b).hexdigest()

def fnv(raw):
    h = 0xcbf29ce484222325
    for v in raw:
        h = ((h ^ v) * 0x100000001b3) & 0xffffffffffffffff
    return f"{h:016x}"

rows = {}
for k, row in re.findall(r"R61_HDR_(FULL|TILE|FALLBACK|POLE|OPTICAL|CACHE|TERMINAL) ([^\r\n]+)", log):
    fields = {}
    for item in row.split():
        key, val = item.split("=", 1)
        assert key not in fields, row
        fields[key] = val
    mode = fields["mode"]
    assert mode in modes
    key = (mode, k, fields.get("scenario", fields.get("name", "")), fields.get("tile", ""))
    assert key not in rows, key
    rows[key] = fields

FULL = (64, 64)
TILE = (32, 32)
QUARTERS = {"nw": (0, 0), "ne": (32, 0), "sw": (0, 32), "se": (32, 32)}
OFFSETS = {"center": (16, 16), **QUARTERS}
SCENARIOS = ("identity", "translated-roll", "foreground", "exposure")
FALLBACKS = {"jitter": "Camera", "combined": "Camera", "skew": "Camera", "wrong-eye": "Camera",
             "orthographic": "Camera", "intensity": "Intensity", "source": "Source", "post": "Post"}
BLACK = bytes((0, 0, 0, 255))
MAGENTA = bytes((255, 0, 255, 255))
seen = set()
raw_inventory = {}
def read_raw(mode, name, size):
    p = a.raw / f"{mode}-{name}.rgba"
    raw = p.read_bytes()
    assert p.is_file() and not p.is_symlink() and len(raw) == 4 * size[0] * size[1], p
    assert raw[3::4] == b"\xff" * (len(raw)//4), p
    assert p.name not in seen
    seen.add(p.name)
    raw_inventory[p.name] = H(raw)
    dep = None
    if mode == "cpu":
        p = a.raw / f"{mode}-{name}.depth-f32le"
        dep = p.read_bytes()
        assert p.is_file() and not p.is_symlink() and len(dep) == len(raw)
        assert all(math.isfinite(d[0]) and 0 <= d[0] <= 1 for d in struct.iter_unpack("<f", dep))
        assert p.name not in seen
        seen.add(p.name)
        raw_inventory[p.name] = H(dep)
    return raw, dep

def crop(raw, full, offset, size):
    if raw is None:
        return None
    x, y = offset
    w, h = size
    return b"".join(raw[4 * (row * full[0] + x):4 * (row * full[0] + x + w)] for row in range(y, y+h))

def pix(raw, size, p):
    start = 4 * (p[1] * size[0] + p[0])
    return raw[start:start + 4]

def transfer(color, exposure):
    out = []
    for c in color:
        c *= exposure
        v = 12.92*c if c <= .0031308 else 1.055*c**(1/2.4)-.055
        out.append(int(math.floor(255*v+.5)))
    return bytes(out+[255])

def check_probe(pixel, expected):
    for v, e in zip(pixel, expected):
        assert v == e if e in (0, 255) else abs(v-e) <= 1, (pixel, expected)

def take(mode, kind, scenario="", tile=""):
    return rows.pop((mode, kind, scenario, tile))

def binds(fields, **raw):
    for k, b in raw.items():
        assert fields[k] == fnv(b), (k, fields)

def target_fields(fields, desired):
    gap = desired and a.phase == "baseline"
    assert fields["status"] == ("Camera" if gap else "Applied")
    assert fields["class"] == ("gap" if gap else "exact")
    return gap

mode_receipts = {}
for mode in modes:
    n_desired, n_controls = 0, 0
    for scenario in SCENARIOS:
        full, fd = read_raw(mode, f"{scenario}-full-target", FULL)
        old_full, old_fd = read_raw(mode, f"{scenario}-full-legacy", FULL)
        fields = take(mode, "FULL", scenario)
        assert set(fields) == {"mode","scenario","status","target","legacy","probes","depth_stats"}
        assert [fields[k] for k in ("status","probes","depth_stats")] == ["Applied","4","1"]
        binds(fields, target=full, legacy=old_full)
        assert full != old_full and fd == old_fd
        n_controls += 1
        colors = [(1,0,0),(0,1,0),(0,0,1),(1,1,0)]
        if scenario == "translated-roll":
            colors = [(0,1,0),(1,1,0),(1,0,0),(0,0,1)]
        for (x,y), color in zip(QUARTERS.values(),colors):
            check_probe(pix(full,FULL,(x+16,y+16)), transfer(color,.5 if scenario=="exposure" else 1.))
        if scenario == "foreground":
            assert sum(full[i:i+4] == MAGENTA for i in range(0,len(full),4)) == 256
            for y in range(64):
                for x in range(64):
                    inside = 24 <= x < 40 and 24 <= y < 40
                    assert pix(old_full,FULL,(x,y)) == (MAGENTA if inside else BLACK)
                    if fd is not None:
                        assert pix(fd,FULL,(x,y)) == struct.pack("<f", .75 if inside else 1.0)
        else:
            assert old_full == BLACK * 4096
            if fd is not None:
                assert fd == struct.pack("<f",1.0)*4096
        for tile,offset in OFFSETS.items():
            fields = take(mode,"TILE",scenario,tile)
            assert set(fields) == {"mode","scenario","tile","status","class","target","reference","legacy","depth_stats"}
            assert fields["depth_stats"] == "1"
            target, td = read_raw(mode,f"{scenario}-{tile}-target",TILE)
            reference, rd = read_raw(mode,f"{scenario}-{tile}-reference",TILE)
            old, od = read_raw(mode,f"{scenario}-{tile}-legacy",TILE)
            binds(fields,target=target,reference=reference,legacy=old)
            assert reference == crop(full,FULL,offset,TILE)
            assert rd == crop(fd,FULL,offset,TILE) == td == od
            assert old == crop(old_full,FULL,offset,TILE)
            assert reference != old
            gap = target_fields(fields,tile!="center")
            assert target == (old if gap else reference)
            if tile=="center": n_controls += 1
            else: n_desired += 1
    for name, expected in FALLBACKS.items():
        fields=take(mode,"FALLBACK",name)
        assert set(fields)=={"mode","name","status","target","legacy","exact"}
        assert fields["status"]==expected and fields["exact"]=="1"
        target,td=read_raw(mode,f"fallback-{name}-target",TILE)
        old,od=read_raw(mode,f"fallback-{name}-legacy",TILE)
        binds(fields,target=target,legacy=old)
        assert (target,td)==(old,od)
        n_controls += 1
    for name, expected in [("north",bytes((255,0,0,255))),("south",MAGENTA)]:
        fields=take(mode,"POLE",name)
        assert set(fields)=={"mode","name","status","class","target","full","legacy"}
        full,fd=read_raw(mode,f"pole-{name}-full",(3,3))
        target,td=read_raw(mode,f"pole-{name}-target",(2,1))
        old,od=read_raw(mode,f"pole-{name}-legacy",(2,1))
        binds(fields,target=target,full=full,legacy=old)
        assert pix(full,(3,3),(1,1))==expected
        assert old==BLACK*2 and td==od
        gap=target_fields(fields,True)
        if gap: assert target==old
        else: assert pix(target,(2,1),(1,0))==expected
        n_desired += 1
    fields=take(mode,"OPTICAL")
    assert set(fields)=={"mode","status","class","glass","target","sky_only","legacy","full"}
    assert fields["glass"]=="Camera"
    full,fd=read_raw(mode,"optical-full",FULL)
    target,td=read_raw(mode,"optical-target",TILE)
    sky_only,sd=read_raw(mode,"optical-sky-only",TILE)
    old,od=read_raw(mode,"optical-legacy",TILE)
    binds(fields,target=target,sky_only=sky_only,legacy=old,full=full)
    assert target==sky_only and td==sd==od
    expected=pix(full,FULL,(16,16))
    assert expected==bytes((255,0,0,255)) and pix(old,TILE,(16,16))==BLACK
    gap=target_fields(fields,True)
    if gap: assert target==old
    else: assert pix(target,TILE,(16,16))==expected
    n_desired += 1
    fields=take(mode,"CACHE")
    assert set(fields)=={"mode","status","class","target","full","legacy"}
    full,fd=read_raw(mode,"cache-full",FULL)
    target,td=read_raw(mode,"cache-target",TILE)
    old,od=read_raw(mode,"cache-legacy",TILE)
    binds(fields,target=target,full=full,legacy=old)
    reference=crop(full,FULL,(0,0),TILE)
    assert reference!=old and td==od and td==crop(fd,FULL,(0,0),TILE)
    gap=target_fields(fields,True)
    assert target==(old if gap else reference)
    n_desired += 1
    terminal=take(mode,"TERMINAL")
    assert set(terminal)=={"mode","desired","gaps","controls"}
    assert (n_desired,n_controls)==(20,16)
    assert terminal["desired"]=="20" and terminal["controls"]=="16"
    assert terminal["gaps"]==("20" if a.phase=="baseline" else "0")
    mode_receipts[mode]={"desired":20,"controls":16,"gaps":int(terminal["gaps"]),"rgba_files":97,"depth_files":97 if mode=="cpu" else 0}
assert not rows, rows.keys()
assert len(seen) == 194
assert {p.name for p in a.raw.iterdir()}==seen
receipt={
    "schema":"tria-r61-native-offaxis-hdr-subviews-independent-v1",
    "phase":a.phase,
    "classification":"confirmed_documented_offaxis_profile_gap" if expected_rc else "confirmed_offaxis_profile_applied",
    "backend":a.backend,
    "exit":expected_rc,
    "actual_log_sha256":H(a.log.read_bytes()),
    "modes":mode_receipts,
    "adapters":adapters,
    "raw_count":len(seen),
    "raw_sha256":raw_inventory,
    "scope":"Controlled same-backend complete crop equality, independent plateau/camera controls, no cross-backend or arbitrary tiled scene parity claim.",
}
a.receipt.write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
print(json.dumps({k:v for k,v in receipt.items() if k!="raw_sha256"},sort_keys=True))
