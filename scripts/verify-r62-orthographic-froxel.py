#!/usr/bin/env python3
"""Strict independent R62 archive-only orthographic volumetric froxel classifier."""
import argparse, hashlib, json, math, re
from pathlib import Path

SIZE = 128
BLACK = bytes((0, 0, 0, 255))
WHITE = bytes((255, 255, 255, 255))
# Row order and authoring are independently specified here, not inferred
# from the renderer's result or its printed test classification.
CASES = [
    ("dir-off-center", False, .03, .8),
    ("dir-off-xshift", False, .03, .8),
    ("dir-zero-center", True, 0., .8),
    ("dir-zero-xshift", True, 0., .8),
    ("dir-plus-center", True, .03, .8),
    ("dir-plus-xshift", True, .03, .8),
    ("dir-plus-repeat", True, .03, .8),
    ("dir-minus-center", True, .03, .8),
    ("dir-minus-xshift", True, .03, .8),
    ("iso-center", True, .03, 0.),
    ("iso-xshift", True, .03, 0.),
    ("white-off-center", False, .03, 0.),
    ("white-off-yshift", False, .03, 0.),
    ("white-zero-center", True, 0., 0.),
    ("white-zero-yshift", True, 0., 0.),
    ("white-center", True, .03, 0.),
    ("white-yshift", True, .03, 0.),
    ("white-repeat", True, .03, 0.),
    ("perspective-off", False, .03, .8),
    ("perspective-plus", True, .03, .8),
    ("perspective-repeat", True, .03, .8),
    ("legacy-off", False, .03, .8),
    ("legacy-plus", True, .03, .8),
    ("legacy-repeat", True, .03, .8),
    ("scaled-off", False, .03, .8),
    ("scaled-plus", True, .03, .8),
    ("scaled-repeat", True, .03, .8),
]
FALLBACKS = [("fallback-off", False, .03, 0.),
             ("fallback-active", True, .03, 0.),
             ("fallback-explicit", False, .03, 0.),
             ("fallback-repeat", True, .03, 0.)]
MODES = (("WebGpuFull", 1), ("WebGpuFull", 4), ("WebGl2Downlevel", 1))
STEM = "actual_orthographic_froxel_parallel_directions_and_world_origins"
FINAL = "R62 canonical orthographic froxel direction and origin gap"
BOOL = r"(true|false)"
PIXEL = r"(\[\d+, \d+, \d+, \d+\])"
ROW = re.compile(r"R62_FROXEL_ROW mode=(\d+) case=(\S+) enabled=" + BOOL +
                 r" density=(\S+) aniso=(\S+) graph=" + BOOL + r" left=" + PIXEL +
                 r" right=" + PIXEL + r" bytes=(\d+) instances=1 triangles=2 draws=1 shadows=0 fence=true cold=true geometry=true")
ADAPTER = re.compile(r"R62_FROXEL_ADAPTER mode=(\d+) tier=(\S+) samples=(\d+) hdr=Rgba16Float (AdapterInfo \{ .+ \})")
DIR = re.compile(r"R62_FROXEL_TARGET mode=(\d+) kind=(dir-(?:plus|minus)-center) old=" + BOOL +
                 r" exact_shift=" + BOOL + r" left_sum=(\d+) right_sum=(\d+)")
HEIGHT = re.compile(r"R62_FROXEL_TARGET mode=(\d+) kind=height old=" + BOOL + r" exact_shift=" + BOOL)
DONE = re.compile(r"R62_FROXEL_DONE rows=85 red=(\d+) full_actual=true")


def need(v, why):
    if not v:
        raise ValueError(why)


def H(b):
    return hashlib.sha256(b).hexdigest()


def pick(data, x, y):
    i = (y * SIZE + x) * 4
    return data[i:i+4]


def roi(data):
    return [pick(data, x, y) for y in range(66, 70) for x in range(16, 20)], [
        pick(data, x, y) for y in range(66, 70) for x in range(108, 112)]


