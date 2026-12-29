#!/usr/bin/env python3
"""Independent R92 native GPU direct diffuse roughness raw oracle.
Pure self-test is not runtime evidence; old never calls the absent API.
Exact software-host calibration, not device-independent transfer or BRDF parity.
"""
import argparse
import hashlib
import json
import math
import re
import struct
import tarfile
from pathlib import Path

ADAPTER = 'AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
MODES = ("full1", "full4")
CELLS = ((16,16,32,32),(32,16,48,32),(16,32,32,48),(32,32,48,48))
STRIPS = tuple((8+14*i,16,20+14*i,48) for i in range(4))
SENTINEL = bytes((17,83,149,211))
CLEAR = bytes((0,0,0,255))
PALETTE = {0.:0,.25:137,.5:187,.75:225,1.:255}
BASE = dict(rho=(515/1024,239/1024,70/1024), n=(0.,0.,1.), l=(.6,0.,.8), strength=0., metallic=0., lit=True)
RED = (0,64,128,255)
# Independent authored geometry, red chart permutation, scalar bits and controls.
def case(chart=RED, scalar=1., healthy=False, **fields):
    return {**BASE, **fields, "red":chart, "scalar":scalar, "healthy":healthy}

CASES = {
    "primary":case(),
    "fractional":case(scalar=.5),
    "complement":case((64,0,255,128)),
    "retained-source-uv0":case((128,255,0,64)),
    "repeat":case((64,0,255,128)),
    "mirror":case((64,0,255,128)),
    "quarter":case((64,255,0,128)),
    "decoy":case(),
    "scalar-zero":case((255,)*4,0.),
    "scalar-negative-zero":case((255,)*4,-0.),
    "scalar-tiny":case((255,)*4,float.fromhex("0x1p-149")),
    "scalar-above-epsilon":case((255,)*4,2.e-7),
    "positive-s":case(n=(.8,0.,.6),rho=(525/1024,258/1024,151/1024)),
    "negative-s":case(n=(.6,0.,.8),l=(.8,0.,.6),rho=(463/1024,297/1024,41/1024)),
    "mixed-spec":case(strength=.5,rho=(484/1024,305/1024,112/1024)),
    "spec-only":case(healthy=True,rho=(0.,)*3,strength=1.),
    "full-metal":case(healthy=True,metallic=1.,rho=(507/1024,262/1024,61/1024)),
    "no-light":case(healthy=True,lit=False),
}
DENIALS = {
    "scalar-negative":("InvalidRoughness",0),
    "scalar-nan":("InvalidRoughness",0),
    "scalar-inf":("InvalidRoughness",0),
    "scalar-above-one":("InvalidRoughness",0),
    "source-srgb":("UnsupportedSource",0),
    "source-filtered":("UnsupportedSource",0),
    "source-mips":("UnsupportedSource",0),
    "source-compressed":("UnsupportedSource",0),
    "zero-invalid-source":("UnsupportedSource",0),
    "missing-chart":("MissingSecondaryUv",0),
    "transform-nan":("InvalidTransform",0),
    "transform-bound":("InvalidTransform",0),
    "primary-domain":("UnsupportedSurface",0),
    "hidden":("InvalidDraw",0),
    "ordinal":("InvalidDraw",2**64-1),
    "duplicate":("DuplicateDraw",0),
    "request-budget":("ResourceBudget",None),
    "unique-budget":("ResourceBudget",None),
    "standard":("UnsupportedSurface",0),
    "selected":("UnsupportedSurface",0),
    "ambient":("UnsupportedProfile",None),
    "jitter":("UnsupportedProfile",None),
    "wrong-format":("InvalidTarget",None),
    "missing-render-usage":("InvalidTarget",None),
    "array-target":("InvalidTarget",None),
    "mip-target":("InvalidTarget",None),
    "invalid-frame":("Frame",None),
    "other-lobe":("UnsupportedSurface",0),
    "consumed-backend":("Backend",None),
}
OFFICIAL = {
    "package/src/nodes/functions/BSDF/BRDF_EON.js":(2995,"7e9cd890ce540c8a32d61a55705d706da2ff261971562c9d1ef374d7370eaf6a",("rho.mul( rho, averageAlbedo )","roughness.lessThanEqual( EON_EPSILON )","0.0571085289","0.332181442")),
    "package/src/renderers/shaders/ShaderChunk/lights_physical_pars_fragment.glsl.js":(25248,"758d3750f7012c02162d953d6e74bcef1a1e60c50ddfa4286840a960e4741148",("if ( roughness <= EON_EPSILON ) return BRDF_Lambert( rho );","roughness * sOverT","rho * rho * averageAlbedo","irradiance * diffuseBRDF * ( 1.0 - F )")),
    "package/src/nodes/accessors/MaterialNode.js":(22865,"a10027abe67bf163a2a7e12552dc7c7d859f5f90b2ea0bdd81e946bedbb3bd8e",("diffuseRoughnessNode.mul( this.getTexture( scope ).r )",)),
    "package/src/materials/MeshPhysicalMaterial.js":(18323,"bcc28371f30daac8529f37c2e7208cde6ce8014782f55e11da69d89cbc98c885",("The red channel of this texture is multiplied against","this._diffuseRoughness = 0;","this.diffuseRoughnessMap = null;")),
    "package/src/nodes/functions/PhysicalLightingModel.js":(32383,"73b5edefb11cd86287118f32c48c28d153e3256be78ae56bf4d6b98bc8061b7c",("BRDF_EON( { lightDirection, diffuseColor: diffuseColor.rgb, roughness: diffuseRoughness } )","irradiance.mul( diffuseBRDF ).mul( F.oneMinus() )")),
    "package/src/renderers/webgl/WebGLMaterials.js":(14600,"149021273d1557a9dd672add990647609ec3fab5d302e752629f3f309a06daae",("uniforms.diffuseRoughness.value = material.diffuseRoughness;","refreshTransformUniform( material.diffuseRoughnessMap, uniforms.diffuseRoughnessMapTransform );")),
}

