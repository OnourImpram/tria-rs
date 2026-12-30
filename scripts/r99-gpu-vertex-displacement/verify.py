#!/usr/bin/env python3
"""R99 native vertex displacement: exact raw and independent geometric reference."""
import argparse, hashlib, io, json, math, re, struct, tarfile
from fractions import Fraction as F
from pathlib import Path

ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
INNER={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
BYTES=64*64*4
BLACK=bytes([0,0,0,255]);RED=bytes([255,0,0,255]);BLUE=bytes([0,0,255,255]);CYAN=bytes([0,255,255,255])
PBR=bytes([101,164,214,255]);MAGENTA=bytes([255,0,255,255]);SENTINEL=bytes([17,83,149,211])
PANEL=(16,16,32,48)
# Independent authored pixel bounds after position-only local displacement.
# Each panel remains axis-aligned; the texture and color streams do not move
# relative to its vertices. No GPU sampler or generated screenshot is used.
CASES={
    "positive":((24,16,40,48),RED,512),"negative":((8,16,24,48),RED,512),
    "bias":((12,16,28,48),RED,256),"stretch":((16,16,40,48),RED,256),
    "intermediate":((24,16,48,48),RED,768),"decoy":((16,16,40,48),RED,256),
    "complementary":((24,16,32,48),RED,256),"retained-uv0":((24,16,32,48),RED,256),
    "repeat":((24,16,32,48),RED,256),"mirror":((24,16,32,48),RED,256),
    "quarter":((16,16,40,48),RED,256),"zero-factor":(PANEL,RED,0),"zero-red":(PANEL,RED,0),
    "negative-normal":((8,16,24,48),RED,512),"nonuniform":((24,16,40,48),RED,512),
    "rotated":((24,16,40,48),RED,512),"vertex-color":((24,16,40,48),CYAN,512),
    "depth-front":(PANEL,RED,512),"depth-reverse":(PANEL,RED,512),"depth-negative":(PANEL,BLUE,512),
    "textured-standard":(PANEL,PBR,512),"source-alias":((24,16,40,48),RED,512),
}
GROUPS={
 "original-ordinals":(512,2,3,3,0,1,[(8,16,20,48),(28,16,40,48),(48,16,60,48)],[(12,16,24,48),(28,16,40,48),(44,16,56,48)]),
 "request-cap":(128,256,256,1,0,1,[(24,24,40,40)],[(28,24,44,40)]),
 "source-cap":(128,4,4,4,1,3,[(24,24,40,40)],[(28,24,44,40)]),
}
CPU_CASES=("positive","intermediate","complementary","retained-uv0","quarter","zero-factor","nonuniform","vertex-color")
UVS=((F(1,4),F(1,4)),(F(3,4),F(1,4)),(F(3,4),F(3,4)),(F(1,4),F(3,4)))
DENIALS=[
    ("ordinal","InvalidDraw","18446744073709551615","none"),
    ("duplicate","DuplicateDraw","0","none"),
    ("hidden","InvalidDraw","0","none"),
    ("empty-draw","InvalidDraw","0","none"),
    ("missing-complementary","MissingSecondaryUv","0","none"),
    ("scale-nan","InvalidScale","0","none"),
    ("scale-large","InvalidScale","0","none"),
    ("bias-nan","InvalidBias","0","none"),
    ("bias-large","InvalidBias","0","none"),
    ("source-space","UnsupportedSource","0","none"),
    ("source-filter","UnsupportedSource","0","none"),
    ("source-mips","UnsupportedSource","0","none"),
    ("source-cpu-mips","UnsupportedSource","0","none"),
    ("source-nearest-mips","UnsupportedSource","0","none"),
    ("source-compressed","UnsupportedSource","0","none"),
    ("source-texels","UnsupportedSource","0","none"),
    ("transform-nan","InvalidTransform","0","none"),
    ("transform-offset","InvalidTransform","0","none"),
    ("transform-scale","InvalidTransform","0","none"),
    ("transform-angle","InvalidTransform","0","none"),
    ("primary-domain","InvalidTransform","0","none"),
    ("complementary-domain","InvalidTransform","0","none"),
    ("normal-zero","InvalidNormal","0","0"),
    ("normal-small","InvalidNormal","0","0"),
    ("normal-large","InvalidNormal","0","0"),
    ("unreferenced-normal","InvalidNormal","0","4"),
    ("position-domain","InvalidPosition","0","0"),
    ("possible-side-cross","InvalidPosition","0","0"),
    ("possible-near-cross","InvalidPosition","0","0"),
    ("possible-far-cross","InvalidPosition","0","0"),
    ("unreferenced-position","InvalidPosition","0","4"),
    ("topology","UnsupportedSurface","0","none"),
    ("blend","UnsupportedSurface","0","none"),
    ("mask","UnsupportedSurface","0","none"),
    ("selected-overlay","UnsupportedSurface","0","none"),
    ("caster","UnsupportedSurface","0","none"),
    ("posed","UnsupportedSurface","0","none"),
    ("physical","UnsupportedSurface","0","none"),
    ("competing-lobe","UnsupportedSurface","0","none"),
    ("normal-map","UnsupportedSurface","0","none"),
    ("vertex-alpha","UnsupportedSurface","0","none"),
    ("texture-linear","UnsupportedSurface","0","none"),
    ("texture-alpha","UnsupportedSurface","0","none"),
    ("texture-mips","UnsupportedSurface","0","none"),
    ("dummy-transform","UnsupportedSurface","0","none"),
    ("negative-model","UnsupportedSurface","0","none"),
    ("uncertain-model","UnsupportedSurface","0","none"),
    ("ambient","UnsupportedProfile","none","none"),
    ("ibl","UnsupportedProfile","none","none"),
    ("local-light","UnsupportedProfile","none","none"),
    ("fog","UnsupportedProfile","none","none"),
    ("bloom","UnsupportedProfile","none","none"),
    ("jitter","UnsupportedProfile","none","none"),
    ("camera-incoherent","UnsupportedProfile","none","none"),
    ("camera-perspective","UnsupportedProfile","none","none"),
    ("radiance-budget","UnsupportedProfile","none","none"),
    ("request-budget","ResourceBudget","none","none"),
    ("vertex-budget","ResourceBudget","none","none"),
    ("index-budget","ResourceBudget","none","none"),
    ("texture-budget","ResourceBudget","none","none"),
    ("cloned-arc-budget","ResourceBudget","none","none"),
    ("late-invalid-draw","InvalidDraw","18446744073709551615","none"),
    ("late-invalid-unbound","InvalidPosition","1","0"),
    ("hidden-invalid-unbound","InvalidPosition","1","0"),
    ("target-budget","ResourceBudget","none","none"),
    ("wrong-format","InvalidTarget","none","none"),
    ("missing-render-usage","InvalidTarget","none","none"),
    ("array-target","InvalidTarget","none","none"),
    ("mip-target","InvalidTarget","none","none"),
    ("invalid-frame","Frame","none","none"),
]
def need(c,m):
    if not c:raise AssertionError(m)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def obj(items):
        d={}
        for k,v in items:
            need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def image(size,rects):
    w,h=size;out=bytearray(BLACK*(w*h))
    for (l,t,r,b),p in rects:
        need(0<=l<r<=w and 0<=t<b<=h and len(p)==4,"literal represented rect")
        for y in range(t,b):out[(y*w+l)*4:(y*w+r)*4]=p*(r-l)
    return bytes(out)
def gap(a,b):
    need(len(a)==len(b)and len(a)%4==0,"complete equal RGBA shapes")
    return sum(a[i:i+4]!=b[i:i+4]for i in range(0,len(a),4))
def chart_img(n,baked):
    r,p,_=CASES[n]
    if baked:return image((64,64),[(r,p)])
    p=CYAN if n=="vertex-color"else (BLUE if n in("depth-front","depth-reverse","textured-standard")else RED)
    return image((64,64),[(PANEL,p)])
def group_img(n,baked):
    return image((64,64),[(r,RED)for r in GROUPS[n][7 if baked else 6]])
def grid_img(shift):
    return image((1024,1024),[((32+128*x+shift,32+128*y,96+128*x+shift,96+128*y),RED)for y in range(8)for x in range(8)])
def life_img(odd,step):
    t,b=(9,25)if odd else(24,40)
    return image((65,33)if odd else(64,64),[((8+step,t,20+step,b),RED),((32,t,44,b),RED)])
def compare(n,a,b,group=False):
    f=group_img if group else chart_img;g=GROUPS[n][0]if group else CASES[n][2]
    need(a==f(n,False) and b==f(n,True)and gap(a,b)==g,"complete independent mapped geometry / old gap "+n)
    return {"ordinary":rec(a),"baked":rec(b),"gap":g}

# Independent exact rational red sampling at the authored 2x2 cell interiors.
# All selected transformed UV landmarks stay 1/4 from cell boundaries.
def oracle_dist(n):
    tex=(255,)*4;s=F(1,4);bias=F(0);coords=UVS
    if n=="negative":s=-s
    elif n=="bias":tex=(0,)*4;s=F(0);bias=-F(1,8)
    elif n in("stretch","decoy","complementary","retained-uv0","repeat","mirror"):tex=(0,255,0,255)
    elif n=="intermediate":tex=(85,170,85,170);s=F(3,4)
    elif n=="quarter":tex=(0,0,255,255)
    elif n=="zero-factor":s=F(0)
    elif n=="zero-red":tex=(0,)*4
    elif n=="nonuniform":s=F(1,8)
    elif n in("depth-front","depth-reverse","textured-standard"):s=F(1)
    elif n=="depth-negative":s=F(-1)
    if n in("complementary","retained-uv0"):coords=tuple((1-u,v)for u,v in coords)
    elif n=="repeat":coords=tuple(((u+F(1,2))%1,v)for u,v in coords)
    elif n=="mirror":coords=tuple((1-abs((u+1)%2-1),v)for u,v in coords)
    elif n=="quarter":coords=tuple((1-v,u)for u,v in coords)
    need(all(min(abs(u-k)for k in(0,F(1,2),1))>=F(1,4)and min(abs(v-k)for k in(0,F(1,2),1))>=F(1,4)for u,v in coords),"exact high-margin nearest red cells "+n)
    return tuple(F(tex[int(v*2)*2+int(u*2)],255)*s+bias for u,v in coords)
def f32(v):return struct.unpack("<f",struct.pack("<f",v))[0]
def half(v):return struct.unpack("<e",struct.pack("<e",v))[0]
def encode(v):return 12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055
def ideal():
    distances={n:oracle_dist(n)for n in CASES}
    for n,(rect,p,g)in CASES.items():
        compare(n,chart_img(n,False),chart_img(n,True))
        if n.startswith("depth-")or n=="textured-standard":
            ds=F(2) if n=="depth-negative"else F(3)
            before=(ds<F(5,2));after=(ds-distances[n][0]<F(5,2))
            need(before!=after and rect==PANEL,"exact unequal depth witness")
        else:
            m=2 if n=="nonuniform"else -1 if n=="negative-normal"else 1
            d=distances[n];need(d[0]==d[3]and d[1]==d[2],"independent straight displaced edges")
            need(F(rect[0])==16+32*m*d[0]and F(rect[2])==32+32*m*d[1],"exact hand-derived world-space pixel boundaries "+n)
    for n in GROUPS:compare(n,group_img(n,False),group_img(n,True),True)
    codes=[255*encode(half(f32(.96*(v/255)+.01)))for v in(32,96,176)]
    margin=min(abs(v%1-.5)for v in codes)
    need(bytes([round(v)for v in codes]+[255])==PBR and margin>.36,"high-margin constant Linear base texture Standard direct GGX")
    need(gap(grid_img(0),grid_img(16))==64*32*64 and gap(grid_img(16),grid_img(-16))==64*64*64,"independent dense A/B geometry")
    need(1089*96+6144*4+48==129168 and 64*1089==69696 and 64*6144==393216 and 64*(6144//3)==131072,"nominal static buffer arithmetic and actual intended triangle work")
    need(gap(life_img(False,0),life_img(False,4))==gap(life_img(True,0),life_img(True,4))==128,"independent odd/even lifecycle")
    return {"distances":{n:[str(x)for x in v]for n,v in distances.items()},"minUvCellMargin":"1/4","pbr":{"continuousCodes":codes,"rounded":list(PBR),"minHalfCodeMargin":margin},
        "work":{"denseInstances":64,"denseVerticesPerMesh":1089,"denseIndicesPerMesh":6144,"submittedTriangles":131072,"vertexOccurrences":69696,"indexOccurrences":393216,"nominalStaticMeshBytes":129168,"bakedMeshUploads":[1,1,0],"selectedMeshUploads":[1,0,0],"bakedResidentEntries":[1,2,2],"selectedResidentEntries":[1,1,1],"heightTexelBytes":16,"privateUniformBytesPerKey":32,"physicalVramOrSpeedClaim":False},
        "bounds":{"requests":256,"vertexOccurrences":1048576,"indexOccurrences":3145728,"sourceTexels":1048576,"uniqueSourceAndBaseArcBytes":16777216,"normalSquaredMin":"1/256","normalSquaredMax":256,"axisLimit":2048},
        "scope":"Pure independent rational geometry and scoped color arithmetic, not a hardware observation, GPU vertex/depth readback or arbitrary CPU/GPU equality."}
def geometry(n,baked):
    positions=[[-F(1,2),-F(1,2),-3],[0,-F(1,2),-3],[0,F(1,2),-3],[-F(1,2),F(1,2),-3]]
    if n=="nonuniform":
        for p in positions:p[0]/=2
    if baked:
        for p,d in zip(positions,oracle_dist(n),strict=True):p[0]+=d
    out=bytearray()
    def word(x):out.extend(struct.pack("<I",x))
    def floats(xs):out.extend(struct.pack("<"+"f"*len(xs),*map(float,xs)))
    def stream(rows,width):
        word(len(rows))
        for row in rows:need(len(row)==width,"geometry stream width");floats(row)
    word(4)
    for p,uv in zip(positions,UVS,strict=True):floats([*p,4,0,0,*uv])
    word(6)
    for i in (0,1,2,0,2,3):word(i)
    stream([(0,1,0,1)]*4,4)
    stream(tuple((1-u,v)for u,v in UVS)if n=="complementary"else UVS if n=="retained-uv0"else (),2)
    stream(tuple((1-u,v)for u,v in UVS)if n=="retained-uv0"else (),2)
    stream([(0,1,1,1)]*4 if n=="vertex-color"else (),4)
    return bytes(out)

def official(path):
    data=path.read_bytes();need(rec(data)==INNER,"immutable shared official r188 tar")
    mods={
      "package/src/renderers/shaders/ShaderChunk/displacementmap_vertex.glsl.js":(205,"bcb7ce41aca931d9bc13bf34d5d010d07c772a27ec5c779d2d910b1c3b3589ec"),
      "package/src/renderers/shaders/ShaderChunk/displacementmap_pars_vertex.glsl.js":(169,"2f4c3a4170c9aac018954532689b28bcb608b20b5848d2562df9c9ffd824a399"),
      "package/src/renderers/shaders/ShaderChunk/uv_vertex.glsl.js":(2899,"83a5101d9d7de8bb232ef8c7655783c49841189a97014d0c4ff1558bf8b2ae92"),
      "package/src/renderers/shaders/ShaderChunk/uv_pars_vertex.glsl.js":(2619,"7d8fa6a1938383e2032274215c8c611701d60289e48571898e762240df516d52"),
      "package/src/renderers/webgl/WebGLMaterials.js":(14600,"149021273d1557a9dd672add990647609ec3fab5d302e752629f3f309a06daae"),
      "package/src/renderers/shaders/ShaderLib/meshphysical.glsl.js":(5491,"f562d3e6cf8b9ea69b0302a6be8af54a70afa890a6bca9a44673844df37d3777"),
      "package/src/materials/MeshStandardMaterial.js":(14332,"4a8bfcf2afdf38c00c013e58bee18d2031b1cb35595a367d33ad0b3691b35b2b"),
    }
    pins={}
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:gz")as t:
        p=strict(t.extractfile("package/package.json").read());need(p["name"]=="three"and p["version"]=="0.188.0","official version")
        for n,(size,sha)in mods.items():
            m=t.getmember(n);need(m.isfile(),"ordinary source module")
            b=t.extractfile(m).read();need(rec(b)=={"bytes":size,"sha256":sha},"exact official source "+n);s=b.decode()
            if n.endswith("displacementmap_vertex.glsl.js"):need("transformed += normalize( objectNormal ) * ( texture2D( displacementMap, vDisplacementMapUv ).x * displacementScale + displacementBias );"in s,"local authored normal, red, scale+bias equation")
            elif n.endswith("displacementmap_pars_vertex.glsl.js"):need(all(x in s for x in("displacementMap","displacementScale","displacementBias")),"literal uniforms")
            elif n.endswith("uv_vertex.glsl.js"):need(all(x in s for x in("displacementMapTransform","DISPLACEMENTMAP_UV","vDisplacementMapUv")),"independent transformed chart")
            elif n.endswith("uv_pars_vertex.glsl.js"):need("vDisplacementMapUv"in s,"vertex displacement varying declaration")
            elif n.endswith("meshphysical.glsl.js"):need("#include <displacementmap_vertex>"in s and s.index("#include <displacementmap_vertex>")<s.index("#include <project_vertex>"),"actual displacement before projection")
            else:need(all(x in s for x in("displacementMap","displacementScale","displacementBias")),"official material/map controls")
            pins[n]=rec(b)
    return {"tar":rec(data),"modules":pins,"scope":"Object-local vertex red-only displacement equation, not complete Three.js renderer, shadow/tessellation/filter or Web parity."}
def compiler(a,desired):
    ex=0 if desired else 101;need(a.compile_exit.read_bytes()==f"{ex}\n".encode(),"actual compile exit")
    raw=a.compile_log.read_bytes();finished=[];errors=[];targets=[]
    for l in raw.decode().splitlines():
        if not l.startswith("{"):continue
        q=strict(l)
        if q.get("reason")=="build-finished":finished.append(q["success"])
        if q.get("reason")=="compiler-artifact"and q["target"]["name"]=="r99_gpu_vertex_displacement_api":targets.append(q)
        if q.get("reason")=="compiler-message"and q["message"]["level"]=="error":
            m=q["message"];code0=m.get("code");errors.append((code0["code"]if code0 else None,m["message"],[s for s in m["spans"]if s["is_primary"]]))
    need(finished==[desired],"actual Cargo terminal")
    if desired:
        need(not errors and len(targets)==1 and targets[0]["target"]["kind"]==["test"]and targets[0]["target"]["src_path"].endswith("/tests/r99_gpu_vertex_displacement_api.rs")and targets[0]["executable"]is None,"actual compile-only desired signature")
    else:
        need(not targets and sorted(e[0]for e in errors)==["E0432","E0599"],"only genuine absent API")
        for c,msg,sp in errors:
            need(sp and all(s["file_name"].endswith("tests/r99_gpu_vertex_displacement_api.rs")and s["line_start"]==(4 if c=="E0432"else 13)for s in sp),"literal primary spans")
            need(all(n in msg for n in (("GpuDisplacementMapError","GpuDisplacementMapUv","GpuDrawDisplacementMap")if c=="E0432"else("render_with_displacement_maps",))),"literal missing API names")
    return {"exit":ex,"log":rec(raw),"errors":[{"code":c,"message":m,"primary":s}for c,m,s in errors]}
def deny_bytes(n):return {"target-budget":2049*4,"array-target":BYTES*2,"mip-target":BYTES+32*32*4}.get(n,BYTES)
def total_expected(desired):
    count=671 if desired else 540
    return count*BYTES+(16 if desired else 10)*(1024*1024*4-BYTES)+(6 if desired else 4)*(65*33*4-BYTES)+sum(4*(deny_bytes(n)-BYTES)for n in("target-budget","array-target","mip-target"))+3*sum(len(geometry(n,False))-BYTES for n in CPU_CASES)
def verify(a):
    desired=a.phase=="corrected";flag=str(desired).lower();root=a.raw.resolve();need(root.is_dir(),"actual raw directory")
    allraw={};marks=[];oldmarks=[];summary={};limits={};cpu={}
    def take(mode,n,role,length=BYTES,ext="rgba"):
        k=f"{mode}/{n}-{role}.{ext}";p=root/k
        need(k not in allraw and p.is_file()and not p.is_symlink()and p.resolve()==p,"unique intact evidence "+k)
        b=p.read_bytes();need(len(b)==length,"complete actual raw "+k);allraw[k]=rec(b);return b
    def mark(current,old=None):
        marks.append(current);oldmarks.append(current if old is None else old)
    log=a.runtime_log.read_bytes();text=log.decode();lines=text.splitlines()
    test="r99_gpu_vertex_displacement_"+("desired"if desired else "legacy")
    need(a.runtime_exit.read_bytes()==b"0\n" and re.findall(r"(?m)^running (\d+) tests?\s*$",text)==["1"] and re.findall(r"(?m)^test (.+) \.\.\. ok$",text)==[test]and text.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"exact one selected genuine runtime")
    for n in CPU_CASES:
        before=geometry(n,False);after=geometry(n,True)
        need(take("cpu",n,"original",len(before),"geom")==before and take("cpu",n,"snapshot",len(after),"geom")==take("cpu",n,"hand-baked",len(after),"geom")==after,"actual CPU position bits and every named authored stream "+n)
        x=take("cpu",n,"snapshot");y=take("cpu",n,"hand-baked")
        need(x==y==chart_img(n,True),"complete actual CPU snapshot vs hand bake and independent scoped panel")
        dx=take("cpu",n,"snapshot",BYTES,"depth");dy=take("cpu",n,"hand-baked",BYTES,"depth")
        need(dx==dy,"literal same CPU-route full depth, not GPU depth")
        for i,(z,)in enumerate(struct.iter_unpack("<f",dx)):
            if x[i*4:i*4+4]==BLACK:need(z==1.0,"exact CPU background depth")
            else:need(math.isfinite(z)and 0<z<1,"valid nonbackground CPU depth")
        cpu[n]={"geometryOriginal":rec(before),"geometrySnapshotAndHandBaked":rec(after),"rgba":rec(x),"depth":rec(dx),"neutralArc":n=="zero-factor"}
        mark(f"R99_CPU name={n} positions_bits=true streams=true rgba_depth=true neutral_arc={str(n=='zero-factor').lower()}")
    def adapter(mode,samples):
        mark(f"R99_ADAPTER mode={mode} samples={samples} info={ADAPTER}")
        l=[v for v in lines if v.startswith("R99_LIMITS mode="+mode+" ")];need(len(l)==1,"one actual device limits row")
        m=re.fullmatch(r"R99_LIMITS mode="+mode+r" groups=(\d+) bindings=(\d+) textures=(\d+) samplers=(\d+) uniforms=(\d+) storage=(\d+) uniform_bytes=(\d+) buffer_bytes=(\d+) max_dimension=(\d+)",l[0])
        need(m is not None,"device limits grammar");n=list(map(int,m.groups()));need(all(v>0 for v in n),"positive actual limits")
        if mode!="tier1":need(all(x>=y for x,y in zip(n,(4,13,8,7,4,4,256,256,2049),strict=True)),"actual Full limits")
        limits[mode]=dict(zip(("groups","bindings","textures","samplers","uniforms","storage","uniformBytes","bufferBytes","maxDimension"),n,strict=True));mark(l[0])
    def cal(mode):
        exp=image((64,64),[((8,16,20,48),RED),((20,16,32,48),bytes([0,255,0,255])),((32,16,44,48),BLUE),((44,16,56,48),bytes([255]*4))])
        need(take(mode,"calibration","ordinary")==take(mode,"calibration","ordinary-repeat")==exp,"actual independent nonblank endpoint calibration")
        mark(f"R99_CALIBRATION mode={mode} extrema=true nonblank=true")
    def empty(mode):
        x=take(mode,"empty","ordinary")
        need(x==take(mode,"empty","ordinary-repeat")==chart_img("positive",False),"nonblank actual empty route ordinary")
        if desired:need(take(mode,"empty","delegated")==x,"exact explicit empty delegate")
        mark(f"R99_EMPTY mode={mode} actual_empty={flag} ordinary_exact=true",f"R99_EMPTY mode={mode} actual_empty=false ordinary_exact=true")
    def denial(mode,n,e,o,v):
        sz=deny_bytes(n);sent=(MAGENTA if n=="msaa-target"else SENTINEL)*(sz//4)
        need(take(mode,n,"deny-before",sz)==take(mode,n,"deny-after",sz)==sent,"complete immutable caller sentinel "+n)
        lead=f"R99_DENIAL mode={mode} name={n} expected={e} ordinal={o} element={v} observed="
        tail=f" bytes={sz} unchanged=true"
        mark(lead+(e if desired else "not-called")+tail,lead+"not-called"+tail)
    def dense(mode):
        size=1024*1024*4
        base=take(mode,"dense","ordinary",size);a=take(mode,"dense","a-baked",size);b=take(mode,"dense","b-baked",size);a2=take(mode,"dense","a-baked-return",size)
        need(base==grid_img(0)and a==a2==grid_img(16)and b==grid_img(-16),"whole independent dense original and reusable live A/B/A baked geometry")
        if desired:need(take(mode,"dense","a-mapped",size)==take(mode,"dense","a-mapped-return",size)==a and take(mode,"dense","b-mapped",size)==b,"actual same-host shared original A/B/A, all raw")
        need(take(mode,"dense","retired-empty",size)==BLACK*(1024*1024),"complete retirement empty image")
        def row(on):
            return f"R99_DENSE mode={mode} actual_mapped={str(on).lower()} instances=64 triangles=131072 vertices=69696 indices=393216 baked_mesh_uploads=1,1,0 baked_resident=1,2,2 selected_mesh_uploads={'1,0,0'if on else'not-called'} selected_resident={'1,1,1'if on else'not-called'} selected_texture_uploads={'1,0,0'if on else'not-called'} retired=true nominal_mesh_bytes=129168 physical=false"
        mark(row(desired),row(False))
    def life(mode):
        x=take(mode,"life","ordinary");y=take(mode,"life","a-baked");z=take(mode,"life","b-baked")
        need(x==life_img(False,0)and y==life_img(False,4)and z==life_img(False,-4),"actual independent A/B source phases")
        size=65*33*4
        ox=take(mode,"life","resize-ordinary",size);oy=take(mode,"life","resize-baked",size)
        need(ox==life_img(True,0)and oy==life_img(True,4),"independent odd target resize")
        if desired:
            need(take(mode,"life","a-mapped")==take(mode,"life","a-returned")==y and take(mode,"life","b-mapped")==z,"same-host actual source ABA")
        denial(mode,"late-missing-chart","MissingSecondaryUv","1","none")
        if desired:
            need(take(mode,"life","after-late-warm")==y and take(mode,"life","resize-mapped",size)==oy and take(mode,"life","a-after-clear")==y,"actual warm retry after late atomic denial, resize and cold clear")
        need(take(mode,"life","ordinary-return")==take(mode,"life","ordinary-after-clear")==x,"literal ordinary after private/cache lifecycle")
        def row(on):return f"R99_LIFECYCLE mode={mode} actual_mapped={str(on).lower()} aba=true source_swap=true factor_swap_dense=true late_warm={str(on).lower()} clear=true resize=65x33 exact=true"
        mark(row(desired),row(False))
    def backend(mode):
        a=take(mode,"backend","ordinary");b=take(mode,"backend","baked")
        need(a==chart_img("positive",False)and b==chart_img("positive",True),"actual independent backend recovery controls")
        if desired:need(take(mode,"backend","warm-mapped")==b,"actual warm mapped before diagnostic")
        mark(f"R99_BACKEND mode={mode} real_callback=true consumed_once=true")
        denial(mode,"consumed-backend","Backend","none","none")
        if desired:need(take(mode,"backend","recovered-mapped")==b,"first actual selected retry after consumed fault")
        need(take(mode,"backend","ordinary-return")==a,"actual ordinary retry after backend")
        mark(f"R99_RECOVERY mode={mode} actual_mapped={flag} no_clear=true cold_retry={flag}",f"R99_RECOVERY mode={mode} actual_mapped=false no_clear=true cold_retry=false")
    for mode,samples in(("full1",1),("full4",4)):
        adapter(mode,samples);cal(mode);summary[mode]={}
        for n,(r,p,g)in CASES.items():
            x=take(mode,n,"ordinary");y=take(mode,n,"baked")
            need(take(mode,n,"ordinary-repeat")==x,"ordinary repeated literal")
            summary[mode][n]=compare(n,x,y)
            if desired:need(take(mode,n,"mapped")==take(mode,n,"mapped-repeat")==y,"actual same-host complete mapped vs hand bake "+n)
            def row(on):return f"R99_CHART mode={mode} name={n} gap={g} actual_mapped={str(on).lower()} repeated=true immutable=true height_cold_upload={int(on)} mesh_selected_upload={int(on and n=='source-alias')}"
            mark(row(desired),row(False))
        for n,(g,requests,instances,spans,base,height,_,__)in GROUPS.items():
            x=take(mode,n,"ordinary");y=take(mode,n,"baked")
            need(take(mode,n,"ordinary-repeat")==x,"group ordinary literal repeat")
            summary[mode][n]=compare(n,x,y,True)
            if desired:need(take(mode,n,"mapped")==take(mode,n,"mapped-repeat")==take(mode,n,"mapped-reversed")==y,"actual original ordinal groups, reversed requests and full raw")
            def row(on):return f"R99_GROUP mode={mode} name={n} gap={g} requests={requests} instances={instances} triangles={instances*2} old_draws=1 actual_mapped={str(on).lower()} mapped_draws={spans if on else 0} cold_base={base} new_height={height if on else 0} immutable=true"
            mark(row(desired),row(False))
        dense(mode);life(mode);empty(mode);denial(mode,"msaa-target","InvalidTarget","none","none")
        for n,e,o,v in DENIALS:denial(mode,n,e,o,v)
        backend(mode)
        mark(f"R99_PROFILE mode={mode} actual_mapped={flag} charts=22 intended=20 healthy=2 groups=3 denials=73",f"R99_PROFILE mode={mode} actual_mapped=false charts=22 intended=20 healthy=2 groups=3 denials=73")
    adapter("tier1",1);empty("tier1");denial("tier1","tier1","UnsupportedTier","none","none")
    mark(f"R99_TERMINAL actual_mapped={flag} charts=44 intended=40 healthy=4 groups=6 denials=147","R99_TERMINAL actual_mapped=false charts=44 intended=40 healthy=4 groups=6 denials=147")
    need([l for l in lines if l.startswith("R99_")]==marks and len(marks)==227,"complete exact ordered actual markers; no reference mismatch")
    count=671 if desired else 540;total=sum(v["bytes"]for v in allraw.values())
    need(set(allraw)=={p.relative_to(root).as_posix()for p in root.rglob("*")if p.is_file()}and len(allraw)==count and total==total_expected(desired),"every exact raw member and represented total")
    comp=compiler(a,desired);off=official(a.official_tar);prior=None
    if desired:
        need(a.prior is not None,"require genuine old actual source-bound receipt")
        b=a.prior.read_bytes();p=strict(b);pr=p["raw"]
        need(p["schema"]=="tria-r99-native-gpu-vertex-displacement-actual-v1"and p["phase"]=="old"and p["adapter"]==ADAPTER and p["official"]==off and p["compile"]["exit"]==101 and p["runtime"]["exit"]==0 and p["actualTypedDenials"]==0 and p["oldNoCallPairs"]==147 and p["summary"]==summary and p["cpu"]==cpu and p["deviceLimits"]==limits and p["completeRawMembers"]==len(pr)==540 and p["completeRawBytes"]==total_expected(False) and all(allraw.get(k)==v for k,v in pr.items())and len(set(allraw)-set(pr))==131,"literal whole genuine old raw subset, independent CPU and exactly 131 desired new")
        need(p["orderedMarkers"]==oldmarks,"literal old-to-desired complete marker projection")
        prior={"receipt":rec(b),"literalOldRaw":540,"newActualRaw":131}
    else:need(a.prior is None,"old phase cannot consume desired evidence")
    return {"schema":"tria-r99-native-gpu-vertex-displacement-actual-v1","phase":a.phase,"adapter":ADAPTER,"deviceLimits":limits,"official":off,"compile":comp,"runtime":{"exit":0,"log":rec(log)},"raw":allraw,"completeRawMembers":count,"completeRawBytes":total,"oldGapCharts":40,"healthyCharts":4,"actualTypedDenials":147 if desired else 0,"oldNoCallPairs":0 if desired else 147,"orderedMarkers":marks,"summary":summary,"cpu":cpu,"prior":prior,"independentPureIdeal":ideal(),"scope":"Native software Vulkan Full1/4 static positive-W orthographic opaque indexed vertex red displacement, exact bounded images, direct counters and CPU snapshot witness separate. Not physical GPU or VRAM, Web, raw GPU vertices/depth, shadows, or complete Three.js parity."}
def self_test():
    need(len(CASES)==22 and sum(v[2]>0 for v in CASES.values())==20 and len(DENIALS)==70 and len(GROUPS)==3 and len(CPU_CASES)==8,"independent frozen inventory")
    need(8*7+2*(2+22*3+3*3+5+9+2+2+70*2+5)+4==540,"old inventory")
    need(540+2*(22*2+3*3+3+6+1+2)+1==671,"desired inventory")
    need(8+2*(2+1+22+3+1+2+1+1+70+3+1)+5==227,"marker inventory")
    result=ideal();bad=0
    for group, table in ((False,CASES),(True,GROUPS)):
        f=group_img if group else chart_img
        for n in table:
            x=f(n,False);y=f(n,True);compare(n,x,y,group)
            tam=bytearray(y);tam[4*(28*64+24)]^=1
            try:compare(n,x,bytes(tam),group)
            except AssertionError:bad+=1
            else:raise AssertionError("changed whole reference accepted")
    for b in (b'{"x":1,"x":2}',b'{"x":NaN}'):
        try:strict(b)
        except(AssertionError,ValueError):bad+=1
    need(bad==27,"27 independent whole reference/malformed controls")
    need(sum(len(geometry(n,False))for n in CPU_CASES)==2080 and all(len(geometry(n,False))==len(geometry(n,True))for n in CPU_CASES),"explicit full CPU geometry stream accounting")
    result["rawInventory"]={"old":540,"desired":671,"oldBytes":total_expected(False),"desiredBytes":total_expected(True),"markers":227,"denials":147}
    print("R99_GPU_VERTEX_DISPLACEMENT_PURE_PASS charts=22 groups=3 cpu=8 denials=147 raw_old=540 raw_desired=671 markers=227 negative=27 actual_runtime=false")
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--phase",choices=("old","corrected"))
    for k in("raw","compile-log","compile-exit","runtime-log","runtime-exit","official-tar","prior"):p.add_argument("--"+k,type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    need(a.phase is not None and all(getattr(a,k)is not None for k in("raw","compile_log","compile_exit","runtime_log","runtime_exit","official_tar")),"actual evidence paths")
    print(json.dumps(verify(a),sort_keys=True,indent=2))
if __name__=="__main__":main()
