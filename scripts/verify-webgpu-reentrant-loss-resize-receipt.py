#!/usr/bin/env python3
"""Independent R38 real WebGPU reentrant loss-resize raw classifier.\nNo rendering or product execution. Exact final R37 package separately pinned.\n"""
import collections,hashlib,json,re,struct,sys,zlib
from pathlib import Path
REFERENCE={
  "commit": "ad9391c249681ae1e474d73f525ccce0743fa429",
  "tree": "4f368c6d51dc3984a185db03366bf5dfb9e7c2e6",
  "buildSource": "3866ea578f4c166d902fecfe8b968daa84f5b159",
  "buildHelper": "7ae746a367127d71fccc25dc877a98ed3ccf87aa",
  "freshRun": 51684138710,
  "freshJob": 159766459222,
  "artifactId": 17809170179,
  "archiveSha256": "61b700f92a1ae23603ed693e09e5bcc7349f36059adbf0b010e187eea5f266a5",
  "npmSha256": "f9d87a9b4f9ad3603427730bc4a7f260a1a1690e01fb970a8ac0363fd67dceae",
  "npmBytes": 2424756,
  "npmReportSha256": "71d6725b1d4bfbc44fd4edbab71a9113bbf33a7275c1f5e492714de8fffadc5d",
  "npmMembers": 65,
  "unpackedBytes": 7514323,
  "bindingSha256": "ed71c6dd20b1fb5a2e983e9853bdb2e2e08978de0d37d445b762e0449fab58b4",
  "bindingInputSha256": "b6e4fcd16123fee4e7b167b13b4fd8394f09a17f8c87544efb7fe50272f191e3",
  "bindingInputs": 208,
  "bindingOutputs": 11,
  "stampSha256": "98b73a0963508303149fe9e9b8e90206e5a4624fed9830eea05dad56a31092d7",
  "gpuBlob": "5d13aaccd8306b60e07ba05398bff786a3af91fb",
  "gpuSourceSha256": "bd3085b089a026536029d79a33e62f653fe462edbf94d9ecf275c6070dd0f2be",
  "gpuSourceBytes": 17214,
  "typesBlob": "c4b37b75b269eaaa9974dbce2ddeb2bccfcea948",
  "typesSourceSha256": "0d7f68ba8269c3dbe103c504b908f70016ee7a2e20de1eb6386f2d63a31a9a1e",
  "typesSourceBytes": 29279,
  "gpuJsSha256": "57511ed5fd3b2f8a2c6c723009272e64d8828540c3898c3beba0064b52cd4824",
  "cpuWasmSha256": "a9c20d7aff576db1136fd2c4c7e50a8d820d2989a72a702121887d522f992b6b",
  "gpuWasmSha256": "ca595b7f53195c27a80097debdaeeb29e4d7c56e3bb5f51030516119f216a568"
}
D=lambda b:hashlib.sha256(b).hexdigest()
def need(v,msg):
    if not v:raise ValueError(msg)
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

INITIAL=[65,65];OUTER=[97,65];INNER=[81,49]
CASES=["nested-on-lost","no-nested","post-return"]
STAGES=["initial","ordinary-outer","ordinary-return","restored","reference-inner","reference-outer"]
def load(p):return json.loads(p.read_bytes(),parse_constant=lambda v:(_ for _ in()).throw(ValueError(v)))
def typed(e,code):return isinstance(e,dict)and e.get("name")=="TriaGpuError"and e.get("code")==code and bool(e.get("message"))
def classify(q):
    if q["controlsPass"]is not True or q["actualLossBarrier"]is not True:return "inconclusive"
    case=q["case"];outer=q["outerReturn"]==OUTER;inner=q["outerReturn"]==INNER
    if case=="nested-on-lost":
        if q["innerReturn"]!=INNER or q["sequence"]!=["outer-start","lost-enter","inner-return","outer-return","restored"] or q["finalDesired"]!=q["outerReturn"] or q["restoredExtent"]!=q["finalDesired"]:return "inconclusive"
        if outer and q["callbackEntry"]==INITIAL:return "confirmed_guarded_red"
        if inner and q["callbackEntry"]==OUTER:return "no_gap_observed"
    elif case in CASES[1:]:
        want=OUTER if case=="no-nested"else INNER
        seq=["outer-start","lost-enter","outer-return"]+(["post-return-resize"]if case=="post-return"else[])+["restored"]
        if outer and q["innerReturn"]is None and q["callbackEntry"]in(INITIAL,OUTER) and q["sequence"]==seq and q["finalDesired"]==want and q["restoredExtent"]==want:return "healthy_control"
    return "inconclusive"
