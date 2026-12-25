#!/usr/bin/env python3
"""Read-only independent final R40 raw archive audit.
Uses exact accepted earlier independent auditors and replays their unchanged
behavioral guards. Only prior audit's final-scope wording and four source pins
are re-bound to actual final R40. Reconstructs all fresh package input bytes;
independent temporal and VideoFrame raw guards and full PNG/RGBA inventory.
No renderer, browser, compiler, WASM initialization or rebuild.
"""
import argparse,ast,hashlib,io,json,re,subprocess,sys,tarfile,tempfile,types,zipfile
from pathlib import Path,PurePosixPath
import yaml
D=lambda b:hashlib.sha256(b).hexdigest()
C=lambda v:(json.dumps(v,sort_keys=True,separators=(",",":"))+"\n").encode()
def need(v,m):
    if not v:raise ValueError(m)
def exact(raw,want,m):
    need(D(raw)==want,m);return raw
def mod(name,raw):
    o=types.ModuleType(name);exec(compile(raw,"<"+name+">","exec"),o.__dict__);return o
def paths_hash(rows):return D("".join(n+"\n" for n in sorted(rows)).encode())
HEAD="3ef718d0796c4e1de7865477f3f2bdc02930d40a"
RUN="51718607119";JOB=159879578149
WORKFLOW_SHA="59f11a433ec8e4b54409f6b1f7072845f60c30dcd87d5b882465b2b178d093a3"
FINAL="f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9"
R39_AUDIT="968bb027628a31f9f263fddc6c1d45577e6e8b70d4574f0876147d8b45df8785"
R34_AUDIT="d320a96c659aa089795c7d1a40dd49aa52ebf106b497d4de8cefc084b34ccff6"
R35_AUDIT="708f6dcf6b233cf0d673a43fe46ca8ab0714872215c3ef07f6b1321fb1bb2687"
R39_MANIFEST="801c762cdbf0de42ab39d3d5245c5b827903787d553b3c3a9bc71a58ea6a9729"
BINDING="a9dd24518d1feab25468dffc14f1019b7d805fb1a970456cdc9a7419aaac3977"
FRESH="c94cb25ed6bee875bfe6ee76c4e839df98a48c1877785d8dedbe299be990097a"
PKG_REPORT="0cbbeba174c06bb76796952fa8bed9a0204e7ddd70d2b644ca0c3329e4c7b365"
def git(repo,*args):return subprocess.check_output(["git","-C",str(repo),*args])
def show(repo,commit,n):return git(repo,"show",commit+":"+n)
def source_audit(repo,P):
    base="docs/evidence/"
    read=lambda n:show(repo,FINAL,base+n)
    p=mod("accepted_R34",exact(read("r34-final-browser-replay/independent-audit.py"),R34_AUDIT,"exact accepted R34 auditor"))
    old=mod("accepted_R35",exact(read("r35-final-browser-replay/independent-audit.py"),R35_AUDIT,"exact accepted R35 auditor"))
    raw=exact(read("r39-final-browser-replay/independent-audit.py"),R39_AUDIT,"exact accepted R39 auditor")
    tree=ast.parse(raw);keys=None
    for node in ast.walk(tree):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr=="update" and isinstance(node.func.value,ast.Attribute) and node.func.value.attr=="INPUT_KEYS":keys=ast.literal_eval(node.args[0])
    need(isinstance(keys,dict),"exact preceding independent input map")
    keys={k:v for k,v in keys.items() if not k.startswith(("buildEvidenceV2","buildEvidenceV3"))}
    keys.update({"buildEvidenceChainSha256":"BUILD_EVIDENCE_CHAIN_SHA256","buildEvidenceChainCount":"BUILD_EVIDENCE_CHAIN_COUNT","buildPromotionDiffSha256":"BUILD_PROMOTION_DIFF_SHA256","buildPromotionDiffCount":"BUILD_PROMOTION_DIFF_COUNT"})
    n=json.loads(P["R40_TEMPORAL_NATIVE_INPUTS_JSON"])
    replacements={
      "Actual final freshly bound installed R39 GL2; exact raw restoration state; no physical hardware or synthetic event claim":"Actual final freshly bound installed R40 GL2; exact raw restoration state; no physical hardware or synthetic event claim",
      "80daaba175cf8c5b51ab63031e428115aa4cef35bb8de85ac6b261bd50a3cb12":n["crates/tria-wasm/src/lib.rs"],
      "ff6de6c15d4f614d6a7d3c7bc9b9b07562a65a2c00cfb04524a77967a9f708bd":n["crates/tria-wgpu/src/presenter.rs"]}
    code=raw.decode()
    for a,b in replacements.items():
        need(code.count(a)==1,"exact prior audit literal repin");code=code.replace(a,b)
    m=mod("accepted_R39_rebound_audit",code)
    for q in (p,old,m):q.PINS=dict(P);q.RUN=RUN;q.HEAD=HEAD
    m.NPM_REPORT_SHA=PKG_REPORT
    p.INPUT_KEYS.update(keys);old.OFFSCREEN_WRAPPER_SHA=P["OFFSCREEN_RUNTIME_WRAPPER_SHA256"]
    return p,old,m,{"predecessorSha256":D(raw),"scopeOnlyAndSourcePinSubstitutions":replacements,"adaptedAuditorSha256":D(code.encode())}
