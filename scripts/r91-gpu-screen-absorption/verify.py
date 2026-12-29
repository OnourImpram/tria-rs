#!/usr/bin/env python3
"""Independent R91 actual native GPU screen absorption raw oracle.
Self-test is pure; old observation never invents a desired API call.
"""
import argparse
import hashlib
import json
import math
import re
import tarfile
from pathlib import Path

ADAPTER = 'AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
PALETTE = {0.0: 0, .25: 137, .5: 187, .75: 225, 1.0: 255}
WHITE = (1., 1., 1.)
BLACK = (0., 0., 0.)
RED = (1., 0., 0.)
BLUE = (0., 0., 1.)
GREEN = (0., 1., 0.)
MAX_F32 = float.fromhex("0x1.fffffep127")
MIN_F32 = float.fromhex("0x1p-149")
SENTINEL = bytes((17, 83, 149, 211))
# Independent source RGB and media; literal expected old and baked RGB.
# partial-energy independently retains the old ambient component.
PANELS = {
    "unit": (WHITE, (.25,.5,1.),1.,1.,WHITE,(.25,.5,1.),False),
    "half": (WHITE,(.25,1.,.25),.5,1.,WHITE,(.5,1.,.5),False),
    "double": (WHITE,(.5,1.,.5),2.,1.,WHITE,(.25,1.,.25),False),
    "scaled-half": (WHITE,(.25,1.,.25),2.,4.,WHITE,(.5,1.,.5),False),
    "black-positive": (WHITE,BLACK,1.,1.,WHITE,BLACK,False),
    "zero-channel": (WHITE,(0.,1.,.5),1.,1.,WHITE,(0.,1.,.5),False),
    "zero-path": (WHITE,BLACK,0.,1.,WHITE,WHITE,False),
    "negative-zero": (WHITE,BLACK,-0.,1.,WHITE,WHITE,False),
    "infinite-distance": (WHITE,BLACK,1.,math.inf,WHITE,WHITE,False),
    "white": (WHITE,WHITE,3.,1.,WHITE,WHITE,False),
    "max-over-min": (WHITE,(.5,1.,.25),MAX_F32,MIN_F32,WHITE,GREEN,False),
    "min-over-max": (WHITE,(.25,.5,1.),MIN_F32,MAX_F32,WHITE,WHITE,False),
    "partial-energy": (WHITE,(.5,0.,1.),1.,1.,(.75,.75,.75),(.5,.25,.75),True),
    "perspective-half": (WHITE,(.25,1.,.25),.5,1.,WHITE,(.5,1.,.5),False),
    "tinted-source": ((0.,1.,1.),(.5,.25,1.),1.,1.,(0.,1.,1.),(0.,.25,1.),False),
}
# (unit ray x, actual center chosen source, split, swapped, foreground rectangle,
# expected number of changed visible glass pixels)
BENDS = {
    "bend-left": (25, RED, 28, False, None, 1024),
    "bend-right": (39, BLUE, 36, False, None, 1024),
    "bend-swap": (25, BLUE, 28, True, None, 1024),
    "exit-blocked": (25, BLUE, 28, False, (22,28,26,36), 992),
    "center-blocked": (25, GREEN, 28, False, (30,30,34,34), 1008),
    "offscreen-exit": (25, BLUE, 28, False, None, 1024),
}
FALLBACKS = {
    "no-optical":"NoOpticalDraw", "hidden":"NoOpticalDraw",
    "rough":"UnsupportedMaterial", "metal":"UnsupportedMaterial",
    "two-glass":"UnsupportedScene", "mixed-blend":"UnsupportedScene",
    "jitter":"UnsupportedCamera", "post":"UnsupportedPost",
}
DENIALS = {
    **dict.fromkeys(("color-nan-r","color-inf-g","color-neg-inf-b","color-negative",
                     "color-above-one","color-zero-path","color-hidden","color-no-optical"),"InvalidAttenuationColor"),
    **dict.fromkeys(("distance-nan","distance-zero","distance-negative-zero",
                     "distance-negative","distance-neg-inf"),"InvalidAttenuationDistance"),
    **dict.fromkeys(("ray-negative","ray-nan","ray-inf","ray-neg-inf","ray-white"),"InvalidRayLength"),
    "invalid-frame":"Frame", "wrong-format":"InvalidTarget", "missing-render-usage":"InvalidTarget",
    "array-target":"InvalidTarget", "mip-target":"InvalidTarget", "consumed-backend":"Backend",
}
OFFICIAL = {
    "package/src/materials/MeshPhysicalMaterial.js": (18323,"bcc28371f30daac8529f37c2e7208cde6ce8014782f55e11da69d89cbc98c885", (
        "this.attenuationDistance = Infinity;", "this.attenuationColor = new Color( 1, 1, 1 );")),
    "package/src/renderers/shaders/ShaderChunk/transmission_pars_fragment.glsl.js": (7316,"586f774384f3442bdca1270d203b19f4cc318fd56ee522cdecc4a8b1cb9fc8fc", (
        "vec3 attenuationCoefficient = -log( attenuationColor ) / attenuationDistance;",
        "vec3 transmittance = exp( - attenuationCoefficient * transmissionDistance );",
        "transmittance = diffuseColor * volumeAttenuation( length( transmissionRay ), attenuationColor, attenuationDistance );",
        "vec3 attenuatedColor = transmittance * transmittedLight.rgb;",
        "return vec4( ( 1.0 - F ) * attenuatedColor,")),
    "package/src/nodes/functions/PhysicalLightingModel.js": (32383,"73b5edefb11cd86287118f32c48c28d153e3256be78ae56bf4d6b98bc8061b7c", (
        "const attenuationCoefficient = log( attenuationColor ).negate().div( attenuationDistance );",
        "const transmittance = exp( attenuationCoefficient.negate().mul( transmissionDistance ) );",
        "transmittance = diffuseColor.mul( volumeAttenuation( length( transmissionRay ), attenuationColor, attenuationDistance ) );",
        "const attenuatedColor = transmittance.rgb.mul( transmittedLight.rgb );")),
    "package/src/renderers/webgl/WebGLMaterials.js": (14600,"149021273d1557a9dd672add990647609ec3fab5d302e752629f3f309a06daae", (
        "uniforms.attenuationDistance.value = material.attenuationDistance;",
        "uniforms.attenuationColor.value.copy( material.attenuationColor );")),
}

