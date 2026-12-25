#!/usr/bin/env python3
"""Read-only independent final R41 final22 raw archive audit.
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
HEAD="68fb437367372ef68bb8d09685dcb8c64d1a85e2"
RUN="51730339142";JOB=159917648451
WORKFLOW_SHA="23dd04d1b9f713cb74e3ed68c40b190260bd2cf3cc2005f4dab010dcd9ec1565"
FINAL="af0a66214dbf975bb8ef6104b16689741ac92ee1"
R39_AUDIT="968bb027628a31f9f263fddc6c1d45577e6e8b70d4574f0876147d8b45df8785"
R34_AUDIT="d320a96c659aa089795c7d1a40dd49aa52ebf106b497d4de8cefc084b34ccff6"
R35_AUDIT="708f6dcf6b233cf0d673a43fe46ca8ab0714872215c3ef07f6b1321fb1bb2687"
R40_MANIFEST="18d90e8925c6d0032969764f05be15ce7982ed03a8c444933eec217f5f45acdf"
BINDING="7ff99990cafa9fd103bc46f4913acdeea53ab5b1ca57a5a6450cf8986d2c03ea"
FRESH="6e1efb0207f045ab00dc81b7cf960f6eb3b86e449cab4440865c484fd578ae2d"
PKG_REPORT="c73738c23a81acae8880173042124b7ed87efc46c322561878939dfc312789f2"
def git(repo,*args):return subprocess.check_output(["git","-C",str(repo),*args])
def show(repo,commit,n):return git(repo,"show",commit+":"+n)
def source_audit(repo,P):
    base="docs/evidence/"
    read=lambda n:show(repo,FINAL,base+n)
    r34raw=exact(read("r34-final-browser-replay/independent-audit.py"),R34_AUDIT,"exact accepted R34 auditor")
    r34=r34raw.decode();r34_changes={
      r"b'M\tBUNDLE.json\nM\tCHANGELOG.md\nM\tSHA256SUMS\n'":r"b'M\tBUNDLE.json\nM\tSHA256SUMS\n'",
      "a['countSubstitutions']==0 and a['bindingInputs']==208":"a['countSubstitutions']==1 and a['bindingInputs']==209",
      "actual no recompile and no numeric adaptation":"actual no recompile and exactly one authorized input-count adaptation"}
    for a,b in r34_changes.items():need(r34.count(a)==1,"exact original R34 provenance-only literal");r34=r34.replace(a,b)
    p=mod("accepted_R34_current_provenance_audit",r34)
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
      "Actual final freshly bound installed R39 GL2; exact raw restoration state; no physical hardware or synthetic event claim":"Actual final freshly bound installed R41 GL2; exact raw restoration state; no physical hardware or synthetic event claim",
      "80daaba175cf8c5b51ab63031e428115aa4cef35bb8de85ac6b261bd50a3cb12":n["crates/tria-wasm/src/lib.rs"],
      "ff6de6c15d4f614d6a7d3c7bc9b9b07562a65a2c00cfb04524a77967a9f708bd":n["crates/tria-wgpu/src/presenter.rs"]}
    code=raw.decode()
    for a,b in replacements.items():
        need(code.count(a)==1,"exact prior audit literal repin");code=code.replace(a,b)
    m=mod("accepted_R39_rebound_audit",code)
    for q in (p,old,m):q.PINS=dict(P);q.RUN=RUN;q.HEAD=HEAD
    m.NPM_REPORT_SHA=PKG_REPORT
    keys.update({"r41SsrAdapterSha256":"R41_SSR_ADAPTER_SHA256","r41SsrRunnerBlob":"R41_SSR_RUNNER_BLOB","r41SsrGuardBlob":"R41_SSR_GUARD_BLOB","r41SsrDocBlob":"R41_SSR_DOC_BLOB","r41SsrShaderBlob":"R41_SSR_SHADER_BLOB","r41SsrRunnerSha256":"R41_SSR_RUNNER_SHA256","r41SsrGuardSha256":"R41_SSR_GUARD_SHA256","r41SsrShaderSha256":"R41_SSR_SHADER_SHA256","r41SsrReferenceSha256":"R41_SSR_REFERENCE_SHA256"})
    p.INPUT_KEYS.update(keys);old.OFFSCREEN_WRAPPER_SHA=P["OFFSCREEN_RUNTIME_WRAPPER_SHA256"]
    return p,old,m,{"predecessorSha256":D(raw),"scopeOnlyAndSourcePinSubstitutions":replacements,"adaptedAuditorSha256":D(code.encode()),"r34OriginalSha256":D(r34raw),"r34AdaptedAuditorSha256":D(r34.encode()),"r34ExactMetadataAndCountSubstitutions":r34_changes}
def package(repo,P,fresh,old):
    raw=fresh.read_bytes();need(D(raw)==FRESH==P["BUILD_ARTIFACT_SHA256"] and len(raw)==5069148,"exact actual fresh original")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=old.all_names(z,286);mf=old.manifest(z,names)
        need(len(mf)==285 and D(z.read("SHA256SUMS"))==P["BUILD_ARCHIVE_MANIFEST_SHA256"]and paths_hash(names)==P["ARCHIVE_PATHS_SHA256"],"complete actual fresh manifest")
        rb=exact(z.read("npm/web-package-report.json"),PKG_REPORT,"actual package report");report=json.loads(rb);tb=z.read("npm/"+report["archive"])
        need(len(tb)==int(P["NPM_ARCHIVE_BYTES"]) and D(tb)==P["NPM_ARCHIVE_SHA256"]==report["archiveSha256"] and report["archiveBytes"]==len(tb) and not report.get("causalOverlay"),"actual original final archive, no overlay")
        src={}
        with tarfile.open(fileobj=io.BytesIO(tb),mode="r:gz") as t:
            for q in t:
                n=q.name.removeprefix("package/");need(q.isfile() and q.name.startswith("package/") and ".." not in PurePosixPath(q.name).parts and n not in src,"unique regular safe package member");src[n]=t.extractfile(q).read()
        members={n:{"bytes":len(b),"sha256":D(b)}for n,b in src.items()}
        need(members=={q["path"]:{"bytes":q["bytes"],"sha256":q["sha256"]}for q in report["files"]} and len(members)==len(report["files"])==65 and sum(q["bytes"]for q in members.values())==report["unpackedBytes"]==7562309,"all exact actual package65")
        binding=src["wasm/BUILD_BINDING.json"];need(binding==z.read("wasm/BUILD_BINDING.json")and D(binding)==BINDING==P["BINDING_SHA256"],"actual fresh exact binding")
        b=json.loads(binding);need(b["schema"]=="tria-build-input-binding-v1"and b["kind"]=="web"and b["mode"]=="fresh_build","actual fresh binding mode")
        need(D(json.dumps(b["inputs"]["files"],sort_keys=True,separators=(",",":")).encode())==b["inputs"]["sha256"]==P["BINDING_INPUT_SHA256"]and len(b["inputs"]["files"])==209 and len(b["outputs"])==11,"all canonical binding inputs and outputs")
        for n,h in b["inputs"]["files"].items():need(D(show(repo,P["BUILD_SOURCE_COMMIT"],n))==h==D(show(repo,FINAL,n)),"exact source and final bound input "+n)
        for n,h in b["outputs"].items():need(n.startswith("packages/tria-web/")and D(src[n.removeprefix("packages/tria-web/")])==h,"exact bound output "+n)
        for n,v in src.items():
            if not n.startswith("dist/"):need(show(repo,FINAL,"packages/tria-web/"+n)==v,"exact final checked-in package file "+n)
        for n,k in (("tria_wasm_bg.wasm","CPU"),("tria_wasm_gpu_bg.wasm","GPU")):
            v=src["wasm/"+n];need(v==z.read("wasm/"+n)and len(v)==int(P[k+"_WASM_BYTES"])and D(v)==P[k+"_WASM_SHA256"],"actual independently pinned WASM "+n)
        need(src["wasm/SOURCES.sha256"]==z.read("wasm/SOURCES.sha256")and D(src["wasm/SOURCES.sha256"])=="1bb660226a46506c75877a8ee7be6bfe9c5f3022eb3ea5371971818cf7d87fb9","exact final stamp")
        stamped={}
        for row in src["wasm/SOURCES.sha256"].decode().splitlines():
            h,n=row.split("  ",1);need(n not in stamped,"unique fresh stamp row");stamped[n]=h
        need(stamped=={**b["inputs"]["files"],**b["outputs"]}and len(stamped)==220,"all actual 209+11 stamp rows")
        return members,src,report,rb
def extract(z,names,prefix,dst):
    for n in names:
        if n.startswith(prefix+"/"):
            p=dst/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(n))
def lineage(repo,P,z):
    source=P["BUILD_SOURCE_COMMIT"];prom=P["BOUND_PARENT_COMMIT"];prev=source;chain=json.loads(P["BUILD_EVIDENCE_CHAIN_JSON"])
    need(P["BUILD_EVIDENCE_CHAIN_COUNT"]=="1"and len(chain)==1 and z.read("build-evidence-chain.json")==C(chain)and D(C(chain))==P["BUILD_EVIDENCE_CHAIN_SHA256"],"exact one evidence-only ancestor")
    for row in chain:
        c=row["commit"];need(git(repo,"show","-s","--format=%P",c).decode().strip()==prev and git(repo,"rev-parse",c+"^{tree}").decode().strip()==row["tree"],"actual linear evidence ancestor")
        diff=git(repo,"diff","--no-renames","--name-status",prev,c);need(D(diff)==row["diffSha256"] and len(diff.splitlines())==row["diffCount"] and all(x.startswith(b"A\tdocs/evidence/")for x in diff.splitlines()),"exact actual evidence-only diff");prev=c
    need(git(repo,"show","-s","--format=%P",prom).decode().strip()==prev and git(repo,"show","-s","--format=%P",FINAL).decode().strip()==prom,"exact promotion and metadata parent")
    diff=git(repo,"diff","--no-renames","--name-status",prev,prom)
    need(diff==z.read("build-promotion-paths.txt")and D(diff)==P["BUILD_PROMOTION_DIFF_SHA256"] and len(diff.splitlines())==290,"exact actual promotion290")
    diff=git(repo,"diff","--no-renames","--name-status",source,prom)
    need(diff==z.read("build-to-bound-parent-paths.txt")and D(diff)==P["BUILD_TO_PARENT_DIFF_SHA256"]and len(diff.splitlines())==361,"exact actual source to final promotion361")
    need(git(repo,"diff","--no-renames","--name-status",prom,FINAL)==z.read("bound-metadata-paths.txt")==b"M\tBUNDLE.json\nM\tSHA256SUMS\n","exact final metadata-only two")
    return {"source":source,"chain":chain,"promotion":prom,"final":FINAL,"sourceToPromotionRows":361,"promotionRows":290,"metadataRows":2,"allExact":True}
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
def new_r41_ssr(repo,P,z,names,src,rb):
    ref=json.loads(P["R41_SSR_REFERENCE_JSON"]);raw_ref=z.read("r41-ssr-reference.json")
    need(raw_ref==C(ref) and D(raw_ref)==P["R41_SSR_REFERENCE_SHA256"],"exact new actual SSR reference pin")
    original=lambda n:show(repo,FINAL,"scripts/"+n)
    original_names=("verify-webgpu-ssr-distance.cjs","verify-webgpu-ssr-distance-receipt.py")
    old=[original(n)for n in original_names]
    need([D(x)for x in old]==[P["R41_SSR_RUNNER_SHA256"],P["R41_SSR_GUARD_SHA256"]] and all(z.read("r41-ssr-originals/"+n)==v for n,v in zip(original_names,old,strict=True)),"exact original runner and normalized extent guard")
    adapter=mod("r41_exact_ssr_reference_adapter",exact(z.read("r41-ssr-fresh-reference-adapter.py"),P["R41_SSR_ADAPTER_SHA256"],"exact actual SSR adapter"))
    native={n:D(show(repo,FINAL,n))for n in ref["sourceInputs"]};binding=json.loads(src["wasm/BUILD_BINDING.json"])
    need(ref==adapter.derive_reference(*old,json.loads(P["FINAL_DUAL_REFERENCE_JSON"])["gl2"],binding,native) and len(native)==11 and native["crates/tria-wgpu/shaders/advanced_v6.wgsl"]==P["R41_SSR_SHADER_SHA256"],"full native source pins independently derived")
    need(ref["sourceInputs"]=={n:D(show(repo,P["BUILD_SOURCE_COMMIT"],n))for n in native},"exact normalized producer and final SSR source subset")
    with tempfile.TemporaryDirectory(prefix="r41-final-ssr-independent-")as td:
        p=Path(td);pkg=p/"package";pkg.mkdir();report=p/"npm-package-report.json";report.write_bytes(rb)
        for n,v in src.items():
            q=pkg/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(v)
        runner,guard,proof=adapter.adapt(*old,ref,rb,pkg)
        need(all(x["inverseExact"] is True for x in proof["proof"]),"exact inverse of original SSR sources")
        for n,v in zip(original_names,(runner,guard),strict=True):need(z.read("r41-ssr-adapted/"+n)==v,"actual exact adapted SSR source "+n)
        helpers={n:original(n)for n in adapter.HELPERS}
        need(all(z.read("r41-ssr-originals/"+n)==v==z.read("r41-ssr-adapted/"+n)and D(v)==adapter.HELPERS[n]for n,v in helpers.items()),"unchanged actual adjacent native dependencies")
        proof["adjacentHelpers"]={n:{"sha256":D(v),"bytes":len(v)}for n,v in helpers.items()}
        need(proof==json.loads(z.read("r41-ssr-adapted/ssr-reference-adapter-proof.json")),"actual exact SSR proof")
        verifier=mod("r41_actual_ssr_raw_guard",guard);out={"referenceInverse":proof,"receipts":{},"exactFullRawGuardReplay":True}
        for backend,cls,status,counts in (("webgpu","no_gap_observed","SSR_DISTANCE_RESPECTED",(2,11,11,11,11,11,47,4)),("webgl2","healthy_control","GL2_SSR_UNSUPPORTED_CONTROL",(1,8,8,8,8,0,26,4))):
            lane="ssr-"+backend;extract(z,names,lane,p)
            ep=p/(lane+".exit");ep.write_bytes(z.read(lane+".exit"));lp=p/(lane+".log");lp.write_bytes(z.read(lane+".log"))
            need(ep.read_bytes().strip()==z.read(lane+"-guard.exit").strip()==b"0","actual strict independent SSR runtime/control exits")
            r=verifier.audit(p/lane,ep,lp,report,pkg);actual=json.loads(z.read(lane+"-receipt.json"))
            need(r==actual and r["classificationVerified"] is True and r["classification"]==cls and r["targetPass"] is True and r["backend"]==backend and r["reference"]==ref,"exact independent actual SSR result and receipt")
            need(tuple(r[k]for k in ("cases","frames","png","rgba","scenes","uniforms","rawFiles","invalidControls"))==counts,"complete actual SSR raw counts")
            need(json.loads(next(l for l in reversed(lp.read_text().splitlines())if l.strip()))=={"status":status,"pass":True,"cases":counts[0],"result":r["result"]},"actual exact terminal SSR distinction")
            out["receipts"][backend]=r
        # Second independent exact arithmetic applied to full actual RGBA,
        # not the hosted receipt's own metrics. No threshold changes.
        w=97;roi=[4*(y*w+x)for y in range(35,38)for x in range(47,50)]
        def pixels(lane,color,name):
            b=(p/lane/color/(name+".rgba")).read_bytes()
            need(len(b)==97*73*4,"actual full SSR buffer extent")
            return b
        def delta(a,b,channel):
            v=[b[i+channel]-a[i+channel]for i in roi]
            wrong=sum(vv< -2 or any(b[i+c]-a[i+c]>2 for c in range(4)if c!=channel)for i,vv in zip(roi,v,strict=True))
            return {"positive":sum(x>=8 for x in v),"maximum":max([0]+[x for x in v if x>=8]),"total":sum(x for x in v if x>=8),"wrong":wrong,"maxAbs":max(abs(b[i+c]-a[i+c])for i in roi for c in range(4)),"center":v[4]}
        rz=pixels("ssr-webgpu","red","zero");rl=pixels("ssr-webgpu","red","long050")
        bz=pixels("ssr-webgpu","blue","blue-zero");bl=pixels("ssr-webgpu","blue","blue-long")
        red=delta(rz,rl,0);blue=delta(bz,bl,2)
        short005=delta(rz,pixels("ssr-webgpu","red","short005"),0);short010=delta(rz,pixels("ssr-webgpu","red","short010"),0);blueShort=delta(bz,pixels("ssr-webgpu","blue","blue-short"),2)
        need(all(v["positive"]>=3 and v["maximum"]>=8 and v["center"]>=8 and v["wrong"]==0 for v in (red,blue))and all(v["maxAbs"]<=2 for v in (short005,short010,blueShort)),"independent actual positive long reflection and authored short nonreach")
        need(rl==pixels("ssr-webgpu","red","long-repeat") and pixels("ssr-webgpu","red","off")==pixels("ssr-webgpu","red","off-short"),"actual complete repeated/disabled frame invariance")
        plans=("off","off-short","zero","short005","short010","medium025","long050","long-repeat")
        gl2=[pixels("ssr-webgl2","red",n)for n in plans];need(all(b==gl2[0]for b in gl2),"actual GL2 whole-image unsupported controls")
        out["independentPixelWitness"]={"redLong":red,"blueLong":blue,"redShort005":short005,"redShort010":short010,"blueShort":blueShort,"redLongSha256":D(rl),"blueLongSha256":D(bl),"redZeroSha256":D(rz),"blueZeroSha256":D(bz),"gl2AllSha256":D(gl2[0])}
        expected=out["receipts"]["webgpu"]["result"]
        need(all(expected[k]==v for k,v in out["independentPixelWitness"].items()if k in ("redLong","blueLong","blueShort")) and expected["short005"]==short005 and expected["short010"]==short010,"independent raw ROI metrics exactly match strict receipts")
        return out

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
        need(joined["pass"]is True and joined["verifiedInstalledMembersAfterAllLanes"]==65 and joined["inputReceiptSha256"]==D(z.read("input-receipt.json"))and len(joined["outcomes"])==40 and all(v=="success"for v in joined["outcomes"].values()),"all actual independent outcomes and post65")
        need((joined["expectedVisibleStages"],joined["expectedRawRgbaFiles"],joined["expectedTemporalUniformFiles"],joined["expectedSsrPngFiles"],joined["expectedSsrRgbaFiles"],joined["expectedSsrSceneFiles"],joined["expectedSsrUniformFiles"])==(149,397,19,19,19,19,11)and joined["dualReferenceInverseVerified"] is True and joined["r39ReferenceInverseVerified"] is True and joined["r40ReferenceInverseVerified"] is True and joined["r41SsrReferenceInverseVerified"] is True and len(joined["receipts"])==19 and all(r["pass"] is True for r in joined["receipts"].values()),"strict joined actual expected 19 receipts/22 lanes")
        need(z.read("workflow.txt").decode().splitlines()[:4]==["workflow_head="+HEAD,"workflow_run="+RUN,"workflow_attempt=1","workflow_ref=refs/heads/hezarfen/r41-final-browser-replay"],"exact actual sole helper workflow")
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
        result["ssr"]=new_r41_ssr(repo,P,z,names,src,rb)
        for k in ("gl2-late","offscreen-worker","fixed-options","css-content-box","reentrant-loss-resize","first-lost-render-webgpu","first-lost-render-webgl2","temporal-webgpu","temporal-webgl2","videoframe-browser","videoframe-types","ssr-webgpu","ssr-webgl2"):
            need(joined["receipts"][k]["sha256"]==D(z.read(k+"-receipt.json"))and joined["receipts"][k]["pass"]is True,"actual joined exact strict receipt "+k)
        old_png=[p.orphan(z,n,names)for n in sorted(names)if n.endswith(".png") and not n.startswith(("temporal-","ssr-"))]
        need(len(old_png)==107 and all(q.get("archivedGpuRgbaEqual")is True for q in old_png),"all prior 107 physical PNGs decode exact archived RGBA")
        nums=tuple(sum(n.endswith(s)for n in names)for s in (".png",".rgba",".uniform.bin"));need(nums==(149,397,30),"complete actual physical PNG/raw RGBA/native uniform inventory")
        temporal_png=[]
        for n in sorted(n for n in names if n.startswith("temporal-") and n.endswith(".png")):
            w,h,b=p.pngdecode(z.read(n));need((w,h)==(80,64)and b==z.read(n.removesuffix(".png")+".rgba"),"independent second physical temporal PNG decode");temporal_png.append({"name":n,"width":w,"height":h,"pngSha256":D(z.read(n)),"decodedSha256":D(b),"archivedGpuRgbaEqual":True})
        need(len(temporal_png)==23,"all new temporal native compositor PNGs")
        ssr_png=[]
        for n in sorted(n for n in names if n.startswith("ssr-") and n.endswith(".png")):
            w,h,b=p.pngdecode(z.read(n));need((w,h)==(97,73)and b==z.read(n.removesuffix(".png")+".rgba"),"independent second physical SSR PNG decode");ssr_png.append({"name":n,"width":w,"height":h,"pngSha256":D(z.read(n)),"decodedSha256":D(b),"archivedGpuRgbaEqual":True})
        need(len(ssr_png)==19,"all new native SSR physical PNGs")
        result["allActualPngs"]=old_png+temporal_png+ssr_png;result["pngDecodeExactCount"]=149;result["rawRgbaFiles"]=397;result["nativeUniforms"]=30
        prior=exact(show(repo,FINAL,"docs/evidence/r40-final-browser-replay/hosted-SHA256SUMS"),R40_MANIFEST,"exact prior actual diagnostic manifest")
        prev={n.removeprefix("./"):h for h,n in (l.split("  ",1)for l in prior.decode().splitlines()) if n.endswith((".png",".rgba"))};now={n:h for n,h in mf.items()if n.endswith((".png",".rgba"))}
        need(len(prev)==508 and len(now)==546 and set(prev)<=set(now),"complete old image paths retained plus38 new")
        change=[{"name":n,"previous":h,"actual":now[n]}for n,h in prev.items()if h!=now[n]]
        result["historicalDiagnostic"]={"prior":508,"current":546,"exactUnchanged":508-len(change),"new":38,"changed":change,"qualification":"Historical image SHA comparison is diagnostic only. All current independent semantic/physical native and SDK raw controls are mandatory."}
        result["pass"]=True;result["qualification"]="Actual fresh installed software browser gates, real WebGPU TAA and SSR authored reach/native uniform submission with independent red and blue sensitivity; independent GL2 no advanced pass, CPU VideoFrame Window/worker+consumer declarations distinct. No physical GPU, arbitrary scene parity, froxel visual, performance, Safari or BFCache claim."
        return result
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("repo","workflow","archive","fresh","provider"):p.add_argument(key,type=Path)
    try:print(json.dumps(audit(p.parse_args()),indent=2))
    except Exception as ex:print(json.dumps({"pass":False,"error":str(ex)or type(ex).__name__},indent=2));raise
