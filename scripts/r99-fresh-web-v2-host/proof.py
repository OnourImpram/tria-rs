#!/usr/bin/env python3
"""R99 targeted Web adoption, exact current TypeScript/package producer joins.
Original WASM and strict observations are historical and never named current."""
import argparse, hashlib, io, json, os, re, subprocess, sys, tarfile
from pathlib import Path, PurePosixPath
ROOT=Path.cwd().resolve()
HERE=ROOT/"scripts/r99-fresh-web-v2-host"
RROOT=ROOT/"scripts/r99-corrected-web-v2-root"
E=ROOT/"dist/r99-combined-fresh-web-v2"
V1="cc209b00adf96bc1c4e0b9d8a8f8db138bfc0e2d"
N="916587ac3300eec4c49d3545fce81a18abf43c7e"
ORIGINAL_PREFIX="dist/r99-combined-fresh-web/"
WASM_PREFIX="packages/tria-web/wasm/"
OLD_MAP=dict(bytes=28422,sha256="f484ced26c601b85db939b12770a6b29d417af281f8370e60b037564f89c82d3")
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda v:json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
J=lambda v:(json.dumps(v,sort_keys=True,indent=2)+"\n").encode()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def safe(n):
    q=PurePosixPath(n);need(q.as_posix()==n and not q.is_absolute() and all(p not in ("",".","..")for p in n.split("/")) and chr(92) not in n,"unsafe regular path "+n)
    return n
def read(p):
    need(p.is_file() and not p.is_symlink() and p.resolve()==p,"regular exact path "+str(p))
    return p.read_bytes()
def rd(p):return load(read(p))
def put(p,b):
    need(not p.exists() and not p.is_symlink() and p.parent.resolve()==p.parent,"new output only "+str(p))
    p.write_bytes(b)
