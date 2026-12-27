#!/usr/bin/env python3
"""Strict full-buffer R82 object-space fixture guard; no rendering implementation."""
import argparse
import hashlib
import json
import math
import re
import struct
from pathlib import Path

CASES = """identity nonuniform rotate authored-hand-positive authored-hand-negative constant-uv alpha-zero material-scale-zero material-scale-negative source-view-flag complementary retained-complementary u-flip repeat-offset mirror-offset hidden back lit-z lit-x perspective perspective-complementary prior-tangent pair-reversed budget-256""".split()
DENIALS = ["invalid-" + s for s in """duplicate index valid-first budget selected caster double-sided unlit blend mask transmission physical clearcoat anisotropy sheen iridescence custom tangent-map base-map line point morph skin reflected hidden transform transform-overflow missing-secondary srgb linear-filter mip compressed camera-combined tone-map exposure bloom outline overlay particles splats camera""".split()]
BAKED = [s for s in CASES if s not in ("perspective", "perspective-complementary", "hidden", "back", "prior-tangent")]
SENTINEL = bytes((13,31,55,79))*4096, struct.pack("<I",0x7fc02345)*4096
PALETTE = ((255,64,224),(224,32,224),(32,224,224),(240,64,240))
R71 = """front-positive back-positive front-negative back-negative front-derivative back-derivative front-single back-single front-no-map back-no-map front-zero-scale back-zero-scale front-contracted back-contracted back-reflected-legacy front-perspective back-perspective front-standard-light back-standard-light""".split()
R79_DENIALS = ["invalid-" + s for s in """duplicate index valid-first budget selected caster double-sided unlit blend mask transmission custom physical normal-map anisotropy line point morph skin reflected scale-nan scale-range transform transform-overflow missing-secondary srgb linear-filter mip compressed camera-combined tone-map exposure bloom outline overlay particles splats camera""".split()]
R79 = """x-clamp x-repeat x-mirror y-clamp checker negative zero-scale constant-red other-channels repeat-offset u-flip complementary retained-complementary constant-uv texture-flag hidden back lit-z lit-x perspective prior-normal pair-reversed budget-256""".split()

def require(ok, detail):
    if not ok:
        raise AssertionError(detail)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def unit(v):
    length = math.sqrt(sum(x*x for x in v))
    return tuple(x/length for x in v)

def normal(i, model):
    x,y,z = (v*2/255-1 for v in PALETTE[i])
    if model == "nonuniform":
        x /= 2
    if model == "rotate":
        x,y = -y,x
    return unit((x,y,z))

def code(n, c):
    def round_byte(v):
        return math.floor(max(0,min(1,v))*255+0.5)
    if c in ("lit-z","lit-x"):
        v=max(0,n[2 if c=="lit-z" else 0])
        v=12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055
        return bytes((round_byte(v),0,0,255))
    return bytes([round_byte(.5*x+.5) for x in n]+[255])

def analytic(c, mapped):
    rgba=bytearray(); depths=[]; mask=[]
    for y in range(64):
        for x in range(64):
            perspective=c.startswith("perspective")
            if perspective:
                l,t,r,b=16,28,48,36
            elif c=="pair-reversed":
                l,t,r,b=(8,16,32,48) if x<32 else (32,16,56,48)
            else:
                l,t,r,b=16,16,48,48
            active=l<=x<r and t<=y<b and c!="back"
            depth=.5
            lite=False
            if not active:
                pixel=bytes(4); depth=1.
            elif c=="prior-tangent":
                pixel=bytes((218,128,218,255))
            elif perspective:
                s=(2*x+1-32)/64
                u=3*s/(5-2*s)
                depth=.5+.4*s
                pixel=code(normal(int(u>=.5),"identity") if mapped else (0,0,1),c)
                lite=True
            else:
                right=2*x+1>=l+r
                bottom=2*y+1>=t+b
                if c in ("u-flip","repeat-offset","mirror-offset"):
                    right=not right
                i=2 if c=="constant-uv" else 2*int(bottom)+int(right)
                model="rotate" if c=="rotate" or c=="pair-reversed" and x>=32 else c
                n=normal(i,model) if mapped and c!="hidden" else unit((0,1,2)) if c.startswith("authored-hand") else (0,0,1)
                pixel=code(n,c)
            rgba.extend(pixel); depths.append(struct.pack("<f",depth)); mask.append(lite)
    return bytes(rgba), b"".join(depths), mask

