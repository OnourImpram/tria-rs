#!/usr/bin/env python3
"""R39 independent raw first-lost-render engine viewport classifier.
Only bounded archive evidence and exact package/fixture references; no renderer,
browser, native module, synthetic lost event, or network execution.
"""
import hashlib,json,math,re,struct,sys,zlib
from pathlib import Path
REFERENCE={
  "commit": "69b8a755554b7fd90c144fede2c0e7d691866d0d",
  "tree": "3890c8cd37ad6c0988068bda9f99a21178ca29c3",
  "buildSource": "d55de736fbfe953dd08545937e8ac6243c4eaf86",
  "buildHelper": "79d73e9170681838342026eaca3f111929c739b1",
  "freshRun": 51693804300,
  "freshJob": 159798443814,
  "artifactId": 17813265103,
  "archiveSha256": "9e89646818cfc176154f9df75863dd8f21bd68958161175456143d3934f63717",
  "npmSha256": "e1f6cc2ad9b1a134519dae8f8243911c184d24f5805e6e9165e471758b20521e",
  "npmBytes": 2426319,
  "npmReportSha256": "7ad3ff60fc2a33ea046de2eff1446a620a0ee55936b07541eb49a1cc7988b852",
  "npmMembers": 65,
  "unpackedBytes": 7519416,
  "bindingSha256": "085b32975d3772aed7dd4a85f03a1f1c788c226fc32ee7af1ffe9f58fa2257e0",
  "bindingInputSha256": "47ec9dcb6d391851d61045ad5f1c570b7940813def47ac6318d985382c7c4dbf",
  "bindingInputs": 208,
  "bindingOutputs": 11,
  "stampSha256": "611bfff8310085a4395ffc43dd6a26fcac78edd76622e6e67fe2924e1c754304",
  "gpuBlob": "40ffb8dccc9ede33c123fb400dec0a1e4957dfe4",
  "gpuSourceSha256": "8a71a7664891511868629f46fac1ba2802d5ff8b155e5215a1e834eb48c0c86c",
  "gpuSourceBytes": 17426,
  "typesBlob": "c4b37b75b269eaaa9974dbce2ddeb2bccfcea948",
  "typesSourceSha256": "0d7f68ba8269c3dbe103c504b908f70016ee7a2e20de1eb6386f2d63a31a9a1e",
  "typesSourceBytes": 29279,
  "gpuJsSha256": "e73869b368a5e816083a4bd1094526bed07e0bfca8517dda765980b55777eb76",
  "cpuWasmSha256": "577befb04d307b1da0beec97ea13bab7d82e21f66925e2615eed71316f48b389",
  "gpuWasmSha256": "576380640aebba194e2e91d8526268d26ec850b5d947a7d40fccf9e93e421905",
  "sourceInputs": {
    "crates/tria-wasm/src/gpu.rs": "c159306ca0fc3b0ee26245855390fa0c95c98265c03848cd038e0de7367fc491",
    "crates/tria-wasm/src/lib.rs": "80daaba175cf8c5b51ab63031e428115aa4cef35bb8de85ac6b261bd50a3cb12",
    "crates/tria-wgpu/src/presenter.rs": "ff6de6c15d4f614d6a7d3c7bc9b9b07562a65a2c00cfb04524a77967a9f708bd",
    "crates/tria-wgpu/src/gpu.rs": "84dc28614e00d4c27322526533519a062665d9998253e19e27a84fff3011f032"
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
            need((w,h) in ((65,65),(97,65),(81,49)) and bits==8 and typ in (2,6) and (comp,filt,inter)==(0,0,0),'unsupported or unsafe screenshot encoding')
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

OUTER=[97,65];INNER=[81,49]
PHASES=["original","healthy-reference","target-before","target-after","already-before","already-after","restored-reference"]
GPU_PHASES=["original","healthy-reference","restored-reference"]
def cases(backend):return ["cross-size","same-size"]if backend=="webgpu"else["cross-size"]
def load(p):return json.loads(p.read_bytes(),parse_constant=lambda v:(_ for _ in()).throw(ValueError(v)))
def typed(e):return isinstance(e,dict)and e.get("name")=="TriaGpuError"and e.get("code")=="device_lost"and bool(e.get("message"))
def view(s):return {k:s[k]for k in("size","ray","scene","nodes")}
def classify(q):
    if q["controlsPass"]is not True or q["actualLossBarrier"]is not True or not typed(q["error"]):return "inconclusive"
    backend,case=q["backend"],q["case"]
    if backend not in("webgpu","webgl2")or case not in cases(backend):return "inconclusive"
    before,after,ref=q["before"],q["after"],q["reference"]
    if before["size"]!=(OUTER if case=="same-size"else INNER)or ref["size"]!=OUTER or after["frame"]!=before["frame"]or before["nodes"]!=1 or after["nodes"]!=1 or not all(q[k]for k in("beforeCpu","afterCpu","referenceCpu")):return "inconclusive"
    if case=="cross-size"and before["ray"]==ref["ray"]:return "inconclusive"
    unchanged=view(before)==view(after)and q["beforeCpu"]==q["afterCpu"]
    if unchanged:return "no_gap_observed"if backend=="webgpu"and case=="cross-size"else "healthy_control"
    mutated=view(after)==view(ref)and q["afterCpu"]==q["referenceCpu"]and before["ray"]!=after["ray"]
    return "confirmed_guarded_red"if backend=="webgpu"and case=="cross-size"and mutated else "inconclusive"
def state(s,extent=None,frame=None):
    need(set(s)=={"size","ray","scene","nodes","frame"}and s["size"]in(INNER,OUTER)and s["nodes"]==1 and type(s["frame"])is int and 0<=s["frame"]<=4,"actual bounded engine state")
    if extent is not None:need(s["size"]==extent,"actual engine extent")
    if frame is not None:need(s["frame"]==frame,"actual engine frame count")
    need(isinstance(json.loads(s["scene"]),dict),"actual scene export")
    ray=s["ray"];need(set(ray)=={"origin","direction"}and all(len(ray[k])==3 and all(type(v)in(int,float)and math.isfinite(v)for v in ray[k])for k in ray),"finite actual camera ray")
    x,y,z=ray["direction"];w,h=s["size"]
    need(x>0 and y<0 and z<0 and abs(x*x+y*y+z*z-1)<1e-5 and abs(x/(-y)-2.5*w/h)<5e-5,"offcenter analytic perspective ray encodes actual physical aspect")
    return s
def gpu_state(s,backend,want):
    need(s["state"]==want and s["backend"]==backend and ("WebGPU"if backend=="webgpu"else"WebGL2")in s["label"] and s["fallback"]is None and s["sameCanvas"] is True and s["documentHidden"]is False,"actual visible forced native owner")
    need(s["desired"]==s["canvas"]==OUTER and (s["error"]is None if want=="ready"else typed(s["error"])),"actual native physical extent and typed ready/lost")
def diagnostic(d,backend,device_count,old=None):
    need(d["schema"]==1 and d["deviceCount"]==device_count and d["dropped"]==0 and d["firstError"]is None,"exact native diagnostic identities")
    e=d["events"];need(d["eventCount"]==len(e)and [x["index"]for x in e]==list(range(1,len(e)+1))and all(a["ms"]<=b["ms"]for a,b in zip(e,e[1:])),"native diagnostic ordering and no dropped events")
    need(not any(x["kind"]in("observer-unavailable","loss-observation-rejected","uncaptured-error")for x in e),"no unexpected native diagnostic")
    cfg=[x for x in e if x["kind"]=="configured"];ids=list(dict.fromkeys(x["device"]for x in cfg))
    loss=[x for x in e if x["kind"]=="device-lost"];destroy=[x for x in e if x["kind"]=="device-destroy-call"]
    if backend=="webgpu":
        need(d["hooks"]["canvasConfigure"]==d["hooks"]["deviceDestroy"]=="installed"and d["contextCount"]==1 and len(ids)==device_count,"genuine configured WebGPU native handles")
        need(len(set(x["context"]for x in cfg))==1,"same actual canvas context")
        if old is None:need(not loss and not destroy and d["firstLoss"]is None,"initial clean WebGPU device")
        else:
            need(len(loss)==1 and d["firstLoss"]==loss[0]and loss[0]["reason"]=="destroyed"and loss[0]["device"]==old==ids[0],"one genuine intentional native WebGPU loss")
            need(destroy and destroy[0]["index"]<loss[0]["index"]and all(x["device"]==old for x in destroy),"actual destroy call before native loss")
            if device_count==2:need(ids[1]!=old and next(x["index"]for x in cfg if x["device"]==ids[1])>loss[0]["index"],"replacement native device configured after genuine loss")
    else:need(device_count==0 and not cfg and not loss and not destroy and d["firstLoss"]is None,"actual GL2 path, no substituted WebGPU device")
    return ids
def describe(raw,size,red):
    w,h=size;need(len(raw)==w*h*4 and all(raw[i+3]==255 for i in range(0,len(raw),4)),"actual bounded full opaque RGBA")
    p=4*((h//2)*w+w//2);center=list(raw[p:p+4]);non=sum(bool(raw[i]or raw[i+1]or raw[i+2])for i in range(0,len(raw),4))
    need(center==([255,0,0,255]if red else[0,255,0,255])and 0<non<w*h,"actual distinct red/green nonblank geometry")
    return {"bytes":len(raw),"sha256":D(raw),"nonBlank":non,"center":center}
def check_frame(root,f,backend,name,owner,prior_count,extent=None):
    need(f["name"]==name and f["engine"]==owner,"exact actual frame owner")
    before=state(f["before"],None,prior_count);after=state(f["after"],extent,prior_count+(2 if name in GPU_PHASES else 1))
    b=(root/(name+"-cpu.rgba")).read_bytes()
    scene=(root/(name+".scene.json")).read_bytes()
    need(describe(b,after["size"],name=="original")==f["cpu"]and scene==after["scene"].encode()and len(scene)==f["sceneBytes"]and D(scene)==f["sceneSha256"],"actual whole CPU/reference pixels and exact scene bytes")
    if name in GPU_PHASES:
        mid=state(f["afterGpu"],OUTER,prior_count+1)
        need(view(mid)==view(after)and f["fence"]==backend and f["backend"]==backend and ("WebGPU"if backend=="webgpu"else"WebGL2")in f["label"]and f["physical"]==OUTER,"actual native frame and queue/compositor fence")
        need(all(f["stats"][k]>0 for k in("instances","triangles","drawCalls")),"actual geometry stats")
        gpu=(root/(name+"-gpu.rgba")).read_bytes();png=(root/(name+".png")).read_bytes()
        w,h,pixels=decode_png(png);need([w,h]==OUTER and pixels==gpu and {**describe(gpu,OUTER,name=="original"),"pngSha256":D(png)}==f["gpu"],"independently decoded native screenshot exactly equals archived GPU RGBA")
    else:need(view(before)==view(after)and "afterGpu"not in f and "stats"not in f and "gpu"not in f,"explicit CPU frame only")
    return f
def verify_case(root,row,backend,case):
    need(row["case"]==case and row["pass"]is True and row["reached"]=="finished"and row["errors"]==[]and not row.get("error"),"actual complete case and clean page/cleanup")
    need(row==load(root/"case-report.json"),"exact duplicate raw case report")
    expected={"case-report.json"}|{n+s for n in PHASES for s in ("-cpu.rgba",".scene.json")}|{n+s for n in GPU_PHASES for s in ("-gpu.rgba",".png")}
    need(len(expected)==21 and set(p.name for p in root.iterdir())==expected and all(p.is_file()and not p.is_symlink()for p in root.iterdir()),"all exact independent raw case files")
    target_size=OUTER if case=="same-size"else INNER
    plan=list(zip(PHASES,["A","healthy","B","B","rescue","rescue","rescue"],[0,0,0,1,0,1,2],[OUTER,OUTER,target_size,None,INNER,INNER,OUTER],strict=True))
    need(len(row["frames"])==7,"seven explicit actual capture phases")
    a,h,b,t,cb,ca,r=[check_frame(root,f,backend,*x)for f,x in zip(row["frames"],plan,strict=True)]
    need(h["before"]["size"]==target_size and r["before"]["size"]==INNER and view(h["before"])==view(b["before"]),"actual healthy independent initial view and same scene")
    need(a["gpu"]["sha256"]!=h["gpu"]["sha256"]and a["cpu"]["sha256"]!=h["cpu"]["sha256"],"distinct actual unrelated original scene control")
    need(h["gpu"]==r["gpu"]and h["cpu"]==r["cpu"]and h["sceneSha256"]==r["sceneSha256"]and view(h["after"])==view(r["after"]),"actual restored successful frame exactly matches independent healthy prior reference")
    loss=row["loss"];need(loss["attempted"]is True and loss["returned"]is False and typed(loss["rejection"]),"actual first native entry typed loss with no returned frame")
    barrier=loss["barrier"];need(barrier=={"observed":True,"gpu":loss["prior"],"nativeLoss":True,"nativeEventCount":0,"callbackCount":0},"genuine actual first-operation ready barrier")
    gpu_state(loss["prior"],backend,"ready");gpu_state(loss["afterGpu"],backend,"lost")
    old=loss["oldId"]
    if backend=="webgpu":
        need(loss["reason"]=="destroyed" and type(old)is int and old>0,"actual native destroyed reason")
        need(diagnostic(loss["beforeTrace"],backend,1)==[old]and diagnostic(loss["beforeTargetTrace"],backend,1,old)==[old]and diagnostic(loss["afterTrace"],backend,1,old)==[old],"actual already observed sticky native loss before first target render")
    else:
        need(loss["reason"]=="WEBGL_lose_context"and old is None,"real native GL2 extension")
        for k in("beforeTrace","beforeTargetTrace","afterTrace"):diagnostic(loss[k],backend,0)
    need(loss["nativeEventsAtReturn"]==[],"no fabricated or prematurely dispatched native loss event")
    need(loss["before"]==loss["immediate"]==b["after"] and loss["after"]==t["before"] and loss["after"]["frame"]==loss["before"]["frame"]==1,"no frame returned, direct before/immediate-after actual B snapshots")
    need(loss["independentOwners"]["A"]==a["after"]and loss["independentOwners"]["healthy"]==h["after"]and loss["independentOwners"]["rescue"]==cb["before"],"independent live owners unchanged around target")
    callback=loss["callback"];need(callback["kind"]=="lost"and callback["phase"]=="first-render"and typed(callback["error"])and callback["gpu"]==loss["afterGpu"],"exact one synchronous typed SDK lost callback")
    already=row["already"];need(already["returned"]is False and typed(already["rejection"])and already["prior"]==already["afterGpu"]==loss["afterGpu"]and cb["after"]==already["before"]==already["after"]==ca["before"]and cb["cpu"]==ca["cpu"]and cb["sceneSha256"]==ca["sceneSha256"],"already-lost no raw independent engine preserved")
    restored=row["restore"];gpu_state(restored["ready"],backend,"ready")
    before,after=restored["before"],restored["after"]
    need(before==after=={"A":a["after"],"B":t["after"],"healthy":h["after"],"rescue":ca["after"]}and r["before"]==after["rescue"],"actual restore before draw leaves every live engine unchanged")
    callbacks=restored["callbacks"];need(len(callbacks)==2 and callbacks[0]==callback and callbacks[1]=={"kind":"restored","phase":"manual-restore","gpu":restored["ready"]},"one actual lost and one restored SDK callback")
    if backend=="webgpu":
        need(restored["distinctRestoredWebGPU"]is True and restored["nativeSameGL2"]is None and restored["nativeEvents"]==[],"actual replacement WebGPU device")
        ids=diagnostic(restored["diagnostic"],backend,2,old)
    else:
        need(restored["nativeSameGL2"]is True and restored["distinctRestoredWebGPU"]is None,"same actual returned GL2 context")
        events=restored["nativeEvents"];need(len(events)==2,"exact actual native GL2 loss/return")
        e0,e1=events;need(e0=={"type":"webglcontextlost","isTrusted":True,"cancelable":True,"defaultPrevented":True,"nativeLost":True,"sdkState":"lost","callbacks":1},"genuine trusted native loss event after first same-task target")
        need(e1["type"]=="webglcontextrestored"and e1["isTrusted"]is True and e1["nativeLost"]is False and e1["sdkState"]=="lost"and e1["callbacks"]==1,"genuine native context return before explicit SDK restoration")
        ids=diagnostic(restored["diagnostic"],backend,0)
    final=row["final"];need(final["gpu"]==restored["ready"]and final["callbacks"]==callbacks and final["nativeEvents"]==restored["nativeEvents"]and final["engines"]=={**after,"rescue":r["after"]},"exact final precleanup healthy live owners")
    need(diagnostic(final["diagnostic"],backend,2 if backend=="webgpu"else 0,old)==ids,"actual final native identities unchanged after successful draw")
    target={"backend":backend,"case":case,"controlsPass":True,"actualLossBarrier":barrier["observed"],"error":loss["rejection"],"before":loss["before"],"after":loss["after"],"reference":h["after"],"beforeCpu":b["cpu"]["sha256"],"afterCpu":t["cpu"]["sha256"],"referenceCpu":h["cpu"]["sha256"]}
    need(target==row["target"],"independently reconstructed complete target from actual raw captures and state")
    cl=classify(target);need(cl!="inconclusive"and cl==row["classification"],"specific actual result, not generic failure")
    return {"case":case,"classification":cl,"target":target,"nativeDevices":ids,"nativeEvents":restored["nativeEvents"],"rawSha256":{n:D((root/n).read_bytes())for n in sorted(expected)}}
def self_test():
    before={"size":INNER,"ray":[1,0],"scene":"sceneA","nodes":1,"frame":1}
    reference={"size":OUTER,"ray":[2,0],"scene":"sceneB","nodes":1,"frame":2}
    after={**reference,"frame":1}
    red={"backend":"webgpu","case":"cross-size","controlsPass":True,"actualLossBarrier":True,"error":{"name":"TriaGpuError","code":"device_lost","message":"deliberate native loss"},"before":before,"after":after,"reference":reference,"beforeCpu":"before","afterCpu":"reference","referenceCpu":"reference"}
    green={**red,"after":before,"afterCpu":"before"}
    same={**green,"case":"same-size","before":after,"after":after,"beforeCpu":"reference","afterCpu":"reference"}
    need([classify(q)for q in (red,green,same,{**green,"backend":"webgl2"})]==["confirmed_guarded_red","no_gap_observed","healthy_control","healthy_control"],"four exact classifier states")
    for q in ({**red,"actualLossBarrier":False},{**red,"controlsPass":False},{**red,"error":{"name":"Error","code":"device_lost","message":"wrong class"}},{**red,"error":{"name":"TriaGpuError","code":"gpu_error","message":"wrong code"}},{**red,"after":{**after,"frame":2}},{**red,"afterCpu":"wrong"},{**red,"after":{**after,"ray":[3,0]}},{**red,"backend":"webgl2"},{**green,"reference":{**reference,"ray":before["ray"]}},{**red,"after":{**after,"scene":"wrong"}}):
        need(classify(q)=="inconclusive","ten negative classifier controls")
    # Separate numeric guard controls, not renderer output: the ray must encode physical aspect.
    def analytic(size):
        w,h=size;v=[.625*(w/h)*math.tan(.5),-.25*math.tan(.5),-1.]
        n=math.sqrt(sum(x*x for x in v))
        return {"size":size,"ray":{"origin":[0,0,4],"direction":[x/n for x in v]},"scene":"{}","nodes":1,"frame":1}
    state(analytic(INNER));state(analytic(OUTER))
    bad=analytic(INNER);bad["ray"]=analytic(OUTER)["ray"]
    try:state(bad)
    except ValueError:pass
    else:raise ValueError("wrong aspect pure negative accepted")
    print("Pure classifier: four exact states, ten inconclusive controls, plus two analytic perspective rays and one wrong-aspect rejection; no product/browser.")
def main():
    backend=sys.argv[1];root,exitfile,logfile,out=map(Path,sys.argv[2:])
    rc=int(exitfile.read_text().strip());r={"schema":1,"backend":backend,"classification":"inconclusive","classificationVerified":False,"targetPass":False,"originalExit":rc}
    try:
        need(backend in("webgpu","webgl2"),"exact forced backend")
        names=cases(backend);need(set(p.name for p in root.iterdir())=={"report.json",*names}and all(not p.is_symlink()for p in root.iterdir()),"complete expected actual page inventory")
        raw=load(root/"report.json");need(raw["schema"]==1 and raw["backend"]==backend and not raw.get("error"),"actual complete forced browser report")
        package={"reference":REFERENCE,"members":REFERENCE["npmMembers"],"exactAllBytes":True};need(raw["package"]==raw["packageAfter"]==package,"exact baseline installed package pre/post")
        launch=raw["launch"];need((launch["profile"],launch["mode"],launch["headless"])==(("software-vulkan-headful","headful-x11",False)if backend=="webgpu"else("default","headless",True)),"exact actual required launch profile")
        if backend=="webgpu":need("--ozone-platform=x11"in launch["flags"]and "--disable-vulkan-surface"not in launch["flags"],"actual headed software Vulkan flags")
        else:need("--use-angle=swiftshader"in launch["flags"],"actual default GL2 software flags")
        need(re.fullmatch(r"\d+\.\d+\.\d+\.\d+",raw["browser"])and re.fullmatch(r"v\d+\.\d+\.\d+",raw["node"]),"actual browser/Node versions")
        need([x["case"]for x in raw["cases"]]==names,"exact forced independent cases")
        result=[verify_case(root/n,q,backend,n)for n,q in zip(names,raw["cases"],strict=True)]
        req=raw["requests"];last=0
        for q in raw["cases"]:
            need(q["requestStart"]==last and type(q["requestEnd"])is int and q["requestEnd"]>last,"exact contiguous independent case routes")
            rows=req[last:q["requestEnd"]];last=q["requestEnd"];need(all(x["method"]=="GET"and (x["path"]in("/","/favicon.ico")or x["path"].startswith(("/dist/","/wasm/")))for x in rows),"only local actual package requests")
            paths=[x["path"]for x in rows]
            need(paths.count("/")==1 and paths.count("/wasm/tria_wasm_gpu_bg.wasm")==1 and "/wasm/tria_wasm_bg.wasm"not in paths and "/dist/gpu.js"in paths,"actual GPU-capable module entry only")
        need(last==len(req),"all actual HTTP routes accounted")
        logs=logfile.read_text().splitlines()
        need([json.loads(l.split(" ",1)[1])for l in logs if l.startswith("R39_LOST_RENDER_FRAME ")]==[f for q in raw["cases"]for f in q["frames"]],"all actual logged frame receipts exact")
        need([json.loads(l.split(" ",1)[1])for l in logs if l.startswith("R39_LOST_RENDER_CASE ")]==[{"case":q["case"],"classification":q["classification"],"pass":True,"reached":"finished"}for q in raw["cases"]],"all actual logged cases exact complete")
        cs=[q["classification"]for q in result]
        if backend=="webgpu":
            need(cs[1:]==["healthy_control"],"actual same-size healthy control")
            if cs[0]=="confirmed_guarded_red":status,want_rc,passed="OBSERVED_LOST_RENDER_MUTATED_VIEWPORT",1,False
            elif cs[0]=="no_gap_observed":status,want_rc,passed="LOST_RENDER_PRESERVED_VIEWPORT",0,True
            else:raise ValueError("inconclusive cross-size WebGPU")
            classification=cs[0]
        else:
            need(cs==["healthy_control"],"actual GL2 positive native loss control")
            status,want_rc,passed,classification="GL2_ACTUAL_LOST_RENDER_PRESERVED",0,True,"healthy_control"
        need((raw["status"],raw["pass"],rc)==(status,passed,want_rc),"strict case-specific status and actual exit")
        need(json.loads(next(l for l in reversed(logs)if l.strip()))=={"status":status,"pass":passed,"cases":len(names)},"exact actual terminal status")
        r.update(classification=classification,classificationVerified=True,targetPass=passed,actualCases=len(names),healthyControls=sum(q=="healthy_control"for q in cs),actualIntentionalNativeLosses=len(names),
                 actualPngFiles=3*len(names),actualRgbaFiles=10*len(names),actualSceneFiles=7*len(names),browser=raw["browser"],node=raw["node"],cases=result,reportSha256=D((root/"report.json").read_bytes()),logSha256=D(logfile.read_bytes()))
    except Exception as e:r["validationError"]=str(e)or type(e).__name__
    out.write_text(json.dumps(r,indent=2)+"\n");print(json.dumps(r,indent=2))
    return 0 if r["classificationVerified"]else 1
if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:self_test()
    else:sys.exit(main())
