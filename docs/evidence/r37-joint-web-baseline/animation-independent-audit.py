#!/usr/bin/env python3
"""Independent R37 actual installed animation admission baseline raw audit.
Reuses exact previous independently audited fresh package verifier; only reads
the one shared original diagnostic ZIP and replays authored raw classifier.
No product imports, browser, GPU, compiler or stale native calls here.
"""
import argparse,hashlib,io,json,sys,tempfile,types,zipfile,subprocess
from pathlib import Path
D=lambda b:hashlib.sha256(b).hexdigest()
G=lambda b:hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
R36_AUDIT="296fbd5248d0ae8e84df41eb3d25080d5cef695fade954a405ef784c40ee0571"
R35_AUDIT="708f6dcf6b233cf0d673a43fe46ca8ab0714872215c3ef07f6b1321fb1bb2687"
HELPER="02c14e02a2a83387bc603fda462336be6822149b"
HELPER_TREE="b9e11e4c836c3945cae22338bba99643d3d31277"
SOURCE="0452a76e5a617618cebd054131260fe559488fc9"
TREE="2dce55f41dd7decbf8aa7cd63d679f1ef79fc663"
BOUND="adba2a2cb25644afb3b2635ae07ba8c3d5adbd02"
TEST_SHA="0b9d063f8b347efeb4698ceaea8c5b09acdb5e734587f5bc48fa2cecefbbe0de"
TEST_BLOB="2ce883f28d64a42855fea57bdaeee2bbcd4b4ed5"
GUARD_SHA="d916635b5418b4be938cd86bae9129daf81f43237d19cb594f3966f47ef26eb4"
GUARD_BLOB="3871c9658260acabc6becceed679d222e2bab366"
ADAPTED_SHA="f2812c17efe1afab8dec0bd077ba55b69113baff9e7247ec61cae8bd21c0492f"
REPLACEMENTS=[
 (b'"../src/index.ts"',b'"@tria-rs/web"'),
 (b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
 (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),
 (b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
 (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
 (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
]
CASES=[("engine","cpu",False),("engine","cpu",True),("engine","asset-module",False),("engine","asset-module",True),
       ("renderer","asset-module",False),("renderer","asset-module",True)]
def need(x,msg):
    if not x:raise ValueError(msg)
def module(name,path,pin):
    b=path.read_bytes();need(D(b)==pin,"exact authored prior audit source "+name)
    m=types.ModuleType(name);exec(compile(b,str(path),"exec"),m.__dict__);return m

def audit(a):
    old=module("prior_r35",a.audit35,R35_AUDIT);prior=module("prior_r36",a.audit36,R36_AUDIT)
    members,src,package,rb=prior.package(a.fresh,old)
    need(len(members)==65 and D(rb)==prior.NPM_REPORT_SHA,"exact independently audited original installed R36 package")
    exports=json.loads(src["package.json"])["exports"]
    need(exports["."]["import"]=="./dist/index.js" and exports["./gpu"]["import"]=="./dist/gpu.js"and exports["./wasm"]["import"]=="./wasm/tria_wasm.js"and exports["./wasm/*"]=="./wasm/*","actual exported entry/raw module paths")
    for n in ("wasm/tria_wasm.js","wasm/tria_wasm_gpu.js","wasm/tria_wasm_bg.wasm","wasm/tria_wasm_gpu_bg.wasm"):need(n in members and D(src[n])==members[n]["sha256"],"actual source raw import member "+n)
    raw=a.archive.read_bytes();need(len(raw)==128655 and D(raw)=="1c3106f7d8f6d649181acfd609084152dd122578b183e86ad47caf78df22f748","exact one actual original joint ZIP")
    guard=a.guard.read_bytes();need(D(guard)==GUARD_SHA and G(guard)==GUARD_BLOB,"exact authored raw parser")
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names=old.all_names(z);mf=old.manifest(z,names);J=lambda n:json.loads(z.read(n))
        need(z.read("source.txt").decode().splitlines()==[HELPER,HELPER_TREE,SOURCE,TREE,BOUND],"actual exact helper/test-only lineage")
        need(z.read("npm-web-package-report.json")==rb,"exact actual original producer report")
        proof=J("original-package-verification.json")
        need(proof=={"artifact":prior.PINS["BUILD_ARTIFACT_SHA256"],"zipMembers":163,"manifestRows":162,"manifestSha256":prior.PINS["BUILD_ARCHIVE_MANIFEST_SHA256"],"npmSha256":prior.PINS["NPM_ARCHIVE_SHA256"],"npmMembers":65,"exactPackageSourceAndRawOutputs":True,"sourceCommit":prior.PINS["BUILD_SOURCE_COMMIT"]},"actual full original package verification")
        installed=J("installed-member-receipt.json");post=J("post-installed-member-receipt.json")
        need(installed=={"members":65,"exactAllBytes":True,"archiveSha256":prior.PINS["NPM_ARCHIVE_SHA256"],"packageMembers":{n:[d["bytes"],d["sha256"]]for n,d in members.items()}}and post=={"members":65,"exactAllBytes":True,"archiveSha256":prior.PINS["NPM_ARCHIVE_SHA256"]},"exact all65 original installed pre/post member proof")
        need(TEST_SHA+"  packages/tria-web/test/r37-animation-admission.test.mjs" in z.read("source-fixtures.sha256").decode().splitlines()and GUARD_SHA+"  scripts/verify-r37-animation-admission-receipt.py" in z.read("source-fixtures.sha256").decode().splitlines(),"exact actual source validation pins")
        need("100644 blob "+TEST_BLOB+"\tpackages/tria-web/test/r37-animation-admission.test.mjs"in z.read("source-fixtures.git-tree.txt").decode().splitlines()and "100644 blob "+GUARD_BLOB+"\tscripts/verify-r37-animation-admission-receipt.py"in z.read("source-fixtures.git-tree.txt").decode().splitlines(),"actual test/guard Git blobs")
        orig=z.read("r37-animation-admission.test.original.mjs");adjusted=z.read("r37-animation-admission.test.installed.mjs")
        need(len(orig)==12295 and D(orig)==TEST_SHA and G(orig)==TEST_BLOB and len(adjusted)==12330 and D(adjusted)==ADAPTED_SHA,"actual original and adapted exact source")
        b=orig
        for x,y in REPLACEMENTS:
            need(b.count(x)==1 and y not in b,"unique forward literal");b=b.replace(x,y)
        need(b==adjusted,"independent exact actual installed adaptation")
        for x,y in reversed(REPLACEMENTS):
            need(b.count(y)==1 and x not in b,"unique inverse literal");b=b.replace(y,x)
        need(b==orig,"independent byte exact original restore")
        changed=[i+1 for i,(x,y)in enumerate(zip(orig.splitlines(),adjusted.splitlines(),strict=True))if x!=y]
        need(changed==[7,8,9,10,13,14],"exact six non-behavior import/WASM URL lines only")
        adapt=J("installed-adaptation.json");rows=[x for x in adapt["tests"]if x["path"]=="packages/tria-web/test/r37-animation-admission.test.mjs"]
        need(rows==[{"path":"packages/tria-web/test/r37-animation-admission.test.mjs","changedLines":changed,"sourceBytes":12295,"sourceSha256":TEST_SHA,"adaptedBytes":12330,"adaptedSha256":ADAPTED_SHA,"changedLiteralImportsAndWasmUrlsOnly":True,"inverseExact":True}],"actual adapted provenance receipt")
        receipt=J("animation-receipt.json");log=z.read("animation.log")
        need(int(z.read("animation-exit.txt"))==1 and int(z.read("animation-guard-exit.txt"))==0,"actual red original exit and successful independent guard")
        need((receipt["classificationVerified"],receipt["classification"],receipt["targetPass"],receipt["originalExit"])==(True,"confirmed_guarded_red",False,1)and receipt["testSha256"]==TEST_SHA and receipt["logSha256"]==D(log),"actual exact guarded red")
        need(receipt["actualModuleAdmissionCases"]==6 and receipt["actualControlledSchedulerCases"]==6 and receipt["structuralCustomControl"]is True,"actual guarded case inventory")
        summaries=[]
        for row,want in zip(receipt["targetRows"],CASES,strict=True):
            owner,entry,hidden=want;need((row["owner"],row["entry"],row["hidden"])==want and row["controlsPass"]is True and row["classification"]=="confirmed_guarded_red","exact actual ordered case")
            a0=row["before"];a1=row["afterAdmission"];a2=row["afterRepeatedDisposal"];a3=row["afterVisibleTick"];a4=row["final"]
            need(row["result"]=={"kind":"loop","running":True} and a1==a2 and (a0["listeners"],a0["frames"],a1["listeners"],a1["frames"])==(1,0 if hidden else 1,2,0 if hidden else 2),"actual dead admission retained after repeated disposal")
            need(row["initialPixels"]==64 and row["healthyBefore"]==1 and row["healthyAfter"]==2 and row["targetCalls"]==0 and row["runningAfterTick"]is False and (a3["listeners"],a3["frames"],a4["listeners"],a4["frames"])==(1,1,0,0),"actual real WASM positive buffer/independent progress/dead callback prevention")
            native={"contextCalls":0,"staleUpdateCalls":0}if owner=="engine"else{"oldDraws":1,"oldFrees":1,"replacementDraws":1,"replacementFrees":0,"oldState":"freed","replacementState":"ready"}
            need(row["nativeAfterAdmission"]==row["nativeAfterTick"]==native,"no stale raw native pointer or replacement mutation")
            summaries.append({"owner":owner,"entry":entry,"hiddenControlled":hidden,"liveResourcesBefore":[a0["listeners"],a0["frames"]],"liveResourcesAfterDeadAdmission":[a1["listeners"],a1["frames"]],"repeatedDisposalUnchanged":True,"deadCallbackCalls":0,"native":native})
        custom=receipt["customControl"];need((custom["verified"],custom["reads"],custom["calls"],custom["draws"],custom["healthyCalls"])==(True,1,0,0,2)and (custom["final"]["listeners"],custom["final"]["frames"])==(0,0),"actual structural custom next-frame healthy control")
        with tempfile.TemporaryDirectory(prefix="r37-animation-raw-audit-")as td:
            p=Path(td);(p/"guard.py").write_bytes(guard);(p/"orig.mjs").write_bytes(orig);(p/"log.txt").write_bytes(log);(p/"exit.txt").write_bytes(z.read("animation-exit.txt"));out=p/"receipt.json"
            r=subprocess.run([sys.executable,"-B",str(p/"guard.py"),str(p/"log.txt"),str(p/"exit.txt"),str(out),str(p/"orig.mjs")],capture_output=True,text=True)
            need(r.returncode==0 and out.read_bytes()==z.read("animation-receipt.json"),"independent complete raw TAP guard re-execution exact bytes")
        joint=J("joint-classification.json");need(joint["animation"]=={"classification":"confirmed_guarded_red","targetPass":False,"originalExit":1,"ownedAdmissionCases":6,"structuralCustomControl":True},"actual exact joint guarded red")
        return {"verified":True,"scope":"Actual installed CPU and GPU-asset WASM engine owners plus deterministic controlled JS DOM/RAF and intercepted native GPU factory. No native GPU, actual browser hidden-tab behavior, memory bytes, or production fix claim.",
                "run":51681406889,"job":159757482921,"artifactId":17806794126,"archiveBytes":len(raw),"archiveSha256":D(raw),"zipFiles":len(names),"manifestRows":len(mf),"manifestSha256":D(z.read("SHA256SUMS")),
                "originalR36PackageVerified":True,"actualInstalledMembersPrePost":65,"originalTestSha256":TEST_SHA,"adaptedTestSha256":ADAPTED_SHA,"inverseExact":True,"rawGuardSha256":GUARD_SHA,
                "classification":receipt["classification"],"targetPass":False,"actualOriginalExit":1,"actualGuardExit":0,"actualModuleAdmissionCases":6,"structuralCustomControl":custom,"targetSummaries":summaries,"actualTargetRows":receipt["targetRows"],
                "rawLogSha256":D(log),"rawGuardReceiptSha256":D(z.read("animation-receipt.json")),"actualAdaptationReceiptSha256":D(z.read("installed-adaptation.json")),"jointClassification":joint,"toolchain":z.read("test-toolchain.log").decode()}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("archive","fresh","audit35","audit36","guard"):p.add_argument(n,type=Path)
    try:print(json.dumps(audit(p.parse_args()),indent=2))
    except Exception as ex:print(json.dumps({"verified":False,"error":str(ex)or type(ex).__name__},indent=2));sys.exit(1)