def verify_analytic(c, mapped, actual):
    color,depth,mask=analytic(c,mapped)
    require(actual[0]==color, f"independent RGBA {c} mapped={mapped}")
    require(len(actual[1])==16384, "depth size")
    for i,approx in enumerate(mask):
        a,b=actual[1][4*i:4*i+4],depth[4*i:4*i+4]
        if approx:
            av,bv=struct.unpack("<f",a)[0],struct.unpack("<f",b)[0]
            require(math.isfinite(av) and abs(av-bv)<=2e-7, f"perspective depth {c} pixel={i}")
        else:
            require(a==b, f"exact depth {c} pixel={i}")

def pair(raw, name):
    files = tuple(raw/(name+"."+e) for e in ("rgba","depth"))
    require(all(p.is_file() and not p.is_symlink() for p in files), f"missing raw {name}")
    data=tuple(p.read_bytes() for p in files)
    require(all(len(b)==16384 for b in data), f"full attachment size {name}")
    return data

def marker_rows(out,prefix):
    return [m.group(0) for m in re.finditer(re.escape(prefix)+r" [^\r\n]+",out)]

def run_log(root, base, rc, test=None):
    require((root/(base+".exit")).read_text().strip()==str(rc),f"exit {base}")
    out=(root/(base+".stdout")).read_text()
    err=(root/(base+".stderr")).read_text()
    if test:
        require(f"test {test} ... ok" in out or f"test {test} ... " in out and "\nok\n" in out,f"test identity {base}")
        require("test result: ok. 1 passed; 0 failed; 0 ignored" in out,f"actual one-test harness {base}")
    return out,err

def names_for(phase):
    legacy=[]
    for c in CASES:
        legacy.append("legacy-"+c)
        if c in BAKED:
            legacy.append("legacy-baked-"+c)
    legacy.append("legacy-invalid-camera")
    return legacy, ["desired-"+c for c in CASES]+["desired-empty","desired-worker-clamp"]+DENIALS if phase=="corrected" else []