def need(v, why):
    if not v: raise AssertionError(why)

def rec(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}

def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:
            need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))

def official(path):
    data=path.read_bytes()
    need(rec(data)=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"},"exact shared r188 source tar")
    modules={}
    with tarfile.open(path,"r:gz") as t:
        p=strict(t.extractfile("package/package.json").read())
        need(p["name"]=="three" and p["version"]=="0.188.0","exact official package")
        for n,(size,digest,clauses) in OFFICIAL.items():
            m=t.getmember(n);need(m.isfile(),"regular official module")
            b=t.extractfile(m).read()
            need(rec(b)=={"bytes":size,"sha256":digest} and all(x in b.decode() for x in clauses),"exact official source clauses "+n)
            modules[n]=rec(b)
    return {"tar":rec(data),"modules":modules,"scope":"Independent diffuse roughness/red map and direct EON/Fresnel share; existing Tria GGX, no full Three.js BRDF parity."}

def f32(x): return struct.unpack("<f",struct.pack("<f",x))[0]
def half(x): return struct.unpack("<e",struct.pack("<e",x))[0]
def dot(a,b): return math.fsum(x*y for x,y in zip(a,b,strict=True))
def unit(a):
    u=tuple(map(f32,a));q=math.sqrt(dot(u,u))
    return tuple(x/q for x in u)
def rd(c,red): return f32(f32(c["scalar"])*f32(red/255))
def linear(c,diffuse,ggx=.5):
    if not c["lit"]:return (0.,0.,0.)
    pi=math.pi;n=unit(c["n"]);l=unit(c["l"]);v=(0.,0.,1.)
    h=unit(tuple(a+b for a,b in zip(l,v,strict=True)))
    nl=min(1.,max(0.,dot(n,l)));nv=min(1.,max(0.,dot(n,v)))
    nh=min(1.,max(0.,dot(n,h)));vh=min(1.,max(0.,dot(v,h)))
    need(nl>0 and nv>0,"admitted positive horizon")
    # Compute existing GGX specular factor independently of diffuse roughness.
    a2=ggx**4;k=(ggx+1)**2/8
    d=a2/max(pi*(nh*nh*(a2-1)+1)**2,1e-6)
    geometry=lambda x:x/max(x*(1-k)+k,1e-5)
    spec=d*geometry(nl)*geometry(nv)/max(4*nl*nv,1e-4)
    m=c["metallic"];strength=c["strength"];s=dot(l,v)-nl*nv
    slope=s/max(nl,nv) if s>0 else s
    result=[]
    for rho in c["rho"]:
        f0=.04*strength*(1-m)+rho*m
        f90=strength*(1-m)+m
        fresnel=f0+(f90-f0)*(1-vh)**5
        if diffuse is None:
            # Genuine old Physical route: diffuse roughness=GGX, empirical multi-scatter and no (1-F).
            a=1/(1+.287793*ggx)
            diffuse_brdf=rho*(a*(1+ggx*slope)+rho*(1-a)*.35)/pi*(1-m)
        else:
            if diffuse<=1e-7:
                eon=rho/pi
            else:
                a=1/(1+(.5-2/(3*pi))*diffuse)
                def directional(mu):
                    x=1-mu
                    return a*(1+diffuse*x*(.0571085289+x*(.491881867+x*(-.332181442+x*.0714429953))))
                avg=a*(1+(2/3-28/(15*pi))*diffuse)
                reflected=rho*rho*avg/max(1-rho*(1-avg),1e-7)
                eon=(rho*a*(1+diffuse*slope)+reflected*max(1-directional(nl),1e-7)*max(1-directional(nv),1e-7)/max(1-avg,1e-7))/pi
            diffuse_brdf=eon*(1-m)*(1-fresnel)
        result.append(f32((diffuse_brdf+spec*fresnel)*f32(pi)*nl))
    need(all(0<=x<=1 for x in result),"all authored linear colors bounded")
    return tuple(result)
def ideal8(x):
    return 255*(12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055)
def color(c,diffuse,ggx=.5):
    vals=tuple(map(half,linear(c,diffuse,ggx)))
    return bytes([PALETTE.get(x,int(math.floor(ideal8(x)+.5))) for x in vals]+[255])
def image(rects,colors):
    need(len(rects)==len(colors),"exact independent mask")
    return b"".join(next((p for (l,t,r,b),p in zip(rects,colors,strict=True) if l<=x<r and t<=y<b),CLEAR) for y in range(64) for x in range(64))
def chart_images(c):
    old=color(c,None);return image(CELLS,(old,)*4),image(CELLS,tuple(color(c,rd(c,r)) for r in c["red"]))
def gap(a,b):
    need(len(a)==len(b) and len(a)%4==0,"full equal raw")
    return sum(x!=y for x,y in zip((a[i:i+4] for i in range(0,len(a),4)),(b[i:i+4] for i in range(0,len(b),4)),strict=True))
def centers(b):
    return [list(b[4*((t+r0)//2*64+(l+r)//2):4*((t+r0)//2*64+(l+r)//2)+4]) for l,t,r,r0 in CELLS]
def groups(cap):
    factors=(.25,.75,None,None) if cap else (0.,None,f32(128/255),1.)
    old=image(STRIPS,(color(BASE,None),)*4)
    return old,image(STRIPS,tuple(color(BASE,d) for d in factors))
def lifecycle():
    return image(CELLS,(color(BASE,0.),)*4),image(CELLS,(color(BASE,1.),)*4)
def doubled(b):
    return b"".join(b[4*(y//2*64+x//2):4*(y//2*64+x//2)+4] for y in range(128) for x in range(128))
def calibration():
    bounds=(0,12,24,36,48,64)
    return image(tuple((bounds[i],0,bounds[i+1],64) for i in range(5)), tuple(bytes((v,v,v,255)) for v in PALETTE.values()))
def model():
    out={};values=[]
    for name,c in CASES.items():
        a,b=chart_images(c)
        need(gap(a,b)==(0 if c["healthy"] else 1024),"exact independent nonvacuous chart "+name)
        out[name]=(a,b)
        for d in (None,*[rd(c,r) for r in c["red"]]):
            values.extend(half(x) for x in linear(c,d))
    for cap in (False,True):
        g=groups(cap);need(gap(*g)==(768 if cap else 1152),"exact group geometry")
    values.extend(half(x) for d in (.25,.75) for x in linear(BASE,d))
    values.extend(half(x) for x in linear(CASES["spec-only"],None,.1875))
    # A strict pre-actual bin-margin check, not a runtime numerical tolerance.
    # Exact software calibration pins the 0.5 transfer exception separately.
    margin=min(abs(ideal8(x)%1-.5) for x in values if x not in PALETTE)
    need(margin>.12,"bounded authored ideal transfer distance from rounding threshold")
    need(len(set(tuple(x) for x in centers(out["primary"][1])))==4,"all four primary roughness levels distinct")
    need(out["primary"][1]==out["decoy"][1],"red-only decoy invariant")
    need(out["scalar-zero"][1]==out["scalar-negative-zero"][1]==out["scalar-tiny"][1],"signed zero and represented tiny exact Lambert")
    need(dot(unit(CASES["positive-s"]["l"]),(0,0,1))-dot(unit(CASES["positive-s"]["n"]),unit(CASES["positive-s"]["l"]))*unit(CASES["positive-s"]["n"])[2]>0,"positive s branch")
    need(dot(unit(CASES["negative-s"]["l"]),(0,0,1))-dot(unit(CASES["negative-s"]["n"]),unit(CASES["negative-s"]["l"]))*unit(CASES["negative-s"]["n"])[2]<0,"nonpositive s branch")
    need(color(CASES["spec-only"],None)!=CLEAR and color(CASES["spec-only"],None)!=color(CASES["spec-only"],None,.1875),"real nonzero unchanged specular; GGX width remains independently observable")
    return out,margin

def named(log,name):
    t=log.decode()
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",t)==["1"] and re.findall(r"(?m)^test (.+) \.\.\. ok$",t)==[name] and t.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"actual exact one-test healthy libtest "+name)
    return t.splitlines()
def compiler(log,exitcode,desired):
    code=0 if desired else 101
    need(exitcode==f"{code}\n".encode(),"actual compile exit")
    errors=[];finished=[]
    for line in log.decode().splitlines():
        if not line.startswith("{"):continue
        j=strict(line)
        if j.get("reason")=="build-finished":finished.append(j["success"])
        if j.get("reason")=="compiler-message" and j["message"]["level"]=="error":
            m=j["message"];c=m.get("code")
            errors.append({"code":c["code"] if c else None,"message":m["message"],"primary":[s for s in m["spans"] if s["is_primary"]]})
    need(finished==[desired],"actual structured build-finished")
    if desired:need(not errors,"new exact API check successful")
    else:
        need(sorted(e["code"] for e in errors)==["E0432","E0599"],"sole genuine old API absence")
        for e in errors:
            is_import=e["code"]=="E0432"
            symbols=("GpuDrawDiffuseRoughness","GpuDiffuseRoughnessError","GpuDiffuseRoughnessMap") if is_import else ("render_with_diffuse_roughness",)
            need(all(s in e["message"] for s in symbols) and e["primary"] and all(s["file_name"].endswith("tests/r92_gpu_diffuse_roughness_api.rs") and s["line_start"]==(4 if is_import else 14) for s in e["primary"]),"exact old symbol and compiler span")
    return {"exit":code,"log":rec(log),"errors":errors}

def check(root,lines,desired):
    raw={};marks=[];modes={}
    charts,margin=model()
    prefix="true" if desired else "false"
    # Actual device limits and tier evidence are emitted by the existing device.
    limits={}
    for line in lines:
        if line.startswith("R92_LIMITS "):
            m=re.fullmatch(r"R92_LIMITS mode=(full1|full4|tier1) groups=(\d+) bindings=(\d+) textures=(\d+) samplers=(\d+) uniforms=(\d+) storage=(\d+) uniform_bytes=(\d+) buffer_bytes=(\d+)",line)
            need(m is not None and m[1] not in limits,"one actual device limit vector")
            limits[m[1]]=line
            if m[1]!="tier1":need(all(int(v)>=a for v,a in zip(m.groups()[1:],(4,13,9,8,4,4,32,32),strict=True)),"adequate actual Full stage limits")
    need(set(limits)=={"full1","full4","tier1"} and limits["full1"].replace("full1","full4",1)==limits["full4"],"same Full device limits")
    def read(mode,name,role,expect=None,size=16384):
        key=f"{mode}/{name}-{role}.rgba";p=root/key
        need(key not in raw and p.is_file() and not p.is_symlink() and p.resolve()==p,"unique regular complete raw "+key)
        b=p.read_bytes();need(len(b)==size,"exact whole raw byte size "+key)
        if expect is not None:need(b==expect,"whole independent literal RGBA "+key)
        raw[key]=rec(b);return b
    def mark(line):marks.append(line)
    def marker_adapter(mode,samples):
        mark(f"R92_ADAPTER mode={mode} samples={samples} info={ADAPTER}")
        mark(limits[mode])
    for mode,samples in zip(MODES,(1,4),strict=True):
        marker_adapter(mode,samples)
        cal=calibration();read(mode,"calibration","flat",cal);read(mode,"calibration","repeat",cal)
        mark(f"R92_CALIBRATION mode={mode} codes=0,137,187,225,255 ideal_mid=188 exact=true")
        for name,c in CASES.items():
            a,b=charts[name]
            for role,expect in (("ordinary",a),("ordinary-repeat",a),("legacy-baked",a),("desired-baked",b)):
                read(mode,name,role,expect)
            if name in ("scalar-zero","scalar-negative-zero","scalar-tiny"):read(mode,name,"standard-lambert",b)
            if name=="spec-only":read(mode,name,"ordinary-narrow-ggx",image(CELLS,(color(c,None,.1875),)*4))
            if desired:
                read(mode,name,"mapped",b);read(mode,name,"mapped-repeat",b)
            bits=struct.unpack("<I",struct.pack("<f",c["scalar"]))[0]
            mark(f"R92_CHART mode={mode} name={name} gap={gap(a,b)} desired={prefix} centers={centers(b)} scalar_bits={bits:08x} red={list(c['red'])} exact=true")
        for name,cap in (("group",False),("shared-source-cap",True)):
            a,b=groups(cap)
            for role,expect in (("ordinary",a),("ordinary-repeat",a),("legacy-baked",a),("desired-baked",b)):
                read(mode,name,role,expect)
            if desired:
                read(mode,name,"mapped",b);read(mode,name,"mapped-repeat",b)
            draws=f"Some({3 if cap else 4})" if desired else "None"
            uploads="Some([1, 0])" if desired else "None"
            mark(f"R92_GROUP mode={mode} name={name} gap={gap(a,b)} desired={prefix} ordinary_draws=1 mapped_draws={draws} uploads={uploads} shared_arc=true exact=true")
        a,b=lifecycle();old=charts["primary"][0]
        for role,expect in (("ordinary",old),("a-baked",a),("b-baked",b),("ordinary-after-clear",old),("ordinary-return",old)):
            read(mode,"lifecycle",role,expect)
        if desired:
            for role,expect in (("a",a),("b",b),("a-repeat",a),("after-clear",a)):read(mode,"lifecycle",role,expect)
        if desired:read(mode,"lifecycle","empty-delegated",old)
        read(mode,"lifecycle","resize-ordinary",doubled(old),65536)
        read(mode,"lifecycle","resize-baked",doubled(a),65536)
        if desired:read(mode,"lifecycle","resize-mapped",doubled(a),65536)
        read(mode,"lifecycle","resize-return",old)
        mark(f"R92_LIFECYCLE mode={mode} desired={prefix} aba_clear_resize_exact=true")
        for name,(error,index) in DENIALS.items():
            size=32768 if name=="array-target" else 20480 if name=="mip-target" else 16384
            for role in ("deny-before","deny-after"):read(mode,name,role,SENTINEL*(size//4),size)
            if name=="consumed-backend":mark(f"R92_BACKEND mode={mode} real_callback=true consumed_once=true")
            ordinal="None" if index is None else f"Some({index})"
            mark(f"R92_DENIAL mode={mode} name={name} kind={error} ordinal={ordinal} actual={prefix} bytes={size} unchanged=true")
        read(mode,"recovery","ordinary",old);read(mode,"recovery","legacy-baked",old)
        if desired:
            read(mode,"recovery","mapped",charts["primary"][1]);read(mode,"recovery","baked",charts["primary"][1])
        mark(f"R92_PROFILE mode={mode} desired={prefix} charts=18 changed=15 neutral=3 groups=2 denials=29")
    marker_adapter("tier1",1)
    old=read("tier1","empty","ordinary")
    # Tier1 keeps its own ordinary shader, not claimed equal to Full.
    need(all(old[i+3]==255 for i in range(0,len(old),4)) and any(old[i:i+3]!=bytes(3) for i in range(0,len(old),4)),"nonblank opaque Tier1 actual")
    read("tier1","empty","ordinary-repeat",old)
    if desired:read("tier1","empty","delegated",old)
    for role in ("deny-before","deny-after"):read("tier1","nonempty",role,SENTINEL*4096)
    mark(f"R92_TIER1 desired={prefix} empty_exact=true nonempty_unchanged=true")
    mark(f"R92_TERMINAL desired={prefix} full_profiles=2 chart_cases=36 grouped=4 typed_or_nocall=59")
    need([l for l in lines if l.startswith("R92_")]==marks and len(marks)==114,"strict ordered complete actual marker grammar")
    actual={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() or p.is_symlink()}
    need(actual==set(raw) and len(raw)==(409 if desired else 312),"complete exact raw inventory")
    need(sum(v["bytes"] for v in raw.values())==(7077888 if desired else 5390336),"exact raw byte total")
    return raw,marks,margin

def verify(a):
    desired=a.phase=="corrected"
    runtime=a.runtime_log.read_bytes()
    need(a.runtime_exit.read_bytes()==b"0\n","actual old healthy/new desired runtime exit")
    lines=named(runtime,"r92_gpu_diffuse_roughness_"+("desired" if desired else "legacy"))
    raw,marks,margin=check(a.raw.resolve(),lines,desired)
    comp=compiler(a.compile_log.read_bytes(),a.compile_exit.read_bytes(),desired)
    off=official(a.official_tar)
    prior=None
    if desired:
        need(a.prior is not None,"exact admitted old receipt required")
        b=a.prior.read_bytes();p=strict(b)
        need(p["schema"]=="tria-r92-native-gpu-diffuse-roughness-actual-v1" and p["phase"]=="old" and p["adapter"]==ADAPTER and p["official"]==off and p["compile"]["exit"]==101 and p["runtime"]["exit"]==0 and p["actualTypedDenials"]==0 and p["oldNoCallPairs"]==59 and p["rawCount"]==312 and p["rawBytes"]==5390336 and len(p["raw"])==312 and all(raw.get(n)==v for n,v in p["raw"].items()) and len(set(raw)-set(p["raw"]))==97,"all actual old 312 raw literal; old never simulated new denial")
        prior={"receipt":rec(b),"literalOldRaw":312,"newActualRaw":97}
    else:need(a.prior is None,"old never imports desired result")
    return {"schema":"tria-r92-native-gpu-diffuse-roughness-actual-v1","phase":a.phase,"adapter":ADAPTER,"official":off,"compile":comp,"runtime":{"exit":0,"log":rec(runtime)},"raw":raw,"rawCount":len(raw),"rawBytes":sum(v["bytes"] for v in raw.values()),"primaryMarkers":marks,"markerCount":len(marks),"analyticIdealBinMargin":margin,"oldGapCharts":30,"healthyCharts":6,"groupedCharts":4,"actualTypedDenials":59 if desired else 0,"oldNoCallPairs":0 if desired else 59,"prior":prior,"scope":"Native Full1/4 explicit static opaque direct roughness and red map, existing GGX unaffected. Exact demonstrated software Vulkan fixture only; no physical timing, total Three BRDF/IBL or universal rounding parity."}

def self_test():
    out,margin=model()
    a,b=out["primary"];narrow=image(CELLS,(color(CASES["spec-only"],None,.1875),)*4)
    need(len(a)==len(b)==16384 and gap(a,b)==1024 and len(calibration())==16384,"whole pure masks")
    bad=[]
    for label,got,wanted in (("legacy-as-desired",a,b),("wrong-map-chart",out["complement"][1],b),("wrong-map-scalar",out["fractional"][1],b),("changed-ggx",narrow,out["spec-only"][1]),("truncated",b[:-4],b),("mutated-sentinel",SENTINEL[:-1]+b"\0",SENTINEL)):
        try:need(got==wanted,"negative "+label)
        except AssertionError:bad.append(label)
    need(len(bad)==6,"all six pure wrong-path negatives")
    print(json.dumps({"status":"R92_DIFFUSE_ROUGHNESS_PURE_PASS","actual_runtime":False,"charts":18,"groups":2,"typed_or_nocall":59,"old_raw":312,"desired_raw":409,"negative":bad,"analyticIdealBinMargin":margin,"analyticCenters":{n:{"old":centers(a),"new":centers(b)} for n,(a,b) in out.items()}},sort_keys=True))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true");p.add_argument("--phase",choices=("old","corrected"))
    for n in ("raw","compile-log","compile-exit","runtime-log","runtime-exit","official-tar","prior"):p.add_argument("--"+n,type=Path)
    a=p.parse_args()
    if a.self_test:need(a.phase is None,"pure self-test distinct");self_test()
    else:
        need(all(v is not None for k,v in vars(a).items() if k not in ("self_test","prior")),"complete actual arguments")
        print(json.dumps(verify(a),sort_keys=True,indent=2))

if __name__=="__main__":main()
