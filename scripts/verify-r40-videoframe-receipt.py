#!/usr/bin/env python3
"""R40 independent guarded actual VideoFrame browser and declaration witness.
Usage: guard.py browser|types evidence_dir original-log original-exit package-report receipt.json
or --self-test (pure synthetic classifier only).
No product runtime, compiler, browser or network here.
"""
import hashlib,json,re,sys
from pathlib import Path
REFERENCE=json.loads('''{"commit":"1f5a977e8ba2483683a30eb0477fcaf36140da16","tree":"66008101d278b87d60c81bd4cd431864d75f2cb4","source":"04ffe8631f285cbea4fd8d1aba6966dad6e6412f","sourceTree":"4acee80649a232c4eacc0783bcbe9b39323d15ea","helper":"d1b3d5ac2f95aa2b04ffbba5c185bc3d7886f723","run":51703811442,"job":159831301524,"artifact":17816762699,"archiveBytes":4969057,"archiveSha256":"59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d","archiveFiles":227,"npmBytes":2426951,"npmSha256":"9ad289284523729e57b30fb07013977c1c0d55e1a532ce80170411d36e75b7e7","reportSha256":"b2eb234194b975df7cbbc8670175408045f4b5dd3dff0e6605d1692e0e755655","npmMembers":65,"unpackedBytes":7522214,"bindingSha256":"33b2e64ab255a4f1cfddc446cc244ddb567593a18fa52658729fbf1cda78c092","bindingInputSha256":"acab25971ba495884e6113e27c6d2a209d420861bf252f2f75e8dfa752c6d10c","bindingInputs":208,"bindingOutputs":11,"cpuWasm":"53558547f5fa7703bd9942abb3492cd430c6f990449b13bf9817e9187556185c","gpuWasm":"b8ddec1339a747f54088311d371a25c4be2164aa0336ed753f850efa398fa5ee","imagesBlob":"8bdfbd8c2221a47d8bac744d15f50b6eab0e02e1","typesBlob":"bccc6bd6b011e13f48655e0a6fc29bfa6512ea6c"}''')
FIXTURE="ed966e2ec0be9da476902fea34749c9c12aaa9c9ff67deba1d1f47c3cf1bd6a6"
NAMES=["window-cpu","window-asset-module","worker-cpu","worker-asset-module"]
CASES=[(m,k)for m in ("bundler","nodenext")for k in ("existing","target","invalid")]
ERR={"name":"Error","message":"the image has no pixels yet, wait until it is loaded"}
PROBES=[(20,12),(44,12),(20,36),(44,36)]
W,H=64,48
D=lambda b:hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def load(p):return json.loads(p.read_bytes(),parse_constant=lambda v:(_ for _ in()).throw(ValueError(v)))
def integer(v):return type(v)is int and v>=0
def pair(rc,states,count):
    need(len(states)==count,"exact complete target inventory")
    if states==["no_gap_observed"]*count and rc==0:return "no_gap_observed"
    if states==["confirmed_guarded_red"]*count and rc==1:return "confirmed_guarded_red"
    raise ValueError("mixed, incomplete, unrelated or wrong-exit target behavior")
def verify_package(report,pkgraw):
    need(D(pkgraw)==REFERENCE["reportSha256"],"exact independent prior fresh package report")
    p=json.loads(pkgraw)
    need(p["archiveBytes"]==REFERENCE["npmBytes"]and p["archiveSha256"]==REFERENCE["npmSha256"]and p["unpackedBytes"]==REFERENCE["unpackedBytes"]and p["toolchain"]["typescript"]=="Version 6.0.2","exact prior package identity")
    files={x["path"]:{"bytes":x["bytes"],"sha256":x["sha256"]}for x in p["files"]}
    need(len(files)==len(p["files"])==65,"exact65 member inventory")
    need(report["package"]==report["packageAfter"]=={"reference":REFERENCE,"members":65,"exactAllBytes":True,"files":files},"same exact installed package before/after")
    return files
