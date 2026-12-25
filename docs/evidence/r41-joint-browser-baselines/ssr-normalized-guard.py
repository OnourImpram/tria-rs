#!/usr/bin/env python3
"""R41 independent actual raw SSR maximum-distance classifier.
Only bounded archive evidence and exact installed package bytes; no renderer,
browser, native module, synthetic events or network execution.
"""
import hashlib,json,math,re,struct,sys,zlib
from pathlib import Path
REFERENCE={
  "commit": "f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9",
  "tree": "aebc9276aad0ab4cf0e75bda904a1238936015f0",
  "buildSource": "42b72ee86f9f196d18907980d4de66056026e03c",
  "buildHelper": "aed21f77f92d67c2e9e47584dc682fc06a76712a",
  "freshRun": 51714735741,
  "freshJob": 159866950292,
  "artifactId": 17820588441,
  "archiveSha256": "c94cb25ed6bee875bfe6ee76c4e839df98a48c1877785d8dedbe299be990097a",
  "npmSha256": "e743e641a575b38215aba157d3c839aae2cd02f7ff0be4ac03a9d827f9bc7727",
  "npmBytes": 2431698,
  "npmReportSha256": "0cbbeba174c06bb76796952fa8bed9a0204e7ddd70d2b644ca0c3329e4c7b365",
  "npmMembers": 65,
  "unpackedBytes": 7535399,
  "bindingSha256": "a9dd24518d1feab25468dffc14f1019b7d805fb1a970456cdc9a7419aaac3977",
  "bindingInputSha256": "c29567d1746da38da5e914ddbe5d3b65a2e1049768c15f15dfab1077d077fd63",
  "bindingInputs": 208,
  "bindingOutputs": 11,
  "stampSha256": "59eb803f892b894056c0a86e300e0ab9bf324a2b1e6510afd3d56a46831dc390",
  "gpuBlob": "40ffb8dccc9ede33c123fb400dec0a1e4957dfe4",
  "gpuSourceSha256": "8a71a7664891511868629f46fac1ba2802d5ff8b155e5215a1e834eb48c0c86c",
  "gpuSourceBytes": 17426,
  "typesBlob": "01e2c369a6c9267adb74a445c1d55792b9f05bc3",
  "typesSourceSha256": "b442c1476aed46215c326e4991d06674ae4ea884b36a6743ecb1073f2051d152",
  "typesSourceBytes": 29648,
  "gpuJsSha256": "e73869b368a5e816083a4bd1094526bed07e0bfca8517dda765980b55777eb76",
  "cpuWasmSha256": "72881aadce7522c65d67d54b7ba86c5a9be51a5bac2bf4c0863dabc721f251fe",
  "gpuWasmSha256": "d81de271f7b13b721a9d45915c7615b9b5951a823c2a78cefebc4fe80e7934a5",
  "sourceInputs": {
    "crates/tria-wasm/src/gpu.rs": "b73bbcc864f71e9bae86eaf1caf84a3894eea01fba2d784ee146fcc6c047621f",
    "crates/tria-wasm/src/lib.rs": "c97413d6c8b204c666fd3407a30995744c7c73eb62a5db81418bcb1f1931d60f",
    "crates/tria-wgpu/src/presenter.rs": "830ccd286ccf8eca1abf00570bc31d97c2979feb6d6d7eab1027416de8f3d61e",
    "crates/tria-wgpu/src/gpu.rs": "dfe87af49cebf621adc32819d6eac332384c3e9d9b7d9c28e647b568ddcd5d6e",
    "crates/tria-wgpu/src/gpu_types_v6.rs": "b03058692003917bcbafd17ebb4bfda304cabd3925882367466f8d750c1f8223",
    "crates/tria-wgpu/shaders/advanced_v6.wgsl": "909042ecc39afebdea79002ebe076439fc5ac3e84dc054e8823fda5e92200768",
    "crates/tria-wgpu/src/scene.rs": "a7eeb81dd7b444e9230b53812ee804a29b3c054e2f823fe984dfe22664bd9e0f",
    "crates/tria-wgpu/src/pipeline.rs": "5bd319d9461b790084a2c9600489c2c9feebce6446a888ed179d61515acb8752",
    "crates/tria-render/src/frame.rs": "7bc334ca56f72149194bacfaad2a0929d15f093445857ae658fbcc3c6db546b0",
    "crates/tria-wasm/src/post.rs": "59400fcdd88360803164840e2e5b1cdb65a16bdf847b30b64a92926b71d16ee2",
    "crates/tria-wgpu/src/transient.rs": "472b0935d8ad87226f6c347f84167896e8cd6a61647e13d09be8deac2d3d5dd1"
  }
}
D=lambda b:hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def decode_png(raw):
    """Bounded independent RGB/RGBA PNG decoder for actual Chromium captures."""
    need(raw.startswith(b'\x89PNG\r\n\x1a\n'),'not actual PNG')
    pos=8;data=[];shape=None;ended=False
    while pos<len(raw):
        need(pos+12<=len(raw),'truncated PNG chunk')
        n=struct.unpack_from('>I',raw,pos)[0];kind=raw[pos+4:pos+8];start=pos+8;end=start+n
        need(end+4<=len(raw),'PNG chunk length')
        chunk=raw[start:end];crc=struct.unpack_from('>I',raw,end)[0]
        need(zlib.crc32(kind+chunk)&0xffffffff==crc,'PNG CRC')
        pos=end+4
        if kind==b'IHDR':
            need(shape is None and len(chunk)==13,'PNG IHDR')
            w,h,bits,typ,comp,filt,inter=struct.unpack('>IIBBBBB',chunk)
            need((w,h)==(97,73) and bits==8 and typ in (2,6) and (comp,filt,inter)==(0,0,0),'unsupported or unsafe screenshot encoding')
            shape=w,h,3 if typ==2 else 4
        elif kind==b'IDAT':
            need(shape is not None and not ended,'PNG IDAT order');data.append(chunk)
        elif kind==b'IEND':
            need(n==0 and pos==len(raw) and data and not ended,'PNG IEND');ended=True;break
        else:
            need(kind[0]&32,'unexpected critical PNG chunk')
    need(shape is not None and ended,'incomplete PNG')
    w,h,bpp=shape;stride=w*bpp;maxdata=(stride+1)*h
    dz=zlib.decompressobj();plain=dz.decompress(b''.join(data),maxdata+1)
    need(len(plain)==maxdata and dz.eof and not dz.unused_data and not dz.unconsumed_tail,'PNG inflate length')
    previous=bytearray(stride);pixels=bytearray()
    def paeth(a,b,c):
        p=a+b-c;pa=abs(p-a);pb=abs(p-b);pc=abs(p-c)
        return a if pa<=pb and pa<=pc else b if pb<=pc else c
    for y in range(h):
        start=y*(stride+1);kind=plain[start];row=bytearray(plain[start+1:start+1+stride])
        need(kind<=4,'unknown PNG filter')
        for x in range(stride):
            a=row[x-bpp] if x>=bpp else 0;b=previous[x];c=previous[x-bpp] if x>=bpp else 0
            delta=0 if kind==0 else a if kind==1 else b if kind==2 else (a+b)//2 if kind==3 else paeth(a,b,c)
            row[x]=(row[x]+delta)&255
        if bpp==4:pixels.extend(row)
        else:
            for i in range(0,stride,3):pixels.extend(row[i:i+3]);pixels.append(255)
        previous=row
    return w,h,bytes(pixels)