def state(s,want):
    need(s["state"]==want and s["backend"]=="webgpu"and "WebGPU"in s["label"]and s["fallback"]is None and s["sameCanvas"]is True and s["documentHidden"]is False,"actual visible owner forced WebGPU")
    need(type(s["frame"])is int and 0<=s["frame"]<=8 and s["nodes"]==1 and isinstance(json.loads(s["scene"]),dict),"actual native engine/scene/frame")
    need(s["desired"]in(INITIAL,OUTER,INNER)and s["canvas"]in(INITIAL,OUTER,INNER)and s["engine"]in(INITIAL,OUTER,INNER),"bounded physical extents")
    need(s["error"]is None if want=="ready"else typed(s["error"],"device_lost"),"exact ready/lost typed state")
def keep(a,b):
    need(all(a[k]==b[k]for k in("engine","frame","nodes","scene")),"no hidden retained engine/scene/frame change")
def diagnostic(d,devices,old=None,contexts=1):
    need(d["schema"]==1 and d["deviceCount"]==devices and d["contextCount"]==contexts and d["dropped"]==0 and d["firstError"]is None,"exact actual diagnostic identity")
    need(d["hooks"]["canvasConfigure"]==d["hooks"]["deviceDestroy"]=="installed","actual native diagnostic entrypoints installed")
    e=d["events"];need(d["eventCount"]==len(e) and [x["index"]for x in e]==list(range(1,len(e)+1))and all(a["ms"]<=b["ms"]for a,b in zip(e,e[1:])),"native trace ordering, no drops")
    need(not any(x["kind"]in("observer-unavailable","loss-observation-rejected","uncaptured-error")for x in e),"no unexpected native diagnostic")
    configs=[x for x in e if x["kind"]=="configured"];unique=list(dict.fromkeys(x["device"]for x in configs));need(len(unique)==devices,"real distinct configured devices")
    ctx=list(dict.fromkeys(x["context"]for x in configs));need(len(ctx)==contexts,"actual distinct native canvas contexts")
    losses=[x for x in e if x["kind"]=="device-lost"];destroy=[x for x in e if x["kind"]=="device-destroy-call"]
    if old is None:need(not losses and not destroy and d["firstLoss"]is None,"clean original native device")
    else:
        need(len(losses)==1 and d["firstLoss"]==losses[0] and losses[0]["reason"]=="destroyed" and losses[0]["device"]==old==unique[0],"one genuine intentional old device loss")
        need(destroy and destroy[0]["device"]==old and destroy[0]["index"]<losses[0]["index"] and all(x["device"]==old for x in destroy),"deliberate original native destroy only prior to cleanup")
        if devices==3:
            need(all(x["context"]==ctx[0]for x in configs if x["device"]in unique[:2])and all(x["context"]==ctx[1]for x in configs if x["device"]==unique[2]),"restored owner canvas and independent reference native context")
            need(next(x["index"]for x in configs if x["device"]==unique[1])>losses[0]["index"],"new device configured after exact loss")
    return unique