def raw(root,obj):
    need(set(obj)=={"file","bytes","sha256"} and isinstance(obj["file"],str)and re.fullmatch(r"[a-zA-Z0-9_-]+\.(?:rgba|scene\.json)",obj["file"]),"exact safe raw witness reference")
    p=root/obj["file"];need(p.is_file()and not p.is_symlink(),"actual regular raw file")
    b=p.read_bytes();need(len(b)==obj["bytes"]and D(b)==obj["sha256"],"actual raw bytes match witness")
    return b
def inventory(root,v,names):
    if isinstance(v,list):
        for x in v:inventory(root,x,names)
    elif isinstance(v,dict):
        if set(v)=={"file","bytes","sha256"}:
            raw(root,v);need(v["file"]not in names,"unique raw observations");names.add(v["file"])
        else:
            for x in v.values():inventory(root,x,names)
def source(root,v,w,h):
    need(v["width"]==w and v["height"]==h,"actual displayed source extent")
    b=raw(root,v["data"])
    need(len(b)==w*h*4 and all(x==255 for x in b[3::4])and len({b[i:i+4]for i in range(0,len(b),4)})>=2,"nonuniform opaque native source")
    return b
def observe(root,o):
    need(set(o)=={"id","material","node","size","bounds","nodes","name","picks","probes","nonblank","frame","rgba","scene"},"actual owner observation schema")
    need(all(integer(o[k])for k in ("id","material","node","frame"))and o["frame"]>0,"actual owner/frame")
    need(o["nodes"]==[o["node"]]and o["name"]=="video quad"and o["picks"]==[o["node"]]*4,"actual distinct visible node and four picks")
    need(o["bounds"]=={"min":[-1,-1,0],"max":[1,1,0],"center":[0,0,0],"size":[2,2,0]},"exact quad bounds")
    b=raw(root,o["rgba"]);s=raw(root,o["scene"])
    need(isinstance(json.loads(s),dict),"actual canonical scene export")
    need(len(b)==W*H*4 and b[:4]==bytes([0,0,0,255])and all(x==255 for x in b[3::4]),"actual opaque RGBA viewport")
    pix=lambda x,y:list(b[4*(y*W+x):4*(y*W+x)+4])
    need(o["probes"]==[pix(x,y)for x,y in PROBES],"actual four rendered samples")
    nonblank=sum(any(b[i:i+3])for i in range(0,len(b),4))
    need(o["nonblank"]==nonblank and nonblank>100,"actual full raster coverage")
    return b,s
def image(root,a,b):
    ar,as_=observe(root,a);br,bs=observe(root,b)
    need(ar==br and all(a[k]==b[k]for k in ("size","probes","nonblank","picks","bounds","name")),"exact actual same visible reference texture/render")
def unchanged(root,a,b):
    ar,as_=observe(root,a);br,bs=observe(root,b)
    fields=set(a)-{"rgba","scene","frame"}
    need(ar==br and as_==bs and all(a[k]==b[k]for k in fields)and b["frame"]==a["frame"]+1,"actual scene, texture/pick/pixels unchanged, exactly one control draw")
def operation(o,ok,c,u,value=None,error=None):
    need(o["ok"]is ok and o["value"]==value and o["error"]==error and o["raw"]=={"create":c,"update":u},"exact live raw admission/no admission and typed error")
def meta(m,display,coded,visible,timestamp):
    need(m=={"real":True,"display":display,"coded":coded,"visible":visible,"timestamp":timestamp,"widthType":"undefined","heightType":"undefined"},"genuine direct frame displayed/coded metadata")
