#!/usr/bin/env python3
"""Independent R36 actual fixed renderer options raw audit, no renderer/browser/product code."""
import argparse,hashlib,io,json,stat,sys,tarfile,tempfile,zipfile,subprocess
from pathlib import Path,PurePosixPath
from PIL import Image
D=lambda b:hashlib.sha256(b).hexdigest()
REFERENCE={
  "commit": "8ddb7fa709a0bbf0122143e6a5ab8f1b3995a54b",
  "tree": "63c88f31b2bdd3512353b1bf6251c839c90cd92e",
  "buildSource": "a33a6c9db66edbfacb0b170a12b2d2a06b3ab32a",
  "buildHelper": "c877f030cf6fc40096b254fb9a373d5063aab4df",
  "freshRun": 51667174298,
  "freshJob": 159710371133,
  "artifactId": 17801893627,
  "archiveSha256": "a0e8db3228bf7ef3ea221a9efa83b741f6a99234112d98d12534adfc336853db",
  "npmSha256": "3ea3fd123000b83b670d0c7d937e215ef593d95be9a2deb8e1a13b8d0543747a",
  "npmBytes": 2417726,
  "npmReportSha256": "0cb0a1b7c7fbcbcd7a35540fd773816e757f293b33a4d1b84f10e30d582f994d",
  "npmMembers": 65,
  "unpackedBytes": 7497032,
  "bindingSha256": "051b18981cf12f16c5e234c033fd164acf66c3c7b19ce274137f579be6886af9",
  "bindingInputSha256": "7e0fa5a5094841c0eef5a87693b0516e927624ebdd26e1509030347c682c1790",
  "bindingInputs": 208,
  "bindingOutputs": 11,
  "stampSha256": "59f683859923ef905149d159af5100b3395236faa5e2d839b3b17cfd061320d4",
  "gpuBlob": "01704a05f5c90c9f2e89a658c5baf35045c6bac5",
  "gpuSourceSha256": "bcc35bbf0acfd219c9e51e78dface3b4c091f9996cededcd4f1fa92487b60e65",
  "gpuSourceBytes": 16666,
  "typesBlob": "c4b37b75b269eaaa9974dbce2ddeb2bccfcea948",
  "typesSourceSha256": "0d7f68ba8269c3dbe103c504b908f70016ee7a2e20de1eb6386f2d63a31a9a1e",
  "typesSourceBytes": 29279,
  "gpuJsSha256": "d42fdf4acbb43691da58e2d4110d616348f3e4206871235b4b210b86f262b367",
  "cpuWasmSha256": "a11117a3444b7c80dfe7bc07ef964a55b3309e5e84b5978937c6ca4c9f0d9e1d",
  "gpuWasmSha256": "3c813794df6b21619676f2bd0d0e5df7ef38fc7dadb4af0bfdf6f2ed96cb7648"
}
HELPER="bf50a924b9c64a4cf9b3b5d4486a550fef300303"
HELPER_TREE="4bbccc54c945a5a2dfdb17e7776cb74d27ae1111"
COMMON="b147f80f88aa0726df056dbc18d115a2f7241a69"
COMMON_TREE="16848431472b0d39741b9a8340ca558eb350b5b4"
GUARD_SHA="6f8f28bebafb5f8618be2a4fe2f739b0c45f10b167ea85771e0d011efa376786"
def need(x,msg):
    if not x:raise ValueError(msg)
def inventory(z,expected=None):
    names=set();fold=set()
    for q in z.infolist():
        name=q.filename.rstrip("/") if q.is_dir() else q.filename;p=PurePosixPath(name)
        need(bool(p.parts) and str(p)==name and not p.is_absolute() and ".." not in p.parts and "\\" not in name and name.casefold() not in fold,"safe exact ZIP paths")
        need(stat.S_IFMT(q.external_attr>>16) in (0,stat.S_IFDIR if q.is_dir() else stat.S_IFREG),"regular ZIP entries")
        fold.add(name.casefold())
        if not q.is_dir():names.add(name)
    need(z.testzip() is None and sum(q.file_size for q in z.infolist())<128*1024*1024,"all ZIP CRC and bounded")
    if expected is not None:need(len(names)==expected,"exact ZIP member count")
    mf={}
    for line in z.read("SHA256SUMS").decode().splitlines():
        h,n=line.split("  ",1);n=n.removeprefix("./")
        need(n not in mf and n in names and D(z.read(n))==h,"exact manifest member "+n);mf[n]=h
    need(set(mf)==names-{"SHA256SUMS"},"complete exact manifest")
    return names,mf
