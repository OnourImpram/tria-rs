#!/usr/bin/env python3
"""Independent actual native R94 fabric sheen chart and raw evidence guard.
The pure self-test never produces or substitutes actual native GPU evidence."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import re
import tarfile

SIZE=64
BYTES=SIZE*SIZE*4
BLACK=bytes((0,0,0,255))
MAGENTA=bytes((255,0,255,255))
SENTINEL=bytes((17,83,149,211))
CELLS=((16,16,32,32),(32,16,48,32),(16,32,32,48),(32,32,48,48))
GROUP=tuple((8+14*i,16,20+14*i,48)for i in range(4))
CASES=dict((
    ("white-neutral",0),
    ("roughness-alpha",768),
    ("roughness-decoy",768),
    ("color-rgb",768),
    ("color-decoy",768),
    ("both-primary",768),
    ("independent-complementary",1024),
    ("retained-source-uv0",1024),
    ("independent-transforms",768),
    ("mirror",1024),
    ("quarter",1024),
    ("decoy-channels-view",768),
    ("srgb-endpoints",768),
    ("linear-mid",768),
    ("srgb-mid",768),
    ("floor-order",768),
    ("floor-neutral",0),
    ("zero-authored-tint",0),
    ("black-tint-base",1024),
    ("base-plus-sheen",768),
    ("no-light",0),
    ("group-physical",1152),
    ("occluder",256),
    ("shared-source-cap",0),
))
DENIALS=(
    ("ordinal","InvalidDraw","18446744073709551615","none"),("duplicate","DuplicateDraw","0","none"),
    ("missing-both","MissingMaps","0","none"),("hidden","InvalidDraw","0","none"),("empty-draw","InvalidDraw","0","none"),
    ("missing-roughness-chart","MissingSecondaryUv","0","roughness"),("missing-color-chart","MissingSecondaryUv","0","color"),
    ("srgb-roughness","UnsupportedSource","0","roughness"),("zero-invalid-source","UnsupportedSource","0","roughness"),("cpu-mip-source","UnsupportedSource","0","color"),("source-size","Size","none","none"),("filtered-roughness","UnsupportedSource","0","roughness"),("filtered-color","UnsupportedSource","0","color"),
    ("stored-mips","UnsupportedSource","0","color"),("compressed","UnsupportedSource","0","roughness"),
    ("nan-roughness-transform","InvalidTransform","0","roughness"),("huge-color-transform","InvalidTransform","0","color"),
    ("ordinary-dummy-transform","UnsupportedSurface","0","none"),("primary-domain","UnsupportedSurface","0","none"),("authored-custom","UnsupportedProfile","none","none"),
    ("blend","UnsupportedSurface","0","none"),("mask","UnsupportedSurface","0","none"),("selected","UnsupportedSurface","0","none"),("unlit-selected","UnsupportedSurface","0","none"),
    ("caster","UnsupportedSurface","0","none"),("posed","UnsupportedSurface","0","none"),("competing-lobe","UnsupportedSurface","0","none"),
    ("legacy-ior","UnsupportedSurface","0","none"),("ibl","UnsupportedProfile","none","none"),("bloom","UnsupportedProfile","none","none"),("jitter","UnsupportedProfile","none","none"),
    ("request-budget","ResourceBudget","none","none"),("unique-budget","ResourceBudget","none","none"),
    ("wrong-format","InvalidTarget","none","none"),("missing-render-usage","InvalidTarget","none","none"),("array-target","InvalidTarget","none","none"),("mip-target","InvalidTarget","none","none"),("target-budget","ResourceBudget","none","none"),("invalid-frame","Frame","none","none"),
    ("hidden-unbound-selected","UnsupportedSurface","0","none"),("perspective-camera","UnsupportedProfile","none","none"),
    ("late-invalid-slot","UnsupportedSource","3","color"),("late-invalid-draw","InvalidDraw","18446744073709551615","none"),
    ("consumed-backend","Backend","none","none"),
)
ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
def need(v,m):
    if not v:raise AssertionError(m)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def pairs(rows):
        d={}
        for k,v in rows:
            need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def pixel(b,x,y):return b[4*(y*SIZE+x):4*(y*SIZE+x+1)]
def uniform(b,r):
    x,y,z,w=r;vals={pixel(b,i,j)for j in range(y,w)for i in range(x,z)}
    need(len(vals)==1,"whole uniform exact rectangle");return vals.pop()
def image(rects,swatches):
    return b"".join(next((c for (l,t,r,b),c in zip(rects,swatches,strict=True)if l<=x<r and t<=y<b),BLACK)for y in range(SIZE)for x in range(SIZE))
def whole(b,rects):
    colors=[uniform(b,r)for r in rects];need(b==image(rects,colors),"literal whole rectangle geometry and background")
    need(all(len(c)==4 and c[3]==255 for c in colors),"opaque actual output")
    return colors
def gray(v):return bytes((v,v,v,255))
def channel(v,k):
    return bytes(tuple(v if i==k else 0 for i in range(3))+(255,))
def gap(a,b):
    need(len(a)==len(b)==BYTES,"complete raw bytes")
    return sum(a[i:i+4]!=b[i:i+4]for i in range(0,BYTES,4))

def only(p,k):return bytes(tuple(p[i] if i==k else 0 for i in range(3))+(255,))
def shown(v):
    return len(v)==4 and v[3]==255 and min(v[:3])>0 and v[0]>v[1]>v[2]
def solid(p):return [p]*4
def ideal():
    # Independent f64 ideal mathematical sensitivity, NOT actual image codes
    # and NOT a tolerance for native texture decoding or sRGB conversion.
    def linear(n,r,t):
        inv=1/max(.04,r)
        return (2+inv)*max(1-n*n,1e-4)**(.5*inv)/(2*math.pi)*.25*n*8*t
    def srgb(x):
        return round((12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055)*255)
    codes=[[srgb(linear(.8,.75*a/255,t))for t in (.75,.5,.25)]for a in(0,64,128,255)]
    floor=[[srgb(linear(.125,r,t))for t in(.75,.5,.25)]for r in(.04,.0625)]
    need(codes==[[0,0,0],[86,70,49],[132,109,78],[154,128,92]] and floor==[[212,177,129],[183,152,111]],"ideal analytic sensitivity")
    return {"unobservedIdealRoughnessCodes":codes,"unobservedIdealFloorCodes":floor,"nativeMatchingTolerance":None}
def derive(frames):
    o={};r={}
    for k,(a,b) in frames.items():
        rect=GROUP if k=="group-physical"else CELLS
        o[k]=whole(a,rect);r[k]=whole(b,rect)
        need(gap(a,b)==CASES[k],"exact genuine old gap "+k)
    need(set(frames)==set(CASES),"complete actual chart names")
    # Exact observed calibration from actual ordinary scalar-baked native
    # lobe. No mapped result enters this calculation. Unequal authored RGB
    # gives independent per-channel literal masks for ALL swatches.
    p=r["roughness-alpha"]
    need(p[0]==BLACK and all(shown(x)for x in p[1:]) and all(0<p[1][j]<p[2][j]<p[3][j]<255 for j in range(3)),"actual strict roughness lobe calibration")
    a,b,c=p[1:];ca=[only(a,i)for i in range(3)];cb=[only(b,i)for i in range(3)];cc=[only(c,i)for i in range(3)]
    expected={
        "white-neutral":solid(c),
        "roughness-alpha":p,
        "roughness-decoy":p,
        "color-rgb":[*cc,c],
        "color-decoy":[*cc,c],
        "both-primary":[BLACK,ca[1],cb[2],c],
        "independent-complementary":[BLACK,ca[0],b,cc[2]],
        "retained-source-uv0":[cb[0],cc[1],BLACK,a],
        "independent-transforms":[ca[1],BLACK,c,cb[2]],
        "mirror":[ca[0],BLACK,cc[2],b],
        "quarter":[ca[0],cc[1],BLACK,b],
        "decoy-channels-view":[BLACK,ca[1],cb[2],c],
        "srgb-endpoints":[BLACK,ca[1],cb[2],c],
        "group-physical":[BLACK,c,cb[2],cb[2]],
        "occluder":[MAGENTA,ca[1],MAGENTA,c],
        "shared-source-cap":solid(c),
    }
    for k,v in expected.items():
        need(r[k]==v and o[k]==([MAGENTA,c,MAGENTA,c]if k=="occluder"else solid(c)),"independent literal authored RGB/A chart "+k)
    # The exact actual scalar references independently decode source bytes
    # (Rust f64 IEC transfer vs explicit linear byte ratio). The pixel guard
    # tests channel identity and strict monotonic decode effect, not a tolerance.
    l=r["linear-mid"];s=r["srgb-mid"]
    for v,k in ((l,"linear-mid"),(s,"srgb-mid")):
        mr,mg=v[0][0],v[1][1]
        need(0<mr<c[0] and 0<mg<c[1] and o[k]==solid(c) and v==[bytes((mr,c[1],0,255)),bytes((c[0],mg,0,255)),bytes((0,mg,c[2],255)),c],"exact encoded RGB channel directions independent of alpha "+k)
    need(s[0][0]<l[0][0] and s[1][1]<l[1][1],"actual sRGB midpoint decodes below linear encoding")
    # Grazing normal .125 yields a nonblank roughness-floor discriminator.
    # The first three products (.0625 × 0,64,128 /255) all clamp to .04.
    floor=r["floor-order"];f0=floor[0];f1=floor[3]
    need(shown(f0) and shown(f1) and all(f0[j]>f1[j]for j in range(3)) and floor==[f0,f0,f0,f1] and o["floor-order"]==solid(f1),"actual multiply-before-floor")
    need(o["floor-neutral"]==r["floor-neutral"]==solid(f0),"actual already below floor neutral")
    base=o["zero-authored-tint"][0]
    need(shown(base) and o["zero-authored-tint"]==r["zero-authored-tint"]==solid(base),"ordinary nonblank base and GGX retained for zero sheen")
    need(r["black-tint-base"]==solid(base) and o["black-tint-base"]==o["base-plus-sheen"] and all(o["black-tint-base"][0][j]>base[j]for j in range(3)),"actual black RGB tint exposes exact base/GGX-only reference")
    mix=r["base-plus-sheen"]
    need(o["base-plus-sheen"]==solid(o["base-plus-sheen"][0]) and mix[3]==o["base-plus-sheen"][0] and all(all(x[j]>=base[j]for j in range(3))for x in mix) and mix[1][1]>base[1] and mix[2][2]>base[2],"separate additive mapped sheen over unchanged base and GGX")
    need(o["no-light"]==r["no-light"]==solid(BLACK),"healthy no-light control")
    return {"roughnessActual":[list(x)for x in p],"floorActual":[list(f0),list(f1)],"baseActual":list(base),"linearMidActual":[list(x)for x in l],"srgbMidActual":[list(x)for x in s],"ordinaryActual":{k:[list(x)for x in v]for k,v in o.items()},"bakedActual":{k:[list(x)for x in v]for k,v in r.items()},"wholeGaps":CASES,"ideal":ideal()}

def official(path):
    b=path.read_bytes()
    need(rec(b)=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"},"exact official r188 source tar")
    modules={
        "package/src/renderers/shaders/ShaderChunk/lights_physical_fragment.glsl.js":(4875,"31229a1837d68e03900cd93b3934e5da9b7332e8c5cfe8f8f6cb85449856ff9d"),
        "package/src/nodes/accessors/MaterialNode.js":(22865,"a10027abe67bf163a2a7e12552dc7c7d859f5f90b2ea0bdd81e946bedbb3bd8e"),
        "package/src/materials/MeshPhysicalMaterial.js":(18323,"bcc28371f30daac8529f37c2e7208cde6ce8014782f55e11da69d89cbc98c885"),
        "package/src/renderers/webgl/WebGLMaterials.js":(14600,"149021273d1557a9dd672add990647609ec3fab5d302e752629f3f309a06daae"),
        "package/src/renderers/shaders/ShaderChunk/lights_physical_pars_fragment.glsl.js":(25248,"758d3750f7012c02162d953d6e74bcef1a1e60c50ddfa4286840a960e4741148"),
    }
    pins={}
    with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz")as t:
        p=strict(t.extractfile("package/package.json").read());need(p["version"]=="0.188.0"and p["name"]=="three","exact official package")
        for n,(size,sha)in modules.items():
            m=t.getmember(n);need(m.isfile(),"regular official source");raw=t.extractfile(m).read()
            need(rec(raw)=={"bytes":size,"sha256":sha},"literal official source "+n)
            if n.endswith("lights_physical_fragment.glsl.js"):
                js=raw.decode()
                need(re.search(r"sheenColor\s*\*=\s*texture2D\(\s*sheenColorMap\s*,\s*vSheenColorMapUv\s*\)\.rgb",js) and re.search(r"sheenRoughness\s*\*=\s*texture2D\(\s*sheenRoughnessMap\s*,\s*vSheenRoughnessMapUv\s*\)\.a",js),"official independent RGB/alpha factors")
            elif n.endswith("MaterialNode.js"):
                need(all(clause in raw.decode()for clause in ("sheenNode.mul( this.getTexture( 'sheenColor' ).rgb )","sheenRoughnessNode.mul( this.getTexture( scope ).a )")),"official node independent factors")
            elif n.endswith("MeshPhysicalMaterial.js"):
                need(all(clause in raw.decode()for clause in ("this.sheenColorMap = null;","this.sheenRoughnessMap = null;","sheenColorMap` represents color data","sheenRoughnessMap` represents non-color data")),"official authoring color spaces")
            elif n.endswith("WebGLMaterials.js"):
                need(all(clause in raw.decode()for clause in ("refreshTransformUniform( material.sheenColorMap, uniforms.sheenColorMapTransform );","refreshTransformUniform( material.sheenRoughnessMap, uniforms.sheenRoughnessMapTransform );")),"official independent transforms")
            else:
                need("float D = D_Charlie( sheenRoughness, dotNH );" in raw.decode() and "float V = V_Neubelt( dotNV, dotNL );" in raw.decode(),"distinct r188 BRDF, not asserted parity")
            pins[n]=rec(raw)
    return {"tar":rec(b),"modules":pins,"scope":"r188 factor/channel/transform source only; Tria existing cloth lobe, not full r188 Charlie BRDF/IBL parity"}

def compiler(a,desired):
    expected=0 if desired else 101
    need(a.compile_exit.read_bytes()==f"{expected}\n".encode(),"actual API compiler status")
    raw=a.compile_log.read_bytes();finished=[];errs=[]
    for line in raw.decode().splitlines():
        if not line.startswith("{"):continue
        d=strict(line)
        if d.get("reason")=="build-finished":finished.append(d["success"])
        if d.get("reason")=="compiler-message"and d["message"]["level"]=="error":
            m=d["message"];code=m.get("code");spans=[x for x in m["spans"]if x["is_primary"]]
            errs.append((code["code"]if code else None,m["message"],spans))
    need(finished==[desired],"actual Cargo build-finished")
    if desired:need(not errs,"corrected API compile genuinely succeeds")
    else:
        need(sorted(x[0]for x in errs)==["E0432","E0599"],"only intended API absence diagnostic codes")
        for code,msg,spans in errs:
            need(spans and all(s["file_name"].endswith("tests/r94_gpu_sheen_maps_api.rs")and s["line_start"]==(4 if code=="E0432"else 14)for s in spans),"genuine API absence exact target spans")
            need(all(x in msg for x in (("GpuDrawSheenMaps","GpuSheenMap","GpuSheenMapsError")if code=="E0432"else("render_with_sheen_maps",))),"literal missing API symbols")
    return {"exit":expected,"log":rec(raw),"errors":[{"code":c,"message":m,"primary":s}for c,m,s in errs]}


def deny_bytes(name):
    return {"target-budget":2049*2048*4,"array-target":BYTES*2,"mip-target":BYTES+32*32*4}.get(name,BYTES)
def raw_size(mode,case,role):
    if case=="life" and role.startswith("resize-"):return 65*33*4
    if role.startswith("deny-"):return deny_bytes(case)
    return BYTES
def verify(a):
    desired=a.phase=="corrected";root=a.raw.resolve();need(root.is_dir(),"actual raw directory")
    allraw={};marks=[];summary={};limits={}
    def take(mode,case,role):
        k=f"{mode}/{case}-{role}.rgba";p=root/k
        need(k not in allraw and p.is_file() and not p.is_symlink() and p.resolve()==p,"unique regular raw role "+k)
        b=p.read_bytes();need(len(b)==raw_size(mode,case,role),"whole raw "+k);allraw[k]=rec(b);return b
    log=a.runtime_log.read_bytes();text=log.decode();lines=text.splitlines()
    need(a.runtime_exit.read_bytes()==b"0\n","actual native runtime zero")
    name="r94_gpu_sheen_maps_"+("desired"if desired else"legacy")
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",text)==["1"]and re.findall(r"(?m)^test (.+) \.\.\. ok$",text)==[name]and text.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"exact actual named test")
    def adapter(mode,samples):
        marks.append(f"R94_ADAPTER mode={mode} samples={samples} info={ADAPTER}")
        got=[l for l in lines if l.startswith("R94_LIMITS mode="+mode+" ")]
        need(len(got)==1,"actual device limits witness "+mode)
        pattern=r"R94_LIMITS mode="+mode+r" groups=(\d+) bindings=(\d+) textures=(\d+) samplers=(\d+) uniforms=(\d+) storage=(\d+) uniform_bytes=(\d+) buffer_bytes=(\d+) max_dimension=(\d+)"
        m=re.fullmatch(pattern,got[0]);need(m is not None,"exact actual limits fields")
        nums=list(map(int,m.groups()));need(all(x>0 for x in nums),"actual positive limits")
        if mode!="tier1":need(all(x>=y for x,y in zip(nums,(4,15,10,9,4,4,64,64,2049),strict=True)),"actual Full two-slot capacity and legal budget-denial extent")
        need((nums[-1]+1)*4<=16*1024*1024,"actual oversized map test remains within logical byte cap")
        limits[mode]=dict(zip(("groups","bindings","textures","samplers","uniforms","storage","uniformBytes","bufferBytes","maxDimension"),nums,strict=True))
        marks.append(got[0])
    def calibrate(mode):
        a0=take(mode,"calibration","flat");b0=take(mode,"calibration","repeat")
        rects=[(x,0,y,64)for x,y in ((0,12),(12,24),(24,36),(36,48),(48,64))]
        need(a0==b0==image(rects,[gray(v)for v in (0,137,187,225,255)]),"exact actual same-run software sRGB calibration, ideal188 not tolerance")
        marks.append(f"R94_CALIBRATION mode={mode} codes=0,137,187,225,255 ideal_mid=188 exact=true")
    def empty(mode,expect=None):
        a0=take(mode,"empty","ordinary");b0=take(mode,"empty","ordinary-repeat")
        v=whole(a0,CELLS)
        need(a0==b0 and (a0==expect if expect is not None else len(set(v))==1 and shown(v[0])),"whole nonblank ordinary empty control")
        if desired:need(take(mode,"empty","mapped-empty")==take(mode,"empty","mapped-empty-repeat")==a0,"actual empty delegates")
        marks.append(f"R94_EMPTY mode={mode} ordinary_exact=true actual_empty={str(desired).lower()}")
    def deny(mode,k,error,ordinal,slot):
        if k=="consumed-backend":marks.append(f"R94_BACKEND mode={mode} real_callback=true consumed_once=true")
        n=deny_bytes(k);sentinel=(MAGENTA if k=="msaa-target"else SENTINEL)*(n//4)
        need(take(mode,k,"deny-before")==take(mode,k,"deny-after")==sentinel,"complete actual unchanged sentinel "+mode+"/"+k)
        marks.append(f"R94_DENIAL mode={mode} name={k} expected={error} ordinal={ordinal} slot={slot} observed={error if desired else'not-called'} bytes={n} unchanged=true")
    def life(mode,frames,cur):
        o=take(mode,"life","ordinary");ba=take(mode,"life","a-baked");bb=take(mode,"life","b-baked")
        p=list(map(bytes,cur["roughnessActual"]))
        need(o==frames["both-primary"][0]and ba==image(CELLS,solid(p[1]))and bb==image(CELLS,solid(only(p[3],2)))and gap(o,ba)==gap(o,bb)==gap(ba,bb)==1024,"independent complete ABA chart")
        if desired:
            need(take(mode,"life","a-mapped")==take(mode,"life","a-returned")==ba and take(mode,"life","b-mapped")==bb,"actual A/B/A source independence")
        need(take(mode,"life","ordinary-interlude")==take(mode,"life","ordinary-after-clear")==o,"ordinary interlude and clear literal")
        if desired:
            need(take(mode,"life","a-after-interlude")==take(mode,"life","a-after-clear")==ba,"actual cache restore selected route")
        ro=take(mode,"life","resize-ordinary");rb=take(mode,"life","resize-baked")
        def odd_pixel(b,x,y):return b[4*(65*y+x):4*(65*y+x+1)]
        need(ro!=rb and odd_pixel(ro,24,12)==p[3] and odd_pixel(rb,24,12)==p[1] and all(odd_pixel(x,0,0)==BLACK and odd_pixel(x,64,32)==BLACK for x in(ro,rb)),"actual odd full raw and independently chosen interior/background points")
        if desired:need(take(mode,"life","resize-mapped")==rb,"actual complete odd target resize")
        marks.append(f"R94_LIFECYCLE mode={mode} desired={str(desired).lower()} sources=aba clear=true resize=65x33 exact=true uploads={'2,2,0,0,2' if desired else 'not-called'}")
    for mode,samples in (("full1",1),("full4",4)):
        adapter(mode,samples);calibrate(mode);frames={}
        for k,n in CASES.items():
            a0=take(mode,k,"ordinary");b0=take(mode,k,"baked");need(take(mode,k,"ordinary-repeat")==a0,"actual ordinary repeat")
            frames[k]=(a0,b0);need(gap(a0,b0)==n,"old gap exact per chart")
            if desired:
                need(take(mode,k,"mapped")==take(mode,k,"mapped-repeat")==b0,"full actual mapped scalar-baked equality "+mode+"/"+k)
                if k=="group-physical":
                    need(take(mode,k,"mapped-reversed")==b0,"actual reversed independent original ordinal")
                    marks.append(f"R94_GROUP mode={mode} ordinary_draws=1 mapped_draws=4 visible=4 triangles=8 unique_source_uploads=2 repeated_uploads=0 reversed_exact=true")
            if k=="shared-source-cap":
                marks.append(f"R94_SHARED_CAP mode={mode} unique_sources=1 logical_bytes=16777216 same_arc_two_slots=true upload_observed={'1' if desired else 'not-called'} repeated_uploads={'0' if desired else 'not-called'}")
            marks.append(f"R94_CHART mode={mode} name={k} gap={n} intended={str(n>0).lower()} actual_mapped={str(desired).lower()}")
        summary[mode]=derive(frames)
        life(mode,frames,summary[mode])
        empty(mode,frames["zero-authored-tint"][0])
        deny(mode,"msaa-target","InvalidTarget","none","none")
        for k,e,o,s in DENIALS:deny(mode,k,e,o,s)
        x,y=frames["both-primary"];need(take(mode,"recovery","ordinary")==x and take(mode,"recovery","baked")==y,"actual immediate post-fault old recovery")
        if desired:need(take(mode,"recovery","mapped")==y,"actual immediate post-fault mapped recovery without clear")
        marks.append(f"R94_RECOVERY mode={mode} actual_mapped={str(desired).lower()} ordinary_baked_gap=768 no_clear=true")
    adapter("tier1",1);empty("tier1");deny("tier1","tier1","UnsupportedTier","none","none")
    marks.append(f"R94_TERMINAL desired={str(desired).lower()} charts=48 intended=38 healthy=10 denials=91")
    need([x for x in lines if x.startswith("R94_")]==marks and len(marks)==(161 if desired else 159),"all exact actual chronology")
    count=472 if desired else 354
    need(set(allraw)=={p.relative_to(root).as_posix()for p in root.rglob("*")if p.is_file()}and len(allraw)==count,"full exact raw universe")
    need(sum(x["bytes"]for x in allraw.values())==(74844440 if desired else 72926736),"complete exact variable-size raw byte total")
    comp=compiler(a,desired);src=official(a.official_tar);prior=None
    if desired:
        need(a.prior is not None,"required actual older receipt");p=a.prior.read_bytes();old=strict(p);raw=old["raw"]
        need(old["schema"]=="tria-r94-native-gpu-sheen-maps-actual-v1"and old["phase"]=="old"and old["adapter"]==ADAPTER and old["official"]==src and old["compile"]["exit"]==101 and old["runtime"]["exit"]==0 and old["actualTypedDenials"]==0 and old["oldNoCallPairs"]==91 and old["summary"]==summary and old["deviceLimits"]==limits and len(raw)==354 and all(allraw.get(k)==v for k,v in raw.items())and len(set(allraw)-set(raw))==118,"exact historical actual all old raw and newly observed118")
        prior={"receipt":rec(p),"literalOldRaw":354,"newActualRaw":118}
    else:need(a.prior is None,"old never imports a target result")
    return {"schema":"tria-r94-native-gpu-sheen-maps-actual-v1","phase":a.phase,"adapter":ADAPTER,"deviceLimits":limits,
        "official":src,"compile":comp,"runtime":{"exit":0,"log":rec(log)},"raw":allraw,"completeRawMembers":len(allraw),
        "completeRawBytes":sum(x["bytes"]for x in allraw.values()),"oldGapCharts":38,"healthyCharts":10,"actualTypedDenials":91 if desired else 0,
        "oldNoCallPairs":0 if desired else 91,"orderedMarkers":marks,"summary":summary,"prior":prior,
        "scope":"Native software Vulkan, complete color readbacks including all represented single-sample mip/layer subresources and resolve-only MSAA target rejection; existing Tria cloth lobe, not physical GPU speed or full r188 BRDF/IBL parity."}

def self_test():
    # Artificial known answers are never stored or admitted as native evidence.
    need(len(CASES)==24 and sum(v>0 for v in CASES.values())==19 and len(DENIALS)==44,"exact inventory")
    need((2+24*3+7+2+2+44*2+2)*2+4==354 and (2+24*5+1+13+4+2+44*2+3)*2+6==472,"exact roles")
    need((2+1+24+1+1+1+1+44+1+1)*2+5==159 and 159+2==161,"exact ordered marker count")
    a,b,c=map(bytes,((86,70,49,255),(132,109,78,255),(154,128,92,255)))
    p=[BLACK,a,b,c];ca=[only(a,i)for i in range(3)];cb=[only(b,i)for i in range(3)];cc=[only(c,i)for i in range(3)]
    f0,f1=map(bytes,((212,177,129,255),(183,152,111,255)))
    base=bytes((80,60,40,255));mixed=bytes((165,142,108,255))
    expected={
        "white-neutral":solid(c),"roughness-alpha":p,"roughness-decoy":p,"color-rgb":[*cc,c],"color-decoy":[*cc,c],
        "both-primary":[BLACK,ca[1],cb[2],c],"independent-complementary":[BLACK,ca[0],b,cc[2]],
        "retained-source-uv0":[cb[0],cc[1],BLACK,a],"independent-transforms":[ca[1],BLACK,c,cb[2]],
        "mirror":[ca[0],BLACK,cc[2],b],"quarter":[ca[0],cc[1],BLACK,b],"decoy-channels-view":[BLACK,ca[1],cb[2],c],
        "srgb-endpoints":[BLACK,ca[1],cb[2],c],
        "linear-mid":[bytes((113,c[1],0,255)),bytes((c[0],93,0,255)),bytes((0,93,c[2],255)),c],
        "srgb-mid":[bytes((76,c[1],0,255)),bytes((c[0],63,0,255)),bytes((0,63,c[2],255)),c],
        "floor-order":[f0,f0,f0,f1],"floor-neutral":solid(f0),"zero-authored-tint":solid(base),
        "black-tint-base":solid(base),"base-plus-sheen":[base,bytes((80,90,40,255)),bytes((80,60,86,255)),mixed],
        "no-light":solid(BLACK),"group-physical":[BLACK,c,cb[2],cb[2]],"occluder":[MAGENTA,ca[1],MAGENTA,c],"shared-source-cap":solid(c)
    }
    originals={"floor-order":solid(f1),"floor-neutral":solid(f0),"zero-authored-tint":solid(base),"black-tint-base":solid(mixed),"base-plus-sheen":solid(mixed),"no-light":solid(BLACK),"occluder":[MAGENTA,c,MAGENTA,c]}
    frames={k:(image(GROUP if k=="group-physical"else CELLS,originals.get(k,solid(c))),image(GROUP if k=="group-physical"else CELLS,v))for k,v in expected.items()}
    need(derive(frames)["roughnessActual"]==[list(x)for x in p],"pure all24 independent chart roles")
    failures=0
    for name,bad in (("color-decoy",[cc[1],cc[0],cc[2],c]),("quarter",[cc[0],ca[1],BLACK,b]),("floor-order",[f1,f0,f0,f0]),("black-tint-base",solid(BLACK))):
        corrupt=dict(frames);corrupt[name]=(frames[name][0],image(CELLS,bad))
        try:derive(corrupt)
        except AssertionError:failures+=1
    for invalid in (b'{"a":1,"a":2}',b'{"bad":NaN}'):
        try:strict(invalid)
        except (AssertionError,ValueError):failures+=1
    x=frames["white-neutral"][0]
    for invalid in (x[:-1],bytes((1,))+x[1:]):
        try:whole(invalid,CELLS)
        except AssertionError:failures+=1
    need(failures==8,"strict pure probe denials")
    need(deny_bytes("target-budget")==16785408 and deny_bytes("array-target")==32768 and deny_bytes("mip-target")==20480,"complete variable target raw sizes")
    print("R94_SHEEN_PURE_PASS charts=24 denials=45+Tier1 raw_old=354 raw_desired=472 markers=159/161 negative=8 actual_runtime=false")

def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--phase",choices=("old","corrected"))
    for k in ("raw","compile-log","compile-exit","runtime-log","runtime-exit","official-tar","prior"):p.add_argument("--"+k,type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    need(a.phase is not None and all(getattr(a,k) is not None for k in ("raw","compile_log","compile_exit","runtime_log","runtime_exit","official_tar")),"actual evidence args required")
    print(json.dumps(verify(a),sort_keys=True,indent=2))
if __name__=="__main__":main()