def cropped_meta(m):
    # Actual Chromium may normalize the requested visible crop into its coded
    # storage. Reject every representation except these two exact forms.
    if m.get("coded")==[2,2]:
        meta(m,[6,2],[2,2],{"x":0,"y":0,"width":2,"height":2},20)
    elif m.get("coded")==[4,2]:
        meta(m,[6,2],[4,2],{"x":1,"y":0,"width":2,"height":2},20)
    else:raise ValueError("unexpected actual cropped non-coded display extent")
def case(root,row,name):
    need(row==load(root/"case-report.json"),"exact duplicate lane report")
    scope,entry=name.split("-",1);a=row["actual"]
    need(row["name"]==name and row["scope"]==scope and row["entry"]==entry and row["pageErrors"]==[]and a["entry"]==entry and a["scope"]==scope,"complete requested real independent lane")
    keys={"entry","scope","ok","phase","errors","runtime","metadata","sources","moduleVersion","controls","create","update","closed","classification","cleanup"}
    if scope=="window":keys|={"video","videoCleanup"}
    need(set(row)=={"name","scope","entry","requestStart","requestEnd","pageErrors","actual","rawFiles"}and set(a)==keys,"exact complete per-lane schema")
    need(a["ok"]is True and a["phase"]=="finished"and a["errors"]==[],"all actual controls finished")
    expected_runtime={"actualWorker":scope=="worker","actualWindow":scope=="window","documentType":"undefined"if scope=="worker"else"object","windowType":"undefined"if scope=="worker"else"object","secure":True,"videoFrame":"function","offscreen":"function","imageData":"function"}
    need(a["runtime"]==expected_runtime,"actual secure Window/dedicated Worker VideoFrame and canvas")
    need(a["moduleVersion"]=="1.0.0","actual exact SDK module version")
    m0,m1=a["metadata"]
    meta(m0,[2,2],[2,2],{"x":0,"y":0,"width":2,"height":2},10)
    cropped_meta(m1)
    pa=source(root,a["sources"]["a"],2,2);pb=source(root,a["sources"]["b"],6,2)
    c=a["controls"]
    refA,refB,offA,offB=[c[k]for k in ("refA","refB","offA","offB")]
    image(root,refA,offA);image(root,refB,offB)
    need(refA["size"]==[2,2]and refB["size"]==[6,2]and refA["id"]==refB["id"]and offA["id"]==offB["id"],"exact actual displayed texture resize, same ID")
    need(raw(root,refA["rgba"])!=raw(root,refB["rgba"]),"independent visible different phase pixels")
    if scope=="window":
        v=a["video"];need(v["real"]is True and v["readyState"]>=2 and v["media"]==[4,2]and v["element"]==[73,51]and (v["trackCount"],v["audioTracks"])==(1,0),"actual independent self-authored ready video intrinsic dimensions")
        need(source(root,v["reference"],4,2)==source(root,v["afterCaller"],4,2),"caller native video readback retained")
        image(root,v["ref"],v["created"]);image(root,v["ref"],v["updated"])
        need(v["created"]["size"]==v["updated"]["size"]==[4,2]and a["videoCleanup"]=={"trackStates":["ended"],"detached":True},"existing actual video control and cleanup")
    else:need("video"not in a and "videoCleanup"not in a,"worker did not fake DOM video")
    create=a["create"];initial=create["initial"];after=create["afterAttempt"];directA=create["directA"]
    image(root,initial,refA);unchanged(root,initial,after);image(root,directA,refA)
    active=directA["id"];need(active==initial["id"]+1 and directA["material"]==initial["material"]and directA["node"]==initial["node"],"actual next ID and same node/material")
    need(create["metadataAfter"]==m0 and source(root,create["callerAfter"],2,2)==pa,"caller frame A retained")
    update=a["update"];directB=update["directB"]
    need(update["metadataAfter"]==m1 and source(root,update["callerAfter"],6,2)==pb,"caller frame B retained")
    need(directA["id"]==directB["id"]==active and directA["node"]==directB["node"]and directA["material"]==directB["material"],"update retained exact texture and live owners")
    if create["ok"]is True and update["ok"]is True:
        operation(create,True,1,0,active);operation(update,True,0,1,active);image(root,directB,refB)
        need("fallback"not in create,"no substituted target fallback for green")
        classification="no_gap_observed"
    elif create["ok"]is False and update["ok"]is False:
        operation(create,False,0,0,error=ERR);operation(update,False,0,0,error=ERR)
        operation(create["fallback"],True,1,0,active)
        unchanged(root,directA,directB)
        classification="confirmed_guarded_red"
    else:raise ValueError("mixed or unrelated direct frame behavior")
    need(a["classification"]==classification,"exact observed target classification")
    closed=a["closed"]
    need(closed["metadata"]["real"]is True and closed["metadata"]["display"]==[0,0]and closed["nativeError"]["name"]=="InvalidStateError","genuine caller closed frame can't draw")
    operation(closed["closedCreate"],False,0,0,error=ERR);operation(closed["closedUpdate"],False,0,0,error=ERR)
    unchanged(root,directB,closed["closedBefore"]);unchanged(root,closed["closedBefore"],closed["closedAfter"])
    operation(closed["next"],True,1,0,active+1)
    need(a["cleanup"]=={"callerClosed":[[0,0],[0,0]],"closedControlAlreadyClosed":True},"caller explicitly closed own frames, no early owner loss")
    names=set();inventory(root,a,names)
    need(row["rawFiles"]==sorted(names)and set(x.name for x in root.iterdir())==names|{"case-report.json"},"all actual raw files exact")
    need((sum(n.endswith(".rgba")for n in names),sum(n.endswith(".scene.json")for n in names))==((19,13)if scope=="window"else(14,10)),"exact lane raw capture counts")
    return {"name":name,"classification":classification,"actualRawFiles":len(names),"displayExtents":[[2,2],[6,2]],
        "sourceHashes":[D(pa),D(pb)],"referenceHashes":[refA["rgba"]["sha256"],refB["rgba"]["sha256"]],
        "actualTargetHashes":[directA["rgba"]["sha256"],directB["rgba"]["sha256"]],"closedNoNativeAdoption":True,
        "callerFramesRetained":True,"videoControl":scope=="window","rawHashes":{n:D((root/n).read_bytes())for n in sorted(names)}}
