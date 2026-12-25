#!/usr/bin/env python3
"""Independent read-only actual R38 targeted corrected-fixture WebGPU baseline raw audit.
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
RUNNER_SHA="a8b46fb4c15200a27510db48da9e266b487533d0cf368c63f51675cb73c72f9a"
RUN="51689855919";JOB=159785346205
SOURCE="401c57cdf49b7e8b324fd72ed9f781c5d4236671";SOURCE_TREE="b69bb433c8660a3c858b14e5a3bfb2f1fec26e50"
HELPER="c02a51ba0f968be9058d6fa4968d1d1ee23be7e2";HELPER_TREE="a3b62ac1b90e3debbea50991820d2dec8bb2abc3"
PARENT="58eaa7fb9463174b0f5016a80c0ca83383078588"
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
def audit(raw,fresh_path,runner_path,guard_path,size,sha,artifact):
    raw_bytes=raw.read_bytes();need(len(raw_bytes)==size and D(raw_bytes)==sha,"exact provider original outer ZIP")
    source=runner_path.read_bytes();guard=guard_path.read_bytes()
    need(D(source)==RUNNER_SHA and G(source)=="2a5dc84f570b2d006e6f7aa8960fc1364850fcf1"and D(guard)==GUARD_SHA and G(guard)=="bbbd4d040b126d5f4243ca0c17ce62938fa81618","exact unchanged test-only sources")
    need(source.count(b"body{margin:0;display:flex;gap:8px;align-items:flex-start}canvas{display:block}")==1,"exact isolated fixture CSS correction")
    need(D(source.replace(b"body{margin:0;display:flex;gap:8px;align-items:flex-start}canvas{display:block}",b"body{margin:0;display:flex;gap:8px}canvas{display:block}"))=="ee3a8bb3ba617d79af9fc36f9db16d15cb37ef28ea6f9aca8e8455d07a77bd5f","exact inverse original runner")
    members,rb,files=fresh(fresh_path)
    with zipfile.ZipFile(io.BytesIO(raw_bytes))as z:
        names,mf=zip_manifest(z)
        need(z.read("source.txt").decode().splitlines()==[HELPER,HELPER_TREE,SOURCE,SOURCE_TREE,PARENT],"exact original helper/source lineage")
        need(z.read("launch-head.txt").decode().strip()==HELPER and z.read("npm-web-package-report.json")==rb,"exact actual original pinned report")
        before=json.loads(z.read("installed-member-receipt.json"));after=json.loads(z.read("post-installed-member-receipt.json"))
        need(before["members"]==after["members"]==65 and before["exactAllBytes"]is after["exactAllBytes"]is True and before["archiveSha256"]==after["archiveSha256"]==NPM_SHA and before["packageMembers"]==members,"all exact original pre/post installed gates")
        need(z.read("browser-launch-pins.txt").decode().splitlines()[1:]==["webgpu","software-vulkan-headful","WebGPU"],"forced actual software headed launch pins")
        need(z.read("loss-resize-pure-selftest-exit.txt").decode().strip()=="0"and z.read("loss-resize-guard-exit.txt").decode().strip()=="0","actual original pure and independent raw guard succeeded")
        lane="loss-resize/";want={n for n in names if n.startswith(lane)}
        with tempfile.TemporaryDirectory(prefix="tria-r38-independent-")as tmp:
            p=Path(tmp)
            for n in sorted(want|{"loss-resize.log","loss-resize-exit.txt"}):
                f=p/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(z.read(n))
            q=p/"receipt.json"
            proc=subprocess.run([sys.executable,"-B",str(guard_path.resolve()),str(p/"loss-resize"),str(p/"loss-resize-exit.txt"),str(p/"loss-resize.log"),str(q)],capture_output=True)
            need(proc.returncode==0 and q.read_bytes()==z.read("loss-resize-receipt.json"),"actual independent original raw classifier replay byte-exact")
        receipt=json.loads(z.read("loss-resize-receipt.json"));report=json.loads(z.read("loss-resize/report.json"));join=json.loads(z.read("target-classification.json"))
        need(receipt["classificationVerified"]is True and receipt["classification"]in("confirmed_guarded_red","no_gap_observed")and (receipt["classification"],receipt["targetPass"],receipt["originalExit"])in(("confirmed_guarded_red",False,1),("no_gap_observed",True,0)),"strict observed actual specific classification")
        need((receipt["actualCases"],receipt["healthyControls"],receipt["actualIntentionalNativeLosses"],receipt["actualPngFiles"],receipt["actualRgbaFiles"],receipt["actualSceneFiles"])==(3,2,3,18,36,18),"all exact complete actual lane counts")
        need(join=={"scope":"Exact prior R37 installed package and fixture-only CSS correction. Actual headed software Vulkan WebGPU three cases, prior two Node diagnostics not repeated. Not a product correction.","classification":receipt["classification"],"targetPass":receipt["targetPass"],"originalExit":receipt["originalExit"],"cases":3,"png":18,"rgba":36,"scenes":18},"exact actual targeted lane")
        need(len(want)==76 and sum(n.endswith(".png")for n in want)==18 and sum(n.endswith(".rgba")for n in want)==36 and sum(n.endswith(".scene.json")for n in want)==18,"independent full raw evidence inventory")
        cases=[]
        for row,rec in zip(report["cases"],receipt["cases"],strict=True):
            case=row["case"];p=lane+case+"/"
            need(rec["case"]==case and all(D(z.read(p+n))==h for n,h in rec["rawSha256"].items()),"exact case original raw hashes")
            frames=[]
            for f in row["frames"]:
                stem=p+f["name"];png=z.read(stem+".png");c=z.read(stem+"-cpu.rgba");g=z.read(stem+"-gpu.rgba");scene=z.read(stem+".scene.json")
                im=Image.open(io.BytesIO(png));need(im.format=="PNG"and im.size==(f["width"],f["height"])and im.convert("RGBA").tobytes()==g,"independent Pillow decoded all actual native PNG bytes")
                need(D(c)==f["cpu"]["sha256"]and D(g)==f["gpu"]["sha256"]and D(png)==f["gpu"]["pngSha256"]and D(scene)==f["sceneSha256"],"independent exact per-frame raw digests")
                frames.append({"name":f["name"],"extent":[f["width"],f["height"]],"cpu":D(c),"gpu":D(g),"png":D(png),"scene":D(scene)})
            loss=row["loss"];target=row["target"];d=row["state"]["diagnostic"]
            need(d["firstError"]is None and d["dropped"]==0 and d["deviceCount"]==3 and d["contextCount"]==2 and d["firstLoss"]["reason"]=="destroyed" and d["firstLoss"]["device"]==loss["oldId"],"actual independent native old/restored/reference device proof")
            cases.append({"case":case,"classification":rec["classification"],"callbackEntry":target["callbackEntry"],"innerReturn":target["innerReturn"],"outerReturn":target["outerReturn"],"finalDesired":target["finalDesired"],"restoredExtent":target["restoredExtent"],"sequence":target["sequence"],"nativeDevices":rec["nativeDevices"],"frames":frames,"nativeLoss":d["firstLoss"],"actualRawFileCount":len(rec["rawSha256"])})
        return {"schema":1,"run":RUN,"job":JOB,"helper":HELPER,"source":SOURCE,"artifact":artifact,"originalBytes":size,"originalSha256":sha,"zipFiles":len(names),"manifestRows":len(mf),"manifestSha256":D(z.read("SHA256SUMS")),"verifiedOriginalPackageMembers":len(members),"freshSha256":FRESH_SHA,"npmSha256":NPM_SHA,"classification":receipt["classification"],"targetPass":receipt["targetPass"],"originalExit":receipt["originalExit"],"originalGuardReplayByteExact":True,"guardSha256":D(guard),"receiptSha256":D(z.read("loss-resize-receipt.json")),"actualPngDecodeExact":18,"actualRgbaFiles":36,"cases":cases,"scope":"Archive-only independent audit of actual software-browser WebGPU diagnostic. No hardware/physical performance claim, no product/browser re-execution."}
if __name__=="__main__":
    raw,fresh_path,runner,guard=map(Path,sys.argv[1:5]);r=audit(raw,fresh_path,runner,guard,int(sys.argv[5]),sys.argv[6],int(sys.argv[7]));print(json.dumps(r,indent=2))
