#!/usr/bin/env python3
"""V3 exact source-only carry of the original actual V2 GPU strict and two failed Web jobs."""
import hashlib,json,re,sys,tomllib,subprocess
from pathlib import Path
ROOT=Path.cwd().resolve()
sys.path.insert(0,str(ROOT/"scripts/r98-sdk-world-matrix-corrected"))
from common import *
D=ROOT/"scripts/r98-sdk-web-v3";R=ROOT/"scripts/r98-corrected-web-v3-root";E=ROOT/"dist/r98-combined-fresh-web"
V1="c494914baf779bc9f510e21901bc61f802ff46aa";V1T="348f933acc0bc55ebf841853aeaacf1448081d6f"
N="5fee9f68b38a902ae0ed2933a1c351d7836522eb";NT="bb8a84331cca8269332ab41798222d20caa60cdb"
V2="ea13f2516943b372baedbef400cb3f3dc65e4cbe";V2T="7acc586a406d7b101abb405acfe15d85470ab950"
H2="177f4b123f662c092e74b88e6b143f8d6b0eb095";H2T="f432df1b53fd99b89557f15ca71d9dd38dfcf48d"
V3="f836f063099a330e0236749549405bcdfc6973eb";V3T="28fcbba41457500a2b3c17ca623666917948ce87"
TARGET="crates/tria-wasm/src/models/r98_scene_selection_tests.rs"
BEFORE=dict(bytes=6515,sha256="384c8f44006924a0f8f27aa98cffae9b5d325849492d5d3175f8d6e3581bd3d5")
AFTER=dict(bytes=6545,sha256="df1907412637d0ed2845395e9218260dc419c26f6dc3bdc660ff356795ab1110")
OLD=b'    let _: fn(&mut TriaEngine, &[u8], &Files, &str, bool, u32) -> Result<u32> =\n        TriaEngine::load_glb_scene;\n'
NEW=b'    type LoadGlbScene = fn(&mut TriaEngine, &[u8], &Files, &str, bool, u32) -> Result<u32>;\n    let _: LoadGlbScene = TriaEngine::load_glb_scene;\n'
F1=dict(bytes=3609,sha256="d686cfb902b8070ea69bf6196123849c52c64b8544edb78e55fa5d8802e50686")
F2=dict(bytes=7925,sha256="cd4db519f3f3848d20c22d6fcc0ad38ed3c68d1520f9eaa82cc89c47b71c7d5d")
GPU_LOG=dict(bytes=11697,sha256="b421c6efa2f524cb148a66b42f8fc40f02f2f3a2a96ba40b0f4363a41248eeab")
SDK_NATIVE=dict(bytes=27826,sha256="5da3e64c3c11638692a46dfb29d8ecc147f7fbcadd141ea8dd756e188b3db44f")
def gpu_closure(r):
    names=set(git(r,"ls-files","-z").decode().split("\0")[:-1]);inh=tomllib.loads((r/"Cargo.toml").read_text()).get("workspace",{}).get("dependencies",{});pending=[r/"crates/tria-wgpu/Cargo.toml"];found=set();edges={}
    def tables(d):
        for k in ("dependencies","dev-dependencies","build-dependencies"):yield d.get(k,{})
        for v in d.get("target",{}).values():
            for k in ("dependencies","dev-dependencies","build-dependencies"):yield v.get(k,{})
    while pending:
        p=pending.pop().resolve();n=p.relative_to(r).as_posix()
        if n in found:continue
        found.add(n);edges[n]=[];d=tomllib.loads(p.read_text())
        need(d.get("package",{}).get("build") in (None,False)and not (p.parent/"build.rs").exists(),"no local build script can read unrelated fixture "+n)
        for t in tables(d):
            for k,v in t.items():
                if not isinstance(v,dict):continue
                base=p.parent
                if v.get("workspace"):v=inh[k];base=r
                if isinstance(v,dict)and "path"in v:
                    nxt=(base/v["path"]/"Cargo.toml").resolve();edges[n].append(nxt.relative_to(r).as_posix());pending.append(nxt)
    need(len(found)==18 and "crates/tria-wasm/Cargo.toml"not in found and "crates/tria-wgpu/Cargo.toml"in found,"exact conservative local path graph, no tria-wasm")
    w=tomllib.loads((r/"crates/tria-wgpu/Cargo.toml").read_text());need(w["workspace"]=={"resolver":"3"},"GPU own standalone workspace")
    dirs=[str(Path(n).parent)+"/"for n in found]
    files={n for n in names if any(n.startswith(p)for p in dirs)}|{n for n in names if n in ("Cargo.toml","Cargo.lock","rust-toolchain.toml",".gitattributes","AGENTS.md","LICENSE-APACHE","LICENSE-MIT")or ".cargo/"in n and(n.endswith("/config")or n.endswith("/config.toml"))}
    external=set();todo={n for n in files if n.endswith(".rs")};seen=set()
    while todo:
        n=todo.pop()
        if n in seen:continue
        seen.add(n);s=(r/n).read_text()
        allinc=list(re.finditer(r'\binclude(?:_bytes|_str)?!\s*\(\s*',s));literal=list(re.finditer(r'\binclude(?:_bytes|_str)?!\s*\(\s*"([^"\n]+)"',s))
        need(len(allinc)==len(literal),"no unbound nonliteral include "+n)
        for v in [m[1]for m in literal]+re.findall(r'#\s*\[\s*path\s*=\s*"([^"\n]+)"\s*\]',s):
            q=((r/n).parent/v).resolve();k=q.relative_to(r).as_posix();need(k in names and q.is_file()and not q.is_symlink(),"tracked literal source include/path "+k)
            external.add(k)
            if k.endswith(".rs"):todo.add(k)
    files|=external;need({n for n in external if not any(n.startswith(d)for d in dirs)}=={"AGENTS.md","docs/scene.schema.json"}and len(files)==995 and not any(n.startswith("crates/tria-wasm/")for n in files),"complete conservative local source closure excludes target")
    rows={n:H((r/n).read_bytes())for n in sorted(files)}
    need(H(C(rows))=="4a14841b9c48d6542264324812f9c0c5010315b3c57435271f6d03ef412f446d","exact V2 GPU closure")
    return dict(manifests=sorted(found),localEdges={n:sorted(v)for n,v in sorted(edges.items())},count=len(rows),sourceSha256=H(C(rows)),files=rows,allLiteralIncludes=True,noBuildScripts=True,cartesianConservativeAllTargetPackageSources=True,externalLiteralPaths=sorted(n for n in external if not any(n.startswith(d)for d in dirs)),targetExcluded="crates/tria-wasm/src/models/r98_scene_selection_tests.rs")