def validate_browser(root,log,rc,pkgraw):
    report=load(root/"report.json");files=verify_package(report,pkgraw)
    need(report["schema"]==1 and report["complete"]is True and report["errors"]==[] and report["fixtureSha256"]==FIXTURE,"complete exact real fixture")
    need(report["launch"]=={"engine":"chromium","headless":True,"localLoopback":True}and re.fullmatch(r"\d+\.\d+\.\d+\.\d+",report["browser"])and re.fullmatch(r"v\d+\.\d+\.\d+",report["node"]),"actual browser and Node identities")
    need([r["name"]for r in report["cases"]]==NAMES,"exact four real lanes")
    need(set(x.name for x in root.iterdir())=={"report.json",*NAMES},"exact evidence inventory")
    checked=[case(root/q["name"],q,q["name"])for q in report["cases"]]
    cls=pair(rc,[q["classification"]for q in checked],4)
    status="DIRECT_VIDEOFRAME_TEXTURES_SUPPORTED"if cls=="no_gap_observed"else"OBSERVED_DIRECT_VIDEOFRAME_UNSUPPORTED"
    need((report["classification"],report["status"],report["pass"])==(cls,status,rc==0),"actual exact classification/status/exit")
    requests=report["requests"];last=0
    for row in report["cases"]:
        need(row["requestStart"]==last and type(row["requestEnd"])is int and row["requestEnd"]>last,"contiguous exact actual requests")
        q=requests[last:row["requestEnd"]];last=row["requestEnd"]
        need(all(x["method"]=="GET"and not x.get("error")for x in q),"only actual local GET routes")
        for x in q:
            path=x["path"];n=path.removeprefix("/")
            if path in ("/","/r40-videoframe-texture-fixture.mjs","/favicon.ico"):
                need(x["status"]==(204 if path=="/favicon.ico"else 200),"actual page/fixture route")
                if path=="/r40-videoframe-texture-fixture.mjs":
                    need(x["search"]==("?entry="+row["entry"]if row["scope"]=="worker"else""),"actual entry-specific worker/Window fixture route")
            else:
                need(n in files and re.fullmatch(r"(?:dist/.*\.js|wasm/.*\.(js|wasm))",n)and x["status"]==200 and {"bytes":x["bytes"],"sha256":x["sha256"]}==files[n],"actual exact installed module request")
        paths=[x["path"]for x in q if x["status"]==200]
        module="/dist/index.js"if row["entry"]=="cpu"else"/dist/gpu.js"
        wasm="/wasm/tria_wasm_bg.wasm"if row["entry"]=="cpu"else"/wasm/tria_wasm_gpu_bg.wasm"
        other="/wasm/tria_wasm_gpu_bg.wasm"if row["entry"]=="cpu"else"/wasm/tria_wasm_bg.wasm"
        need(paths.count("/")==paths.count("/r40-videoframe-texture-fixture.mjs")==paths.count(wasm)==1 and module in paths and other not in paths,"actual independent requested SDK entry and unique actual WASM")
    need(last==len(requests),"all requests accounted")
    lines=log.decode().splitlines()
    need([json.loads(l.removeprefix("R40_VIDEOFRAME_CASE "))for l in lines if l.startswith("R40_VIDEOFRAME_CASE ")]==
      [{"name":q["name"],"classification":q["classification"],"complete":True,"rawFiles":q["actualRawFiles"]}for q in checked],"exact all four terminal case records")
    need(json.loads(next(l for l in reversed(lines)if l.strip()))=={"status":status,"classification":cls,"pass":rc==0,"complete":True,"cases":4},"exact browser terminal result")
    return {"classification":cls,"targetPass":rc==0,"actualBrowserCases":4,"actualDirectTargets":8,"actualWindowVideoControls":2,"actualWorkerEntries":2,"actualRgba":sum(n.endswith(".rgba")for q in checked for n in q["rawHashes"]),"actualScene":sum(n.endswith(".scene.json")for q in checked for n in q["rawHashes"]),"requests":len(requests),"cases":checked,"browser":report["browser"],"node":report["node"]}