def package(repo,P,fresh,old):
    raw=fresh.read_bytes();need(D(raw)==FRESH==P["BUILD_ARTIFACT_SHA256"] and len(raw)==5001634,"exact actual fresh original")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=old.all_names(z,239);mf=old.manifest(z,names)
        need(len(mf)==238 and D(z.read("SHA256SUMS"))==P["BUILD_ARCHIVE_MANIFEST_SHA256"]and paths_hash(names)==P["ARCHIVE_PATHS_SHA256"],"complete actual fresh manifest")
        rb=exact(z.read("npm/web-package-report.json"),PKG_REPORT,"actual package report");report=json.loads(rb);tb=z.read("npm/"+report["archive"])
        need(len(tb)==int(P["NPM_ARCHIVE_BYTES"]) and D(tb)==P["NPM_ARCHIVE_SHA256"]==report["archiveSha256"] and report["archiveBytes"]==len(tb) and not report.get("causalOverlay"),"actual original final archive, no overlay")
        src={}
        with tarfile.open(fileobj=io.BytesIO(tb),mode="r:gz") as t:
            for q in t:
                n=q.name.removeprefix("package/");need(q.isfile() and q.name.startswith("package/") and ".." not in PurePosixPath(q.name).parts and n not in src,"unique regular safe package member");src[n]=t.extractfile(q).read()
        members={n:{"bytes":len(b),"sha256":D(b)}for n,b in src.items()}
        need(members=={q["path"]:{"bytes":q["bytes"],"sha256":q["sha256"]}for q in report["files"]} and len(members)==len(report["files"])==65 and sum(q["bytes"]for q in members.values())==report["unpackedBytes"]==7535399,"all exact actual package65")
        binding=src["wasm/BUILD_BINDING.json"];need(binding==z.read("wasm/BUILD_BINDING.json")and D(binding)==BINDING==P["BINDING_SHA256"],"actual fresh exact binding")
        b=json.loads(binding);need(b["schema"]=="tria-build-input-binding-v1"and b["kind"]=="web"and b["mode"]=="fresh_build","actual fresh binding mode")
        need(D(json.dumps(b["inputs"]["files"],sort_keys=True,separators=(",",":")).encode())==b["inputs"]["sha256"]==P["BINDING_INPUT_SHA256"]and len(b["inputs"]["files"])==208 and len(b["outputs"])==11,"all canonical binding inputs and outputs")
        for n,h in b["inputs"]["files"].items():need(D(show(repo,P["BUILD_SOURCE_COMMIT"],n))==h==D(show(repo,FINAL,n)),"exact source and final bound input "+n)
        for n,h in b["outputs"].items():need(n.startswith("packages/tria-web/")and D(src[n.removeprefix("packages/tria-web/")])==h,"exact bound output "+n)
        for n,v in src.items():
            if not n.startswith("dist/"):need(show(repo,FINAL,"packages/tria-web/"+n)==v,"exact final checked-in package file "+n)
        for n,k in (("tria_wasm_bg.wasm","CPU"),("tria_wasm_gpu_bg.wasm","GPU")):
            v=src["wasm/"+n];need(v==z.read("wasm/"+n)and len(v)==int(P[k+"_WASM_BYTES"])and D(v)==P[k+"_WASM_SHA256"],"actual independently pinned WASM "+n)
        need(src["wasm/SOURCES.sha256"]==z.read("wasm/SOURCES.sha256")and D(src["wasm/SOURCES.sha256"])=="59eb803f892b894056c0a86e300e0ab9bf324a2b1e6510afd3d56a46831dc390","exact final stamp")
        return members,src,report,rb