def need(v, why):
    if not v:
        raise AssertionError(why)

def rec(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}

def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:
            need(k not in d,"duplicate JSON key "+k)
            d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))

def official(path):
    data=path.read_bytes()
    need(rec(data)=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"},"exact shared r188 source tar")
    modules={}
    with tarfile.open(path,"r:gz") as t:
        p=strict(t.extractfile("package/package.json").read())
        need(p["name"]=="three" and p["version"]=="0.188.0","exact official package version")
        for n,(size,digest,clauses) in OFFICIAL.items():
            member=t.getmember(n)
            need(member.isfile(),"ordinary pinned official source")
            raw=t.extractfile(member).read()
            need(rec(raw)=={"bytes":size,"sha256":digest}and all(x in raw.decode()for x in clauses),"exact Beer/source RGB official clauses "+n)
            modules[n]=rec(raw)
    return {"tar":rec(data),"modules":modules,"scope":"Beer attenuation of selected transmitted RGB; no volume/BRDF/full Three parity"}

def pixel(data,x,y,w):
    i=4*(y*w+x)
    return tuple(data[i:i+4])

def enc(rgb):
    return tuple(PALETTE[c]for c in rgb)+(255,)

def center(w,h,x,y):
    # Independent pixel-center inequalities for NDC [-.5,.5].
    return w<=2*(2*x+1)<3*w and h<=2*(2*y+1)<3*h

def panel(w,h,source,inside):
    p,q=bytes(enc(source)),bytes(enc(inside))
    return b"".join(q if center(w,h,x,y)else p for y in range(h)for x in range(w))

def gap(a,b):
    need(len(a)==len(b)and len(a)%4==0,"complete equal raw sizes")
    return sum(a[i:i+4]!=b[i:i+4]for i in range(0,len(a),4))

def analytic():
    # Compute independently in f64, old and baked literal source table above.
    # Both represented f32 extremes form a finite positive f64 ratio.
    for n,(source,color,length,distance,old,baked,partial) in PANELS.items():
        need(all(0<=c<=1 for c in color) and math.isfinite(length)and length>=0 and distance>0,"valid authored medium "+n)
        ratio=length/distance
        need(math.isfinite(ratio),"finite represented ratio "+n)
        factors=WHITE if length==0 or math.isinf(distance)else tuple(0. if c==0 else 1. if c==1 else c**ratio for c in color)
        if partial:
            computed=tuple(.25+.5*c*f for c,f in zip(source,factors,strict=True))
            need(old==tuple(.25+.5*c for c in source),"independent old partial energy")
        else:
            computed=tuple(c*f for c,f in zip(source,factors,strict=True))
            need(old==source,"independent old straight transmission")
        need(computed==baked,"independent exact authored dyadic reference "+n)
    need(sum(x[4]!=x[5]for x in PANELS.values())==10,"exact ten proposed gaps")
    eta=2./3.;rx=.6*(eta*.8-math.sqrt(1-eta*eta*(1-.8**2)))
    need(math.floor((1+1/64+rx)*32)==25 and math.floor((1+1/64-rx)*32)==39,"independent nominal Snell ray sample x")
    need(sum(center(64,64,x,y)for y in range(64)for x in range(64))==1024,"64 panel exact sample centers")
    need(sum(center(65,33,x,y)for y in range(33)for x in range(65))==561,"odd 65x33 center exact")
    for n,(_,_,_,_,rect,visible) in BENDS.items():
        if rect is None:expected=1024
        else:
            l,t,r,b=rect
            expected=1024-(r-l)*(b-t)
        need(visible==expected,"exact full independent visible mask "+n)

def named(log,name):
    s=log.decode()
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",s)==["1"]
         and re.findall(r"(?m)^test (.+) \.\.\. ok$",s)==[name]
         and s.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,
         "actual exact one-test healthy libtest "+name)
    return s.splitlines()