def current(pre):
    p,sp=source(ROOT,pre)
    need(sp["normalized"]==V3 and sp["normalizedTree"]==V3T and p["chain"][:3]==[[V3,V3T],[V2,V2T],[N,NT]]and parents(ROOT,V3)==[V2]and parents(ROOT,H2)==[V2]and parents(ROOT,V1)==[N]and git(ROOT,"rev-parse",H2+"^{tree}").decode().strip()==H2T and git(ROOT,"rev-parse",V1+"^{tree}").decode().strip()==V1T,"exact original V1/V2 helper siblings and effective V3 ancestry")
    need(git(ROOT,"diff","--name-only","--no-renames",V2,V3).decode().splitlines()==[TARGET],"sole approved frozen test alias path")
    a,b=direct(ROOT,V2,TARGET),direct(ROOT,V3,TARGET);need(M(a)==BEFORE and M(b)==AFTER and a.count(OLD)==b.count(NEW)==1 and a.replace(OLD,NEW,1)==b and b.replace(NEW,OLD,1)==a and len(b)-len(a)==30,"exact fn pointer type alias forward/inverse, unchanged typed assignment")
    sn=ROOTDIR+"/source-pins.json";wn="scripts/r98-fresh-host/source-pins.json";old=load(direct(ROOT,H2,sn));oldw=load(direct(ROOT,H2,wn));curw=rd(ROOT/wn)
    need({**p,"chain":p["chain"][1:],"retainedCurrent":{**p["retainedCurrent"],TARGET:BEFORE}}==old and p["retainedCurrent"][TARGET]==AFTER and len(p["retainedCurrent"])==698,"sole V3 SDK bound source row and added effective parent; all previous rows literal")
    os,cs=oldw["web"],curw["web"]
    need({**curw,"web":os}==oldw and len(cs["files"])==len(os["files"])==425 and {**cs["files"],TARGET:BEFORE["sha256"]}==os["files"] and cs["files"][TARGET]==AFTER["sha256"]and H(C(cs["files"]))==cs["sha256"]=="0c706903e7b581ffb9369ae75b98eb58a63619334458e584f27dd5cae8836de1"and os["sha256"]=="5987e78203769ce966575525eacf27c9dfe902c8e81c941ca829d83c2c4db519","sole actual Web compiler alias row, same previous425 closure and package/witness pins")
    for n in [ROOTDIR+"/"+x for x in ("common.py","run-web.py","verify-result.py","old-actual.json","old-source-pins.json","old-prior-r97-main-pins.json")]+["scripts/r98-fresh-host/"+x for x in ("strict.py","scene_join.py","prior_parser.py","prior-r97-main-scope.json")]+list(p["rootEvidence"])+["scripts/r98-sdk-web-v2/proof.py","scripts/r98-corrected-web-v2-root/verify.sh","scripts/r98-corrected-web-v2-root/original-web-failure.json","scripts/r98-corrected-web-v2-root/original-successful-scopes.json"]:
        need((ROOT/n).read_bytes()==direct(ROOT,H2,n)==direct(ROOT,"HEAD",n),"literal previous V1/V2 helper and evidence "+n)
    f1=ROOT/"scripts/r98-corrected-web-v2-root/original-web-failure.json";f2=R/"original-web-v2-failure.json";raw=(R/"gpu-v2-clippy.log").read_bytes()
    need(M(f1.read_bytes())==F1 and M(f2.read_bytes())==F2 and M(raw)==GPU_LOG,"exact original failed V1 and V2 independent public projections and raw V2 successful GPU stdout")
    one,two=rd(f1),rd(f2)
    need(one["wholeJobFailed"] and one["all13Crc"]and one["actualGpuClippyExit"]==101 and not one["newBuildEmissionPackExecuted"]and one["tenPriorTrackedGeneratedBytesLiteral"],"original V1 actual whole failure, no fresh outputs")
    need(two["schema"]=="tria-r98-original-corrected-web-v2-failure-public-v1" and (two["run"],two["job"],two["artifact"],two["helper"],two["helperTree"],two["effective"],two["effectiveTree"])==(52689803519,163063600885,18214434381,H2,H2T,V2,V2T)and two["original"]==dict(log=dict(bytes=156059,sha256="bf31965ef2afc95432f74fab244ad1706b0991118553edad326baab353a28c59"),zip=dict(bytes=3090337,sha256="be806e1f92545c33eccd20358481223eb7d2976c005219b66855cac080e125b1")) and two["all20Crc"]and two["wholeJobFailed"]and two["originalV2PartialMustRemainFailed"]and two["originalV1PartialSeparatelyPreserved"]and two["actualGpuClippyExit"]==two["gpuTeeExit"]==0 and two["actualGpuClippyFinished"] and two["actualStandaloneFmtExit"]==two["standaloneFmtTeeExit"]==0 and two["actualStandaloneClippyExit"]==101 and two["standaloneClippyTeeExit"]==0 and not two["newBuildEmissionPackExecuted"]and not two["newWebRuntimeExecuted"]and two["tenPriorTrackedGeneratedBytesLiteral"]and two["literalGpuAndStandaloneLogsPrintedOnce"],"original V2 actual GPU completed, standalone fmt completed, Clippy failed, no fresh Web")
    prefix="dist/r98-combined-fresh-web/"
    need(len(two["members"])==20 and {n:v for n,v in two["members"].items()if n.startswith("packages/tria-web/wasm/")}==p["generated"] and all(M(direct(ROOT,V3,n))==v==M(direct(ROOT,V2,n)) for n,v in p["generated"].items())and two["members"][prefix+"gpu-clippy.log"]==GPU_LOG and two["members"][prefix+"gpu-clippy.exit"]==two["members"][prefix+"gpu-clippy-tee.exit"]==M(b"0\n") and two["members"][prefix+"standalone-fmt.log"]==M(b"")and two["members"][prefix+"standalone-clippy.exit"]==M(b"101\n"),"prior V2 exact inherited10 and actual raw outcomes")
    carry=two["v2GpuStrictActualCarryOnly"]
    need(carry["source"]==V2 and carry["tree"]==V2T and carry["allTargetPackageClosureCount"]==994 and carry["allTargetPackageClosureSha256"]=="e8a2fc31ef8e27264fe7d6b154d844a23ba9a1e6f86bd0c5012a5dfba7218b50" and carry["pathDependencyManifests"]==18 and carry["rawGpuClippyLog"]==GPU_LOG and carry["clippyExit"]==carry["teeExit"]==0 and carry["noNewGpuRunClaim"] and carry["noPriorBinaryEquivalenceClaim"],"exact root independently admitted prior GPU all-target closure and completed raw run")
    gpu=gpu_closure(ROOT);need(TARGET not in gpu["files"],"sole V3 alias is outside the conservative unchanged995 GPU dependency package/include scope")
    need(all(H(direct(ROOT,V2,n))==v and H(direct(ROOT,V3,n))==v for n,v in gpu["files"].items()),"all995 independent conservative GPU closure source rows literal; no new GPU run")
    ledger=rd(ROOT/"scripts/r98-corrected-web-v2-root/original-successful-scopes.json");x=ledger["scopes"]["sdk"];need(x["admitted"]and (x["job"],x["artifact"],x["independentReceipt"])==(163054155979,18214024866,SDK_NATIVE),"original scoped current native success retained; no native repeat")
    return dict(allExact=True,originalV1FailureProjection=F1,originalV2FailureProjection=F2,originalV1WholeFailureRetained=True,originalV2WholeFailureRetained=True,originalV2All20CRC=True,originalV2TenInheritedNotFresh=True,originalV2=two["original"],originalV2Run=two["run"],originalV2Job=two["job"],originalV2Artifact=two["artifact"],originalStandaloneFmtSucceeded=True,originalStandaloneClippyFailed=True,noOriginalArchiveReread=True,noOldNativeRuntimeRepeated=True,oldSdkNativeIndependent=SDK_NATIVE,effective=V3,effectiveTree=V3T,previousEffective=V2,previousEffectiveTree=V2T,ancestorNormalized=N,soleFixtureDelta=dict(path=TARGET,before=BEFORE,after=AFTER,inverseExact=True),previousWebInputSha256=os["sha256"],currentWebInputSha256=cs["sha256"],currentWebInputs=425,oldGpuStrictCompleted=True,oldGpuStrictRootClosure=carry,independentConservativeGpuClosure=dict(count=gpu["count"],sha256=gpu["sourceSha256"],all995Literal=True),newGpuStrictRun=False,noCompiledBinaryEquivalenceClaim=True)