SIZE=(97,73)
ADV="Tria AdvancedPassUniformV6"
SSR="Tria Pass 6.5b: Hi-Z SSR"
ROI=[(x,y)for y in range(35,38)for x in range(47,50)]
PLANS={
 "red":[("off",False,1,.5),("off-short",False,1,.05),("zero",True,0,.5),("short005",True,1,.05),("short010",True,1,.1),("medium025",True,1,.25),("long050",True,1,.5),("long-repeat",True,1,.5)],
 "blue":[("blue-zero",True,0,.5),("blue-short",True,1,.1),("blue-long",True,1,.5)]}
INVALID=[("zero","0"),("negative","-0.125"),("nan","NaN"),("infinite","inf")]
GEOMETRY=[[-.06,-.12,-.92,.06,-.12,-1.08,.06,.12,-1.08,-.06,.12,-.92],[.20,-.12,-1.05,.34,-.12,-1.05,.34,.12,-1.05,.20,.12,-1.05]]
REQUESTS={"/","/dist/gpu.js","/wasm/tria_wasm_gpu.js","/dist/engine.js","/dist/controls.js","/dist/options.js","/dist/models.js","/dist/views.js","/dist/asset-transport.js","/dist/images.js","/wasm/tria_wasm_gpu_bg.wasm"}
EFFECTS=dict(toneMap="linear",exposure=1,taaEnabled=False,bloomEnabled=False,ssaoEnabled=False,fxaaEnabled=False,ssrEnabled=False,ssrIntensity=1,ssrMaxDistance=.5,volumetricFogEnabled=False,dofEnabled=False,motionBlurEnabled=False,filmGrain=0,vignette=0,chromaticAberration=0)
def load(p):return json.loads(p.read_bytes(),parse_constant=lambda v:(_ for _ in()).throw(ValueError(v)))
def f32(v):return struct.unpack("<f",struct.pack("<f",v))[0]
def close(a,b,tol=1e-6):return type(a)in(int,float)and math.isfinite(a)and abs(a-b)<=tol
def vector(a,b,tol=1e-6):return isinstance(a,(list,tuple))and len(a)==len(b)and all(close(x,y,tol)for x,y in zip(a,b))
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def direction(x,y):
    ndc=(2*(x+.5)/97-1,1-2*(y+.5)/73)
    f=1/math.tan(.8/2);d=(ndc[0]*97/73/f,ndc[1]/f,-1.0)
    l=math.sqrt(dot(d,d));return ndc,tuple(v/l for v in d)
