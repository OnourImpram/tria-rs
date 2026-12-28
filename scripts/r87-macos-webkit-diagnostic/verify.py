#!/usr/bin/env python3
"""R87 diagnostic-only root/source, immutable artifact and per-mode evidence join.
No product build, network access, browser execution, or source modification.
"""
import hashlib,json,os,pathlib,re,stat,subprocess,sys,zipfile,base64,gzip
from pathlib import Path, PurePosixPath

MAIN="e5ab42d05b891e39f356ba754d6b190f7b034cad"
TREE="692c4c20b5714f2a889e74ec76c55338cfce6603"
BRANCH="refs/heads/dot/r87-macos-webkit-diagnostic"
REPOSITORY="OnourImpram/tria-rs"
ART=18074053425
OLD_RUN=52353874944
ZIP={"bytes":9064155,"sha256":"cc9bcd60ee385f2c6a302961011f1125248814184a75853058181e340ff1eea8"}
HTML={"bytes":3502292,"sha256":"a290fa9a103fd5bf109c6f43c6b0e7cc667004465d334556cc622d08f2feec4d"}
BUILD={"bytes":32329,"sha256":"7b447c2bd56ffda18fb5a395e6529392e5de7c6e1dd580267d229c7cb3f2232b"}
WASM={"bytes":6494025,"sha256":"d6d12ca6af4516bfc3c161b1f35c9d41db67d7553b87473d2147ca6e062a8587"}
GZIP={"bytes":2266874,"sha256":"998158aa8761b2864263db9d753e6ab3b7d9ba6d31053e2c812a430c22173ab6"}
COMPILED="bf458f01f3e0477713dc3ae0647c0d9ef363be2014a79e70659d5c08c447bc9b"
INPUTS="b96f5bc1972b86c1915fc69ea8edc28dace20e6e1dd095fd8e27d6e7f2774cb2"
SCRIPT={"bytes":31259,"sha256":"2e4ab165f260eb582a7f02318cb32be40d7cae3daa546ecd2192c2e5e044fd36"}
DIR="scripts/r87-macos-webkit-diagnostic"
EXPECTED={"M\t.github/workflows/ci.yml","A\t"+DIR+"/diagnose.cjs","A\t"+DIR+"/verify.py"}
MODES={"auto-baseline","gl2-baseline","auto-trace","direct-baseline","direct-trace"}
def need(ok,msg):
    if not ok:raise AssertionError(msg)
