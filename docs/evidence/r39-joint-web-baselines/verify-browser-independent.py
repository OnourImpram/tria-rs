#!/usr/bin/env python3
"""Independent R39 actual archive-only browser baseline audit.
Reads the single original joint evidence ZIP and the previously verified R38
fresh producer archive; replays exact independent browser guard and separately
decodes actual PNGs. No browser, product, native device, compiler, or network.
"""
import hashlib,io,json,math,re,stat,subprocess,sys,tarfile,tempfile,zipfile
from pathlib import Path,PurePosixPath
from PIL import Image
D=lambda b:hashlib.sha256(b).hexdigest()
G=lambda b:hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
def need(q,m):
    if not q:raise ValueError(m)
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def safe(n):
    p=PurePosixPath(n);return bool(p.parts)and str(p)==n and not p.is_absolute() and ".."not in p.parts and "\\"not in n
def inventory(z):
    names=z.namelist();need(len(names)==len(set(names))==len(set(n.casefold()for n in names)),"unique raw ZIP names")
    need(all(safe(n)and not z.getinfo(n).is_dir()and stat.S_IFMT(z.getinfo(n).external_attr>>16)in(0,stat.S_IFREG)for n in names),"safe regular archive files")
    need(z.testzip()is None and sum(z.getinfo(n).file_size for n in names)<128*1024*1024,"whole CRC and bounded raw")
    m={}
    for l in z.read("SHA256SUMS").decode().splitlines():
        h,n=l.split("  ",1);n=n.removeprefix("./")
        need(n not in m and n in names and D(z.read(n))==h,"exact manifest member "+n);m[n]=h
    need(set(m)==set(names)-{"SHA256SUMS"},"complete exact raw manifest")
    return set(names),m
def verify_fresh(path,ref):
    raw=path.read_bytes();need((len(raw),D(raw))==(4948876,ref["archiveSha256"]),"exact original prior fresh archive")
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names,m=inventory(z);need((len(names),len(m),D(z.read("SHA256SUMS")))==(215,214,"b13a6faff4f9437fd5269fb048833e66ff9b7e7a7428d86a9cb57218cd6c8ac7"),"all prior fresh archive raw")
        report=z.read("npm/web-package-report.json");r=json.loads(report);tgz=z.read("npm/"+r["archive"])
        need(D(report)==ref["npmReportSha256"]and D(tgz)==ref["npmSha256"]and len(tgz)==ref["npmBytes"]and r["archiveSha256"]==D(tgz),"exact prior npm tar and report")
        source={};members={}
        with tarfile.open(fileobj=io.BytesIO(tgz),mode="r:gz")as t:
            for x in t:
                need(x.isfile()and safe(x.name)and x.name.startswith("package/"),"safe regular npm member")
                n=x.name.removeprefix("package/");need(n not in source,"unique npm name");b=t.extractfile(x).read();source[n]=b;members[n]=[len(b),D(b)]
        need(len(members)==len(r["files"])==65 and members=={x["path"]:[x["bytes"],x["sha256"]]for x in r["files"]} and sum(x[0]for x in members.values())==r["unpackedBytes"],"every exact actual packed member")
        b=json.loads(source["wasm/BUILD_BINDING.json"]);need(D(source["wasm/BUILD_BINDING.json"])==ref["bindingSha256"]and D(source["wasm/SOURCES.sha256"])==ref["stampSha256"]and b["mode"]=="fresh_build","exact fresh prior binding")
        need(D(canon(b["inputs"]["files"]))==b["inputs"]["sha256"]==ref["bindingInputSha256"]and len(b["inputs"]["files"])==208 and len(b["outputs"])==11,"fresh exact 208/11")
        need(all(b["inputs"]["files"][n]==h for n,h in ref["sourceInputs"].items()),"four exact native source inputs")
        need(all(D(source[n.removeprefix("packages/tria-web/")])==h==D(z.read(n.removeprefix("packages/tria-web/")))for n,h in b["outputs"].items()),"all actual bound output bytes")
        need(G(source["src/gpu.ts"])==ref["gpuBlob"]and D(source["src/gpu.ts"])==ref["gpuSourceSha256"]and D(source["dist/gpu.js"])==ref["gpuJsSha256"],"exact prior GPU runtime")
        return members,D(report)