def plane(x,y,role):
    ndc,d=direction(x,y)
    n=(.8,0.,.6);t=-.6/dot(n,d)if role=="receiver"else -1.05/d[2]
    near=-.1/d[2];return ndc,d,tuple(v*t for v in d),tuple(v*near for v in d),t-near
def analytic():
    # Independently prove no target *screen-space depth sample* can be reached
    # by any 0<=t<=.1 from the 3x3 receiver ROI; the projected x coordinate
    # is monotone (ratio of affine terms whose denominator remains positive).
    # The original shader convention includes the .03 normal origin offset.
    n=(.8,0.,.6);rows=[]
    pz=lambda z:20/19.9+2/19.9/z
    for x,y in ROI:
        ndc,d,p,_,_=plane(x,y,"receiver")
        need(abs(dot((.6,0.,-.8),(p[0],p[1],p[2]+1)))<.1 and abs(p[1])<.12,"ROI inside intended receiver")
        r=tuple(v-2*dot(d,n)*k for v,k in zip(d,n));o=tuple(v+.03*k for v,k in zip(p,n))
        need(dot(n,r)>0 and dot(n,(o[0],o[1],o[2]+1))>0,"continuous ray remains ahead of own plane")
        def q(t):return tuple(v+t*k for v,k in zip(o,r))
        def sample(t):
            a=q(t);need(a[2]<-.1,"positive view denominator")
            return a[0]*-1.05/a[2],a[1]*-1.05/a[2],pz(a[2])-pz(-1.05)
        short=max(sample(0)[0],sample(.1)[0]);need(short<.15<.20,"entire short ray misses red/blue target projection")
        hits=[]
        for i in range(1,25):
            t=i*.5/24;px,py,delta=sample(t)
            if .20<px<.34 and abs(py)<.12 and 0<delta<.035:
                a=q(t);f=1/math.tan(.8/2);uv=(.5+a[0]*f*73/97/(-a[2])*.5,.5-a[1]*f/(-a[2])*.5)
                if min(uv[0],1-uv[0],uv[1],1-uv[1])>.12:hits.append(dict(t=t,projected=[px,py],depthDelta=delta))
        need(hits,"the admitted .5 budget has an analytic positive candidate")
        rows.append(dict(pixel=[x,y],shortProjectedMaximum=short,firstLong=hits[0]))
    c=rows[4];need(c["pixel"]==[48,36] and close(c["shortProjectedMaximum"],.12475247524752475,1e-10)and c["firstLong"]["t"]==.25 and close(c["firstLong"]["projected"][0],.2634980988593156,1e-10),"independent exact center geometric oracle")
    return rows
def effect_match(post,plan):
    _,enabled,intensity,distance=plan
    want=dict(EFFECTS,ssrEnabled=enabled,ssrIntensity=intensity,ssrMaxDistance=distance)
    need(all((type(post[k])in(int,float)and post[k]==f32(v))if type(v)in(int,float)else post[k]==v and type(post[k])==type(v)for k,v in want.items()),"actual requested authored SSR/effect values (exact represented f32)")
def state(s,color,frame,plan):
    need(set(s)=={"size","camera","up","scene","nodes","frame","post"} and s["size"]==list(SIZE)and s["nodes"]==2 and type(s["frame"])is int and s["frame"]==frame,"actual two-mesh viewport/frame/node count")
    camera=s["camera"]
    need(camera["eye"]==[0,0,0]and camera["target"]==[0,0,-1]and s["up"]==[0,1,0]and all(close(camera[k],v)for k,v in dict(fovY=.8,near=.1,far=20).items()),"actual authored camera getters")
    effect_match(s["post"],plan);doc=json.loads(s["scene"])
    c=doc["camera"];need(c["eye"]==camera["eye"]and c["target"]==camera["target"]and c["up"]==s["up"]and all(close(c[k],v)for k,v in dict(fov_y=.8,aspect=97/73,near=.1,far=20).items()),"exact actual scene camera")
    need(doc["clear"]==[0,0,0,1]and doc["fog"]=={"mode":"none"} and doc["time"]==0 and len(doc["nodes"])==len(doc["meshes"])==len(doc["materials"])==2,"actual neutral scene and exact two authored resources")
    for k,name in enumerate(("SSR receiver","SSR primary target")):
        node=doc["nodes"][k];mat=doc["materials"][k];mesh=doc["meshes"][k]
        need(node["name"]==name and node["visible"]is True and node["mesh"]==node["material"]==k and node["parent"]is None and node["translation"]==[0,0,0]and node["rotation"]==[0,0,0,1]and node["scale"]==[1,1,1],"actual unchanged mesh placement")
        want=[.1,.1,.1,1]if k==0 else ([1,0,0,1]if color=="red"else[0,0,1,1])
        need(vector(mat["base_color"],want)and mat["unlit"]is True and mat["double_sided"]is True and mat["blend"]is False and mat["alpha_cutoff"]is None,"authored opaque receiver/primary target")
        need(vector(mesh["positions"],GEOMETRY[k])and mesh["indices"]==[0,1,2,0,2,3],"exact receiver/target vertex positions and triangles")
        need(vector(mesh["normals"],([.8,0,.6]if k==0 else[0,0,1])*4,1e-5),"actual geometric plane normals")
    pp=doc["post_process"];need(pp["ssr_enabled"]is plan[1]and f32(pp["ssr_intensity"])==f32(plan[2])and f32(pp["ssr_max_distance"])==f32(plan[3]),"actual authored SSR options in native scene")
    return doc
