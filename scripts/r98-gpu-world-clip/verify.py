#!/usr/bin/env python3
"""R98 complete binary world section evidence. Independent exact masks, not GPU runtime simulation."""
import argparse, hashlib, io, json, math, re, struct, tarfile
from fractions import Fraction
from pathlib import Path
ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
INNER={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
BYTES=64*64*4
BLACK=bytes([0,0,0,255]);MAGENTA=bytes([255,0,255,255]);SENTINEL=bytes([17,83,149,211])
RED=bytes([255,0,0,255]);BLUE=bytes([0,0,255,255]);GREEN=bytes([0,255,0,255])
CYAN=bytes([0,255,255,255]);PBR=bytes([101,137,205,255]);YELLOW=bytes([255,255,0,255])
PANEL=(8,8,56,56);COVER=(24,24,40,40)
CASES={
    "single-x":1152,"single-negative":1152,"quadrant-all":1728,"quadrant-any":576,
    "six-box":1280,"six-box-permuted":1280,"disjoint-any":768,"disjoint-all":2304,
    "coplanar-positive-zero":0,"coplanar-negative-zero":0,"six-any-neutral":0,
    "repeated-scaled":1152,"bound-endpoints":1152,"perspective-correct":1536,"diagonal-center":1128,
    "rotated-world":1152,"nonuniform-world":1152,"lit-standard":1152,"texture":1152,"vertex":1152,
    "rear-first":1152,"near-occluder":1024,
}
GROUPS={"original-ordinals":(384,2,3,1),"request-cap":(128,256,1,0)}
MAX_ORD="18446744073709551615"
DENIALS=[
    ("ordinal","InvalidDraw",MAX_ORD,"none"),("duplicate","DuplicateDraw","0","none"),
    ("hidden","InvalidDraw","0","none"),("empty-draw","InvalidDraw","0","none"),
    ("plane-empty","InvalidPlaneCount","0","none"),("plane-seven","InvalidPlaneCount","0","none"),
    *[(n,"InvalidPlane","0","0")for n in("plane-zero","plane-small","plane-large","plane-nan-normal","plane-infinite-normal","plane-nan-constant","plane-infinite-constant","plane-constant-large")],
    *[(n,"UnsupportedSurface","0","none")for n in(
      "topology","blend","mask","selected-overlay","caster","posed","physical","competing-lobe",
      "normal-map","vertex-alpha","texture-linear","texture-alpha","texture-mips","dummy-transform",
      "negative-model","uncertain-model","model-domain")],
    *[(n,"InvalidVertex","0","0")for n in("behind","near-cross","far-cross","side-cross")],
    ("unreferenced-depth","InvalidVertex","0","4"),
    *[(n,"InvalidVertex","0","0")for n in("position-domain","primary-domain")],
    *[(n,"InvalidTriangle","0","0")for n in("degenerate-face","projected-collinear")],
    *[(n,"UnsupportedProfile","none","none")for n in("ambient","ibl","local-light","fog","bloom","jitter","camera-incoherent","camera-projective","radiance-budget")],
    *[(n,"ResourceBudget","none","none")for n in("request-budget","vertex-budget","index-budget","texture-budget")],
    ("late-invalid-draw","InvalidDraw",MAX_ORD,"none"),("late-invalid-plane","InvalidPlane","1","1"),
    ("late-invalid-unbound","InvalidVertex","1","0"),("target-budget","ResourceBudget","none","none"),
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
def image(size,rects):
    w,h=size;b=bytearray(BLACK*(w*h))
    for r,c in rects:
        l,t,rr,bt=r;need(0<=l<rr<=w and 0<=t<bt<=h and len(c)==4,"bounded exact rectangle")
        for y in range(t,bt):b[4*(y*w+l):4*(y*w+rr)]=c*(rr-l)
    return bytes(b)
def inside(r,x,y):return r[0]<=x<r[2] and r[1]<=y<r[3]
def u(x):return Fraction(2*x+1,64)-1
def v(y):return 1-Fraction(2*y+1,64)
def perspective_d(x):return 1/(Fraction(3,8)-u(x)/6)
def perspective_distance(x):
    d=perspective_d(x)
    return d*(u(x)-Fraction(1,2))+Fraction(3,4)
def keep(n,x,y):
    # Independent sample-center equations. Rust baked rectangles instead use
    # fixed independently authored cut endpoints and row strips.
    xx=u(x);yy=v(y)
    if n=="single-negative":return -xx>=0
    if n=="quadrant-all":return xx>=0 and yy>=0
    if n=="quadrant-any":return xx>=0 or yy>=0
    if n in ("six-box","six-box-permuted"):return abs(xx)<=Fraction(1,2) and abs(yy)<=Fraction(1,2)
    if n=="disjoint-any":return xx>=Fraction(1,4) or xx<=-Fraction(1,4)
    if n=="disjoint-all":return xx>=Fraction(1,4) and xx<=-Fraction(1,4)
    if n in ("coplanar-positive-zero","coplanar-negative-zero","six-any-neutral"):return True
    if n=="perspective-correct":return perspective_distance(x)>=0
    if n=="diagonal-center":return xx+yy+Fraction(1,64)>=0
    if n=="rotated-world":return xx+3-3>=0
    if n=="nonuniform-world":return 2*((xx-Fraction(1,2))/2)+Fraction(1,2)>=0
    if n=="repeated-scaled":return 2*xx>=0 and xx/4>=0
    if n=="bound-endpoints":return xx/256>=0 and 16*xx+256>=0
    return xx>=0
def front(n,x,y):
    if n=="lit-standard":return PBR
    if n=="vertex":return CYAN
    if n=="texture":return RED if x<32 and y<32 else GREEN if x>=32 and y<32 else YELLOW if x<32 else MAGENTA
    return RED
def expected_chart(n,baked):
    return b"".join(BLACK if not inside(PANEL,x,y) else GREEN if n=="near-occluder" and inside(COVER,x,y)
        else front(n,x,y) if not baked or keep(n,x,y) else BLUE for y in range(64)for x in range(64))
def expected_group(n,baked):
    if n=="request-cap":return image((64,64),[((32 if baked else 24,24,40,40),RED)])
    return image((64,64),[((10 if baked else 4,16,16,48),RED),((24,16,36,48),RED),((44,16,50 if baked else 56,48),RED)])
def compare(n,a,b,group=False):
    f=expected_group if group else expected_chart
    g=GROUPS[n][0]if group else CASES[n]
    need(a==f(n,False) and b==f(n,True),"complete independent exact old/baked source image "+n)
    need(gap(a,b)==g,"independent entire changed mask "+n)
    return {"ordinary":rec(a),"baked":rec(b),"changedPixels":g}
def life_img(resized,selected):
    top,bottom=(9,25)if resized else(24,40)
    return image((65,33)if resized else(64,64),[((10 if selected==0 else 4,top,16,bottom),RED),((24,top,30 if selected==1 else 36,bottom),RED)])
def f32(v):return struct.unpack("<f",struct.pack("<f",v))[0]
def half(v):return struct.unpack("<e",struct.pack("<e",v))[0]
def encode(v):return 12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055
def ideal():
    x0,x1=Fraction(-3,4),Fraction(3,4)
    d=lambda q:1/(Fraction(3,8)-q/6)
    need(d(x0)==2 and d(x1)==4 and d(Fraction(1,4))==3,"independent exact reciprocal perspective endpoints")
    signed=lambda q:d(q)*(q-Fraction(1,2))+Fraction(3,4)
    need(signed(x0)==Fraction(-7,4)and signed(x1)==Fraction(7,4)and signed(Fraction(1,4))==0,"exact world plane at interior cut")
    for x in range(8,56):
        q=u(x)
        need(perspective_distance(x)==Fraction(7,8)*(q-Fraction(1,4))/(Fraction(3,8)-q/6),"exact projective rational identity")
        need(keep("perspective-correct",x,8)==(x>=40),"world-position perspective cut at x40")
    margin=min(abs(perspective_distance(x))for x in range(8,56));need(margin>Fraction(1,25),"independent actual tested center margin >.04")
    affine_wrong=sum((x>=32)!=keep("perspective-correct",x,y)for y in range(8,56)for x in range(8,56));need(affine_wrong==384,"wrong screen-affine vertex-distance interpolation rejected by mask")
    need(sum(keep("diagonal-center",x,y)for y in range(8,56)for x in range(8,56))==1176,"exact declared binary center diagonal; no sample-specific AA")
    need(min(abs(u(x)+v(y)+Fraction(1,64))for y in range(8,56)for x in range(8,56))==Fraction(1,64),"strict diagonal sample center margin")
    for n in ("single-x","single-negative","rotated-world","nonuniform-world","repeated-scaled","bound-endpoints"):
        need(sum(keep(n,x,y)for y in range(8,56)for x in range(8,56))==1152,"fixed high-margin axis mask "+n)
    need(tuple(round(32*(.53125-(1-y/32)))for y in(24,40))==(9,25),"exact odd y projection")
    # Roughness1 GGX with parallel N=L=V and intensity pi: D=1/pi, G=1,
    # F0=.04, diffuse share .96, specular .01. Then represented HDR and sRGB.
    codes=[255*encode(half(f32(.96*a+.01)))for a in(.125,.25,.625)]
    gap_half=min(abs(a-math.floor(a)-.5)for a in codes)
    need(bytes([round(a)for a in codes]+[255])==PBR and gap_half>.40,"independent high-margin PBR palette")
    return {"perspective":{"kept":768,"revealed":1536,"cutX":40,"wrongAffineCutX":32,"wrongAffinePixels":affine_wrong,"minimumIdealCenterDistance":float(margin)},
            "diagonal":{"kept":1176,"revealed":1128,"minimumIdealCenterDistance":1/64},
            "pbr":{"continuousCodes":codes,"rounded":list(PBR),"minimumHalfCodeMargin":gap_half},
            "bounds":{"requests":256,"planes":6,"drawOccurrences":1048576,"vertexOccurrences":1048576,"indexOccurrences":3145728,"uniqueDecodedSourceBytes":16777216,"uniformBytesPerVolume":112,"logicalMaxUniformBytes":28672},
            "scope":"Pure independent rational center mask and HDR16 ideal, not a native observation, antialiasing, depth readback, tolerance or hardware performance claim."}
def official(path):
    data=path.read_bytes();need(rec(data)==INNER,"immutable official r188 tar")
    mods={
      "package/src/materials/Material.js":(44330,"f9693fb139a7bb39b4416818c5c3e3304fb7b8ff47c23434871c2ec1026caf2d"),
      "package/src/math/Plane.js":(10093,"b846007590ab3738b88e8117a0b16da16088dc1227e4368a11f25a19935a2141"),
      "package/src/renderers/shaders/ShaderChunk/clipping_planes_fragment.glsl.js":(1762,"bbe5c1295a292e2312642f92a65945a9708692cfcd00637e67c4260e9fd0513c"),
      "package/src/renderers/shaders/ShaderChunk/clipping_planes_pars_fragment.glsl.js":(150,"8bd64633bda6d1cbabb4e768e9e302a7ce75960306a24f8d634ae8b387bdb21b"),
      "package/src/renderers/shaders/ShaderChunk/clipping_planes_pars_vertex.glsl.js":(96,"30832c3f5e0d4691c76fe183a2e31d3b78fac6fa2b4c8ffb52ace85140919512"),
      "package/src/renderers/shaders/ShaderChunk/clipping_planes_vertex.glsl.js":(102,"b7fe83c2a20b5d82d1cb1d95340c1d7cf93691beb8dcd258c29e5e83a30032b6"),
      "package/src/renderers/webgl/WebGLClipping.js":(3372,"5728f4ee3f35167e7b258e1519bff7f7a43f219c53760fedb113164310639d7d"),
      "package/src/renderers/common/ClippingContext.js":(6075,"0ae08eb76232e528a6a9039a62bd72a8b86e92d860c3a750266fa18a091832e1"),
      "package/src/nodes/accessors/ClippingNode.js":(6852,"dd7e55be6293fd80f90ca84b4597ee1006c313bb70d311985e16b526799ab532"),
      "package/src/objects/ClippingGroup.js":(1336,"c4ae22ada9075cd8913bd5364214d5bc68780b431f59d489cc0344feaeff85cb"),
    }
    pins={}
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:gz")as t:
        p=strict(t.extractfile("package/package.json").read());need(p["name"]=="three"and p["version"]=="0.188.0","official version")
        for n,(size,sha)in mods.items():
            m=t.getmember(n);need(m.isfile(),"ordinary original source module");b=t.extractfile(m).read();need(rec(b)=={"bytes":size,"sha256":sha},"exact official source "+n);s=b.decode()
            if n.endswith("Material.js"):need(all(x in s for x in("this.clippingPlanes = null;","this.clipIntersection = false;","this.clipShadows = false;")),"explicit material controls")
            elif n.endswith("Plane.js"):need(all(x in s for x in("distanceToPoint( point )","applyMatrix4( matrix, optionalNormalMatrix )")),"world plane comparator")
            elif n.endswith("clipping_planes_fragment.glsl.js"):
                need(all(x in s for x in("#ifdef ALPHA_TO_COVERAGE","if ( dot( vClipPosition, plane.xyz ) > plane.w ) discard;","clipped = ( dot( vClipPosition, plane.xyz ) > plane.w ) && clipped;","if ( clipped ) discard;")),"binary All/Any and distinct alpha coverage semantics")
            elif n.endswith("clipping_planes_pars_fragment.glsl.js"):need("uniform vec4 clippingPlanes[ NUM_CLIPPING_PLANES ];"in s and "varying vec3 vClipPosition;"in s,"literal plane array")
            elif n.endswith("clipping_planes_pars_vertex.glsl.js"):need("varying vec3 vClipPosition;"in s,"literal vertex varying")
            elif n.endswith("clipping_planes_vertex.glsl.js"):need("vClipPosition = - mvPosition.xyz;"in s,"actual view-space sign")
            elif n.endswith("WebGLClipping.js"):need("this.numIntersection = clipIntersection ? this.numPlanes : 0;"in s and "applyMatrix4( viewMatrix, viewNormalMatrix )"in s,"actual view transform + per material intersection")
            elif n.endswith("ClippingContext.js"):need("this.intersectionPlanes = Array.from( parentContext.intersectionPlanes );"in s and "this.unionPlanes = Array.from( parentContext.unionPlanes );"in s,"separate hierarchy not claimed")
            elif n.endswith("ClippingNode.js"):need(all(x in s for x in("setupDefault( intersectionPlanes, unionPlanes )","setupHardwareClipping( unionPlanes, builder )","setupAlphaToCoverage( intersectionPlanes, unionPlanes )")),"separate WebGPU paths not claimed")
            elif n.endswith("ClippingGroup.js"):need("this.clippingPlanes = [];"in s and "this.clipIntersection = false;"in s,"separate clipping group not claimed")
            else:raise AssertionError("unexpected source module")
            pins[n]=rec(b)
    return {"tar":rec(data),"modules":pins,"scope":"official r188 ordinary binary local halfspace All/Any behavior only, not whole renderer or WebGPU hierarchy/AA parity"}
def compiler(a,desired):
    ex=0 if desired else 101;need(a.compile_exit.read_bytes()==f"{ex}\n".encode(),"actual compile exit")
    raw=a.compile_log.read_bytes();finished=[];errors=[];targets=[]
    for l in raw.decode().splitlines():
        if not l.startswith("{"):continue
        q=strict(l)
        if q.get("reason")=="build-finished":finished.append(q["success"])
        if q.get("reason")=="compiler-artifact"and q["target"]["name"]=="r98_gpu_world_clip_api":targets.append(q)
        if q.get("reason")=="compiler-message"and q["message"]["level"]=="error":
            m=q["message"];code0=m.get("code");errors.append((code0["code"]if code0 else None,m["message"],[s for s in m["spans"]if s["is_primary"]]))
    need(finished==[desired],"actual Cargo terminal")
    if desired:
        need(not errors and len(targets)==1 and targets[0]["target"]["kind"]==["test"]and targets[0]["target"]["src_path"].endswith("/tests/r98_gpu_world_clip_api.rs")and targets[0]["executable"]is None,"actual compile-only desired signature")
    else:
        need(not targets and sorted(e[0]for e in errors)==["E0432","E0599"],"only genuine absent API")
        for c,msg,sp in errors:
            need(sp and all(s["file_name"].endswith("tests/r98_gpu_world_clip_api.rs")and s["line_start"]==(4 if c=="E0432"else 13)for s in sp),"literal primary spans")
            need(all(n in msg for n in (("GpuClipKeep","GpuDrawClipVolume","GpuWorldClipPlane","GpuWorldClipVolumeError")if c=="E0432"else("render_with_world_clip_volumes",))),"literal missing API names")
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
    test="r98_gpu_world_clip_"+("desired"if desired else"legacy")
    need(a.runtime_exit.read_bytes()==b"0\n"and re.findall(r"(?m)^running (\d+) tests?\s*$",text)==["1"]and re.findall(r"(?m)^test (.+) \.\.\. ok$",text)==[test]and text.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"exact one selected actual runtime")
    def adapter(mode,samples):
        marks.append(f"R98_ADAPTER mode={mode} samples={samples} info={ADAPTER}")
        l=[s for s in lines if s.startswith("R98_LIMITS mode="+mode+" ")];need(len(l)==1,"one device limits row")
        m=re.fullmatch(r"R98_LIMITS mode="+mode+r" groups=(\d+) bindings=(\d+) textures=(\d+) samplers=(\d+) uniforms=(\d+) storage=(\d+) uniform_bytes=(\d+) buffer_bytes=(\d+) max_dimension=(\d+)",l[0]);need(m is not None,"actual device limits grammar")
        n=list(map(int,m.groups()));need(all(x>0 for x in n),"positive actual limits")
        if mode!="tier1":need(all(x>=y for x,y in zip(n,(4,11,8,7,4,4,256,256,2049),strict=True)),"actual Full profile limits")
        limits[mode]=dict(zip(("groups","bindings","textures","samplers","uniforms","storage","uniformBytes","bufferBytes","maxDimension"),n,strict=True));marks.append(l[0])
    def cal(mode):
        expected=image((64,64),[((8,16,20,48),RED),((20,16,32,48),GREEN),((32,16,44,48),BLUE),((44,16,56,48),bytes([255]*4))])
        need(take(mode,"calibration","ordinary")==take(mode,"calibration","ordinary-repeat")==expected,"actual exact extrema nonblank calibration")
        marks.append(f"R98_CALIBRATION mode={mode} extrema=true nonblank=true")
    def empty(mode):
        x=take(mode,"empty","ordinary");need(x==take(mode,"empty","ordinary-repeat")==image((64,64),[(PANEL,RED)]),"actual nonblank ordinary empty")
        if desired:need(take(mode,"empty","delegated")==x,"explicit empty exact")
        marks.append(f"R98_EMPTY mode={mode} actual_empty={flag} ordinary_exact=true")
    def deny(mode,n,e,o,v):
        if n=="consumed-backend":marks.append(f"R98_BACKEND mode={mode} real_callback=true consumed_once=true")
        sz=deny_bytes(n);sent=(MAGENTA if n=="msaa-target"else SENTINEL)*(sz//4)
        need(take(mode,n,"deny-before")==take(mode,n,"deny-after")==sent,"complete immutable caller sentinel "+n)
        marks.append(f"R98_DENIAL mode={mode} name={n} expected={e} ordinal={o} element={v} observed={e if desired else 'not-called'} bytes={sz} unchanged=true")
        if n=="late-invalid-plane":
            need(take(mode,"late-return","ordinary")==take(mode,"late-return","ordinary-repeat")==expected_chart("single-x",False),"same original caller target returns to ordinary after late atomic denial")
            if desired:need(take(mode,"late-return","mapped")==expected_chart("single-x",True),"actual selected after late atomic denial")
            marks.append(f"R98_LATE_RETURN mode={mode} actual_mapped={flag} original_target=true no_clear=true")
    def life(mode):
        x=take(mode,"life","ordinary");b=take(mode,"life","a-baked");c=take(mode,"life","b-baked")
        need(x==life_img(False,None) and b==life_img(False,0)and c==life_img(False,1)and gap(x,b)==gap(x,c)==96 and gap(b,c)==192,"whole independent A/B selected geometry")
        if desired:need(take(mode,"life","a-mapped")==take(mode,"life","a-returned")==b and take(mode,"life","b-mapped")==c,"actual ABA")
        need(take(mode,"life","ordinary-interlude")==take(mode,"life","ordinary-after-clear")==x,"ordinary interlude/clear exact")
        if desired:need(take(mode,"life","a-after-clear")==b,"actual clear and rebind")
        ro=take(mode,"life","resize-ordinary");rb=take(mode,"life","resize-baked")
        need(ro==life_img(True,None)and rb==life_img(True,0)and gap(ro,rb)==96,"complete independently projected odd-size evidence")
        if desired:need(take(mode,"life","resize-mapped")==rb,"full same-profile odd-size selected")
        need(take(mode,"life","resize-return")==x,"return ordinary")
        marks.append(f"R98_LIFECYCLE mode={mode} actual_mapped={flag} aba=true clear=true resize=65x33 exact=true")
    for mode,samples in(("full1",1),("full4",4)):
        adapter(mode,samples);cal(mode);summary[mode]={}
        for n,g in CASES.items():
            x=take(mode,n,"ordinary");y=take(mode,n,"baked");need(take(mode,n,"ordinary-repeat")==x,"ordinary exact repeat")
            summary[mode][n]=compare(n,x,y)
            if desired:need(take(mode,n,"mapped")==take(mode,n,"mapped-repeat")==take(mode,n,"mapped-reversed")==y,"actual full selected same-host independent baked and plane order "+n)
            marks.append(f"R98_CHART mode={mode} name={n} gap={g} actual_mapped={flag} exact=true")
        for n,(g,requests,spans,tex)in GROUPS.items():
            x=take(mode,n,"ordinary");y=take(mode,n,"baked");need(take(mode,n,"ordinary-repeat")==x,"group ordinary exact repeat")
            summary[mode][n]=compare(n,x,y,True)
            if desired:need(take(mode,n,"mapped")==take(mode,n,"mapped-repeat")==take(mode,n,"mapped-reversed")==y,"actual grouped/reversed independent whole "+n)
            marks.append(f"R98_GROUP mode={mode} name={n} gap={g} requests={requests} actual_mapped={flag} old_draws=1 mapped_draws={spans if desired else 0} cold_mesh=1 cold_texture={tex} warm_uploads=0 immutable=true")
        life(mode);empty(mode);deny(mode,"msaa-target","InvalidTarget","none","none")
        for n,e,o,v in DENIALS:deny(mode,n,e,o,v)
        need(take(mode,"recovery","ordinary")==expected_chart("single-x",False)and take(mode,"recovery","baked")==expected_chart("single-x",True),"immediate ordinary and independent baked recovery")
        if desired:need(take(mode,"recovery","mapped")==expected_chart("single-x",True),"first actual selected retry after consumed fault")
        marks.append(f"R98_RECOVERY mode={mode} actual_mapped={flag} no_clear=true")
        marks.append(f"R98_PROFILE mode={mode} actual_mapped={flag} charts=22 intended=19 healthy=3 groups=2 denials=64")
    adapter("tier1",1);empty("tier1");deny("tier1","tier1","UnsupportedTier","none","none")
    marks.append(f"R98_TERMINAL actual_mapped={flag} charts=44 intended=38 healthy=6 groups=4 denials=129")
    need([l for l in lines if l.startswith("R98_")]==marks and len(marks)==199,"complete exact ordered actual markers; no reference mismatch row")
    count=597 if desired else 436;total=sum(v["bytes"]for v in allraw.values())
    extra=4*(deny_bytes("target-budget")-BYTES)+4*(deny_bytes("array-target")-BYTES)+4*(deny_bytes("mip-target")-BYTES)
    expected_bytes=count*BYTES+extra+(6 if desired else 4)*(65*33*4-BYTES)
    need(set(allraw)=={p.relative_to(root).as_posix()for p in root.rglob("*")if p.is_file()}and len(allraw)==count and total==expected_bytes,"every raw exact inventory and represented byte total")
    comp=compiler(a,desired);off=official(a.official_tar);prior=None
    if desired:
        need(a.prior is not None,"require genuine old actual original");b=a.prior.read_bytes();p=strict(b);raw=p["raw"]
        need(p["schema"]=="tria-r98-native-gpu-world-clip-actual-v1"and p["phase"]=="old"and p["adapter"]==ADAPTER and p["official"]==off and p["compile"]["exit"]==101 and p["runtime"]["exit"]==0 and p["actualTypedDenials"]==0 and p["oldNoCallPairs"]==129 and p["summary"]==summary and p["deviceLimits"]==limits and len(raw)==436 and all(allraw.get(k)==v for k,v in raw.items())and len(set(allraw)-set(raw))==161,"literal complete genuine old raw subset and161 new; no tolerance")
        need(p["orderedMarkers"]==[l.replace("actual_mapped=true","actual_mapped=false").replace("actual_empty=true","actual_empty=false").replace(re.search(r"observed=([^ ]+)",l).group(0),"observed=not-called") if l.startswith("R98_DENIAL ") else l.replace("actual_mapped=true","actual_mapped=false").replace("actual_empty=true","actual_empty=false").replace("mapped_draws=3","mapped_draws=0").replace("mapped_draws=1","mapped_draws=0")for l in marks],"literal marker projection old vs desired")
        prior={"receipt":rec(b),"literalOldRaw":436,"newActualRaw":161}
    else:need(a.prior is None,"old no desired input")
    return {"schema":"tria-r98-native-gpu-world-clip-actual-v1","phase":a.phase,"adapter":ADAPTER,"deviceLimits":limits,"official":off,"compile":comp,"runtime":{"exit":0,"log":rec(log)},"raw":allraw,"completeRawMembers":count,"completeRawBytes":total,"oldGapCharts":38,"healthyCharts":6,"actualTypedDenials":129 if desired else 0,"oldNoCallPairs":0 if desired else 129,"orderedMarkers":marks,"summary":summary,"prior":prior,"independentPureIdeal":ideal(),"scope":"native software Vulkan Full1/4 static opaque binary center world-space sections All/Any, old ordinary unclipped proof; not physical GPU, antialiasing, raw depth readback or complete Three.js rendering parity"}
def self_test():
    need(len(CASES)==22 and sum(v>0 for v in CASES.values())==19 and len(DENIALS)==63 and len(GROUPS)==2,"frozen chart/group/denial inventory")
    need((2+22*3+2*3+8+2+64*2+2+2)*2+4==436 and (2+22*6+2*6+13+3+64*2+3+3)*2+5==597,"raw exact inventory")
    need((2+1+22+2+1+1+64+1+1+1+1)*2+5==199,"marker inventory")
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
    need(bad==26,"26 distinct pure malformed controls")
    need(gap(life_img(False,None),life_img(False,0))==96 and gap(life_img(True,None),life_img(True,0))==96,"exact analytic odd and even geometry")
    print("R98_GPU_WORLD_CLIP_PURE_PASS charts=22 denials=64+Tier1 raw_old=436 raw_desired=597 markers=199 negative=26 actual_runtime=false")
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--phase",choices=("old","corrected"))
    for k in("raw","compile-log","compile-exit","runtime-log","runtime-exit","official-tar","prior"):p.add_argument("--"+k,type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    need(a.phase is not None and all(getattr(a,k)is not None for k in("raw","compile_log","compile_exit","runtime_log","runtime_exit","official_tar")),"actual evidence paths")
    print(json.dumps(verify(a),sort_keys=True,indent=2))
if __name__=="__main__":main()
