#!/usr/bin/env python3
"""Independent complete R90 specular two-slot actual geometry and evidence gate.
Pure self-test never produces or substitutes actual images."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile

SIZE=64
BYTES=SIZE*SIZE*4
BLACK=bytes((0,0,0,255))
GREEN=bytes((0,255,0,255))
SENTINEL=bytes((17,83,149,211))*4096
CELLS=((16,16,32,32),(32,16,48,32),(16,32,32,48),(32,32,48,48))
GROUP=tuple((8+14*i,16,20+14*i,48)for i in range(4))
CASES=dict(zip(
    ("white-neutral","intensity-alpha","color-rgb","both-primary","independent-complementary","retained-source-uv0",
     "independent-transforms","decoy-channels-view","srgb-endpoints","linear-mid","srgb-mid","clamp-order","f90-only",
     "full-metal","zero-strength","no-light","group-physical","occluder","shared-source-cap"),
    (0,768,768,768,1024,1024,768,768,768,768,768,768,768,0,0,0,1152,256,0),strict=True))
DENIALS=(
    ("ordinal","InvalidDraw","18446744073709551615","none"),("duplicate","DuplicateDraw","0","none"),
    ("missing-both","MissingMaps","0","none"),("hidden","InvalidDraw","0","none"),("empty-draw","InvalidDraw","0","none"),
    ("missing-intensity-chart","MissingSecondaryUv","0","intensity"),("missing-color-chart","MissingSecondaryUv","0","color"),
    ("srgb-intensity","UnsupportedSource","0","intensity"),("filtered-intensity","UnsupportedSource","0","intensity"),("filtered-color","UnsupportedSource","0","color"),
    ("stored-mips","UnsupportedSource","0","color"),("compressed","UnsupportedSource","0","intensity"),
    ("nan-intensity-transform","InvalidTransform","0","intensity"),("huge-color-transform","InvalidTransform","0","color"),
    ("ordinary-dummy-transform","UnsupportedSurface","0","none"),("authored-custom","UnsupportedProfile","none","none"),
    ("blend","UnsupportedSurface","0","none"),("mask","UnsupportedSurface","0","none"),("selected","UnsupportedSurface","0","none"),
    ("caster","UnsupportedSurface","0","none"),("posed","UnsupportedSurface","0","none"),("competing-lobe","UnsupportedSurface","0","none"),
    ("legacy-ior","UnsupportedSurface","0","none"),("ibl","UnsupportedProfile","none","none"),("bloom","UnsupportedProfile","none","none"),
    ("request-budget","ResourceBudget","none","none"),("unique-budget","ResourceBudget","none","none"),
    ("wrong-format","InvalidTarget","none","none"),("missing-render-usage","InvalidTarget","none","none"),("invalid-frame","Frame","none","none"),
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
def derive(frames,wrong):
    # Exact actual scalar calibration and independent authored channel geometry;
    # no mapping call or protected reference pixels enter these calculations.
    o={};r={}
    for k,(a,b) in frames.items():
        rect=GROUP if k=="group-physical"else CELLS
        o[k]=whole(a,rect);r[k]=whole(b,rect)
        need(gap(a,b)==CASES[k],"exact observed old chart gap "+k)
    p=r["intensity-alpha"]
    need(all(x==gray(x[0])for x in p)and p[0]==BLACK and 0<p[1][0]<p[2][0]<p[3][0]<255,"independent intensity calibration strict")
    a,b,c=(x[0]for x in p[1:]);white=gray(c)
    channels=lambda v:[channel(v,k)for k in range(3)]
    ca,cb,cc=map(channels,(a,b,c))
    expected={
        "white-neutral":[white]*4,
        "intensity-alpha":[BLACK,gray(a),gray(b),white],
        "color-rgb":[*cc,white],
        "both-primary":[BLACK,ca[1],cb[2],white],
        "independent-complementary":[BLACK,ca[0],gray(b),cc[2]],
        "retained-source-uv0":[cb[0],cc[1],BLACK,gray(a)],
        "independent-transforms":[ca[1],BLACK,white,cb[2]],
        "decoy-channels-view":[BLACK,ca[1],cb[2],white],
        "srgb-endpoints":[BLACK,ca[1],cb[2],white],
        "group-physical":[BLACK,white,cb[2],cb[2]],
        "occluder":[GREEN,ca[1],GREEN,white],
        "shared-source-cap":[white]*4,
    }
    for k,w in expected.items():
        need(r[k]==w and o[k]==([GREEN,white,GREEN,white]if k=="occluder"else[white]*4),"independently reauthored alpha/RGB slot chart "+k)
    # Midpoint linear/sRGB exact baked source independently constructed in Rust
    # from explicit byte decoding and f64 transfer formula, then full actual
    # reference byte equality. Independently verify color encoding effect.
    lm=r["linear-mid"][0][0];sm=r["srgb-mid"][0][0]
    need(0<sm<lm<c,"strict decoded sRGB midpoint lower than linear")
    for k,x in (("linear-mid",lm),("srgb-mid",sm)):
        need(o[k]==[white]*4 and r[k]==[bytes((x,c,0,255)),bytes((c,x,0,255)),bytes((0,x,c,255)),white],"independent color decode and alpha ignored "+k)
    # F0=0 control with represented symmetric grazing light: color cannot
    # affect the Fresnel-only response, but the intensity alpha must.
    f=r["f90-only"];g=o["f90-only"]
    need(f[0]==BLACK and all(x==gray(x[0])for x in f) and 0<f[1][0]<f[2][0]<f[3][0]<255 and g==[f[3]]*4,"actual F90-only strength witness")
    k=r["clamp-order"];v=o["clamp-order"];w=whole(wrong,CELLS)
    need(v==[v[0]]*4 and 0<v[0][2]<v[0][0]==v[0][1]<255 and k[0]==BLACK and k[3]==v[0],"pre-existing authored clamp and zero strength")
    need(k[1][1]>k[1][0]>w[1][0]>0 and k[1][1:]==w[1][1:] and k[2][0]==v[0][0] and k[2][2]==v[0][2] and 0<k[2][1]<v[0][1],"independent wrong-order red only and clamped green discriminant")
    need(k[:1]==w[:1] and k[2:]==w[2:] and gap(frames["clamp-order"][1],wrong)==256,"actual wrong-order scalar chart differs exactly one cell")
    for k in ("zero-strength","no-light"):
        need(o[k]==r[k]==[BLACK]*4,"healthy zero output "+k)
    m=o["full-metal"][0]
    need(m[0]>m[1]>m[2]>0 and o["full-metal"]==r["full-metal"]==[m]*4,"actual metal ignores dielectric maps")
    return {"intensityCodes":[0,a,b,c],"linearMid":lm,"srgbMid":sm,"f90Codes":[x[0]for x in f],"clampBaked":[list(x)for x in r["clamp-order"]],"clampWrong":[list(x)for x in w],"wholeGaps":CASES}

def official(path):
    b=path.read_bytes()
    need(rec(b)=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"},"exact official r188 source tar")
    modules={
        "package/src/renderers/shaders/ShaderChunk/lights_physical_fragment.glsl.js":(4875,"31229a1837d68e03900cd93b3934e5da9b7332e8c5cfe8f8f6cb85449856ff9d",
            ("specularColorFactor *= texture2D( specularColorMap, vSpecularColorMapUv ).rgb;","specularIntensityFactor *= texture2D( specularIntensityMap, vSpecularIntensityMapUv ).a;","material.specularF90 = mix( specularIntensityFactor, 1.0, metalnessFactor );","material.specularColor = min( pow2( ( material.ior - 1.0 ) / ( material.ior + 1.0 ) ) * specularColorFactor, vec3( 1.0 ) ) * specularIntensityFactor;")),
        "package/src/nodes/accessors/MaterialNode.js":(22865,"a10027abe67bf163a2a7e12552dc7c7d859f5f90b2ea0bdd81e946bedbb3bd8e",("node = specularIntensityNode.mul( this.getTexture( scope ).a );","node = specularColorNode.mul( this.getTexture( scope ).rgb );")),
        "package/src/materials/MeshPhysicalMaterial.js":(18323,"bcc28371f30daac8529f37c2e7208cde6ce8014782f55e11da69d89cbc98c885",("this.specularIntensityMap = null;","this.specularColorMap = null;")),
        "package/src/renderers/webgl/WebGLMaterials.js":(14600,"149021273d1557a9dd672add990647609ec3fab5d302e752629f3f309a06daae",("refreshTransformUniform( material.specularColorMap, uniforms.specularColorMapTransform );","refreshTransformUniform( material.specularIntensityMap, uniforms.specularIntensityMapTransform );")),
    }
    pins={}
    with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz")as t:
        p=strict(t.extractfile("package/package.json").read());need(p["version"]=="0.188.0"and p["name"]=="three","exact official package")
        for n,(size,sha,clauses)in modules.items():
            m=t.getmember(n);need(m.isfile(),"regular official source");raw=t.extractfile(m).read()
            need(rec(raw)=={"bytes":size,"sha256":sha}and all(x in raw.decode()for x in clauses),"literal official source semantics "+n)
            pins[n]=rec(raw)
    return {"tar":rec(b),"modules":pins,"scope":"source channel/factor equivalence only, no complete Three BRDF/render parity"}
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
            need(spans and all(s["file_name"].endswith("tests/r90_gpu_specular_maps_api.rs")and s["line_start"]==(4 if code=="E0432"else 10)for s in spans),"genuine API absence exact target spans")
            need(all(x in msg for x in (("GpuDrawSpecularMaps","GpuSpecularMap","GpuSpecularMapsError")if code=="E0432"else("render_with_specular_maps",))),"literal missing API symbols")
    return {"exit":expected,"log":rec(raw),"errors":[{"code":c,"message":m,"primary":s}for c,m,s in errs]}

def verify(a):
    desired=a.phase=="corrected";root=a.raw.resolve();need(root.is_dir(),"actual raw directory")
    allraw={};marks=[];summary={};limits={}
    def take(mode,case,role):
        k=f"{mode}/{case}-{role}.rgba";p=root/k
        need(k not in allraw and p.is_file() and not p.is_symlink() and p.resolve()==p,"unique regular raw role "+k)
        b=p.read_bytes();need(len(b)==BYTES,"whole raw "+k);allraw[k]=rec(b);return b
    log=a.runtime_log.read_bytes();text=log.decode();lines=text.splitlines()
    need(a.runtime_exit.read_bytes()==b"0\n","actual native runtime zero")
    name="r90_gpu_specular_maps_"+("desired"if desired else"legacy")
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",text)==["1"]and re.findall(r"(?m)^test (.+) \.\.\. ok$",text)==[name]and text.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"exact actual named test")
    def adapter(mode,samples):
        marks.append(f"R90_ADAPTER mode={mode} samples={samples} info={ADAPTER}")
        got=[l for l in lines if l.startswith("R90_LIMITS mode="+mode+" ")]
        need(len(got)==1,"actual device limits witness "+mode)
        pattern=r"R90_LIMITS mode="+mode+r" groups=(\d+) bindings=(\d+) textures=(\d+) samplers=(\d+) uniforms=(\d+) storage=(\d+) uniform_bytes=(\d+) buffer_bytes=(\d+)"
        m=re.fullmatch(pattern,got[0]);need(m is not None,"exact actual limits fields")
        nums=list(map(int,m.groups()));need(all(x>0 for x in nums),"actual positive limits")
        if mode!="tier1":need(all(x>=y for x,y in zip(nums,(4,15,10,9,4,4,64,64),strict=True)),"actual Full two-slot device capacity")
        limits[mode]=dict(zip(("groups","bindings","textures","samplers","uniforms","storage","uniformBytes","bufferBytes"),nums,strict=True))
        marks.append(got[0])
    def empty(mode,expect=None):
        a0=take(mode,"empty","ordinary");b0=take(mode,"empty","ordinary-repeat")
        v=whole(a0,CELLS)
        need(a0==b0 and (a0==expect if expect is not None else len(set(v))==1 and v[0]==gray(v[0][0]) and v[0][0]>0),"whole ordinary empty control")
        if desired:need(take(mode,"empty","mapped-empty")==take(mode,"empty","mapped-empty-repeat")==a0,"actual empty delegates")
        marks.append(f"R90_EMPTY mode={mode} ordinary_exact=true actual_empty={str(desired).lower()}")
    def deny(mode,k,error,ordinal,slot):
        if k=="consumed-backend":marks.append(f"R90_BACKEND mode={mode} real_callback=true consumed_once=true")
        need(take(mode,k,"deny-before")==take(mode,k,"deny-after")==SENTINEL,"complete actual unchanged sentinel "+mode+"/"+k)
        marks.append(f"R90_DENIAL mode={mode} name={k} expected={error} ordinal={ordinal} slot={slot} observed={error if desired else'not-called'} unchanged=true")
    for mode,samples in (("full1",1),("full4",4)):
        adapter(mode,samples);frames={};wrong=None
        for k,n in CASES.items():
            a0=take(mode,k,"ordinary");b0=take(mode,k,"baked");need(take(mode,k,"ordinary-repeat")==a0,"actual ordinary repeat")
            frames[k]=(a0,b0);need(gap(a0,b0)==n,"old gap exact per chart")
            if k=="clamp-order":
                wrong=take(mode,k,"wrong-order-baked");need(gap(wrong,b0)==256,"independent wrong clamp ordering")
                marks.append(f"R90_CLAMP mode={mode} independent_wrong_order_gap=256")
            if desired:
                need(take(mode,k,"mapped")==take(mode,k,"mapped-repeat")==b0,"full actual mapped scalar-baked equality "+mode+"/"+k)
                if k=="group-physical":
                    need(take(mode,k,"mapped-reversed")==b0,"actual reversed independent original ordinal")
                    marks.append(f"R90_GROUP mode={mode} ordinary_draws=1 mapped_draws=4 visible=4 triangles=8 unique_source_uploads=2 repeated_uploads=0 reversed_exact=true")
            if k=="shared-source-cap":
                marks.append(f"R90_SHARED_CAP mode={mode} unique_sources=1 logical_bytes=16777216 same_arc_two_slots=true upload_observed={'1' if desired else 'not-called'} repeated_uploads={'0' if desired else 'not-called'}")
            marks.append(f"R90_CHART mode={mode} name={k} gap={n} intended={str(n>0).lower()} actual_mapped={str(desired).lower()}")
        summary[mode]=derive(frames,wrong)
        empty(mode,frames["white-neutral"][0])
        for k,e,o,s in DENIALS:deny(mode,k,e,o,s)
        if desired:
            need(take(mode,"recovery","mapped")==frames["both-primary"][1],"actual post-clear recovery")
            marks.append(f"R90_RECOVERY mode={mode} actual_mapped=true baked_exact=true")
    adapter("tier1",1);empty("tier1");deny("tier1","tier1","UnsupportedTier","none","none")
    marks.append(f"R90_TERMINAL desired={str(desired).lower()} charts=38 intended=28 healthy=10 denials=71")
    need([x for x in lines if x.startswith("R90_")]==marks,"all exact actual chronology")
    need(set(allraw)=={p.relative_to(root).as_posix()for p in root.rglob("*")if p.is_file()}and len(allraw)==(350 if desired else 264),"full exact raw universe")
    comp=compiler(a,desired);src=official(a.official_tar);prior=None
    if desired:
        need(a.prior is not None,"required actual older receipt");p=a.prior.read_bytes();old=strict(p);raw=old["raw"]
        need(old["schema"]=="tria-r90-native-gpu-specular-maps-actual-v1"and old["phase"]=="old"and old["adapter"]==ADAPTER and old["official"]==src and old["compile"]["exit"]==101 and old["runtime"]["exit"]==0 and old["actualTypedDenials"]==0 and old["oldNoCallPairs"]==71 and old["summary"]==summary and len(raw)==264 and all(allraw.get(k)==v for k,v in raw.items())and len(set(allraw)-set(raw))==86,"exact historical actual all old raw and new86 observed")
        prior={"receipt":rec(p),"literalOldRaw":264,"newActualRaw":86}
    else:need(a.prior is None,"old never imports a target result")
    return {"schema":"tria-r90-native-gpu-specular-maps-actual-v1","phase":a.phase,"adapter":ADAPTER,"deviceLimits":limits,
        "official":src,"compile":comp,"runtime":{"exit":0,"log":rec(log)},"raw":allraw,"completeRawMembers":len(allraw),
        "completeRawBytes":len(allraw)*BYTES,"oldGapCharts":28,"healthyCharts":10,"actualTypedDenials":71 if desired else 0,
        "oldNoCallPairs":0 if desired else 71,"summary":summary,"prior":prior,
        "scope":"Actual native software Vulkan full-image independent scalar reference; not physical GPU speed or full Three BRDF parity."}

def self_test():
    # Pure analytic fixture invariant checks. No runtime/device/image claims.
    need(len(CASES)==19 and sum(v>0 for v in CASES.values())==14 and len(DENIALS)==35,"exact inventory")
    need((19*3+1+2+35*2)*2+4==264 and (19*5+1+1+4+35*2+1)*2+6==350,"exact separate raw roles")
    x=image(CELLS,[gray(9)]*4);y=image(CELLS,[BLACK,gray(3),gray(5),gray(9)])
    need(gap(x,y)==768 and whole(y,CELLS)==[BLACK,gray(3),gray(5),gray(9)],"pure independent geometry")
    # Full pure known-answer chart suite, generated independently from fixture
    # roles. These artificial colors are never saved or admitted as native raw.
    a,b,c=20,30,40;white=gray(c);ca=[channel(a,i)for i in range(3)];cb=[channel(b,i)for i in range(3)];cc=[channel(c,i)for i in range(3)]
    v=bytes((180,180,140,255));m=bytes((80,60,40,255));f=gray(16)
    expected={
        "white-neutral":[white]*4,"intensity-alpha":[BLACK,gray(a),gray(b),white],
        "color-rgb":[*cc,white],"both-primary":[BLACK,ca[1],cb[2],white],
        "independent-complementary":[BLACK,ca[0],gray(b),cc[2]],
        "retained-source-uv0":[cb[0],cc[1],BLACK,gray(a)],"independent-transforms":[ca[1],BLACK,white,cb[2]],
        "decoy-channels-view":[BLACK,ca[1],cb[2],white],"srgb-endpoints":[BLACK,ca[1],cb[2],white],
        "linear-mid":[bytes((25,c,0,255)),bytes((c,25,0,255)),bytes((0,25,c,255)),white],
        "srgb-mid":[bytes((15,c,0,255)),bytes((c,15,0,255)),bytes((0,15,c,255)),white],
        "clamp-order":[BLACK,bytes((128,160,128,255)),bytes((180,100,140,255)),v],
        "f90-only":[BLACK,gray(8),gray(12),f],"full-metal":[m]*4,"zero-strength":[BLACK]*4,"no-light":[BLACK]*4,
        "group-physical":[BLACK,white,cb[2],cb[2]],"occluder":[GREEN,ca[1],GREEN,white],"shared-source-cap":[white]*4,
    }
    originals={"clamp-order":[v]*4,"f90-only":[f]*4,"full-metal":[m]*4,"zero-strength":[BLACK]*4,"no-light":[BLACK]*4,"occluder":[GREEN,white,GREEN,white]}
    frames={k:(image(GROUP if k=="group-physical"else CELLS,originals.get(k,[white]*4)),image(GROUP if k=="group-physical"else CELLS,vv))for k,vv in expected.items()}
    wrong=image(CELLS,[BLACK,bytes((64,160,128,255)),bytes((180,100,140,255)),v])
    need(derive(frames,wrong)["intensityCodes"]==[0,a,b,c],"pure all19 independent chart roles")
    failures=0
    corrupt=dict(frames);corrupt["color-rgb"]=(frames["color-rgb"][0],image(CELLS,[cc[1],cc[0],cc[2],white]))
    try:derive(corrupt,wrong)
    except AssertionError:failures+=1
    try:derive(frames,frames["clamp-order"][1])
    except AssertionError:failures+=1
    for invalid in (b'{"a":1,"a":2}',b'{"bad":NaN}'):
        try:strict(invalid)
        except (AssertionError,ValueError):failures+=1
    for invalid in (x[:-1],bytes((1,))+x[1:]):
        try:whole(invalid,CELLS)
        except AssertionError:failures+=1
    need(failures==6,"strict pure probe denials")
    print("R90_SPECULAR_PURE_PASS charts=19 denials=35 negative=6 actual_runtime=false")

def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--phase",choices=("old","corrected"))
    for k in ("raw","compile-log","compile-exit","runtime-log","runtime-exit","official-tar","prior"):p.add_argument("--"+k,type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    need(a.phase is not None and all(getattr(a,k) is not None for k in ("raw","compile_log","compile_exit","runtime_log","runtime_exit","official_tar")),"actual evidence args required")
    print(json.dumps(verify(a),sort_keys=True,indent=2))
if __name__=="__main__":main()