def unchanged_except_ssr(a,b):
    def trim(s):
        doc=json.loads(s["scene"]);p=dict(s["post"])
        for k in ("ssr_enabled","ssr_intensity","ssr_max_distance"):del doc["post_process"][k]
        for k in ("ssrEnabled","ssrIntensity","ssrMaxDistance"):del p[k]
        return dict(s,scene=doc,post=p,frame=0)
    need(trim(a)==trim(b),"same engine geometry/camera/clear/nonSSR effects throughout")
def probes(initial):
    ids=initial["nodeIds"];need(type(ids["receiver"])is int and type(ids["target"])is int and ids["receiver"]!=ids["target"],"actual distinct mesh handles")
    want=ROI+[(71,36),(10,36)];need([tuple(q["pixel"])for q in initial["probes"]]==want,"complete actual native ray/pick probes")
    for ix,(x,y)in enumerate(want):
        r=initial["probes"][ix];role="receiver"if ix<9 else"target";ndc,d,pos,org,dist=plane(x,y,role)
        need(vector(r["ndc"],ndc,1e-10)and vector(r["ray"]["direction"],d,2e-5)and vector(r["ray"]["origin"],org,2e-5),"native camera ray independently analytic")
        hit=r["pick"]
        if ix==10:need(hit is None,"actual clear ray misses geometry")
        else:
            need(hit["nodeId"]==ids[role] and vector(hit["position"],pos,2e-4)and close(hit["distance"],dist,2e-4)and hit["triangle"]in(0,1),"actual native geometric ray hit independent position and distance")
def rgba(raw,x,y):
    i=4*(y*97+x);return list(raw[i:i+4])
def pixels(raw,color,neutral):
    need(len(raw)==97*73*4 and all(a==255 for a in raw[3::4]),"full physical opaque RGBA")
    need(rgba(raw,10,36)==[0,0,0,255],"actual clear control")
    ch=0 if color=="red"else 2
    for y in range(34,39):
        for x in range(69,74):
            t=rgba(raw,x,y);need(t[ch]>=200 and all(v<=15 for i,v in enumerate(t[:3])if i!=ch),"actual visible direct target interior")
    if neutral:
        for x,y in ROI:
            q=rgba(raw,x,y)[:3];need(min(q)>=20 and max(q)<=200 and max(q)-min(q)<=2,"actual neutral receiver interior")
    return dict(bytes=len(raw),sha256=D(raw),center=rgba(raw,48,36),target=rgba(raw,71,36),clear=rgba(raw,10,36),roi=[rgba(raw,x,y)for x,y in ROI])
def gain(a,b,color):
    ch=0 if color=="red"else 2
    positive=maximum=total=wrong=maxabs=center=0
    for x,y in ROI:
        p,q=rgba(a,x,y),rgba(b,x,y);delta=q[ch]-p[ch];maxabs=max(maxabs,*[abs(v-w)for v,w in zip(p,q)])
        if delta>=8:positive+=1;maximum=max(maximum,delta);total+=delta
        if delta< -2 or any(v-p[i]>2 for i,v in enumerate(q)if i!=ch):wrong+=1
        if (x,y)==(48,36):center=delta
    return dict(positive=positive,maximum=maximum,total=total,wrong=wrong,maxAbs=maxabs,center=center)
