#!/usr/bin/env python3
"""Independent read-only actual R38 incomplete WebGPU raw audit.
Replays the original independent classifier on captured bytes and independently
decodes all PNGs via Pillow. No product/browser/build runtime.
"""
import hashlib,io,json,re,stat,subprocess,sys,tarfile,tempfile,zipfile
from pathlib import Path,PurePosixPath
from PIL import Image
D=lambda b:hashlib.sha256(b).hexdigest()
G=lambda b:hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
FRESH_SHA="61b700f92a1ae23603ed693e09e5bcc7349f36059adbf0b010e187eea5f266a5"
NPM_SHA="f9d87a9b4f9ad3603427730bc4a7f260a1a1690e01fb970a8ac0363fd67dceae"
REPORT_SHA="71d6725b1d4bfbc44fd4edbab71a9113bbf33a7275c1f5e492714de8fffadc5d"
BINDING_SHA="ed71c6dd20b1fb5a2e983e9853bdb2e2e08978de0d37d445b762e0449fab58b4"
BINDING_INPUT="b6e4fcd16123fee4e7b167b13b4fd8394f09a17f8c87544efb7fe50272f191e3"
MANIFEST_FRESH="6eef04e83c0302e9e0b2d7a3405b8285780b736b07dba62875004e45413fe648"
GUARD_SHA="09881ad474b525eecb1c541452a7b5ce1c48ec50a830f0977d0c1c69a25e7a3a"
RUNNER_SHA="ee3a8bb3ba617d79af9fc36f9db16d15cb37ef28ea6f9aca8e8455d07a77bd5f"
RUN="51689154057";JOB=159783046540
SOURCE="58eaa7fb9463174b0f5016a80c0ca83383078588";SOURCE_TREE="53d497e44c8118fd09dfbd5014df9d9d7f082819"
HELPER="e5ee9e3d38a7b7359feb46d0dfe262b6eab6fefe";HELPER_TREE="1a8a033f70a2bc79ac18af7a025ad04400ac7fc8"
PARENT="ad9391c249681ae1e474d73f525ccce0743fa429"
def need(x,m):
    if not x:raise ValueError(m)
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def safe(n):
    p=PurePosixPath(n);return bool(p.parts)and str(p)==n and not p.is_absolute()and ".."not in p.parts and "\\"not in n and "\0"not in n
def zip_manifest(z):
    n=set();fold=set()
    for q in z.infolist():
        s=q.filename.rstrip("/")if q.is_dir()else q.filename
        need(safe(s)and s.casefold()not in fold and stat.S_IFMT(q.external_attr>>16)in(0,stat.S_IFDIR if q.is_dir()else stat.S_IFREG),"bounded safe unique raw archive entries")
        fold.add(s.casefold())
        if not q.is_dir():n.add(s)
    need(sum(q.file_size for q in z.infolist())<128*1024*1024 and z.testzip()is None,"bounded archive with CRC")
    m={}
    for l in z.read("SHA256SUMS").decode().splitlines():
        h,s=l.split("  ",1);s=s.removeprefix("./")
        need(safe(s)and s in n and s not in m and D(z.read(s))==h,"all actual manifest hashes");m[s]=h
    need(set(m)==n-{"SHA256SUMS"},"full actual manifest")
    return n,m
def fresh(path):
    b=path.read_bytes();need(len(b)==4916364 and D(b)==FRESH_SHA,"exact original R37 fresh outer archive")
    with zipfile.ZipFile(io.BytesIO(b))as z:
        names,mf=zip_manifest(z);need((len(names),len(mf),D(z.read("SHA256SUMS")))==(178,177,MANIFEST_FRESH),"exact fresh manifest")
        rb=z.read("npm/web-package-report.json");need(D(rb)==REPORT_SHA,"exact original package report")
        r=json.loads(rb);tb=z.read("npm/"+r["archive"])
        need(len(tb)==2424756 and D(tb)==NPM_SHA==r["archiveSha256"]and r["archiveBytes"]==len(tb)and r.get("causalOverlay")is None,"exact original npm no derived view")
        files={}
        with tarfile.open(fileobj=io.BytesIO(tb),mode="r:gz")as f:
            for q in f:
                need(q.isfile()and safe(q.name)and q.name.startswith("package/"),"regular safe installed package members")
                n=q.name.removeprefix("package/");need(n not in files,"unique members");files[n]=f.extractfile(q).read()
        inv={n:[len(v),D(v)]for n,v in files.items()};expected={q["path"]:[q["bytes"],q["sha256"]]for q in r["files"]}
        need(inv==expected and len(inv)==len(r["files"])==65 and sum(x[0]for x in inv.values())==r["unpackedBytes"]==7514323,"all 65 exact package member hashes")
        raw=files["wasm/BUILD_BINDING.json"];bind=json.loads(raw)
        need(D(raw)==BINDING_SHA and raw==z.read("wasm/BUILD_BINDING.json")and bind["mode"]=="fresh_build" and len(bind["inputs"]["files"])==208 and len(bind["outputs"])==11 and D(canon(bind["inputs"]["files"]))==BINDING_INPUT==bind["inputs"]["sha256"],"actual fresh binding input/output identity")
        for n,h in bind["outputs"].items():need(n.startswith("packages/tria-web/")and D(files[n.removeprefix("packages/tria-web/")])==h,"all exact generated outputs")
        need(G(files["src/gpu.ts"])=="5d13aaccd8306b60e07ba05398bff786a3af91fb"and D(files["dist/gpu.js"])=="57511ed5fd3b2f8a2c6c723009272e64d8828540c3898c3beba0064b52cd4824","exact actual source and JS entry")
        return inv,rb,files