def sums(data):
    l, r = roi(data)
    need(all(p[1:] == bytes((0, 0, 255)) for p in l + r), "independent red-only probes")
    return sum(p[0] for p in l), sum(p[0] for p in r)


def red_band(data, lo, hi):
    l, r = roi(data)
    return all(p == l[0] and lo <= p[0] <= hi and p[1:] == bytes((0, 0, 255)) for p in l + r)


def gray_band(data, lo, hi):
    l, r = roi(data)
    return all(p[0] == p[1] == p[2] and lo <= p[0] <= hi and p[3] == 255 for p in l + r)


def analytic():
    sample = math.log(50 / .1) / math.log(1000) * 24 - .5
    need(21 < sample < 22, "independent axial texture center")
    t = lambda end: math.exp(-.03 * (.1 * 1000 ** (end / 24) - .1))
    trans = (22-sample)*t(22) + (sample-21)*t(23)
    phase = lambda cos, g: (1-g*g)/(4*math.pi*(1+g*g-2*g*cos)**1.5)
    rgb = lambda n: math.floor(255*(12.92*n if n <= .0031308 else 1.055*n**(1/2.4)-.055)+.5)
    c = 48 / math.sqrt(48**2 + 3**2 + 99.9**2)
    lo, hi = [rgb(16*.65*phase(x,.8)*(1-trans)) for x in (-c,c)]
    expected = {"axialSample":sample, "transmittance":trans, "whiteSrgb":rgb(trans),
                "directionRedSrgb":rgb(16*.65*phase(0,.8)*(1-trans)),
                "isotropicRedSrgb":rgb(16*.65*phase(0,0)*(1-trans)),
                "independentOldRadialLeft":lo,"independentOldRadialRight":hi}
    need(.178 < trans < .179 and (expected["whiteSrgb"],expected["directionRedSrgb"],expected["isotropicRedSrgb"]) == (117,96,215)
         and hi-lo>60, "independent analytic code/physical sensitivity")
    return expected