def extract(z,names,prefix,dst):
    for n in names:
        if n.startswith(prefix+"/"):
            p=dst/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(n))
def lineage(repo,P,z):
    source=P["BUILD_SOURCE_COMMIT"];prom=P["BOUND_PARENT_COMMIT"];prev=source;chain=json.loads(P["BUILD_EVIDENCE_CHAIN_JSON"])
    need(P["BUILD_EVIDENCE_CHAIN_COUNT"]=="4"and len(chain)==4 and z.read("build-evidence-chain.json")==C(chain)and D(C(chain))==P["BUILD_EVIDENCE_CHAIN_SHA256"],"exact four evidence-only ancestors")
    for row in chain:
        c=row["commit"];need(git(repo,"show","-s","--format=%P",c).decode().strip()==prev and git(repo,"rev-parse",c+"^{tree}").decode().strip()==row["tree"],"actual linear evidence ancestor")
        diff=git(repo,"diff","--no-renames","--name-status",prev,c);need(D(diff)==row["diffSha256"] and len(diff.splitlines())==row["diffCount"] and all(x.startswith(b"A\tdocs/evidence/")for x in diff.splitlines()),"exact actual evidence-only diff");prev=c
    need(git(repo,"show","-s","--format=%P",prom).decode().strip()==prev and git(repo,"show","-s","--format=%P",FINAL).decode().strip()==prom,"exact promotion and metadata parent")
    diff=git(repo,"diff","--no-renames","--name-status",prev,prom)
    need(diff==z.read("build-promotion-paths.txt")and D(diff)==P["BUILD_PROMOTION_DIFF_SHA256"] and len(diff.splitlines())==239,"exact actual promotion239")
    diff=git(repo,"diff","--no-renames","--name-status",source,prom)
    need(diff==z.read("build-to-bound-parent-paths.txt")and D(diff)==P["BUILD_TO_PARENT_DIFF_SHA256"]and len(diff.splitlines())==406,"exact actual source to final promotion406")
    need(git(repo,"diff","--no-renames","--name-status",prom,FINAL)==z.read("bound-metadata-paths.txt")==b"M\tBUNDLE.json\nM\tCHANGELOG.md\nM\tSHA256SUMS\n","exact final metadata-only three")
    return {"source":source,"chain":chain,"promotion":prom,"final":FINAL,"sourceToPromotionRows":406,"promotionRows":239,"metadataRows":3,"allExact":True}