def exact_guard(z,names,backend,guard):
    lane="lost-render-"+backend
    prefix=lane+"/"
    with tempfile.TemporaryDirectory(prefix="r39-independent-")as t:
        p=Path(t)
        for n in names:
            if n.startswith(prefix)or n in (lane+".log",lane+"-exit.txt"):
                q=p/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(z.read(n))
        g=p/"guard.py";g.write_bytes(guard);out=p/"receipt.json"
        proc=subprocess.run([sys.executable,"-B",str(g),backend,str(p/lane),str(p/(lane+"-exit.txt")),str(p/(lane+".log")),str(out)],capture_output=True,text=True)
        need(out.is_file()and out.read_bytes()==z.read(lane+"-receipt.json"),"byte-exact independent original guard replay "+backend)
        r=json.loads(out.read_bytes())
    need(proc.returncode==0 and r["classificationVerified"] is True and int(z.read(lane+"-exit.txt"))==r["originalExit"],"complete original actual guard "+backend)
    return r
def raw_case(z,p,row):
    frames={f["name"]:f for f in row["frames"]};need(len(frames)==7,"actual all seven explicit frame phases")
    loss=row["loss"];before=loss["before"];after=loss["after"];need(loss["barrier"]["observed"]is True and loss["barrier"]["nativeLoss"]is True and not loss["returned"] and loss["rejection"]["code"]=="device_lost"and before["frame"]==after["frame"]==1,"actual first failed frame with genuine native loss and no frame advance")
    need(frames["target-before"]["after"]==before and frames["target-after"]["before"]==after,"exact immediate state before any later CPU capture")
    rgba={}
    for n,f in frames.items():
        cpu=z.read(p+n+"-cpu.rgba");w,h=f["after"]["size"];need(len(cpu)==w*h*4 and D(cpu)==f["cpu"]["sha256"] and f["after"]["scene"].encode()==z.read(p+n+".scene.json"),"actual full per-frame CPU and scene "+n)
        rgba[n]=cpu
    expect_red=row["classification"]=="confirmed_guarded_red"
    if expect_red:
        need(before["size"]==[81,49]and after["size"]==[97,65]and before["ray"]!=after["ray"]and before["scene"]!=after["scene"],"actual viewport/ray/scene changed after no native frame")
        need(rgba["target-after"]==rgba["healthy-reference"]and rgba["target-before"]!=rgba["target-after"],"mutated actual full CPU reference bytes")
        need(after["ray"]==frames["healthy-reference"]["after"]["ray"]and after["scene"]==frames["healthy-reference"]["after"]["scene"],"changed camera and scene match actual successful reference")
    else:
        need(before==after and rgba["target-before"]==rgba["target-after"],"actual healthy control retained viewport/ray/scene/state and CPU bytes")
    need(row["already"]["before"]==row["already"]["after"]and rgba["already-before"]==rgba["already-after"],"SDK already-lost no-raw control")
    need(row["restore"]["before"]==row["restore"]["after"]and rgba["healthy-reference"]==rgba["restored-reference"],"actual restore only successful draw fits viewport")
    return {"case":row["case"],"classification":row["classification"],"actualNativeBarrier":loss["barrier"],"typedError":loss["rejection"],"frameBefore":before["frame"],"frameImmediatelyAfter":after["frame"],"beforeSize":before["size"],"immediatelyAfterSize":after["size"],"beforeRay":before["ray"],"afterRay":after["ray"],"beforeSceneSha256":D(before["scene"].encode()),"afterSceneSha256":D(after["scene"].encode()),"beforeCpuBytes":len(rgba["target-before"]),"afterCpuBytes":len(rgba["target-after"]),"beforeCpuSha256":D(rgba["target-before"]),"afterCpuSha256":D(rgba["target-after"]),"healthyCpuSha256":D(rgba["healthy-reference"]),"alreadyLostPreserved":True,"restoredMatch":True}
