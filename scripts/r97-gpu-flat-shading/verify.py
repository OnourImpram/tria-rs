#!/usr/bin/env python3
"""R97 whole indexed-face native evidence. Independent exact masks and typed gates."""
import argparse, hashlib, io, json, math, re, struct, tarfile
from pathlib import Path
ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
INNER={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
BYTES=64*64*4
BLACK=bytes([0,0,0,255]);MAGENTA=bytes([255,0,255,255]);SENTINEL=bytes([17,83,149,211])
OLD_A=bytes([80,80,236,255]);OLD_B=bytes([175,80,236,255])
FACE=(bytes([210,179,210,255]),bytes([45,179,210,255]))
LAMBERT=(bytes([159,123,119,255]),bytes([63,47,45,255]))
LAMBERT_OLD=bytes([116,89,86,255])
GGX=(bytes([160,128,230,255]),bytes([64,50,95,255]))
GGX_OLD=bytes([117,93,170,255])
PANEL=(16,16,48,48); OCC=(24,24,40,40)
CASES={"normal-a":1024,"normal-b":1024,"zero-authored":0,"lambert":1024,"ggx":1024,
       "vertex-color":1024,"base-texture":1024,"rear-double":1024,"rear-culled":0,
       "rotated-camera":1024,"nonuniform-model":1024,"occluder":768}
GROUPS={"original-ordinals":(768,2,3,1),"request-cap":(256,256,1,0)}
MAX_ORD="18446744073709551615"
DENIALS=[
    ("ordinal","InvalidDraw",MAX_ORD,"none"),("duplicate","DuplicateDraw","0","none"),
    ("hidden","InvalidDraw","0","none"),("empty-draw","InvalidDraw","0","none"),
    *[(n,"UnsupportedSurface","0","none")for n in(
      "selected-unlit","topology","blend","mask","selected-overlay","caster","posed","physical",
      "competing-lobe","normal-map","vertex-alpha","texture-linear","texture-alpha","texture-mips",
      "dummy-transform","negative-model","uncertain-model","model-domain")],
    *[(n,"InvalidVertex","0","0")for n in("behind","near-cross","far-cross")],
    ("unreferenced-depth","InvalidVertex","0","6"),
    *[(n,"InvalidVertex","0","0")for n in("position-domain","primary-domain")],
    *[(n,"InvalidTriangle","0","0")for n in("degenerate-face","projected-collinear")],
    *[(n,"UnsupportedProfile","none","none")for n in("ambient","ibl","local-light","fog","bloom","jitter","camera-perspective","camera-incoherent","radiance-budget")],
    *[(n,"ResourceBudget","none","none")for n in("request-budget","vertex-budget","index-budget","texture-budget")],
    ("late-invalid-draw","InvalidDraw",MAX_ORD,"none"),
    *[(n,"InvalidVertex","1","0")for n in("late-invalid-geometry","late-invalid-unbound")],
    ("target-budget","ResourceBudget","none","none"),
    *[(n,"InvalidTarget","none","none")for n in("wrong-format","missing-render-usage","array-target","mip-target")],
    ("invalid-frame","Frame","none","none"),("consumed-backend","Backend","none","none"),
]
def need(c,msg):
    if not c:raise AssertionError(msg)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def obj(items):
        d={}
        for k,v in items:need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in()).throw(ValueError("nonfinite JSON")))
def gap(a,b):
    need(len(a)==len(b) and len(a)%4==0,"equal whole RGBA")
    return sum(i!=j for i,j in zip(struct.iter_unpack("4B",a),struct.iter_unpack("4B",b),strict=True))
def image(size,rects,cover=None):
    w,h=size;b=bytearray(BLACK*(w*h))
    def paint(r,c):
        l,t,rr,bt=r
        need(0<=l<rr<=w and 0<=t<bt<=h and len(c)==4,"bounded exact rectangle")
        for y in range(t,bt):b[4*(y*w+l):4*(y*w+rr)]=c*(rr-l)
    for r,c in rects:
        l,t,rr,bt=r;mid=(l+rr)//2
        paint((l,t,mid,bt),c[0]);paint((mid,t,rr,bt),c[1])
    if cover is not None:paint(cover,MAGENTA)
    return bytes(b)