def source_types():
    header=['import { TriaEngine as CpuEngine } from "@tria-rs/web";','import { TriaEngine as AssetEngine } from "@tria-rs/web/gpu";',"declare const cpu: CpuEngine;","declare const asset: AssetEngine;"]
    return {
        "existing":"\n".join(header+["declare const video: HTMLVideoElement;","declare const offscreen: OffscreenCanvas;","declare const bitmap: ImageBitmap;","declare const data: ImageData;","declare const ctx: CanvasRenderingContext2D;","declare const frame: VideoFrame;","ctx.drawImage(frame, 0, 0);"]+[l for v in ("video","offscreen","bitmap","data")for e in ("cpu","asset")for l in (f"{e}.textures.create({v});",f"{e}.textures.update(0, {v});")]+[""]),
        "target":"\n".join(header+["declare const frame: VideoFrame;","declare const ctx: CanvasRenderingContext2D;","ctx.drawImage(frame, 0, 0);","cpu.textures.create(frame);","cpu.textures.update(0, frame);","asset.textures.create(frame);","asset.textures.update(0, frame);",""]),
        "invalid":"\n".join(header+["const fake = { width: 2, height: 2 };","cpu.textures.create(fake);","cpu.textures.update(0, fake);","asset.textures.create(fake);","asset.textures.update(0, fake);",""]),
    }
