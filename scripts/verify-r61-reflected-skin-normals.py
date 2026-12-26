#!/usr/bin/env python3
"""Independent R61 archive-only native reflected skin-normal classifier.

No rendering, compilation, timing, or physical-GPU claim. Require complete
actual old red or corrected green; any mixed/partial/setup result fails closed.
"""
import argparse
import hashlib
import json
import math
import re
import struct
from pathlib import Path

SIZE = 64
BLACK = bytes((0, 0, 0, 255))
CASES = (
    "reflected-single", "reflected-blend", "reflected-inactive-nonaffine",
    "reflected-uniform", "positive-nonuniform", "nonaffine-active", "identity",
    "zero-weights", "tiny-weights", "unpaired", "unbound",
)
TARGETS = frozenset(CASES[:3])
APPEARANCES = ("normal", "pbr")
MODES = {"cpu": ("cpu",), "gpu": ("full1", "full4", "downlevel1")}
TIERS = {"full1": ("WebGpuFull", 1), "full4": ("WebGpuFull", 4),
         "downlevel1": ("WebGl2Downlevel", 1)}
STEM = "reflected_nonuniform_skin_normals_match_baked_inverse_transpose"
FINAL = "R61 reflected nonuniform skin normal gap"
ADAPTER = re.compile(r"R61_SKIN_ADAPTER mode=(\S+) tier=(\S+) samples=(\d+) hdr=Rgba16Float (AdapterInfo \{ .+ \})")
ROW = re.compile(r"R61_SKIN_CASE mode=(\S+) case=(\S+) appearance=(normal|pbr) target=(true|false) coverage=(\d+) desired_diff=(\d+) legacy_diff=(\d+) contrast=(\d+) geometry=(exact|native-readback) repeat_exact=true")
DONE = re.compile(r"R61_SKIN_DONE scope=(cpu|gpu) rows=(\d+) targets=(\d+) controls=(\d+) rgba=(\d+) depth=(\d+) red=(\d+)")

def need(value, why):
    if not value:
        raise ValueError(why)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def rect(case):
    if case in TARGETS or case in ("nonaffine-active", "positive-nonuniform"):
        return 24, 24, 40, 40
    if case == "reflected-uniform":
        return 24, 16, 40, 48
    return 28, 24, 36, 40

def slope(case):
    if case in TARGETS or case == "nonaffine-active":
        return 0.25
    if case == "positive-nonuniform":
        return -0.25
    if case == "reflected-uniform":
        return 1.0
    return -1.0

def code(case, legacy=False):
    if case in TARGETS:
        n = (-4, 0, 1) if legacy else (-1, 0, 4)
    elif case == "nonaffine-active":
        n = (-4, 0, 1)
    elif case == "positive-nonuniform":
        n = (1, 0, 4)
    elif case == "reflected-uniform":
        n = (-1, 0, 1)
    else:
        n = (1, 0, 1)
    length = math.sqrt(sum(x*x for x in n))
    return tuple(math.floor((v/length+1)*127.5+0.5) for v in n)+(255,)

def pixel(data, x, y):
    off = 4*(y*SIZE+x)
    return data[off:off+4]

def difference(a, b):
    need(len(a) == len(b) == SIZE*SIZE*4, "full RGBA length")
    return sum(a[i:i+4] != b[i:i+4] for i in range(0, len(a), 4))

def check_coverage(data, case):
    need(len(data) == SIZE*SIZE*4, "full RGBA length")
    left, top, right, bottom = rect(case)
    count = 0
    for y in range(SIZE):
        for x in range(SIZE):
            p = pixel(data, x, y)
            inside = left <= x < right and top <= y < bottom
            need(p[3] == 255 and (p != BLACK) == inside, f"exact independent coverage {case} {x},{y}")
            count += inside
    return count