def describe(raw,w,h):
    need(len(raw)==w*h*4 and all(a==255 for a in raw[3::4]),"full actual opaque RGBA")
    i=4*((h//2)*w+w//2);center=list(raw[i:i+4]);c=sum(raw[j:j+3]!=b"\0\0\0"for j in range(0,len(raw),4))
    need(center==[255,0,0,255] and 0<c<w*h,"analytic actual red geometry/nonblank background")
    return {"bytes":len(raw),"sha256":D(raw),"center":center,"nonBlank":c}
def equalframe(a,b):
    need((a["width"],a["height"],a["cpu"],a["gpu"]["sha256"],a["sceneSha256"])==(b["width"],b["height"],b["cpu"],b["gpu"]["sha256"],b["sceneSha256"]),"same-engine full pixels/scene and actual extent")
def verify_case(root,row,case):
    need(row["case"]==case and row["pass"]is True and row["reached"]=="finished"and row["errors"]==[]and not row.get("error"),"complete actual case with no page/cleanup failure")
    need(row==load(root/"case-report.json"),"exact raw case report")
    need(len(row["frames"])==6 and [x["name"]for x in row["frames"]]==STAGES,"exact six actual capture stages")
    expected={"case-report.json"}|{n+s for n in STAGES for s in (".png","-cpu.rgba","-gpu.rgba",".scene.json")}
    need(set(p.name for p in root.iterdir())==expected and all(p.is_file()and not p.is_symlink()for p in root.iterdir()),"exact 25 case raw files")
    before=[0,2,4,6,0,2];dims=[INITIAL,OUTER,INITIAL,row["target"]["restoredExtent"],INNER,OUTER]
    f=row["frames"]
    for i,(name,owner,size,before_count)in enumerate(zip(STAGES,["gpu"]*4+["ref"]*2,dims,before,strict=True)):
        q=f[i];w,h=size
        need((q["name"],q["owner"],q["width"],q["height"],q["before"],q["after"])==(name,owner,w,h,before_count,before_count+2),"exact actual frame counts and dimensions")
        need(q["backend"]=="webgpu"and "WebGPU"in q["label"]and q["fence"]=="webgpu"and q["desired"]==q["engine"]==q["canvas"]==size and q["nodes"]==1,"actual forced fenced native physical frame")
        need(all(q["stats"][k]>0 for k in("instances","triangles","drawCalls")),"real actual geometry stats")
        c=(root/(name+"-cpu.rgba")).read_bytes();g=(root/(name+"-gpu.rgba")).read_bytes();png=(root/(name+".png")).read_bytes();scene=(root/(name+".scene.json")).read_bytes()
        need(decode_png(png)==(w,h,g),"independently decoded native PNG equals complete captured GPU bytes")
        need(describe(c,w,h)==q["cpu"]and {**describe(g,w,h),"pngSha256":D(png)}==q["gpu"],"actual raw pixels and hashes")
        need(len(scene)==q["sceneBytes"]and D(scene)==q["sceneSha256"]and isinstance(json.loads(scene),dict),"full actual scene bytes")
    equalframe(f[0],f[2]);need(f[4]["gpu"]["sha256"]!=f[5]["gpu"]["sha256"]and f[4]["cpu"]["sha256"]!=f[5]["cpu"]["sha256"],"independent physical reference classes distinct")
    equalframe(f[3],f[4]if dims[3]==INNER else f[5])
    fin=row["state"];loss=row["loss"];inv=row["invalid"]
    need(fin["lossResult"]==loss and fin["invalidResult"]==inv and fin["target"]==row["target"],"exact duplicate precleanup actual observations")
    need(typed(inv["rejection"],"invalid_size")and inv["before"]==inv["after"],"ordinary invalid-size atomic and alive")
    state(inv["before"],"ready");need(inv["before"]["frame"]==2 and D(inv["before"]["scene"].encode())==f[0]["sceneSha256"],"invalid control actual prior frame and scene")
    prior=loss["prior"];need(prior==loss["beforeResize"]and prior["frame"]==6 and prior["desired"]==prior["canvas"]==prior["engine"]==INITIAL and D(prior["scene"].encode())==f[2]["sceneSha256"],"actual device lost first operation barrier and earlier returned frame")
    state(prior,"ready")
    old=loss["oldId"];need(type(old)is int and old>0 and loss["reason"]=="destroyed" and loss["actualLossBarrier"]is True and loss["outerSameOwner"]is True and loss["resizeError"] is None,"actual native loss and public outer call returned same owner")
    need(diagnostic(loss["beforeLoss"],1)==[old]and diagnostic(loss["beforeTrace"],1,old)==[old]and diagnostic(loss["afterTrace"],1,old)==[old],"actual before/after native loss controls")
    cb=loss["callback"];after=loss["afterOuter"];final=loss["final"]
    need(cb["kind"]=="lost"and cb["phase"]=="outer-resize"and typed(cb["error"],"device_lost"),"genuine synchronous typed loss callback")
    for x in(cb["before"],cb["after"],after,final):
        state(x,"lost");keep(prior,x)
    need(typed(loss["lostRender"],"device_lost"),"manual lost render typed")
    need(loss["callbackEntry"]==cb["before"]["desired"]and loss["outerReturn"]==after["desired"]and loss["innerReturn"]==cb["innerReturn"],"observed desired ordering, no invented values")
    if case=="nested-on-lost":need(cb["innerSameOwner"]is True and cb["innerReturn"]==cb["after"]["desired"]==INNER,"successful same-call nested public resize")
    else:need(cb["innerSameOwner"]is None and cb["innerReturn"]is None and cb["before"]==cb["after"],"no-nested independent control")
    expected_seq=["outer-start","lost-enter"]+(["inner-return"]if case==CASES[0]else[])+["outer-return"]+(["post-return-resize"]if case==CASES[2]else[])
    need(loss["sequenceBeforeRestore"]==expected_seq and fin["sequence"]==expected_seq+["restored"],"exact observed callback/return ordering")
    callbacks=fin["callbackRows"];need(len(callbacks)==2 and callbacks[0]==cb and callbacks[1]["kind"]=="restored"and callbacks[1]["phase"]=="manual-restore","one loss, one manual restore callback")
    rs=callbacks[1]["before"];state(rs,"ready");keep(prior,rs);need(rs["desired"]==rs["canvas"]==final["desired"],"actual new native viewport before frame, retained engine")
    target={"case":case,"controlsPass":True,"actualLossBarrier":True,"innerReturn":cb["innerReturn"],"outerReturn":after["desired"],"callbackEntry":cb["before"]["desired"],
        "finalDesired":final["desired"],"restoredExtent":rs["canvas"],"sequence":fin["sequence"]}
    need(target==row["target"],"independently reconstructed actual target")
    classification=classify(target);need(classification!="inconclusive"and row["classification"]==classification,"specific actual behavioral classification")
    gpu=fin["finalGpu"];ref=fin["finalRef"]
    for s,size,count,frame in ((gpu,target["restoredExtent"],8,f[3]),(ref,OUTER,4,f[5])):
        state(s,"ready");need(s["frame"]==count and s["desired"]==s["canvas"]==s["engine"]==size and D(s["scene"].encode())==frame["sceneSha256"],"actual last frame independent owner")
    ids=diagnostic(fin["diagnostic"],3,old,2)
    return {"case":case,"classification":classification,"target":target,"nativeDevices":ids,"rawSha256":{n:D((root/n).read_bytes())for n in sorted(expected)}}
def self_test():
    b={"case":CASES[0],"controlsPass":True,"actualLossBarrier":True,"innerReturn":INNER,"outerReturn":OUTER,"callbackEntry":INITIAL,"finalDesired":OUTER,"restoredExtent":OUTER,
       "sequence":["outer-start","lost-enter","inner-return","outer-return","restored"]}
    g={**b,"outerReturn":INNER,"finalDesired":INNER,"restoredExtent":INNER,"callbackEntry":OUTER}
    n={**b,"case":CASES[1],"innerReturn":None,"sequence":["outer-start","lost-enter","outer-return","restored"]}
    p={**n,"case":CASES[2],"finalDesired":INNER,"restoredExtent":INNER,"sequence":["outer-start","lost-enter","outer-return","post-return-resize","restored"]}
    need([classify(x)for x in(b,g,n,p)]==["confirmed_guarded_red","no_gap_observed","healthy_control","healthy_control"],"four positive classification controls")
    for x in({**b,"actualLossBarrier":False},{**b,"controlsPass":False},{**b,"innerReturn":OUTER},{**g,"callbackEntry":INITIAL},{**b,"sequence":b["sequence"][1:]},{**g,"restoredExtent":OUTER},{**p,"finalDesired":OUTER},{**n,"outerReturn":INNER}):
        need(classify(x)=="inconclusive","synthetic non-specific outcome")
    print("Pure classifier: four exact positive states and eight inconclusive controls; no product/browser.")
def main():
    root,exitfile,logfile,out=map(Path,sys.argv[1:])
    rc=int(exitfile.read_text().strip());r={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False,"originalExit":rc}
    try:
        need(set(p.name for p in root.iterdir())=={"report.json",*CASES}and all(not p.is_symlink()for p in root.iterdir()),"exact complete case inventory")
        raw=load(root/"report.json");need(raw["schema"]==1 and not raw.get("error"),"complete actual browser")
        package={"reference":REFERENCE,"members":REFERENCE["npmMembers"],"exactAllBytes":True}
        need(raw["package"]==raw["packageAfter"]==package,"exact final original package before and after")
        launch=raw["launch"];need(launch["profile"]=="software-vulkan-headful" and launch["mode"]=="headful-x11" and launch["headless"]is False and "--ozone-platform=x11"in launch["flags"]and "--disable-vulkan-surface"not in launch["flags"],"actual selected software headed profile only")
        need(re.fullmatch(r"\d+\.\d+\.\d+\.\d+",raw["browser"])and re.fullmatch(r"v\d+\.\d+\.\d+",raw["node"]),"actual browser/Node versions")
        need([x["case"]for x in raw["cases"]]==CASES,"exact three independent cases")
        result=[verify_case(root/n,row,n)for n,row in zip(CASES,raw["cases"],strict=True)]
        req=raw["requests"];last=0
        for q in raw["cases"]:
            need(q["requestStart"]==last and type(q["requestEnd"])is int and q["requestEnd"]>last,"exact contiguous independent actual page routes")
            rows=req[last:q["requestEnd"]];last=q["requestEnd"]
            need(all(x["method"]=="GET"and(x["path"]in("/","/favicon.ico")or x["path"].startswith(("/dist/","/wasm/")))for x in rows),"only local exact package routes")
            paths=[x["path"]for x in rows]
            need(paths.count("/")==1 and paths.count("/wasm/tria_wasm_gpu_bg.wasm")==1 and "/wasm/tria_wasm_bg.wasm"not in paths and "/dist/gpu.js"in paths,"actual GPU module entry, no CPU substitution")
        need(last==len(req),"no unaccounted actual HTTP routes")
        logs=logfile.read_text().splitlines()
        need([json.loads(x.split(" ",1)[1])for x in logs if x.startswith("R38_LOSS_RESIZE_FRAME ")]==[f for row in raw["cases"]for f in row["frames"]],"all actual logged frame receipts exact")
        expected=[{"case":row["case"],"classification":row["classification"],"pass":True,"reached":"finished"}for row in raw["cases"]]
        need([json.loads(x.split(" ",1)[1])for x in logs if x.startswith("R38_LOSS_RESIZE_CASE ")]==expected,"all actual logged cases completed")
        classes=[q["classification"]for q in result];need(classes[1:]==["healthy_control","healthy_control"],"both separate healthy controls")
        if classes[0]=="confirmed_guarded_red":status,passed,want_rc="OBSERVED_REENTRANT_RESIZE_OVERWRITTEN",False,1
        elif classes[0]=="no_gap_observed":status,passed,want_rc="REENTRANT_NEWER_RESIZE_RETAINED",True,0
        else:raise ValueError("mixed actual target")
        need((raw["status"],raw["pass"],rc)==(status,passed,want_rc),"strict specific red/green process exit")
        need(json.loads(next(l for l in reversed(logs)if l.strip()))=={"status":status,"pass":passed,"cases":3},"exact actual terminal status")
        r.update(classification=classes[0],classificationVerified=True,targetPass=passed,actualCases=3,healthyControls=2,actualIntentionalNativeLosses=3,
                 actualPngFiles=18,actualRgbaFiles=36,actualSceneFiles=18,browser=raw["browser"],node=raw["node"],cases=result,reportSha256=D((root/"report.json").read_bytes()),logSha256=D(logfile.read_bytes()))
    except Exception as ex:r["validationError"]=str(ex)or type(ex).__name__
    out.write_text(json.dumps(r,indent=2)+"\n");print(json.dumps(r,indent=2))
    return 0 if r["classificationVerified"]else 1
if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:self_test()
    else:sys.exit(main())
