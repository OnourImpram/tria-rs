#!/usr/bin/env python3
"""R36 scoped corrected GL2 actual raw audit; no package/renderer/browser execution.
Requires the earlier independently executed exact baseline auditor, immutable
original R35 fresh ZIP, and original guarded-red R36 baseline ZIP.
"""
import argparse,hashlib,io,json,stat,sys,tempfile,zipfile,subprocess
from pathlib import Path
from PIL import Image
D=lambda b:hashlib.sha256(b).hexdigest()
BASE_AUDIT_SHA="e53d303e24267658b8b1b5e560428bba2fb0297d804e64157cf552dbb2eb5676"
BASE_RED_SHA="85717b45f544ce1596f7cab44cafd685734262568d8c901b4f0577e09871331e"
HELPER="cd417d272e8fc0f26f9dadca9c331f07f6b53899"
HELPER_TREE="1e20a28d19d6bfb885bea70b19a7d9f47a7c5815"
SOURCE="9b11bea39b2264d47f4dad8816fd25cdb64fb87d"
TREE="4c92a8d9ecc34e578ccfb5ef445a52c28b5ad4a9"
COMMON="b147f80f88aa0726df056dbc18d115a2f7241a69"
RUNNER_SHA="2431da9f81e05edc92c51b64715fa4b3135dee85f8e36f4ecf4e690762220675"
GUARD_SHA="6f8f28bebafb5f8618be2a4fe2f739b0c45f10b167ea85771e0d011efa376786"
ADAPTER_SHA="a7898f83985f368ab22c594085d29a6aab8ddd0fce25c284a2715ff49f56c837"
PINS={
 "gpu":{"blob":"5d13aaccd8306b60e07ba05398bff786a3af91fb","sha256":"bd3085b089a026536029d79a33e62f653fe462edbf94d9ecf275c6070dd0f2be","bytes":17214,"path":"src/gpu.ts"},
 "engine":{"blob":"4e6685a3c27908c31343e6fb436e7858ce62012e","sha256":"c04498877b3c3a1a9ce61c0c40dc4b4ab89d6ba270e757fc9597ea22f1bd08c5","bytes":67859,"path":"src/engine.ts"},
}
CALLBACKS=["A:lost:a-loss","A:restored:a-manual","B:lost:b-loss","B:restored:b-return"]
def need(ok,msg):
    if not ok:raise ValueError(msg)
def item(b):return {"bytes":len(b),"sha256":D(b)}
def region(raw,prefix,suffix):
    need(raw.count(prefix)==1,"unique reference opening")
    start=raw.index(prefix)+len(prefix);end=raw.index(suffix,start)
    return start,end,raw[start:end]

