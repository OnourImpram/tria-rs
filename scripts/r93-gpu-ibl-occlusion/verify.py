#!/usr/bin/env python3
"""R93 explicit native IBL indirect occlusion: independent full-raw guard.
No old desired-API call, no simulated device result, no universal Three BRDF
or display transfer claim. The existing same-host ordinary renderer generates
independent baked material/SH/cubemap references, whose full raw bytes are
retained and compared to new actual. Pure analytic self-test is NOT runtime.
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
MODES=("full1","full4")
CELLS=((16,16,32,32),(32,16,48,32),(16,32,32,48),(32,32,48,48))
STRIPS=tuple((8+i*14,16,20+i*14,48) for i in range(4))
OCC=(10,24,18,40)
SENTINEL=bytes((17,83,149,211));CLEAR=bytes((0,0,0,255));MAGENTA=bytes((255,0,255,255))
PALETTE=(0,137,187,225,255)
RED=(0,64,128,255)
# Independent chart/layout and published model; no Rust fixture imports.
def case(red=RED,strength=1.,rho=(.5,.5,.5),nv=1.,rough=.0625,metal=0.,specular=0.,env="diffuse",gap=512,direct=False,emission=False):
    return dict(red=red,strength=strength,rho=rho,nv=nv,rough=rough,metal=metal,specular=specular,env=env,gap=gap,direct=direct,emission=emission)
def spec(**kw):return case(**{"env":"spec","metal":1.,"specular":1.,**kw})
CASES={
    "diffuse-primary":case(),
    "diffuse-physical":case(),
    "fractional-strength":case(strength=.5,gap=768),
    "complement":case((64,0,255,128)),
    "retained-source-uv0":case((128,255,0,64)),
    "repeat":case((64,0,255,128)),
    "mirror":case((64,0,255,128)),
    "quarter":case((64,255,0,128)),
    "decoy-rgba":case(),
    "specular-normal":spec(),
    "specular-grazing":spec(nv=.125),
    "specular-grazing-rough":spec(nv=.125,rough=.75),
    "diffuse-colored":case((64,)*4,rho=(.75,.5,.25),gap=1024),
    "mixed-lobes":case((64,)*4,metal=.5,specular=1.,env="mixed",gap=1024),
    "low-diffuse-no-bounce":case(rho=(.0625,)*3,gap=0),
    "strength-zero":case(strength=0.,gap=0),
    "white-visibility":spec(red=(255,)*4,gap=0),
    "black-visibility":spec(red=(0,)*4,gap=0),
    "direct-only":case(env="black",direct=True,gap=0),
    "emissive-only":case(env="black",emission=True,gap=0),
    "diffuse-direct-emission":case(direct=True,emission=True),
}
DENIALS={
 "no-map":("UnsupportedSource",0),"source-srgb":("UnsupportedSource",0),
 "source-linear":("UnsupportedSource",0),"source-mips":("UnsupportedSource",0),
 "source-compressed":("UnsupportedSource",0),"zero-invalid-source":("UnsupportedSource",0),
 "missing-complement":("Frame",None),"invalid-transform":("Frame",None),
 "transform-bound":("InvalidTransform",0),"primary-domain":("InvalidTransform",0),"dummy-transform-bound":("InvalidTransform",0),
 "hidden":("InvalidDraw",0),"ordinal":("InvalidDraw",2**64-1),"duplicate":("DuplicateDraw",0),
 "request-budget":("ResourceBudget",None),"unique-budget":("ResourceBudget",None),"unlit":("UnsupportedSurface",0),
 "other-lobe":("UnsupportedSurface",0),"hidden-unsupported":("UnsupportedSurface",1),
 "ambient":("UnsupportedProfile",None),"jitter":("UnsupportedProfile",None),"perspective":("UnsupportedProfile",None),
 "missing-hdr":("InvalidSource",None),"procedural-hdr":("InvalidSource",None),"hdr-intensity":("SourceRange",None),"hdr-budget":("SourceRange",None),
 "wrong-format":("InvalidTarget",None),"missing-render-usage":("InvalidTarget",None),
 "array-target":("InvalidTarget",None),"mip-target":("InvalidTarget",None),"target-budget":("ResourceBudget",None),
 "invalid-frame":("Frame",None),"consumed-backend":("Backend",None),
}
OFFICIAL={
 "package/src/renderers/shaders/ShaderChunk/aomap_fragment.glsl.js":(1059,"b5ab1d3de57c656aa48a150c008529c07e4eba9feb3194640cdd169ffc062bc3",("computeMultiBounceOcclusion( ambientOcclusion, material.diffuseContribution )","computeSpecularOcclusion( dotNV, ambientOcclusion, material.roughness )","computeMultiBounceOcclusion( specularOcclusion, material.specularColorBlended )")),
 "package/src/renderers/shaders/ShaderChunk/lights_physical_pars_fragment.glsl.js":(25248,"758d3750f7012c02162d953d6e74bcef1a1e60c50ddfa4286840a960e4741148",("computeSpecularOcclusion(","computeMultiBounceOcclusion(","2.0404","4.7951","2.7552")),
 "package/src/nodes/accessors/MaterialNode.js":(22865,"a10027abe67bf163a2a7e12552dc7c7d859f5f90b2ea0bdd81e946bedbb3bd8e",("scope === MaterialNode.AO","this.getTexture( scope ).r.sub( 1.0 ).mul( this.getFloat( 'aoMapIntensity' ) ).add( 1.0 )")),
 "package/src/nodes/functions/PhysicalLightingModel.js":(32383,"73b5edefb11cd86287118f32c48c28d153e3256be78ae56bf4d6b98bc8061b7c",("multiBounceOcclusion( ambientOcclusion, diffuseContribution )","multiBounceOcclusion( soNode, specularColorBlended )","computeSpecularOcclusion( normalView, roughness )")),
}
def need(v,why):
    if not v:raise AssertionError(why)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def official(p):
    b=p.read_bytes();need(rec(b)=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"},"exact official npm tar")
    out={}
    with tarfile.open(p,"r:gz") as t:
        need(len(t.getnames())==len(set(t.getnames())),"no duplicate source names")
        for n,(size,digest,tokens) in OFFICIAL.items():
            m=t.getmember(n);need(m.isfile(),"official regular source "+n);raw=t.extractfile(m).read()
            need(rec(raw)=={"bytes":size,"sha256":digest} and all(x in raw.decode() for x in tokens),"official exact source + formula seam "+n)
            out[n]=rec(raw)
    return {"tar":rec(b),"modules":out}
def vis(a,c):
    if a in (0.,1.):return a
    p=2.0404*c-.3324;q=.6417-4.7951*c;r=2.7552*c+.6903
    return min(1.,max(a,((a*p+q)*a+r)*a))
def spec_vis(n,a,r):
    if a in (0.,1.):return a
    return min(1.,max(0.,(n+a)**(2.**(-16.*r-1.))-1.+a))
def factors(c,red):
    a=1.-c["strength"]*(1.-red/255)
    d=tuple(vis(a,col*(1-c["metal"])) for col in c["rho"])
    sp=tuple(vis(spec_vis(c["nv"],a,c["rough"]),.04*c["specular"]*(1-c["metal"])+col*c["metal"]) for col in c["rho"])
    return a,d,sp
def signs(c,red):
    a,d,s=factors(c,red)
    if c["env"]=="black":return (0,)*3
    selected=d if c["env"]=="diffuse" else s if c["env"]=="spec" else tuple((u+v)/2 for u,v in zip(d,s,strict=True))
    return tuple(0 if abs(x-a)<1e-12 else 1 if x>a else -1 for x in selected)
def half(x):return struct.unpack("<e",struct.pack("<e",x))[0]
def table(nv,r):
    # Independent analytic ideal check of the existing split-sum LUT only;
    # never supply it as actual device output or as a matching tolerance.
    k=r*r*.5;op=lambda c:c/max(c*(1-k)+k,1e-5);side=math.sqrt(1-nv*nv);a=b=0.
    for i in range(64):
        u=int(f"{i:032b}"[::-1],2)/2**32;z2=max(0.,(1-u)/(1+(r**4-1)*u));hz=math.sqrt(z2)
        hx=math.cos(math.tau*i/64)*math.sqrt(max(0.,1-z2));vh=max(0.,side*hx+nv*hz);nl=2*vh*hz-nv
        if nl>0:
            seen=op(nv)*op(nl)*vh/max(hz*nv,1e-5);f=(1-vh)**5;a+=(1-f)*seen;b+=f*seen
    return half(a/64),half(b/64)
def lut(n,r):
    x=max(0.,min(127.,n*128-.5));y=max(0.,min(127.,r*128-.5));i=min(126,int(x));j=min(126,int(y));u=x-i;v=y-j
    rows=[table(max(.01,(k+.5)/128),max(.02,(l+.5)/128)) for l in (j,j+1) for k in (i,i+1)]
    return tuple(sum(w*q[k] for w,q in zip(((1-u)*(1-v),u*(1-v),(1-u)*v,u*v),rows,strict=True)) for k in range(2))
def ideal_transfer(x):return 255*(12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055)
def ideal_mixed():
    c=CASES["mixed-lobes"];a,d,s=factors(c,64);la,lb=lut(c["nv"],c["rough"])
    f0=.04*(1-c["metal"])+.5*c["metal"];kd=(1-f0)*(1-c["metal"])
    irr=kd*2*.282095*.5;rad=.625*(f0*la+lb)
    result=(irr+rad)*a,irr*d[0]+rad*s[0],irr*d[0]+half(.625*s[0])*(f0*la+lb),(irr+rad)*d[0],(irr+rad)*s[0]
    codes=tuple(ideal_transfer(half(x)) for x in result)
    need(round(codes[1])==round(codes[2]) and abs(codes[1]-round(codes[1]))<.20 and codes[1]-codes[3]>3 and codes[4]-codes[1]>2,"mixed distinct wrong common hypotheses, ideal high margin")
    return {"visibility":a,"diffuseFactor":d[0],"specularFactor":s[0],"idealNotActualCodes":codes}
def model():
    rows={}
    need(len(CASES)==21 and len(DENIALS)==33,"fixed chart and denial inventory")
    for n,c in CASES.items():
        s=[signs(c,r) for r in c["red"]];need(sum(any(x) for x in s)*256==c["gap"],"independent nonvacuous geometric gap "+n)
        rows[n]={"signs":s,"factors":[factors(c,r) for r in c["red"]],"gap":c["gap"]}
    need(sum(x["gap"]>0 for x in rows.values())==15 and sum(x["gap"]==0 for x in rows.values())==6,"fixed changed/healthy counts")
    need(rows["specular-grazing"]["signs"][1]==(-1,-1,-1) and rows["specular-grazing"]["signs"][2]==(1,1,1),"near-grazing darkening and mid-visibility brightening")
    need(rows["specular-normal"]["signs"][1]==(1,1,1) and rows["specular-grazing-rough"]["signs"][1]==(1,1,1),"normal and broad roughness control")
    return {"charts":rows,"mixed":ideal_mixed()}
def pixel(data,x,y,w=64):return data[(y*w+x)*4:(y*w+x)*4+4]
def inside(x,y,r):return r[0]<=x<r[2] and r[1]<=y<r[3]
def centers(data):return tuple(pixel(data,(a+c)//2,(b+d)//2) for a,b,c,d in CELLS)
def cell_image(colors):
    return b"".join(next((c for r,c in zip(CELLS,colors,strict=True) if inside(x,y,r)),CLEAR) for y in range(64) for x in range(64))
def calibration():
    return b"".join(bytes((PALETTE[sum(x>=i for i in (12,24,36,48))],)*3+(255,)) for y in range(64) for x in range(64))
def gap(a,b):
    need(len(a)==len(b) and not len(a)%4,"complete equal-sized raw buffers")
    return sum(a[i:i+4]!=b[i:i+4] for i in range(0,len(a),4))
def chart_gate(name,a,b):
    c=CASES[name];x,y=centers(a),centers(b)
    need(len(a)==len(b)==16384 and a==cell_image(x) and b==cell_image(y) and gap(a,b)==c["gap"],"full exact masks and gap "+name)
    for red,pa,pb in zip(c["red"],x,y,strict=True):
        need(pa[3]==pb[3]==255,"opaque output")
        s=signs(c,red)
        need(tuple((v>u)-(v<u) for u,v in zip(pa[:3],pb[:3],strict=True))==s,"independent directional visibility sign "+name)
    if name in ("specular-normal","specular-grazing","specular-grazing-rough","direct-only","emissive-only"):
        need(any(v!=CLEAR for v in x),"nonblank genuine healthy reference "+name)
    return x,y
def named(log,name):
    t=log.decode();need(re.findall(r"(?m)^running (\d+) tests?\s*$",t)==["1"] and re.findall(r"(?m)^test (.+) \.\.\. ok$",t)==[name] and t.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"exact actual one-test libtest --show-output "+name)
    return t.splitlines()
def compiler(log,exitcode,desired):
    code=0 if desired else 101;need(exitcode==f"{code}\n".encode(),"actual compile exit")
    errs=[];finished=[]
    for line in log.decode().splitlines():
        if not line.startswith("{"):continue
        j=strict(line)
        if j.get("reason")=="build-finished":finished.append(j["success"])
        if j.get("reason")=="compiler-message" and j["message"]["level"]=="error":
            m=j["message"];c=m.get("code");errs.append({"code":c["code"] if c else None,"message":m["message"],"primary":[s for s in m["spans"] if s["is_primary"]]})
    need(finished==[desired],"actual structured build-finished")
    if desired:need(not errs,"new exact API")
    else:
        need(sorted(e["code"] for e in errs)==["E0432","E0599"],"sole genuine missing API red")
        for e in errs:
            imp=e["code"]=="E0432";symbol="GpuIblOcclusionError" if imp else "render_with_ibl_occlusion"
            need(symbol in e["message"] and e["primary"] and all(s["file_name"].endswith("tests/r93_gpu_ibl_occlusion_api.rs") and s["line_start"]==(4 if imp else 13) for s in e["primary"]),"exact API symbol/spans")
    return {"exit":code,"log":rec(log),"errors":errs}
def check(root,lines,desired):
    raw={};marks=[];limits={};prefix=str(desired).lower();math_receipt=model()
    for line in lines:
        if line.startswith("R93_LIMITS "):
            m=re.fullmatch(r"R93_LIMITS mode=(full1|full4|tier1) groups=(\d+) bindings=(\d+) textures=(\d+) samplers=(\d+) uniforms=(\d+) storage=(\d+) uniform_bytes=(\d+) buffer_bytes=(\d+)",line)
            need(m is not None and m[1] not in limits,"one actual device limits vector");limits[m[1]]=line
            if m[1]!="tier1":need(all(int(v)>=a for v,a in zip(m.groups()[1:],(4,10,8,7,3,4,32,32),strict=True)),"actual Full device limits")
    need(set(limits)=={"full1","full4","tier1"} and limits["full1"].replace("full1","full4",1)==limits["full4"],"same Full actual stage limits")
    def read(mode,name,role,expect=None,size=16384):
        key=f"{mode}/{name}-{role}.rgba";p=root/key
        need(key not in raw and p.is_file() and not p.is_symlink() and p.resolve()==p,"unique complete raw "+key)
        b=p.read_bytes();need(len(b)==size,"exact whole raw byte size "+key)
        if expect is not None:need(b==expect,"whole actual literal RGBA "+key)
        raw[key]=rec(b);return b
    def mark(s):marks.append(s)
    def adapter(mode,samples):
        mark(f"R93_ADAPTER mode={mode} samples={samples} info={ADAPTER}");mark(limits[mode])
    for mode,samples in zip(MODES,(1,4),strict=True):
        adapter(mode,samples);cal=calibration();read(mode,"calibration","flat",cal);read(mode,"calibration","repeat",cal)
        mark(f"R93_CALIBRATION mode={mode} codes=0,137,187,225,255 ideal_mid=188 exact=true")
        actual={}
        for name,c in CASES.items():
            a=read(mode,name,"ordinary");read(mode,name,"ordinary-repeat",a);read(mode,name,"legacy-baked",a);b=read(mode,name,"desired-baked")
            chart_gate(name,a,b);actual[name]=(a,b)
            if name=="mixed-lobes":
                x=read(mode,name,"wrong-common-diffuse");y=read(mode,name,"wrong-common-specular")
                need(gap(x,b)==gap(y,b)==1024 and x==cell_image(centers(x)) and y==cell_image(centers(y)),"both wrong common hypotheses reject completely")
                need(all(u<v<w for pa,pb,pc in zip(centers(x),centers(b),centers(y),strict=True) for u,v,w in zip(pa[:3],pb[:3],pc[:3],strict=True)),"independent mixed lobe ordering")
            if desired:read(mode,name,"mapped",b);read(mode,name,"mapped-repeat",b)
            mark(f"R93_CHART mode={mode} name={name} gap={c['gap']} desired={prefix} red={list(c['red'])} exact=true")
        # Current actual independent chart metamorphic references: exact permutations only.
        base=actual["diffuse-primary"]
        for n in ("complement","retained-source-uv0","repeat","mirror","quarter","decoy-rgba"):
            ords=[RED.index(r) for r in CASES[n]["red"]]
            for i in range(2):
                need(actual[n][i]==cell_image(tuple(centers(base[i])[j] for j in ords)),"actual transformed red-only chart "+n)
        groups={}
        for n,cap in (("group",False),("shared-cap",True)):
            a=read(mode,n,"ordinary");read(mode,n,"ordinary-repeat",a);b=read(mode,n,"desired-baked")
            need(gap(a,b)==640,"selected original ordinals and occluder")
            for y in range(64):
                for x in range(64):
                    occ=inside(x,y,OCC);i=next((i for i,r in enumerate(STRIPS) if inside(x,y,r)),None)
                    pa=pb=MAGENTA if occ else CLEAR if i is None else centers(base[0])[1]
                    if not occ and i in (0,2):pb=centers(base[1])[1]
                    need(pixel(a,x,y)==pa and pixel(b,x,y)==pb,"literal group geometry/coverage")
            if desired:read(mode,n,"mapped",b);read(mode,n,"mapped-repeat",b)
            groups[n]=(a,b);mark(f"R93_GROUP mode={mode} name={n} desired={prefix} selected=1,3 gap=640 logical_unique={16*1024*1024 if cap else 4} exact=true")
        need(groups["group"]==groups["shared-cap"],"exact 16MiB immutable shared Arc logical positive")
        a=read(mode,"life","a-ordinary");ab=read(mode,"life","a-baked");b=read(mode,"life","b-ordinary");bb=read(mode,"life","b-baked")
        need(a==cell_image((centers(actual["specular-normal"][0])[1],)*4) and ab==cell_image((centers(actual["specular-normal"][1])[1],)*4),"source A exact normal-spec chart")
        need(a!=b and ab!=bb and gap(a,ab)==gap(b,bb)==1024,"genuine two-source ABA")
        read(mode,"life","a-restored-ordinary",a)
        if desired:
            for role,q in (("a-mapped",ab),("b-mapped",bb),("a-returned",ab),("b-interlude",b),("a-after-interlude",ab)):read(mode,"life",role,q)
        read(mode,"life","a-after-clear-ordinary",a)
        if desired:read(mode,"life","a-after-clear-mapped",ab)
        ro=read(mode,"life","resize-ordinary",size=65*33*4);rb=read(mode,"life","resize-baked",size=65*33*4)
        need(ro!=rb and all(q[i+3]==255 for q in (ro,rb) for i in range(0,len(q),4)),"real odd size complete outputs")
        if desired:read(mode,"life","resize-mapped",rb,65*33*4)
        mark(f"R93_LIFECYCLE mode={mode} desired={prefix} sources=aba clear=true resize=65x33 exact=true")
        e=read(mode,"empty","ordinary");read(mode,"empty","ordinary-repeat",e);need(any(c!=CLEAR for c in centers(e)),"visible no-IBL ordinary")
        if desired:read(mode,"empty","delegated",e)
        mark(f"R93_EMPTY mode={mode} desired={prefix} absent_ibl_exact=true")
        for n,(kind,ordv) in DENIALS.items():
            size={"array-target":32768,"mip-target":20480,"target-budget":2049*2048*4}.get(n,16384)
            for role in ("deny-before","deny-after"):read(mode,n,role,SENTINEL*(size//4),size)
            if n=="consumed-backend":mark(f"R93_BACKEND mode={mode} real_callback=true consumed_once=true")
            ords="None" if ordv is None else f"Some({ordv})"
            mark(f"R93_DENIAL mode={mode} name={n} kind={kind} ordinal={ords} actual={prefix} bytes={size} unchanged=true")
        read(mode,"recovery","ordinary",a);read(mode,"recovery","legacy-baked",a)
        if desired:read(mode,"recovery","mapped",ab);read(mode,"recovery","baked",ab)
        mark(f"R93_PROFILE mode={mode} desired={prefix} charts=21 changed=15 neutral=6 groups=2 denials=33")
    adapter("tier1",1)
    a=read("tier1","empty","ordinary");read("tier1","empty","ordinary-repeat",a);need(any(c!=CLEAR for c in centers(a)),"nonblank Tier1 ordinary")
    if desired:read("tier1","empty","delegated",a)
    for role in ("deny-before","deny-after"):read("tier1","nonempty",role,SENTINEL*4096)
    mark(f"R93_TIER1 desired={prefix} empty_exact=true nonempty_unchanged=true")
    mark(f"R93_TERMINAL desired={prefix} full_profiles=2 chart_cases=42 grouped=4 typed_or_nocall=67")
    need([x for x in lines if x.startswith("R93_")]==marks and len(marks)==130,"strict complete ordered marker grammar")
    actual={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() or p.is_symlink()}
    need(actual==set(raw) and len(raw)==(461 if desired else 348),"exact complete raw inventory")
    need(sum(v["bytes"] for v in raw.values())==(74664216 if desired else 72828432),"exact raw byte total")
    return raw,marks,math_receipt
def verify(a):
    desired=a.phase=="corrected";runtime=a.runtime_log.read_bytes();need(a.runtime_exit.read_bytes()==b"0\n","genuine healthy old/desired runtime")
    lines=named(runtime,"r93_gpu_ibl_occlusion_"+("desired" if desired else "legacy"))
    raw,marks,math_receipt=check(a.raw.resolve(),lines,desired);comp=compiler(a.compile_log.read_bytes(),a.compile_exit.read_bytes(),desired);off=official(a.official_tar);prior=None
    if desired:
        need(a.prior is not None,"admitted exact old receipt required");b=a.prior.read_bytes();p=strict(b)
        need(p["schema"]=="tria-r93-native-gpu-ibl-occlusion-actual-v1" and p["phase"]=="old" and p["adapter"]==ADAPTER and p["official"]==off and p["compile"]["exit"]==101 and p["runtime"]["exit"]==0 and p["actualTypedDenials"]==0 and p["oldNoCallPairs"]==67 and p["rawCount"]==348 and p["rawBytes"]==72828432 and len(p["raw"])==348 and all(raw.get(n)==v for n,v in p["raw"].items()) and len(set(raw)-set(p["raw"]))==113,"all old actual raw literal, 113 desired new, no fake old typed results")
        prior={"receipt":rec(b),"literalOldRaw":348,"newActualRaw":113}
    else:need(a.prior is None,"old never imports desired evidence")
    return {"schema":"tria-r93-native-gpu-ibl-occlusion-actual-v1","phase":a.phase,"adapter":ADAPTER,"official":off,"compile":comp,"runtime":{"exit":0,"log":rec(runtime)},"raw":raw,"rawCount":len(raw),"rawBytes":sum(v["bytes"] for v in raw.values()),"primaryMarkers":marks,"markerCount":len(marks),"independentMath":math_receipt,"oldGapCharts":30,"healthyCharts":12,"groupedCharts":4,"actualTypedDenials":67 if desired else 0,"oldNoCallPairs":0 if desired else 67,"prior":prior,"scope":"Native Full1/4 static opaque orthographic authored HDR/AO; separate indirect visibility and bounded logical resources, existing SH/cubemap/BRDF and direct/emission preserved. Actual CPU Vulkan software only. No physical FPS, VRAM, complete Three BRDF/PMREM, Web ABI or cross-device transfer claim."}
def self_test():
    m=model();c=CASES["diffuse-primary"];a=cell_image(tuple(bytes((v,v,v,255)) for v in (0,55,90,140)));b=cell_image(tuple(bytes((v,v,v,255)) for v in (0,70,110,140)))
    chart_gate("diffuse-primary",a,b);need(len(calibration())==16384,"complete calibration")
    negatives=[]
    for label,x,y in (("legacy-as-desired",a,a),("truncated",a,b[:-4]),("wrong-direction",b,a),("wrong-map-cell",a,cell_image((centers(b)[1],centers(b)[0],centers(b)[2],centers(b)[3])))):
        try:chart_gate("diffuse-primary",x,y)
        except AssertionError: negatives.append(label)
        else:raise AssertionError("negative escaped "+label)
    need(len(negatives)==4,"pure negative checks")
    return {"classification":"PURE_MATH_AND_GEOMETRY_ONLY_NOT_RUNTIME","charts":len(CASES),"changed":15,"healthy":6,"mixed":m["mixed"],"negatives":negatives,"oldRaw":348,"desiredRaw":461,"oldBytes":72828432,"desiredBytes":74664216,"typedOrNoCall":67}
def cli():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--phase",choices=("old","corrected"))
    for k in ("raw","runtime-log","runtime-exit","compile-log","compile-exit","official-tar","prior","output"):p.add_argument("--"+k,type=Path)
    a=p.parse_args()
    if a.self_test:print(json.dumps(self_test(),sort_keys=True));return
    need(all(getattr(a,k) is not None for k in ("phase","raw","runtime_log","runtime_exit","compile_log","compile_exit","official_tar","output")),"exact arguments")
    result=verify(a);text=json.dumps(result,sort_keys=True,indent=2)+"\n";a.output.write_text(text)
    print(json.dumps({"phase":result["phase"],"raw":result["rawCount"],"bytes":result["rawBytes"],"typed":result["actualTypedDenials"],"noCall":result["oldNoCallPairs"],"markers":result["markerCount"],"receipt":rec(text.encode())},sort_keys=True))
if __name__=="__main__":cli()