def main():
    archive,fresh,runner,guard_path=map(Path,sys.argv[1:]);runner=runner.read_bytes();guard=guard_path.read_bytes()
    need(D(runner)=="5a3db8a990e7efe3f5c05462dbfdb9b27b04e2f694eb6ca61614741ae335ca0b" and G(runner)=="fc346da0bd6f4760417a0da17982965b3ce68c95" and D(guard)=="148390f6ea04db3123f2ac5d9370e361811f47162796514f7aa86cc6850badfa" and G(guard)=="4eb52ec4aff569c3e91d44bdbb36115837220488","exact original source fixture and guard")
    ref=json.loads(runner.split(b"const REFERENCE=Object.freeze(",1)[1].split(b");\n",1)[0]);need(ref==json.loads(guard.split(b"REFERENCE=",1)[1].split(b"\nD=lambda",1)[0]),"exact shared baseline provenance reference")
    members,report_sha=verify_fresh(fresh,ref)
    raw=archive.read_bytes();need((len(raw),D(raw))==(125349,"fd12434c660ee871dba740045965775385dcf3ab425a43268978480aa300de5c"),"exact original R39 joint artifact")
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names,m=inventory(z)
        install=json.loads(z.read("installed-member-receipt.json"));post=json.loads(z.read("post-installed-member-receipt.json"))
        need(install=={"members":65,"exactAllBytes":True,"archiveSha256":ref["npmSha256"],"packageMembers":members} and post=={"members":65,"exactAllBytes":True,"archiveSha256":ref["npmSha256"]},"exact original installed 65 full pre-map and hosted post-rehash receipt")
        need(D(z.read("npm-web-package-report.json"))==report_sha,"exact original package report")
        results={b:exact_guard(z,names,b,guard)for b in ("webgpu","webgl2")}
        gpu,gl=results["webgpu"],results["webgl2"]
        need((gpu["classification"],gpu["targetPass"],gpu["originalExit"])==("confirmed_guarded_red",False,1)and(gl["classification"],gl["targetPass"],gl["originalExit"])==("healthy_control",True,0),"actual guarded target red plus genuine GL2 healthy control")
        counts=["actualCases","healthyControls","actualIntentionalNativeLosses","actualPngFiles","actualRgbaFiles","actualSceneFiles"]
        need([gpu[k]for k in counts]==[2,1,2,6,20,14]and[gl[k]for k in counts]==[1,1,1,3,10,7],"complete actual baseline count")
        states=[]
        for backend in ("webgpu","webgl2"):
            lane="lost-render-"+backend+"/";report=json.loads(z.read(lane+"report.json"));need(report["backend"]==backend and report["package"]==report["packageAfter"]=={"reference":ref,"members":65,"exactAllBytes":True},"exact package runtime identity per actual backend")
            for row in report["cases"]:
                states.append({"backend":backend,**raw_case(z,lane+row["case"]+"/",row)})
        pngs=[]
        for n in sorted(q for q in names if q.startswith("lost-render-")and q.endswith(".png")):
            png=z.read(n)
            with Image.open(io.BytesIO(png))as im:
                need(im.format=="PNG" and im.size==(97,65),"actual independent physical PNG")
                decoded=im.convert("RGBA").tobytes()
            gpu_bytes=z.read(n[:-4]+"-gpu.rgba");need(decoded==gpu_bytes,"independent Pillow full actual PNG matches raw native RGBA")
            pngs.append({"path":n,"size":[97,65],"pngSha256":D(png),"rgbaSha256":D(decoded)})
        need(len(pngs)==9 and len([n for n in names if n.startswith("lost-render-")and n.endswith(".rgba")])==30 and len([n for n in names if n.startswith("lost-render-")and n.endswith(".scene.json")])==21,"all raw actual full visual/state inventory")
        result={"schema":1,"scope":"R39 actual original joint archive independent browser-only raw audit; no new renderer/browser run. SDK lane separate.","run":51700362327,"job":159820023566,"artifact":17815390741,"artifactSha256":D(raw),"artifactBytes":len(raw),"zipFiles":len(names),"manifestRows":len(m),"manifestSha256":D(z.read("SHA256SUMS")),"packageMembers":len(members),"packageReportSha256":report_sha,"exactOriginalGuardReplay":True,"classifications":{k:v["classification"]for k,v in results.items()},"actualCases":states,"actualNativeLosses":3,"healthyControls":2,"PillowDecodedAllPng":pngs,"actualPngFiles":9,"actualRgbaFiles":30,"actualSceneFiles":21,"webgpuReceiptSha256":D(z.read("lost-render-webgpu-receipt.json")),"webgl2ReceiptSha256":D(z.read("lost-render-webgl2-receipt.json")),"pass":True}
        print(json.dumps(result,indent=2))
if __name__=="__main__":main()
