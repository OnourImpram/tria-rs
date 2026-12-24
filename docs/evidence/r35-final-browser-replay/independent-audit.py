#!/usr/bin/env python3
"""Independent final R35 actual browser raw archive audit.
Replays exact previously authored audit functions and independent raw validators.
No renderer, SDK, browser, network, compilation, npm install, or product code.
"""
import argparse,hashlib,io,json,os,re,stat,sys,tarfile,tempfile,zipfile,importlib.util,subprocess
from pathlib import Path,PurePosixPath
D=lambda b:hashlib.sha256(b).hexdigest()
def need(x,m):
    if not x:raise ValueError(m)
PINS={
  "BUILD_ARCHIVE_MANIFEST_SHA256": "70a0dbea1f308a16b1eb316aa834f6826d321d8f70d0ccb8f86944e9ede52a11",
  "CPU_WASM_BYTES": "1532820",
  "GPU_WASM_BYTES": "4687080",
  "BUILD_SOURCE_COMMIT": "a33a6c9db66edbfacb0b170a12b2d2a06b3ab32a",
  "BUILD_ARTIFACT_SHA256": "a0e8db3228bf7ef3ea221a9efa83b741f6a99234112d98d12534adfc336853db",
  "NPM_ARCHIVE_SHA256": "3ea3fd123000b83b670d0c7d937e215ef593d95be9a2deb8e1a13b8d0543747a",
  "BINDING_SHA256": "051b18981cf12f16c5e234c033fd164acf66c3c7b19ce274137f579be6886af9",
  "BINDING_INPUT_SHA256": "7e0fa5a5094841c0eef5a87693b0516e927624ebdd26e1509030347c682c1790",
  "BINDING_INPUT_COUNT": "208",
  "CPU_WASM_SHA256": "a11117a3444b7c80dfe7bc07ef964a55b3309e5e84b5978937c6ca4c9f0d9e1d",
  "GPU_WASM_SHA256": "3c813794df6b21619676f2bd0d0e5df7ef38fc7dadb4af0bfdf6f2ed96cb7648",
  "BUILD_ARTIFACT_BYTES": "4872600",
  "ARCHIVE_FILE_COUNT": "153",
  "ARCHIVE_MANIFEST_COUNT": "152",
  "ARCHIVE_PATHS_SHA256": "a4c78bf320d48341eb2913b6b3026e0d003ab47dd0421fab892f01a6cc1a2bd2",
  "NPM_ARCHIVE_BYTES": "2417726",
  "NPM_FILE_COUNT": "65",
  "NPM_PATHS_SHA256": "5419a75fa8b79c8128ddb4a2b24861e96e252daaa9553458c73ef41497a2cfe0",
  "BINDING_OUTPUT_COUNT": "11",
  "INHERITED_BINDING_INPUT_SHA256": "893de6b9cb8209093bdd2190688164c87e22f2cebd47f4ad93d652e4e2c13d7a",
  "BUILD_HELPER_PATHS_SHA256": "1e7268bcbcb15235b593163cc09977d91a3959eb56c8ee948e0a1a308ce0ad2c",
  "ORBIT_CONTROLS_BLOB": "17f42897f8044c6ce11e2307c65d4d5ae2d75eae",
  "ORBIT_EXPECTED_FILES_JSON_SHA256": "82a549ef7256585095248a9d54054bcd4762eff0a0e42446452b721017f25e9c",
  "OFFSCREEN_FINAL_ENGINE_BLOB": "3e3dce26cdabf2c98616b99c2d5f209b436b22d1",
  "OFFSCREEN_FINAL_FILES_SHA256": "4bdf6783c2526bb8722e1887ac3a28e7573c299dcfceea465c9c1e27431b173d",
  "SCOPED_R35_CORRECTED_ARTIFACT_ID": "17801586026",
  "BUILD_SOURCE_TREE": "551e286c78712466cd5bc885eec445d7d05cc2ed",
  "BUILD_RUN_HEAD": "c877f030cf6fc40096b254fb9a373d5063aab4df",
  "BUILD_HELPER_TREE": "bd606051609eeb27db2a3f407da866bed7dbe1c8",
  "BUILD_RUN_ID": "51667174298",
  "BUILD_JOB_ID": "159710371133",
  "BUILD_ARTIFACT_ID": "17801893627",
  "BUILD_ARTIFACT_NAME": "tria-r35-clippy-first-fresh-web",
  "BUILD_RUN_ATTEMPT": "1",
  "BOUND_COMMIT": "8ddb7fa709a0bbf0122143e6a5ab8f1b3995a54b",
  "BOUND_TREE": "63c88f31b2bdd3512353b1bf6251c839c90cd92e",
  "BOUND_PARENT_COMMIT": "6cf114a138b090034ffc1bda6b7038da438e25dd",
  "BOUND_PARENT_TREE": "534e4ddacc5aacb2afaba99f5d04214b4efc601c",
  "BUILD_TO_PARENT_DIFF_COUNT": "149",
  "BUILD_TO_PARENT_DIFF_SHA256": "0ce1d81a2ce654a1fbbf5f4ea59ab24d2380e5809e5d5b1d017eaebd5f6744e8",
  "ORBIT_REFERENCE_JSON_SHA256": "36c91b85b02ed26207891466ec4afb927261bc21ed82cd1b9c9ff75dde410da8",
  "OFFSCREEN_FINAL_REFERENCE_SHA256": "c7fb21cc9aaffd885d9396c0647de82943520fdd26f0bf2b05ea9b671e3e178b"
}
RUN="51670429091"
HEAD="078e47ad772b1e6c64d95fc988e2dc953bf585ea"
ARTIFACT=17802701613
JOB=159721200824
RAW_BYTES=498286
RAW_SHA="26b520326a978d23f2e16bd3faac74e0585029780213608a8c580e5e68097d00"
PRIOR_AUDIT_SHA="d320a96c659aa089795c7d1a40dd49aa52ebf106b497d4de8cefc084b34ccff6"
GL2_FINAL_GUARD_SHA="47efcf2d235092d692016de781c66be07af31f3c5d214c1b85e765b28241e9ac"
GL2_ORIGINAL_GUARD_SHA="cd22ce58bb501d2ba6c83963ac9a6e4cdc52b7029cdb5803a4d22297064c2138"
OFFSCREEN_WORKER_GUARD_SHA="99e7f94b727eeb8757fdb6b46b396db4cd998908a52887fd411d7094879e9e3f"
OFFSCREEN_ADAPTER_SHA="570cdf5104eb2c2a158d83dffeb4ca3a120c97adc22a3d968b15222e800d08c7"
OFFSCREEN_WRAPPER_SHA="a0861f11ea6ef6e0a8dc0e41cf8727f6e755b20463ccb785e0d0d4783423c02b"
OFFSCREEN_ORIGINAL_SHA="651f212b0738a560ae4f17eda7a8ff04fd324ed6adb413d84697c4034e8ce6d6"
OFFSCREEN_RUNNER_SHA="eba6310271ba4c35d500db23c7feb6c8e977e39e36144535f3754d685e9e1225"
OFFSCREEN_FIXTURE_SHA="e5feec5929d6e164d61cbe8229013939da4242620950e78f01bb74480531daf5"
def exact_module(name,pin,source):
    need(D(source)==pin,"exact independent guard source "+name)
    import types
    m=types.ModuleType(name);exec(compile(source,"<"+name+">","exec"),m.__dict__);return m