def audit(a):
    baseline_src=a.baseline_auditor.read_bytes();need(D(baseline_src)==BASE_AUDIT_SHA,"exact prior independent baseline audit source")
    lib={"__name__":"r36_baseline_library"};exec(compile(baseline_src,str(a.baseline_auditor),"exec"),lib)
    original,original_report_bytes=lib["source_package"](a.fresh)
    old_ref=lib["REFERENCE"];inventory=lib["inventory"];pixel=lib["pixel"]
    raw=a.archive.read_bytes();need(len(raw)==a.bytes and D(raw)==a.sha256,"exact single shared corrected ZIP")
    baseline=a.baseline_red.read_bytes();need(len(baseline)==93580 and D(baseline)==BASE_RED_SHA,"exact original guarded red ZIP")
    with zipfile.ZipFile(io.BytesIO(baseline))as red:
        red_names,red_mf=inventory(red,95)
        need(len(red_mf)==94,"complete red baseline manifest")
        red_receipt=json.loads(red.read("fixed-options-receipt.json"))
        need(red_receipt["classification"]=="confirmed_guarded_red" and red_receipt["targetPass"] is False and red_receipt["originalExit"]==1,"actual prior guarded red")
        baseline_raw={n:red.read(n)for n in red_names if n.startswith("fixed-options/")and n!="fixed-options/report.json"}
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names,mf=inventory(z);J=lambda n:json.loads(z.read(n))
        need(z.read("source.txt").decode().splitlines()==[HELPER,HELPER_TREE,SOURCE,TREE,COMMON,old_ref["commit"]],"actual exact helper/source/parent lineage")
        need(z.read("npm-web-package-report.json")==original_report_bytes,"actual original npm report")
        verified=J("original-package-verification.json");inst=J("installed-member-receipt.json")
        need(verified["artifact"]==old_ref["archiveSha256"] and verified["zipMembers"]==153 and verified["manifestRows"]==152 and verified["npmSha256"]==old_ref["npmSha256"] and verified["npmMembers"]==65 and verified["exactPackageSourceAndRawOutputs"] is True,"actual exact fresh archive bytes")
        need(inst["exactAllBytes"] is True and inst["members"]==65 and inst["archiveSha256"]==old_ref["npmSha256"] and inst["packageMembers"]=={n:[d["bytes"],d["sha256"]]for n,d in original.items()},"before exact original all65")
        need(J("post-installed-member-receipt.json")=={"members":65,"exactAllBytes":True,"archiveSha256":old_ref["npmSha256"]},"after exact original all65")
        post=J("post-causal-views-receipt.json")
        need(post=={"exactOriginal65":True,"exactBothCausal65":True,"derivedReportsUnchanged":True,"adaptedProvenanceCopiesUnchangedIfPresent":True},"post exact disjoint causal views")
        build=J("causal-views-receipt.json")
        need(build["sourceCommit"]==SOURCE and build["sourceTree"]==TREE and build["baseArtifact"]==old_ref["artifactId"] and build["baseArchiveSha256"]==old_ref["npmSha256"] and build["baseReportSha256"]==old_ref["npmReportSha256"] and build["originalMembers"]==original and build["strictOneCombinedTypeScriptEmission"] is True,"actual exact original+combined source emission provenance")
        delta={"gpu":["src/gpu.ts","dist/gpu.js","dist/gpu.js.map"],
               "engine":["src/engine.ts","dist/engine.js","dist/engine.js.map","dist/engine.d.ts"]}
        emit={x for v in delta.values()for x in v if x.startswith("dist/")}
        need(set(build["distChangedMembers"])==emit and {n.removeprefix("emission/")for n in names if n.startswith("emission/")}=={Path(n).name for n in emit},"exact five actual changed emitted files")
        changes={};reports={}
        for view,paths in delta.items():
            d=build["views"][view];s=PINS[view]
            need(d["sourcePin"]==s and set(d["changedMembers"])==set(paths),"exact source and allowed causal scope "+view)
            expected=dict(original)
            expected[s["path"]]={"bytes":s["bytes"],"sha256":s["sha256"]}
            for n in paths:
                if n.startswith("dist/"):expected[n]=item(z.read("emission/"+Path(n).name))
            need(set(expected)==set(original) and len(expected)==65 and d["members"]==expected and {k for k in original if original[k]!=expected[k]}==set(paths),"independent whole derived member map "+view)
            need(d["emittedJs"]==expected["dist/"+view+".js"] and d["baseArchiveSha256"]==old_ref["npmSha256"],"exact actual compiled JS and original tar identity")
            orig=json.loads(original_report_bytes)
            orig["files"]=[{**row,**expected[row["path"]]}for row in orig["files"]]
            orig["unpackedBytes"]=sum(x["bytes"]for x in expected.values())
            orig["causalOverlay"]={"kind":"verified-derived-member-view-not-an-npm-archive","scope":view+"-only","baseArchiveSha256":old_ref["npmSha256"],"baseArchiveBytes":old_ref["npmBytes"],"baseReportSha256":old_ref["npmReportSha256"],"sourceCommit":SOURCE,"sourceTree":TREE,"changedMembers":sorted(paths)}
            rb=z.read(view+"-derived-member-report.json")
            need(json.loads(rb)==orig and D(rb)==d["derivedReportSha256"] and orig["unpackedBytes"]==d["derivedUnpackedBytes"],"independently reconstruct exact report "+view)
            reports[view]=orig;changes[view]={n:expected[n]for n in paths}
        log=z.read("combined-sdk.log").decode()
        for line in ("# tests 319","# pass 319","# fail 0","# skipped 0","# cancelled 0","# todo 0"):need(line in log.splitlines(),"actual combined source SDK "+line)
        focused=z.read("focused-gpu-node.log").decode()
        for line in ("# tests 2","# pass 2","# fail 0","# skipped 0","# cancelled 0","# todo 0"):need(line in focused.splitlines(),"actual focused options SDK "+line)
        need(D(z.read("gl2-provenance-adapter.py"))==ADAPTER_SHA,"exact authored adapter")
        parent=z.read("original-gl2-runner.cjs");guard=z.read("original-gl2-guard.py")
        need(D(parent)==RUNNER_SHA and D(guard)==GUARD_SHA,"exact immutable actual witness/raw guard")
        report=reports["gpu"];new=dict(old_ref)
        new.update(npmReportSha256=build["views"]["gpu"]["derivedReportSha256"],unpackedBytes=report["unpackedBytes"],
            gpuBlob=PINS["gpu"]["blob"],gpuSourceSha256=PINS["gpu"]["sha256"],gpuSourceBytes=PINS["gpu"]["bytes"],gpuJsSha256=changes["gpu"]["dist/gpu.js"]["sha256"],
            causalSourceCommit=SOURCE,causalSourceTree=TREE,baseNpmReportSha256=old_ref["npmReportSha256"],
            runtimeScope="R35 exact installed tar plus three independently audited emitted/source GPU members; no WASM rebuild or repack")
        proof=J("gl2-adapted/receipt.json");pr={q["name"]:q for q in proof["files"]}
        need(proof["sourceCommit"]==SOURCE and proof["sourceTree"]==TREE and proof["baseReference"]==old_ref and proof["updatedReference"]==new and set(pr)=={"runner","guard"},"exact reference adapter provenance")
        for k,old,fn,pre,suf in (("runner",parent,"verify-webgl2-fixed-renderer-options.cjs",b"const REFERENCE=Object.freeze(",b");\n"),("guard",guard,"fixed-options-guard.py",b"REFERENCE=",b"\nD=lambda")):
            adjusted=z.read("gl2-adapted/"+fn);a0,a1,left=region(old,pre,suf);b0,b1,right=region(adjusted,pre,suf)
            need(a0==b0 and json.loads(left)==old_ref and json.loads(right)==new and old[:a0]==adjusted[:b0] and old[a1:]==adjusted[b1:] and adjusted[:b0]+left+adjusted[b1:]==old,"independent byte-exact inverse only reference "+k)
            q=pr[k];need(q["inverseExact"] is True and q["originalSha256"]==q["inverseSha256"]==D(old) and q["adaptedSha256"]==D(adjusted) and q["originalReferenceBytes"]==len(left) and q["adaptedReferenceBytes"]==len(right) and q["originalReferenceSha256"]==D(left) and q["adaptedReferenceSha256"]==D(right),"actual inverse proof "+k)
        p="fixed-options/";r=J(p+"report.json");receipt=J("fixed-options-receipt.json")
        need(r["package"]=={"reference":new,"members":65,"exactAllBytes":True} and r["packageAfterVerified"] is True,"real causal GPU package pre/post")
        need(int(z.read("fixed-options-exit.txt"))==0 and int(z.read("fixed-options-guard-exit.txt"))==0 and receipt["classificationVerified"] is True and (receipt["classification"],receipt["targetPass"],receipt["originalExit"])==("no_gap_observed",True,0),"actual strict corrected green")
        need((receipt["actualPngFiles"],receipt["actualRgbaFiles"],receipt["actualSceneFiles"],receipt["actualTrustedEvents"],receipt["actualCallbacks"],receipt["actualNativeOwners"])==(9,18,9,4,4,2),"complete real scope")
        target=r["target"];need(target==receipt["target"] and target=={"controlsPass":True,"actualEventBarrier":True,"aRestoreMode":"manual","aReturnState":"lost","manualACalls":1,"bRestoreMode":"auto","manualBCalls":0,"callbackSequence":CALLBACKS},"actual corrected callback/policy ownership")
        raw_map={};frames=[];first={}
        for row in r["frames"]:
            owner=row["id"];name=row["name"];stem=p+name
            cpu=z.read(stem+"-cpu.rgba");gpu=z.read(stem+"-gpu.rgba");png=z.read(stem+".png");scene=z.read(stem+".scene.json")
            with Image.open(io.BytesIO(png))as im:need(im.format=="PNG"and im.size==(65,65)and im.convert("RGBA").tobytes()==gpu,"true PNG independent full decode")
            need(pixel(cpu,owner)==row["cpu"]and {**pixel(gpu,owner),"pngSha256":D(png)}==row["gpu"]and D(scene)==row["sceneSha256"],"actual full image/scene metadata")
            need(row["after"]==row["before"]+2 and row["backend"]=="webgl2"and row["fence"]=="webgl2"and row["otherBefore"]==row["otherAfter"],"independent real fenced owner frames")
            x=(D(cpu),D(gpu),D(scene));need(owner not in first or first[owner]==x,"exact same-owner visual/scene");first[owner]=x
            for suffix,value in (("-cpu.rgba",cpu),("-gpu.rgba",gpu),(".png",png),(".scene.json",scene)):raw_map[name+suffix]=D(value)
            frames.append({"owner":owner,"name":name,"frameCounts":[row["before"],row["after"]],"cpu":D(cpu),"gpu":D(gpu),"png":D(png),"scene":D(scene)})
        need(len(frames)==9 and first["A"][0]!=first["B"][0]and first["A"][1]!=first["B"][1]and raw_map==receipt["rawSha256"],"actual distinct owners and complete raw digest receipt")
        need(set(n for n in names if n.startswith(p))=={p+n for n in raw_map}|{p+"report.json"},"exact raw frame/scene inventory")
        same=[n for n,x in baseline_raw.items()if n in names and x==z.read(n)]
        different=sorted(set(baseline_raw)-set(same));need(len(baseline_raw)==36,"exact guarded-red reference raw count")
        # Compare images/scene across both scoped actual runs rather than inferring
        # cross-run equality from the causal reference. Report differing bytes; gate
        # remains the strict independent actual no-gap raw classifier.
        callbacks=r["final"]["callbacks"];events=r["final"]["events"]
        with tempfile.TemporaryDirectory(prefix="r36-corrected-raw-audit-")as td:
            w=Path(td)
            for n in names:
                if n.startswith(p)or n in ("fixed-options-exit.txt","fixed-options.log","gl2-adapted/fixed-options-guard.py"):
                    dest=w/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(n))
            out=w/"new-receipt.json"
            call=subprocess.run([sys.executable,str(w/"gl2-adapted/fixed-options-guard.py"),str(w/"fixed-options"),str(w/"fixed-options-exit.txt"),str(w/"fixed-options.log"),str(out)],capture_output=True,text=True)
            need(call.returncode==0 and out.read_bytes()==z.read("fixed-options-receipt.json"),"independent full raw guard exact replay receipt")
        joint=J("joint-classification.json")
        need(joint["fixedOptions"]=={"classification":"no_gap_observed","targetPass":True,"actualExit":0,"png":9,"rgba":18,"scenes":9,"trustedEvents":4},"strict joint corrected actual scope")
        return {"verified":True,"scope":"Actual software Chromium WebGL2 fixed renderer options, corrected disjoint GPU-only view of exact R35 installed package. Actual strict combined TS emission and SDK receipts, not independent recompile or final R36 new npm/physical GPU claim.","run":51673988910,"job":159732984880,"artifactId":a.artifact_id,"archiveBytes":len(raw),"archiveSha256":D(raw),"zipFiles":len(names),"manifestRows":len(mf),"manifestSha256":D(z.read("SHA256SUMS")),"originalNpm65Verified":True,"causalViewsBoth65Verified":True,"changedMembers":changes,"combinedSdkTests":319,"focusedGpuTests":2,"referenceInverseVerified":True,"classification":receipt["classification"],"targetPass":True,"actualBrowser":r["browser"],"target":target,"actualTrustedNativeEvents":events,"actualCallbacks":callbacks,"actualPngFiles":9,"actualRgbaFiles":18,"actualSceneFiles":9,"priorRawFiles":len(baseline_raw),"priorByteExactFiles":len(same),"priorDifferentFiles":different,"frames":frames,"rawSha256":raw_map,"rawReportSha256":D(z.read(p+"report.json")),"guardReceiptSha256":D(z.read("fixed-options-receipt.json")),"causalViewsReceiptSha256":D(z.read("causal-views-receipt.json")),"jointClassification":joint}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive",type=Path);p.add_argument("sha256");p.add_argument("bytes",type=int);p.add_argument("fresh",type=Path);p.add_argument("baseline_red",type=Path);p.add_argument("baseline_auditor",type=Path);p.add_argument("artifact_id",type=int)
    try:print(json.dumps(audit(p.parse_args()),indent=2))
    except Exception as exc:print(json.dumps({"verified":False,"error":str(exc)or type(exc).__name__},indent=2));sys.exit(1)