def source_package(path):
    b=path.read_bytes();need(len(b)==4872600 and D(b)==REFERENCE["archiveSha256"],"exact fresh R35 archive bytes")
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        names,mf=inventory(z,153);need(len(mf)==152,"whole exact fresh manifest")
        rep=z.read("npm/web-package-report.json");need(D(rep)==REFERENCE["npmReportSha256"],"exact npm report")
        npm=json.loads(rep);tb=z.read("npm/"+npm["archive"]);need(len(tb)==REFERENCE["npmBytes"] and D(tb)==REFERENCE["npmSha256"],"original exact npm tar")
        rows={r["path"]:{"bytes":r["bytes"],"sha256":r["sha256"]}for r in npm["files"]};got={};raw={}
        with tarfile.open(fileobj=io.BytesIO(tb),mode="r:gz") as t:
            for q in t:
                need(q.isfile() and q.name.startswith("package/") and ".." not in PurePosixPath(q.name).parts,"safe regular npm member")
                n=q.name.removeprefix("package/");need(n not in got,"unique npm member")
                x=t.extractfile(q).read();raw[n]=x;got[n]={"bytes":len(x),"sha256":D(x)}
        need(rows==got and len(got)==65 and sum(x["bytes"]for x in got.values())==REFERENCE["unpackedBytes"],"full exact fresh npm65 actual member bytes")
        need(got["src/gpu.ts"]=={"sha256":REFERENCE["gpuSourceSha256"],"bytes":REFERENCE["gpuSourceBytes"]} and got["src/types.ts"]=={"sha256":REFERENCE["typesSourceSha256"],"bytes":REFERENCE["typesSourceBytes"]},"actual fixed-options contract/source")
        need(got["dist/gpu.js"]["sha256"]==REFERENCE["gpuJsSha256"] and got["wasm/BUILD_BINDING.json"]["sha256"]==REFERENCE["bindingSha256"],"exact compiled SDK and fresh binding")
        bind=json.loads(raw["wasm/BUILD_BINDING.json"]);need(bind["inputs"]["sha256"]==REFERENCE["bindingInputSha256"] and len(bind["inputs"]["files"])==208 and len(bind["outputs"])==11 and all(D(raw[k.removeprefix("packages/tria-web/")])==h for k,h in bind["outputs"].items()),"all original bound generated outputs")
        return got,rep
def pixel(raw,id):
    need(len(raw)==65*65*4 and all(raw[i]==255 for i in range(3,len(raw),4)),"exact opaque full RGBA")
    i=4*(32*65+32);center=list(raw[i:i+4]);color=[255,0,0,255]if id=="A" else[0,0,255,255]
    n=sum(raw[i:i+3]!=b"\0\0\0" for i in range(0,len(raw),4))
    need(0<n<65*65 and all(abs(a-b)<=5 for a,b in zip(center,color,strict=True)),"actual independent colored sphere "+id)
    return {"sha256":D(raw),"covered":n,"center":center}
