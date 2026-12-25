"""Guarded R38 static authored tangent contraction baseline classifier.

Source-only tooling. Accept complete expected-red (actual exactly legacy)
or complete no-gap (actual exactly desired), with every named positive
guard and strict actual software Vulkan adapter. No mixed result accepted.
Usage: guard.py cpu|gpu <raw-log> <cargo-exit> <receipt-json>.
"""
import json
import pathlib
import re
import sys

CONSTANT = ("uniform_quarter", "uniform_eighth", "nonuniform_x", "mirror_small_x")
CANCEL = ("cancel_uniform", "cancel_nonuniform_x", "mixed_axes")
POSITIVE = ("identity", "expansion")
HANDS = ("+1.0", "-1.0", "+0.0", "-0.0")
MODES = {("WebGpuFull", "1"), ("WebGpuFull", "4"), ("WebGl2Downlevel", "1")}
MODE = r"(CPU|GPU (?:WebGpuFull|WebGl2Downlevel) samples=[14])"
RGBA = r"(\[[0-9, ]+\])"
HAND = r"([+-][01]\.0)"
PREFIX = "R38_TANGENT_"
TERMINAL = "R38 static model contraction lost authored tangent direction"
WITNESS = re.compile(
    PREFIX + "WITNESS " + MODE + r" case=(\w+) hand=" + HAND + r" kind=(Normal|Pbr)"
    r" coverage=(\d+) reference_diff=(\d+) legacy_diff=(\d+) separation=(\d+)"
    r" depth=(exact|na) pick=(exact|na) worker=(exact|na) actual=" + RGBA
    + " expected=" + RGBA + " legacy=" + RGBA
)
CONTROL = re.compile(
    PREFIX + "CONTROL " + MODE + r" case=(\w+) hand=" + HAND + r" kind=(\w+)"
    r" coverage=(\d+) reference_diff=0 depth=(exact|na) pick=(exact|na) worker=(exact|na) center=" + RGBA
)
ADAPTER = re.compile(
    PREFIX + r"ADAPTER (WebGpuFull|WebGl2Downlevel) samples=([14]) hdr=(\S+) (AdapterInfo \{[^\n]+\})"
)
SUMMARY = re.compile(PREFIX + r"SUMMARY (CPU|GPU) witnesses=(\d+) controls=(\d+) differing=(\d+)")

def require(condition, label):
    if not condition:
        raise ValueError(label)

def rgba(text):
    values = tuple(int(v.strip()) for v in text[1:-1].split(","))
    require(len(values) == 4 and all(0 <= v <= 255 for v in values) and values[3] == 255, "RGBA")
    return values

def coverage(case):
    return 1536 if case == "mixed_axes" else 1024

def normal_separation(case):
    return 768 if case == "mixed_axes" else 512 if case in CANCEL else 1024

def x_code(pixel, case, authored):
    expected = (25 if authored else 87) if case == "mirror_small_x" else (230 if authored else 168)
    require(abs(pixel[0] - expected) <= 1, "independent analytic X probe")

def classify(log, rc, gpu):
    try:
        return _classify(log, rc, gpu)
    except (ValueError, AssertionError, KeyError, TypeError) as exc:
        return {"status":"inconclusive", "cargo_exit":rc, "mode":"GPU" if gpu else "CPU", "reason":str(exc)}

