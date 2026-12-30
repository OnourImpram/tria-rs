#!/usr/bin/env python3
"""Exact original failed shared Web lineage and new effective V2 current actual join."""
import hashlib,json,re,sys
from pathlib import Path
ROOT=Path.cwd().resolve()
sys.path.insert(0,str(ROOT/"scripts/r98-sdk-world-matrix-corrected"))
from common import *
D=ROOT/"scripts/r98-sdk-web-v2";R=ROOT/"scripts/r98-corrected-web-v2-root";E=ROOT/"dist/r98-combined-fresh-web"
V1="c494914baf779bc9f510e21901bc61f802ff46aa";V1T="348f933acc0bc55ebf841853aeaacf1448081d6f"
N="5fee9f68b38a902ae0ed2933a1c351d7836522eb";NT="bb8a84331cca8269332ab41798222d20caa60cdb"
V2="ea13f2516943b372baedbef400cb3f3dc65e4cbe";V2T="7acc586a406d7b101abb405acfe15d85470ab950"
TARGET="crates/tria-wgpu/tests/r98_gpu_world_clip_support/mod.rs"
BEFORE=dict(bytes=57750,sha256="30e6ad1303137c39a9a967f166e2c374af2b1ebfc4f2b27b93c6dc41759c5152")
AFTER=dict(bytes=57868,sha256="7114ef25f7ffcda4fc470d0f7d68b6092ee35e2128c4d2e5e60e177963e64cfc")
INSERT=b'    assert_eq!(\n        qs[0].any,\n        matches!(name, "quadrant-any" | "disjoint-any" | "six-any-neutral")\n    );\n'
ANCHOR=b'    let (f, qs) = chart(name, false);\n'
ORIGINAL_FAILURE=dict(bytes=3609,sha256="d686cfb902b8070ea69bf6196123849c52c64b8544edb78e55fa5d8802e50686")
SDK_NATIVE=dict(bytes=27826,sha256="5da3e64c3c11638692a46dfb29d8ecc147f7fbcadd141ea8dd756e188b3db44f")
def current(pre):
    p,sp=source(ROOT,pre)
    need(sp["normalized"]==V2 and sp["normalizedTree"]==V2T and p["chain"][:2]==[[V2,V2T],[N,NT]]and parents(ROOT,V2)==[N]and parents(ROOT,V1)==[N]and git(ROOT,"rev-parse",V1+"^{tree}").decode().strip()==V1T,"exact V1 helper sibling and V2 effective ancestry")
    need(git(ROOT,"diff","--name-only","--no-renames",N,V2).decode().splitlines()==[TARGET],"sole approved test fixture change")
    a,b=direct(ROOT,N,TARGET),direct(ROOT,V2,TARGET);need(M(a)==BEFORE and M(b)==AFTER and len(INSERT)==118 and a.count(ANCHOR)==1 and a.replace(ANCHOR,ANCHOR+INSERT,1)==b and b.count(ANCHOR+INSERT)==1 and b.replace(ANCHOR+INSERT,ANCHOR,1)==a,"exact observed lint-only typed assertion, no product change")
    sn=ROOTDIR+"/source-pins.json";wn="scripts/r98-fresh-host/source-pins.json"
    prev=load(direct(ROOT,V1,sn));old_web=load(direct(ROOT,V1,wn));curweb=rd(ROOT/wn)
    restored={**p,"chain":p["chain"][1:],"retainedCurrent":{**p["retainedCurrent"],TARGET:BEFORE}}
    need(restored==prev and p["retainedCurrent"][TARGET]==AFTER and len(p["retainedCurrent"])==698,"sole current SDK bound source delta and appended exact ancestry; all other source/old proof pins literal")
    old_snap=old_web["web"];new_snap=curweb["web"]
    need((ROOT/wn).read_bytes()==direct(ROOT,V1,wn)==direct(ROOT,"HEAD",wn) and curweb==old_web and new_snap==old_snap and len(new_snap["files"])==425 and new_snap["sha256"]=="5987e78203769ce966575525eacf27c9dfe902c8e81c941ca829d83c2c4db519" and TARGET not in new_snap["files"],"all425 actual compiler inputs and complete V1 Web source-pin bytes unchanged; fixture outside actual compiler closure")
    for n in [ROOTDIR+"/"+x for x in ("common.py","run-web.py","verify-result.py","old-actual.json","old-source-pins.json","old-prior-r97-main-pins.json")]+["scripts/r98-fresh-host/"+x for x in ("strict.py","scene_join.py","prior_parser.py","prior-r97-main-scope.json")]+list(p["rootEvidence"]):
        need((ROOT/n).read_bytes()==direct(ROOT,V1,n)==direct(ROOT,"HEAD",n),"literal prior V1 helper/old evidence "+n)
    raw=(R/"original-web-failure.json").read_bytes();need(M(raw)==ORIGINAL_FAILURE,"exact independently admitted original full failed Web projection");v=load(raw)
    need(v["run"]==52686842094 and v["job"]==163053904539 and v["artifact"]==18214248757 and v["commit"]==V1 and v["normalized"]==N and v["original"]==dict(log=dict(bytes=151468,sha256="93d25ab247cff80fd4928e21fc44716c15e5bb0a617253e8236c1926a916b3c6"),zip=dict(bytes=3086815,sha256="2c21b4bf9102832b5de3c132786678cab530aba7437a6509383efc17ac32b2a2"))and v["all13Crc"]and v["wholeJobFailed"]and v["originalFailurePreserved"]and v["actualGpuClippyExit"]==101 and v["teeExit"]==0 and not v["newBuildEmissionPackExecuted"]and not v["newWebRuntimeExecuted"]and v["tenPriorTrackedGeneratedBytesLiteral"]and v["literalGpuLogPrintedOnce"] and v["independentOriginalReceipt"]==dict(bytes=3348,sha256="3edf4562f13c2981bc2fff1d3a1f2249dabcb90ad6884b017b1321b2fda6add8") and v["originalArtifactsNeverRereadOrRetriedByV2Host"],"actual earlier whole failure, no old current producer success")
    prefix="dist/r98-combined-fresh-web/"
    need(v["members"]=={**p["generated"],prefix+"gpu-clippy.exit":M(b"101\n"),prefix+"gpu-clippy-tee.exit":M(b"0\n"),prefix+"gpu-clippy.log":dict(bytes=12279,sha256="e380da1e6c3389fae4b7eb1f1c3fe86e54840b3634962b0f56e401fa40675ab1")}and all(M(direct(ROOT,N,n))==meta==M(direct(ROOT,V2,n)) for n,meta in p["generated"].items()),"all original failed partial13 exactly, including ten historical not fresh")
    # No original failed artifact or native runtime is repeated on this runner.
    # Root's independent scope ledger binds native success and its source-only carry.
    a=rd(R/"original-successful-scopes.json");x=a["scopes"]["sdk"];need(a["schema"]=="tria-r98-original-corrected-successful-scopes-public-v1" and x["job"]==163054155979 and x["artifact"]==18214024866 and x["independentReceipt"]==SDK_NATIVE and x["admitted"] is True,"exact root-admitted actual V1 SDK native scoped carry")
    return dict(allExact=True,originalCorrectedSharedWebV1FailureRetained=True,originalFailureProjection=ORIGINAL_FAILURE,originalWebArchive=v["original"]["zip"],originalWebLog=v["original"]["log"],originalArtifact=v["artifact"],originalRun=v["run"],originalJob=v["job"],originalGpuClippyExit=101,originalGpuClippyTeeExit=0,originalAll13CRCExact=True,originalTenInheritedNotFresh=True,noOriginalFailedArchiveReread=True,oldCorrectedSdkNativeActualRetained=True,sdkNativeIndependent=SDK_NATIVE,nativeRuntimeNotRepeated=True,noCompiledBinaryEquivalenceClaim=True,originalV1=V1,originalNormalized=N,effective=V2,effectiveTree=V2T,soleFixtureDelta=dict(path=TARGET,before=BEFORE,after=AFTER,assertionBytes=len(INSERT),inverseExact=True),allOtherSdkBoundSourcePinsLiteral=True,all425WebCompilerInputsLiteral=True,fixtureOutsideActualWebCompilerClosure=True,previousWebInputSha256=old_snap["sha256"],effectiveWebInputSha256=new_snap["sha256"])