def git(*a):
    return subprocess.check_output(["git","-C",str(ROOT),*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
def direct(c,n):return git("show",c+":"+safe(n))
def parents(c):
    return [x[7:].decode()for x in git("cat-file","commit",c).split(b"\n\n",1)[0].splitlines()if x.startswith(b"parent ")]
def exact_status(adopted,q):
    a=git("diff","--name-only","HEAD","-z").decode().split("\0")
    need(set(a)-{""}==(set(q["originalGenerated"])if adopted else set()),"tracked changes exactly known adoption only")
    need(not git("ls-files","--others","--exclude-standard","-z"),"no untracked nonignored source")
def origin():
    raw=read(HERE/"original-v1.json");need(M(raw)==OLD_MAP,"exact independently archived original V1 map")
    q=load(raw);need(q["run"]==52731904390 and q["job"]==163203269108 and q["artifact"]==18232404320 and q["archive"]==dict(bytes=6954315,sha256="8a0f020e62dbf5a805baeda8daf68e598e67bacdc9fee184a33048de6e3c7a62")and q["log"]==dict(bytes=6937314,sha256="98cc5ebecb791e834da98e2ed253b4833b8f709bdd0e828ec9586f959b8d0e31"),"immutable original V1 failure origin")
    need(len(q["originalMembers"])==51 and H(C(q["originalMembers"]))=="16cd4feb8a9aee36a788df3d9ea5cec9482b6070f049bccb03c79a1042ac555b"and len(q["originalGenerated"])==10 and len(q["originalCompilerOutputs"])==11 and len(q["originalExitPairs"])==12,"original actual archive map and process count")
    need(q["originalObserved"]==dict(source=979,sourcePassed=977,sourceFailed=2,installedTapBlocks=79,installedPassed=601,installedFailed=2,assetInstalledBlock80NotReached=True,canonicalReportMissing=True),"actual original whole source and installed failure")
    return q
def source(q,adopted):
    p=rd(RROOT/"source-pins.json");need(p["bound"] is True,"unbound source cannot observe")
    c,t=git("rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    eff=p["effective"];need(parents(c)==[eff["commit"]] and git("rev-parse",eff["commit"]+"^{tree}").decode().strip()==eff["tree"] and parents(eff["commit"])==[N],"one recovery helper/one effective TS source child")
    old=load(direct(V1,"scripts/r99-fresh-host/source-pins.json"))
    st=load(direct(V1,"scripts/r99-studio-textured-gltf-trio-corrected-host/source-pins.json"))
    sys.path.insert(0,str(ROOT/"scripts"))
    from artifact_inputs import input_snapshot
    from package import project
    names={n for n,_ in project(ROOT,rebuilding_web=True)}
    web=input_snapshot(ROOT,names,"web");studio=input_snapshot(ROOT,names,"studio")
    for label,x,w,want in (("web",web,old["web"],q["freshWebCompiler"]),("studio",studio,st["studioInputs"],q["studioCompiler"])):
        need(x==w and dict(count=len(x["files"]),sha256=x["sha256"])==want,"all exact original/current "+label+" compiler inputs")
        need(all(H(direct(N,n))==h==H(direct(eff["commit"],n))==H(direct(c,n)) for n,h in x["files"].items()),"all direct original/current "+label+" compiler source bytes")
    engine="packages/tria-web/src/engine.ts";sourcep={}
    for n,h in old["sdkPackageSource"].items():
        path="packages/tria-web/"+n;b=read(ROOT/path)
        need(b==direct(eff["commit"],path)==direct(c,path),"direct current package source "+path)
        need(H(b)==h if path!=engine else M(b)==p["delta"][engine]["after"],"literal current package source delta "+path)
        sourcep[n]=H(b)
    need(len(sourcep)==30,"exact 30 authored canonical package file source rows")
    exact_status(adopted,q)
    return p,dict(source=eff["commit"],tree=eff["tree"],helper=c,helperTree=t),web,studio,sourcep
def walk(root):
    need(root.is_dir()and root.resolve()==root and not root.is_symlink(),"exact expanded original directory")
    f={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink() and p.resolve()==p,"no symlink expanded evidence")
        if p.is_file():f[safe(p.relative_to(root).as_posix())]=read(p)
        else:need(p.is_dir(),"regular expanded directory or file")
    need(len(f)==len({n.casefold()for n in f}),"unique case-safe original members")
    return f
def verify_original(q,f,web):
    need({n:M(b)for n,b in f.items()}==q["originalMembers"],"exact all 51 original V1 expanded actual files")
    need(all(M(f[n])==v for n,v in q["originalGenerated"].items()),"exact original generated10")
    b=load(f[WASM_PREFIX+"BUILD_BINDING.json"])
    from artifact_inputs import WEB_CONTRACT
    need(M(f[WASM_PREFIX+"BUILD_BINDING.json"])==q["originalBinding"] and b["mode"]=="fresh_build" and b["inputs"]==web and b["options"]["contract"]==WEB_CONTRACT and len(b["outputs"])==11,"original admitted fresh source binding")
    need(b["tools"]["rustc"].splitlines()[0].startswith("rustc 1.101.0 ")and b["tools"]["cargo"].startswith("cargo 1.101.0 ")and b["tools"]["wasm-bindgen"]=="wasm-bindgen 0.2.105","original actual compiler versions")
    for n,h in b["outputs"].items():
        v=f[n]if n in f else read(ROOT/n)
        need(M(v)==q["originalCompilerOutputs"][n]and H(v)==h and (n in f or v==direct(N,n)),"all original bound outputs and tracked notices "+n)
    stamp="".join(f"{v}  {n}\n"for n,v in sorted({**web["files"],**b["outputs"]}.items())).encode()
    need(f[WASM_PREFIX+"SOURCES.sha256"]==stamp,"exact original all438+11 stamp")
    for n,v in q["originalExitPairs"].items():
        process,tee=v["process"],v["tee"]
        need((process,tee)==((1,0)if n in ("sdk","npm-consumer")else(0,0)),"original process classification "+n)
        need(f[ORIGINAL_PREFIX+n+".exit"]==(str(process)+"\n").encode()and f[ORIGINAL_PREFIX+n+"-tee.exit"]==(str(tee)+"\n").encode(),"literal original historical process and tee statuses "+n)
    need(load(f[ORIGINAL_PREFIX+"sdk-emission.json"])==q["originalEmission"] and M(f[ORIGINAL_PREFIX+"sdk-emission.json"])==q["originalEmissionMember"],"literal original failed-run emission")
    need(M(f[ORIGINAL_PREFIX+"npm/tria-rs-web-1.0.0.tgz"])==q["originalPartialCanonicalArchive"] and "npm/web-package-report.json" not in {n.removeprefix(ORIGINAL_PREFIX)for n in f},"original partial canonical exists, no complete report")
    return b
def adoption_record(q,ids,web,studio):
    return dict(allExact=True,**ids,originalRun=q["run"],originalJob=q["job"],originalArtifact=q["artifact"],originalArchive=q["archive"],originalLog=q["log"],originalMap=OLD_MAP,originalMembers=q["originalMembers"],originalFullMemberMapSha256=H(C(q["originalMembers"])),originalGenerated=q["originalGenerated"],originalCompilerOutputs=q["originalCompilerOutputs"],originalExitPairs=q["originalExitPairs"],originalExpandedMembersVerified=51,originalRawMembersCopied=41,originalWholeFailureRetained=True,originalOuterZipNotReadOnHost=True,originalObserved=q["originalObserved"],originalPartialCanonicalArchive=q["originalPartialCanonicalArchive"],originalPartialCanonicalMapSha256=q["originalPartialCanonicalMapSha256"],originalBinding=q["originalBinding"],compilerInputCount=438,compilerInputSha256=web["sha256"],studioInputCount=328,studioInputSha256=studio["sha256"],priorActualR99WebBuildCarried=True,priorActualR99GpuStrictCarried=True,priorActualR99StandaloneStrictCarried=True,priorActualDependencyAndNoticeCarried=True,newWebBuildExecuted=False,newGpuStrictRun=False,newStandaloneStrictRun=False)
def check_adopted(q):
    _,ids,web,studio,p=source(q,True)
    f={n:read(ROOT/n)for n in q["originalGenerated"]}
    old=walk(E/"original-v1-shared")
    f.update({ORIGINAL_PREFIX+n:b for n,b in old.items()})
    need(len(old)==41,"all actual original historical non-WASM files retained once")
    verify_original(q,f,web)
    a=adoption_record(q,ids,web,studio)
    need(read(E/"adoption.json")==J(a),"exact current original adoption record")
    return ids,web,studio,p,a
def adopt(original,q):
    _,ids,web,studio,_=source(q,False)
    need(original.is_absolute() and original.resolve()==original and not original.is_relative_to(ROOT),"distinct original expanded download, non-repo")
    f=walk(original);verify_original(q,f,web)
    need(not E.exists() and not E.is_symlink(),"new one current Web evidence root")
    for n in q["originalGenerated"]:
        need(read(ROOT/n)==direct(N,n) and read(ROOT/n)!=f[n],"unmodified inherited baseline, original observed generated delta "+n)
    E.mkdir(parents=True)
    old=E/"original-v1-shared"
    for n,b in f.items():
        if n.startswith(ORIGINAL_PREFIX):
            out=old/safe(n.removeprefix(ORIGINAL_PREFIX));out.parent.mkdir(parents=True,exist_ok=True);put(out,b)
    need(len(walk(old))==41,"literal historical original 41 raw files copied")
    for n in sorted(q["originalGenerated"]):(ROOT/n).write_bytes(f[n])
    put(E/"adoption.json",J(adoption_record(q,ids,web,studio)))
    check_adopted(q)
    print("R99_WEB_V2_ORIGINAL_ADOPTION_PASS 51 41 10 438 11 328")
def process(q,n):
    need(read(E/(n+".exit"))==read(E/(n+"-tee.exit"))==b"0\n","actual current "+n+" process and tee success")
    v=read(E/(n+".log"));argv=rd(E/(n+".argv.json"))
    expected={
        "verify-only":["python3","-B","scripts/web_sources.py"],
        "tsc":["node","packages/tria-web/node_modules/typescript/bin/tsc","-p","packages/tria-web"],
        "sdk":["node","--test","--test-reporter=spec",*sorted(str(p.relative_to(ROOT))for p in (ROOT/"packages/tria-web/test").glob("*.test.mjs")),"scripts/test_browser_evidence.cjs","scripts/test_studio_gpu_diagnostics.cjs"],
        "npm-consumer":["python3","-B","scripts/r99-sdk-web-v2/consumer-overlay.py","--out",str(E/"npm"),"--evidence",str(E/"npm-overlay")],
    }[n]
    need(argv==expected,"actual exact current command "+n)
    if n=="verify-only":need(v==read(E/"original-v1-shared/verify.log"),"actual current verify-only printed same exact binding summary")
    return {n+ext:M(read(E/(n+ext)))for ext in (".exit","-tee.exit",".log",".argv.json")}
def emission(q):
    _,_,_,p,_=check_adopted(q)
    process(q,"verify-only");process(q,"tsc")
    pkg=ROOT/"packages/tria-web"
    src={x.relative_to(pkg).as_posix():H(read(x))for x in sorted((pkg/"src").rglob("*.ts"))}
    need(len(src)==10 and all(src[n]==p[n]for n in src),"all 10 current authored TS source")
    expected={"dist/"+n.removeprefix("src/").removesuffix(".ts")+s for n in src for s in (".js",".js.map",".d.ts")}
    paths={x.relative_to(pkg).as_posix()for x in (pkg/"dist").rglob("*")if x.is_file()}
    need(paths==expected and len(paths)==30,"all 30 actual current TS outputs")
    result={n:H(read(pkg/n))for n in sorted(paths)}
    for n in src:
        stem=n.removeprefix("src/").removesuffix(".ts");m=rd(pkg/("dist/"+stem+".js.map"))
        need(m["file"]==Path(stem).name+".js"and m["sources"]==["../"+n]and (m["mappings"]==""if stem=="types"else bool(m["mappings"])),"current exact emitted source map")
    return dict(scope="Actual pinned TypeScript source emission before isolated canonical npm pack",compiler="Version 6.0.2",sourceHashes=src,outputHashes=result)
def packed(q):
    a=read(E/"npm/tria-rs-web-1.0.0.tgz");r=rd(E/"npm/web-package-report.json")
    need(r["archive"]=="tria-rs-web-1.0.0.tgz"and r["archiveBytes"]==len(a)and r["archiveSha256"]==H(a)and r["name"]=="@tria-rs/web"and r["version"]=="1.0.0"and r["toolchain"]==dict(node="v24.22.3",npm="11.19.1",typescript="Version 6.0.2"),"current actual canonical package identity")
    f={}
    with tarfile.open(fileobj=io.BytesIO(a),mode="r:gz")as z:
        for v in z:
            need(v.isfile()and v.name.startswith("package/"),"safe canonical regular file")
            n=safe(v.name.removeprefix("package/"));need(n.casefold() not in {k.casefold()for k in f},"unique regular canonical member")
            b=z.extractfile(v).read();need(len(b)==v.size and b==read(ROOT/"packages/tria-web"/n),"current actual package/browser source file "+n)
            f[n]=M(b)
    report={x["path"]:dict(bytes=x["bytes"],sha256=x["sha256"])for x in r["files"]}
    need(len(f)==len(report)==len(r["files"])==70 and f==report and set(f)==set(q["originalPartialCanonicalMembers"])and sum(v["bytes"]for v in f.values())==r["unpackedBytes"],"all 70 exact current canonical archive/report rows")
    d={n for n,v in f.items()if v!=q["originalPartialCanonicalMembers"][n]}
    req={"src/engine.ts","dist/engine.js","dist/engine.js.map"};allowed=req|{"dist/engine.d.ts"}
    need(req<=d<=allowed,"only exact changed TS authored/own emitted module vs original partial canonical")
    ee=rd(E/"sdk-emission.json");need(ee==emission(q)and all(f[n]["sha256"]==v for n,v in {**ee["sourceHashes"],**ee["outputHashes"]}.items()),"actual current source emission exact same canonical isolated compilation")
    witness={k:v for k,v in r.items()if k.endswith("Witness")};types={k:v["types"]for k,v in witness.items()if "types"in v}
    need(len(witness)==83 and len(types)==70 and "hierarchyTranslationConsistencyWitness"in witness and all(x["resolutions"]==["Bundler","NodeNext"]for x in types.values()),"actual 83 witnesses and retained 70 installed strict fixtures")
    o=rd(E/"npm-overlay/overlay-receipt.json")
    need(o["actualCompleted"]is True and o["consumerReturnCode"]==0 and o["literalInsertions"]==2 and o["inverseExact"]and o["originalTrackedUnchanged"]and o["oneCanonicalConsumerInvocation"]and o["overlay"]==M(read(E/"npm-overlay/consumer.overlay.py")),"single actual proof-only consumer exact inverse receipt")
    # Direct unchanged existing product consumer plus the explicitly frozen two proof-only insertions.
    need(read(ROOT/"scripts/npm_consumer.py")==direct(N,"scripts/npm_consumer.py"),"original product consumer literal")
    return r,f,sorted(d),M(a)
def proof(q):
    ids,web,studio,_,a=check_adopted(q)
    runs={}
    for n in ("verify-only","tsc","sdk","npm-consumer"):runs.update(process(q,n))
    sdk=read(E/"sdk.log").decode().splitlines();npm=read(E/"npm-consumer.log").decode().splitlines()
    for k,v in (("tests",983),("suites",0),("pass",983),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        need([x for x in sdk if x.startswith("ℹ "+k+" ")]==["ℹ "+k+" "+str(v)],"actual current source complete counts "+k)
    prior=load(direct(V1,"scripts/r99-fresh-host/prior-r98-main-scope.json"));counts=[x["tests"]for x in prior["installedTap"]]+[8,4,8]
    need(len(counts)==81 and sum(counts)==615 and npm.count("TAP version 13")==81,"actual current installed block inventory")
    for k in ("tests","pass","suites","fail","cancelled","skipped","todo"):
        prefix="# "+k+" "
        need([x for x in npm if x.startswith(prefix)]==[prefix+str(v)for v in(counts if k in ("tests","pass")else[0]*81)],"actual all 81 installed statuses "+k)
    r,f,d,ar=packed(q)
    return dict(allExact=True,**ids,adoption=M(read(E/"adoption.json")),currentActualProcesses=runs,compilerInputCount=438,compilerInputSha256=web["sha256"],originalActualGenerated=q["originalGenerated"],originalWholeFailureRetained=True,newWebBuildExecuted=False,newGpuStrictRun=False,newStandaloneStrictRun=False,priorActualR99WebBuildCarried=True,priorActualR99GpuStrictCarried=True,priorActualR99StandaloneStrictCarried=True,newActualVerifyOnly=True,oneNewCurrentSourceRuntime=True,oneNewCanonicalPack=True,sourceTests=983,installedTests=615,installedTapBlocks=81,installedTypeFixtures=70,witnesses=83,packageMembers=70,canonicalArchive=ar,canonicalReport=M(read(E/"npm/web-package-report.json")),canonicalMembers=f,originalPartialPackageDelta=d,canonicalPackageMapSha256=H(C(f)),sdkEmission=M(read(E/"sdk-emission.json")),overlayReceipt=M(read(E/"npm-overlay/overlay-receipt.json")),ownerSemanticJoinsRequiredSeparately=True)
def whole_manifest(q):
    f=walk(E);f.pop("artifact-manifest.json",None)
    all_rows={E.relative_to(ROOT).as_posix()+"/"+n:M(b)for n,b in f.items()}
    generated={n:M(read(ROOT/n))for n in q["originalGenerated"]}
    all_rows.update(generated)
    need(len(all_rows)==len(f)+10,"distinct generated and complete current/partial raw paths")
    return dict(scope="Actual R99 Web V2 complete or partial current and separately named original evidence",helper=git("rev-parse","HEAD").decode().strip(),tree=git("rev-parse","HEAD^{tree}").decode().strip(),files=all_rows,originalActualGeneratedAllExact=generated==q["originalGenerated"])
def main():
    a=argparse.ArgumentParser();a.add_argument("mode",choices=("adopt","emission","post","hard","seal","verify-seal"));a.add_argument("--original",type=Path);o=a.parse_args();q=origin()
    if o.mode=="adopt":need(o.original is not None,"one expanded original required");adopt(o.original,q)
    else:
        need(o.original is None,"no new original retrieval required")
        if o.mode=="emission":
            # Preserve the exact legacy producer receipt JSON ordering/indentation for owner comparisons.
            v=emission(q);put(E/"sdk-emission.json",(json.dumps(v,indent=2)+"\n").encode())
        elif o.mode=="post":put(E/"common-receipt.json",J(proof(q)));print("R99_WEB_V2_COMMON_CURRENT_PASS 983 615 81 83 70 70")
        elif o.mode=="hard":need(read(E/"common-receipt.json")==J(proof(q)),"exact current common receipt unchanged");print("R99_WEB_V2_COMMON_HARD_PASS 983 615 81 83 70 70")
        elif o.mode=="seal":put(E/"artifact-manifest.json",J(whole_manifest(q)));print("R99_WEB_V2_ARCHIVE_MANIFEST",len(whole_manifest(q)["files"]))
        elif o.mode=="verify-seal":
            m=whole_manifest(q);need(m["originalActualGeneratedAllExact"] and read(E/"artifact-manifest.json")==J(m),"exact current full raw manifest and original actual generated bytes retained")
            print("R99_WEB_V2_ARCHIVE_MANIFEST_PASS",len(m["files"]))
if __name__=="__main__":main()