def all_names(z,count=None):
    names=set();fold=set()
    for x in z.infolist():
        n=x.filename.rstrip("/") if x.is_dir() else x.filename;p=PurePosixPath(n)
        need(bool(p.parts) and str(p)==n and not p.is_absolute() and ".." not in p.parts and "\\" not in n and n.casefold() not in fold,"safe unique normalized zip path")
        need(stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFDIR if x.is_dir() else stat.S_IFREG),"regular zip member")
        fold.add(n.casefold())
        if not x.is_dir():names.add(n)
    need(z.testzip() is None and sum(x.file_size for x in z.infolist() if not x.is_dir())<128*1024*1024,"all Zip CRC and bounded")
    if count is not None:need(len(names)==count,"exact file count")
    return names
def manifest(z,names):
    rows={}
    for line in z.read("SHA256SUMS").decode().splitlines():
        h,n=line.split("  ",1);n=n.removeprefix("./")
        need(n not in rows and n in names and D(z.read(n))==h,"whole ZIP member manifest "+n)
        rows[n]=h
    need(set(rows)==names-{"SHA256SUMS"},"exact ZIP manifest cover")
    return rows
def package_members(fresh):
    b=fresh.read_bytes();need(len(b)==int(PINS["BUILD_ARTIFACT_BYTES"]) and D(b)==PINS["BUILD_ARTIFACT_SHA256"],"exact fresh original archive")
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        names=all_names(z,153);need(len(manifest(z,names))==152,"whole fresh manifest")
        npm=json.loads(z.read("npm/web-package-report.json"))
        tb=z.read("npm/"+npm["archive"]);need(len(tb)==int(PINS["NPM_ARCHIVE_BYTES"]) and D(tb)==PINS["NPM_ARCHIVE_SHA256"],"actual npm tar")
        expected={n["path"]:{"bytes":n["bytes"],"sha256":n["sha256"]} for n in npm["files"]};actual={}
        raw={}
        with tarfile.open(fileobj=io.BytesIO(tb),mode="r:gz") as t:
            for x in t:
                need(x.isfile() and x.name.startswith("package/") and ".." not in PurePosixPath(x.name).parts,"safe npm member")
                n=x.name.removeprefix("package/");need(n not in actual,"unique npm member")
                v=t.extractfile(x).read();raw[n]=v;actual[n]={"bytes":len(v),"sha256":D(v)}
        need(expected==actual and len(actual)==65,"independently full actual fresh npm inventory")
        binding=json.loads(raw["wasm/BUILD_BINDING.json"])
        need(D(raw["wasm/BUILD_BINDING.json"])==PINS["BINDING_SHA256"] and binding["inputs"]["sha256"]==PINS["BINDING_INPUT_SHA256"],"actual binding")
        need(len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11 and all(D(raw[n.removeprefix("packages/tria-web/")])==h for n,h in binding["outputs"].items()),"all actual bound generated outputs")
        return actual,raw
