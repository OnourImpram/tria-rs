#!/usr/bin/env python3
"""Strict independent full-frame old/corrected finite punctual radiance oracle."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct

SIZE = 129
N = SIZE * SIZE * 4
HIGH = float(2**25)
LOW = 2**-20
KINDS = ("point", "spot")
MODES = {"full1": ("WebGpuFull", 1), "full4": ("WebGpuFull", 4), "tier1": ("WebGl2Downlevel", 1)}
ROLES = ("dark", "reference-all", "reference-all-repeat", "reference-clustered",
         "reference-clustered-repeat", "factored-all", "factored-all-repeat",
         "factored-clustered", "factored-clustered-repeat")
CASES = {
    "active": (1., (1., 32.), (HIGH, LOW), True, True),
    "ordinary": (1., (1., 32.), (4., 8.), True, False),
    "zero_intensity": (1., (1., 0.), (HIGH, 0.), False, False),
    "zero_range": (0., (1., 32.), (HIGH, LOW), False, False),
    "outside_range": (.25, (1., 32.), (HIGH, LOW), False, False),
    "low_radiance": (1., (1., LOW), (.25, LOW*4.), False, False),
    "zero_color": (1., (0., 32.), (0., LOW), False, False),
}
VP = "3f800000,00000000,00000000,00000000,00000000,3f800000,00000000,00000000,00000000,00000000,bf80a4aa,bf800000,00000000,00000000,bdcdd443,00000000"
FAIL = "R67 GPU drops finite equivalent HDR punctual radiance"


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def bits(x):
    return "%08x" % struct.unpack("<I", struct.pack("<f", x))[0]


def markers(log, prefix):
    values = []
    for line in log.splitlines():
        if prefix in line:
            need(line.count(prefix) == 1, "duplicate marker " + prefix)
            values.append(line.split(prefix, 1)[1].strip())
    return values


def row(line):
    v = {}
    for token in line.split():
        need("=" in token, "non-key marker field")
        k, value = token.split("=", 1)
        need(k and value and k not in v, "duplicate/empty marker field")
        v[k] = value
    return v


def exact(actual, expected):
    need(actual == {k: str(v) for k, v in expected.items()}, ("exact marker", actual, expected))


def result(log, red=False):
    rows = [l for l in log.splitlines() if l.startswith("test result:")]
    need(len(rows) == 1, "exact selected test result count")
    want = ("FAILED.", "0 passed;", "1 failed;") if red else ("ok.", "1 passed;", "0 failed;")
    need(all(x in rows[0] for x in (*want, "0 ignored;", "0 measured;", "2 filtered out;")), "exact selected test result")
    need((FAIL in log) == red, "only expected actual old product assertion")


def analytic_expected(k, c, member):
    rad, ref, factor, hot, target = CASES[c]
    prod = f32(ref[0] * ref[1])
    need(bits(prod) == bits(f32(factor[0] * factor[1])), "equal represented dyadic radiance")
    # Independent radius/center arithmetic for plane z=-2, light z=-1.5.
    distance = .5
    radial = f32((1.-(distance/rad)**4)**2/(distance**2+1.)) if rad > distance else 0.
    need(radial == (.703125 if rad == 1. else 0.), "exact dyadic center radial")
    # The cone is exactly fully lit on axis; both factors normal wherever
    # informative. Products not arbitrary real arithmetic after quantization.
    center = f32(f32(radial*ref[1])*ref[0])
    need(bits(center) == bits(f32(f32(radial*factor[1])*factor[0])), "exact effective center radiance")
    need(center == 22.5 if hot else center <= 1e-6, "actual analytic positive/control")
    if target:
        need(factor[1] < 1e-6 and ref[1] > 1e-6 and prod == 32., "old angular/radial product cannot increase scalar over cutoff")
    need(member in ("0", "1") and (not hot or member == "1") and (rad != 0. or member == "0"), "center membership control")
    return dict(kind=k, case=c, range=bits(rad), reference_green=bits(ref[0]), reference_i=bits(ref[1]),
                factored_green=bits(factor[0]), factored_i=bits(factor[1]), product=bits(prod), radial=bits(radial),
                center=bits(center), x=64, y=64, tx=8, ty=4, tz=9, member=member, target=int(target), hot=int(hot))


def read_analytic(log):
    entries = markers(log, "R67_RADIANCE_GEOMETRY ")
    keys = [(k, c) for k in KINDS for c in CASES]
    need(len(entries) == len(keys) == 14, "complete analytic cases")
    for line, (k, c) in zip(entries, keys):
        actual = row(line)
        exact(actual, analytic_expected(k, c, actual["member"]))
    need(markers(log, "R67_RADIANCE_ANALYTIC_DONE ") == ["rows=14 targets=2 controls=12"], "analytic terminal")
    result(log)


def support(kind):
    return math.sqrt(.75) if kind == "point" else .5*math.tan(f32(.75))


def classify(images, kind, case, old_gpu):
    _, _, _, hot, target = CASES[case]
    need(set(images) == set(ROLES) and all(len(x) == N for x in images.values()), "complete full RGBA inventory")
    dark, ref, factor = images["dark"], images["reference-all"], images["factored-all"]
    base = dark[4*(SIZE*SIZE//2):4*(SIZE*SIZE//2)+4]
    need(base[0] > 0 and base[1:] == b"\x00\x00\xff" and dark == base*(SIZE*SIZE), "real fully covered uniform red panel")
    need(all(images[r] == ref for r in ROLES[1:5]), "actual reference same VP all/clustered and repeats")
    need(all(images[r] == factor for r in ROLES[5:]), "actual factorized same VP all/clustered and repeats")
    old = old_gpu and target
    need(factor == (dark if old else ref), "complete exact factored color " + kind + "/" + case)
    pos = unsat = outer = 0
    bound = support(kind)
    for y in range(SIZE):
        for x in range(SIZE):
            i = 4*(y*SIZE+x)
            rgba = ref[i:i+4]
            need(rgba[0] == base[0] and rgba[2:] == bytes((0, 255)), "other channels unchanged")
            wx = 4*(x+.5)/SIZE-2
            wy = 4*(y+.5)/SIZE-2
            if math.hypot(wx, wy) > bound+.05:
                need(rgba == base, "outside conservative full sample projected support")
                outer += 1
            if hot and abs(x-SIZE//2) <= 3 and abs(y-SIZE//2) <= 3:
                need(rgba[1] >= 16, "nonvacuous central positive ROI")
            pos += int(rgba[1] > 0)
            unsat += int(0 < rgba[1] < 255)
    need(outer > SIZE*SIZE//2 and ((pos > 100 and unsat > 10) if hot else ref == dark), "nonvacuous broad ordinary reference and negative controls")
    i=4*(SIZE*SIZE//2)+1
    return dict(dark_g=0, reference_center_g=ref[i], factored_center_g=factor[i], positive=pos,
                unsaturated=unsat, outside=outer, old=int(old))


def actual(log, raw, scope, old_gpu):
    modes = ("cpu",) if scope == "cpu" else tuple(MODES)
    keys = [(m,k,c) for m in modes for k in KINDS for c in CASES]
    files = {f"{m}-{k}-{c}-{r}.rgba" for m,k,c in keys for r in ROLES}
    need(raw.is_dir() and not raw.is_symlink() and {p.name for p in raw.iterdir()} == files and
         all(p.is_file() and not p.is_symlink() for p in raw.iterdir()), "complete exact raw paths "+scope)
    adapters = markers(log, "R67_RADIANCE_ADAPTER ")
    need(len(adapters) == (0 if scope == "cpu" else len(MODES)), "actual adapter inventory")
    for line,(mode,(tier,samples)) in zip(adapters,MODES.items()):
        need(line.startswith(f"mode={mode} tier={tier} samples={samples} hdr=Rgba16Float ") and
             "llvmpipe" in line.lower() and "backend: Vulkan" in line and "device_type: Cpu" in line, "actual native software Vulkan adapter")
    rows = markers(log, "R67_RADIANCE_ROW ")
    vp = markers(log, "R67_RADIANCE_VP ")
    control = markers(log, "R67_RADIANCE_CONTROL ")
    need(len(rows) == len(vp) == len(keys) and len(control) == (0 if scope == "cpu" else len(keys)), "all ordered actual markers")
    report = []; hashes = {}
    for i, (m,k,c) in enumerate(keys):
        _,_,_,hot,target = CASES[c]
        exact(row(vp[i]), dict(mode=m,kind=k,case=c,dark=VP,reference_all=VP,reference_clustered=VP,factored_all=VP,factored_clustered=VP))
        images = {}
        for r in ROLES:
            n=f"{m}-{k}-{c}-{r}.rgba"; b=(raw/n).read_bytes()
            hashes[n]=dict(bytes=len(b),sha256=sha(b));images[r]=b
        expected=classify(images,k,c,old_gpu)
        exact(row(rows[i]),dict(mode=m,kind=k,case=c,target=int(target),hot=int(hot),bytes=N,**expected,
                               all_clustered_exact="true",repeats_exact="true"))
        if scope == "gpu":
            exact(row(control[i]),dict(mode=m,kind=k,case=c,stats_exact="true",graph_exact="true",shadow_draws=0,native_readback="true"))
        report.append(dict(mode=m,kind=k,case=c,hot=hot,target=target,**expected))
    red = 6 if old_gpu else 0
    need(sum(x["old"] for x in report)==red, "exact target red inventory")
    n=len(keys);t=2 if scope=="cpu" else 6
    need(markers(log, "R67_RADIANCE_DONE ")==[f"scope={scope} rows={n} targets={t} controls={n-t} red={red}"], "exact completed terminal")
    result(log,old_gpu)
    return hashes,report,adapters


def verify(a):
    old=a.phase=="old"
    need(a.analytic_exit==a.cpu_exit==0 and a.gpu_exit==(101 if old else 0), "exact actual selected exits")
    read_analytic(a.analytic_log.read_text())
    cpu,cr,_=actual(a.cpu_log.read_text(),a.cpu_raw,"cpu",False)
    gpu,gr,adapters=actual(a.gpu_log.read_text(),a.gpu_raw,"gpu",old)
    targets=sorted(f"{m}-{k}-active-{r}.rgba" for m in MODES for k in KINDS for r in ROLES[5:])
    need(len(cpu)==126 and len(gpu)==378 and not set(cpu)&set(gpu) and len(targets)==24,"all 504 full native RGBA inventory")
    return dict(verified=True,phase=a.phase,analyticRows=14,cpuRows=14,gpuRows=42,gpuTargetRows=6,gpuControls=36,
                gpuRedRows=6 if old else 0,rawCount=504,rawBytes=504*N,raw={**cpu,**gpu},expectedChangedOnCorrection=targets,
                expectedRetained=480,cpu=cr,gpu=gr,adapters=adapters,effectiveVp=VP,
                qualification="Scoped no-shadow finite positive ordinary-distance point/spot radiance factorization; same physical/full-pixel backend evidence only. No timing, shadow, nonfinite or other camera claim.")


def selftest():
    # Synthetic broad non-vacuous reference inside known projected support;
    # this checks strict parser and buffer classifier only, never GPU rendering.
    positives=negatives=0
    for k in KINDS:
        for c,(_,_,_,hot,target) in CASES.items():
            dark=bytes((47,0,0,255))*SIZE*SIZE
            lit=bytearray(dark)
            if hot:
                for y in range(57,72):
                    for x in range(57,72):
                        lit[(y*SIZE+x)*4+1]=200 if (x+y)%2 else 70
            ref=bytes(lit)
            for old in (False,True):
                fact=dark if old and target else ref
                images=dict(zip(ROLES,[dark,*([ref]*4),*([fact]*4)]))
                need(classify(images,k,c,old)["old"]==int(old and target),"synthetic positive")
                positives+=1
                for mutation in ("repeat","other-channel","unknown-factored"):
                    altered=dict(images)
                    if mutation=="repeat":
                        b=bytearray(altered["factored-all-repeat"]);b[1]^=1;altered["factored-all-repeat"]=bytes(b)
                    elif mutation=="other-channel":
                        b=bytearray(ref);b[0]^=1
                        for r in ROLES[1:5]:altered[r]=bytes(b)
                    else:
                        b=bytearray(fact);b[1]^=1
                        for r in ROLES[5:]:altered[r]=bytes(b)
                    try:classify(altered,k,c,old)
                    except AssertionError:negatives+=1
                    else:raise AssertionError("synthetic mutation accepted: "+mutation)
    analytic_rows=[]
    for k in KINDS:
        for c in CASES:
            member="0" if c=="zero_range" else "1"
            v=analytic_expected(k,c,member)
            analytic_rows.append("R67_RADIANCE_GEOMETRY "+" ".join(f"{n}={x}" for n,x in v.items()))
    tail="\nR67_RADIANCE_ANALYTIC_DONE rows=14 targets=2 controls=12\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 2 filtered out; finished in 0.00s\n"
    log="\n".join(analytic_rows)+tail
    read_analytic(log);positives+=1
    for bad in (log.replace("product=42000000","product=42000001",1), "\n".join(analytic_rows[:-1])+tail, log.replace("target=1","target=0",1)):
        try:read_analytic(bad)
        except AssertionError:negatives+=1
        else:raise AssertionError("malformed analytic log accepted")
    print(f"R67_RADIANCE_SYNTHETIC_PASS positives={positives} negatives={negatives}; not native evidence")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true")
    p.add_argument("--phase",choices=("old","corrected"))
    for name in ("analytic-log","cpu-log","gpu-log","cpu-raw","gpu-raw","receipt"):p.add_argument("--"+name,type=Path)
    for name in ("analytic-exit","cpu-exit","gpu-exit"):p.add_argument("--"+name,type=int)
    a=p.parse_args()
    if a.self_test:selftest()
    else:
        r=verify(a);a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
        print("R67_RADIANCE_INDEPENDENT_PASS",r["phase"],r["gpuRedRows"],r["rawCount"])