def row(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict_json(b):
    def pairs(items):
        d={}
        for k,v in items:
            need(k not in d,"duplicate JSON key "+k)
            d[k]=v
        return d
    return json.loads(b,object_pairs_hook=pairs)
def git(*args):
    return subprocess.check_output(["git",*args],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def output(path,value):
    with Path(path).open("x",encoding="utf-8") as f:
        json.dump(value,f,sort_keys=True,indent=2);f.write("\n")
def safe_zip(z,member_count=None):
    names=z.namelist()
    need((member_count is None or len(names)==member_count) and len(names)==len(set(names))==len({n.casefold() for n in names}) and z.testzip() is None,"complete ZIP CRC inventory")
    for i in z.infolist():
        p=PurePosixPath(i.filename)
        need(i.filename and p.as_posix()==i.filename and not p.is_absolute() and all(x not in ("",".","..") for x in p.parts) and "\\" not in i.filename and not i.is_dir() and not stat.S_ISLNK(i.external_attr>>16) and not i.flag_bits&1,"safe regular member "+i.filename)
    return names
def source(receipt):
    need(os.environ.get("GITHUB_REF")==BRANCH and os.environ.get("GITHUB_EVENT_NAME")=="push" and os.environ.get("GITHUB_REPOSITORY")==REPOSITORY,"exact isolated public push context")
    ev=strict_json(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    need(ev["repository"]["full_name"]==REPOSITORY and ev["repository"]["private"] is False and ev["ref"]==BRANCH and ev["after"]==os.environ.get("GITHUB_SHA"),"public exact push event, no private runner usage")
    head=git("rev-parse","HEAD").decode().strip()
    need(head==os.environ["GITHUB_SHA"] and re.fullmatch(r"[0-9a-f]{40}",head),"actual checkout source")
    hdr=git("cat-file","-p",head).split(b"\n\n",1)[0].splitlines()
    need([s for s in hdr if s.startswith(b"parent ")]==[b"parent "+MAIN.encode()],"single accepted main parent")
    need(git("rev-parse",MAIN+"^{tree}").decode().strip()==TREE,"exact accepted source tree")
    old=git("diff-tree","--no-commit-id","--name-status","-r",MAIN,head).decode().splitlines()
    need(set(old)==EXPECTED and len(old)==3,"only helper workflow + two diagnostic files, no product mutation")
    need(not git("status","--porcelain","--untracked-files=all"),"clean helper checkout")
    files={}
    for n in sorted(x.split("\t",1)[1] for x in EXPECTED):
        b=Path(n).read_bytes();need(b==git("show",head+":"+n),"helper disk/git literal "+n)
        files[n]=row(b)
    need(files[DIR+"/diagnose.cjs"]==SCRIPT,"sealed peer-reviewed diagnostic exact")
    output(receipt,{"schema":"tria-r87-macos-webkit-diagnostic-source-v1","helper":head,"helperTree":hdr[0].decode().removeprefix("tree "),"main":MAIN,"mainTree":TREE,"branch":BRANCH,"onlyDelta":sorted(EXPECTED),"helperFiles":files,"actualPush":True,"publicRepository":True})
    print("Exact diagnostic-only source guard PASS")
def metadata(mp):
    mb=Path(mp).read_bytes();m=strict_json(mb)
    need(m["id"]==ART and m["name"]=="tria-macos-ios-graphics" and m["expired"] is False and m["size_in_bytes"]==ZIP["bytes"] and m["digest"]=="sha256:"+ZIP["sha256"],"official artifact ID/name/expiry/size/digest")
    run=m["workflow_run"]
    need(run["id"]==OLD_RUN and run["head_branch"]=="main" and run["head_sha"]==MAIN and run["repository_id"]==run["head_repository_id"],"actual failed main workflow run identity")
    print("Exact failed artifact metadata PASS")
    return mb
def original(zp,mp,receipt):
    b=Path(zp).read_bytes();need(row(b)==ZIP,"exact first failed artifact ZIP")
    mb=metadata(mp)
    with zipfile.ZipFile(zp) as z:
        names=safe_zip(z,21);members={n:row(z.read(n))for n in names}
        h=z.read("Tria-Studio.html");need(row(h)==HTML,"exact original failed HTML")
        br=z.read("Tria-Studio.html.build.json");need(row(br)==BUILD,"exact original actual Studio build report");r=strict_json(br)
        need((r["schema"],r["kind"],r["mode"])==("tria-build-input-binding-v1","studio","fresh_build") and r["outputs"]=={"dist/Tria-Studio.html":HTML["sha256"]} and r["compiled_wasm_sha256"]==COMPILED and r["embedded_wasm_sha256"]==WASM["sha256"],"original compiler report not a new compilation")
        tools=r["tools"]
        need(tools["rustc"].startswith("rustc 1.101.0 (4fe83d837 2026-12-22)\n") and "host: aarch64-apple-darwin" in tools["rustc"] and tools["cargo"]=="cargo 1.101.0 (6b5fa4792 2026-12-16)" and tools["wasm-bindgen"]=="wasm-bindgen 0.2.105" and tools["python"]=="3.12.10" and tools["zlib"]=="1.2.12","exact original builder tools")
        start=h.index(b"<script>let wasm_bindgen;")
        glue=h[start:h.index(b"</script>",start)+9]
        need(start==194910 and row(glue)=={"bytes":189773,"sha256":"17ac5dc863aa6aadda0456912d2e766ee3e28d389738f88ce1f3f8ac758f60d4"},"actual literal glue")
        initstart=h.index(b"  const wasmGz = Uint8Array.from(atob('")
        init=h[initstart:initstart+3022767]
        need(row(init)=={"bytes":3022767,"sha256":"07ae9e83a2e0c4daaa362426d761325db390245c85236fde22608141e0ce0c37"},"actual exact original binding initialization")
        encoded=re.fullmatch(rb"  const wasmGz = Uint8Array.from\(atob\('([A-Za-z0-9+/=]+)'\), c => c.charCodeAt\(0\)\);\n  const wasmBuf = await new Response\(\n    new Blob\(\[wasmGz\]\).stream\(\).pipeThrough\(new DecompressionStream\('gzip'\)\)\n  \).arrayBuffer\(\);\n  await wasm_bindgen\(\{ module_or_path: new Uint8Array\(wasmBuf\) \}\);\n",init)
        need(encoded is not None,"literal embedded initializer syntax")
        gz=base64.b64decode(encoded[1],validate=True)
        need(row(gz)==GZIP and row(gzip.decompress(gz))==WASM,"original embedded WASM exact")
    names=git("ls-tree","-r","--name-only","-z",MAIN).decode().rstrip("\0").split("\0")
    sys.path.insert(0,str(Path("scripts").resolve()))
    from artifact_inputs import input_snapshot,STUDIO_CONTRACT
    snapshot=input_snapshot(Path.cwd(),names,"studio")
    need(r["options"]["contract"]==STUDIO_CONTRACT and snapshot==r["inputs"] and len(snapshot["files"])==272 and snapshot["sha256"]==INPUTS,"complete exact 272 original build input closure")
    for n,hash_ in snapshot["files"].items():
        disk=Path(n).read_bytes();need(row(disk)["sha256"]==hash_ and disk==git("show",MAIN+":"+n),"direct accepted Git/disk source "+n)
    output(receipt,{"schema":"tria-r87-first-failed-artifact-source-v1","original":ZIP,"artifact":ART,"workflowRun":OLD_RUN,"metadata":row(mb),"members":members,"buildReport":BUILD,"html":HTML,"compiledWasmReported":COMPILED,"embeddedWasmActual":WASM,"originalTools":tools,"originalInputs":snapshot,"acceptedMain":MAIN,"acceptedTree":TREE,"all272DirectGitAndDisk":True,"newBuild":False,"originalFailureRetained":True})
    print("Actual immutable first failed artifact PASS: all21 CRC, all272 direct source + exact HTML/glue/gzip/WASM")
def classify_mode(root,mode,outcome,zp,receipt):
    p=Path(root);need(mode in MODES,"exact diagnostic mode")
    prefix=p/"evidence";archive=prefix/(mode+".zip");folder=prefix/mode
    r={"schema":"tria-r87-webkit-mode-evidence-join-v1","mode":mode,"diagnosticStepOutcome":outcome,"status":"NOT_RUN_OR_INCONCLUSIVE"}
    try:
        need((p/"diagnostic.exit").is_file() and (p/"diagnostic-tee.exit").is_file() and (p/"diagnostic.log").is_file(),"actual separate mode status/log unavailable")
        code=int((p/"diagnostic.exit").read_text().strip());tee=int((p/"diagnostic-tee.exit").read_text().strip())
        r.update(nodeExit=code,teeExit=tee,log=row((p/"diagnostic.log").read_bytes()))
        need(tee==0 and outcome==("success" if code==0 else "failure"),"actual process and step outcome mismatch")
        if not archive.exists():
            need(code!=0,"zero-exit without archive")
            r["status"]="NONCLEAN_NO_DIAGNOSTIC_ARCHIVE"
            output(receipt,r);return 2
        with zipfile.ZipFile(archive) as z:
            names=safe_zip(z)
            need({"source.json","diagnostic.json","SHA256SUMS"}<=set(names),"minimum diagnostic source, report and manifest")
            mapping={}
            for line in z.read("SHA256SUMS").decode().splitlines():
                m=re.fullmatch(r"([a-f0-9]{64})  \./([a-zA-Z0-9_.-]+)",line)
                need(m is not None and m[2] not in mapping,"unique SHA row");mapping[m[2]]=m[1]
            need(set(mapping)==set(names)-{"SHA256SUMS"} and all(row(z.read(n))["sha256"]==h for n,h in mapping.items()),"whole diagnostic archive manifest")
            need(set(names)=={x.name for x in folder.iterdir()} and all((folder/n).is_file() and not (folder/n).is_symlink() and (folder/n).read_bytes()==z.read(n)for n in names),"literal unmodified local diagnostics archive")
            sr=strict_json(z.read("source.json"));report=strict_json(z.read("diagnostic.json"))
            need(sr["mode"]==report["mode"]==mode and sr["diagnosticScript"]==report["diagnosticScript"]==SCRIPT and sr["observed"]["original"]==ZIP and sr["observed"]["html"]==HTML and sr["observed"]["wasm"]==WASM,"exact original source/current script and mode")
            need(row(Path(zp).read_bytes())==ZIP,"same reusable original for independent direct shell join")
            with zipfile.ZipFile(zp) as prior:
                old=prior.read("Tria-Studio.html");need(row(old)==HTML,"original HTML literal")
                gstart=old.index(b"<script>let wasm_bindgen;");glue=old[gstart:old.index(b"</script>",gstart)+9]
                istart=old.index(b"  const wasmGz = Uint8Array.from(atob('");init=old[istart:istart+3022767]
                need(sr["observed"]["glue"]==row(glue) and sr["observed"]["init"]==row(init) and sr["observed"]["gzip"]==GZIP,"original literal block pins from direct raw")
            if mode.startswith("direct-"):
                need("direct.html" in names and row(z.read("direct.html"))==sr["served"] and sr["literalOriginalGlueAndInit"] and not sr["exactFullHtml"],"actual direct shell bytes")
                shell=z.read("direct.html");need(shell.count(glue)==shell.count(init)==1 and shell.index(glue)<shell.index(init),"independently prove literal exact original glue and boot init once and in order")
            else:need(sr["exactFullHtml"] and sr["served"]==HTML and "direct.html" not in names,"ordinary exact HTML")
            trace=mode.endswith("-trace")
            need(report["trace"]==trace,"actual mode observation kind")
            host=report["host"]
            need(host["platform"]=="darwin" and host["arch"]=="arm64" and host["node"]=="v24.24.0" and host["playwright"]=="1.62.1" and str(host["webkitManifest"]["revision"])=="2336" and host["webkitManifest"]["browserVersion"]=="26.5","exact diagnostic tools, actual macOS arm64")
            image="MATCH" if host.get("ImageVersion")=="20261215.0569" and host.get("ImageOS") in ("macos26","macos-26","macos-26-arm64") else "UNVERIFIED_OR_DIFFERENT"
            need(report["hostImageMatch"]==image,"literal runner image observation classification")
            o=report["observation"] or {}
            if mode.startswith("direct-"):
                expected=bool(o.get("status")=="completed" and o.get("tier")=="webgpu" and o.get("completed") is True and o.get("instances",0)>0 and o.get("draws",0)>0)
            else:
                canvas=o.get("canvas") or {}
                label=o.get("backend") or ""
                allowed=label.startswith("WebGL2") if mode=="gl2-baseline" else label.startswith(("WebGPU","WebGL2"))
                expected=bool(allowed and o.get("name")=="glTF PBR Gallery" and o.get("instances")=="16" and o.get("draw")=="16" and str(o.get("tri","")).replace(",","")=="36552" and canvas.get("id")=="gpu" and canvas.get("visible") is True and canvas.get("hidden") is False and canvas.get("renderedScene")=="0" and str(canvas.get("renderSerial","")).isdigit() and int(canvas["renderSerial"])>0)
            need(report["observedCompleted"]==expected,"actual initial frame readiness reclassification")
            clean_observation=bool(expected and not report["failure"] and not report["errors"] and not report["errorRecordsDropped"] and not report["networkBlocked"] and not report["networkBlockRecordsDropped"] and not report.get("servedRequestRecordsDropped") and not report.get("servedRequestUrlTruncated") and not report.get("snapshotError") and not report.get("screenshotError") and not report.get("contextCloseError") and not report.get("browserCloseError"))
            need(report["cleanObservation"]==clean_observation,"actual clean observation predicate recomputed")
            if trace:
                t=report.get("traceSnapshot") or {};required={"GPU.requestAdapter","GPUAdapter.requestDevice","GPUDevice.pushErrorScope","GPUDevice.popErrorScope","GPUDevice.createRenderPipeline","GPUDevice.createComputePipeline","GPUDevice.createSampler","GPUDevice.createTexture","GPUDevice.destroy","GPUQueue.writeTexture","HTMLCanvasElement.getContext","GPUCanvasContext.configure","GPUCanvasContext.unconfigure"}
                complete=bool(t and all(t["hooks"].get(k)=="installed" for k in required) and t["dropped"]==t["truncatedStrings"]==0 and not t["problems"] and not report.get("traceSnapshotError"))
                need(report["traceComplete"]==complete,"actual trace completeness independent")
                r["actualObservedPhaseCounts"]=t.get("counts")
                r["actualObservedHookStatuses"]=t.get("hooks")
            else:need(report["traceComplete"] is None and report["traceSnapshot"] is None,"uninstrumented mode no trace")
            clean=clean_observation and (not trace or report["traceComplete"]) and image=="MATCH" and host.get("webkitRuntimeVersionLabel")=="MATCH"
            need(code==(0 if clean else 2),"true diagnostic status vs own raw report")
            r.update(archive=row(archive.read_bytes()),members={n:row(z.read(n))for n in names},status=report["disposition"],observedRoute=report["observedRoute"],observedCompleted=report["observedCompleted"],cleanObservation=report["cleanObservation"],hostImageMatch=report["hostImageMatch"],traceComplete=report["traceComplete"],beforeCleanupErrorCount=report["beforeCleanupErrorCount"],teardownErrorCount=report["teardownErrorCount"])
        output(receipt,r);print("Actual diagnostic evidence archive integrity verified, node exit",code)
        return 0
    except Exception as e:
        r.update(status="EVIDENCE_JOIN_FAILED",error=type(e).__name__+": "+str(e))
        output(receipt,r)
        raise
def hard(root,mode,diag,validate,upload,setup,receipt):
    p=Path(root);r={"mode":mode,"diagnostic":diag,"evidenceJoin":validate,"upload":upload,"setup":setup,"status":"NOT_ADMITTED"}
    # Final receipt is printed into provider log after upload; raw mode receipt
    # and all diagnostics were uploaded already. No failure is converted to pass.
    if not (validate=="success" and upload=="success" and setup=="success"):
        r["status"]="HARD_JOIN_FAILED";output(receipt,r);print(json.dumps(r,sort_keys=True));return 1
    d=strict_json((p/"mode-join.json").read_bytes())
    code=d["nodeExit"]
    need(d["mode"]==mode and d["teeExit"]==0 and d["diagnosticStepOutcome"]==diag and diag==("success" if code==0 else "failure") and code in (0,2),"actual diagnostic exit intact")
    r.update(status=d["status"],actualExit=code)
    output(receipt,r);print(json.dumps(r,sort_keys=True));return code
def main(argv):
    if len(argv)==3 and argv[1]=="source":source(argv[2]);return 0
    if len(argv)==3 and argv[1]=="metadata":metadata(argv[2]);return 0
    if len(argv)==5 and argv[1]=="original":original(*argv[2:]);return 0
    if len(argv)==7 and argv[1]=="mode":return classify_mode(*argv[2:])
    if len(argv)==9 and argv[1]=="hard":return hard(*argv[2:])
    raise SystemExit("invalid strict evidence helper CLI")
if __name__=="__main__":raise SystemExit(main(sys.argv))