def original_raw_guard(z,names):
    p="gl2-late/"
    actual=z.read("gl2-late-final-guard.py")
    need(D(actual)==GL2_FINAL_GUARD_SHA,"exact final late GL2 validator")
    final=b"Actual final freshly bound installed R35 GL2; exact raw restoration state; no physical hardware or synthetic event claim"
    original=b"Actual corrected isolated TypeScript GL2 view with original R34 WASM; exact raw restoration state; no physical hardware or synthetic event claim"
    need(actual.count(final)==1 and D(actual.replace(final,original))==GL2_ORIGINAL_GUARD_SHA,"scope-only inverse actual original validator")
    with tempfile.TemporaryDirectory(prefix="r35-final-gl2-raw-independent-") as td:
        w=Path(td)
        for n in names:
            if n.startswith(p) or n in ("gl2-late-exit.txt","gl2-late.log"):
                dest=w/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(n))
        guard=w/"validator.py";guard.write_bytes(actual);out=w/"receipt.json"
        r=subprocess.run([sys.executable,str(guard),str(w/"gl2-late"),str(w/"gl2-late-exit.txt"),str(w/"gl2-late.log"),str(out)],capture_output=True,text=True)
        need(r.returncode==0 and out.read_bytes()==z.read("gl2-late-receipt.json"),"exact independent actual late GL2 receipt replay")
    j=json.loads(z.read("gl2-late-receipt.json"))
    need(j["classificationVerified"] and j["targetPass"] and j["classification"]=="no_gap_observed" and j["originalExit"]==0,"actual restored lost/invalid target green")
    need(j["actualCases"]==3 and j["healthyControls"]==2 and (j["actualPngFiles"],j["actualRgbaFiles"],j["actualSceneFiles"])==(12,24,12),"all actual new GL2 frame counts")
    need([x["status"] for x in j["cases"]]==["LATE_INVALID_REJECTED_ATOMICALLY","VALID_LATE_RESTORED","UNCHANGED_RESTORED"] and all(x["barrierObserved"] is True for x in j["cases"]),"real restoring barriers and healthy cases")
    for c in j["cases"]:
        need(all(D(z.read(p+c["case"]+"/"+n))==h for n,h in c["allRawSha256"].items()),"all late actual raw listed hashes")
    return j
