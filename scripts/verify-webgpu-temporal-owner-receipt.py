#!/usr/bin/env python3
"""R40 independent raw cross-engine temporal ownership classifier.
Only bounded archive evidence and exact package/fixture references; no renderer,
browser, native module, synthetic lost event, or network execution.
"""
import hashlib,json,math,re,struct,sys,zlib
from pathlib import Path
REFERENCE={
  "commit": "1f5a977e8ba2483683a30eb0477fcaf36140da16",
  "tree": "66008101d278b87d60c81bd4cd431864d75f2cb4",
  "buildSource": "04ffe8631f285cbea4fd8d1aba6966dad6e6412f",
  "buildHelper": "d1b3d5ac2f95aa2b04ffbba5c185bc3d7886f723",
  "freshRun": 51703811442,
  "freshJob": 159831301524,
  "artifactId": 17816762699,
  "archiveSha256": "59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d",
  "npmSha256": "9ad289284523729e57b30fb07013977c1c0d55e1a532ce80170411d36e75b7e7",
  "npmBytes": 2426951,
  "npmReportSha256": "b2eb234194b975df7cbbc8670175408045f4b5dd3dff0e6605d1692e0e755655",
  "npmMembers": 65,
  "unpackedBytes": 7522214,
  "bindingSha256": "33b2e64ab255a4f1cfddc446cc244ddb567593a18fa52658729fbf1cda78c092",
  "bindingInputSha256": "acab25971ba495884e6113e27c6d2a209d420861bf252f2f75e8dfa752c6d10c",
  "bindingInputs": 208,
  "bindingOutputs": 11,
  "stampSha256": "f6807eceb8d997250f321e62255912bf668a025d7ee7d009394688734a7bbf1f",
  "gpuBlob": "40ffb8dccc9ede33c123fb400dec0a1e4957dfe4",
  "gpuSourceSha256": "8a71a7664891511868629f46fac1ba2802d5ff8b155e5215a1e834eb48c0c86c",
  "gpuSourceBytes": 17426,
  "typesBlob": "bccc6bd6b011e13f48655e0a6fc29bfa6512ea6c",
  "typesSourceSha256": "156194b27f7561f554c2adfe45afcf4d8ff39e1cde2b16c56ee7014d967e6e13",
  "typesSourceBytes": 29543,
  "gpuJsSha256": "e73869b368a5e816083a4bd1094526bed07e0bfca8517dda765980b55777eb76",
  "cpuWasmSha256": "53558547f5fa7703bd9942abb3492cd430c6f990449b13bf9817e9187556185c",
  "gpuWasmSha256": "b8ddec1339a747f54088311d371a25c4be2164aa0336ed753f850efa398fa5ee",
  "sourceInputs": {
    "crates/tria-wasm/src/gpu.rs": "a47c024f2ebe24e69d2d2b57a67e2377c136e43be4e6c1d1589278d7bed4aa2e",
    "crates/tria-wasm/src/lib.rs": "80daaba175cf8c5b51ab63031e428115aa4cef35bb8de85ac6b261bd50a3cb12",
    "crates/tria-wgpu/src/presenter.rs": "ff6de6c15d4f614d6a7d3c7bc9b9b07562a65a2c00cfb04524a77967a9f708bd",
    "crates/tria-wgpu/src/gpu.rs": "0ddfa178b301a237cbce210af3b3c727cfcb21101820ac4e467571e06eb38977",
    "crates/tria-wgpu/src/gpu_types_v6.rs": "b03058692003917bcbafd17ebb4bfda304cabd3925882367466f8d750c1f8223",
    "crates/tria-wgpu/shaders/advanced_v6.wgsl": "909042ecc39afebdea79002ebe076439fc5ac3e84dc054e8823fda5e92200768",
    "crates/tria-wgpu/src/scene.rs": "ab39b78db3f9878cf3dd2c4c2ec594226b75614289af1b0499ef331e8a4542ee",
    "crates/tria-wgpu/src/pipeline.rs": "5bd319d9461b790084a2c9600489c2c9feebce6446a888ed179d61515acb8752",
    "crates/tria-render/src/frame.rs": "65dae1919eb2e65a631807dcd00e77f4586afe568932e8b4684b81b948c39e0a"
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
            need((w,h)==(80,64) and bits==8 and typ in (2,6) and (comp,filt,inter)==(0,0,0),'unsupported or unsafe screenshot encoding')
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

SIZE=(80,64)
ADV="Tria AdvancedPassUniformV6"
TAA="Tria Pass 6.5d: TAA Resolve"
PLANS={
    "cold":[("cold-b1","B","black"),("cold-b2","B","black")],
    "same-owner":[("same-a1","S","white"),("same-a2","S","white"),("same-black1","S","black"),("same-black2","S","black")],
    "cross-owner":[("switch-a1","A","white"),("switch-a2","A","white"),("switch-b1","B","black"),("switch-b2","B","black"),("switch-a3","A","white")],
    "disabled":[("disabled-cold","C","black"),("disabled-a1","A","white"),("disabled-a2","A","white"),("disabled-b1","B","black")],
    "zero-blend":[("zero-cold","C","black"),("zero-a1","A","white"),("zero-a2","A","white"),("zero-b1","B","black")],
    "gl2-control":[("gl2-cold","C","black"),("gl2-a1","A","white"),("gl2-a2","A","white"),("gl2-b1","B","black")],
}
REQUESTS={"/","/dist/gpu.js","/wasm/tria_wasm_gpu.js","/dist/engine.js","/dist/controls.js","/dist/options.js","/dist/models.js","/dist/views.js","/dist/asset-transport.js","/dist/images.js","/wasm/tria_wasm_gpu_bg.wasm"}
def load(p):return json.loads(p.read_bytes(),parse_constant=lambda v:(_ for _ in()).throw(ValueError(v)))
def cases(backend):
    return ["cold","same-owner","cross-owner","disabled","zero-blend"] if backend=="webgpu" else ["gl2-control"]
def effects(case):
    return dict(toneMap="linear",exposure=1,taaEnabled=case!="disabled",taaBlend=0 if case=="zero-blend" else .85,
                bloomEnabled=False,ssaoEnabled=False,fxaaEnabled=False,ssrEnabled=False,volumetricFogEnabled=False,
                dofEnabled=False,motionBlurEnabled=False,filmGrain=0,vignette=0,chromaticAberration=0)
def close(a,b):return type(a) in (int,float) and math.isfinite(a) and abs(a-b)<1e-6
def effect_match(actual,expected):
    need(all((close(actual[k],v) if type(v) in (float,int) else actual[k]==v and type(actual[k])==type(v)) for k,v in expected.items()),"actual requested post options")
def state(s,case,frame):
    need(set(s)=={"size","ray","scene","nodes","frame","post"} and s["size"]==list(SIZE) and s["nodes"]==1 and type(s["frame"]) is int and s["frame"]==frame,"actual owner viewport/frame/node count")
    effect_match(s["post"],effects(case));doc=json.loads(s["scene"])
    camera=doc["camera"]
    need(camera["eye"]==[0,0,3] and camera["target"]==[0,0,0] and camera["up"]==[0,1,0] and all(close(camera[k],v) for k,v in dict(fov_y=.8,aspect=1.25,near=.1,far=20).items()),"exact authored camera")
    ray=s["ray"];need(set(ray)=={"origin","direction"} and all(len(v)==3 and all(type(x) in(int,float) and math.isfinite(x) for x in v) for v in ray.values()),"actual finite camera ray")
    x,y,z=ray["direction"];need(x>0>y and z<0 and abs(x*x+y*y+z*z-1)<1e-5 and abs(x/-y-3.125)<5e-5,"analytic off-center perspective ray")
    need(len(doc["nodes"])==len(doc["materials"])==len(doc["meshes"])==1,"explicit one-mesh scene export")
    node=doc["nodes"][0];mat=doc["materials"][0];mesh=doc["meshes"][0]
    need(node["name"]=="same white left quad" and node["visible"] and node["mesh"]==0 and node["material"]==0 and node["parent"] is None and node["translation"]==[0,0,0] and node["rotation"]==[0,0,0,1] and node["scale"]==[1,1,1],"authored mesh placement")
    need(mat["unlit"] is True and mat["double_sided"] is True and mat["base_color"]==[1,1,1,1] and mat["blend"] is False,"authored opaque white material")
    need(mesh["positions"]==[-3,-3,0,0,-3,0,0,3,0,-3,3,0] and mesh["indices"]==[0,1,2,0,2,3],"exact authored quad vertices/indices")
    return doc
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
def pixels(raw,clear):
    need(len(raw)==80*64*4,"full physical RGBA size")
    white=black=0
    for y in range(64):
        for x in range(80):
            i=4*(y*80+x);r,g,b,a=raw[i:i+4]
            need(a==255 and max(r,g,b)-min(r,g,b)<=2,"opaque neutral RGBA")
            white+=r>=248;black+=r<=7
            if clear=="white" or x<36:need(min(r,g,b)>=248,"white visible interior")
            elif x>=44:need(max(r,g,b)<=7,"black clear interior")
    return {"bytes":len(raw),"sha256":D(raw),"white":white,"black":black}
def gain(cold,other):
    need(len(cold)==len(other)==80*64*4,"complete gain pixels")
    changed=maximum=total=wrong=0
    for y in range(64):
        for x in range(80):
            i=4*(y*80+x);delta=other[i]-cold[i]
            if abs(delta)>2:
                if x<36 or x>=44 or delta<0:wrong+=1
                else:changed+=1;maximum=max(maximum,delta);total+=delta
    return {"pixels":changed,"maxGain":maximum,"totalGain":total,"wrong":wrong}
def outcome(rows,raws,backend):
    def eq(a,b):return raws[a]==raws[b]
    def flag(n):return rows[n]["trace"]["flags"][0]
    if backend=="webgl2":
        need(eq("gl2-cold","gl2-b1") and eq("gl2-a1","gl2-a2"),"actual GL2 switch equality")
        return dict(classification="healthy_control",sensitivity=None,target=None)
    for n,v in {"cold-b1":0,"cold-b2":1,"same-a1":0,"same-a2":1,"same-black1":1,"same-black2":1,"switch-a1":0,"switch-a2":1,"switch-b2":1,"zero-cold":0,"zero-a2":1}.items():
        need(flag(n)==v,"actual temporal warm/first history guard "+n)
    need(all(eq("same-a1",n) for n in ("same-a2","switch-a1","switch-a2","switch-a3")),"all-white warm/switch-back controls")
    for kind in ("disabled","zero"):
        need(eq(kind+"-cold",kind+"-b1") and eq(kind+"-a1",kind+"-a2"),"disabled/zero control same-backend pixel invariance")
    need(all(flag(n)==0 for n,_,_ in PLANS["disabled"]),"disabled zero validity")
    need(all(rows[n]["trace"]["uniformWithoutHistorySha256"]==rows["cold-b1"]["trace"]["uniformWithoutHistorySha256"] for n in ("same-black1","switch-b1","switch-b2")),"same exact native camera/effect uniform excluding history flags")
    sensitivity=gain(raws["cold-b1"],raws["same-black1"])
    need(sensitivity["pixels"]>=32 and sensitivity["maxGain"]>=16 and sensitivity["wrong"]==0,"actual TAA sensitivity required")
    target=gain(raws["cold-b1"],raws["switch-b1"])
    red=flag("switch-b1")==flag("switch-a3")==1 and eq("switch-b1","same-black1") and target["pixels"]>=32 and target["maxGain"]>=16 and target["wrong"]==0
    green=flag("switch-b1")==flag("switch-a3")==0 and eq("switch-b1","cold-b1")
    need(red!=green and (red or green),"unexplained or mixed temporal outcome")
    need(flag("zero-a1")==flag("zero-b1")==int(red),"zero blend valid TAA history-control owner policy")
    return dict(classification="confirmed_guarded_red" if red else "no_gap_observed",sensitivity=sensitivity,target=target)
def native_trace(trace,backend,case,uniform):
    if backend=="webgl2":
        need(uniform is None and trace==dict(encoders=0,finished=0,taaPasses=0,writes=[],submissions=[],order=[],errors=[],flags=None,blend=None,uniformWithoutHistorySha256=None),"actual GL2 no advanced WebGPU trace")
        return
    need(uniform is not None and len(uniform)==448 and trace["encoders"]==trace["finished"]==1 and trace["errors"]==[] and trace["order"]==["advanced-write","submit"],"genuine current-device advanced uniform and encoder submission")
    need(trace["writes"]==[dict(label=ADV,offset=0,bufferSize=448,bytes=448,sha256=D(uniform))],"exact raw native uniform write")
    count=0 if case=="disabled" else 1
    submitted=trace["submissions"]
    need(len(submitted)==1 and submitted[0].count(TAA)==trace["taaPasses"]==count,"actual submitted advanced TAA pass")
    need(struct.unpack_from("<2f",uniform,384)==(80.,64.),"actual advanced screen extent")
    blend=struct.unpack_from("<f",uniform,400)[0];flags=list(struct.unpack_from("<4I",uniform,432))
    need(close(blend,0. if case=="zero-blend" else .85) and trace["blend"]==blend and flags[0] in (0,1) and flags[1:]==[0,0,0] and trace["flags"]==flags and trace["uniformWithoutHistorySha256"]==D(uniform[:432]),"exact packed TAA blend/history flag (raw, not report)")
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
def audit(root,exitfile,package_report,package_root):
    m=load(root/"report.json");backend=m["backend"];need(backend in ("webgpu","webgl2"),"actual independently forced lane")
    identity=verify_package(package_root,package_report)
    need(m["schema"]==1 and m["package"]==m["packageAfter"]==identity,"actual exact prior package proven before/after")
    launch=m["launch"];flags=launch["flags"]
    need(isinstance(m["browser"],str) and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+",m["browser"]) and isinstance(m["node"],str),"actual runtime versions")
    if backend=="webgpu":
        need(launch["profile"]=="software-vulkan-headful" and launch["mode"]=="headful-x11" and launch["headless"] is False and "--ozone-platform=x11" in flags and "--disable-vulkan-surface" not in flags and "--use-angle=vulkan" in flags,"explicit actual software Vulkan headed launch")
    else:
        need(launch["profile"]=="default" and launch["mode"]=="headless" and launch["headless"] is True and "--use-angle=swiftshader" in flags,"explicit actual GL2 control launch")
    need([c["case"] for c in m["cases"]]==cases(backend),"complete separate native case set")
    expect={"report.json"};rows={};raws={};request_cursor=0;uniform_hashes={};image_hashes={}
    for c in m["cases"]:
        case=c["case"];directory=root/case;plan=PLANS[case];expect.add(case+"/case-report.json")
        need(load(directory/"case-report.json")==c and c["pass"] is True and c["reached"]=="finished" and c["cleanup"] is True and c["errors"]==[],"complete independent case + restored hooks")
        need(c["requestStart"]==request_cursor and c["requestEnd"]>=request_cursor,"exact case request partition")
        req=m["requests"][request_cursor:c["requestEnd"]];request_cursor=c["requestEnd"]
        req_paths=[r["path"] for r in req];need(all(r["method"]=="GET" for r in req) and sorted(q for q in req_paths if q!="/favicon.ico")==sorted(REQUESTS) and req_paths.count("/favicon.ico")<=1,"actual installed module HTTP requests exactly once per fresh page")
        names=list(dict.fromkeys(owner for _,owner,_ in plan));initial=c["initial"]
        need(initial["owners"]==names and list(initial["initial"])==names and initial["effects"]==effects(case),"actual independent owner set and requested options")
        ready(initial["native"],backend);prior=initial["initial"]
        for s in prior.values():state(s,case,0)
        need(len(c["frames"])==len(plan),"complete actual frames")
        colors={}
        for f,(name,owner,clear) in zip(c["frames"],plan):
            need((f["name"],f["owner"],f["clear"])==(name,owner,clear) and f["fence"]==backend,"exact draw order/native fence")
            need(list(f["before"])==list(f["after"])==names,"independent owner state inventory")
            for k in names:
                before=f["before"][k];after=f["after"][k];old=prior[k]
                doc=state(before,case,old["frame"]);state(after,case,old["frame"]+int(k==owner))
                need(after==dict(before,frame=old["frame"]+int(k==owner)),"exact post-draw unaffected scene/ray/viewport/other frame counts")
                if k==owner:
                    olddoc=json.loads(old["scene"]);newdoc=dict(olddoc,clear=[1,1,1,1] if clear=="white" else [0,0,0,1])
                    need(doc==newdoc and all(before[a]==old[a] for a in old if a!="scene"),"sole intended selected-owner clear change")
                else:need(before==old,"other owner not changed between captures")
            prior=f["after"]
            stats=f["stats"];need(stats["instances"]==stats["drawCalls"]==1 and stats["triangles"]==2 and stats["shadowDrawCalls"]==0,"actual mesh submission work")
            ready(f["ready"],backend);ready(f["afterCapture"],backend)
            raw=(directory/(name+".rgba")).read_bytes();png=(directory/(name+".png")).read_bytes()
            w,h,decoded=decode_png(png);need((w,h)==SIZE and decoded==raw,"independent actual PNG decode equals full raw RGBA")
            need(f["image"]==dict(pixels(raw,clear),pngSha256=D(png)),"exact image byte hash/interior checks")
            uniform=(directory/(name+".uniform.bin")).read_bytes() if backend=="webgpu" else None
            native_trace(f["trace"],backend,case,uniform)
            if uniform is not None:
                expect.add(case+"/"+name+".uniform.bin");uniform_hashes[name]=D(uniform)
            expect.update({case+"/"+name+".rgba",case+"/"+name+".png"});image_hashes[name]=D(raw)
            rows[name]=f;raws[name]=raw
        ready(c["final"],backend)
    need(request_cursor==len(m["requests"]),"no unaccounted actual served requests")
    need(not any(p.is_symlink() for p in root.rglob("*")) and {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}==expect,"exact raw receipt inventory")
    result=outcome(rows,raws,backend);kind=result["classification"];need(m["result"]==result,"independent actual raw classification agrees")
    rc=int(exitfile.read_text().strip())
    status={"confirmed_guarded_red":"OBSERVED_CROSS_ENGINE_TAA_HISTORY","no_gap_observed":"TEMPORAL_OWNER_ISOLATED","healthy_control":"GL2_TEMPORAL_OWNER_CONTROL"}[kind]
    need(m["status"]==status and m["pass"] is (kind!="confirmed_guarded_red") and rc==(1 if kind=="confirmed_guarded_red" else 0),"precise process outcome; not arbitrary failure")
    return dict(schema=1,reference=REFERENCE,backend=backend,classification=kind,classificationVerified=True,targetPass=kind!="confirmed_guarded_red",
                cases=len(m["cases"]),frames=len(rows),png=len(rows),rgba=len(raws),uniforms=len(uniform_hashes),requests=request_cursor,
                rawFiles=len(expect),result=result,imageSha256=image_hashes,uniformSha256=uniform_hashes,rawSha256={n:D((root/n).read_bytes()) for n in sorted(expect)},reportSha256=D((root/"report.json").read_bytes()))
def pure():
    white=bytes([255])*80*64*4
    black=bytes(c for _ in range(64) for x in range(80) for c in ([255]*4 if x<40 else [0,0,0,255]))
    bleed=bytearray(black)
    for y in range(64):i=4*(y*80+40);bleed[i:i+3]=bytes([180]*3)
    bleed=bytes(bleed);rows={};raws={}
    for plan in PLANS.values():
        for n,_,c in plan:
            rows[n]={"trace":{"flags":[0,0,0,0],"uniformWithoutHistorySha256":"synthetic-input"}};raws[n]=white if c=="white" else black
    for n in ("cold-b2","same-a2","same-black1","same-black2","switch-a2","switch-b1","switch-b2","switch-a3","zero-a1","zero-a2","zero-b1"):rows[n]["trace"]["flags"][0]=1
    raws["same-black1"]=raws["switch-b1"]=bleed
    need(outcome(rows,raws,"webgpu")["classification"]=="confirmed_guarded_red","positive red pure")
    need(outcome(rows,raws,"webgl2")["classification"]=="healthy_control","positive GL2 pure")
    for n in ("switch-b1","switch-a3","zero-a1","zero-b1"):rows[n]["trace"]["flags"][0]=0
    raws["switch-b1"]=black;need(outcome(rows,raws,"webgpu")["classification"]=="no_gap_observed","positive isolated pure")
    failures=0
    for n,b in (("same-black1",black),("switch-b1",bleed),("zero-b1",bleed),("disabled-b1",bleed)):
        old=raws[n];raws[n]=b
        try:outcome(rows,raws,"webgpu")
        except ValueError:failures+=1
        else:raise AssertionError("negative accepted")
        raws[n]=old
    rows["switch-b1"]["trace"]["uniformWithoutHistorySha256"]="different-camera"
    try:outcome(rows,raws,"webgpu")
    except ValueError:failures+=1
    else:raise AssertionError("different camera accepted")
    rows["switch-b1"]["trace"]["uniformWithoutHistorySha256"]="synthetic-input"
    u=bytearray(448);struct.pack_into("<2f",u,384,80,64);struct.pack_into("<f",u,400,.85)
    uf=bytes(u);trace=dict(encoders=1,finished=1,taaPasses=1,writes=[dict(label=ADV,offset=0,bufferSize=448,bytes=448,sha256=D(uf))],
                         submissions=[[TAA]],order=["advanced-write","submit"],errors=[],flags=[0,0,0,0],blend=struct.unpack_from("<f",uf,400)[0],uniformWithoutHistorySha256=D(uf[:432]))
    native_trace(trace,"webgpu","cold",uf)
    for bad,b in ((dict(trace,taaPasses=0),uf),(dict(trace,flags=[1,0,0,0]),uf),(dict(trace,submissions=[[]]),uf),(trace,uf[:-1]),(dict(trace,order=["submit","advanced-write"]),uf)):
        try:native_trace(bad,"webgpu","cold",b)
        except ValueError:failures+=1
        else:raise AssertionError("negative native guard accepted")
    print(json.dumps(dict(pureGuard=True,positive=4,negative=failures,scope="synthetic arrays/bytes only; no product/browser runtime")))
if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:pure()
    else:
        need(len(sys.argv)==6,"usage: raw-dir exit-file receipt-json exact-package-report installed-package-dir")
        receipt=Path(sys.argv[3])
        try:
            result=audit(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[4]),Path(sys.argv[5]))
            receipt.write_text(json.dumps(result,indent=2)+"\n");print(json.dumps({k:result[k] for k in ("classification","targetPass","cases","frames","png","rgba","uniforms")}))
        except Exception as e:
            receipt.write_text(json.dumps({"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False,"error":str(e)},indent=2)+"\n")
            raise