def audit(a):
    raw=a.archive.read_bytes();need(len(raw)==a.bytes and D(raw)==a.sha256,"original shared actual diagnostic ZIP immutable")
    got,report_bytes=source_package(a.fresh)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names,mf=inventory(z);J=lambda n:json.loads(z.read(n))
        need(z.read("source.txt").decode().splitlines()==[HELPER,HELPER_TREE,COMMON,COMMON_TREE,REFERENCE["commit"]],"exact actual test/helper/source lineage")
        need(z.read("npm-web-package-report.json")==report_bytes,"exact original npm report included")
        v=J("original-package-verification.json")
        need(v["artifact"]==REFERENCE["archiveSha256"] and v["zipMembers"]==153 and v["manifestRows"]==152 and v["npmSha256"]==REFERENCE["npmSha256"] and v["npmMembers"]==65 and v["exactPackageSourceAndRawOutputs"] is True,"actual hosted original package byte verification")
        i=J("installed-member-receipt.json")
        need(i["exactAllBytes"] is True and i["members"]==65 and i["archiveSha256"]==REFERENCE["npmSha256"] and i["packageMembers"]=={n:[d["bytes"],d["sha256"]]for n,d in got.items()},"actual exact installed pre-run inventory")
        need(J("post-installed-member-receipt.json")=={"members":65,"exactAllBytes":True,"archiveSha256":REFERENCE["npmSha256"]},"actual exact original installed package post-run rehash")
        need(D(z.read("fixed-options-guard.py"))==GUARD_SHA and D(a.guard.read_bytes())==GUARD_SHA,"exact authored independent guard (not arbitrary archived code)")
        p="fixed-options/"
        r=J(p+"report.json");guard=J("fixed-options-receipt.json");rc=int(z.read("fixed-options-exit.txt"))
        need(r["package"]=={"reference":REFERENCE,"members":65,"exactAllBytes":True} and r["packageAfterVerified"] is True,"actual exact fresh runner package pre/post identity")
        need(int(z.read("fixed-options-guard-exit.txt"))==0 and guard["classificationVerified"] is True and guard["originalExit"]==rc,"actual classifier verified specific outcome")
        need((guard["classification"],guard["targetPass"],rc) in (("confirmed_guarded_red",False,1),("no_gap_observed",True,0)),"only exact actual guarded outcome")
        need((guard["actualPngFiles"],guard["actualRgbaFiles"],guard["actualSceneFiles"],guard["actualTrustedEvents"],guard["actualCallbacks"],guard["actualNativeOwners"])==(9,18,9,4,4,2),"complete actual images/events/counts")
        names_hash={};first={};frames=[]
        for row in r["frames"]:
            id=row["id"];name=row["name"];stem=p+name
            c=z.read(stem+"-cpu.rgba");g=z.read(stem+"-gpu.rgba");png=z.read(stem+".png");scene=z.read(stem+".scene.json")
            with Image.open(io.BytesIO(png)) as image:need(image.format=="PNG" and image.size==(65,65) and image.convert("RGBA").tobytes()==g,"independent full true PNG decode")
            need(pixel(c,id)==row["cpu"] and {**pixel(g,id),"pngSha256":D(png)}==row["gpu"] and D(scene)==row["sceneSha256"],"all actual raw image/scene metadata")
            need(row["after"]==row["before"]+2 and row["backend"]=="webgl2" and row["fence"]=="webgl2" and row["otherBefore"]==row["otherAfter"],"actual GPU+CPU frames and owner independent")
            value=(D(c),D(g),D(scene));need(id not in first or first[id]==value,"same actual owner image before/after")
            first[id]=value
            for suf,b in (("-cpu.rgba",c),("-gpu.rgba",g),(".png",png),(".scene.json",scene)):names_hash[name+suf]=D(b)
            frames.append({"owner":id,"name":name,"frameCounts":[row["before"],row["after"]],"cpu":D(c),"gpu":D(g),"png":D(png),"scene":D(scene)})
        need(len(frames)==9 and first["A"][0]!=first["B"][0] and first["A"][1]!=first["B"][1],"independent actual red vs blue images")
        need(names_hash==guard["rawSha256"] and set(n.removeprefix(p)for n in names if n.startswith(p))==set(names_hash)|{"report.json"},"exact raw manifest and file inventory")
        callbacks=r["final"]["callbacks"];events=r["final"]["events"];t=r["target"]
        need(len(callbacks)==4 and [q["kind"] for q in callbacks]==["lost","restored","lost","restored"] and all(len(v)==2 and all(e["isTrusted"] for e in v) for v in events.values()),"actual four trusted native event/callback records")
        # Complete independent raw-state/event/option reconstruction and exact receipt byte comparison.
        with tempfile.TemporaryDirectory(prefix="r36-fixed-options-independent-") as td:
            w=Path(td)
            for n in names:
                if n.startswith(p) or n in ("fixed-options-exit.txt","fixed-options.log"):
                    dest=w/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(n))
            out=w/"receipt.json"
            rr=subprocess.run([sys.executable,str(a.guard.resolve()),str(w/"fixed-options"),str(w/"fixed-options-exit.txt"),str(w/"fixed-options.log"),str(out)],capture_output=True,text=True)
            need(rr.returncode==0 and out.read_bytes()==z.read("fixed-options-receipt.json"),"independent exact complete raw classifier receipt replay")
        joint=J("joint-classification.json")
        need(joint["fixedOptions"]["classification"]==guard["classification"] and joint["fixedOptions"]["targetPass"]==guard["targetPass"] and joint["fixedOptions"]["originalExit"]==rc,"joint specific actual diagnostic classification")
        return {"verified":True,"scope":"Actual software Chromium forced WebGL2 two independent owners; independently raw-verified exact options ownership and policy only. No physical GPU, WebGPU, production correction or final release claim.","run":51672379023,"job":159727667182,"artifactId":a.artifact_id,"archiveBytes":len(raw),"archiveSha256":D(raw),"zipFiles":len(names),"manifestRows":len(mf),"manifestSha256":D(z.read("SHA256SUMS")),"classification":guard["classification"],"targetPass":guard["targetPass"],"originalExit":rc,"actualBrowser":r["browser"],"actualPackage":r["package"],"rawReportSha256":D(z.read(p+"report.json")),"guardReceiptSha256":D(z.read("fixed-options-receipt.json")),"target":t,"actualTrustedNativeEvents":events,"actualCallbacks":callbacks,"actualPngFiles":9,"actualRgbaFiles":18,"actualSceneFiles":9,"frames":frames,"jointClassification":joint,"rawSha256":names_hash}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive",type=Path);p.add_argument("sha256");p.add_argument("bytes",type=int);p.add_argument("fresh",type=Path);p.add_argument("guard",type=Path);p.add_argument("artifact_id",type=int)
    try:print(json.dumps(audit(p.parse_args()),indent=2))
    except Exception as e:print(json.dumps({"verified":False,"error":str(e)or type(e).__name__},indent=2));sys.exit(1)
