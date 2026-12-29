#!/usr/bin/env python3
"""Independent R95 native anisotropy actual proof, or pure analytic oracle self-test.
No pure-generated images are accepted as native evidence. Exact full actual raw
mapped color targets must match independently authored scalar-baked ordinary frames."""
import argparse,hashlib,io,json,math,re,struct,tarfile
from pathlib import Path

SIZE=64
BYTES=SIZE*SIZE*4
BLACK=bytes((0,0,0,255))
MAGENTA=bytes((255,0,255,255))
SENTINEL=bytes((17,83,149,211))
CELLS=((16,16,32,32),(32,16,48,32),(16,32,32,48),(32,32,48,48))
GROUP=tuple((8+14*i,16,20+14*i,48)for i in range(4))
CASES=dict((
    ("primary",1024),("unit-lattice",1024),("opposite-axis",1024),("alpha-decoy-view",1024),
    ("complement",1024),("retained-source-uv0",1024),("repeat",1024),("mirror",1024),
    ("quarter",1024),("negative-hand",1024),("independent-triangle-hand",1024),
    ("bounded-vary-basis",1024),("authored-turn",1024),("tangent-y",1024),
    ("positive-model",1024),("standard",1024),("blue-strength",1024),("blue-zero",1024),
    ("zero-authored",0),("negative-zero-authored",0),("no-light",0),("occluder",512),
))
DENIALS=(
    ("ordinal","InvalidDraw","18446744073709551615"),
    ("duplicate","DuplicateDraw","0"),
    ("hidden","InvalidDraw","0"),
    ("empty-draw","InvalidDraw","0"),
    ("source-srgb","UnsupportedSource","0"),
    ("source-filter","UnsupportedSource","0"),
    ("source-stored-mips","UnsupportedSource","0"),
    ("source-cpu-mips","UnsupportedSource","0"),
    ("source-compressed","UnsupportedSource","0"),
    ("source-size","Size","none"),
    ("zero-invalid-source","UnsupportedSource","0"),
    ("missing-chart","MissingSecondaryUv","0"),
    ("transform-nan","InvalidTransform","0"),
    ("transform-bound","InvalidTransform","0"),
    ("ordinary-dummy-transform","UnsupportedSurface","0"),
    ("primary-domain","UnsupportedSurface","0"),
    ("basis-missing","InvalidTangentBasis","0"),
    ("zero-tangent","InvalidTangentBasis","0"),
    ("zero-hand","InvalidTangentBasis","0"),
    ("nonunit-hand","InvalidTangentBasis","0"),
    ("mixed-hand","InvalidTangentBasis","0"),
    ("parallel-tangent","InvalidTangentBasis","0"),
    ("cancel-tangent","InvalidTangentBasis","0"),
    ("cancel-normal","InvalidTangentBasis","0"),
    ("tiny-normal","InvalidTangentBasis","0"),
    ("tiny-world-tangent","InvalidTangentBasis","0"),
    ("zero-strength-invalid-basis","InvalidTangentBasis","0"),
    ("negative-model","UnsupportedSurface","0"),
    ("near-cancel-model","UnsupportedSurface","0"),
    ("rotation-bound","UnsupportedSurface","0"),
    ("blend","UnsupportedSurface","0"),
    ("mask","UnsupportedSurface","0"),
    ("selected","UnsupportedSurface","0"),
    ("unlit-selected","UnsupportedSurface","0"),
    ("caster","UnsupportedSurface","0"),
    ("posed","UnsupportedSurface","0"),
    ("competing-lobe","UnsupportedSurface","0"),
    ("normal-map","UnsupportedSurface","0"),
    ("legacy-ior","UnsupportedSurface","0"),
    ("ambient","UnsupportedProfile","none"),
    ("ibl","UnsupportedProfile","none"),
    ("bloom","UnsupportedProfile","none"),
    ("jitter","UnsupportedProfile","none"),
    ("perspective-camera","UnsupportedProfile","none"),
    ("request-budget","ResourceBudget","none"),
    ("unique-budget","ResourceBudget","none"),
    ("target-budget","ResourceBudget","none"),
    ("wrong-format","InvalidTarget","none"),
    ("missing-render-usage","InvalidTarget","none"),
    ("array-target","InvalidTarget","none"),
    ("mip-target","InvalidTarget","none"),
    ("invalid-frame","Frame","none"),
    ("hidden-unbound-selected","UnsupportedSurface","0"),
    ("late-invalid-source","UnsupportedSource","3"),
    ("late-invalid-draw","InvalidDraw","18446744073709551615"),
    ("consumed-backend","Backend","none"),
)
ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
def need(v,m):
    if not v:raise AssertionError(m)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def pairs(rows):
        d={}
        for k,v in rows:
            need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def pixel(b,x,y):return b[4*(y*SIZE+x):4*(y*SIZE+x+1)]