def offscreen_guard(z,names,actual,raw):
    j=json.loads(z.read("offscreen-worker-receipt.json"));a=json.loads(z.read("offscreen-adapter/receipt.json"))
    need(j["classificationVerified"] and j["targetPass"] and j["originalExit"]==0 and j["classification"]=="actual_final_offscreen_worker_verified" and j["installedPackageOnly"] is True and j["recompiledInThisJob"] is False,"actual final dedicated worker green")
    need(j["workflowRun"]==RUN and j["workflowHead"]==HEAD and j["boundCommit"]==PINS["BOUND_COMMIT"] and j["boundTree"]==PINS["BOUND_TREE"],"actual final worker source lineage")
    need(j["artifactSha256"]==PINS["BUILD_ARTIFACT_SHA256"] and j["npmArchiveSha256"]==PINS["NPM_ARCHIVE_SHA256"] and j["bindingSha256"]==PINS["BINDING_SHA256"],"actual final worker fresh artifact")
    need(D(z.read("offscreen-provenance.py"))==OFFSCREEN_ADAPTER_SHA and D(z.read("offscreen-worker-runtime-receipt.py"))==OFFSCREEN_WRAPPER_SHA,"exact authored temporary adapter and receipt wrapper")
    adapter=exact_module("offscreen_adapter",OFFSCREEN_ADAPTER_SHA,z.read("offscreen-provenance.py"))
    validator=exact_module("worker_guard",OFFSCREEN_WORKER_GUARD_SHA,z.read("offscreen-worker-original-guard.py"))
    old=z.read("offscreen-adapter/r35-cpu-offscreen-package.original.cjs")
    need(D(old)==OFFSCREEN_ORIGINAL_SHA,"original unchanged helper bytes")
    for n,h in (("verify-worker-cpu-offscreen.cjs",OFFSCREEN_RUNNER_SHA),("worker-cpu-offscreen-fixture.mjs",OFFSCREEN_FIXTURE_SHA)):
        need(D(z.read("offscreen-adapter/"+n))==h,"unchanged actual worker fixture bytes")
    ref=json.loads(z.read("offscreen-adapter/reference.json"));files=json.loads(z.read("offscreen-adapter/member-pins.json"))
    need(D(z.read("offscreen-adapter/reference.json"))==PINS["OFFSCREEN_FINAL_REFERENCE_SHA256"] and D(z.read("offscreen-adapter/member-pins.json"))==PINS["OFFSCREEN_FINAL_FILES_SHA256"],"exact independently pinned worker provenance")
    need(all(actual[n]==v for n,v in files.items()) and len(files)==15,"actual complete relevant 15 npm file pins")
    ref={k:ref[k] for k in adapter.REF_KEYS}
    adapted,inverse=adapter.splice(old.decode(),ref,files)
    need(inverse.encode()==old and adapted.encode()==z.read("offscreen-adapter/r35-cpu-offscreen-package.cjs"),"independently inverse and exact adapted helper")
    need(a["originalHelperSha256"]==a["inverseHelperSha256"]==OFFSCREEN_ORIGINAL_SHA and a["adaptedHelperSha256"]==D(adapted.encode()),"actual pre-runtime adapter receipt")
    identity={"reference":ref,"engineBlob":ref["engineBlob"],"engineJs":ref["engineJs"],"engineDts":ref["engineDts"],"publicSignature":adapter.CORRECTED_SIGNATURE,"files":files}
    need(identity==a["identity"]==j["identity"] and j["adapterReceiptSha256"]==D(z.read("offscreen-adapter/receipt.json")),"same exact worker raw identity")
    need(adapter.CORRECTED_SIGNATURE in raw["dist/engine.d.ts"].decode(),"actual final public Offscreen declaration")
    with tempfile.TemporaryDirectory(prefix="r35-final-offscreen-raw-independent-") as td:
        p=Path(td)
        for n in names:
            if n.startswith("offscreen-worker/"):
                out=p/n.removeprefix("offscreen-worker/");out.write_bytes(z.read(n))
        w=validator.worker_lane(p,int(z.read("offscreen-worker-exit.txt")),identity)
    need(w==j["worker"],"exact independent worker raw stage replay")
    need(w["workers"]==2 and w["pixelPhases"]==8 and w["rawRgbaFiles"]==16 and len(w["fileSha256"])==19,"actual complete dedicated worker raw inventory")
    return j