def post():
    first=current(False);need(rd(E/"original-v1-failure-retained.json")==first,"literal already recorded original V1 failure and effective source")
    j=rd(E/"strict-receipt.json");need(j["allExact"]and j["source"]==V2 and j["tree"]==V2T and j["inputCount"]==425 and j["outputCount"]==11 and [j[k]for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","packageMembers","witnesses")]==[963,595,78,68,70,80]and j["oneNewFreshWebBuild"]and j["oneNewCanonicalPack"]and j["oneCurrentSourceRuntime"]and j["newGpuStrictRun"]and j["newStandaloneStrictRun"]and j["all80Witnesses"]and j["all68Strict"]and j["all64PriorRawGroups"] and j["allNineLearningLessons"],"actual new full V2 producer and both scopes")
    for n,v in j["generated"].items():need(M((ROOT/n).read_bytes())==v!=M(direct(ROOT,N,n)),"fresh V2 generated not prior failed ZIP bytes "+n)
    need(len(j["generated"])==10 and M((E/"world-matrix/world-matrix-join.json").read_bytes())==j["worldOwner"] and M((E/"scene-selection/scene-selection-join.json").read_bytes())==j["sceneOwner"],"actual two exact current owner joins")
    asset=rd(E/"scene-selection/source-pin.json");after=rd(E/"scene-selection/source-after.json");need(asset==after and asset["oldCorrectedNativeActualRetained"]is True and asset["originalSharedWebFailureRetained"]is True and asset["effectiveFixtureOnlyExact"]is True and (asset["effective"],asset["effectiveTree"],asset["normalized"],asset["normalizedTree"])==(V2,V2T,N,NT) and asset["originalSharedWebFailure"]==ORIGINAL_FAILURE,"current asset V2 scope no rerun and exact source carry")
    return dict(allExact=True,original=first,currentStrict=M((E/"strict-receipt.json").read_bytes()),currentSource=M((ROOT/ROOTDIR/"source-pins.json").read_bytes()),currentWebSource=M((ROOT/"scripts/r98-fresh-host/source-pins.json").read_bytes()),currentSceneSource=M((E/"scene-selection/source-pin.json").read_bytes()),newSdkNativeRuntime=False,newAssetNativeRuntime=False,newFreshWebBuild=True,newCanonicalPack=True,actualSource=963,actualInstalled=595,all10Fresh=True)
def main():
    m=sys.argv[1]
    if m=="pre":
        v=current(True);E.mkdir(parents=True,exist_ok=True);x=E/"original-v1-failure-retained.json";need(not x.exists(),"new V2 preflight");dump(x,v)
    elif m=="post":
        v=post();x=E/"web-v2-join.json";need(not x.exists(),"new V2 actual join");dump(x,v)
    elif m=="hard":
        v=post();need(v==rd(E/"web-v2-join.json"),"actual immutable current V2 join after upload");print(json.dumps(dict(allExact=True,originalFailureRetained=True,effective=V2,currentWebV2Actual=True),sort_keys=True))
    else:raise ValueError("pre/post/hard")
if __name__=="__main__":main()