def carry_receipt():
    origin=current(False);need(rd(E/"original-v1-v2-failures-retained.json")==origin,"exact earlier V3 source/failure preflight")
    q={"prior-v2-gpu-clippy.log":(R/"gpu-v2-clippy.log").read_bytes(),"prior-v2-gpu-clippy.exit":b"0\n","prior-v2-gpu-clippy-tee.exit":b"0\n"}
    need(M(q["prior-v2-gpu-clippy.log"])==GPU_LOG,"literal archived successful original GPU strict log")
    need(not any((E/n).exists()for n in ("gpu-clippy.log","gpu-clippy.exit","gpu-clippy-tee.exit")),"no fake current GPU process outputs")
    return dict(allExact=True,actualOriginalRun=52689803519,actualOriginalJob=163063600885,actualOriginalArtifact=18214434381,originalFailure=F2,actualOriginalGpuClippyProcessExit=0,actualOriginalGpuClippyTeeExit=0,completeOriginalGpuLog=GPU_LOG,priorGpuSource=V2,currentEffective=V3,rootConservativeClosure=origin["oldGpuStrictRootClosure"],independentConservativeClosure=origin["independentConservativeGpuClosure"],unchangedGpuStrictInputClosure=True,priorActualGpuStrictCarry=True,newGpuStrictRun=False,noOriginalProviderReread=True,raw={n:M(b)for n,b in q.items()}),q