def outcome(raws,backend):
    eq=lambda a,b:raws[a]==raws[b]
    g=lambda a,b,c:gain(raws[a],raws[b],c)
    need(eq("off","off-short")and eq("long050","long-repeat"),"actual disabled/repeated long whole frame stable")
    need(g("off","zero","red")["maxAbs"]<=2,"disabled/zero same neutral receiver")
    if backend=="webgl2":
        need(all(eq("off",n)for n,_,_,_ in PLANS["red"]),"actual native unsupported GL2 effect invariance")
        return dict(classification="healthy_control",redLong=None,blueLong=None,short005=None,short010=None,medium025=None,blueShort=None)
    rl,bl=g("zero","long050","red"),g("blue-zero","blue-long","blue")
    need(all(x["positive"]>=3 and x["center"]>=8 and x["maximum"]>=8 and x["wrong"]==0 for x in (rl,bl)),"actual genuine positive primary-colored reflection sensitivity")
    s5,s10,m25,bs=g("zero","short005","red"),g("zero","short010","red"),g("zero","medium025","red"),g("blue-zero","blue-short","blue")
    red=all(eq(n,"long050")for n in ("short005","short010","medium025"))and eq("blue-short","blue-long")
    green=all(x["maxAbs"]<=2 for x in (s5,s10,bs))
    need(red!=green and (red or green),"mixed/inconclusive SSR distance classification")
    return dict(classification="confirmed_guarded_red"if red else"no_gap_observed",redLong=rl,blueLong=bl,short005=s5,short010=s10,medium025=m25,blueShort=bs)
def native_trace(trace,backend,plan,uniform):
    _,enabled,intensity,distance=plan
    if backend=="webgl2":
        need(uniform is None and trace==dict(encoders=0,finished=0,ssrPasses=0,writes=[],submissions=[],order=[],errors=[],flags=None,packed=None,uniformWithoutSsrSha256=None),"actual GL2 no advanced native WebGPU pass/write")
        return
    need(uniform is not None and len(uniform)==448 and trace["encoders"]==trace["finished"]==1 and trace["errors"]==[] and trace["order"]==["advanced-write","submit"],"genuine native current-device uniform and encoder submission")
    need(trace["writes"]==[dict(label=ADV,offset=0,bufferSize=448,bytes=448,sha256=D(uniform))],"exact actual native uniform bytes")
    s=trace["submissions"];need(len(s)==1 and s[0].count(SSR)==trace["ssrPasses"]==int(enabled)and s[0].count("Tria Pass 6.5a: Hi-Z mip 0")==int(enabled)and s[0].count("Tria Pass 6.5a: Hi-Z downsample")==3*int(enabled),"actual submitted native SSR and Hi-Z passes")
    need(not any(isinstance(n,str)and re.search("TAA Resolve|Froxel",n)for n in s[0]),"unrelated temporal passes disabled")
    need(struct.unpack_from("<4f",uniform,384)==(97.,73.,f32(1/97),f32(1/73)) and struct.unpack_from("<4I",uniform,416)[3]==(4 if enabled else 1),"actual physical extent and expected native Hi-Z mips")
    vals=list(struct.unpack_from("<2f",uniform,404));flags=list(struct.unpack_from("<4I",uniform,432))
    need(vals==[f32(intensity),f32(distance)]==trace["packed"]and flags==[0,0,0,0]==trace["flags"]and trace["uniformWithoutSsrSha256"]==D(uniform[:404]+uniform[412:]),"distinct exact native authored SSR floats and no temporal history")
    f=1/math.tan(.4);want=[f*73/97,0,0,0,0,f,0,0,0,0,-20/19.9,-1,0,0,-2/19.9,0]
    need(vector(struct.unpack_from("<16f",uniform,128),want,2e-5)and vector(struct.unpack_from("<16f",uniform,256),[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1])and vector(struct.unpack_from("<4f",uniform,320),[0,0,0,.1]),"independent native authored perspective/view/near matrix values")
def ready(s,backend):
    native=backend=="webgpu";label=s["label"]
    need(s["backend"]==backend and s["state"]=="ready" and s["error"] is None and s["fallback"] is None and s["desired"]==s["physical"]==s["css"]==list(SIZE) and s["dpr"]==1,"actual ready/forced backend and physical CSS DPR1")
    need(label=="WebGPU · 1×" if native else label.startswith("WebGL2 · GLES"),"actual 1x WebGPU or GL2 label")
    d=s["diagnostic"];e=d["events"]
    need(d["schema"]==1 and d["deviceCount"]==(1 if native else 0) and d["dropped"]==0 and d["firstError"] is None and d["firstLoss"] is None and d["eventCount"]==len(e),"unlost actual native device")
    need([q["index"] for q in e]==list(range(1,len(e)+1)) and all(a["ms"]<=b["ms"] for a,b in zip(e,e[1:])),"exact diagnostic ordering")
    need(not any(q["kind"] in {"observer-unavailable","loss-observation-rejected","uncaptured-error","device-lost","device-destroy-call"} for q in e),"unexpected native diagnostic")
    cfg=[q for q in e if q["kind"]=="configured"]
    need(([q["device"] for q in cfg] and all(q["device"]==1 for q in cfg)) if native else not cfg,"observed genuine configured device identity")
    need(d["state"]["documentHidden"] is False,"document visibility")