def check_profile(root, phase):
    legacy,wanted=names_for(phase)
    out,err=run_log(root,"legacy",0,"r82_legacy_object_normal_authoring_and_ordinary_controls")
    expected=[f"R82_OBJECT_LEGACY case={n} workers={w} attachments=exact" for w in (1,4) for n in legacy]
    require(marker_rows(out,"R82_OBJECT_LEGACY")==expected,"legacy markers")
    require(out.count("R82_OBJECT_LEGACY_TERMINAL cases=24 baked=19 images=88 raw_buffers=176")==1,"legacy terminal")
    _,err=run_log(root,"api",101 if phase=="old" else 0)
    if phase=="old":
        require(re.findall(r"error\[(E\d+)\]",err)==["E0599"],"sole missing additive API")
        require("no method named \x60render_with_object_normal_maps\x60" in err and "r82_object_normal_api.rs:6:" in err,"specific absent method/line")
        require("could not compile \x60tria-render\x60 (test \"r82_object_normal_api\") due to 1 previous error" in err,"only intended compile failure")
    else:
        require(not re.search(r"error(?:\[E\d+\])?:",err),"new API check clean")
        out,err=run_log(root,"desired",0,"r82_desired_object_normal_maps_and_atomic_admission")
        require(marker_rows(out,"R82_OBJECT_DESIRED")==[f"R82_OBJECT_DESIRED case={n} workers={w} attachments=exact" for w in (1,4) for n in wanted],"desired markers")
        require(marker_rows(out,"R82_OBJECT_DENIAL")==[f"R82_OBJECT_DENIAL case={n} workers={w} typed=exact atomic=exact" for w in (1,4) for n in DENIALS],"typed atomic markers")
        require(out.count("R82_OBJECT_DESIRED_TERMINAL cases=24 images=134 raw_buffers=268 denials=82")==1,"desired terminal")
    raw=root/"object"
    expected={f"{n}-w{w}.{ext}" for n in legacy+wanted for w in (1,4) for ext in ("rgba","depth")}
    require({p.name for p in raw.iterdir()}==expected,"exact R82 raw member set")
    images={n:pair(raw,n+"-w1") for n in legacy+wanted}
    for n,image in images.items():
        require(pair(raw,n+"-w4")==image,f"workers exact {n}")
    for c in CASES:
        verify_analytic(c,False,images["legacy-"+c])
        if c in BAKED:
            verify_analytic(c,True,images["legacy-baked-"+c])
            require(images["legacy-baked-"+c][0]!=images["legacy-"+c][0],f"independent old/reference real color separation {c}")
            require(images["legacy-baked-"+c][1]==images["legacy-"+c][1],f"reference same depth {c}")
        if phase=="corrected":
            observed=images["desired-"+c]
            verify_analytic(c,True,observed)
            require(observed[1]==images["legacy-"+c][1],f"new exact old depth {c}")
            if c in BAKED:
                require(observed==images["legacy-baked-"+c],f"baked exact {c}")
            if c in ("hidden","back","prior-tangent"):
                require(observed==images["legacy-"+c],f"unaffected {c}")
    require(images["legacy-invalid-camera"]==SENTINEL,"legacy atomic camera")
    if phase=="corrected":
        for n in DENIALS:
            require(images[n]==SENTINEL,f"atomic {n}")
        require(images["desired-empty"]==images["legacy-identity"],"empty ordinary")
        require(images["desired-worker-clamp"]==images["desired-identity"],"worker clamp")
        for c in """authored-hand-positive authored-hand-negative alpha-zero material-scale-zero material-scale-negative source-view-flag complementary retained-complementary budget-256""".split():
            require(images["desired-"+c]==images["desired-identity"],f"identity invariance {c}")
        require(images["desired-perspective"]==images["desired-perspective-complementary"],"perspective complementary")
    # Prior R71 authored tangent: actual frozen analytic assertions plus all complete raw joins.
    out,_=run_log(root,"r71",0,"r71_authored_tangent_backface_normal_map_matches_baked_reference")
    rows=marker_rows(out,"R71_TANGENT_ROW")
    require(len(rows)==19 and [re.search(r"case=([^ ]+)",r)[1] for r in rows]==R71,"retained R71 rows")
    require(all("actual_diff=0" in r and "worker_exact=true depth_exact=true analytic=true" in r for r in rows),"retained R71 exact")
    require(out.count("R71_TANGENT_DONE rows=19 unresolved=0")==1,"retained R71 terminal")
    raw=root/"r71"
    require({p.name for p in raw.iterdir()}=={f"{c}--{arm}.{e}" for c in R71 for arm in ("subject1","subject4","legacy-ref","wanted-ref") for e in ("rgba","depth")},"retained R71 exact members")
    for c in R71:
        a=pair(raw,c+"--subject1"); b=pair(raw,c+"--subject4"); old=pair(raw,c+"--legacy-ref"); ref=pair(raw,c+"--wanted-ref")
        require(a==b==ref and a[1]==old[1],f"retained R71 complete {c}")
    # Prior R79: actual frozen analytic assertions and complete workers.
    out,_=run_log(root,"r79-legacy",0,"r79_legacy_ordinary_surface_and_baked_normals")
    r79_names=["legacy-"+c for c in R79]+["legacy-baked-lit-z","legacy-baked-lit-x","legacy-invalid-camera"]
    require(marker_rows(out,"R79_BUMP_LEGACY")==[f"R79_BUMP_LEGACY case={n} workers={w} attachments=exact" for w in (1,4) for n in r79_names],"retained R79 legacy markers")
    require(out.count("R79_BUMP_LEGACY_TERMINAL images=52 raw_buffers=104")==1,"retained R79 legacy terminal")
    out,_=run_log(root,"r79-desired",0,"r79_desired_scalar_bump_maps_and_atomic_admission")
    desired=marker_rows(out,"R79_BUMP_DESIRED")
    denials=marker_rows(out,"R79_BUMP_DENIAL")
    require(len(desired)==126 and len(denials)==76,"retained R79 desired counts")
    require(out.count("R79_BUMP_DESIRED_TERMINAL images=126 raw_buffers=252 denials=76")==1,"retained R79 desired terminal")
    rx=r"R79_BUMP_DESIRED case=([^ ]+) workers=(1|4) attachments=exact"
    parsed=[re.fullmatch(rx,row) for row in desired]
    require(all(parsed),"retained R79 marker exact")
    d1=[m[1] for m in parsed if m[2]=="1"]; d4=[m[1] for m in parsed if m[2]=="4"]
    require(d1==d4 and len(d1)==len(set(d1))==63,"retained R79 distinct same order")
    require(d1==["desired-"+c for c in R79]+["desired-empty","desired-worker-clamp"]+R79_DENIALS,"retained R79 exact desired order")
    require(denials==[f"R79_BUMP_DENIAL case={n} workers={w} typed=exact atomic=exact" for w in (1,4) for n in R79_DENIALS],"retained R79 exact typed denial order")
    raw=root/"r79"
    require({p.name for p in raw.iterdir()}=={f"{n}-w{w}.{e}" for n in r79_names+d1 for w in (1,4) for e in ("rgba","depth")},"retained R79 exact member set")
    for n in r79_names+d1:
        require(pair(raw,n+"-w1")==pair(raw,n+"-w4"),f"retained R79 complete workers {n}")
    for c in R79:
        require(pair(raw,"desired-"+c+"-w1")[1]==pair(raw,"legacy-"+c+"-w1")[1],f"retained R79 old depth {c}")
    prior_sentinel=bytes((11,29,47,83))*4096,struct.pack("<I",0x7fc01234)*4096
    for n in R79_DENIALS+["legacy-invalid-camera"]:
        require(pair(raw,n+"-w1")==prior_sentinel,f"retained R79 atomic {n}")
    return {p.relative_to(root).as_posix():digest(p.read_bytes()) for sub in ("object","r71","r79") for p in sorted((root/sub).iterdir())}