def _classify(log, rc, gpu):
    require(rc in (0, 101), "actual named test exit code")
    require("NOT RUN" not in log, "missing adapter")
    kind = "GPU" if gpu else "CPU"
    test = kind.lower() + "_static_small_model_preserves_authored_tangent_direction"
    require(re.findall(r"(?m)^test (\w+) \.\.\.", log) == [test], "single exact named test")
    modes = {"CPU"} if not gpu else {f"GPU {t} samples={s}" for t,s in MODES}
    want_w, want_c = set(), set()
    for mode in modes:
        want_w.update((mode,c,h,"Normal") for c in CONSTANT for h in HANDS[:2])
        want_w.update((mode,CONSTANT[0],h,"Normal") for h in HANDS[2:])
        want_w.update((mode,c,HANDS[0],"Normal") for c in CANCEL)
        want_w.update((mode,c,HANDS[0],"Pbr") for c in (CONSTANT[0],CONSTANT[2]))
        want_c.update((mode,c,h,"Normal") for c in POSITIVE for h in HANDS)
        want_c.update((mode,c,HANDS[0],k) for c in CONSTANT+CANCEL
                      for k in ("Absent","ZeroVector","NoMap","ZeroScale"))
    n = 3 if gpu else 1
    require((len(want_w), len(want_c)) == (15*n,36*n), "expected inventory")
    markers = [line[line.index(PREFIX):].strip() for line in log.splitlines() if PREFIX in line]
    require(len(markers) == len(want_w)+len(want_c)+(3 if gpu else 0)+1, "complete marker inventory")
    witnesses, controls, adapters, ends = {}, {}, {}, []
    geometry = "na" if gpu else "exact"
    for line in markers:
        if (m := WITNESS.fullmatch(line)):
            (mode,c,hand,name,cov,ref,old,sep,depth,pick,worker,actual,expected,legacy) = m.groups()
            key = (mode,c,hand,name)
            require(key in want_w and key not in witnesses, "unique witness key")
            cov,ref,old,sep = map(int,(cov,ref,old,sep))
            require(cov==coverage(c) and depth==pick==worker==geometry and 0<sep<=cov,
                    "witness geometry/separation")
            actual,expected,legacy = map(rgba,(actual,expected,legacy))
            if name=="Normal":
                require(sep==normal_separation(c), "independent normal/cancellation separation")
                x_code(expected,c,True)
                x_code(legacy,c,False)
            else:
                require(expected[0]>legacy[0], "independent PBR directional contrast")
            if rc==101:
                require(ref==sep and old==0 and actual==legacy and actual!=expected,
                        "guarded exact legacy image and probe")
            else:
                require(ref==0 and old==sep and actual==expected and actual!=legacy,
                        "guarded exact desired image and probe")
            witnesses[key] = {"key":list(key),"coverage":cov,"reference_diff":ref,
                              "legacy_diff":old,"separation":sep,"depth":depth,"pick":pick,
                              "worker":worker,"actual":list(actual),"expected":list(expected),
                              "legacy":list(legacy)}
        elif (m := CONTROL.fullmatch(line)):
            mode,c,hand,name,cov,depth,pick,worker,center=m.groups()
            key=(mode,c,hand,name)
            require(key in want_c and key not in controls, "unique control key")
            require(int(cov)==coverage(c) and depth==pick==worker==geometry, "control geometry")
            center=rgba(center)
            if name=="Normal":
                x_code(center,c,True)
            elif name in ("Absent","ZeroVector"):
                x_code(center,c,False)
            else:
                require(name in ("NoMap","ZeroScale") and center[0] in (127,128)
                        and center[1] in (127,128) and center[2]==255,"neutral normal control")
            controls[key]={"key":list(key),"coverage":int(cov),"reference_diff":0,
                           "depth":depth,"pick":pick,"worker":worker,"center":list(center)}
        elif (m := ADAPTER.fullmatch(line)):
            tier,samples,hdr,info=m.groups()
            key=(tier,samples)
            require(gpu and key in MODES and key not in adapters, "unique adapter key")
            require(hdr=="Rgba16Float" and "device_type: Cpu" in info and "backend: Vulkan" in info
                    and 'driver: "llvmpipe"' in info, "strict actual software Vulkan adapter")
            adapters[key]=(hdr,info)
        elif (m := SUMMARY.fullmatch(line)):
            ends.append((m[1],*map(int,m.groups()[1:])))
        else:
            raise ValueError("unknown/malformed marker: "+line[:180])
    require(set(witnesses)==want_w and set(controls)==want_c, "complete unique named rows")
    require(set(adapters)==(MODES if gpu else set()),"complete actual adapter inventory")
    differing=len(want_w) if rc==101 else 0
    require(ends==[(kind,len(want_w),len(want_c),differing)]
            and SUMMARY.fullmatch(markers[-1]),"terminal summary after all guards")
    summaries=re.findall(
        r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; "
        r"(\d+) measured; (\d+) filtered out; finished in [0-9.]+s\s*$",log)
    expect=("FAILED","0","1","0","0","1") if rc==101 else ("ok","1","0","0","0","1")
    require(summaries==[expect],"exact Rust named result")
    panics=re.findall(r"(?m)^thread '[^'\n]+'(?: \(\d+\))? panicked at [^\n]*$",log)
    if rc==101:
        require(len(panics)==1 and re.fullmatch(
            r"thread '"+test+r"'(?: \(\d+\))? panicked at "
            r"(?:crates/tria-wgpu/)?tests/r38_static_small_tangent\.rs:\d+:\d+:",
            panics[0]),"single intended terminal panic")
        require(log.count(TERMINAL)==1 and "assertion \x60left == right\x60 failed: "+TERMINAL in log,
                "intended exact terminal assertion")
        require(re.findall(r"(?m)^\s*left: (\d+)\s*$",log)==[str(differing)]
                and re.findall(r"(?m)^\s*right: (\d+)\s*$",log)==["0"],"exact terminal left/right")
        wanted_errors={f"{m} {c} hand={h} kind={k}" for m,c,h,k in want_w}
        errors=re.findall(
            r'(?m)^\s+"((?:CPU|GPU (?:WebGpuFull|WebGl2Downlevel) samples=[14]) '
            r'\w+ hand=[+-][01]\.0 kind=(?:Normal|Pbr))",?\s*$',log)
        require(len(errors)==len(set(errors))==len(wanted_errors)
                and set(errors)==wanted_errors,"terminal exact failure vector")
        require(log.index(markers[-1])<log.index(panics[0])<log.index(TERMINAL),"all guards precede panic")
        status="confirmed_guarded_red"
    else:
        require(not panics and TERMINAL not in log and re.search(r"(?m)^ok\s*$",log),
                "named successful completion")
        status="confirmed_no_gap"
    return {"status":status,"cargo_exit":rc,"mode":kind,"test":test,
            "witnesses":len(want_w),"controls":len(want_c),"differing":differing,
            "summary":list(summaries[0]),"witness_rows":list(witnesses.values()),
            "control_rows":list(controls.values()),
            "adapters":[[tier,samples,*info] for (tier,samples),info in adapters.items()],
            "scope":"ordinary finite static modeled authored tangent direction, exact baked/absent and preserved true cancellation, same-backend only; no skin/morph, culling/ABI, physical GPU, arbitrary interpolation or extreme-scale claim"}

def main(argv):
    if len(argv)!=5 or argv[1] not in ("cpu","gpu"):
        raise SystemExit("usage: guard.py cpu|gpu <raw-log> <cargo-exit> <receipt-json>")
    log=pathlib.Path(argv[2]).read_text(errors="replace")
    result=classify(log,int(argv[3]),argv[1]=="gpu")
    pathlib.Path(argv[4]).write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if not k.endswith("_rows")},sort_keys=True))
    return 0 if result["status"] in ("confirmed_guarded_red","confirmed_no_gap") else 1

if __name__=="__main__":
    sys.exit(main(sys.argv))