def verify_package(root,report_path):
    b=report_path.read_bytes();r=REFERENCE;need(D(b)==r["npmReportSha256"],"exact npm package report pin");report=json.loads(b)
    need(report["name"]=="@tria-rs/web" and report["version"]=="1.0.0" and report["archiveSha256"]==r["npmSha256"] and report["archiveBytes"]==r["npmBytes"] and report["unpackedBytes"]==r["unpackedBytes"],"exact npm producer")
    paths={p.relative_to(root).as_posix():p for p in root.rglob("*") if p.is_file()}
    need(not any(p.is_symlink() for p in root.rglob("*")) and len(paths)==len(report["files"])==r["npmMembers"],"exact npm inventory")
    expected={x["path"]:{"bytes":x["bytes"],"sha256":x["sha256"]} for x in report["files"]}
    need(len(expected)==len(paths) and set(expected)==set(paths),"exact report path set")
    for n,p in paths.items():
        v=p.read_bytes();need({"bytes":len(v),"sha256":D(v)}==expected[n],"package member "+n)
    for n in ("gpu","types"):
        v=paths["src/"+n+".ts"].read_bytes();need(hashlib.sha1(f"blob {len(v)}\0".encode()+v).hexdigest()==r[n+"Blob"] and len(v)==r[n+"SourceBytes"] and D(v)==r[n+"SourceSha256"],"exact Git source "+n)
    for n,k in {"dist/gpu.js":"gpuJsSha256","wasm/BUILD_BINDING.json":"bindingSha256","wasm/SOURCES.sha256":"stampSha256","wasm/tria_wasm_bg.wasm":"cpuWasmSha256","wasm/tria_wasm_gpu_bg.wasm":"gpuWasmSha256"}.items():
        need(expected[n]["sha256"]==r[k],"exact fresh module/source binding "+n)
    binding=load(paths["wasm/BUILD_BINDING.json"])
    need(binding["schema"]=="tria-build-input-binding-v1" and binding["kind"]=="web" and binding["mode"]=="fresh_build" and binding["inputs"]["sha256"]==r["bindingInputSha256"] and len(binding["inputs"]["files"])==r["bindingInputs"] and len(binding["outputs"])==r["bindingOutputs"],"exact binding schema")
    need(D(json.dumps(binding["inputs"]["files"],sort_keys=True,separators=(",",":"),ensure_ascii=False).encode())==r["bindingInputSha256"],"canonical exact input map")
    need(all(binding["inputs"]["files"][n]==h for n,h in r["sourceInputs"].items()),"exact audited source inputs")
    for n,h in binding["outputs"].items():
        need(n.startswith("packages/tria-web/") and expected[n.removeprefix("packages/tria-web/")]["sha256"]==h,"actual bound output "+n)
    return dict(reference=r,members=r["npmMembers"],exactAllBytes=True)
