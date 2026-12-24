#!/usr/bin/env python3
"""Independent R37 corrected animation execution-only causal view raw audit.
Reads the authenticated original baseline and corrected diagnostic ZIPs and
original fresh R36 package; only known independent raw classifier re-execution.
No product imports, TypeScript compiler, GPU/browser, or isolated-map claim.
"""
import argparse,hashlib,io,json,sys,tempfile,types,zipfile,subprocess
from pathlib import Path
D=lambda b:hashlib.sha256(b).hexdigest()
G=lambda b:hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
R36_AUDIT="296fbd5248d0ae8e84df41eb3d25080d5cef695fade954a405ef784c40ee0571"
R35_AUDIT="708f6dcf6b233cf0d673a43fe46ca8ab0714872215c3ef07f6b1321fb1bb2687"
BASE_AUDIT="5f91b9cfd90c3198b680b9f2770d6680e63a225e5ddb31017ff1ae9b169e9071"
HELPER="18579cabd2ceaa8c2f70aed940f83c27e4bde3e1";HTREE="7c150399141d46137b70649b6a4fce2c92b0eb1c"
SOURCE="55722ea35e09b5c10ec070fceae349b58b337aa1";STREE="da14781747e1e2be46cd0e40638613fdebd8784a"
COMMON="0452a76e5a617618cebd054131260fe559488fc9"
PROOF=json.loads("{\"csmOld\":\"this.raw.set_csm(\\n      chosen.cascades ?? 4,\\n      chosen.resolution ?? 1024\",\"csmNew\":\"// Reject values that would be truncated or wrapped by wasm-bindgen's u32\\n    // conversion. Native validation still owns the admitted integer ranges.\\n    const count = (name: string, value: number): number => {\\n      if (!Number.isInteger(value) || value < 0 || value > 0xffffffff) {\\n        throw new TypeError(`\\\\`${name}\\\\` must be an integer between 0 and 4294967295`);\\n      }\\n      return value;\\n    };\\n    this.raw.set_csm(\\n      count(\\\"csm.cascade_count\\\", chosen.cascades ?? 4),\\n      count(\\\"csm.resolution\\\", chosen.resolution ?? 1024)\",\"animateAnchor\":\"  animate(frame: (dt: number, time: number) => void, options: AnimateOptions<this> = {}): FrameLoop {\\n\",\"animateInsert\":\"    assertEngineLive(this.raw);\\n\",\"inverseEachSiblingExact\":true,\"oldEngine\":\"4e6685a3c27908c31343e6fb436e7858ce62012e\",\"csmEngine\":\"79cffb66a4d200b2c87df4d798ef7c24c91f964a\",\"animationEngine\":\"88450e0fc2e2ba81ac5883469ebd1a78e5c118ef\"}")
OLD_LIGHT=b"        this.raw.set_csm(chosen.cascades ?? 4, chosen.resolution ?? 1024, chosen.maxDistance ?? 120, chosen.lambda ?? 0.65, chosen.depthBias ?? 0.0015, chosen.normalBias ?? 0.02);\n"
NEW_LIGHT=(
 b"        // Reject values that would be truncated or wrapped by wasm-bindgen's u32\n"
 b"        // conversion. Native validation still owns the admitted integer ranges.\n"
 b"        const count = (name, value) => {\n"
 b"            if (!Number.isInteger(value) || value < 0 || value > 0xffffffff) {\n"
 b"                throw new TypeError(`\\`${name}\\` must be an integer between 0 and 4294967295`);\n"
 b"            }\n"
 b"            return value;\n"
 b"        };\n"
 b'        this.raw.set_csm(count("csm.cascade_count", chosen.cascades ?? 4), count("csm.resolution", chosen.resolution ?? 1024), chosen.maxDistance ?? 120, chosen.lambda ?? 0.65, chosen.depthBias ?? 0.0015, chosen.normalBias ?? 0.02);\n')
OLD_ANIM=b"    animate(frame, options = {}) {\n"
NEW_ANIM=OLD_ANIM+b"        assertEngineLive(this.raw);\n"
def need(x,msg):
    if not x:raise ValueError(msg)
def pin(b):return [len(b),D(b)]
def once(raw,a,b):
    need(raw.count(a)==1,"unique inverse/forward literal")
    return raw.replace(a,b,1)
def loadmod(n,path,hs):
    b=path.read_bytes();need(D(b)==hs,"exact prior audit module "+n)
    m=types.ModuleType(n);exec(compile(b,str(path),"exec"),m.__dict__);return m