def compiler(log,exitcode,desired):
    expected=0 if desired else 101
    need(exitcode==f"{expected}\n".encode(),"actual compiler exit")
    errors=[];finished=[]
    for line in log.decode().splitlines():
        if not line.startswith("{"):continue
        j=strict(line)
        if j.get("reason")=="build-finished":finished.append(j["success"])
        if j.get("reason")=="compiler-message"and j["message"]["level"]=="error":
            m=j["message"];c=m.get("code")
            spans=[s for s in m["spans"]if s["is_primary"]]
            errors.append({"code":c["code"]if c else None,"message":m["message"],"primary":spans})
    need(finished==[desired],"exact actual structured build-finished")
    if desired:
        need(not errors,"actual new API compile success")
    else:
        need(sorted(e["code"]for e in errors)==["E0432","E0599"],"sole exact old missing API errors")
        for e in errors:
            code=e["code"];line=4 if code=="E0432"else 15
            symbol="GpuScreenRefractionAbsorptionError"if code=="E0432"else"render_with_screen_refraction_absorption"
            need(symbol in e["message"]and e["primary"]and all(s["file_name"].endswith("tests/r91_gpu_screen_absorption_api.rs")and s["line_start"]==line for s in e["primary"]),"exact missing native symbol and old source span")
    return {"exit":expected,"log":rec(log),"errors":errors}

def raw_read(root,name,bytes_count,result):
    p=root/name
    need(name not in result and p.is_file()and not p.is_symlink()and p.resolve()==p,"unique regular whole raw "+name)
    data=p.read_bytes()
    need(len(data)==bytes_count,"complete exact raw size "+name)
    result[name]=rec(data)
    return data