def uniform(b,r):
    x,y,z,w=r;v={pixel(b,i,j)for j in range(y,w)for i in range(x,z)}
    need(len(v)==1,"whole uniform rectangle");return v.pop()
def image(rects,colors):
    return b"".join(next((c for (l,t,r,b),c in zip(rects,colors,strict=True)if l<=x<r and t<=y<b),BLACK)for y in range(SIZE)for x in range(SIZE))
def whole(b,rects):
    need(len(b)==BYTES,"whole exact raw length")
    colors=[uniform(b,r)for r in rects];need(b==image(rects,colors)and all(c[3]==255 for c in colors),"literal rectangle geometry + opaque background");return colors
def gap(a,b):
    need(len(a)==len(b)==BYTES,"complete raw bytes")
    return sum(a[i:i+4]!=b[i:i+4]for i in range(0,BYTES,4))
def solid(x):return [x]*4
def shown(x):return x[3]==255 and x[0]>x[1]>x[2]>0
def strict_gt(a,b):return all(a[i]>b[i]for i in range(3))

# Independent f64 model of the CURRENT Tria direct stretched D×V, not r188
# BRDF equality. Old material renderer is the separately observed actual
# scalar-baked reference. The ideal raw images below are unobserved diagnostics,
# never uploaded, never substituted for actual or used as a tolerance.
def f32(x):return struct.unpack("<f",struct.pack("<f",x))[0]
def half(x):return struct.unpack("<e",struct.pack("<e",x))[0]
def dot(a,b):return sum(x*y for x,y in zip(a,b,strict=True))
def unit(a):
    q=math.sqrt(dot(a,a));return tuple(x/q for x in a)
RHO=(601/1024,397/1024,230/1024)
P=((255,255,255,0),(255,0,255,64),(128,128,128,128),(127,128,128,255))
LATTICE=((255,255,255,0),(255,0,255,64),(128,128,255,128),(127,128,255,255))
OPPOSITE=((0,0,255,0),(0,255,255,64),(127,127,255,128),(128,127,255,255))
BLUE=((255,255,0,231),(128,128,64,7),(255,255,128,131),(128,128,255,0))
ZERO=((255,255,0,0),(255,0,0,64),(128,128,0,128),(127,128,0,255))
def analytical(strength,rotation,hand=1,tangent=0):
    # All inputs are represented f32 author values. Unit orthographic view,
    # actual single directional light, metallic1. The secondary physical axis
    # is cross(N, along), not a UV derivative.
    l=unit(tuple(map(f32,(.48,.36,.8))));v=(0.,0.,1.)
    h=unit(tuple(x+y for x,y in zip(l,v,strict=True)))
    nl=l[2];nv=1.;nh=vh=h[2];r=f32(.4);ab=r*r
    phase=hand*f32(rotation)+tangent
    along=(math.cos(phase),math.sin(phase),0.)
    across=(-along[1],along[0],0.)
    if strength>0:
        at=ab+(1-ab)*strength*strength
        a2=at*ab;components=(ab*dot(along,h),at*dot(across,h),a2*nh)
        w=a2/dot(components,components);d=a2*w*w/math.pi
        mask_v=math.sqrt((at*dot(along,v))**2+(ab*dot(across,v))**2+nv**2)
        mask_l=math.sqrt((at*dot(along,l))**2+(ab*dot(across,l))**2+nl**2)
        spec=d*.5/(nl*mask_v+nv*mask_l)
    else:
        a2=ab*ab;d=a2/max(math.pi*(nh*nh*(a2-1)+1)**2,1e-6)
        k=(r+1)**2/8
        g=lambda x:x/max(x*(1-k)+k,1e-5)
        spec=d*g(nl)*g(nv)/max(4*nl*nv,.0001)
    f=tuple(q+(1-q)*(1-vh)**5 for q in RHO)
    return tuple(q*spec*nl*1.5 for q in f)