def expected_chart(n,baked):
    if n=="rear-culled":c=(BLACK,)*2
    elif n=="zero-authored":c=FACE
    elif n in ("lambert","vertex-color"):c=LAMBERT if baked else (LAMBERT_OLD,)*2
    elif n=="ggx":c=GGX if baked else (GGX_OLD,)*2
    elif n=="base-texture":c=(LAMBERT[0],bytes([63,0,45,255]))if baked else(LAMBERT_OLD,bytes([116,0,86,255]))
    else:c=FACE if baked else ((OLD_B,)*2 if n=="normal-b"else(OLD_A,)*2)
    return image((64,64),[(PANEL,c)],OCC if n=="occluder"else None)
def expected_group(n,baked):
    if n=="request-cap":return image((64,64),[((24,24,40,40),FACE if baked else(OLD_A,)*2)])
    r=[(4+20*i,16,16+20*i,48)for i in range(3)]
    return image((64,64),[(q,LAMBERT if baked and i!=1 else(LAMBERT_OLD,)*2)for i,q in enumerate(r)])
def compare(n,a,b,group=False):
    f=expected_group if group else expected_chart
    g=GROUPS[n][0]if group else CASES[n]
    need(a==f(n,False) and b==f(n,True),"complete independent exact old/baked source image "+n)
    need(gap(a,b)==g,"independent entire changed mask "+n)
    return {"ordinary":rec(a),"baked":rec(b),"changedPixels":g}
def life_img(resized,selected):
    a=[(4,9,16,25),(24,9,36,25)]if resized else[(4,24,16,40),(24,24,36,40)]
    return image((65,33)if resized else(64,64),[(r,FACE if i==selected else(OLD_A,)*2)for i,r in enumerate(a)])
def f32(v):return struct.unpack("<f",struct.pack("<f",v))[0]
def half(v):return struct.unpack("<e",struct.pack("<e",v))[0]
def encode(v):return 12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055
def decode(v):return v/12.92 if v<=.04045 else((v+.055)/1.055)**2.4
def projected(v):return 255*encode(half(f32(v)))
def unit(a):
    l=math.sqrt(sum(x*x for x in a));need(l>0,"nonzero independent vector")
    return tuple(x/l for x in a)
def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def sub(a,b):return tuple(x-y for x,y in zip(a,b,strict=True))
def dot(a,b):return sum(x*y for x,y in zip(a,b,strict=True))
def normal_palette(n):return tuple(projected(decode(x*.5+.5))for x in unit(n))
def standard(n,ggx,texture=(1,1,1),vertex=(1,1,1),authored=None):
    x,y,z=unit(n);nl=max(0,.6*x+.8*z);nv=z
    need(nl>0 and nv>0,"positive authored incidences")
    f=.04+.96*(1-math.sqrt(.9))**5 if ggx else 0.0
    g=nl/(nl*.5+.5)*nv/(nv*.5+.5)
    base=authored or((50,30,115)if ggx else(49,28,26))
    return tuple(projected((1-f)*a/128*t*c*nl+g*f/(4*nv))for a,t,c in zip(base,texture,vertex,strict=True))
