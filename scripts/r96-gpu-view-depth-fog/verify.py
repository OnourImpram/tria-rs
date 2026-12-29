#!/usr/bin/env python3
"""Frozen R96 native view-depth fog guard: independent whole images and genuine old/desired proof."""
import argparse,hashlib,io,json,math,re,struct,tarfile
from pathlib import Path
ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
INNER={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
BYTES=64*64*4
BLACK=bytes([0,0,0,255]);MAGENTA=bytes([255,0,255,255]);SENTINEL=bytes([17,83,149,211])
WHITE=bytes([255]*4);A=bytes([137,187,225,255])
CELLS=((16,16,32,32),(32,16,48,32),(16,32,32,48),(32,32,48,48))
OFFSET=((0,16,16,32),(24,16,40,32),(0,32,16,48),(24,32,40,48))
GROUP=tuple((8+14*i,16,20+14*i,48)for i in range(4))
SLOPE=tuple((x,16,x+1,48)for x in range(24,40))
CASES={"smooth-quarter":1024,"smooth-five-eighths":1024,"smooth-endpoints":512,"exp2-depths":1024,"zero-density":0,"negative-zero-density":0,"legacy-unlit":1024,"radial-replaced":1024,"zero-replace":1024,"perspective-depths":1024,"rotated-camera":1024,"perspective-slope":512,"lit-standard":1024,"lit-neutral":0,"hdr-mid":1024,"occluder":512}
GROUPS={"original-ordinals":(1152,3),"unbound-radial":(512,2),"request-cap":(256,256)}
MAX_ORD="18446744073709551615"
DENIALS=[
 ("ordinal","InvalidDraw",MAX_ORD,"none"),("duplicate","DuplicateDraw","0","none"),("hidden","InvalidDraw","0","none"),("empty-draw","InvalidDraw","0","none"),
 *[(n,"InvalidColor","0","none")for n in("color-nan","color-high","color-negative")],
 *[(n,"InvalidRange","0","none")for n in("range-negative","range-equal","range-inverted","range-narrow","range-inf")],
 *[(n,"InvalidDensity","0","none")for n in("density-negative","density-inf")],
 *[(n,"InvalidDepth","0","0")for n in("behind","near-cross","far-cross")],("unreferenced-depth","InvalidDepth","0","4"),
 *[(n,"UnsupportedSurface","0","none")for n in("negative-model","uncertain-model","world-domain","primary-domain","ordinary-dummy-transform","normal-zero","roughness-low","blend","mask","double-sided","selected","caster","posed","competing-lobe","normal-map","vertex-alpha","view-mode","legacy-ior")],
 *[(n,"UnsupportedProfile","none","none")for n in("ambient","ibl","local-light","radiance-budget","legacy-fog-bound","bloom","jitter","camera-incoherent")],
 *[(n,"ResourceBudget","none","none")for n in("request-budget","vertex-budget","index-budget")],
 ("late-invalid-draw","InvalidDraw",MAX_ORD,"none"),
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
def pix(b,x,y,w=64):
    i=4*(y*w+x);return b[i:i+4]
def colors(b,rects):return [list(pix(b,(l+r)//2,(t+bt)//2))for l,t,r,bt in rects]
def image(rects,sw):
    b=bytearray(BLACK*4096)
    need(len(rects)==len(sw),"complete rectangle colors")
    for (l,t,r,bt),p in zip(rects,sw,strict=True):
        for y in range(t,bt):b[4*(y*64+l):4*(y*64+r)]=p*(r-l)
    return bytes(b)
def gap(a,b):
    need(len(a)==len(b)and len(a)%4==0,"equal whole RGBA")
    return sum(i!=j for i,j in zip(struct.iter_unpack("4B",a),struct.iter_unpack("4B",b),strict=True))
def gray(v):return bytes([v,v,v,255])
def f32(v):return struct.unpack("<f",struct.pack("<f",v))[0]
def half(v):return struct.unpack("<e",struct.pack("<e",v))[0]
def encode(v):return 12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055
def decode(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
def smooth(d,a,b):
    q=max(0,min(1,(d-a)/(b-a)));return q*q*(3-2*q)
def exp2(d,k):return 1-math.exp(-(d*k)**2)
def projected_code(x):return encode(half(f32(x)))*255
def channel(c,fc,k):return projected_code(decode((1-k)*encode(f32(c))+k*encode(f32(fc))))
def scalar(color,fog,f):return tuple(channel(c,q,f)for c,q in zip(color,fog,strict=True))
def code(c):return bytes([min(255,round(v))for v in c]+[255])
def slope_d(x):return 2/(1-1.25*x)
def ideal():
    # Exact independent f64 x_ndc, plane/ray depth, f16 and sRGB transfer.
    xs=[2*(i+.5)/64-1 for i in range(24,40)];lo=slope_d(-.25);hi=slope_d(.25)
    ff=lambda d:smooth(d,.1875,3.9375)
    ideal=[channel(0,1,ff(slope_d(x)))for x in xs];good=list(map(round,ideal))
    affine=[round(channel(0,1,ff(lo+(hi-lo)*(x+.25)/.5)))for x in xs]
    vertex=[round(channel(0,1,ff(lo)+(ff(hi)-ff(lo))*(x+.25)/.5))for x in xs]
    def perspective_factor(x):
        a=(1-(x+.25)/.5)/lo;b=((x+.25)/.5)/hi
        return (a*ff(lo)+b*ff(hi))/(a+b)
    wrong_p=[round(channel(0,1,perspective_factor(x)))for x in xs]
    margin=min(abs(v-math.floor(v)-.5)for v in ideal)
    need(good==[76,81,86,91,97,103,110,117,125,134,143,153,164,176,188,201]and margin>.21,"frozen slope whole16 columns independent high margin")
    need([max(abs(a-b)for a,b in zip(good,w,strict=True))for w in(affine,vertex,wrong_p)]==[23,20,3],"three wrong interpolation hypotheses")
    # The independently chosen positive Exp2 sample moved off a byte
    # boundary after the original software actual rejected the frozen chart.
    exp2_depths=(1.375,2.0,3.0,2.0)
    exp2_ideal=[channel(0,1,exp2(d,.5))for d in exp2_depths]
    exp2_codes=list(map(round,exp2_ideal))
    exp2_margin=min(abs(v-math.floor(v)-.5)for v in exp2_ideal)
    need(exp2_codes==[96,161,228,161]and exp2_margin>.29,"independent high-margin Exp2 four complete panels")
    direct=(.96*.25+.01,.96*.5+.01,.96*.75+.01)
    need(code(tuple(projected_code(f32(v))for v in direct))==bytes([137,186,222,255]),"independent normal-incidence existing GGX+diffuse")
    lit=scalar(direct,(0,.5,1),smooth(2.0625,1,3));hdr=scalar((2,.5,.25),(.75,.25,.5),.5)
    need(code(lit)==bytes([62,187,240,255])and code(hdr)==bytes([255,162,162,255]),"independent lit and continuous HDR-domain blend")
    need(code(tuple(projected_code((a+b)/2)for a,b in zip((2,.5,.25),(.75,.25,.5),strict=True)))==bytes([255,165,165,255]),"wrong linear mix differs")
    need(code(tuple(255*(min(1,encode(a))+encode(b))/2 for a,b in zip((2,.5,.25),(.75,.25,.5),strict=True)))==bytes([240,162,162,255]),"wrong preclamp differs")
    # All authored fractional transfer witnesses are inventoried independently.
    # The known actual .5 calibration is deliberately not guessed from the ideal
    # integer conversion. These margins do not assert a universal backend bound.
    def margins(v):return [abs(x-math.floor(x)-.5)if 0<x<255 else .5 for x in v]
    base=(.25,.5,.75);zero=(0,0,0);white=(1,1,1)
    group_a=scalar(base,white,smooth(2,1.5,3.5))
    group_d=scalar(base,(1,0,0),exp2(2,.25))
    candidates=[]
    for i in range(8,25):
        d=i/32;v=scalar(base,zero,exp2(2,d))
        candidates.append((d,v,min(margins(v))))
    # Nearest dyadic to the prior .5 density; deterministic lower tie break;
    # independently require the complete RGB vector to clear .35 code margin.
    selected=min((row for row in candidates if row[2]>.35),key=lambda row:(abs(row[0]-.5),row[0]))
    gden,group_c,gmargin=selected
    need(gden==.375 and code(group_c)==bytes([78,107,128,255])and gmargin>.35,"group-C independent nearest high-margin dyadic profile")
    need([code(group_a),A,code(group_c),code(group_d)]==GROUP_BAKED,"all independent ordinal-group colors and distinct profiles")
    palette={
      "calibration":[projected_code(v)for v in(0,.25,.5,.75,1)],
      "quarter":scalar(zero,white,smooth(1.5,1,3)),
      "fiveEighths":scalar(zero,white,smooth(2.25,1,3)),
      "endpoints":[channel(0,1,smooth(d,1,3))for d in(.75,1,3,3.5)],
      "exp2":exp2_ideal,
      "neutralSource":[projected_code(v)for v in base],
      "legacyUnlit":scalar(base,white,smooth(2.25,1,3)),
      "radialReplacement":scalar(white,zero,smooth(2.25,1,3)),
      "slope":ideal,
      "litOrdinary":[projected_code(f32(v))for v in direct],
      "litStandard":lit,
      "hdrOrdinary":[projected_code(v)for v in(2,.5,.25)],
      "hdrMid":hdr,
      "groupA":group_a,"groupC":group_c,"groupD":group_d,
      "lifeB":scalar(zero,(1,0,0),smooth(2.25,1,3)),
      "oldRadialProbes":[projected_code(1-math.sqrt((2*(x+.5)/64-1)**2+(1-2*(y+.5)/64)**2+2.25**2)/4)for x,y in((8,24),(32,24),(2,20),(38,20))],
    }
    return {"slope":good,"slopeMargin":margin,"completeAnalyticPalette":{n:{"codeValues":list(v),"minimumMargin":min(margins(v))}for n,v in palette.items()},"groupDensitySelection":{"candidateGrid":"8/32..24/32, nearest .5 then lower tie, all RGB margins >.35","density":gden,"values":list(group_c),"margin":gmargin,"allCandidates":[{"density":d,"values":list(v),"minimumMargin":m}for d,v,m in candidates]},"screenAffineDepth":affine,"screenAffineVertexFog":vertex,"perspectiveVertexFog":wrong_p,"lit":list(code(lit)),"hdr":list(code(hdr)),"exp2Depths":list(exp2_depths),"exp2Codes":exp2_codes,"exp2Margin":exp2_margin,"scope":"pure diagnostic, not a native result or tolerance"}
SLOPE_CODES=[76,81,86,91,97,103,110,117,125,134,143,153,164,176,188,201]
BAKED={
    "smooth-quarter":[gray(40)]*4,"smooth-five-eighths":[gray(174)]*4,
    "smooth-endpoints":[BLACK,BLACK,WHITE,WHITE],"exp2-depths":[gray(96),gray(161),gray(228),gray(161)],
    "zero-density":[A]*4,"negative-zero-density":[A]*4,"legacy-unlit":[bytes([218,234,245,255])]*4,
    "radial-replaced":[gray(81)]*4,"zero-replace":[WHITE]*4,
    "perspective-depths":[gray(40),gray(174),gray(40),gray(174)],"rotated-camera":[gray(174)]*4,
    "perspective-slope":[gray(v)for v in SLOPE_CODES],
    "lit-standard":[bytes([62,187,240,255])]*4,"lit-neutral":[bytes([137,186,222,255])]*4,
    "hdr-mid":[bytes([255,162,162,255])]*4,"occluder":[MAGENTA,MAGENTA,gray(174),gray(174)]
}
GROUP_BAKED=[bytes([155,198,229,255]),A,bytes([78,107,128,255]),bytes([163,146,175,255])]
OLD={n:[BLACK]*4 for n in CASES}
for n in("zero-density","negative-zero-density","legacy-unlit"):OLD[n]=[A]*4
for n in("lit-standard","lit-neutral"):OLD[n]=[bytes([137,186,222,255])]*4
OLD["hdr-mid"]=[bytes([255,187,137,255])]*4;OLD["occluder"]=[MAGENTA,MAGENTA,BLACK,BLACK]
def radial_raw(p):
    # Ordinary old radial formula is not the selected equation. Record complete
    # old raw, use strict independent high-margin probes and geometric masks.
    for y in range(64):
        for x in range(64):
            q=pix(p,x,y);inside=any(l<=x<r and t<=y<bt for l,t,r,bt in OFFSET)
            need((q[0]==q[1]==q[2] and 140<q[0]<190 and q[3]==255)if inside else q==BLACK,"complete old radial geometry/positive opaque grayscale")
    for x,y,v in((8,24,171),(32,24,176),(2,20,167),(38,20,175)):
        need(pix(p,x,y)==gray(v),"independent high-margin old radial probe")
    need(pix(p,8,24)[0]<pix(p,32,24)[0],"old equal-depth off-axis radial difference")
def chart(name,a,b):
    r=SLOPE if name=="perspective-slope"else OFFSET if name in("radial-replaced","zero-replace")else CELLS
    need(b==image(r,BAKED[name]),"independent complete baked chart "+name)
    if name in("radial-replaced","zero-replace"):radial_raw(a)
    elif name=="perspective-slope":need(a==BLACK*4096,"old Unlit no fog slope")
    else:need(a==image(r,OLD[name]),"complete ordinary chart "+name)
    need(gap(a,b)==CASES[name],"actual old gap "+name)
    return {"ordinary":rec(a),"baked":rec(b),"oldCenters":colors(a,r),"bakedCenters":colors(b,r),"gap":CASES[name]}
def group(name,a,b):
    if name=="original-ordinals":
        need(a==image(GROUP,[A]*4)and b==image(GROUP,GROUP_BAKED),"original ordinals/group profiles/unbound")
    elif name=="request-cap":
        need(a==BLACK*4096 and b==image([CELLS[0]],[gray(40)]),"request-cap whole image")
    elif name=="unbound-radial":
        radial_raw(a)
        want=bytearray(a)
        for l,t,r,bt in OFFSET[:2]:
            for y in range(t,bt):want[4*(y*64+l):4*(y*64+r)]=gray(81)*(r-l)
        need(b==bytes(want),"complete selected replacement with literal unbound radial")
    else:raise AssertionError("unknown group")
    need(gap(a,b)==GROUPS[name][0],"whole group gap")
    return {"ordinary":rec(a),"baked":rec(b),"gap":GROUPS[name][0]}
def official(path):
    data=path.read_bytes();need(rec(data)==INNER,"exact shared official r188 tar")
    mods={
      "package/src/renderers/shaders/ShaderChunk/fog_vertex.glsl.js":(83,"8d7433a889503ceee56f505e4642f570ce079cb187c13ba545e28fe17476a9b8"),
      "package/src/renderers/shaders/ShaderChunk/fog_fragment.glsl.js":(303,"611d35fe58f82cd1ba3f85da61206351b6fb7be95a100fbb7b3800018072309a"),
      "package/src/renderers/shaders/ShaderLib/meshbasic.glsl.js":(2720,"da0944dc1e73d0d77a5cde9b93f7d1bdc5c1e825e28e8c582ab1f06692992495"),
      "package/src/renderers/shaders/ShaderLib/meshphysical.glsl.js":(5491,"f562d3e6cf8b9ea69b0302a6be8af54a70afa890a6bca9a44673844df37d3777"),
      "package/src/renderers/webgl/WebGLMaterials.js":(14600,"149021273d1557a9dd672add990647609ec3fab5d302e752629f3f309a06daae"),
      "package/src/renderers/shaders/UniformsUtils.js":(2980,"2f5bb9c21190ba37cd5d80d9eb8501e4ff06ac91e678dc7d59dcc80f6b53011e"),
    }
    pins={}
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:gz") as t:
        p=strict(t.extractfile("package/package.json").read());need(p["name"]=="three"and p["version"]=="0.188.0","official version")
        for n,(size,sha)in mods.items():
            m=t.getmember(n);need(m.isfile(),"ordinary original module");b=t.extractfile(m).read();need(rec(b)=={"bytes":size,"sha256":sha},"literal official source "+n);s=b.decode()
            if n.endswith("fog_vertex.glsl.js"):need("vFogDepth = - mvPosition.z;"in s,"official positive view depth")
            elif n.endswith("fog_fragment.glsl.js"):need(all(x in s for x in("1.0 - exp( - fogDensity * fogDensity * vFogDepth * vFogDepth )","smoothstep( fogNear, fogFar, vFogDepth )","gl_FragColor.rgb = mix( gl_FragColor.rgb, fogColor, fogFactor )")),"official depth fog equations")
            elif "/ShaderLib/"in n:need("#include <fog_vertex>"in s and s.index("#include <tonemapping_fragment>")<s.index("#include <colorspace_fragment>")<s.index("#include <fog_fragment>"),"official fog after colorspace")
            elif n.endswith("UniformsUtils.js"):need(all(x in s for x in("function getUnlitUniformColorSpace( renderer )","if ( currentRenderTarget === null )","return renderer.outputColorSpace;","return currentRenderTarget.texture.colorSpace;","return ColorManagement.workingColorSpace;")),"official default drawing-buffer versus target color space")
            else:need("fog.color.getRGB( uniforms.fogColor.value, getUnlitUniformColorSpace( renderer ) )"in s,"official output-space fog color")
            pins[n]=rec(b)
    return {"tar":rec(data),"modules":pins,"scope":"official r188 default sRGB view-depth RGB convention only; native Tria direct shader, HDR16 and software sample coverage"}
def compiler(a,desired):
    ex=0 if desired else 101;need(a.compile_exit.read_bytes()==f"{ex}\n".encode(),"actual compile exit")
    raw=a.compile_log.read_bytes();finished=[];errors=[];targets=[]
    for l in raw.decode().splitlines():
        if not l.startswith("{"):continue
        q=strict(l)
        if q.get("reason")=="build-finished":finished.append(q["success"])
        if q.get("reason")=="compiler-artifact"and q["target"]["name"]=="r96_gpu_view_depth_fog_api":targets.append(q)
        if q.get("reason")=="compiler-message"and q["message"]["level"]=="error":
            m=q["message"];code=m.get("code");errors.append((code["code"]if code else None,m["message"],[s for s in m["spans"]if s["is_primary"]]))
    need(finished==[desired],"actual Cargo build-finished")
    if desired:
        need(not errors and len(targets)==1 and targets[0]["target"]["kind"]==["test"]and targets[0]["target"]["src_path"].endswith("/tests/r96_gpu_view_depth_fog_api.rs")and targets[0]["executable"]is None,"actual compile-only desired API")
    else:
        need(not targets and sorted(e[0]for e in errors)==["E0432","E0599"],"only genuine absent API")
        for code,msg,sp in errors:
            need(sp and all(s["file_name"].endswith("tests/r96_gpu_view_depth_fog_api.rs")and s["line_start"]==(4 if code=="E0432"else 12)for s in sp),"literal primary spans")
            need(all(n in msg for n in (("GpuDrawViewDepthFog","GpuViewDepthFogError","GpuViewDepthFogProfile")if code=="E0432"else("render_with_view_depth_fog",))),"literal missing API names")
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
        need(k not in allraw and p.is_file()and not p.is_symlink()and p.resolve()==p,"unique ordinary raw "+k)
        b=p.read_bytes();need(len(b)==raw_size(n,r),"complete raw "+k);allraw[k]=rec(b);return b
    log=a.runtime_log.read_bytes();text=log.decode();lines=text.splitlines()
    test="r96_gpu_view_depth_fog_"+("desired"if desired else"legacy")
    need(a.runtime_exit.read_bytes()==b"0\n"and re.findall(r"(?m)^running (\d+) tests?\s*$",text)==["1"]and re.findall(r"(?m)^test (.+) \.\.\. ok$",text)==[test]and text.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"exact one selected actual runtime")
    def adapter(mode,samples):
        marks.append(f"R96_ADAPTER mode={mode} samples={samples} info={ADAPTER}")
        l=[s for s in lines if s.startswith("R96_LIMITS mode="+mode+" ")];need(len(l)==1,"one device limits row")
        m=re.fullmatch(r"R96_LIMITS mode="+mode+r" groups=(\d+) bindings=(\d+) textures=(\d+) samplers=(\d+) uniforms=(\d+) storage=(\d+) uniform_bytes=(\d+) buffer_bytes=(\d+) max_dimension=(\d+)",l[0]);need(m is not None,"device limits grammar")
        n=list(map(int,m.groups()));need(all(x>0 for x in n),"positive actual limits")
        if mode!="tier1":need(all(x>=y for x,y in zip(n,(4,11,8,7,4,4,32,32,2049),strict=True)),"actual Full relative profile")
        limits[mode]=dict(zip(("groups","bindings","textures","samplers","uniforms","storage","uniformBytes","bufferBytes","maxDimension"),n,strict=True));marks.append(l[0])
    def cal(mode):
        rects=[(x,0,y,64)for x,y in((0,12),(12,24),(24,36),(36,48),(48,64))]
        need(take(mode,"calibration","flat")==take(mode,"calibration","repeat")==image(rects,[gray(v)for v in (0,137,187,225,255)]),"actual software transfer, exact known calibration")
        marks.append(f"R96_CALIBRATION mode={mode} codes=0,137,187,225,255 ideal_mid=188 exact=true")
    def empty(mode):
        a=take(mode,"empty","ordinary");need(a==take(mode,"empty","ordinary-repeat")==image(CELLS,[A]*4),"actual nonblank ordinary empty control")
        if desired:need(take(mode,"empty","delegated")==a,"explicit empty ordinary exact")
        marks.append(f"R96_EMPTY mode={mode} actual_empty={flag} ordinary_exact=true")
    def deny(mode,n,e,o,v):
        if n=="consumed-backend":marks.append(f"R96_BACKEND mode={mode} real_callback=true consumed_once=true")
        sz=deny_bytes(n);sent=(MAGENTA if n=="msaa-target"else SENTINEL)*(sz//4)
        need(take(mode,n,"deny-before")==take(mode,n,"deny-after")==sent,"complete unchanged caller sentinel "+n)
        marks.append(f"R96_DENIAL mode={mode} name={n} expected={e} ordinal={o} vertex={v} observed={e if desired else 'not-called'} bytes={sz} unchanged=true")
    def life(mode):
        a=take(mode,"life","ordinary");b=take(mode,"life","a-baked");c=take(mode,"life","b-baked")
        need(a==BLACK*4096 and b==image(CELLS,[gray(174)]*4)and c==image(CELLS,[bytes([174,0,0,255])]*4),"complete actual A/B independent fog profiles")
        if desired:need(take(mode,"life","a-mapped")==take(mode,"life","a-returned")==b and take(mode,"life","b-mapped")==c,"actual ABA")
        need(take(mode,"life","ordinary-interlude")==take(mode,"life","ordinary-after-clear")==a,"old ordinary and clear exact")
        if desired:need(take(mode,"life","a-after-clear")==b,"actual clear and rebind")
        ro=take(mode,"life","resize-ordinary");rb=take(mode,"life","resize-baked")
        need(ro!=rb and pix(ro,24,12,65)==BLACK and pix(rb,24,12,65)==gray(174)and pix(rb,0,0,65)==pix(rb,64,32,65)==BLACK,"odd-size own complete evidence and interior")
        if desired:need(take(mode,"life","resize-mapped")==rb,"full same-profile odd-size image")
        need(take(mode,"life","resize-return")==a,"return ordinary")
        marks.append(f"R96_LIFECYCLE mode={mode} actual_mapped={flag} aba=true clear=true resize=65x33 exact=true")
    for mode,samples in(("full1",1),("full4",4)):
        adapter(mode,samples);cal(mode);summary[mode]={}
        for n,g in CASES.items():
            x=take(mode,n,"ordinary");y=take(mode,n,"baked");need(take(mode,n,"ordinary-repeat")==x,"old exact repeated")
            summary[mode][n]=chart(n,x,y)
            if desired:need(take(mode,n,"mapped")==take(mode,n,"mapped-repeat")==y,"all actual desired raw compare independently baked "+n)
            marks.append(f"R96_CHART mode={mode} name={n} gap={g} actual_mapped={flag}")
        for n,(g,requests)in GROUPS.items():
            x=take(mode,n,"ordinary");y=take(mode,n,"baked");need(take(mode,n,"ordinary-repeat")==x,"group ordinary repeat")
            summary[mode][n]=group(n,x,y)
            if desired:need(take(mode,n,"mapped")==take(mode,n,"mapped-repeat")==take(mode,n,"mapped-reversed")==y,"actual grouped/reversed full raw "+n)
            marks.append(f"R96_GROUP mode={mode} name={n} gap={g} requests={requests} actual_mapped={flag} reversed_exact={flag}")
        life(mode);empty(mode);deny(mode,"msaa-target","InvalidTarget","none","none")
        for n,e,o,v in DENIALS:deny(mode,n,e,o,v)
        need(take(mode,"recovery","ordinary")==BLACK*4096 and take(mode,"recovery","baked")==image(CELLS,[gray(40)]*4),"immediate ordinary/baked recovery")
        if desired:need(take(mode,"recovery","mapped")==image(CELLS,[gray(40)]*4),"first post-consumed actual selected recovery")
        marks.append(f"R96_RECOVERY mode={mode} actual_mapped={flag} no_clear=true")
        marks.append(f"R96_PROFILE mode={mode} actual_mapped={flag} charts=16 intended=13 healthy=3 groups=3 denials=56")
    adapter("tier1",1);empty("tier1");deny("tier1","tier1","UnsupportedTier","none","none")
    marks.append(f"R96_TERMINAL actual_mapped={flag} charts=32 intended=26 healthy=6 groups=6 denials=113")
    need([l for l in lines if l.startswith("R96_")]==marks and len(marks)==171,"complete chronological actual marker set")
    count=467 if desired else 370;total=sum(v["bytes"]for v in allraw.values())
    need(set(allraw)=={p.relative_to(root).as_posix()for p in root.rglob("*")if p.is_file()}and len(allraw)==count and total==(74762520 if desired else 73188880),"every raw name and byte total")
    comp=compiler(a,desired);off=official(a.official_tar);prior=None
    if desired:
        need(a.prior is not None,"require genuine old actual original")
        b=a.prior.read_bytes();p=strict(b);raw=p["raw"]
        need(p["schema"]=="tria-r96-native-gpu-view-depth-fog-actual-v1"and p["phase"]=="old"and p["adapter"]==ADAPTER and p["official"]==off and p["compile"]["exit"]==101 and p["runtime"]["exit"]==0 and p["actualTypedDenials"]==0 and p["oldNoCallPairs"]==113 and p["summary"]==summary and p["deviceLimits"]==limits and len(raw)==370 and all(allraw.get(k)==v for k,v in raw.items())and len(set(allraw)-set(raw))==97,"literal complete genuine old raw subset and97 new")
        prior={"receipt":rec(b),"literalOldRaw":370,"newActualRaw":97}
    else:need(a.prior is None,"old no desired input")
    return {"schema":"tria-r96-native-gpu-view-depth-fog-actual-v1","phase":a.phase,"adapter":ADAPTER,"deviceLimits":limits,"official":off,"compile":comp,"runtime":{"exit":0,"log":rec(log)},"raw":allraw,"completeRawMembers":count,"completeRawBytes":total,"oldGapCharts":26,"healthyCharts":6,"actualTypedDenials":113 if desired else 0,"oldNoCallPairs":0 if desired else 113,"orderedMarkers":marks,"summary":summary,"prior":prior,"independentPureIdeal":ideal(),"scope":"native software Vulkan Full1/4 selected positive view-depth sRGB fog with actual ordinary baked reference, no hardware/FPS/VRAM or complete r188 renderer claim"}
def self_test():
    need(len(CASES)==16 and sum(v>0 for v in CASES.values())==13 and len(DENIALS)==55 and len(GROUPS)==3,"frozen chart/group/denial inventory")
    need((2+16*3+3*3+8+2+56*2+2)*2+4==370 and (2+16*5+3*6+13+3+56*2+3)*2+5==467,"raw inventory")
    need((2+1+16+3+1+1+56+1+1+1)*2+5==171,"marker inventory")
    extra=4*(deny_bytes("target-budget")-BYTES)+4*(deny_bytes("array-target")-BYTES)+4*(deny_bytes("mip-target")-BYTES)
    need(370*BYTES+extra+4*(65*33*4-BYTES)==73188880 and 467*BYTES+extra+6*(65*33*4-BYTES)==74762520,"raw sizes")
    result=ideal();bad=0
    group("original-ordinals",image(GROUP,[A]*4),image(GROUP,GROUP_BAKED))
    for n in CASES:
        if n in("radial-replaced","zero-replace"):continue
        r=SLOPE if n=="perspective-slope"else CELLS
        a=BLACK*4096 if n=="perspective-slope"else image(r,OLD[n]);b=image(r,BAKED[n]);chart(n,a,b)
    for n in("perspective-slope","exp2-depths","smooth-quarter","lit-standard","hdr-mid","occluder"):
        r=SLOPE if n=="perspective-slope"else CELLS;a=BLACK*4096 if n=="perspective-slope"else image(r,OLD[n]);b=image(r,BAKED[n])
        x=bytearray(b);x[4*(r[0][1]*64+r[0][0])]^=1
        try:chart(n,a,bytes(x))
        except AssertionError:bad+=1
        else:raise AssertionError("changed reference accepted")
    for b in(b'{"x":1,"x":2}',b'{"x":NaN}'):
        try:strict(b)
        except(AssertionError,ValueError):bad+=1
    need(bad==8,"eight distinct pure malformed controls")
    print("R96_VIEW_DEPTH_FOG_PURE_PASS charts=16 denials=56+Tier1 raw_old=370 raw_desired=467 markers=171 negative=8 actual_runtime=false")
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--phase",choices=("old","corrected"))
    for k in("raw","compile-log","compile-exit","runtime-log","runtime-exit","official-tar","prior"):p.add_argument("--"+k,type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    need(a.phase is not None and all(getattr(a,k)is not None for k in("raw","compile_log","compile_exit","runtime_log","runtime_exit","official_tar")),"actual evidence paths")
    print(json.dumps(verify(a),sort_keys=True,indent=2))
if __name__=="__main__":main()