def represented(strength,rotation,t):
    r,g,b,_=t
    return f32(strength*b/255),f32(f32(rotation)+math.atan2(2*g-255,2*r-255))
def srgb_float(x):
    return (12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055)*255
def cases_parameters():
    # Each tuple independently freezes chart order, phase, hand/tangent,
    # strengths and visibility. Per-cell hand on the independent triangle
    # chart is supplied separately below.
    q={name:(P,(0,1,2,3),.75,0.,1,0.,True)for name in CASES}
    q["unit-lattice"]=(LATTICE,(0,1,2,3),.75,0.,1,0.,True)
    q["opposite-axis"]=(OPPOSITE,(0,1,2,3),.75,0.,1,0.,True)
    for name in ("complement","repeat","mirror"):q[name]=(P,(1,0,3,2),.75,0.,1,0.,True)
    q["retained-source-uv0"]=(P,(2,3,0,1),.75,0.,1,0.,True)
    q["quarter"]=(P,(1,3,0,2),.75,0.,1,0.,True)
    q["negative-hand"]=(P,(0,1,2,3),.75,0.,-1,0.,True)
    q["authored-turn"]=(P,(0,1,2,3),.75,math.pi/4,1,0.,True)
    for name in ("tangent-y","positive-model"):q[name]=(P,(0,1,2,3),.75,0.,1,math.pi/2,True)
    q["blue-strength"]=(BLUE,(0,1,2,3),.75,math.pi/4,1,0.,True)
    q["blue-zero"]=(ZERO,(0,1,2,3),.75,math.pi/4,1,0.,True)
    q["zero-authored"]=(P,(0,1,2,3),0.,0.,1,0.,True)
    q["negative-zero-authored"]=(P,(0,1,2,3),-0.,0.,1,0.,True)
    q["no-light"]=(P,(0,1,2,3),.75,0.,1,0.,False)
    return q
def ideal():
    raw={};minmargin=1.;swatches={}
    for name,(texels,order,strength,turn,hand,tangent,lit) in cases_parameters().items():
        old=[];new=[]
        for i,j in enumerate(order):
            sign=-hand if name=="independent-triangle-hand"and i>=2 else hand
            for arr,params in ((old,(f32(strength),f32(turn))),(new,represented(f32(strength),turn,texels[j]))):
                lin=analytical(*params,sign,tangent)if lit else (0.,0.,0.)
                codes=tuple(srgb_float(half(x))for x in lin)
                need(all(0<=x<255 for x in codes),"represented unclipped sensitivity")
                if lit:minmargin=min(minmargin,*[abs(x-(math.floor(x)+.5))for x in codes])
                arr.append(bytes(tuple(round(x)for x in codes)+(255,)))
        if name=="occluder":old[:2]=new[:2]=[MAGENTA,MAGENTA]
        a,b=image(CELLS,old),image(CELLS,new)
        need(gap(a,b)==CASES[name],"pure represented exact gap "+name)
        swatches[name]=(old,new);raw[name]={"old":rec(a),"desiredBaked":rec(b),"oldCenters":[list(x)for x in old],"desiredCenters":[list(x)for x in new]}
    need(minmargin>.08,"independent ideal half-transfer bin margin, not runtime tolerance")
    p=swatches["primary"][1];need(strict_gt(p[0],p[2])and strict_gt(p[2],p[3])and strict_gt(p[3],p[1]),"distinct orientation/strength ideal")
    need(p[0][0]-p[1][0]>80 and p[0][1]-p[1][1]>65 and p[0][2]-p[1][2]>45,"large independent ideal angular separation")
    b=swatches["blue-strength"][1];need(strict_gt(b[1],b[0])and strict_gt(b[0],b[2])and strict_gt(b[2],b[3]),"independent nonmonotone blue response before phase stretch")
    # Conservative determinant witness and absolute normal witness independent of
    # implementation. Positive 2^-20 cancellation and tiny 2^-24 normal.
    det=2**-20;bound=64*2**-23*(2+det)+2**-30
    need(0<det<bound and 2**-24<4e-6 and 2**-48<1e-12,"basis/model margin negative controls")
    return {"scope":"pure unobserved mathematical diagnostic only; no native tolerance","all22IdealWholeImageDigests":raw,"minimumIdealF16ThenSrgbHalfCodeMargin":minmargin,"positiveModelDet":1.,"nearCancelDet":det,"nearCancelMinimumMargin":bound,"tinyNormal":2**-24}
