#!/usr/bin/env python3
"""Independent archive-only R41 SSR actual baseline verification.
Replays exact independent original guard against actual raw frames, exact
accepted package, native uniform bytes, analytic geometry and terminal logs.
No browser, compiler, Tria module import, native commands or product mutation.
Always retains partial/inconclusive observations without classifying arbitrary
failure as a defect. Original ZIP remains immutable.
"""
import argparse,hashlib,io,json,math,re,runpy,stat,struct,sys,tarfile,tempfile,types,zipfile
from pathlib import Path,PurePosixPath
import yaml
D=lambda b:hashlib.sha256(b).hexdigest()
G=lambda b:hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
C=lambda x:(json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()
HEAD="178e529d4c2c0c54bf96f45570141888c5baa51e";RUN=51723206495;JOB=159894575491
COMMON="cc4b0416584433fa969c2c157b7c2186e0380450";COMMON_TREE="6fc0072e637a23d0b6cca0f9b419d14191c4d7ba"
FINAL="f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9";FINAL_TREE="aebc9276aad0ab4cf0e75bda904a1238936015f0"
WORKFLOW_SHA="c6dbc57f1cd0daeb5b4bb521bbcee303158655bd6070ff87f22b121a4a7e3305"
RUNNER_SHA="73f9c1e8098f493a8237117258c1fa01ebd60dd9a418c2ea2092d5b73eba0c65"
GUARD_SHA="92d94e5a200485062f6b453e21f31d148ff39df897416f2eb639fbf4a3b0a51f"
DOC_SHA="a179f848267a9295ec796b2a3b7ebbeea4a94503c35bfee0c28789fb445813be"
FRESH_SHA="c94cb25ed6bee875bfe6ee76c4e839df98a48c1877785d8dedbe299be990097a"
NPM_SHA="e743e641a575b38215aba157d3c839aae2cd02f7ff0be4ac03a9d827f9bc7727"
REPORT_SHA="0cbbeba174c06bb76796952fa8bed9a0204e7ddd70d2b644ca0c3329e4c7b365"
BINDING_SHA="a9dd24518d1feab25468dffc14f1019b7d805fb1a970456cdc9a7419aaac3977"
def need(v,m):
    if not v:raise ValueError(m)
def exact(raw,h,m):need(D(raw)==h,m);return raw
def mod(name,b):m=types.ModuleType(name);exec(compile(b,"<"+name+">","exec"),m.__dict__);return m
def safe_names(z):
    names=set();fold=set()
    for q in z.infolist():
        n=q.filename.rstrip("/")if q.is_dir()else q.filename;p=PurePosixPath(n)
        need(bool(p.parts)and str(p)==n and not p.is_absolute()and ".."not in p.parts and "\\"not in n and n.casefold()not in fold,"safe unique archive path")
        need(stat.S_IFMT(q.external_attr>>16)in(0,stat.S_IFDIR if q.is_dir()else stat.S_IFREG),"regular archive entry")
        fold.add(n.casefold())
        if not q.is_dir():names.add(n)
    need(z.testzip()is None and sum(q.file_size for q in z.infolist()if not q.is_dir())<128*1024*1024,"bounded complete archive CRC")
    return names
def manifest(z,names):
    mf={}
    for row in z.read("SHA256SUMS").decode().splitlines():
        h,n=row.split("  ",1);n=n.removeprefix("./")
        need(re.fullmatch("[0-9a-f]{64}",h)and n not in mf and n in names and D(z.read(n))==h,"exact manifest "+n);mf[n]=h
    need(set(mf)==names-{"SHA256SUMS"},"complete exact manifest cover")
    return mf
def package(fresh,P,guard):
    b=exact(fresh.read_bytes(),FRESH_SHA,"exact accepted actual fresh artifact")
    need(len(b)==5001634,"exact fresh size")
    with zipfile.ZipFile(io.BytesIO(b))as z:
        names=safe_names(z);mf=manifest(z,names)
        need(len(names)==239 and len(mf)==238 and D(z.read("SHA256SUMS"))==P["BUILD_ARCHIVE_MANIFEST_SHA256"],"fresh actual source/archive manifest")
        rb=exact(z.read("npm/web-package-report.json"),REPORT_SHA,"exact actual package report");r=json.loads(rb)
        tb=exact(z.read("npm/"+r["archive"]),NPM_SHA,"exact actual npm65 bytes");need(len(tb)==2431698 and r["archiveBytes"]==len(tb) and r["archiveSha256"]==D(tb),"exact npm size/digest")
        src={}
        with tarfile.open(fileobj=io.BytesIO(tb),mode="r:gz")as t:
            for item in t:
                n=item.name.removeprefix("package/");need(item.isfile()and item.name.startswith("package/")and n not in src and ".."not in PurePosixPath(n).parts,"safe exact package member");src[n]=t.extractfile(item).read()
        members={n:dict(bytes=len(v),sha256=D(v))for n,v in src.items()};need(members=={q["path"]:dict(bytes=q["bytes"],sha256=q["sha256"])for q in r["files"]}and len(src)==len(r["files"])==65 and sum(v["bytes"]for v in members.values())==r["unpackedBytes"]==7535399,"all 65 actual exact report members")
        bb=exact(src["wasm/BUILD_BINDING.json"],BINDING_SHA,"exact actual fresh binding");bind=json.loads(bb)
        need(bb==z.read("wasm/BUILD_BINDING.json")and bind["mode"]=="fresh_build"and len(bind["inputs"]["files"])==208 and len(bind["outputs"])==11,"exact real fresh binding inventory")
        need(D(json.dumps(bind["inputs"]["files"],sort_keys=True,separators=(",",":")).encode())==bind["inputs"]["sha256"]==P["BINDING_INPUT_SHA256"],"exact canonical native input digest")
        for n,h in bind["outputs"].items():need(D(src[n.removeprefix("packages/tria-web/")])==h,"exact all bound generated outputs")
        for n,h in guard.REFERENCE["sourceInputs"].items():need(bind["inputs"]["files"][n]==h,"exact focused native binding input "+n)
        need(len(guard.REFERENCE["sourceInputs"])==11 and guard.REFERENCE["commit"]==FINAL and guard.REFERENCE["tree"]==FINAL_TREE,"exact baseline reference")
        for n,k in (("tria_wasm_bg.wasm","CPU"),("tria_wasm_gpu_bg.wasm","GPU")):need(src["wasm/"+n]==z.read("wasm/"+n)and D(src["wasm/"+n])==P[k+"_WASM_SHA256"]and len(src["wasm/"+n])==int(P[k+"_WASM_BYTES"]),"exact actual bound "+n)
        provenance={dst:z.read(n)for n,dst in (("npm/web-package-report.json","npm-package-report.json"),("wasm/BUILD_BINDING.json","BUILD_BINDING.json"),("wasm/SOURCES.sha256","SOURCES.sha256"),("SHA256SUMS","fresh-archive-SHA256SUMS"),("source-commit.txt","build-source-commit.txt"),("evidence/web-binding-inventory.json","web-binding-inventory.json"),("evidence/web-inputs-before.json","web-inputs-before.json"),("evidence/ply-declarations.log","ply-declarations.log"))}
        return src,r,rb,members,provenance
def audit(a):
    provider=json.loads(a.provider.read_bytes());need((provider["head"],provider["run"],provider["job"])==(HEAD,RUN,JOB),"exact provider run/job/helper")
    wf=exact(a.workflow.read_bytes(),WORKFLOW_SHA,"exact actual helper workflow");j=yaml.safe_load(wf)["jobs"]["exact-browser-replay"];P=j["env"]
    need(P["BOUND_COMMIT"]==FINAL and P["BOUND_TREE"]==FINAL_TREE and P["BUILD_ARTIFACT_SHA256"]==FRESH_SHA and P["NPM_ARCHIVE_SHA256"]==NPM_SHA and P["BINDING_SHA256"]==BINDING_SHA,"exact accepted actual package helper pins")
    runner=exact(a.runner.read_bytes(),RUNNER_SHA,"exact original common runner");guard_raw=exact(a.guard.read_bytes(),GUARD_SHA,"exact original common external guard");doc=exact(a.doc.read_bytes(),DOC_SHA,"exact original common design")
    original_guard=mod("r41_ssr_exact_original_guard",guard_raw)
    need(guard_raw.count(b"(w,h)==(80,64)")==1,"exact unique stale inherited decoder extent")
    normalized=guard_raw.replace(b"(w,h)==(80,64)",b"(w,h)==(97,73)")
    need(D(normalized)=="49ee5652c4484724c338299af285a6ad33a7465650702634ab446bf5a798813d"and normalized.replace(b"(w,h)==(97,73)",b"(w,h)==(80,64)",1)==guard_raw,"only the authorized decoded extent literal, exact inverse")
    guard=mod("r41_ssr_extent_only_normalized_guard",normalized)
    ref=json.loads(runner.split(b"const REFERENCE=Object.freeze(",1)[1].split(b");\nconst D=",1)[0])
    need(ref==guard.REFERENCE,"identical independently authored package references")
    src,r,rb,members,provenance=package(a.fresh,P,guard)
    raw=a.archive.read_bytes();need(len(raw)==provider["bytes"]and D(raw)==provider["sha256"],"exact actual provider artifact original")
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names=safe_names(z);mf=manifest(z,names)
        need(len(names)==provider["zipMembers"]and D(z.read("SHA256SUMS"))==provider["manifestSha256"],"complete actual joint raw manifest")
        result=dict(provider=provider,zipMembers=len(names),manifestRows=len(mf),manifestSha256=D(z.read("SHA256SUMS")),package65=True,sourcePins11=True,analyticRoi=guard.analytic(),lanes={})
        need(z.read("r41-helper-source.txt").decode().splitlines()[:5]==[HEAD,provider["tree"],COMMON,COMMON_TREE,FINAL],"exact helper/common/accepted source lineage")
        fixture=j["steps"][4]["run"].split("<<'R41_TEST_PINS' > \"$EVIDENCE/r41-test-pins.tsv\"\n",1)[1].split("\nR41_TEST_PINS",1)[0]+"\n"
        need(z.read("r41-test-pins.tsv")==fixture.encode(),"exact actual21 test-only paths")
        pins={q[4]:q[:4]for q in (line.split("\t")for line in fixture.splitlines())}
        need(len(pins)==21,"all21 exact test-only paths")
        for n,b in (("scripts/verify-webgpu-ssr-distance.cjs",runner),("scripts/verify-webgpu-ssr-distance-receipt.py",guard_raw),("docs/R41_SSR_MAX_DISTANCE.md",doc)):need(pins[n]==["100644",G(b),D(b),str(len(b))],"exact actual SSR selected bytes")
        for n,b in provenance.items():need(z.read(n)==b,"actual original fresh provenance copy "+n)
        inp=json.loads(z.read("input-receipt.json"))
        need(inp["boundCommit"]==FINAL and inp["boundTree"]==FINAL_TREE and inp["artifactSha256"]==FRESH_SHA and inp["npmArchiveSha256"]==NPM_SHA and inp["bindingSha256"]==BINDING_SHA and inp["freshBuildReceipt"] is True and inp["recompiledInThisJob"] is False and inp["npmFiles"]==65 and inp["bindingInputs"]==208 and inp["bindingOutputs"]==11,"exact actual prior accepted package input receipt")
        result["inputReceiptSha256"]=D(z.read("input-receipt.json"))
        if "r41-package-post.json"in names:
            post=json.loads(z.read("r41-package-post.json"));need(post["count"]==65 and post["allExact"]is True and post["members"]==r["files"],"all65 exact after actual run")
            result["packagePostSha256"]=D(z.read("r41-package-post.json"))
        else:result["packagePostMissing"]=True
        with tempfile.TemporaryDirectory(prefix="r41-ssr-actual-independent-")as td:
            p=Path(td);installed=p/"package";installed.mkdir();report=p/"npm-report.json";report.write_bytes(rb)
            for n,b in src.items():
                x=installed/n;x.parent.mkdir(parents=True,exist_ok=True);x.write_bytes(b)
            need(guard.verify_package(installed,report)==dict(reference=guard.REFERENCE,members=65,exactAllBytes=True),"independent original actual package reference guard")
            for backend in ("webgpu","webgl2"):
                stem="ssr-"+backend;out={}
                try:
                    for n in names:
                        if n.startswith(stem+"/")or n in(stem+".exit",stem+".log"):
                            x=p/n;x.parent.mkdir(parents=True,exist_ok=True);x.write_bytes(z.read(n))
                    png=[n for n in names if n.startswith(stem+"/")and n.endswith(".png")];out["actualRawPngFiles"]=len(png)
                    rgba=[n for n in names if n.startswith(stem+"/")and n.endswith(".rgba")];out["actualRawRgbaFiles"]=len(rgba)
                    uniforms=[n for n in names if n.startswith(stem+"/")and n.endswith(".uniform.bin")];out["actualRawUniformFiles"]=len(uniforms)
                    out["runnerExit"]=int((p/(stem+".exit")).read_text())
                    if (p/stem/"report.json").is_file():
                        rraw=json.loads((p/stem/"report.json").read_bytes());out["runnerStatus"]=rraw.get("status");out["runnerError"]=rraw.get("error")
                    else:out["runnerReportMissing"]=True
                    try:original_guard.audit(p/stem,p/(stem+".exit"),p/(stem+".log"),report,installed)
                    except ValueError as x:need(str(x)=="unsupported or unsafe screenshot encoding","exact original stale extent failure replay")
                    else:raise AssertionError("original stale extent guard unexpectedly accepted")
                    hosted=json.loads(z.read(stem+"-receipt.json"))
                    need(hosted==dict(schema=1,classification="inconclusive",classificationVerified=False,targetPass=False,error="unsupported or unsafe screenshot encoding")and z.read(stem+"-guard.exit").strip()==b"1","exact original actual guard inconclusive, never remap original")
                    out["originalGuardReceipt"]=hosted;out["originalGuardReceiptSha256"]=D(z.read(stem+"-receipt.json"))
                    from PIL import Image
                    independent=[]
                    for n in sorted(png):
                        b=z.read(n);shape=struct.unpack(">IIBBBBB",b[16:29])
                        need(shape==(97,73,8,2,0,0,0),"actual exact PNG IHDR extent/RGB8/noninterlaced")
                        with Image.open(io.BytesIO(b))as im:
                            need(im.size==(97,73)and im.mode=="RGB","independent actual PNG physical encoding")
                            im.load();decoded=im.convert("RGBA").tobytes()
                        raw_rgba=z.read(n[:-4]+".rgba")
                        need(len(decoded)==97*73*4 and decoded==raw_rgba,"independent actual full PNG/RGBA equality")
                        independent.append(dict(name=n,ihdr=list(shape),pngSha256=D(b),rgbaSha256=D(decoded),exact=True))
                    out["independentPngDecode"]=independent
                    rr=guard.audit(p/stem,p/(stem+".exit"),p/(stem+".log"),report,installed)
                    normalized_receipt=(json.dumps(rr,indent=2)+"\n").encode()
                    out["normalizedGuardReceiptSha256"]=D(normalized_receipt)
                    need(D(normalized_receipt)==("c81a42e50a87958bec5b98700f4d0ea14363c9ea83a3226a4d884822bbe53bf3"if backend=="webgpu"else"e3c8094b019d2f8ccbd928890d048b776df0390885b3516ac8b2777330ebfe28"),"exact independent normalized actual receipt")
                    want=(2,11,11,11,11,11,47,4)if backend=="webgpu"else(1,8,8,8,8,0,26,4)
                    need(tuple(rr[k]for k in("cases","frames","png","rgba","scenes","uniforms","rawFiles","invalidControls"))==want,"exact actual complete lane counts")
                    need(rr["classificationVerified"] is True,"actual guard complete")
                    out.update(classification=rr["classification"],classificationVerified=True,normalizedReceipt=rr)
                    if backend=="webgpu":
                        need(rr["classification"]in("confirmed_guarded_red","no_gap_observed"),"actual recognized WebGPU result")
                        native={n.removesuffix(".uniform.bin").split("/")[-1]:list(struct.unpack_from("<2f",z.read(n),404))for n in uniforms}
                        out["actualRawNativeIntensityDistance"]=native
                        for name,value in (("short005",.05),("short010",.1),("medium025",.25),("long050",.5)):need(native[name]==[1.,guard.f32(value)],"independent actual distinct native distance "+name)
                        out["actualPixelWitness"]=rr["result"]
                    else:need(rr["classification"]=="healthy_control"and rr["targetPass"]is True,"actual independent GL2 healthy control")
                except Exception as x:out["classification"]="inconclusive";out["classificationVerified"]=False;out["independentError"]=str(x)or type(x).__name__
                result["lanes"][backend]=out
        if "r41-joined-classifications.json"in names:
            joined=json.loads(z.read("r41-joined-classifications.json"));result["joined"]=joined
            need(joined["allVerified"]is True,"actual strict joined classifier")
            need(joined["ssrWebGPU"]==result["lanes"]["webgpu"]["classification"]and joined["ssrWebGL2"]==result["lanes"]["webgl2"]["classification"],"exact joined SSR classifications")
        result["ssrClassificationVerified"]=all(x.get("classificationVerified")is True for x in result["lanes"].values())and result["lanes"]["webgl2"]["classification"]=="healthy_control"and "packagePostSha256"in result
        result["guardCorrection"]={"originalSha256":GUARD_SHA,"normalizedSha256":D(normalized),"exactInverse":True,"soleLiteral":"(w,h)==(80,64) → (w,h)==(97,73)","originalHostedGuards":"inconclusive; dimension mismatch","readOnlyReplay":True};result["scope"]="Actual immutable original archive, original inconclusive external guard failure replay plus exact extent-only normalized strict raw replays; no new browser, native renderer or product runtime. Independent target classification does not represent broad SSR parity or physical hardware."
        return result
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in("archive","fresh","workflow","runner","guard","doc","provider"):p.add_argument(n,type=Path)
    try:print(json.dumps(audit(p.parse_args()),indent=2))
    except Exception as x:print(json.dumps({"ssrClassificationVerified":False,"error":str(x)or type(x).__name__},indent=2));raise