def comparison(z,names,oldfile,selected):
    with zipfile.ZipFile(oldfile) as old:
        prev={n for n in old.namelist() if selected(n) and n.endswith((".png",".rgba"))}
        out={n:(n in names and z.read(n)==old.read(n)) for n in sorted(prev)}
        return {"priorFiles":len(out),"byteIdentical":sum(out.values()),"changedOrMissing":[n for n,ok in out.items() if not ok]}
def audit(args):
    prior=exact_module("r34_prior_raw_audit",PRIOR_AUDIT_SHA,args.prior_audit.read_bytes())
    prior.PINS.update(PINS);prior.RUN=RUN;prior.HEAD=HEAD
    prior.INPUT_KEYS.update({'gl2LateVerifierBlob':'GL2_LATE_VERIFIER_BLOB','gl2LateDocBlob':'GL2_LATE_DOC_BLOB','offscreenHelperBlob':'OFFSCREEN_HELPER_BLOB','offscreenVerifierBlob':'OFFSCREEN_VERIFIER_BLOB','offscreenFixtureBlob':'OFFSCREEN_FIXTURE_BLOB','offscreenEngineBlob':'OFFSCREEN_FINAL_ENGINE_BLOB','offscreenReferenceSha256':'OFFSCREEN_FINAL_REFERENCE_SHA256','offscreenMemberPinsSha256':'OFFSCREEN_FINAL_FILES_SHA256'})
    prior.PINS.update({"GL2_LATE_VERIFIER_BLOB":"2dee068da24083736a2955975fc24aee8b6e1c03","GL2_LATE_DOC_BLOB":"64cb38453f5dda2294451883b18d67ebfc02442f","OFFSCREEN_HELPER_BLOB":"b82596c3e06c47955b5325b92380fa4dfa22c770","OFFSCREEN_VERIFIER_BLOB":"95cd92574cfa545e4c3b5392c73608cbf71e3817","OFFSCREEN_FIXTURE_BLOB":"9130878e997acb93b0a8537f19a794521e4b2e82"})
    raw=args.archive.read_bytes();need(len(raw)==RAW_BYTES and D(raw)==RAW_SHA,"actual final whole archive pin")
    actual,pkgraw=package_members(args.fresh)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=all_names(z,418);mf=manifest(z,names);need(len(mf)==417,"all final raw receipt/manifest files")
        result={"artifactId":ARTIFACT,"job":JOB,"run":RUN,"artifactBytes":len(raw),"artifactSha256":D(raw),"zipFiles":len(names),"manifestRows":len(mf),"manifestSha256":D(z.read("SHA256SUMS")),"input":prior.check_input(z,args.fresh)}
        joined=json.loads(z.read("replay-receipt.json"));prior.check_id(joined);need(joined["pass"] is True and joined["verifiedInstalledMembersAfterAllLanes"]==65 and joined["inputReceiptSha256"]==D(z.read("input-receipt.json")) and all(x=="success" for x in joined["outcomes"].values()),"actual joined all outcomes and installed bytes")
        need(joined["expectedVisibleStages"]==71 and joined["expectedRawRgbaFiles"]==191 and len(joined["receipts"])==8,"actual strict final counts")
        need(z.read("workflow.txt").decode().splitlines()[:4]==["workflow_head="+HEAD,"workflow_run="+RUN,"workflow_attempt=1","workflow_ref=refs/heads/hezarfen/r35-final-browser-replay"],"exact actual workflow ref")
        result["joinedReceipt"]=joined;result["joinedReceiptSha256"]=D(z.read("replay-receipt.json"))
        result["lanes"]={}
        for kind,fn in (("visual",prior.audit_visual),("recovery",prior.audit_recovery),("first-resize",prior.audit_first_resize)):
            prior.manifest(z,names,kind+"/");receipt=json.loads(z.read(kind+"/receipt.json"));prior.check_id(receipt)
            need(joined["receipts"][kind]["sha256"]==D(z.read(kind+"/receipt.json")) and receipt["pass"] is True,"exact actual lane receipt")
            if kind=="first-resize":
                need(receipt["status"]=="OBSERVED_NO_HARM" and receipt["barrierObserved"] is True,"mandatory actual first loss barrier")
                result["lanes"][kind+"/webgl2"]=fn(z,names,receipt)
            else:
                for backend in ("webgpu","webgl2"):result["lanes"][kind+"/"+backend]=fn(z,names,backend,receipt["backends"][backend])
        need(all(q["pass"] is True and not q["errors"] for q in result["lanes"].values()),"strict actual original five visual/recovery/lost lanes")
        result["worker"]=prior.audit_worker(z,names,joined);result["canvas"]=prior.audit_canvas(z,names,joined);result["orbit"]=prior.audit_orbit_join(z,names,joined,args.fresh)
        need(all(result[x]["pass"] is True for x in ("worker","canvas","orbit")),"strict actual three remaining previous receipt groups")
        result["gl2Late"]=original_raw_guard(z,names);result["offscreen"]=offscreen_guard(z,names,actual,pkgraw)
        for key,path in (("gl2-late","gl2-late-receipt.json"),("offscreen-worker","offscreen-worker-receipt.json")):
            need(joined["receipts"][key]["sha256"]==D(z.read(path)) and joined["receipts"][key]["pass"] is True,"actual joined new strict group")
        pngs=[prior.orphan(z,n,names) for n in sorted(names) if n.endswith(".png")]
        need(len(pngs)==71 and all(q.get("archivedGpuRgbaEqual") is True for q in pngs),"independent Pillow all actual PNGs fully decoded match GPU RGBA")
        need(len([n for n in names if n.endswith(".rgba")])==191,"exact all actual raw RGBA files")
        result["allActualPngs"]=pngs;result["pngDecodeExactCount"]=71;result["rawRgbaFiles"]=191
        result["priorR34AllCommonImages"]=comparison(z,names,args.prior_final,lambda n:True)
        # Scoped correction used original R34 WASM with causal overlays. Compare only
        # common actual new evidence paths, never claim identical underlying device.
        result["priorR35ScopedLateAndWorkerImages"]=comparison(z,names,args.prior_scoped,lambda n:n.startswith(("gl2-late/","offscreen-worker/")))
        result["pass"]=True;result["qualification"]="Actual final R35 freshly bound installed software-browser only; Offscreen workers CPU rendering, not physical GPU, broad parity, performance, or BFCache."
        return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive",type=Path);p.add_argument("fresh",type=Path);p.add_argument("prior_audit",type=Path);p.add_argument("prior_final",type=Path);p.add_argument("prior_scoped",type=Path)
    try:r=audit(p.parse_args());print(json.dumps(r,indent=2))
    except Exception as ex:print(json.dumps({"pass":False,"error":str(ex) or type(ex).__name__},indent=2));sys.exit(1)