def derive(frames,groups):
    need(set(frames)==set(CASES)and set(groups)=={"group-original-ordinals","shared-source-cap"},"complete actual chart and group roles")
    o={};b={}
    for k,(x,y)in frames.items():
        o[k]=whole(x,CELLS);b[k]=whole(y,CELLS)
        need(gap(x,y)==CASES[k],"independent exact actual gap "+k)
    h,l,mh,ml=b["primary"];axis=o["primary"][0]
    need(all(shown(x)for x in (h,l,mh,ml,axis))and len({h,l,mh,ml})==4 and strict_gt(h,mh)and strict_gt(mh,ml)and strict_gt(ml,l),"actual scalar-baked distinct orientation/strength")
    need(h[0]-l[0]>80 and h[1]-l[1]>65 and h[2]-l[2]>45,"actual nonvacuous angular separation")
    p=[h,l,mh,ml];neg=[l,h,ml,mh]
    expected={
       "primary":p,"unit-lattice":[h,l,h,l],"opposite-axis":[h,l,h,l],"alpha-decoy-view":p,
       "complement":neg,"retained-source-uv0":[mh,ml,h,l],"repeat":neg,"mirror":neg,
       "quarter":[l,ml,h,mh],"negative-hand":neg,"independent-triangle-hand":[h,l,ml,mh],
       "bounded-vary-basis":p,"tangent-y":neg,"positive-model":neg,"standard":p,
       "occluder":[MAGENTA,MAGENTA,mh,ml],
    }
    for k,v in expected.items():need(b[k]==v,"independent actual channel/UV/hand/chart "+k)
    iso=b["zero-authored"][0];yaxis=o["tangent-y"][0]
    old_expected={k:solid(axis)for k in CASES}
    old_expected.update({"authored-turn":solid(h),"tangent-y":solid(yaxis),"positive-model":solid(yaxis),"blue-strength":solid(h),"blue-zero":solid(h),"zero-authored":solid(iso),"negative-zero-authored":solid(iso),"no-light":solid(BLACK),"occluder":[MAGENTA,MAGENTA,axis,axis]})
    need(o==old_expected,"literal independent old authored scalar and visibility")
    ta=b["authored-turn"];bs=b["blue-strength"]
    need(ta[0]==yaxis and ta[1]==axis and all(shown(x)for x in ta)and len(set(ta))==4,"actual packed authored phase composition")
    need(shown(iso)and b["zero-authored"]==b["negative-zero-authored"]==b["blue-zero"]==solid(iso),"actual zero authored and blue reach existing isotropic")
    need(bs[0]==iso and bs[2]==ta[2]and bs[3]==ta[0]and shown(bs[1]) and strict_gt(bs[1],bs[0])and strict_gt(bs[0],bs[2])and strict_gt(bs[2],bs[3]),"exact independent blue strength including nonmonotone lobe")
    need(b["no-light"]==solid(BLACK),"healthy no-light")
    gr={}
    for name,(x,y) in groups.items():
        go,gb=whole(x,GROUP),whole(y,GROUP)
        expected=[h,h,axis,axis]if name=="shared-source-cap"else[h,axis,l,ml]
        need(go==solid(axis)and gb==expected and gap(x,y)==(768 if name=="shared-source-cap"else 1152),"actual hidden ordinal, unbound scalar, group and shared Arc "+name)
        gr[name]=[list(v)for v in gb]
    return {"primary":[list(x)for x in p],"axis":list(axis),"iso":list(iso),"oldCenters":{k:[list(x)for x in v]for k,v in o.items()},"bakedCenters":{k:[list(x)for x in v]for k,v in b.items()},"groups":gr,"ideal":ideal()}