def audit(raw, log, rc, expected):
    expected_red = 6 if expected == "red" else 0
    expected_rc = 101 if expected == "red" else 0
    need(rc == expected_rc, "exact actual exit")
    markers = []
    prefix = "test "+STEM+" ... "
    prefix_count = 0
    for line in log.splitlines():
        if line.startswith(prefix) and "R62_FROXEL_" in line:
            line = line[len(prefix):]
            prefix_count += 1
        if line.startswith("R62_FROXEL_"):
            markers.append(line)
        elif "R62_FROXEL_" in line:
            raise ValueError("unexpected embedded marker")
    need(prefix_count == 1 and len(re.findall(r"(?m)^running 1 test$",log)) == 1,"actual one named selector")
    counts = re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s\s*$",log)
    need(counts==[("FAILED","0","1","0","0","1") if expected_red else ("ok","1","0","0","0","1")],"exact libtest completion")
    panics=re.findall(r"(?m)^thread '[^'\n]+'(?: \(\d+\))? panicked at [^\n]*$",log)
    if expected_red:
        need(len(panics)==1 and re.fullmatch(r"thread '"+STEM+r"'(?: \(\d+\))? panicked at (?:crates/tria-wgpu/)?tests/r62_orthographic_froxel\.rs:\d+:\d+:",panics[0]),"sole intended terminal panic")
        need(log.count(FINAL)==1 and "assertion `left == right` failed: "+FINAL in log
             and re.findall(r"(?m)^\s*left: (\d+)\s*$",log)==["6"]
             and re.findall(r"(?m)^\s*right: (\d+)\s*$",log)==["0"],"exact intended terminal assertion")
    else:
        need(not panics and FINAL not in log and re.search(r"(?m)^ok\s*$",log),"named actual success")
    # 3 adapters, 85 captures, 6 target rows, 3 mode controls, one done.
    need(len(markers)==98,"complete exact marker count")
    cursor=0
    inventory={}
    actual_adapters=[]
    details={}
    for mode,(tier,samples) in enumerate(MODES):
        a=ADAPTER.fullmatch(markers[cursor]);cursor+=1
        need(a and (int(a[1]),a[2],int(a[3]))==(mode,tier,samples),"actual native tier/sample/HDR")
        need('name: "llvmpipe' in a[4] and 'device_type: Cpu' in a[4] and 'driver: "llvmpipe"' in a[4] and 'backend: Vulkan' in a[4],"actual software Vulkan identity")
        actual_adapters.append(a[4])
        frames={}
        for name, enabled, density, g in CASES+(FALLBACKS if mode==2 else []):
            m=ROW.fullmatch(markers[cursor]);cursor+=1
            need(m is not None and (int(m[1]),m[2],m[3]=="true",float(m[4]),float(m[5]),m[6]=="true",int(m[9]))==
                 (mode,name,enabled,density,g,enabled and mode!=2,SIZE*SIZE*4),"actual source row/graph/fence/geometry "+name)
            file=f"mode{mode}-{name}.rgba";need(file in raw,"missing full raw "+file)
            b=raw[file]
            need(len(b)==SIZE*SIZE*4 and b[3::4]==bytes([255])*(SIZE*SIZE),"complete opaque RGBA "+file)
            need(list(pick(b,18,68))==json.loads(m[7]) and list(pick(b,110,68))==json.loads(m[8]),"actual raw/probe marker "+file)
            frames[name]=b;inventory[file]={"bytes":len(b),"sha256":H(b)}
        for n in ("dir-off-center","dir-off-xshift","dir-zero-center","dir-zero-xshift","perspective-off","legacy-off","scaled-off"):
            need(frames[n]==BLACK*(SIZE*SIZE),"disabled/zero black complete "+n)
        for n in ("white-off-center","white-off-yshift","white-zero-center","white-zero-yshift"):
            need(frames[n]==WHITE*(SIZE*SIZE),"disabled/zero white complete "+n)
        for original,repeat in (("dir-plus-center","dir-plus-repeat"),("white-center","white-repeat"),("perspective-plus","perspective-repeat"),("legacy-plus","legacy-repeat"),("scaled-plus","scaled-repeat")):
            need(frames[original]==frames[repeat],"complete cold actual repeat "+original)
        need(frames["iso-center"]==frames["iso-xshift"],"exact isotropic same-world control")
        if mode==2:
            for n in ("dir-plus-center","dir-plus-xshift","dir-minus-center","dir-minus-xshift","iso-center","perspective-plus","legacy-plus","scaled-plus"):
                need(frames[n]==BLACK*(SIZE*SIZE),"explicit zero legacy fog downlevel "+n)
            need(frames["white-center"]==frames["white-yshift"]==WHITE*(SIZE*SIZE),"actual unsupported froxel white bypass")
            need(frames["fallback-active"]==frames["fallback-explicit"]==frames["fallback-repeat"]!=frames["fallback-off"],"actual positive Exp2 fallback exact complete control")
            need(markers[cursor]=="R62_FROXEL_CONTROL mode=2 kind=downlevel complete=true fallback_positive=true","exact downlevel control marker");cursor+=1
            details[str(mode)]={"classification":"healthy_downlevel","rows":31,
                                "fallbackDifferingPixels":sum(frames["fallback-active"][i:i+4]!=frames["fallback-off"][i:i+4] for i in range(0,SIZE*SIZE*4,4))}
            continue
        need(red_band(frames["iso-center"],212,218),"independent physical isotropic nonvacuous control")
        targets=[]
        for name,shift,sign in (("dir-plus-center","dir-plus-xshift",1),("dir-minus-center","dir-minus-xshift",-1)):
            l,r=sums(frames[name])
            exact=frames[name]==frames[shift]
            old=sign*(r-l)>=20*16 and not exact
            green=red_band(frames[name],93,99) and exact
            need(old!=green and old==(expected=="red"),"actual independent directional classification "+name)
            m=DIR.fullmatch(markers[cursor]);cursor+=1
            need(m and (int(m[1]),m[2],m[3]=="true",m[4]=="true",int(m[5]),int(m[6]))==(mode,name,old,exact,l,r),"actual directional markers")
            targets.append({"kind":name,"old":old,"completeSameWorldExact":exact,"leftRedSum":l,"rightRedSum":r})
        l,r=sums(frames["perspective-plus"])
        need(r-l>=12*16,"healthy actual perspective directional positive")
        l,r=sums(frames["scaled-plus"])
        need(r-l>=20*16,"healthy actual noncanonical radial positive")
        need((frames["scaled-plus"]==frames["dir-plus-center"])==(expected=="red"),"same VP noncanonical remains legacy route")
        need(frames["legacy-plus"]!=frames["legacy-off"],"actual finite combined-only positive")
        need(markers[cursor]==f"R62_FROXEL_CONTROL mode={mode} kind=noncanonical complete=true perspective_positive=true legacy_positive=true scaled_positive=true","exact independent positive controls marker");cursor+=1
        center,shift=frames["white-center"],frames["white-yshift"]
        need(gray_band(center,114,120),"independent analytic below-ground transmittance")
        l,r=roi(center);sl,sr=roi(shift)
        old=center!=shift and all(a[0]==a[1]==a[2] and a[0]-b[0]>=15 for a,b in zip(sl+sr,l+r))
        green=center==shift and gray_band(shift,114,120)
        need(old!=green and old==(expected=="red"),"actual independent height-origin classification")
        m=HEIGHT.fullmatch(markers[cursor]);cursor+=1
        need(m and (int(m[1]),m[2]=="true",m[3]=="true")==(mode,old,center==shift),"exact actual height marker")
        targets.append({"kind":"height","old":old,"completeSameWorldExact":center==shift,"center":list(pick(center,18,68)),"shift":list(pick(shift,18,68)),
                        "minPositiveAttenuationDelta":min(a[0]-b[0] for a,b in zip(sl+sr,l+r))})
        if expected=="green":
            need(frames["dir-plus-center"]==frames["dir-minus-center"],"parallel zero cosine exact either signed X light")
        details[str(mode)]={"classification":"guarded_red" if expected_red else "guarded_green","rows":27,"targets":targets,"perspectivePositive":True,"noncanonicalPositive":True,"legacyPositive":True}
    m=DONE.fullmatch(markers[cursor])
    need(m and int(m[1])==expected_red and cursor==len(markers)-1,"exact actual terminal witnessed inventory")
    if expected_red:need(log.index(markers[-1])<log.index(panics[0]),"actual all controls before sole terminal panic")
    need(len(set(actual_adapters))==1,"actual identical reported native adapter across modes")
    need(set(inventory)==set(raw) and len(inventory)==85,"complete exact all raw inventory")
    return {"verified":True,"classification":expected,"actualExit":rc,"redTargets":expected_red,
            "rawFiles":85,"actualAdapters":actual_adapters,"analytic":analytic(),"modes":details,"raw":inventory,
            "scope":"Actual native Full1/Full4 software Vulkan canonical orthographic froxel direction and world origins; cold same-world VP fixtures, nonvacuous analytic transmittance and independent old path controls; no arbitrary camera, temporal reprojection, physical GPU, browser or performance claim"}


def main():
    p=argparse.ArgumentParser()
    for name in ("raw","log","exit-file","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--expect",choices=("red","green"),required=True)
    a=p.parse_args()
    try:
        paths=list(a.raw.iterdir())
        need(all(p.is_file() and not p.is_symlink() and p.suffix==".rgba" for p in paths),"exact safe raw inventory")
        r=audit({p.name:p.read_bytes() for p in paths},a.log.read_text(),int(a.exit_file.read_text()),a.expect)
    except Exception as e:
        r={"verified":False,"error":str(e)}
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in r.items() if k!="raw"},sort_keys=True))
    raise SystemExit(0 if r["verified"] else 1)


if __name__=="__main__":
    main()