def new_r40(repo,P,z,names,src,rb):
    result={};tref=json.loads(P["R40_TEMPORAL_REFERENCE_JSON"]);sref=json.loads(P["R40_VIDEOFRAME_REFERENCE_JSON"])
    for ref,key,n in ((tref,"R40_TEMPORAL_REFERENCE_SHA256","r40-temporal-reference.json"),(sref,"R40_VIDEOFRAME_REFERENCE_SHA256","r40-videoframe-reference.json")):need(z.read(n)==C(ref) and D(C(ref))==P[key],"exact immutable final R40 reference "+n)
    need(tref["sourceInputs"]==json.loads(P["R40_TEMPORAL_NATIVE_INPUTS_JSON"])and all(D(show(repo,FINAL,n))==h for n,h in tref["sourceInputs"].items())and len(tref["sourceInputs"])==9,"exact all nine final native inputs")
    original=lambda n:show(repo,FINAL,"scripts/"+n)
    with tempfile.TemporaryDirectory(prefix="r40-final-independent-") as td:
        p=Path(td);pkg=p/"package";pkg.mkdir();report=p/"npm-package-report.json";report.write_bytes(rb)
        for n,v in src.items():
            x=pkg/n;x.parent.mkdir(parents=True,exist_ok=True);x.write_bytes(v)
        for lane in ("temporal-webgpu","temporal-webgl2","videoframe-browser","videoframe-types"):extract(z,names,lane,p)
        temp=mod("exact_r40_temporal_adapter",exact(z.read("r40-temporal-fresh-reference-adapter.py"),P["R40_TEMPORAL_ADAPTER_SHA256"],"exact temporal adapter"))
        ts=("verify-webgpu-temporal-owner.cjs","verify-webgpu-temporal-owner-receipt.py")
        old=[original(n)for n in ts];need(all(z.read("r40-reference-originals/"+n)==v for n,v in zip(ts,old)),"actual immutable temporal originals")
        runner,guard,proof=temp.adapt(*old,tref,rb,pkg)
        for n,v in zip(ts,(runner,guard)):need(z.read("r40-temporal-adapted/"+n)==v,"actual exact temporal reference copy "+n)
        need(proof==json.loads(z.read("r40-temporal-adapted/temporal-reference-adapter-proof.json"))and all(q["inverseExact"]for q in proof["proof"]),"exact actual temporal reverse proof")
        for n in ("browser-launch.cjs","studio-gpu-fence.cjs"):need(z.read("r40-temporal-adapted/"+n)==original(n),"unchanged actual native launch/fence helpers")
        verifier=mod("actual_r40_temporal_raw_guard",guard)
        result["temporalReferenceInverse"]=proof;result["temporal"]={}
        for backend,classification,status,counts in (("webgpu","no_gap_observed","TEMPORAL_OWNER_ISOLATED",(5,19,19,19,19,63)),("webgl2","healthy_control","GL2_TEMPORAL_OWNER_CONTROL",(1,4,4,4,0,10))):
            lane="temporal-"+backend;ep=p/(lane+".exit");ep.write_bytes(z.read(lane+".exit"))
            need(ep.read_text().strip()=="0"and z.read(lane+"-guard.exit").strip()==b"0","exact actual runner and guard success "+lane)
            receipt=verifier.audit(p/lane,ep,report,pkg);actual=json.loads(z.read(lane+"-receipt.json"))
            need(receipt==actual and receipt["targetPass"]is True and receipt["classificationVerified"]is True and receipt["backend"]==backend and receipt["classification"]==classification,"exact independent original raw temporal classifier "+lane)
            need(tuple(receipt[k]for k in ("cases","frames","png","rgba","uniforms","rawFiles"))==counts,"exact complete native temporal counts")
            log=z.read(lane+".log").decode().splitlines();need(json.loads(next(l for l in reversed(log)if l.strip()))=={"status":status,"pass":True,"cases":counts[0],"result":receipt["result"]},"exact actual terminal temporal classifier")
            result["temporal"][backend]=receipt
        # Actual owner-sensitive pixel witness derived from retained full bytes,
        # not just hosted reported gain or pipeline labels.
        a=p/"temporal-webgpu";cold=(a/"cold/cold-b1.rgba").read_bytes();same=(a/"same-owner/same-black1.rgba").read_bytes();cross=(a/"cross-owner/switch-b1.rgba").read_bytes()
        need(cold==cross,"first different owner pixel-exact cold")
        gain=verifier.gain(cold,same);need(gain["pixels"]>=32 and gain["maxGain"]>=16 and gain["wrong"]==0 and verifier.gain(cold,cross)=={"pixels":0,"maxGain":0,"totalGain":0,"wrong":0},"retained same-owner sensitivity and no cross-owner pixels")
        result["temporalPixelWitness"]={"coldSha256":D(cold),"sameOwnerSha256":D(same),"crossOwnerSha256":D(cross),"sameOwnerSensitivity":gain,"crossOwnerGain":verifier.gain(cold,cross)}
        sdk=mod("exact_r40_videoframe_adapter",exact(z.read("r40-videoframe-fresh-reference-adapter.py"),P["R40_VIDEOFRAME_ADAPTER_SHA256"],"exact VideoFrame adapter"))
        names2=("r40-videoframe-package.cjs","verify-r40-videoframe-receipt.py","r40-videoframe-texture-fixture.mjs","verify-videoframe-textures.cjs","verify-videoframe-types.cjs")
        old=[original(n)for n in names2];need(all(z.read("r40-reference-originals/"+n)==v for n,v in zip(names2,old)),"exact original VideoFrame fixture/guard")
        sp,sg,sproof=sdk.adapt(*old,sref,rb)
        need(sproof==json.loads(z.read("r40-videoframe-adapted/adapter-receipt.json")) and sproof["exactInverse"]=={"package":True,"guard":True},"exact actual VideoFrame reverse proof")
        for n,v in zip(names2,[sp,sg,*old[2:]]):need(z.read("r40-videoframe-adapted/"+n)==v,"actual exact VideoFrame copy "+n)
        sv=mod("actual_r40_videoframe_guard",sg);result["videoframeReferenceInverse"]=sproof;result["videoframe"]={}
        for lane in ("browser","types"):
            stem="videoframe-"+lane;need(z.read(stem+".exit").strip()==z.read(stem+"-guard.exit").strip()==b"0","actual VideoFrame strict process success")
            log=z.read(stem+".log");checked=getattr(sv,"validate_"+lane)(p/stem,log,0,rb);actual=json.loads(z.read(stem+"-receipt.json"))
            want=dict(schema=1,lane=lane,classification="inconclusive",classificationVerified=False,targetPass=False)
            want.update(checked,classificationVerified=True,originalExit=0,logSha256=D(log),reportSha256=D(z.read(stem+"/report.json")))
            need(actual==want and actual["targetPass"]is True and actual["classification"]=="no_gap_observed","exact independent raw VideoFrame classifier "+lane)
            result["videoframe"][lane]=actual
    return result