def validate_types(root,log,rc,pkgraw):
    report=load(root/"report.json");verify_package(report,pkgraw)
    need(report["schema"]==1 and report["complete"]is True and report["errors"]==[] and report["compiler"]=="Version 6.0.2"and re.fullmatch(r"v\d+\.\d+\.\d+",report["node"]),"actual exact compiler identity and complete type controls")
    need([(q["mode"],q["kind"])for q in report["cases"]]==CASES,"exact six compiler cases")
    sources=source_types();expected_files={"report.json",*[f"r40-videoframe-type-{k}.ts"for k in sources]}
    for k,s in sources.items():need((root/f"r40-videoframe-type-{k}.ts").read_bytes()==s.encode(),"exact independent source program")
    states=[];checked=[]
    for row in report["cases"]:
        mode,kind=row["mode"],row["kind"];name=mode+"-"+kind
        config_name="r40-"+name+".tsconfig.json";stdout_name=name+".stdout.log";stderr_name=name+".stderr.log"
        expected_files|={config_name,stdout_name,stderr_name}
        conf=(root/config_name).read_bytes();stdout=(root/stdout_name).read_bytes();stderr=(root/stderr_name).read_bytes()
        need([D(sources[kind].encode()),D(conf),D(stdout),D(stderr)]==[row[k]for k in ("sourceSha256","configSha256","stdoutSha256","stderrSha256")],"actual complete compiler bytes")
        want={"compilerOptions":{"target":"ES2022","lib":["ES2022","DOM","ESNext.Disposable"],"module":"ESNext"if mode=="bundler"else"NodeNext","moduleResolution":"Bundler"if mode=="bundler"else"NodeNext","strict":True,"skipLibCheck":False,"noEmit":True,"types":[]},"include":[f"r40-videoframe-type-{kind}.ts"]}
        need(json.loads(conf)==want and stderr==b"","exact no-runtime strict installed compiler config")
        text=stdout.decode()
        diag=[{"file":Path(file).name,"line":int(line),"column":int(col),"code":int(code),"message":message}for file,line,col,code,message in re.findall(r"(?m)^(.+)\((\d+),(\d+)\): error TS(\d+): (.*)$",text)]
        need(len(re.findall(r"(?m)\berror TS\d+:",text))==len(diag) and diag==row["diagnostics"],"exact raw diagnostics, no hidden extra error")
        pub=[{"specifier":s,"member":n}for s,n in re.findall(r"Module name '(@tria-rs/web(?:/gpu)?)' was successfully resolved to '[^']*/node_modules/@tria-rs/web/([^']+)'",text)]
        need(pub==row["resolutions"]==[{"specifier":"@tria-rs/web","member":"dist/index.d.ts"},{"specifier":"@tria-rs/web/gpu","member":"dist/gpu.d.ts"}],"exact installed public declaration resolutions")
        if kind=="existing":need(row["exit"]==0 and diag==[],"existing supported inputs and ambient actual CanvasImageSource type accepted")
        else:
            lines=[8,9,10,11]if kind=="target"else[6,7,8,9];token="frame"if kind=="target"else"fake"
            message="Argument of type 'VideoFrame' is not assignable to parameter of type 'ImageSource'."if kind=="target"else"Argument of type '{ width: number; height: number; }' is not assignable to parameter of type 'ImageSource'."
            want_diag=[{"file":f"r40-videoframe-type-{kind}.ts","line":i,"column":sources[kind].splitlines()[i-1].rfind(token)+1,"code":2345,"message":message}for i in lines]
            if kind=="invalid":need(row["exit"]==2 and diag==want_diag,"exact unrelated invalid image type exclusion retained")
            elif row["exit"]==0 and diag==[]:states.append("no_gap_observed")
            else:need(row["exit"]==2 and diag==want_diag,"exact direct VideoFrame type rejection, no unrelated compiler errors");states.append("confirmed_guarded_red")
        checked.append(row)
    need(set(x.name for x in root.iterdir())==expected_files,"all exact compiler evidence files")
    cls=pair(rc,states,2);status="DIRECT_VIDEOFRAME_TYPES_SUPPORTED"if cls=="no_gap_observed"else"OBSERVED_DIRECT_VIDEOFRAME_TYPE_EXCLUSION"
    need((report["status"],report["classification"],report["pass"])==(status,cls,rc==0),"actual exact compiler status/exit")
    lines=log.decode().splitlines()
    need([json.loads(l.removeprefix("R40_VIDEOFRAME_TYPE_CASE "))for l in lines if l.startswith("R40_VIDEOFRAME_TYPE_CASE ")]==checked,"all six actual logged compiler cases")
    need(json.loads(next(l for l in reversed(lines)if l.strip()))=={"status":status,"classification":cls,"pass":rc==0,"complete":True,"cases":6},"exact compiler terminal result")
    return {"classification":cls,"targetPass":rc==0,"actualCompilerCases":6,"actualTargetCalls":8,"actualExistingControls":2,"actualNegativeCases":2,"actualPublicResolutionRows":12,"cases":checked}