def code(a):return bytes([round(x)for x in a]+[255])
def ideal():
    # Independent geometry: six vertices, four valid indexed triangle faces.
    # Coordinates are dyadic; derive cross of original positions rather than read
    # product normals or observed pixels. The two sides share their middle edge.
    def pos(x,y):
        x=x/32-1;y=1-y/32
        return (x,y,-2.5+abs(x)-.625*y)
    v=[pos(x,y)for x,y in((16,48),(32,48),(48,48),(16,16),(32,16),(48,16))]
    tri=[(0,1,4),(0,4,3),(1,2,5),(1,5,4)]
    ns=[unit(cross(sub(v[b],v[a]),sub(v[c],v[a])))for a,b,c in tri]
    u=[unit((8,5,8)),unit((-8,5,8))]
    need(ns==[u[0],u[0],u[1],u[1]],"exact original geometric face normals and shared edge")
    need(all(dot(unit(n),m)>0 for n in((-7,-7,16),(7,-7,16))for m in u),"authored normal hemisphere independently valid")
    scaled=[(x*.5,y*2,z)for x,y,z in v]
    sn=[unit(cross(sub(scaled[b],scaled[a]),sub(scaled[c],scaled[a])))for a,b,c in tri]
    sn=[unit((x*.5,y*2,z))for x,y,z in sn]
    need(all(max(abs(x-y)for x,y in zip(a,b,strict=True))<1e-15 for a,b in zip(sn,ns,strict=True)),"independent positive nonuniform inverse transpose")
    # Odd dimensions use a dyadic 1/32 view size per pixel; no adaptive
    # observed subpixel palette. The physical rectangle endpoints remain the
    # same source positions, the view origin changes explicitly.
    need(tuple(round(32*(.53125-(1-y/32)))for y in(24,40))==(9,25),"exact odd y bounds")
    vecs={
      "normalLeft":normal_palette((8,5,8)),"normalRight":normal_palette((-8,5,8)),
      "normalA":normal_palette((-7,-7,16)),"normalB":normal_palette((7,-7,16)),
      "lambertLeft":standard((8,5,8),False),"lambertRight":standard((-8,5,8),False),
      "lambertOld":standard((-7,-7,16),False),"ggxLeft":standard((8,5,8),True),
      "ggxRight":standard((-8,5,8),True),"ggxOld":standard((-7,-7,16),True),
      "vertexLeft":standard((8,5,8),False,vertex=(.5,1,1),authored=(98,28,26)),
      "vertexRight":standard((-8,5,8),False,vertex=(.5,1,1),authored=(98,28,26)),
      "vertexOld":standard((-7,-7,16),False,vertex=(.5,1,1),authored=(98,28,26)),
      "textureRight":standard((-8,5,8),False,texture=(1,0,1)),
      "textureOldRight":standard((-7,-7,16),False,texture=(1,0,1)),
      "calibration":tuple(projected(x)for x in(0,.25,1)),
    }
    expect={
      "normalLeft":FACE[0],"normalRight":FACE[1],"normalA":OLD_A,"normalB":OLD_B,
      "lambertLeft":LAMBERT[0],"lambertRight":LAMBERT[1],"lambertOld":LAMBERT_OLD,
      "ggxLeft":GGX[0],"ggxRight":GGX[1],"ggxOld":GGX_OLD,
      "vertexLeft":LAMBERT[0],"vertexRight":LAMBERT[1],"vertexOld":LAMBERT_OLD,
      "textureRight":bytes([63,0,45,255]),"textureOldRight":bytes([116,0,86,255]),
      "calibration":bytes([0,137,255,255]),
    }
    need({k:code(x)for k,x in vecs.items()}==expect,"all frozen independent analytic palettes")
    margin=lambda x:min(.5 if a<=0 or a>=255 else abs(a-math.floor(a)-.5)for a in x)
    m=min(margin(x)for x in vecs.values());need(m>.30,"all predeclared integer code margins, not a device tolerance")
    return {"normals":[list(n)for n in ns],"palette":{k:{"continuousCodes":list(x),"margin":margin(x),"rounded":list(expect[k])}for k,x in vecs.items()},
            "minimumMargin":m,"idealDerivativeCrossMin":4/(2048*2048*4*4),
            "scope":"independent ideal f64 geometry, finite f32 and HDR16 transfer. Not a native result, universal error bound or tolerance."}