def audit(a):
    repo=a.repo;workflow=exact(a.workflow.read_bytes(),WORKFLOW_SHA,"exact hosted helper workflow bytes");P=yaml.safe_load(workflow)["jobs"]["exact-browser-replay"]["env"]
    need(P["BOUND_COMMIT"]==FINAL and git(repo,"rev-parse",FINAL+"^{tree}").decode().strip()==P["BOUND_TREE"],"exact final bound source and tree")
    p,old,m,prior_adapt=source_audit(repo,P);members,src,report,rb=package(repo,P,a.fresh,old)
    provider=json.loads(a.provider.read_bytes());need((provider["run"],provider["job"],provider["head"])==(int(RUN),JOB,HEAD),"exact external actual run identity")
    raw=a.archive.read_bytes();need(provider["bytes"]==len(raw)and provider["sha256"]==D(raw),"exact external original artifact bytes")
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names=old.all_names(z,provider["zipMembers"]);mf=old.manifest(z,names);need(len(mf)==provider["zipMembers"]-1 and D(z.read("SHA256SUMS"))==provider["manifestSha256"],"complete actual final raw manifest")
        result={"provider":provider,"artifactSha256":D(raw),"archiveBytes":len(raw),"zipFiles":len(names),"manifestRows":len(mf),"manifestSha256":D(z.read("SHA256SUMS")),"priorAuditorAdaptation":prior_adapt,"input":p.check_input(z,a.fresh)}
        result["lineage"]=lineage(repo,P,z);joined=json.loads(z.read("replay-receipt.json"));p.check_id(joined)
        need(joined["pass"]is True and joined["verifiedInstalledMembersAfterAllLanes"]==65 and joined["inputReceiptSha256"]==D(z.read("input-receipt.json"))and len(joined["outcomes"])==35 and all(v=="success"for v in joined["outcomes"].values()),"all actual independent outcomes and post65")
        need((joined["expectedVisibleStages"],joined["expectedRawRgbaFiles"],joined["expectedTemporalUniformFiles"])==(130,378,19)and joined["dualReferenceInverseVerified"] is True and joined["r39ReferenceInverseVerified"] is True and joined["r40ReferenceInverseVerified"] is True and len(joined["receipts"])==17 and all(r["pass"] is True for r in joined["receipts"].values()),"strict joined actual expected counts17/20")
        need(z.read("workflow.txt").decode().splitlines()[:4]==["workflow_head="+HEAD,"workflow_run="+RUN,"workflow_attempt=1","workflow_ref=refs/heads/hezarfen/r40-final-browser-replay"],"exact actual sole helper workflow")
        result["joinedReceipt"]=joined;result["joinedReceiptSha256"]=D(z.read("replay-receipt.json"));result["lanes"]={}
        for kind,fn in (("visual",p.audit_visual),("recovery",p.audit_recovery),("first-resize",p.audit_first_resize)):
            p.manifest(z,names,kind+"/");r=json.loads(z.read(kind+"/receipt.json"));p.check_id(r)
            need(joined["receipts"][kind]["sha256"]==D(z.read(kind+"/receipt.json"))and r["pass"]is True,"actual earlier exact receipt")
            if kind=="first-resize":
                need(r["status"]=="OBSERVED_NO_HARM"and r["barrierObserved"]is True,"actual first-resize native barrier")
                result["lanes"][kind+"/webgl2"]=fn(z,names,r)
            else:
                for backend in ("webgpu","webgl2"):result["lanes"][kind+"/"+backend]=fn(z,names,backend,r["backends"][backend])
        need(all(v["pass"]is True and not v["errors"]for v in result["lanes"].values()),"all five original visual/native recovery lanes")
        result["worker"]=p.audit_worker(z,names,joined);result["canvas"]=p.audit_canvas(z,names,joined);result["orbit"]=p.audit_orbit_join(z,names,joined,a.fresh)
        need(all(result[k]["pass"]is True for k in ("worker","canvas","orbit")),"strict retained worker/canvas/orbit controls")
        result["gl2Late"]=m.late(z,names);result["offscreen"]=old.offscreen_guard(z,names,members,src)
        result["newDual"]=m.new_dual(z,names,members,src,report,rb)
        result["reentrantLossResize"]=m.reentrant(z,names,members,src,report,rb)
        result["firstLostRender"]=m.first_lost(z,names,members,src,report,rb)
        result.update(new_r40(repo,P,z,names,src,rb))
        for k in ("gl2-late","offscreen-worker","fixed-options","css-content-box","reentrant-loss-resize","first-lost-render-webgpu","first-lost-render-webgl2","temporal-webgpu","temporal-webgl2","videoframe-browser","videoframe-types"):
            need(joined["receipts"][k]["sha256"]==D(z.read(k+"-receipt.json"))and joined["receipts"][k]["pass"]is True,"actual joined exact strict receipt "+k)
        old_png=[p.orphan(z,n,names)for n in sorted(names)if n.endswith(".png") and not n.startswith("temporal-")]
        need(len(old_png)==107 and all(q.get("archivedGpuRgbaEqual")is True for q in old_png),"all prior 107 physical PNGs decode exact archived RGBA")
        nums=tuple(sum(n.endswith(s)for n in names)for s in (".png",".rgba",".uniform.bin"));need(nums==(130,378,19),"complete actual physical PNG/raw RGBA/native uniform inventory")
        temporal_png=[]
        for n in sorted(n for n in names if n.startswith("temporal-") and n.endswith(".png")):
            w,h,b=p.pngdecode(z.read(n));need((w,h)==(80,64)and b==z.read(n.removesuffix(".png")+".rgba"),"independent second physical temporal PNG decode");temporal_png.append({"name":n,"width":w,"height":h,"pngSha256":D(z.read(n)),"decodedSha256":D(b),"archivedGpuRgbaEqual":True})
        need(len(temporal_png)==23,"all new temporal native compositor PNGs")
        result["allActualPngs"]=old_png+temporal_png;result["pngDecodeExactCount"]=130;result["rawRgbaFiles"]=378;result["nativeUniforms"]=19
        prior=exact(show(repo,FINAL,"docs/evidence/r39-final-browser-replay/hosted-SHA256SUMS"),R39_MANIFEST,"exact prior actual diagnostic manifest")
        prev={n.removeprefix("./"):h for h,n in (l.split("  ",1)for l in prior.decode().splitlines()) if n.endswith((".png",".rgba"))};now={n:h for n,h in mf.items()if n.endswith((".png",".rgba"))}
        need(len(prev)==396 and len(now)==508 and set(prev)<=set(now),"complete old image paths retained plus112 new")
        change=[{"name":n,"previous":h,"actual":now[n]}for n,h in prev.items()if h!=now[n]]
        result["historicalDiagnostic"]={"prior":396,"current":508,"exactUnchanged":396-len(change),"new":112,"changed":change,"qualification":"Historical image SHA comparison is diagnostic only. All current independent semantic/physical native and SDK raw controls are mandatory."}
        result["pass"]=True;result["qualification"]="Actual fresh installed software browser gates, real WebGPU TAA and native uniform submission; independent GL2 no advanced pass, CPU VideoFrame Window/worker+consumer declarations distinct. No physical GPU, arbitrary scene parity, froxel visual, performance, Safari or BFCache claim."
        return result
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("repo","workflow","archive","fresh","provider"):p.add_argument(key,type=Path)
    try:print(json.dumps(audit(p.parse_args()),indent=2))
    except Exception as ex:print(json.dumps({"pass":False,"error":str(ex)or type(ex).__name__},indent=2));raise