def official(path):
    b=path.read_bytes()
    need(rec(b)=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"},"exact official r188 tar")
    modules={
        "package/src/renderers/shaders/ShaderChunk/lights_physical_fragment.glsl.js":(4875,"31229a1837d68e03900cd93b3934e5da9b7332e8c5cfe8f8f6cb85449856ff9d"),
        "package/src/nodes/accessors/MaterialNode.js":(22865,"a10027abe67bf163a2a7e12552dc7c7d859f5f90b2ea0bdd81e946bedbb3bd8e"),
        "package/src/materials/MeshPhysicalMaterial.js":(18323,"bcc28371f30daac8529f37c2e7208cde6ce8014782f55e11da69d89cbc98c885"),
        "package/src/renderers/webgl/WebGLMaterials.js":(14600,"149021273d1557a9dd672add990647609ec3fab5d302e752629f3f309a06daae"),
    }
    pins={}
    with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz")as t:
        p=strict(t.extractfile("package/package.json").read())
        need(p["version"]=="0.188.0"and p["name"]=="three","exact official package")
        for n,(size,sha)in modules.items():
            m=t.getmember(n);need(m.isfile(),"ordinary module file");raw=t.extractfile(m).read()
            need(rec(raw)=={"bytes":size,"sha256":sha},"exact official source "+n);s=raw.decode()
            if n.endswith("lights_physical_fragment.glsl.js"):
                need(all(x in s for x in ("anisotropyMat * normalize( 2.0 * anisotropyPolar.rg - vec2( 1.0 ) ) * anisotropyPolar.b","material.alphaT = mix( pow2( material.roughness ), 1.0, pow2( material.anisotropy ) );","material.anisotropyT = tbn[ 0 ] * anisotropyV.x + tbn[ 1 ] * anisotropyV.y;")),"official signed RG + B + authored turn")
            elif n.endswith("MaterialNode.js"):
                need(all(x in s for x in ("anisotropyPolar.rg.mul( 2.0 ).sub( vec2( 1.0 ) ).normalize().mul( anisotropyPolar.b )","material.anisotropy * Math.cos( material.anisotropyRotation )")),"official TSL channel convention")
            elif n.endswith("MeshPhysicalMaterial.js"):
                need(all(x in s for x in ("Red and green channels represent the anisotropy direction","contains strength as `[0, 1]` to be multiplied by `anisotropy`","`anisotropyMap` represents non-color data","this.anisotropyMap = null;")),"official material authoring data convention")
            else:
                need("refreshTransformUniform( material.anisotropyMap, uniforms.anisotropyMapTransform );"in s and "material.anisotropy * Math.cos( material.anisotropyRotation )"in s,"official independent UV transform and authored phase")
            pins[n]=rec(raw)
    return {"tar":rec(b),"modules":pins,"scope":"r188 source channel/phase convention only; current Tria native anisotropy direct BRDF, not full r188/IBL parity"}
def compiler(a,desired):
    e=0 if desired else 101
    need(a.compile_exit.read_bytes()==f"{e}\n".encode(),"actual compile exit")
    raw=a.compile_log.read_bytes();finished=[];errs=[]
    for line in raw.decode().splitlines():
        if not line.startswith("{"):continue
        d=strict(line)
        if d.get("reason")=="build-finished":finished.append(d["success"])
        if d.get("reason")=="compiler-message"and d["message"]["level"]=="error":
            m=d["message"];code=m.get("code");spans=[x for x in m["spans"]if x["is_primary"]]
            errs.append((code["code"]if code else None,m["message"],spans))
    need(finished==[desired],"actual Cargo build-finished")
    if desired:need(not errs,"corrected compile succeeds")
    else:
        need(sorted(x[0]for x in errs)==["E0432","E0599"],"only intended API absence")
        for code,msg,spans in errs:
            need(spans and all(s["file_name"].endswith("tests/r95_gpu_anisotropy_maps_api.rs")and s["line_start"]==(4 if code=="E0432"else 13)for s in spans),"literal primary diagnostic spans")
            need(all(x in msg for x in(("GpuAnisotropyMapsError","GpuDrawAnisotropyMap")if code=="E0432"else("render_with_anisotropy_maps",))),"literal missing API names")
    return {"exit":e,"log":rec(raw),"errors":[{"code":c,"message":m,"primary":s}for c,m,s in errs]}
def deny_bytes(name):
    return {"target-budget":2049*2048*4,"array-target":BYTES*2,"mip-target":BYTES+32*32*4}.get(name,BYTES)
def raw_size(case,role):
    if case=="life"and role in("resize-ordinary","resize-baked","resize-mapped"):return 65*33*4
    if role.startswith("deny-"):return deny_bytes(case)
    return BYTES
def verify(a):
    desired=a.phase=="corrected";flag=str(desired).lower();root=a.raw.resolve();need(root.is_dir(),"actual raw directory")
    allraw={};marks=[];summary={};limits={}
    def take(mode,case,role):
        k=f"{mode}/{case}-{role}.rgba";p=root/k
        need(k not in allraw and p.is_file()and not p.is_symlink()and p.resolve()==p,"regular unique raw "+k)
        b=p.read_bytes();need(len(b)==raw_size(case,role),"complete raw "+k)
        allraw[k]=rec(b);return b
    rawlog=a.runtime_log.read_bytes();text=rawlog.decode();lines=text.splitlines()
    need(a.runtime_exit.read_bytes()==b"0\n","actual named native zero runtime")
    test="r95_gpu_anisotropy_maps_"+("desired"if desired else"legacy")
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",text)==["1"]and re.findall(r"(?m)^test (.+) \.\.\. ok$",text)==[test]and text.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"exact one selected actual native test --show-output")
    def adapter(mode,samples):
        marks.append(f"R95_ADAPTER mode={mode} samples={samples} info={ADAPTER}")
        l=[s for s in lines if s.startswith("R95_LIMITS mode="+mode+" ")]
        need(len(l)==1,"single actual device limits")
        m=re.fullmatch(r"R95_LIMITS mode="+mode+r" groups=(\d+) bindings=(\d+) textures=(\d+) samplers=(\d+) uniforms=(\d+) storage=(\d+) uniform_bytes=(\d+) buffer_bytes=(\d+) max_dimension=(\d+)",l[0]);need(m is not None,"exact device limits field grammar")
        n=list(map(int,m.groups()));need(all(x>0 for x in n),"positive actual limits")
        if mode!="tier1":need(all(x>=y for x,y in zip(n,(4,13,9,8,4,4,32,32,2049),strict=True)),"Full one-slot limits and lawful budget extent")
        need((n[-1]+1)*4<=16*1024*1024,"over-dimension map remains within logical resource cap")
        limits[mode]=dict(zip(("groups","bindings","textures","samplers","uniforms","storage","uniformBytes","bufferBytes","maxDimension"),n,strict=True));marks.append(l[0])
    def calibration(mode):
        rects=[(x,0,y,64)for x,y in((0,12),(12,24),(24,36),(36,48),(48,64))]
        codes=(0,137,187,225,255)
        need(take(mode,"calibration","flat")==take(mode,"calibration","repeat")==image(rects,[bytes((v,v,v,255))for v in codes]),"known software actual same-run exact transfer; ideal188 not tolerance")
        marks.append(f"R95_CALIBRATION mode={mode} codes=0,137,187,225,255 ideal_mid=188 exact=true")
    def empty(mode,expect=None):
        x=take(mode,"empty","ordinary");y=take(mode,"empty","ordinary-repeat");s=whole(x,CELLS)
        need(x==y and (x==expect if expect is not None else len(set(s))==1 and shown(s[0])),"actual nonblank ordinary empty control")
        if desired:need(take(mode,"empty","delegated")==x,"actual explicit empty exact")
        marks.append(f"R95_EMPTY mode={mode} actual_empty={flag} ordinary_exact=true")
    def deny(mode,k,error,ordinal):
        if k=="consumed-backend":marks.append(f"R95_BACKEND mode={mode} real_callback=true consumed_once=true")
        sz=deny_bytes(k);sent=(MAGENTA if k=="msaa-target"else SENTINEL)*(sz//4)
        need(take(mode,k,"deny-before")==take(mode,k,"deny-after")==sent,"complete actual unchanged target sentinel "+mode+"/"+k)
        observed=error if desired else"not-called"
        marks.append(f"R95_DENIAL mode={mode} name={k} expected={error} ordinal={ordinal} observed={observed} bytes={sz} unchanged=true")
    def life(mode,frames,cur):
        o=take(mode,"life","ordinary");a0=take(mode,"life","a-baked");b0=take(mode,"life","b-baked")
        h,l,mh,ml=map(bytes,cur["primary"]);axis=bytes(cur["axis"])
        need(o==frames["primary"][0]and a0==image(CELLS,solid(h))and b0==image(CELLS,solid(l)) and gap(o,a0)==gap(o,b0)==gap(a0,b0)==1024,"actual independent complete A/B source")
        if desired:need(take(mode,"life","a-mapped")==take(mode,"life","a-returned")==a0 and take(mode,"life","b-mapped")==b0,"actual ABA source changes")
        need(take(mode,"life","ordinary-interlude")==take(mode,"life","ordinary-after-clear")==o,"ordinary clear and interlude exact")
        if desired:need(take(mode,"life","a-after-clear")==a0,"actual cache rebuild reuses exact map")
        ro=take(mode,"life","resize-ordinary");rb=take(mode,"life","resize-baked")
        at=lambda b,x,y:b[4*(65*y+x):4*(65*y+x+1)]
        need(ro!=rb and at(ro,24,12)==axis and at(rb,24,12)==h and at(ro,0,0)==at(rb,64,32)==BLACK,"odd size interior/raw adjacent control")
        if desired:need(take(mode,"life","resize-mapped")==rb,"entire actual odd-size own profile")
        need(take(mode,"life","resize-return")==o,"exact ordinary after odd resize")
        marks.append(f"R95_LIFECYCLE mode={mode} actual_mapped={flag} aba=true clear=true resize=65x33 exact=true")
    for mode,samples in(("full1",1),("full4",4)):
        adapter(mode,samples);calibration(mode);frames={};groups={}
        for k,num in CASES.items():
            x=take(mode,k,"ordinary");y=take(mode,k,"baked")
            need(take(mode,k,"ordinary-repeat")==x and gap(x,y)==num,"actual whole chart old/reference gap")
            frames[k]=(x,y)
            if desired:need(take(mode,k,"mapped")==take(mode,k,"mapped-repeat")==y,"exact complete mapped/baked same-profile "+mode+"/"+k)
            marks.append(f"R95_CHART mode={mode} name={k} gap={num} actual_mapped={flag}")
        for k,num,logical in(("group-original-ordinals",1152,16),("shared-source-cap",768,16777216)):
            x=take(mode,k,"ordinary");y=take(mode,k,"baked");groups[k]=(x,y)
            need(take(mode,k,"ordinary-repeat")==x and gap(x,y)==num,"actual grouped old/reference")
            if desired:need(take(mode,k,"mapped")==take(mode,k,"mapped-repeat")==take(mode,k,"mapped-reversed")==y,"complete actual grouped same Arc + reverse original ordinal")
            marks.append(f"R95_GROUP mode={mode} name={k} gap={num} actual_mapped={flag} same_arc=true logical_bytes={logical} uploads={'1,0,0'if desired else'not-called'}")
        summary[mode]=derive(frames,groups);life(mode,frames,summary[mode]);empty(mode,frames["zero-authored"][0])
        deny(mode,"msaa-target","InvalidTarget","none")
        for k,e,o in DENIALS:deny(mode,k,e,o)
        x,y=frames["primary"]
        need(take(mode,"recovery","ordinary")==x and take(mode,"recovery","baked")==y,"actual immediate recovery ordinary and independent baked")
        if desired:need(take(mode,"recovery","mapped")==y,"first post-consumed actual requested recovery without clear")
        marks.append(f"R95_RECOVERY mode={mode} actual_mapped={flag} no_clear=true")
        marks.append(f"R95_PROFILE mode={mode} actual_mapped={flag} charts=22 intended=19 healthy=3 groups=2 denials=57")
    adapter("tier1",1);empty("tier1");deny("tier1","tier1","UnsupportedTier","none")
    marks.append(f"R95_TERMINAL actual_mapped={flag} charts=44 intended=38 healthy=6 groups=4 denials=115")
    need([l for l in lines if l.startswith("R95_")]==marks and len(marks)==183,"whole exact actual chronological marker set")
    count=519 if desired else 404
    need(set(allraw)=={p.relative_to(root).as_posix()for p in root.rglob("*")if p.is_file()}and len(allraw)==count,"all raw names no omissions/extras")
    nb=sum(v["bytes"]for v in allraw.values())
    need(nb==(75614488 if desired else 73745936),"all variable-size actual raw byte total")
    comp=compiler(a,desired);off=official(a.official_tar);prior=None
    if desired:
        need(a.prior is not None,"required genuine prior old actual receipt")
        p=a.prior.read_bytes();old=strict(p);raw=old["raw"]
        need(old["schema"]=="tria-r95-native-gpu-anisotropy-maps-actual-v1"and old["phase"]=="old"and old["adapter"]==ADAPTER and old["official"]==off and old["compile"]["exit"]==101 and old["runtime"]["exit"]==0 and old["actualTypedDenials"]==0 and old["oldNoCallPairs"]==115 and old["summary"]==summary and old["deviceLimits"]==limits and len(raw)==404 and all(allraw.get(k)==v for k,v in raw.items())and len(set(allraw)-set(raw))==115,"literal immutable genuine old whole raw and newly observed115")
        prior={"receipt":rec(p),"literalOldRaw":404,"newActualRaw":115}
    else:need(a.prior is None,"old never imports target outcomes")
    return {"schema":"tria-r95-native-gpu-anisotropy-maps-actual-v1","phase":a.phase,"adapter":ADAPTER,"deviceLimits":limits,"official":off,"compile":comp,"runtime":{"exit":0,"log":rec(rawlog)},"raw":allraw,"completeRawMembers":len(allraw),"completeRawBytes":nb,"oldGapCharts":38,"healthyCharts":6,"actualTypedDenials":115 if desired else 0,"oldNoCallPairs":0 if desired else 115,"orderedMarkers":marks,"summary":summary,"prior":prior,"scope":"Software Vulkan native Full1/Full4 with actual ordinary scalar-baked full image reference; isolated direct anisotropy, explicit RG lattice/blue/phase convention, no physical GPU/FPS/VRAM or complete r188 BRDF/IBL parity."}
def self_test():
    need(len(CASES)==22 and sum(v>0 for v in CASES.values())==19 and len(DENIALS)==56,"frozen complete inventory")
    need((2+22*3+2*3+8+2+57*2+2)*2+4==404 and (2+22*5+2*6+13+3+57*2+3)*2+5==519,"frozen raw role count")
    need((2+1+22+2+1+1+57+1+1+1)*2+5==183,"frozen marker count")
    extra=2*(2*(deny_bytes("target-budget")-BYTES)+2*(deny_bytes("array-target")-BYTES)+2*(deny_bytes("mip-target")-BYTES))
    need(404*BYTES+extra+4*(65*33*4-BYTES)==73745936 and 519*BYTES+extra+6*(65*33*4-BYTES)==75614488,"complete raw sizes")
    i=ideal();frames={}
    for k,v in i["all22IdealWholeImageDigests"].items():
        frames[k]=(image(CELLS,list(map(bytes,v["oldCenters"]))),image(CELLS,list(map(bytes,v["desiredCenters"]))))
    h,l,mh,ml=whole(frames["primary"][1],CELLS);axis=whole(frames["primary"][0],CELLS)[0]
    groups={"group-original-ordinals":(image(GROUP,solid(axis)),image(GROUP,[h,axis,l,ml])),"shared-source-cap":(image(GROUP,solid(axis)),image(GROUP,[h,h,axis,axis]))}
    derive(frames,groups);fail=0
    for name,wrong in (("unit-lattice",[h,l,mh,ml]),("retained-source-uv0",[h,l,mh,ml]),("negative-hand",[h,l,mh,ml]),("blue-zero",[h,l,mh,ml]),("alpha-decoy-view",[l,h,ml,mh])):
        bad=dict(frames);bad[name]=(frames[name][0],image(CELLS,wrong))
        try:derive(bad,groups)
        except AssertionError:fail+=1
    for bad in (b'{"a":1,"a":2}',b'{"x":NaN}'):
        try:strict(bad)
        except(AssertionError,ValueError):fail+=1
    try:whole(frames["primary"][0][:-1],CELLS)
    except AssertionError:fail+=1
    need(fail==8,"pure malformed role and geometry negative controls")
    print("R95_ANISOTROPY_PURE_PASS charts=22 denials=57+Tier1 raw_old=404 raw_desired=519 markers=183 negative=8 actual_runtime=false")
    print(json.dumps(i,sort_keys=True,separators=(",",":")))
def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--phase",choices=("old","corrected"))
    for k in("raw","compile-log","compile-exit","runtime-log","runtime-exit","official-tar","prior"):p.add_argument("--"+k,type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    need(a.phase is not None and all(getattr(a,k) is not None for k in("raw","compile_log","compile_exit","runtime_log","runtime_exit","official_tar")),"actual evidence paths required")
    print(json.dumps(verify(a),sort_keys=True,indent=2))
if __name__=="__main__":main()