def partial(raw,fresh_path,runner_path,guard_path):
    raw_bytes=raw.read_bytes();need(len(raw_bytes)==80841 and D(raw_bytes)=="d48150c4b20994ee725b2dc4f2acd0d1769d85a5746bba637fb8cbae40e200fe","exact original incomplete hosted ZIP")
    source=runner_path.read_bytes();guard=guard_path.read_bytes()
    need(D(source)==RUNNER_SHA and D(guard)==GUARD_SHA and G(source)=="5fd1c1a19e2482c7be81d46c407d725e4e40dd47" and G(guard)=="bbbd4d040b126d5f4243ca0c17ce62938fa81618","exact original test-only source")
    need(source.count(b"body{margin:0;display:flex;gap:8px}canvas{display:block}")==1,"exact original flex fixture CSS")
    members,rb,files=fresh(fresh_path)
    with zipfile.ZipFile(io.BytesIO(raw_bytes))as z:
        names,mf=zip_manifest(z);need((len(names),len(mf),D(z.read("SHA256SUMS")))==(71,70,"4e7ddcbabf11932631fa8013c28a44a32892a79d056017e0002aeac482422565"),"complete original partial manifest")
        need(z.read("source.txt").decode().splitlines()==[HELPER,HELPER_TREE,SOURCE,SOURCE_TREE,PARENT]and z.read("launch-head.txt").decode().strip()==HELPER,"exact actual helper and source")
        need(z.read("npm-web-package-report.json")==rb,"exact original installed package report")
        pre=json.loads(z.read("installed-member-receipt.json"));post=json.loads(z.read("post-installed-member-receipt.json"))
        need(pre["members"]==post["members"]==65 and pre["exactAllBytes"]is post["exactAllBytes"]is True and pre["archiveSha256"]==post["archiveSha256"]==NPM_SHA and pre["packageMembers"]==members,"exact original installed pre/post all65")
        need(z.read("browser-launch-pins.txt").decode().splitlines()[1:]==["webgpu","software-vulkan-headful","WebGPU"],"actual forced headed launch")
        receipt=json.loads(z.read("loss-resize-receipt.json"));need(receipt=={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False,"originalExit":2,"validationError":"exact complete case inventory"},"strict original receipt inconclusive")
        lane="loss-resize/";want={n for n in names if n.startswith(lane)};need(len(want)==22,"exact retained partial lane inventory")
        with tempfile.TemporaryDirectory(prefix="tria-r38-partial-independent-")as tmp:
            p=Path(tmp)
            for n in sorted(want|{"loss-resize.log","loss-resize-exit.txt"}):
                f=p/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(z.read(n))
            q=p/"receipt.json"
            proc=subprocess.run([sys.executable,"-B",str(guard_path.resolve()),str(p/"loss-resize"),str(p/"loss-resize-exit.txt"),str(p/"loss-resize.log"),str(q)],capture_output=True)
            need(proc.returncode==1 and q.read_bytes()==z.read("loss-resize-receipt.json"),"original independent guard byte-exact inconclusive replay")
        r=json.loads(z.read("loss-resize/report.json"));need(r["status"]=="INCOMPLETE_OR_GATE_FAILURE"and r["pass"]is False and len(r["cases"])==1,"actual one incomplete case only")
        row=r["cases"][0];prefix=lane+"nested-on-lost/";need(row==json.loads(z.read(prefix+"case-report.json"))and row["case"]=="nested-on-lost"and row["reached"]=="referenceInner"and row["pass"]is False,"actual first reference capture barrier")
        msg="Expected values to be strictly deep-equal:\n+ actual - expected\n\n  [\n    81,\n+   65\n-   49\n  ]\n"
        need(r["error"]==row["error"]=={"name":"AssertionError","code":"ERR_ASSERTION","message":msg},"exact actual rejected screenshot geometry")
        frames=[]
        for f,want_ext in zip(row["frames"],[(65,65),(97,65),(65,65),(97,65)],strict=True):
            s=prefix+f["name"];png=z.read(s+".png");g=z.read(s+"-gpu.rgba");c=z.read(s+"-cpu.rgba");scene=z.read(s+".scene.json");im=Image.open(io.BytesIO(png))
            need(im.format=="PNG"and im.size==want_ext and im.convert("RGBA").tobytes()==g and g==c and len(g)==want_ext[0]*want_ext[1]*4,"four actual native full images independently decoded, matching actual CPU reference")
            need(D(png)==f["gpu"]["pngSha256"]and D(g)==f["gpu"]["sha256"]==f["cpu"]["sha256"]and D(scene)==f["sceneSha256"]and f["after"]==f["before"]+2 and f["backend"]==f["fence"]=="webgpu","actual raw frame/scene/stats")
            frames.append({"name":f["name"],"extent":list(want_ext),"pngSha256":D(png),"rgbaSha256":D(g),"sceneSha256":D(scene)})
        need(frames[0]["rgbaSha256"]==frames[2]["rgbaSha256"]and frames[1]["rgbaSha256"]==frames[3]["rgbaSha256"],"ordinary return and restored original outer same pixels")
        target=row["state"]["target"];need(target=={"case":"nested-on-lost","controlsPass":True,"actualLossBarrier":True,"innerReturn":[81,49],"outerReturn":[97,65],"callbackEntry":[65,65],"finalDesired":[97,65],"restoredExtent":[97,65],"sequence":["outer-start","lost-enter","inner-return","outer-return","restored"]},"actual observed partial target values only")
        d=row["state"]["diagnostic"];need(d["firstError"]is None and d["dropped"]==0 and d["deviceCount"]==3 and d["contextCount"]==2 and d["firstLoss"]["reason"]=="destroyed" and d["firstLoss"]["device"]==1,"actual native old destroyed/new independent device trace")
        need(list(dict.fromkeys(x["device"]for x in d["events"]if x["kind"]=="configured"))==[1,2,3],"all three real configured native devices")
        ref=row["state"]["finalRef"];need(ref["desired"]==ref["canvas"]==ref["engine"]==[81,49]and ref["state"]=="ready"and ref["error"]is ref["fallback"]is None and ref["frame"]==2 and ref["backend"]=="webgpu","actual independent reference native state correct before screenshot")
        p=prefix+"reference-inner";png=z.read(p+".png");g=z.read(p+"-gpu.rgba");c=z.read(p+"-cpu.rgba");scene=z.read(p+".scene.json");im=Image.open(io.BytesIO(png))
        need(im.size==(81,65)and im.convert("RGBA").tobytes()==g and len(g)==81*65*4 and len(c)==81*49*4 and json.loads(scene)["camera"]["aspect"]==json.loads(ref["scene"])["camera"]["aspect"],"actual rejected CSS stretched screenshot retained; native extent remains correct")
        return {"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False,"actualOriginalExit":2,"run":RUN,"job":JOB,"artifact":17809318397,"originalBytes":len(raw_bytes),"originalSha256":D(raw_bytes),"manifestRows":len(mf),"manifestSha256":D(z.read("SHA256SUMS")),"originalReceiptSha256":D(z.read("loss-resize-receipt.json")),"originalGuardReplayByteExact":True,"verifiedOriginalPackageMembers":len(members),"actualBrowser":r["browser"],"completeActualFrames":frames,"partialTargetObservation":target,"nativeDeviceCount":d["deviceCount"],"nativeLoss":d["firstLoss"],"referenceRejected":{"actualNativeExtent":ref["canvas"],"actualScreenshotExtent":list(im.size),"cpuBytes":len(c),"decodedGpuBytes":len(g),"pngSha256":D(png),"cpuSha256":D(c),"gpuSha256":D(g),"error":msg},"fixtureCause":"Original flex container lacked explicit cross-axis alignment: default stretch affected reference screenshot height, not actual native canvas extent. No underlying device failure or complete guarded target pass/red inferred. Proposed CSS align-items:flex-start; independent guard and actual target unchanged."}
if __name__=="__main__":
    print(json.dumps(partial(*map(Path,sys.argv[1:])),indent=2))