def check_depth(data, case):
    need(len(data) == SIZE*SIZE*4, "full CPU depth length")
    left, top, right, bottom = rect(case)
    for i, (z,) in enumerate(struct.iter_unpack("<f", data)):
        x, y = i % SIZE, i // SIZE
        inside = left <= x < right and top <= y < bottom
        if inside:
            # The exact orthographic world plane with z=-2 at x=0.
            expected = 0.5 - slope(case)*(2.0*(x+0.5)/SIZE-1.0)*0.25
            need(math.isfinite(z) and 0 < z < 1 and abs(z-expected) <= 2.0**-20, "analytic CPU covered depth")
        else:
            need(z == 1, "exact exterior CPU depth")

def check_color(data, case, appearance, legacy, scope):
    p = tuple(pixel(data, 32, 32))
    if appearance == "normal":
        expected = code(case, legacy)
        need(p[3] == 255 and max(abs(a-b) for a,b in zip(p[:3],expected[:3])) <= (0 if scope == "cpu" else 1), "independent analytical reference Normal code")
    else:
        need(p[0] == p[1] == p[2] and p[0] > 0 and p[3] == 255, "independent grayscale positive PBR reference")
    return p

def parse_log(text, scope, expected, exit_code):
    marker = []
    prefix = f"test {scope}_{STEM} ... "
    count = 0
    for line in text.splitlines():
        if line.startswith(prefix) and "R61_SKIN_" in line:
            count += 1
            line = line[len(prefix):]
        if line.startswith("R61_SKIN_"):
            marker.append(line)
        elif "R61_SKIN_" in line:
            raise ValueError("unexpected embedded marker")
    need(count == 1 and len(re.findall(r"(?m)^running 1 test$", text)) == 1, "actual libtest selected exactly one")
    terminal = re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed;", text)
    if expected == "red":
        red = 6*len(MODES[scope])
        need(exit_code == 101 and terminal == [("FAILED","0","1")] and text.count(FINAL) == 1, "exact terminal intended red")
        need(re.search(r"(?m)^\s*left: "+str(red)+r"$", text) and re.search(r"(?m)^\s*right: 0$", text), "exact final red count")
    else:
        need(exit_code == 0 and terminal == [("ok","1","0")] and FINAL not in text, "exact terminal actual green")
    need(len(marker) == 22*len(MODES[scope])+(0 if scope=="cpu" else 3)+1, "exact marker inventory")
    rows = {}
    adapters = {}
    cursor = 0
    for mode in MODES[scope]:
        if scope == "gpu":
            m = ADAPTER.fullmatch(marker[cursor]); cursor += 1
            need(m is not None and m[1] == mode and (m[2], int(m[3])) == TIERS[mode], "exact actual native tier and sample count")
            adapter = m[4]
            need('name: "llvmpipe' in adapter and 'device_type: Cpu' in adapter and 'driver: "llvmpipe"' in adapter and 'backend: Vulkan' in adapter, "actual software Vulkan adapter")
            adapters[mode] = adapter
        for case in CASES:
            for appearance in APPEARANCES:
                m = ROW.fullmatch(marker[cursor]); cursor += 1
                need(m is not None and (m[1],m[2],m[3]) == (mode,case,appearance) and (m[4]=="true") == (case in TARGETS), "strict actual row order, mode, target")
                need(m[9] == ("exact" if scope=="cpu" else "native-readback"), "actual geometry/readback/worker marker")
                rows[mode,case,appearance] = tuple(map(int,m.group(5,6,7,8)))
    m = DONE.fullmatch(marker[cursor])
    targets=6*len(MODES[scope]); rgba=72*len(MODES[scope])
    need(m is not None and m[1]==scope and tuple(map(int,m.groups()[1:])) == (22*len(MODES[scope]),targets,16*len(MODES[scope]),rgba,rgba if scope=="cpu" else 0,targets if expected=="red" else 0), "exact actual terminal inventory/classification")
    if scope=="gpu":
        need(len(set(adapters.values()))==1, "same reported software Vulkan adapter across modes")
    return rows, adapters