def check_carry():
    v,q=carry_receipt();need(rd(E/"prior-v2-gpu-strict-carry.json")==v and all((E/n).read_bytes()==b for n,b in q.items()),"actual archived prior GPU raw and exact source carry, no current GPU runtime");return v
def post():
    origin=current(False);need(rd(E/"original-v1-v2-failures-retained.json")==origin,"exact original two failed jobs retained")
    carry=check_carry();j=rd(E/"strict-receipt.json")
    need(j["allExact"] and j["source"]==V3 and j["tree"]==V3T and j["inputCount"]==425 and j["outputCount"]==11 and [j[k]for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","packageMembers","witnesses")]==[963,595,78,68,70,80]and j["oneNewFreshWebBuild"]and j["oneNewCanonicalPack"]and j["oneCurrentSourceRuntime"]and j["newGpuStrictRun"]is False and j["priorActualGpuStrictCarry"]is True and j["newStandaloneStrictRun"]and j["all80Witnesses"]and j["all68Strict"]and j["all64PriorRawGroups"]and j["allNineLearningLessons"],"actual new full V3 producer and explicit prior original GPU strict carry")
    need(len(j["generated"])==10 and all(M((ROOT/n).read_bytes())==v!=M(direct(ROOT,N,n))for n,v in j["generated"].items()),"all10 genuine fresh outputs, never old inherited failed V1/V2")
    need(M((E/"world-matrix/world-matrix-join.json").read_bytes())==j["worldOwner"]and M((E/"scene-selection/scene-selection-join.json").read_bytes())==j["sceneOwner"],"same actual current owner joins")
    a=rd(E/"scene-selection/source-pin.json");need(a==rd(E/"scene-selection/source-after.json")and a["oldCorrectedNativeActualRetained"]is True and a["originalSharedWebFailureRetained"]is True and a["originalSharedWebV2FailureRetained"]is True and a["effectiveFixtureOnlyExact"]is True and a["originalNativeAliasSemanticCarryOnly"]is True and a["noGpuStrictRerunByAsset"]is True and (a["effective"],a["effectiveTree"],a["previousEffective"],a["previousEffectiveTree"],a["normalized"],a["normalizedTree"])==(V3,V3T,V2,V2T,N,NT) and a["originalSharedWebFailure"]==F1 and a["originalSharedWebV2Failure"]==F2,"exact current asset scoped source carry with both original failures")
    return dict(allExact=True,original=origin,actualPriorGpuCarryRecord=M((E/"prior-v2-gpu-strict-carry.json").read_bytes()),currentStrict=M((E/"strict-receipt.json").read_bytes()),currentSceneSource=M((E/"scene-selection/source-pin.json").read_bytes()),newGpuStrictRun=False,priorActualGpuStrictCarry=True,newSdkNativeRuntime=False,newAssetNativeRuntime=False,newFreshWebBuild=True,newCanonicalPack=True,actualSource=963,actualInstalled=595,all10Fresh=True)
def main():
    m=sys.argv[1]
    if m=="pre":
        v=current(True);E.mkdir(parents=True,exist_ok=True);p=E/"original-v1-v2-failures-retained.json";need(not p.exists(),"new V3 source pre proof");dump(p,v)
    elif m=="carry":
        v,q=carry_receipt()
        for n,b in q.items():
            p=E/n;need(not p.exists(),"new explicitly historical GPU raw copy");p.write_bytes(b)
        p=E/"prior-v2-gpu-strict-carry.json";need(not p.exists(),"new carry receipt");dump(p,v)
    elif m=="post":
        v=post();p=E/"web-v3-join.json";need(not p.exists(),"new current V3 actual join");dump(p,v)
    elif m=="hard":need(post()==rd(E/"web-v3-join.json"),"exact V3 join after upload");print(json.dumps(dict(allExact=True,newGpuStrictRun=False,priorActualGpuStrictCarry=True,currentWebV3Actual=True),sort_keys=True))
    else:raise ValueError("pre/carry/post/hard")
if __name__=="__main__":main()