def self_test():
    need(pair(1,["confirmed_guarded_red"]*4,4)=="confirmed_guarded_red","synthetic exact baseline classification")
    need(pair(0,["no_gap_observed"]*4,4)=="no_gap_observed","synthetic exact corrected classification")
    bad=[(0,["confirmed_guarded_red"]*4,4),(1,["no_gap_observed"]*4,4),(2,["confirmed_guarded_red"]*4,4),(1,["confirmed_guarded_red"]*3,4),(0,["no_gap_observed"]*3+["inconclusive"],4),(1,["confirmed_guarded_red"]*3+["no_gap_observed"],4)]
    for x in bad:
        try:pair(*x)
        except ValueError:continue
        raise AssertionError("accepted mixed/wrong count/exit")
    # Two exact crop metadata forms, plus fail-closed wrong display/storage/
    # visible combinations. This is synthetic validation only, not evidence.
    c={"real":True,"display":[6,2],"coded":[4,2],"visible":{"x":1,"y":0,"width":2,"height":2},"timestamp":20,"widthType":"undefined","heightType":"undefined"}
    norm={**c,"coded":[2,2],"visible":{"x":0,"y":0,"width":2,"height":2}}
    cropped_meta(c);cropped_meta(norm)
    wrong=[{**c,"display":[4,2]},{**norm,"display":[2,2]},{**c,"coded":[3,2]},{**c,"visible":norm["visible"]},{**norm,"visible":c["visible"]},{**norm,"real":False},{**norm,"timestamp":21}]
    for v in wrong:
        try:cropped_meta(v)
        except ValueError:continue
        raise AssertionError("accepted incorrect crop metadata")
    print(json.dumps({"scope":"pure synthetic classifier only, no product runtime","positives":2,"rejected":len(bad),"cropMetadataPositives":2,"cropMetadataRejected":len(wrong)}))
def main():
    if sys.argv[1:]==["--self-test"]:self_test();return 0
    lane=sys.argv[1];root,lp,ep,pkg,out=map(Path,sys.argv[2:])
    r={"schema":1,"lane":lane,"classification":"inconclusive","classificationVerified":False,"targetPass":False}
    try:
        need(lane in ("browser","types"),"exact lane")
        rawlog=lp.read_bytes();rc=int(ep.read_text())
        r.update((validate_browser if lane=="browser"else validate_types)(root,rawlog,rc,pkg.read_bytes()),
          classificationVerified=True,originalExit=rc,logSha256=D(rawlog),reportSha256=D((root/"report.json").read_bytes()))
    except Exception as e:r["error"]=str(e)or type(e).__name__
    out.write_text(json.dumps(r,indent=2)+"\n");print(json.dumps(r,indent=2))
    return 0 if r["classificationVerified"]else 1
if __name__=="__main__":sys.exit(main())