def audit(a):
    prior=loadmod("r36_prior",a.audit36,R36_AUDIT);older=loadmod("r35_prior",a.audit35,R35_AUDIT);baseline=loadmod("r37_baseline",a.baseline_audit,BASE_AUDIT)
    expected,src,report,rb=prior.package(a.fresh,older)
    raw=a.archive.read_bytes();need(len(raw)==a.bytes and D(raw)==a.sha256,"exact one corrected shared original ZIP")
    red_raw=a.baseline.read_bytes();need(len(red_raw)==128655 and D(red_raw)=="1c3106f7d8f6d649181acfd609084152dd122578b183e86ad47caf78df22f748","exact original shared red baseline")
    with zipfile.ZipFile(io.BytesIO(red_raw))as z:
        rnames=older.all_names(z,123);rmf=older.manifest(z,rnames);need(len(rmf)==122,"exact prior full raw manifest")
        red=json.loads(z.read("animation-receipt.json"))
        need(red["classificationVerified"]and red["classification"]=="confirmed_guarded_red" and red["targetPass"]is False and len(red["targetRows"])==6,"actual prior fully guarded red")
    controls_src=a.controls_source.read_bytes();need(pin(controls_src)==[11997,"056288abad7c1a680fcc79683518612a51153fc4844373bcb46a3c49c2d5f98d"]and G(controls_src)=="0b4cc19433382ba47baa682c47049a60c1f15dce","exact independently read merged controls source")
    guard=a.guard.read_bytes();need(D(guard)==baseline.GUARD_SHA and G(guard)==baseline.GUARD_BLOB,"exact unchanged authored raw guard")
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names=older.all_names(z);mf=older.manifest(z,names);J=lambda n:json.loads(z.read(n))
        need(z.read("source.txt").decode().splitlines()==[HELPER,HTREE,SOURCE,STREE,COMMON],"actual helper and combined source lineage")
        need(z.read("npm-web-package-report.json")==rb,"exact original npm report")
        p=J("original-package-verification.json")
        need(p["artifact"]==prior.PINS["BUILD_ARTIFACT_SHA256"]and p["zipMembers"]==163 and p["manifestRows"]==162 and p["npmSha256"]==prior.PINS["NPM_ARCHIVE_SHA256"]and p["npmMembers"]==65 and p["exactPackageSourceAndRawOutputs"]is True,"actual original full package verification")
        expect={k:[v["bytes"],v["sha256"]]for k,v in expected.items()}
        inst=J("installed-member-receipt.json");need(inst=={"members":65,"exactAllBytes":True,"archiveSha256":prior.PINS["NPM_ARCHIVE_SHA256"],"packageMembers":expect},"exact installed all65 before")
        post=J("post-installed-member-receipt.json");need(post=={"originalMembers":65,"originalExactBeforeAfter":True,"causalViewsPostExact":{"csm":65,"animation":65},"originalNpmSha256":prior.PINS["NPM_ARCHIVE_SHA256"]},"exact original and both causal views all65 after")
        # Independently derive both disjoint source hunks and exact reverse relation.
        old_ts=src["src/engine.ts"];csm_ts=once(old_ts,PROOF["csmOld"].encode(),PROOF["csmNew"].encode());anim_ts=once(old_ts,PROOF["animateAnchor"].encode(),(PROOF["animateAnchor"]+PROOF["animateInsert"]).encode())
        full_ts=once(csm_ts,PROOF["animateAnchor"].encode(),(PROOF["animateAnchor"]+PROOF["animateInsert"]).encode())
        need(pin(full_ts)==[68356,"84c2e6d88b5804a832a637cbadf4496e03b6750dec358523479f0acd531dd45a"]and G(full_ts)=="14e6ac4049608b564931f1fc33fc0b191598c3d4","exact combined source identity")
        need(csm_ts==z.read("actual-csm-engine.ts")and anim_ts==z.read("actual-animation-engine.ts")and G(csm_ts)==PROOF["csmEngine"]and G(anim_ts)==PROOF["animationEngine"],"actual archive exact separate causal sources")
        need(once(full_ts,(PROOF["animateAnchor"]+PROOF["animateInsert"]).encode(),PROOF["animateAnchor"].encode())==csm_ts and once(full_ts,PROOF["csmNew"].encode(),PROOF["csmOld"].encode())==anim_ts,"actual full source inverse")
        # Verify one real combined compiler emit and independent literal inverses.
        old_js=src["dist/engine.js"];combined=once(once(old_js,OLD_LIGHT,NEW_LIGHT),OLD_ANIM,NEW_ANIM)
        need(combined==z.read("actual-combined-engine.js"),"actual one compiled combined JS exactly both literal hunks")
        csm_js=once(combined,NEW_ANIM,OLD_ANIM);anim_js=once(combined,NEW_LIGHT,OLD_LIGHT)
        need(csm_js==z.read("actual-csm-engine.js")and anim_js==z.read("actual-animation-engine.js")and once(csm_js,NEW_LIGHT,OLD_LIGHT)==once(anim_js,NEW_ANIM,OLD_ANIM)==old_js,"actual both separate emitted JS inverse and original identity")
        need(len(anim_js)==64005 and D(anim_js)=="e19cd9120f7f049b8cbc5a0eb3a6dfe724c73250903a8967a5aa4e965853e679","actual animation-only derived JS exact prior independent prediction")
        changed_dist={"dist/engine.js":combined,"dist/engine.js.map":z.read("actual-combined-engine.js.map"),"dist/controls.js":z.read("actual-combined-controls.js"),"dist/controls.js.map":z.read("actual-combined-controls.js.map")}
        dist={k:v for k,v in expect.items()if k.startswith("dist/")};dactual=dict(dist)
        for n,b in changed_dist.items():dactual[n]=pin(b)
        need({k for k in dist if dist[k]!=dactual[k]}==set(changed_dist),"exact actual four combined dist changes")
        for n in ("dist/engine.js.map","dist/controls.js.map"):
            a0=json.loads(src[n]);a1=json.loads(changed_dist[n]);need(a0["file"]==a1["file"] and a0["sources"]==a1["sources"]and a0["mappings"]!=a1["mappings"]and a1["mappings"],"actual combined changed source map "+n)
        rawviews={"csm":{"src/engine.ts":csm_ts,"dist/engine.js":csm_js},"animation":{"src/engine.ts":anim_ts,"dist/engine.js":anim_js,"src/controls.ts":controls_src,"dist/controls.js":changed_dist["dist/controls.js"],"dist/controls.js.map":changed_dist["dist/controls.js.map"]}}
        views=J("causal-views.json")
        need(views["combinedDistMembers"]==dactual and set(views["combinedChangedDistMembers"])==set(changed_dist)and all(views[k]is True for k in ("engineDeclarationsUnchanged","sourceInverseExact","actualCombinedJavaScriptInverseExact","originalInstalledUnchanged")),"actual combined strict emission and declaration identity receipt")
        for label,changes in rawviews.items():
            wanted=dict(expect)
            for n,b in changes.items():wanted[n]=pin(b)
            v=views["views"][label]
            need(v["all65"]==wanted and set(v["changedMembers"])==set(changes)and {k for k in expect if expect[k]!=wanted[k]}==set(changes),"independent reconstruct exact all65 causal "+label)
            need(v["originalEngineSourceMapRetainedNonexecuted"]is True and v["isolatedCompilerEmissionClaim"]is False and v["npmRepackClaim"]is False and wanted["dist/engine.js.map"]==expect["dist/engine.js.map"],"exact original nonexecuted source map retained; no isolated map claim")
            need(all(wanted[n]==d for n,d in expect.items()if n.startswith("wasm/")or n.endswith(".d.ts")),"unchanged raw WASM/public declarations")
        # Original test adaptation remains exact six literal imports/URLs.
        orig=z.read("r37-animation-admission.test.original.mjs");adjust=z.read("r37-animation-admission.test.installed.mjs")
        need(len(orig)==12295 and D(orig)==baseline.TEST_SHA and G(orig)==baseline.TEST_BLOB and len(adjust)==12330 and D(adjust)==baseline.ADAPTED_SHA,"unchanged actual witness and exact installed adaptation")
        r=orig
        for x,y in baseline.REPLACEMENTS:r=once(r,x,y)
        need(r==adjust,"exact actual forward test adaptation")
        for x,y in reversed(baseline.REPLACEMENTS):r=once(r,y,x)
        need(r==orig,"exact inverse original test")
        for label,n in [("sdk",336),("retained-renderer-loop",5),("animation",7)]:
            need(int(z.read(label+"-exit.txt"))==0,"actual "+label+" zero exit")
            lines=z.read(label+".log").decode().splitlines()
            for k,v in [("tests",n),("pass",n),("fail",0),("cancelled",0),("skipped",0),("todo",0)]:need(lines.count(f"# {k} {v}")==1,"actual strict "+label+" aggregate "+k)
        receipt=J("animation-receipt.json")
        need(int(z.read("animation-guard-exit.txt"))==0 and receipt["classificationVerified"]is True and (receipt["classification"],receipt["targetPass"],receipt["originalExit"])==("no_gap_observed",True,0)and len(receipt["targetRows"])==6 and receipt["structuralCustomControl"]is True,"actual corrected exact guard green")
        need(receipt["testSha256"]==baseline.TEST_SHA and receipt["logSha256"]==D(z.read("animation.log")),"actual exact witness and log")
        summary=[]
        for row,before in zip(receipt["targetRows"],red["targetRows"],strict=True):
            owner=row["owner"];need((owner,row["entry"],row["hidden"])==(before["owner"],before["entry"],before["hidden"])and row["controlsPass"]is True and row["classification"]=="no_gap_observed","actual exact same target order and guards")
            a0=row["before"];a1=row["afterAdmission"];a2=row["afterRepeatedDisposal"];need(a0==before["before"]and (a1["listeners"],a1["frames"])==(a0["listeners"],a0["frames"])and a1==a2,"actual no retained dead resources, repeated dispose no-op")
            if owner=="engine":need(row["result"]=={"kind":"error","error":{"name":"Error","message":"TriaEngine has been disposed"}}and a1==a0,"actual pre-disposed engine exact error before any scheduling side effects")
            else:need(row["result"]=={"kind":"loop","running":False}and a1["added"]-a0["added"]==a1["removed"]-a0["removed"]and a1["requested"]-a0["requested"]==a1["canceled"]-a0["canceled"],"actual freed SDK renderer returns stopped, balanced transient listener/frame changes")
            need(row["targetCalls"]==0 and row["nativeAfterAdmission"]==row["nativeAfterTick"]==before["nativeAfterAdmission"] and row["healthyBefore"]==1 and row["healthyAfter"]==2 and row["initialPixels"]==64,"actual no stale native entry/callback, independent replacement/healthy owner")
            summary.append({"owner":owner,"entry":row["entry"],"hiddenControlled":row["hidden"],"result":row["result"],"beforeActive":[a0["listeners"],a0["frames"]],"afterActive":[a1["listeners"],a1["frames"]],"transientAdded":a1["added"]-a0["added"],"transientRequested":a1["requested"]-a0["requested"]})
        need(receipt["customControl"]==red["customControl"],"exact structural custom next-frame polling baseline control unchanged")
        with tempfile.TemporaryDirectory(prefix="r37-corrected-animation-audit-")as temp:
            p=Path(temp);(p/"guard.py").write_bytes(guard);(p/"orig.mjs").write_bytes(orig);(p/"log.txt").write_bytes(z.read("animation.log"));(p/"exit.txt").write_bytes(z.read("animation-exit.txt"));out=p/"receipt.json"
            r=subprocess.run([sys.executable,"-B",str(p/"guard.py"),str(p/"log.txt"),str(p/"exit.txt"),str(out),str(p/"orig.mjs")],capture_output=True,text=True)
            need(r.returncode==0 and out.read_bytes()==z.read("animation-receipt.json"),"independent exact actual raw classifier replay")
        joint=J("joint-classification.json");need(joint["combinedSdk"]==336 and joint["retainedRendererLoop"]==5 and joint["animation"]=={"classification":"no_gap_observed","actualTests":7,"ownedAdmissionCases":6,"structuralCustomControl":True},"actual exact strict corrected joint receipt")
        return {"verified":True,"scope":"Actual combined strict TS compiler and separately derived exact animation-only execution view with original R36 WASM and original nonexecuted engine map. Actual owner/controlled DOM/RAF and intercepted GPU native factory tests. No isolated map, new npm, native GPU, browser hidden visibility, final release or independent compiler run claim.",
                "run":51683246090,"job":159763534656,"artifactId":a.artifact_id,"archiveBytes":len(raw),"archiveSha256":D(raw),"zipFiles":len(names),"manifestRows":len(mf),"manifestSha256":D(z.read("SHA256SUMS")),
                "actualSourceInverseExact":True,"actualCombinedJavaScriptInverseExact":True,"originalPackageAndBothViewsAll65":True,"actualCombinedDistChanged":{n:pin(b)for n,b in changed_dist.items()},
                "animationEngineJs":pin(anim_js),"animationIsolatedEngineMapOriginalNonexecuted":True,"combinedSdkTests":336,"retainedRendererLoopTests":5,"animationTests":7,
                "classification":"no_gap_observed","targetPass":True,"actualTargetSummaries":summary,"targetRows":receipt["targetRows"],"structuralCustomControlUnchanged":True,
                "rawLogSha256":D(z.read("animation.log")),"rawReceiptSha256":D(z.read("animation-receipt.json")),"causalViewsReceiptSha256":D(z.read("causal-views.json")),"jointClassification":joint}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive",type=Path);p.add_argument("sha256");p.add_argument("bytes",type=int);p.add_argument("artifact_id",type=int)
    for n in ("baseline","fresh","audit35","audit36","baseline_audit","controls_source","guard"):p.add_argument(n,type=Path)
    try:print(json.dumps(audit(p.parse_args()),indent=2))
    except Exception as exc:print(json.dumps({"verified":False,"error":str(exc)or type(exc).__name__},indent=2));sys.exit(1)