def audit(root,exitfile,logfile,package_report,package_root):
    m=load(root/"report.json");backend=m["backend"];need(backend in("webgpu","webgl2"),"actual separately forced backend")
    identity=verify_package(package_root,package_report);need(m["schema"]==1 and m["package"]==m["packageAfter"]==identity,"exact actual installed package before/after")
    launch=m["launch"];flags=launch["flags"]
    need(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+",m["browser"])and re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+",m["node"]),"actual browser/Node versions")
    if backend=="webgpu":need(launch["profile"]=="software-vulkan-headful"and launch["mode"]=="headful-x11"and launch["headless"]is False and "--ozone-platform=x11"in flags and "--use-angle=vulkan"in flags and "--disable-vulkan-surface"not in flags,"actual explicit headed software Vulkan")
    else:need(launch["profile"]=="default"and launch["mode"]=="headless"and launch["headless"]is True and "--use-angle=swiftshader"in flags,"actual separate GL2 profile")
    need([q["color"]for q in m["cases"]]==(["red","blue"]if backend=="webgpu"else["red"]),"all actual independent primary color cases")
    analytic_rows=analytic();expect={"report.json"};rows={};raws={};cursor=0;imagehash={};uniformhash={};scenehash={};logged=[];invalid_count=0
    for c in m["cases"]:
        color=c["color"];directory=root/color;expect.add(color+"/case-report.json")
        need(load(directory/"case-report.json")==c and c["pass"]is True and c["reached"]=="finished"and c["cleanup"]is True and not c["errors"]and not c["external"],"actual complete no-error/no-external case and restored hooks")
        need(c["requestStart"]==cursor and c["requestEnd"]>cursor,"exact request partition");req=m["requests"][cursor:c["requestEnd"]];cursor=c["requestEnd"]
        paths=[r["path"]for r in req];need(all(r["method"]=="GET"for r in req)and sorted(n for n in paths if n!="/favicon.ico")==sorted(REQUESTS)and paths.count("/favicon.ico")<=1,"actual exact locally served module requests")
        initial=c["initial"];ready(initial["native"],backend);need(initial["effects"]==EFFECTS,"exact requested neutral initial effects")
        state(initial["initial"],color,0,("initial",False,1,.5));probes(initial);prior=initial["initial"]
        planlist=PLANS[color];need(len(c["frames"])==len(planlist),"all actual frames reached")
        for ix,(f,plan)in enumerate(zip(c["frames"],planlist)):
            name,enabled,intensity,distance=plan
            need((f["name"],f["enabled"],f["intensity"],f["distance"],f["fence"])==(name,enabled,intensity,distance,backend),"exact authored stage/config/native fence sequence")
            before,after=f["before"],f["after"];state(before,color,ix,plan);state(after,color,ix+1,plan)
            unchanged_except_ssr(prior,before);need(after==dict(before,frame=ix+1),"only actual frame count changed across draw")
            if name=="long-repeat":
                need(len(c["invalid"])==len(INVALID),"all four invalid distance controls")
                for row,(bad,val)in zip(c["invalid"],INVALID):
                    msg="invalid effect: `ssrMaxDistance` is "+val+", expected a finite number above 0"
                    need(row["name"]==bad and row["error"]==dict(name="Error",code=None,message=msg)and row["before"]==row["after"]==prior,"exact native invalid argument error and atomic previous frame/scene")
                    invalid_count+=1
            prior=after;stats=f["stats"];need(stats["instances"]==stats["drawCalls"]==2 and stats["triangles"]==4 and stats["shadowDrawCalls"]==0,"actual submitted two meshes/four triangles")
            ready(f["ready"],backend);ready(f["afterCapture"],backend)
            raw=(directory/(name+".rgba")).read_bytes();png=(directory/(name+".png")).read_bytes();scene=(directory/(name+".scene.json")).read_bytes()
            w,h,decoded=decode_png(png);need((w,h)==SIZE and decoded==raw,"independent full actual physical compositor PNG decode")
            need(scene==before["scene"].encode(),"exact actual native scene export bytes")
            need(f["image"]==dict(pixels(raw,color,not enabled or intensity==0 or backend=="webgl2"),pngSha256=D(png),sceneSha256=D(scene)),"all actual RGBA/image/scene report hashes and analytic interior witnesses")
            uniform=(directory/(name+".uniform.bin")).read_bytes()if backend=="webgpu"else None
            native_trace(f["trace"],backend,plan,uniform)
            if uniform is not None:expect.add(color+"/"+name+".uniform.bin");uniformhash[name]=D(uniform)
            expect.update(color+"/"+name+s for s in (".rgba",".png",".scene.json"));imagehash[name]=D(raw);scenehash[name]=D(scene)
            rows[name]=f;raws[name]=raw
            logged.append(dict(color=color,name=name,enabled=enabled,intensity=intensity,distance=distance,packed=f["trace"]["packed"],ssrPasses=f["trace"]["ssrPasses"],image=f["image"]))
        if color=="blue":need(c["invalid"]==[],"invalid controls confined to original red case")
        ready(c["final"],backend)
    need(cursor==len(m["requests"])and invalid_count==4,"all actual requests and invalid atomic controls")
    if backend=="webgpu":
        enabled_names=[n for plan in PLANS.values()for n,on,_,_ in plan if on]
        need(len({rows[n]["trace"]["uniformWithoutSsrSha256"]for n in enabled_names})==1,"all actual enabled native uniform fields identical except authorized SSR intensity/distance bytes")
        need(rows["off"]["trace"]["uniformWithoutSsrSha256"]==rows["off-short"]["trace"]["uniformWithoutSsrSha256"],"actual disabled uniform differs only max distance")
        need(len({rows[n]["trace"]["packed"][1]for n in ("short005","short010","medium025","long050")})==4,"four distinct admitted native float distances")
    need(not any(p.is_symlink()for p in root.rglob("*"))and {p.relative_to(root).as_posix()for p in root.rglob("*")if p.is_file()}==expect,"exact complete raw evidence inventory")
    result=outcome(raws,backend);kind=result["classification"];need(result==m["result"],"independent actual classification agrees")
    rc=int(exitfile.read_text().strip());want={"confirmed_guarded_red":"OBSERVED_SSR_MAX_DISTANCE_FLOOR","no_gap_observed":"SSR_DISTANCE_RESPECTED","healthy_control":"GL2_SSR_UNSUPPORTED_CONTROL"}[kind]
    need(m["status"]==want and m["pass"]is(kind!="confirmed_guarded_red")and rc==(1 if kind=="confirmed_guarded_red"else 0),"strict exact process result, no blanket nonzero")
    lines=logfile.read_text().splitlines()
    need([json.loads(l.removeprefix("R41_SSR_FRAME "))for l in lines if l.startswith("R41_SSR_FRAME ")]==logged,"exact all logged actual native frame records")
    terminal={"status":want,"pass":m["pass"],"cases":len(m["cases"]),"result":result}
    need(json.loads(next(l for l in reversed(lines)if l.strip()))==terminal,"exact actual terminal classification")
    return dict(schema=1,reference=REFERENCE,backend=backend,classification=kind,classificationVerified=True,targetPass=kind!="confirmed_guarded_red",cases=len(m["cases"]),frames=len(rows),png=len(rows),rgba=len(raws),scenes=len(scenehash),uniforms=len(uniformhash),invalidControls=invalid_count,requests=cursor,rawFiles=len(expect),result=result,analyticRoi=analytic_rows,imageSha256=imagehash,sceneSha256=scenehash,uniformSha256=uniformhash,rawSha256={n:D((root/n).read_bytes())for n in sorted(expect)},reportSha256=D((root/"report.json").read_bytes()),logSha256=D(logfile.read_bytes()))