def official(path):
    data=path.read_bytes();need(rec(data)==INNER,"immutable official r188 tar")
    mods={
       "package/src/renderers/shaders/ShaderChunk/normal_fragment_begin.glsl.js":(1267,"528bc133122cd63341c01e568b69a12034bfd6efb8ff031bb3d13e4bb09cbe2b"),
       "package/src/renderers/shaders/ShaderChunk/normal_vertex.glsl.js":(365,"dc2bb76df6c6829d909b155f0936793c26b097394e0d43911eb51a3279696c9b"),
       "package/src/materials/MeshStandardMaterial.js":(14332,"4a8bfcf2afdf38c00c013e58bee18d2031b1cb35595a367d33ad0b3691b35b2b"),
       "package/src/materials/MeshNormalMaterial.js":(4979,"c0fc73aa76687695e2e99e83ae9d15ffa3c52b85d167bac303c8c1b676092bfc"),
       "package/src/renderers/webgl/WebGLPrograms.js":(23555,"2d2cdafc5c126be6af3d5bae7ba6bb5227b5449609aec99367267a0029743aca"),
       "package/src/renderers/webgl/WebGLProgram.js":(30349,"00450b11908e1c524ffe376ab87ab42134f5a4d65e936c4c20e916fbf7ef0a9b"),
       "package/src/renderers/shaders/ShaderLib/meshphysical.glsl.js":(5491,"f562d3e6cf8b9ea69b0302a6be8af54a70afa890a6bca9a44673844df37d3777"),
       "package/src/renderers/shaders/ShaderLib/meshnormal.glsl.js":(1859,"3fc3202f96d8031f29444df6d80becc0d1bea99be87be8dafcc5b6b3efd67150"),
       "package/src/renderers/shaders/ShaderChunk/packing.glsl.js":(3356,"baaf3e0633bab03dd145e32705f66db08f72a2a73ad63dfc1dc70201ac722b32"),
    }
    pins={}
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:gz")as t:
        p=strict(t.extractfile("package/package.json").read());need(p["name"]=="three"and p["version"]=="0.188.0","official version")
        for n,(size,sha)in mods.items():
            m=t.getmember(n);need(m.isfile(),"ordinary original source module");b=t.extractfile(m).read();need(rec(b)=={"bytes":size,"sha256":sha},"exact official source "+n);s=b.decode()
            if n.endswith("normal_fragment_begin.glsl.js"):need(all(x in s for x in("#ifdef FLAT_SHADED","dFdx( vViewPosition )","dFdy( vViewPosition )","normalize( cross( fdx, fdy ) )","normalize( vNormal )")),"exact flat vs authored")
            elif n.endswith("normal_vertex.glsl.js"):need("#ifndef FLAT_SHADED"in s and "vNormal = normalize( transformedNormal );"in s,"constexpr flat branch")
            elif "/materials/"in n:need("this.flatShading = false;"in s and "this.flatShading = source.flatShading;"in s,"explicit opt-in material")
            elif n.endswith("WebGLPrograms.js"):need("flatShading: material.wireframe === false"in s and "material.flatShading === true"in s,"actual flat material routing")
            elif n.endswith("WebGLProgram.js"):need(s.count("parameters.flatShading ? '#define FLAT_SHADED' : ''")==2,"two actual shader defs")
            elif "/ShaderLib/"in n:need("#include <normal_fragment_begin>"in s,"normal recipient")
            else:need("vec3 packNormalToRGB( const in vec3 normal )"in s,"native reference normal display semantics")
            pins[n]=rec(b)
    return {"tar":rec(data),"modules":pins,"scope":"official r188 geometric per-face derivative/explicit material semantics only, not whole renderer parity"}
def compiler(a,desired):
    ex=0 if desired else 101;need(a.compile_exit.read_bytes()==f"{ex}\n".encode(),"actual compile exit")
    raw=a.compile_log.read_bytes();finished=[];errors=[];targets=[]
    for l in raw.decode().splitlines():
        if not l.startswith("{"):continue
        q=strict(l)
        if q.get("reason")=="build-finished":finished.append(q["success"])
        if q.get("reason")=="compiler-artifact"and q["target"]["name"]=="r97_gpu_flat_shading_api":targets.append(q)
        if q.get("reason")=="compiler-message"and q["message"]["level"]=="error":
            m=q["message"];code0=m.get("code");errors.append((code0["code"]if code0 else None,m["message"],[s for s in m["spans"]if s["is_primary"]]))
    need(finished==[desired],"actual Cargo terminal")
    if desired:
        need(not errors and len(targets)==1 and targets[0]["target"]["kind"]==["test"]and targets[0]["target"]["src_path"].endswith("/tests/r97_gpu_flat_shading_api.rs")and targets[0]["executable"]is None,"actual compile-only desired signature")
    else:
        need(not targets and sorted(e[0]for e in errors)==["E0432","E0599"],"only genuine absent API")
        for c,msg,sp in errors:
            need(sp and all(s["file_name"].endswith("tests/r97_gpu_flat_shading_api.rs")and s["line_start"]==(4 if c=="E0432"else 12)for s in sp),"literal primary spans")
            need(all(n in msg for n in (("GpuDrawFlatShading","GpuFlatShadingError")if c=="E0432"else("render_with_flat_shading",))),"literal missing API names")
    return {"exit":ex,"log":rec(raw),"errors":[{"code":c,"message":m,"primary":s}for c,m,s in errors]}