def verify(root, phase):
    require(len(CASES)==24 and len(BAKED)==19 and len(DENIALS)==41,"frozen inventory")
    profiles={p:check_profile(root/p,phase) for p in ("debug","release")}
    require(profiles["debug"]==profiles["release"],"debug/release raw SHA exact")
    raw=profiles["debug"]
    primary=sum(k.startswith("object/") for k in raw)*2
    retained=(len(raw)*2)-primary
    require(primary==(352 if phase=="old" else 888) and retained==1016,"exact full raw counts")
    return {"schema":"r82-object-normal-proof-v1","phase":phase,"primaryRaw":primary,"retainedRaw":retained,"allRaw":primary+retained,"rawBytes":16384*(primary+retained),"profileAndWorkersExact":True,"rawSha256":profiles}

def self_test():
    for c in CASES:
        for mapped in (False,True):
            a,b,_=analytic(c,mapped); verify_analytic(c,mapped,(a,b))
    a,b,_=analytic("identity",True)
    for image in ((a[:4]+b"\xff"+a[5:],b),(a,b[:40]+b"\xff"+b[41:]),(a[:-1],b)):
        try:
            verify_analytic("identity",True,image)
        except AssertionError:
            continue
        raise AssertionError("corrupt image falsely admitted")
    require(len(CASES)==24 and len(BAKED)==19 and len(DENIALS)==41,"inventory")
    require(len(names_for("old")[0])==44 and len(names_for("corrected")[1])==67,"image counts")
    print("R82 pure analytic self-test 48 charts + 3 corruption denials; not actual rendering")

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--self-test",action="store_true")
    ap.add_argument("--phase",choices=("old","corrected"))
    ap.add_argument("--root",type=Path)
    ns=ap.parse_args()
    if ns.self_test:
        self_test()
    else:
        require(ns.root is not None and ns.phase is not None,"root and phase")
        print(json.dumps(verify(ns.root,ns.phase),sort_keys=True,indent=2))