def pure():
    analytic()
    def base(color):
        b=bytearray(bytes([0,0,0,255])*(97*73))
        for x,y in ROI:i=4*(y*97+x);b[i:i+3]=bytes([89]*3)
        for y in range(34,39):
            for x in range(69,74):b[4*(y*97+x)+(0 if color=="red"else 2)]=255
        return bytes(b)
    def reflected(b,color):
        q=bytearray(b);ch=0 if color=="red"else 2
        for x,y in ROI:q[4*(y*97+x)+ch]+=24
        return bytes(q)
    r,b=base("red"),base("blue");rr,bb=reflected(r,"red"),reflected(b,"blue")
    make=lambda:{n:r if c=="red"else b for c,plan in PLANS.items()for n,_,_,_ in plan}
    red=make();red.update({n:rr for n in ("short005","short010","medium025","long050","long-repeat")});red.update({"blue-short":bb,"blue-long":bb})
    pixels(r,"red",True);pixels(b,"blue",True)
    need(outcome(red,"webgpu")["classification"]=="confirmed_guarded_red","positive synthetic guarded-red")
    green=dict(red,short005=r,short010=r,**{"blue-short":b});need(outcome(green,"webgpu")["classification"]=="no_gap_observed","positive synthetic isolated-distance")
    need(outcome(make(),"webgl2")["classification"]=="healthy_control","positive synthetic GL2")
    bad=[dict(red,long050=r,**{"long-repeat":r}),dict(red,**{"blue-long":b}),dict(red,short010=r),dict(red,**{"long-repeat":r}),dict(red,**{"off-short":rr}),dict(green,**{"blue-short":bb})]
    rejected=0
    for row in bad:
        try:outcome(row,"webgpu")
        except ValueError:rejected+=1
        else:raise AssertionError("synthetic negative accepted")
    try:pixels(bytes(len(r)),"red",True)
    except ValueError:rejected+=1
    else:raise AssertionError("blank accepted")
    u=bytearray(448);f=1/math.tan(.4);proj=[f*73/97,0,0,0,0,f,0,0,0,0,-20/19.9,-1,0,0,-2/19.9,0]
    struct.pack_into("<16f",u,128,*proj);struct.pack_into("<16f",u,256,1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1);struct.pack_into("<4f",u,320,0,0,0,.1);struct.pack_into("<4f",u,384,97,73,1/97,1/73);struct.pack_into("<2f",u,404,1,.05);struct.pack_into("<I",u,428,4)
    ub=bytes(u);trace=dict(encoders=1,finished=1,ssrPasses=1,writes=[dict(label=ADV,offset=0,bufferSize=448,bytes=448,sha256=D(ub))],submissions=[["Tria Pass 6.5a: Hi-Z mip 0"]+["Tria Pass 6.5a: Hi-Z downsample"]*3+[SSR]],order=["advanced-write","submit"],errors=[],packed=[1.,f32(.05)],flags=[0,0,0,0],uniformWithoutSsrSha256=D(ub[:404]+ub[412:]))
    native_trace(trace,"webgpu",("short005",True,1,.05),ub)
    for q,v in ((dict(trace,ssrPasses=0),ub),(dict(trace,packed=[1.,.5]),ub),(dict(trace,submissions=[[SSR]]),ub),(trace,ub[:-1])):
        try:native_trace(q,"webgpu",("short005",True,1,.05),v)
        except ValueError:rejected+=1
        else:raise AssertionError("synthetic native guard accepts negative")
    print(json.dumps(dict(pureGuard=True,positive=5,negative=rejected,scope="analytic and synthetic byte controls only; no actual renderer")))
if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:pure()
    else:
        need(len(sys.argv)==7,"usage: raw-dir exit-file log-file receipt-json exact-package-report installed-package-dir")
        receipt=Path(sys.argv[4])
        try:
            result=audit(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]),Path(sys.argv[5]),Path(sys.argv[6]))
            receipt.write_text(json.dumps(result,indent=2)+"\n");print(json.dumps({k:result[k]for k in("classification","targetPass","cases","frames","png","rgba","scenes","uniforms","invalidControls")}))
        except Exception as e:
            receipt.write_text(json.dumps(dict(schema=1,classification="inconclusive",classificationVerified=False,targetPass=False,error=str(e)),indent=2)+"\n")
            raise