def deny_bytes(n):return {"target-budget":2049*2048*4,"array-target":BYTES*2,"mip-target":BYTES+32*32*4}.get(n,BYTES)
def raw_size(n,r):
    if n=="life"and r in("resize-ordinary","resize-baked","resize-mapped"):return 65*33*4
    if r.startswith("deny-"):return deny_bytes(n)
    return BYTES
def verify(a):
    desired=a.phase=="corrected";flag=str(desired).lower();root=a.raw.resolve();need(root.is_dir(),"actual raw directory")
    allraw={};marks=[];summary={};limits={}
    def take(mode,n,r):
        k=f"{mode}/{n}-{r}.rgba";p=root/k
        need(k not in allraw and p.is_file()and not p.is_symlink()and p.resolve()==p,"unique intact raw "+k)
        b=p.read_bytes();need(len(b)==raw_size(n,r),"complete raw "+k);allraw[k]=rec(b);return b
    log=a.runtime_log.read_bytes();text=log.decode();lines=text.splitlines()
    test="r97_gpu_flat_shading_"+("desired"if desired else"legacy")
    need(a.runtime_exit.read_bytes()==b"0\n"and re.findall(r"(?m)^running (\d+) tests?\s*$",text)==["1"]and re.findall(r"(?m)^test (.+) \.\.\. ok$",text)==[test]and text.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"exact one selected actual runtime")
    def adapter(mode,samples):
        marks.append(f"R97_ADAPTER mode={mode} samples={samples} info={ADAPTER}")
        l=[s for s in lines if s.startswith("R97_LIMITS mode="+mode+" ")];need(len(l)==1,"one device limits row")
        m=re.fullmatch(r"R97_LIMITS mode="+mode+r" groups=(\d+) bindings=(\d+) textures=(\d+) samplers=(\d+) uniforms=(\d+) storage=(\d+) uniform_bytes=(\d+) buffer_bytes=(\d+) max_dimension=(\d+)",l[0]);need(m is not None,"actual device limits grammar")
        n=list(map(int,m.groups()));need(all(x>0 for x in n),"positive actual limits")
        if mode!="tier1":need(all(x>=y for x,y in zip(n,(4,10,8,7,3,4,256,256,2049),strict=True)),"actual Full profile limits")
        limits[mode]=dict(zip(("groups","bindings","textures","samplers","uniforms","storage","uniformBytes","bufferBytes","maxDimension"),n,strict=True));marks.append(l[0])
    def cal(mode):
        rects=((0,0,20,64),(20,0,44,64),(44,0,64,64));expected=image((64,64),[(r,(bytes([v,v,v,255]),)*2)for r,v in zip(rects,(0,137,255),strict=True)])
        need(take(mode,"calibration","flat")==take(mode,"calibration","repeat")==expected,"actual exact high-margin software transfer")
        marks.append(f"R97_CALIBRATION mode={mode} codes=0,137,255 literal_repeat=true")
    def empty(mode):
        x=take(mode,"empty","ordinary");need(x==take(mode,"empty","ordinary-repeat")==image((64,64),[(PANEL,(MAGENTA,)*2)]),"actual nonblank ordinary empty")
        if desired:need(take(mode,"empty","delegated")==x,"explicit empty exact")
        marks.append(f"R97_EMPTY mode={mode} actual_empty={flag} ordinary_exact=true")
    def deny(mode,n,e,o,v):
        if n=="consumed-backend":marks.append(f"R97_BACKEND mode={mode} real_callback=true consumed_once=true")
        sz=deny_bytes(n);sent=(MAGENTA if n=="msaa-target"else SENTINEL)*(sz//4)
        need(take(mode,n,"deny-before")==take(mode,n,"deny-after")==sent,"complete immutable caller sentinel "+n)
        marks.append(f"R97_DENIAL mode={mode} name={n} expected={e} ordinal={o} element={v} observed={e if desired else 'not-called'} bytes={sz} unchanged=true")
    def life(mode):
        x=take(mode,"life","ordinary");b=take(mode,"life","a-baked");c=take(mode,"life","b-baked")
        need(x==life_img(False,None) and b==life_img(False,0)and c==life_img(False,1)and gap(x,b)==gap(x,c)==192 and gap(b,c)==384,"whole independent A/B selected geometry")
        if desired:need(take(mode,"life","a-mapped")==take(mode,"life","a-returned")==b and take(mode,"life","b-mapped")==c,"actual ABA")
        need(take(mode,"life","ordinary-interlude")==take(mode,"life","ordinary-after-clear")==x,"ordinary interlude/clear exact")
        if desired:need(take(mode,"life","a-after-clear")==b,"actual clear and rebind")
        ro=take(mode,"life","resize-ordinary");rb=take(mode,"life","resize-baked")
        need(ro==life_img(True,None)and rb==life_img(True,0)and gap(ro,rb)==192,"complete independently projected odd-size evidence")
        if desired:need(take(mode,"life","resize-mapped")==rb,"full same-profile odd-size selected")
        need(take(mode,"life","resize-return")==x,"return ordinary")
        marks.append(f"R97_LIFECYCLE mode={mode} actual_mapped={flag} aba=true clear=true resize=65x33 exact=true")
    for mode,samples in(("full1",1),("full4",4)):
        adapter(mode,samples);cal(mode);summary[mode]={}
        for n,g in CASES.items():
            x=take(mode,n,"ordinary");y=take(mode,n,"baked");need(take(mode,n,"ordinary-repeat")==x,"ordinary exact repeat")
            summary[mode][n]=compare(n,x,y)
            if desired:need(take(mode,n,"mapped")==take(mode,n,"mapped-repeat")==y,"actual full selected same-host independent baked "+n)
            marks.append(f"R97_CHART mode={mode} name={n} gap={g} actual_mapped={flag} instances={2 if n=='occluder' else 1} triangles={6 if n=='occluder' else 4} source_indices=12 immutable=true")
        for n,(g,requests,spans,tex)in GROUPS.items():
            x=take(mode,n,"ordinary");y=take(mode,n,"baked");need(take(mode,n,"ordinary-repeat")==x,"group ordinary exact repeat")
            summary[mode][n]=compare(n,x,y,True)
            if desired:need(take(mode,n,"mapped")==take(mode,n,"mapped-repeat")==take(mode,n,"mapped-reversed")==y,"actual grouped/reversed independent whole "+n)
            marks.append(f"R97_GROUP mode={mode} name={n} gap={g} requests={requests} actual_mapped={flag} old_draws=1 mapped_draws={spans if desired else 0} cold_mesh=1 cold_texture={tex} warm_uploads=0 immutable=true")
        life(mode);empty(mode);deny(mode,"msaa-target","InvalidTarget","none","none")
        for n,e,o,v in DENIALS:deny(mode,n,e,o,v)
        need(take(mode,"recovery","ordinary")==expected_chart("normal-a",False)and take(mode,"recovery","baked")==expected_chart("normal-a",True),"immediate ordinary and independent baked recovery")
        if desired:need(take(mode,"recovery","mapped")==expected_chart("normal-a",True),"first actual selected retry after consumed fault")
        marks.append(f"R97_RECOVERY mode={mode} actual_mapped={flag} no_clear=true")
        marks.append(f"R97_PROFILE mode={mode} actual_mapped={flag} charts=12 intended=10 healthy=2 groups=2 denials=54")
    adapter("tier1",1);empty("tier1");deny("tier1","tier1","UnsupportedTier","none","none")
    marks.append(f"R97_TERMINAL actual_mapped={flag} charts=24 intended=20 healthy=4 groups=4 denials=109")
    need([l for l in lines if l.startswith("R97_")]==marks and len(marks)==157,"complete exact ordered actual markers; no reference mismatch row")
    count=407 if desired else 332;total=sum(v["bytes"]for v in allraw.values())
    extra=4*(deny_bytes("target-budget")-BYTES)+4*(deny_bytes("array-target")-BYTES)+4*(deny_bytes("mip-target")-BYTES)
    expected_bytes=count*BYTES+extra+(6 if desired else 4)*(65*33*4-BYTES)
    need(set(allraw)=={p.relative_to(root).as_posix()for p in root.rglob("*")if p.is_file()}and len(allraw)==count and total==expected_bytes,"every raw exact inventory and represented byte total")
    comp=compiler(a,desired);off=official(a.official_tar);prior=None
    if desired:
        need(a.prior is not None,"require genuine old actual original");b=a.prior.read_bytes();p=strict(b);raw=p["raw"]
        need(p["schema"]=="tria-r97-native-gpu-flat-shading-actual-v1"and p["phase"]=="old"and p["adapter"]==ADAPTER and p["official"]==off and p["compile"]["exit"]==101 and p["runtime"]["exit"]==0 and p["actualTypedDenials"]==0 and p["oldNoCallPairs"]==109 and p["summary"]==summary and p["deviceLimits"]==limits and len(raw)==332 and all(allraw.get(k)==v for k,v in raw.items())and len(set(allraw)-set(raw))==75,"literal complete genuine old raw subset and75 new; no tolerance")
        prior={"receipt":rec(b),"literalOldRaw":332,"newActualRaw":75}
    else:need(a.prior is None,"old no desired input")
    return {"schema":"tria-r97-native-gpu-flat-shading-actual-v1","phase":a.phase,"adapter":ADAPTER,"deviceLimits":limits,"official":off,"compile":comp,"runtime":{"exit":0,"log":rec(log)},"raw":allraw,"completeRawMembers":count,"completeRawBytes":total,"oldGapCharts":20,"healthyCharts":4,"actualTypedDenials":109 if desired else 0,"oldNoCallPairs":0 if desired else 109,"orderedMarkers":marks,"summary":summary,"prior":prior,"independentPureIdeal":ideal(),"scope":"native software Vulkan Full1/4 selected static indexed orthographic per-face normals, old ordinary authored proof, not physical GPU or complete Three.js rendering parity"}
def self_test():
    need(len(CASES)==12 and sum(v>0 for v in CASES.values())==10 and len(DENIALS)==53 and len(GROUPS)==2,"frozen chart/group/denial inventory")
    need((2+12*3+2*3+8+2+54*2+2)*2+4==332 and (2+12*5+2*6+13+3+54*2+3)*2+5==407,"raw exact inventory")
    need((2+1+12+2+1+1+54+1+1+1)*2+5==157,"marker inventory")
    result=ideal();bad=0
    for group,names in ((False,CASES),(True,GROUPS)):
        f=expected_group if group else expected_chart
        for n in names:
            x=f(n,False);y=f(n,True);compare(n,x,y,group)
            tam=bytearray(y);tam[4*(28*64+24)]^=1
            try:compare(n,x,bytes(tam),group)
            except AssertionError:bad+=1
            else:raise AssertionError("changed whole reference accepted")
    for b in(b'{"x":1,"x":2}',b'{"x":NaN}'):
        try:strict(b)
        except(AssertionError,ValueError):bad+=1
    need(bad==16,"16 distinct pure malformed controls")
    need(gap(life_img(False,None),life_img(False,0))==192 and gap(life_img(True,None),life_img(True,0))==192,"exact analytic odd and even geometry")
    print("R97_GPU_FLAT_SHADING_PURE_PASS charts=12 denials=54+Tier1 raw_old=332 raw_desired=407 markers=157 negative=16 actual_runtime=false")
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--phase",choices=("old","corrected"))
    for k in("raw","compile-log","compile-exit","runtime-log","runtime-exit","official-tar","prior"):p.add_argument("--"+k,type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    need(a.phase is not None and all(getattr(a,k)is not None for k in("raw","compile_log","compile_exit","runtime_log","runtime_exit","official_tar")),"actual evidence paths")
    print(json.dumps(verify(a),sort_keys=True,indent=2))
if __name__=="__main__":main()