def checker(root,log,desired):
    analytic()
    marks=[];raw={}
    def take(mode,name,role,size=16384):
        return raw_read(root,f"{mode}/{name}-{role}.rgba",size,raw)
    def full(mode,samples):
        marks.append(f"R91_ADAPTER mode={mode} samples={samples} info={ADAPTER}")
    def dflag():
        return str(desired).lower()
    full("full1",1)
    cal=b"".join(bytes(enc((v,v,v)))for _ in range(64)for x in range(64)for v in [(.0,.25,.5,.75,1.)[sum(x>=edge for edge in (12,24,36,48))]])
    need(take("full1","calibration","flat")==take("full1","calibration","repeat")==cal,"complete same-run flat transfer calibration; measured 187 not ideal188")
    marks.append("R91_CALIBRATION codes=0,137,187,225,255 ideal_mid=188 whole_exact=true")
    for n,(src,_,_,_,old,baked,_) in PANELS.items():
        a=take("full1",n,"old-optical");b=take("full1",n,"baked")
        take("full1",n,"ordinary")
        need(a==take("full1",n,"old-repeat")==panel(64,64,src,old)and b==panel(64,64,src,baked),"all pixels of independent authored panel "+n)
        g=1024 if old!=baked else 0
        need(gap(a,b)==g,"distinct old optical gap "+n)
        if desired:
            need(take("full1",n,"absorbed")==take("full1",n,"absorbed-repeat")==b,"actual explicit absorbed full baked panel "+n)
        marks.append(f"R91_PANEL name={n} gap={g} actual_absorption={dflag()} work_exact=true")
    def attenuate(v):
        return {enc(RED):enc((.5,0.,0.)),enc(BLUE):enc((0.,0.,.25)),enc(GREEN):enc(GREEN)}[v]
    for n,(sx,c,split,swap,rect,count) in BENDS.items():
        source=take("full1",n,"source");bsource=take("full1",n,"baked-source")
        take("full1",n,"ordinary")
        a=take("full1",n,"old-optical");b=take("full1",n,"baked-optical")
        need(a==take("full1",n,"old-repeat"),"literal actual old bent repeat")
        expected=bytearray()
        for y in range(64):
            for x in range(64):
                front=rect is not None and rect[0]<=x<rect[2] and rect[1]<=y<rect[3]
                v=enc(GREEN if front else ((BLUE if swap else RED)if x<split else(RED if swap else BLUE)))
                need(pixel(source,x,y,64)==v and pixel(bsource,x,y,64)==attenuate(v),"actual independently authored source stripe")
                curr=pixel(a,x,y,64)
                if center(64,64,x,y) and not front:
                    need(pixel(b,x,y,64)==attenuate(curr),"actual independent old source-baked optical metamorphic reference")
                    expected.extend(attenuate(curr))
                else:
                    need(curr==v and pixel(b,x,y,64)==attenuate(v),"outside/foreground untouched by actual optical draw")
                    expected.extend(curr)
        need(pixel(a,32,32,64)==enc(c)and gap(a,expected)==count,"center actual selected source and all visible altered "+n)
        if n=="exit-blocked":need(pixel(source,sx,32,64)==enc(GREEN),"nominal unit exit foreground blocker")
        if desired:
            need(take("full1",n,"absorbed")==take("full1",n,"absorbed-repeat")==bytes(expected),"complete actual bent selected-source absorption "+n)
        marks.append(f"R91_BENT name={n} unit_snell_x={sx} observed_center={list(enc(c))} gap={count} actual_absorption={dflag()} work_exact=true")
    for n in ("reflection-direct","reflection-ibl"):
        b=take("full1",n,"opaque-reference");ordinary=take("full1",n,"ordinary")
        a=take("full1",n,"old-optical")
        need(a==take("full1",n,"old-repeat")==b and pixel(a,32,32,64)!=enc(BLACK) and pixel(a,32,32,64)!=pixel(ordinary,32,32,64),"positive actual direct/IBL reflection and old ordinary nonvacuity "+n)
        if desired:
            need(take("full1",n,"absorbed")==take("full1",n,"absorbed-repeat")==b,"actual undimmed reflected full image "+n)
        marks.append(f"R91_REFLECTION name={n} positive=true actual_absorption={dflag()} exact=true")
    def fallback(mode,name,status):
        a=take(mode,name,"ordinary")
        need(a==take(mode,name,"old-fallback")==take(mode,name,"old-repeat"),"full valid old fallback "+mode+"/"+name)
        if desired:
            need(take(mode,name,"absorbed-fallback")==take(mode,name,"absorbed-repeat")==a,"actual valid new fallback exact full ordinary "+mode+"/"+name)
        marks.append(f"R91_FALLBACK mode={mode} name={name} status={status} actual_absorption={dflag()} ordinary_exact=true")
    def denial(mode,name,err):
        size=32768 if name=="array-target"else 20480 if name=="mip-target"else 16384
        if name=="consumed-backend":marks.append(f"R91_BACKEND mode={mode} real_callback=true consumed_once=true")
        need(take(mode,name,"deny-before",size)==take(mode,name,"deny-after",size)==SENTINEL*(size//4),"complete actual subresource untouched sentinel "+mode+"/"+name)
        marks.append(f"R91_DENIAL mode={mode} name={name} expected={err} observed={err if desired else 'not-called'} bytes={size} unchanged=true")
    for n,status in FALLBACKS.items():fallback("full1",n,status)
    for n,status in DENIALS.items():denial("full1",n,status)
    if desired:
        need(take("full1","post-fault","absorbed")==panel(64,64,WHITE,PANELS["unit"][5]),"actual immediately recovered explicit absorbed image")
    need(take("full1","post-fault","old-optical")==panel(64,64,WHITE,WHITE),"actual post fault old route remains healthy")
    marks.append(f"R91_RECOVERY actual_absorption={dflag()} exact=true")
    unit=PANELS["unit"];tinted=PANELS["tinted-source"]
    expected={"a-baked":panel(65,33,unit[0],unit[5]),"b-baked":panel(65,33,tinted[0],tinted[5]),
              "a-old":panel(65,33,unit[0],unit[4]),"b-old":panel(65,33,tinted[0],tinted[4]),
              "a-old-repeat":panel(65,33,unit[0],unit[4]),"old-return":panel(65,33,unit[0],unit[4])}
    for role,want in expected.items():need(take("full1","lifecycle",role,8580)==want,"actual odd-size lifecycle "+role)
    if desired:
        for role,k in (("a-absorbed","a-baked"),("b-absorbed","b-baked"),("a-absorbed-repeat","a-baked"),("after-clear-absorbed","a-baked")):
            need(take("full1","lifecycle",role,8580)==expected[k],"actual same-target A/B/A + clear, exact odd-size "+role)
    need(take("full1","lifecycle","ordinary-return",8580)==take("full1","lifecycle","ordinary-repeat",8580),"actual ordinary return full repeat")
    marks.append(f"R91_LIFECYCLE size=65x33 actual_absorption={dflag()} aba_exact=true old_return_exact=true ordinary_exact=true")
    for mode,samples,status in (("full4",4,"UnsupportedSamples"),("tier1",1,"UnsupportedTier")):
        full(mode,samples)
        fallback(mode,mode,status)
        for n in ("color-nan-r","ray-inf"):denial(mode,n,DENIALS[n])
    marks.append(f"R91_TERMINAL desired={dflag()} panels=15 bent=6 reflection=2 fallback=10 denials=28")
    need([l for l in log if l.startswith("R91_")]==marks and len(marks)==69,"every exact actual ordered primary marker")
    need(set(raw)=={p.relative_to(root).as_posix()for p in root.rglob("*")if p.is_file()},"complete exact whole primary raw paths")
    need(len(raw)==(272 if desired else 201)and sum(v["bytes"]for v in raw.values())==(4403760 if desired else 3271712),"exact complete raw record and bytes inventory")
    return raw,marks

# Existing R55 literal current retained named controls. Historical equality
# only when complete old R91 archived actual map passed below; old tests
# assert depth/graph/shadow state internally, do not fabricate depth raw files.
def fnv(data):
    h=0xcbf29ce484222325
    for x in data:h=((h^x)*0x100000001b3)&0xffffffffffffffff
    return f"{h:016x}"

def r55_retained(rawroot, color_log, fallback_log, private_logs, exit_bytes):
    for x in exit_bytes:need(x==b"0\n","actual retained named exit")
    c_log=named(color_log,"r55_native_screen_refraction_independent_color_and_energy")
    f_log=named(fallback_log,"r55_native_screen_refraction_exact_legacy_fallback")
    raw={};marks=[f"R55_ADAPTER tier=WebGpuFull samples=1 {ADAPTER}"]
    glasses=(
        ("ortho_bend",49,RED),("ortho_reverse",79,BLUE),("ortho_swap",49,BLUE),
        ("ortho_ior_one",64,BLUE),("ortho_thin",64,BLUE),("ortho_exit_blocked",64,BLUE),
        ("ortho_offscreen",64,BLUE),("ortho_center_blocked",64,GREEN),
        ("perspective_bend",59,RED),("perspective_reverse",69,BLUE),("perspective_ior_one",64,BLUE),("perspective_thin",64,BLUE),
    )
    for name,x,wanted in glasses:
        w,h=129,129 if name.startswith("perspective")else 97
        take=lambda role:raw_read(rawroot,name+"-"+role+".rgba",w*h*4,raw)
        bg,old,actual=[take(role)for role in ("source","old","actual")]
        src,og,got=pixel(bg,x,h//2,w),pixel(old,64,h//2,w),pixel(actual,64,h//2,w)
        want=enc(wanted)
        need(src==got==want and (og==want)==(name=="ortho_center_blocked")and pixel(actual,3,h//2,w)==pixel(old,3,h//2,w),"actual existing R55 positive source/old contrast "+name)
        marks.append(f"R55_GLASS name={name} x={x} source={list(want)} old={list(og)} actual={list(got)} expected={list(want)} bg={fnv(bg)} old_hash={fnv(old)} actual_hash={fnv(actual)} stats_exact=true")
    for name in ("direct","ibl"):
        b,o,a=[raw_read(rawroot,name+"-"+role+".rgba",129*97*4,raw)for role in ("reference","old","actual")]
        v=pixel(b,64,48,129);p=pixel(o,64,48,129);q=pixel(a,64,48,129)
        need(v==q and v!=enc(BLACK)and p!=v and a==b,"existing actual complete positively reflected R55 "+name)
        marks.append(f"R55_REFLECT name={name} expected={list(v)} old={list(p)} actual={list(q)} diff=0 opaque={fnv(b)} old_hash={fnv(o)} actual_hash={fnv(a)} stats_exact=true")
    for name in ("partial_tint","ibl_through","fresnel"):
        b,o,a=[raw_read(rawroot,name+"-"+role+".rgba",129*97*4,raw)for role in ("reference","old","actual")]
        v=pixel(b,64,48,129);p=pixel(o,64,48,129);q=pixel(a,64,48,129)
        need(v==q and v!=enc(BLACK)and p!=v,"existing actual R55 energy center "+name)
        marks.append(f"R55_ENERGY name={name} expected={list(v)} old={list(p)} actual={list(q)} reference={fnv(b)} old_hash={fnv(o)} actual_hash={fnv(a)} stats_exact=true")
    marks.append("R55_RESULT scene=12 reflection=2 energy=3 failures=0")
    need([l for l in c_log if l.startswith("R55_")]==marks,"all exact current retained color/energy log rows")
    fm=[f"R55_ADAPTER tier=WebGpuFull samples=1 {ADAPTER}"]
    fallbacks=(
        ("no_target","NoOpticalDraw"),("nan_length","InvalidSettings"),("negative_length","InvalidSettings"),("infinite_length","InvalidSettings"),
        ("combined_only","Camera"),("jitter","Camera"),("default_reinhard","Post"),("selected_outline","Post"),("fxaa","Post"),
        ("authored_blend","Material"),("explicit_mask_zero","Material"),("rough","Material"),("metal","Material"),("double_sided","Material"),
        ("legacy_ior","Material"),("two_glass","Scene"),("mixed_blend","Scene"),("unsorted","Scene"),("transparent_clear","Post"),
    )
    for n,status in fallbacks:
        a=raw_read(rawroot,"fallback-"+n+".rgba",129*97*4,raw)
        fm.append(f"R55_FALLBACK name={n} expected={status} exact=true digest={fnv(a)}")
    for tier,samples,status in (("WebGpuFull",4,"Samples"),("WebGl2Downlevel",1,"Tier")):
        fm.append(f"R55_ADAPTER tier={tier} samples={samples} {ADAPTER}")
        a=raw_read(rawroot,"fallback-"+status+".rgba",129*97*4,raw)
        fm.append(f"R55_FALLBACK name={status} exact=true digest={fnv(a)}")
    need([l for l in f_log if l.startswith("R55_")]==fm,"all exact current existing R55 fallback marker/CRC witnesses")
    need(len(raw)==72 and set(raw)=={p.relative_to(rawroot).as_posix()for p in rawroot.rglob("*")if p.is_file()},"all72 retained complete current R55 raw")
    priv={}
    names=("r55_screen_refraction_bundle_depth_and_lifecycle","r55_screen_refraction_retains_real_shadow_receiver","r55_screen_refraction_unsupported_modes_allocate_no_snapshot")
    for name,log in zip(names,private_logs,strict=True):
        lines=named(log,"gpu::r54_static_bundle_tests::"+name)
        priv[name]=[l for l in lines if l.startswith("R55_")]
    life=priv[names[0]]
    need(len(life)==1,"actual retained lifecycle marker")
    m=re.fullmatch(r"R55_LIFECYCLE depth_bytes=122880 nonclear=(\d+) changed_pixels=(\d+) old_bundle=(\d+) new_bundle=(\d+) copies=2 glass_draws=1 ordinary_exact=true resize_exact=true fault_recreated=true clear_recreated=true extreme_ray_exact=true",life[0])
    need(m is not None and int(m[1])>1000 and int(m[2])>100 and int(m[4])>int(m[3]),"real existing R55 depth/copy/bundle assertions")
    shadow=priv[names[1]]
    need(len(shadow)==1,"actual retained shadow marker")
    s=re.fullmatch(r"R55_SHADOW unshadowed=(\[[\d, ]+\]) shadowed=(\[[\d, ]+\]) actual=(\[[\d, ]+\]) shadow_draws=(\d+) full_rgba_exact=true",shadow[0])
    need(s is not None and all(len(json.loads(s[i]))==4 for i in (1,2,3))and json.loads(s[1])[0]>json.loads(s[2])[0]and s[2]==s[3]and int(s[4])>0,"real existing active shadow receiver")
    z=priv[names[2]]
    need(z==[
        "R55_ZERO_ALLOC tier=WebGpuFull samples=4 status=LegacyFallback(UnsupportedSamples) copies=0 glass=0 snapshot_resources=0 legacy_exact=true",
        "R55_ZERO_ALLOC tier=WebGl2Downlevel samples=1 status=LegacyFallback(UnsupportedTier) copies=0 glass=0 snapshot_resources=0 legacy_exact=true",
    ],"real existing unsupported modes allocate no snapshots")
    return {"raw":raw,"rawCount":len(raw),"rawBytes":sum(v["bytes"]for v in raw.values()),"colorMarkers":marks,"fallbackMarkers":fm,"privateMarkers":priv,
            "actualLogs":{"color":rec(color_log),"fallback":rec(fallback_log),**{n:rec(b)for n,b in zip(names,private_logs,strict=True)}}}

def verify(a):
    desired=a.phase=="corrected"
    runtime=a.runtime_log.read_bytes()
    need(a.runtime_exit.read_bytes()==b"0\n","actual primary runtime exit")
    lines=named(runtime,"r91_gpu_screen_absorption_"+("desired"if desired else"legacy"))
    raw,marks=checker(a.raw.resolve(),lines,desired)
    comp=compiler(a.compile_log.read_bytes(),a.compile_exit.read_bytes(),desired)
    off=official(a.official_tar)
    retained=r55_retained(a.r55_raw.resolve(),a.r55_color_log.read_bytes(),a.r55_fallback_log.read_bytes(),
        [a.r55_lifecycle_log.read_bytes(),a.r55_shadow_log.read_bytes(),a.r55_modes_log.read_bytes()],
        [a.r55_color_exit.read_bytes(),a.r55_fallback_exit.read_bytes(),a.r55_lifecycle_exit.read_bytes(),a.r55_shadow_exit.read_bytes(),a.r55_modes_exit.read_bytes()])
    prior=None
    if desired:
        need(a.prior is not None,"actual old archived receipt required")
        b=a.prior.read_bytes();p=strict(b)
        need(p["schema"]=="tria-r91-native-gpu-screen-absorption-actual-v1"and p["phase"]=="old"and p["adapter"]==ADAPTER and p["official"]==off
             and p["compile"]["exit"]==101 and p["runtime"]["exit"]==0 and p["oldNoCallPairs"]==28 and p["actualTypedDenials"]==0 and p["rawCount"]==201 and p["rawBytes"]==3271712
             and len(p["raw"])==201 and all(raw.get(n)==v for n,v in p["raw"].items())and len(set(raw)-set(p["raw"]))==71,"all prior actual primary raw literal, no old mapped/typed fiction")
        old_retained=p["retainedR55"]
        for k in ("raw","rawCount","rawBytes","colorMarkers","fallbackMarkers","privateMarkers"):
            need(retained[k]==old_retained[k],"all actual R55 retained historical raw and markers exact "+k)
        prior={"receipt":rec(b),"literalOldRaw":201,"newActualRaw":71,"retainedR55RawLiteral":72}
    else:need(a.prior is None,"old never imports desired result")
    return {"schema":"tria-r91-native-gpu-screen-absorption-actual-v1","phase":a.phase,"adapter":ADAPTER,"official":off,
            "compile":comp,"runtime":{"exit":0,"log":rec(runtime)},"raw":raw,"rawCount":len(raw),"rawBytes":sum(v["bytes"]for v in raw.values()),
            "primaryMarkers":marks,"markerCount":len(marks),"oldGapPanels":10,"healthyPanels":5,"bentChoices":6,"positiveReflection":2,"validFallback":10,
            "actualTypedDenials":28 if desired else 0,"oldNoCallPairs":0 if desired else 28,"retainedR55":retained,"prior":prior,
            "scope":"Actual native Full1 opaque-snapshot transmitted RGB only, real software Vulkan; no physical performance/volume/BRDF parity. Existing R55 actual depth assertions retained, no fabricated desired depth readback."}

def self_test():
    analytic()
    # Only synthetic pure oracle controls, never emitted as actual runtime evidence.
    a=panel(64,64,WHITE,WHITE);b=panel(64,64,WHITE,(.25,.5,1.))
    need(len(a)==len(b)==16384 and gap(a,b)==1024,"independent exact synthetic rectangle")
    q=panel(65,33,WHITE,(.25,.5,1.))
    need(len(q)==8580 and gap(q,panel(65,33,WHITE,WHITE))==561,"odd exact independent chart")
    # Six fail-closed synthetic mismatches: model old/unattenuated, whole-image
    # attenuation, wrong channel, opaque foreground, incomplete raw and sentinel.
    bad=[]
    for label,wrong,wanted in (
        ("no-attenuation",a,b),
        ("global-dim",panel(64,64,(.25,.5,1.),(.25,.5,1.)),b),
        ("wrong-channel",panel(64,64,WHITE,(1.,.5,.25)),b),
        ("changed-opaque",bytes(enc((.25,0.,0.)))+b[4:],b),
        ("truncated",b[:-4],b),
        ("sentinel",SENTINEL[:-1]+b"\0",SENTINEL),
    ):
        try:need(wrong==wanted,"synthetic disallowed "+label)
        except AssertionError:bad.append(label)
    need(len(bad)==6,"all six independent pure negatives")
    print("R91_SCREEN_ABSORPTION_PURE_PASS panels=15 bent=6 denials=28 negative=6 actual_runtime=false")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--phase",choices=("old","corrected"))
    for n in ("raw","compile-log","compile-exit","runtime-log","runtime-exit","official-tar","prior","r55-raw",
              "r55-color-log","r55-color-exit","r55-fallback-log","r55-fallback-exit","r55-lifecycle-log","r55-lifecycle-exit",
              "r55-shadow-log","r55-shadow-exit","r55-modes-log","r55-modes-exit"):
        p.add_argument("--"+n,type=Path)
    a=p.parse_args()
    if a.self_test:
        need(a.phase is None,"pure self-test is not actual phase")
        self_test()
    else:
        required=[k for k,v in vars(a).items()if k not in ("self_test","prior")and v is None]
        need(not required,"missing actual required arguments: "+str(required))
        print(json.dumps(verify(a),sort_keys=True,indent=2))

if __name__=="__main__":main()