def audit(raw, log, scope, expected, exit_code):
    markers, adapters = parse_log(log, scope, expected, exit_code)
    files={}; rows=[]; observed={}; expected_files=set()
    def get(name):
        expected_files.add(name)
        need(name in raw, "missing actual raw "+name)
        data=raw[name]
        files[name]={"bytes":len(data),"sha256":sha(data)}
        return data
    for mode in MODES[scope]:
        for case in CASES:
            for appearance in APPEARANCES:
                stem=f"{mode}.{case}.{appearance}"
                variants=("live","desired","repeat","legacy") if case in TARGETS else ("live","desired","repeat")
                images={k:get(f"{stem}.{k}.rgba") for k in variants}
                coverages={k:check_coverage(a,case) for k,a in images.items()}
                count=coverages["live"]; need(set(coverages.values())=={count}, "all raw references same exact footprint")
                need(images["live"]==images["repeat"], "complete exact warm repeated subject")
                if scope=="cpu":
                    depths={k:get(f"{stem}.{k}.f32le") for k in variants}
                    need(all(v==depths["live"] for v in depths.values()), "all complete CPU depth raw exact")
                    check_depth(depths["live"],case)
                desired=check_color(images["desired"],case,appearance,False,scope)
                diff=difference(images["live"],images["desired"])
                contrast=old_diff=0
                if case in TARGETS:
                    legacy=check_color(images["legacy"],case,appearance,True,scope)
                    if appearance=="pbr":
                        need(desired[0]-legacy[0]>=20, "nonvacuous independent PBR light sensitivity")
                    contrast=difference(images["desired"],images["legacy"])
                    old_diff=difference(images["live"],images["legacy"])
                    need(contrast==count, "independent desired/legacy differ on complete covered geometry")
                    need((diff,old_diff)==((contrast,0) if expected=="red" else (0,contrast)), "actual live exact old/desired, no mixed classification")
                else:
                    need(diff==0, "all complete positive reference controls exact")
                need(markers[mode,case,appearance]==(count,diff,old_diff,contrast), "independent exact raw-vs-marker counts")
                observed[mode,case,appearance]=images
                rows.append({"mode":mode,"case":case,"appearance":appearance,"coverage":count,"desiredDiffering":diff,"legacyDiffering":old_diff,"contrast":contrast,"centers":{k:list(pixel(v,32,32)) for k,v in images.items()}})
        # Same represented blended matrix and zero-weight inactive non-affine
        # source: all actual subject and independent references must agree.
        for appearance in APPEARANCES:
            target=observed[mode,CASES[0],appearance]
            for case in CASES[1:3]:
                need(target==observed[mode,case,appearance],"equivalent reflected blend / inactive nonaffine exact")
            nonaffine=observed[mode,"nonaffine-active",appearance]
            need(nonaffine["live"]==target["legacy"],"active nonaffine keeps exact legacy normal")
            for case in ("zero-weights","tiny-weights","unpaired","unbound"):
                need(observed[mode,case,appearance]["live"]==observed[mode,"identity",appearance]["live"],"inactive skin exact rest reference")
    need(set(raw)==expected_files,"complete raw inventory; no extra/missing files")
    return {"verified":True,"scope":scope,"expected":expected,"exit":exit_code,"rows":rows,"actualAdapters":adapters,"raw":files,
            "rgba":sum(n.endswith(".rgba") for n in files),"depth":sum(n.endswith(".f32le") for n in files),
            "scopeNote":"Actual native selected fixture only; no timing, browser, physical device or arbitrary reflected/projective deformation claim"}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--scope",choices=("cpu","gpu"),required=True)
    p.add_argument("--raw",type=Path,required=True)
    p.add_argument("--log",type=Path,required=True)
    p.add_argument("--exit-file",type=Path,required=True)
    p.add_argument("--expect",choices=("red","green"),required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:
        paths=list(a.raw.iterdir())
        need(all(x.is_file() and not x.is_symlink() for x in paths),"raw regular file inventory")
        result=audit({x.name:x.read_bytes() for x in paths},a.log.read_text(),a.scope,a.expect,int(a.exit_file.read_text().strip()))
    except Exception as e:
        result={"verified":False,"error":str(e)}
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("rows","raw")},sort_keys=True))
    raise SystemExit(0 if result.get("verified") else 1)
if __name__=="__main__":
    main()
