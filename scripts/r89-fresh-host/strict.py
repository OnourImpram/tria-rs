#!/usr/bin/env python3
"""Exact R89 fresh Web build and canonical npm/SDK evidence join; not a producer."""
import base64,hashlib,json,os,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
ROOT=Path.cwd().resolve()
OUT=ROOT/"dist/r89-combined-fresh-web"
WASM=ROOT/"packages/tria-web/wasm"
HERE=ROOT/"scripts/r89-fresh-host"
BASE="6ed7ff8397fcfb49ac061867947e83d28545a8fa"
BT="44542958b40ee8b7e568b28ce1d5b079bb2ef201"
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def unique(xs):
    d={}
    for k,v in xs:need(k not in d,"duplicate key "+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def rd(p):return load(p.read_bytes())
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT)
def direct(rev,n):return git("show",rev+":"+n)
def sha_file(p):return H(p.read_bytes())
def safe(n):
    p=PurePosixPath(n);need(p.as_posix()==n and not p.is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")),"unsafe member "+n)
def prior():
    p=rd(HERE/"prior-actual.json");raw=base64.b64decode(p["oldStrictBase64"],validate=True);s=load(raw);o=p["origin"]
    scoped=(HERE/"prior-r88-scoped-independent.json").read_bytes();mainraw=(HERE/"prior-r88-main-sdk-independent.json").read_bytes()
    need(M(scoped)==p["priorIndependentScopedReceipt"]==dict(bytes=302810,sha256="aee30bf3ee55029ddf5c7a14e3d90f60b6f71380e41cadaaa0872f6b3bfdd15f")and M(mainraw)==p["priorIndependentMainReceipt"]==dict(bytes=38326,sha256="989338c613ded341e31172cf9238565c134f6667777c2b11d308fb6b0d863fa3"),"exact prior independent R88 actual scoped and main receipts")
    f=load(scoped);m=load(mainraw)
    need(p["origin"]==dict(run=52380384382,job=162019092195,artifact=18085799038,wholeProviderConclusion="success",scopedProducerConclusion="success",original=dict(bytes=6391321,sha256="2792fca5d74e8e0a0918539902f1ba0def765d4fc1a61020f3eb4ce68cf1762b"),acceptedMainQualityRun=52392274954,acceptedMainLinuxJob=162059560062,acceptedMain=BASE,acceptedMainTree=BT,priorV1FailureRetained=True),"exact prior producer and accepted main identities")
    need(f["allExact"] and f["providerConclusion"]=="success" and f["newActualFreshWebCompile"]and f["newActualCanonicalPack"]and f["newActualSdkRuntime"]and f["noInheritedOnlyClaim"] and f["source"]["checkout"]=="e730d5e45d99a60186b8f70cfd82ab6a6f533410"and f["source"]["tree"]=="fac7ad81110c16cb6f2b09990f59e22b2d55e720"and f["original"]==o["original"],"actual successful prior genuine V2 producer")
    v1=f["priorV1Failure"];need(v1["providerConclusion"]=="failure"and v1["allExact"]and v1["all10InheritedOnlyExact"]and v1["allThreeMandatoryHardJoinsFailed"]and all(v1[k]is False for k in ("newCanonicalPackExecuted","newSdkRuntimeExecuted","newStudioCompileExecuted","newStudioObservationExecuted","newTypeScriptEmissionExecuted","newWebCompileExecuted")),"retain prior V1 genuine failure and no producer")
    need(m["allExact"]and m["mode"]=="main"and [m[k]for k in ("source","tree","run","job")]==[BASE,BT,52392274954,162059560062]and m["actualFreshIndependentReceipt"]==M(scoped)and m["pr56Comparison"]["distinctMainActual"]and m["pr56Comparison"]["sameCanonicalArchiveAndReport"]and m["all70Exact"]and m["all30Exact"]and m["all61WitnessesExact"],"distinct accepted prior main")
    need(M(raw)==p["priorActualStrict"]==f["strictReceipt"]==dict(bytes=7077,sha256="80c0d2e9e57ffe79e5e7facd926f83ca1caf239da0bb3010e209c024197096e8")and s==f["globalStrict"]and s["allExact"]and s["all61Witnesses"]and s["allNinePriorLessonSemanticsExact"]and s["newFreshWebCompile"]and s["priorR88FreshWebV1FailureRetained"]and s["priorR88FreshWebV1NoProducerExecuted"],"exact R88 prior strict raw truth")
    need([s[k]for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","packageMembers")]==[813,445,59,51,70]and len(p["priorWitnesses"])==61 and len(p["retainedRawMarkers"])==47 and len(p["lessons"])==9 and p["retainedRawMarkers"]==f["markerGroups"]==m["markerGroups"] and p["lessons"]==f["lessons"]and m["lessons"]==s["lessons"] and p["priorTapCounts"]==[x["tests"]for x in f["installedTap"]]and p["archive"]==f["archive"]==m["canonicalArchive"]and p["report"]==f["report"]==m["canonicalReport"]and p["emission"]==f["emission"]==m["canonicalEmission"],"exact prior raw, counts, archive, emission and lessons")
    need(p["priorGenerated"]==f["generated"]==m["generated"] and all(p["rawExports"][k]["oldCount"]==v["count"] and p["rawExports"][k]["oldSha256"]==v["sha256"] for k,v in f["rawAbi"].items()),"exact prior generated and prior ABI independent pins")
    b=direct(BASE,"packages/tria-web/wasm/BUILD_BINDING.json");need(M(b)==p["priorBinding"]and git("rev-parse",BASE+"^{tree}").decode().strip()==BT,"exact direct prior accepted main")
    old=load(b);ins=old["inputs"]["files"];outs=old["outputs"]
    need(old==f["binding"]and old["mode"]=="fresh_build"and len(ins)==p["priorWebInputCount"]==357 and H(C(sorted(ins)))==p["priorWebInputNamesSha256"]and H(C(ins))==p["priorWebInputSha256"]and len(outs)==11 and H(C(sorted(outs)))==p["priorOutputNamesSha256"],"exact prior 357+11 binding")
    need(all(H(direct(BASE,n))==h for n,h in {**ins,**outs}.items())and direct(BASE,"packages/tria-web/wasm/SOURCES.sha256")=="".join(f"{h}  {n}\n"for n,h in sorted({**ins,**outs}.items())).encode(),"prior direct inputs and full stamp")
    oldfiles={x["path"]:(x["bytes"],x["sha256"])for x in p["packageFiles"]}
    need(len(oldfiles)==70 and {n:dict(bytes=z,sha256=h)for n,(z,h)in oldfiles.items()}==f["packageMemberMap"]and H(C([[n,h]for n,(_,h)in sorted(oldfiles.items())]))==p["inventorySha256"]==s["installedInventorySha256"],"all70 exact independently admitted prior canonical package")
    need(len([n for n in oldfiles if not n.startswith("dist/")])==40 and all(M(direct(BASE,"packages/tria-web/"+n))==dict(bytes=z,sha256=h)for n,(z,h)in oldfiles.items()if not n.startswith("dist/")),"all40 prior direct tracked package members")
    return p,old,oldfiles
def corrected_v1(pins,p):
    v=pins["correctedV1"];raw=(HERE/"prior-r89-fresh-v1-failure.json").read_bytes();nr=(HERE/"prior-r89-native-independent.json").read_bytes()
    need(M(raw)==v["freshWebV1Failure"]==dict(bytes=4210,sha256="776854360acc33d171c6ba8e4c91f6c1419e3214b7b12fd640740e10ef2f40b4")and M(nr)==v["nativeV1Actual"]==dict(bytes=129087,sha256="3dab093b1a10fa72c04df85f8992cb5f47dbb9fa1fc881e8a9b5f2d981e47e53"),"exact independent original failed fresh V1 and successful native V1 receipts")
    f=load(raw);n=load(nr);chain=pins["chain"]
    need(f["allExact"]and f["providerConclusion"]=="failure"and [f[k]for k in ("run","job","artifact","checkout","tree","normalized","normalizedTree")]==[52410332349,162120517625,18097707136,v["priorHelper"],v["priorHelperTree"],v["normalizedV1"],v["normalizedV1Tree"]]and f["original"]==dict(bytes=2919695,sha256="d425b9c48ab4f6f98364211835d586e5ae843cb89b310546682acc5d6c6f14dc")and f["providerLog"]==dict(bytes=178875,sha256="948402527e3f892a78b9f5b29aa28548940b0d0892c1a68d73b173dd69ef7073"),"truthful exact V1 fresh failure provider identity")
    need(f["crc"]==10 and f["all10InheritedOnlyExact"]and f["allMembers"]==p["priorGenerated"] and f["actualExit"]==101 and f["allFiveConsequentialStrictAndHardJoinsFailed"]and f["studioUploadNoArtifact"]and f["noNewProducerExecuted"]and all(f[k]is False for k in ("newWebCompileExecuted","newTypeScriptEmissionExecuted","newSdkRuntimeExecuted","newCanonicalPackExecuted","newStudioCompileExecuted","newStudioObservationExecuted","newFocusedSdkOwnerExecuted","newFocusedPcdOwnerExecuted")),"literal V1 inherited-only/no producer scope")
    need(n["allExact"]and n["providerConclusion"]=="success"and [n[k]for k in ("run","job","artifact")]==[52410332349,162120517145,18096329371]and n["original"]==dict(bytes=24641,sha256="f908e5b34a19f4a431a295266992a2b0ee188ed8c28bde5432429193349c022c")and n["providerLog"]==dict(bytes=97020,sha256="92537722567ff64adfc4a630a84db9d24d4c6b9fa90d9d9b1fba5f83b9965e34")and n["crc"]==34 and n["actualNativeTests"]==16 and n["source"]["head"]==v["priorHelper"]and n["source"]["tree"]==v["priorHelperTree"]and n["source"]["chain"]==chain[2:]and n["historicalPriorWholeFailureRetained"]and n["currentJoin"]["allExact"]and n["currentJoin"]["allFourProfiles"] and n["currentJoin"]["actualTests"]==16 and n["noProviderNoRuntimeVerify"],"retain exact current native V1 success without new runtime")
    need(chain[2]==[v["normalizedV1"],v["normalizedV1Tree"]]and git("rev-parse",v["priorHelper"]+"^{tree}").decode().strip()==v["priorHelperTree"]and git("show","-s","--format=%P",v["priorHelper"]).decode().strip()==v["normalizedV1"],"exact original V1 helper and normalized parent")
    repair=v["fixtureRepair"];name=repair["path"];before=direct(chain[2][0],name);after=direct(chain[1][0],name);removed=repair["removed"].encode()
    need(git("diff","--name-only","--no-renames",chain[2][0],chain[1][0]).decode().splitlines()==[name]and M(before)==repair["before"]==f["diagnosedFixture"]["source"]and M(after)==repair["after"] and f["diagnosedFixture"]["path"]==name and f["diagnosedFixture"]["lines"]==[35,36]and f["diagnosedFixture"]["diagnosticClass"]=="dead_code"and before.count(removed)==1 and len(removed)==80 and after==before.replace(removed,b"",1),"exact source-only dead-code fixture repair")
    need(all(M(direct(v["priorHelper"],n))==h==M(direct(chain[0][0],n)) for n,h in f["allMembers"].items()),"all ten actual old inherited prebuild direct bytes retained")
    return v
def corrected_v2(pins,p):
    v=pins["correctedV2"];raw=(HERE/"prior-r89-fresh-v2-failure.json").read_bytes();gpu_log=(HERE/"prior-r89-gpu-strict-v2.log").read_bytes()
    need(M(raw)==v["freshWebV2Failure"]==dict(bytes=11838,sha256="8169d34075ae47e55c076ebfeed9bf757642698bf2eb458c9a26a97351b53689")and M(gpu_log)==v["gpuStrictV2LogSlice"]==dict(bytes=12503,sha256="24220262587426966ccbbac96e7f174c9ce3e2bca289e7ad0b697d9642d3e7d4"),"exact independently admitted actual failed V2 raw map and derived successful GPU strict log")
    f=load(raw);chain=pins["chain"]
    need(f["allExact"]and f["providerConclusion"]=="failure"and [f[k]for k in ("run","job","artifact","checkout","tree","normalized","normalizedTree")]==[52412225115,162126848402,18100240023,v["priorHelper"],v["priorHelperTree"],v["normalizedV2"],v["normalizedV2Tree"]]and f["original"]==dict(bytes=2937168,sha256="eaf0559212c16932c6c463f678d569961c5a63d2166ed40af32c5cfc3226937c")and f["providerLog"]==dict(bytes=285024,sha256="a791798b4576f7ce391a79567a071981d3047a312ba7b86859d79eb2ba4f6564"),"exact original V2 failed producer and provider log")
    need(f["crc"]==35 and f["all10InheritedOnlyExact"]and len(f["allMembers"])==35 and {n:h for n,h in f["allMembers"].items()if n.startswith("packages/tria-web/wasm/")}==p["priorGenerated"] and f["standaloneFmtActualSuccess"]and [f[k]for k in ("standaloneClippyCommandExit","standaloneClippyTeeExit","standaloneObserverShellExit","standaloneProviderOutcome")]==[101,0,1,"failure"]and f["bothOwnerPartialInconclusiveNotCurrent"]and f["noCurrentWebProducerExecuted"]and all(f[k]is False for k in ("newWebCompileExecuted","newTypeScriptEmissionExecuted","newSdkRuntimeExecuted","newCanonicalPackExecuted","newFocusedSdkOwnerRuntimeExecuted","newFocusedPcdOwnerRuntimeExecuted")),"V2 inherited-only generated and original standalone failure, no current Web producer")
    need(f["gpuStrictActualSuccess"]and f["gpuStrictLogSlice"]==M(gpu_log)and f["studioStrictAllThreeActualSuccess"]and len(f["studioStrictFiles"])==10 and f["studioObservedActualSuccess"] and f["studioSeparateHardJoinSuccess"]and f["studioOriginalArtifact"]==18099156894 and f["studioActualCount"]==500 and f["newStudioCompileExecuted"] and f["newStudioObservationExecuted"] and v["studioV2Actual"]==dict(bytes=195438,sha256="58fad8ed66fce7acee962da1bc2bd329b1b34f527fb22c168ec4281eaa954f28"),"retain genuine prior successful GPU strict/Studio strict and separate actual Studio scope")
    gl=gpu_log.decode().splitlines();need(gl[0]=="##[group]Run cargo clippy --locked --manifest-path crates/tria-wgpu/Cargo.toml --workspace --all-features --all-targets -- -D warnings"and sum(x.startswith("    Finished `dev` profile")for x in gl)==1 and not any(x.startswith("error:")or x.startswith("##[error]")for x in gl),"actual prior V2 GPU strict success decoded group")
    need(chain[1]==[v["normalizedV2"],v["normalizedV2Tree"]]and git("rev-parse",v["priorHelper"]+"^{tree}").decode().strip()==v["priorHelperTree"]and git("show","-s","--format=%P",v["priorHelper"]).decode().strip()==v["normalizedV2"],"exact direct prior V2 sibling helper and normalized ancestor")
    repair=v["fixtureRepair"];name=repair["path"];before=direct(chain[1][0],name);after=direct(chain[0][0],name);removed=repair["removed"].encode()
    need(git("diff","--name-only","--no-renames",chain[1][0],chain[0][0]).decode().splitlines()==[name]and M(before)==repair["before"]==f["diagnosedFixture"]["source"]and M(after)==repair["after"] and f["diagnosedFixture"]["path"]==name and [f["diagnosedFixture"][k]for k in ("line","column","diagnosticClass","inWebCompilerInputs")]==[3,5,"unused_imports",True]and before.splitlines()[2]==removed.rstrip()and before.count(removed)==1 and removed==b"use super::*;\n" and len(removed)==14 and after==before.replace(removed,b"",1),"exact only V3 unused import fixture repair")
    need(all(M(direct(v["priorHelper"],n))==h==M(direct(chain[0][0],n))for n,h in p["priorGenerated"].items()),"all ten actual V2 inherited prebuild bytes direct unchanged")
    return v,f
def reuse_v2(path,pins,p,copy=False):
    v,f=corrected_v2(pins,p);path=path.resolve();need(path.is_dir()and not path.is_relative_to(ROOT),"isolated prior V2 expanded original")
    members={}
    for file in sorted(path.rglob("*")):
        need(not file.is_symlink(),"no prior symlink")
        if file.is_file():
            n=file.relative_to(path).as_posix();safe(n);members[n]=file.read_bytes()
        else:need(file.is_dir(),"regular prior V2 evidence")
    need(len(members)==35 and {n:M(b)for n,b in members.items()}==f["allMembers"],"all35 exact expanded V2 original, no partial replacement")
    prefix="dist/r89-combined-fresh-web/"
    for name,rc in (("standalone-fmt",0),("standalone-clippy",101),("studio-fmt",0),("studio-clippy",0),("studio-wasm-clippy",0)):
        need(members[prefix+name+".exit"]==(str(rc)+"\n").encode() and members[prefix+name+"-tee.exit"]==b"0\n","actual prior V2 exact command/pipeline statuses "+name)
    if copy:OUT.mkdir(parents=True,exist_ok=True)
    for n,h in f["studioStrictFiles"].items():
        old=members[prefix+n];need(M(old)==h,"exact V2 strict Studio raw "+n);dest=OUT/n
        if copy:need(not dest.exists(),"never overwrite current evidence "+n);dest.write_bytes(old)
        else:need(dest.is_file()and not dest.is_symlink()and dest.read_bytes()==old,"literal copied V2 strict Studio raw "+n)
    receipt=dict(schema="tria-r89-fresh-v2-prior-reuse-v1",allExact=True,all35PreviousMembersExact=True,all10InheritedOnlyExact=True,priorWholeFailureRetained=True,priorNoWebProducerExecuted=True,priorNativeV1SuccessRetained=True,priorGpuStrictV2Reused=True,priorStudioStrictV2Reused=True,newGpuStrictExecuted=False,newStudioStrictExecuted=False,priorV2Failure=v["freshWebV2Failure"],priorGpuStrictLogSlice=v["gpuStrictV2LogSlice"],priorStudioStrictFiles=f["studioStrictFiles"],priorGpuInputs=v["gpuInputs"],priorStudioInputs=v["studioInputs"],currentSource=dict(checkout=git("rev-parse","HEAD").decode().strip(),tree=git("rev-parse","HEAD^{tree}").decode().strip(),normalized=pins["chain"][0][0]),prior=dict(run=f["run"],job=f["job"],artifact=f["artifact"],original=f["original"],conclusion=f["providerConclusion"]))
    target=OUT/"prior-v2-reuse.json"
    if copy:need(not target.exists(),"never overwrite previous reuse receipt");target.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    else:need(rd(target)==receipt,"exact current prior reuse receipt")
    return receipt
def source(pre=False):
    p,old,_=prior();pins=rd(HERE/"source-pins.json");chain=pins["chain"]
    need(len(chain)==6 and chain[-1]==[BASE,BT] and chain[-2]==["d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8","a138bd11f7e29c1367d6334f38cf85deaedae2f7"],"exact normalized/preformat/canonical/main")
    v1=corrected_v1(pins,p);v2,f2=corrected_v2(pins,p);normalized,tree=chain[0];need(git("show","-s","--format=%P","HEAD").decode().strip()==normalized,"helper sole normalized parent")
    for i,(c,t)in enumerate(chain):
        need(git("rev-parse",c+"^{tree}").decode().strip()==t,"direct lineage exact tree")
        if i+1<len(chain):need(git("show","-s","--format=%P",c).decode().strip()==chain[i+1][0],"exact direct ancestry")
    if pre:
        need(not git("status","--porcelain","--untracked-files=all"),"exact clean helper before emission")
        for n,v in p["priorGenerated"].items():need(M((ROOT/n).read_bytes())==v==M(direct(BASE,n))==M(direct("HEAD",n)),"exact prior generated before one new compile "+n)
    delta_names=git("diff","--name-only","--no-renames",BASE,normalized).decode().splitlines()
    need(set(delta_names)==set(pins["sourcePins"]),"full exact normalized product delta")
    for n,v in pins["sourcePins"].items():
        b=(ROOT/n).read_bytes();need(M(b)==v and b==direct(normalized,n)==direct("HEAD",n),"exact normalized source "+n)
    oldpins=rd(HERE/"prior-source-pins.json");need(len(oldpins)==p["priorSourcePinsCount"]and all(M(direct(BASE,n))==v for n,v in oldpins.items()),"all exact prior direct source pins")
    need(pins["retainedSourcePins"]=={n:v for n,v in oldpins.items()if n not in pins["sourcePins"]},"all prior unchanged sources retained")
    for n,v in pins["retainedSourcePins"].items():
        b=(ROOT/n).read_bytes();need(M(b)==v and b==direct(BASE,n)==direct(normalized,n)==direct("HEAD",n),"exact retained prior source "+n)
    original=direct(BASE,"scripts/npm_consumer.py");now=(ROOT/"scripts/npm_consumer.py").read_bytes()
    need(M(original)==p["oldConsumer"]and M(now)==pins["sourcePins"]["scripts/npm_consumer.py"],"exact canonical npm sources")
    inverse=now
    for name,fixture,witness in (("visibility_snapshot","r89-visibility-snapshot.types.ts","visibilitySnapshotWitness"),("pcd_export","r89-pcd-export.types.ts","pcdExportWitness")):
        item=(","+json.dumps(fixture)).encode();hooks=f'        package_report["{witness}"]=check_packed_{name}(stage,consumer)\n        package_report["{witness}"]["types"]=packed_types["{fixture}"]\n'.encode()
        marker=("def check_packed_"+name+"(").encode();need(inverse.count(hooks)==inverse.count(marker)==inverse.count(item)==1,"exact one owner canonical function/hooks/types "+name)
        first=inverse.index(marker);match=re.search(rb"(?m)^def ",inverse[first+1:]);need(match is not None,"exact function boundary")
        inverse=(inverse[:first]+inverse[first+1+match.start():]).replace(hooks,b"",1).replace(item,b"",1)
    for name in pins["pcdConsumerHelpers"]:
        marker=("def "+name+"(").encode();need(inverse.count(marker)==1,"exact one PCD transport helper")
        first=inverse.index(marker);match=re.search(rb"(?m)^def ",inverse[first+1:]);need(match is not None,"exact PCD helper following function")
        inverse=inverse[:first]+inverse[first+1+match.start():]
    need(inverse==original,"exact literal inverse of only additive two canonical witnesses and typed fixtures, plus scoped PCD transport")
    sys.path.insert(0,str(ROOT/"scripts"))
    from artifact_inputs import input_snapshot,cargo_inputs
    from package import project
    snap=input_snapshot(ROOT,{n for n,_ in project(rebuilding_web=True)},"web");files=snap["files"]
    need(snap["sha256"]==H(C(files))==pins["web"]["sha256"]and len(files)==pins["web"]["count"]and H(C(sorted(files)))==pins["web"]["namesSha256"],"exact actual normalized Web compiler closure")
    need(all(H(direct(normalized,n))==h==H(direct("HEAD",n))for n,h in files.items()),"all current direct Git inputs")
    oldinputs={n:H(direct(chain[1][0],n))for n in files};repair=v2["fixtureRepair"]["path"]
    need(v1["fixtureRepair"]["path"] not in files and repair in files and [n for n,h in oldinputs.items()if h!=files[n]]==[repair]and H(C(oldinputs))==v2["priorWebInputSha256"]==f2["webCompilerInputSha256"] and all(H(direct(chain[2][0],n))==h for n,h in oldinputs.items()),"exact previous 364 V1/V2 compiler inputs, V3 only one test fixture byte delta")
    names={n for n,_ in project(rebuilding_web=True)}
    studio=input_snapshot(ROOT,names,"studio");need(dict(count=len(studio["files"]),sha256=studio["sha256"])==v2["studioInputs"] and repair not in studio["files"] and all(H(direct(chain[1][0],n))==h==H(direct(chain[0][0],n))for n,h in studio["files"].items()),"all279 prior Studio strict/build inputs exact current")
    gpaths=cargo_inputs(ROOT,names,"crates/tria-wgpu/Cargo.toml",{"Cargo.toml","crates/tria-wgpu/Cargo.lock"});gpaths.update(n for n in names if n.startswith("crates/tria-wgpu/"))
    gpu={n:H((ROOT/n).read_bytes())for n in sorted(gpaths)};need(dict(count=len(gpu),sha256=H(C(gpu)))==v2["gpuInputs"] and repair not in gpu and all(H(direct(chain[1][0],n))==h==H(direct(chain[0][0],n))for n,h in gpu.items()),"all360 prior GPU all-target selected source and target closure literal without Wasm fixture")
    before=old["inputs"]["files"];delta=dict(added=sorted(set(files)-set(before)),removed=sorted(set(before)-set(files)),changed=sorted(n for n in set(files)&set(before)if files[n]!=before[n]))
    need(delta==pins["web"]["delta"],"exact prior/current Web input delta")
    return p,old,pins,snap
def parse_sdk(text,count):
    lines=text.splitlines()
    for k,v in (("tests",count),("suites",0),("pass",count),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        prefix="ℹ "+k+" ";need([s for s in lines if s.startswith(prefix)]==[prefix+str(v)],"source exact outcome "+k)
    need(len(re.findall(r"^[ \t]*✔ ",text,re.M))==count,"all exact source SDK pass rows")
    return lines
def parse_tap(text,counts):
    lines=text.splitlines();need(lines.count("TAP version 13")==len(counts),"exact installed TAP blocks")
    for k in ("tests","pass","suites","fail","cancelled","skipped","todo"):
        expect=counts if k in ("tests","pass") else [0]*len(counts);prefix="# "+k+" "
        need([s for s in lines if s.startswith(prefix)]==[prefix+str(n) for n in expect],"exact installed outcome "+k)
    need([s for s in lines if re.fullmatch(r"1\.\.\d+",s)]==["1.."+str(n) for n in counts] and lines.count("Packed strict declarations passed: Bundler")==lines.count("Packed strict declarations passed: NodeNext")==1,"exact installed TAP plans and both declaration modes")
    return lines
def parse_lessons(text,prior_lessons):
    result=[];dec=json.JSONDecoder();scopes=[x["scope"] for x in prior_lessons]
    for m in re.finditer(r'(?m)^\{\n  "scope": ',text):
        x,_=dec.raw_decode(text[m.start():])
        if x.get("scope") in scopes:result.append(x)
    need([x["scope"] for x in result]==scopes,"exact nine actual canonical lessons")
    return result
def current_emission(pins):
    pkg=ROOT/"packages/tria-web";version=subprocess.check_output(["node",str(pkg/"node_modules/typescript/bin/tsc"),"--version"],cwd=ROOT).decode().strip()
    need(version=="Version 6.0.2","one actual pinned compiler")
    src={}
    for p in sorted((pkg/"src").rglob("*.ts")):
        n=p.relative_to(pkg).as_posix();data=p.read_bytes()
        need(not p.is_symlink() and data==direct("HEAD","packages/tria-web/"+n),"actual direct TS source "+n);src[n]=H(data)
    need(len(src)==10,"exact source TS inventory")
    expected={"dist/"+n.removeprefix("src/").removesuffix(".ts")+suffix for n in src for suffix in (".js",".js.map",".d.ts")}
    paths={p.relative_to(pkg).as_posix() for p in (pkg/"dist").rglob("*") if p.is_file()}
    need(paths==expected and len(paths)==30,"actual emitted30 inventory")
    output={}
    for n in sorted(paths):
        p=pkg/n;need(not p.is_symlink() and p.resolve()==p,"safe emission "+n);output[n]=sha_file(p)
    for n in src:
        stem=n.removeprefix("src/").removesuffix(".ts");m=rd(pkg/("dist/"+stem+".js.map"))
        need(m["file"]==Path(stem).name+".js" and m["sources"]==["../"+n] and (m["mappings"]=="" if stem=="types" else bool(m["mappings"])),"exact emitted source maps")
    need(all(sha_file(pkg/n)==h for n,h in pins["sdkPackage"].items()),"exact current product package source pins")
    return dict(scope="Actual pinned TypeScript source emission before isolated canonical npm pack",compiler=version,sourceHashes=src,outputHashes=output)
def raw_exports(p,stem):
    path=WASM/(stem+"_bg.wasm")
    raw=subprocess.check_output(["node","--input-type=module","-e",'import fs from "node:fs"; const m=new WebAssembly.Module(fs.readFileSync(process.argv[1])); console.log(JSON.stringify(WebAssembly.Module.exports(m)));',str(path)],cwd=ROOT)
    exp=json.loads(raw);pub=sorted([[x["name"],x["kind"]] for x in exp if x["name"].startswith("triaengine_")])
    expected=p["rawExports"][stem];added=expected["added"];old=[x for x in pub if x not in added]
    want=[["triaengine_export_geometry_pcd","function"],["triaengine_node_visibility_snapshot","function"]]
    need(added==want and all(pub.count(x)==1 for x in added) and (len(old),H(C(old)))==(expected["oldCount"],expected["oldSha256"]) and (len(pub),H(C(pub)))==(expected["newCount"],expected["newSha256"]),"exact two additive both CPU/GPU raw exports "+stem)
    d=(WASM/(stem+".d.ts")).read_bytes()
    previous=[b"  geometry_closest_surface_point(id: number, point: Float32Array, max_distance: number, max_triangles: number, matrix: Float32Array): Float64Array;",b"  pick_draw_surface_hits(origin: Float32Array, direction: Float32Array, max_draws: number): Float64Array;",b"  pick_draw_hits(origin: Float32Array, direction: Float32Array, max_draws: number): Float64Array;",b"  camera_view_matrices(region: Uint32Array): Float32Array;",b"  export_geometry_obj(id: number, max_bytes: number): Uint8Array;",b"  set_node_draw_layer_mask_at(id: number, part_index: number, mask: number): void;",b"  set_node_draw_layer_mask(id: number, mask: number): void;",b"  node_draw_layer_masks(id: number): Uint32Array;"]
    # The action route exists only in the asset-capable module.
    previous += [b"  import_pcd(bytes: Uint8Array): number;",b"  node_local_normal_to_world(id: number, normal: Float32Array): Float32Array;",b"  node_world_normal_to_local(id: number, normal: Float32Array): Float32Array;",b"  unproject_point(x: number, y: number, depth: number): Float32Array;"]
    if stem.endswith("_gpu"):
        previous.append(b"  model_authored_camera_snapshot(id: number, max_bytes: number): Uint8Array;")
        previous.append(b"  model_action_snapshot(id: number, max_actions: number): Float64Array;")
    else:need(b"model_authored_camera_snapshot" not in d and b"model_action_snapshot" not in d,"asset model APIs remain absent CPU")
    previous.extend((b"  recompute_geometry_tangents(id: number, max_bytes: number): void;",b"  export_geometry_pcd(id: number, max_bytes: number): Uint8Array;",b"  node_visibility_snapshot(max_visited: number, under?: number | null): Uint32Array;"))
    need(all(d.count(x)==1 for x in previous),"all retained and new exact raw declarations "+stem)
    for suffix in (".js",".d.ts","_bg.wasm.d.ts"):
        b=(WASM/(stem+suffix)).read_bytes();oldb=direct(BASE,"packages/tria-web/wasm/"+stem+suffix)
        for n in (b"export_geometry_pcd",b"node_visibility_snapshot"):need(n in b and n not in oldb,"exact new both-entry binding "+stem+suffix)
        need(b"recompute_geometry_tangents"in b and b"recompute_geometry_tangents"in oldb,"exact retained tangent bridge")
        need((b"model_action_snapshot" in b)==stem.endswith("_gpu")and (b"model_action_snapshot" in oldb)==stem.endswith("_gpu"),"exact retained R87 asset-only model action binding "+stem+suffix)
        need(all(v in b and v in oldb for v in (b"geometry_closest_surface_point",b"pick_draw_surface_hits",b"pick_draw_hits",b"camera_view_matrices",b"export_geometry_obj",b"set_node_draw_layer_mask_at",b"unproject_point",b"node_draw_layer_masks",b"import_pcd",b"node_local_normal_to_world",b"node_world_normal_to_local")),"all retained prior raw bindings "+stem+suffix)
        need((b"model_authored_camera_snapshot" in b)==stem.endswith("_gpu") and (b"model_authored_camera_snapshot" in oldb)==stem.endswith("_gpu"),"retained asset-only camera metadata "+stem+suffix)
    return dict(count=len(pub),sha256=H(C(pub)),added=added)
def pcd_rows(lines,tap):
    # Independently recover only a split healthy PCD marker at the literal
    # reporter boundary. Every raw log is retained and digested separately.
    lead="# "if tap else "";prefix=lead+"R89_PCD_EXPORT_WEB ";limit=65536+len(lead)
    tails=re.compile(r'[0-9a-f]+","glb":"[0-9a-f]+"}')
    rows=[];objects=[];splits=[];i=0
    while i<len(lines):
        line=lines[i]
        if not line.startswith(prefix):
            if line.startswith(lead):need(tails.fullmatch(line[len(lead):]) is None,"orphan PCD continuation")
            i+=1;continue
        x=line[len(prefix):];need(len(x)<=100000,"bounded PCD marker payload")
        if len(line.encode())==limit and '"case":"healthy"' in x:
            need(x.count('"frame":"')==1 and ',"glb":"' not in x,"exact scoped PCD healthy continuation")
            first=x.split('"frame":"',1)[1];need(re.fullmatch(r"[0-9a-f]+",first) and len(first)<61440,"exact partial healthy frame")
            need(i+1<len(lines) and lines[i+1].startswith(lead),"immediate PCD continuation")
            y=lines[i+1][len(lead):];need(len(lines[i+1].encode())<limit and tails.fullmatch(y),"exact continuation hex and GLB closure")
            x+=y;i+=1;splits.append(load(x)["entry"])
        obj=load(x)
        if obj["case"]=="healthy":need(len(obj["frame"])==61440 and re.fullmatch(r"[0-9a-f]+",obj["frame"])and re.fullmatch(r"[0-9a-f]+",obj["glb"]),"full healthy PCD raw RGBA/GLB")
        rows.append(x);objects.append(obj);i+=1
    need(len(rows)==8 and splits in ([],["CPU","GPU-capable CPU"]),"complete eight decoded PCD raw rows and only actual healthy continuations")
    return rows,objects
def post():
    prior_doc,old,pins,snap=source();p=prior_doc
    reused=reuse_v2(Path(os.environ["RUNNER_TEMP"])/"r89-fresh-v2-partial",pins,p,False);studio_reused=rd(OUT/"studio-reused-v2.json")
    need(studio_reused["schema"]=="tria-r89-studio-reused-v2-v1" and studio_reused["priorOrigin"]["run"]==52412225115 and studio_reused["priorOrigin"]["job"]==162126848402 and studio_reused["priorOrigin"]["artifact"]==18099156894 and studio_reused["priorOrigin"]["wholeConclusion"]=="failure" and studio_reused["priorOrigin"]["actualStudioHardJoin"]=="success" and studio_reused["priorOrigin"]["independentReceipt"]==pins["correctedV2"]["studioV2Actual"] and [studio_reused[k]for k in ("sourceInputCount","sourceInputSha256")]==[279,pins["correctedV2"]["studioInputs"]["sha256"]] and all(studio_reused[k]is True for k in ("all500MembersExact","manifest499Exact","nativeRaw38","browserRaw432","prior216Literal","new254PreviousActual","strictStudioPrior10Exact","currentStrictStudioCopied","priorFreshStudioObservationReused")) and all(studio_reused[k]is False for k in ("newStudioBuild","newNativeRun","newBrowserRun")),"exact previous actual Studio V2 reuse, prior failure and no rerun")
    binding=rd(WASM/"BUILD_BINDING.json");need(binding["mode"]=="fresh_build" and binding["kind"]=="web" and binding["inputs"]==snap and len(binding["outputs"])==11 and H(C(sorted(binding["outputs"])))==p["priorOutputNamesSha256"],"actual exact fresh bound input/output")
    need(binding["tools"]["rustc"].splitlines()[0].startswith("rustc 1.101.0 ") and binding["tools"]["cargo"].startswith("cargo 1.101.0 ") and binding["tools"]["wasm-bindgen"]=="wasm-bindgen 0.2.105" and binding["options"]["contract"]==old["options"]["contract"],"actual pinned build recipe/tools")
    need(all(sha_file(ROOT/n)==h for n,h in binding["outputs"].items()),"all actual bound generated/license bytes")
    need((WASM/"SOURCES.sha256").read_bytes()=="".join(f"{h}  {n}\n" for n,h in sorted({**snap["files"],**binding["outputs"]}.items())).encode(),"exact complete current stamp")
    gen={x.relative_to(ROOT).as_posix():M(x.read_bytes()) for x in WASM.iterdir()};need(len(gen)==10 and set(gen)==set(p["priorGenerated"]),"exact generated module inventory")
    changed=sorted(n for n in gen if gen[n]!=p["priorGenerated"][n]);need(set(changed)==set((OUT/"changed.txt").read_text().splitlines()) and {"packages/tria-web/wasm/BUILD_BINDING.json","packages/tria-web/wasm/SOURCES.sha256"}<=set(changed),"actual generated delta exact")
    need({n:h for h,n in (x.split("  ",1) for x in (OUT/"wasm.sha256").read_text().splitlines())}=={Path(n).name:v["sha256"] for n,v in gen.items()},"actual generated digest file exact")
    for n in ("build","verify","tsc","sdk","npm-consumer","dependency-fetch","dependency-cpu-tree","dependency-gpu-tree","notices","standalone-fmt","standalone-clippy","studio-fmt","studio-clippy","studio-wasm-clippy"):
        need((OUT/(n+".exit")).read_bytes()==(OUT/(n+"-tee.exit")).read_bytes()==b"0\n" and (OUT/(n+".log")).is_file(),"actual producer/canonical/locked dependency gate exit "+n)
    for n in ("build","verify"):
        lines=(OUT/(n+".log")).read_text().splitlines();need(lines.count("Fresh Web binding matches current sources and both module output inventories.")==1 and lines.count(f"Bound {len(snap['files'])} source files and 11 generated files")==1,"actual fresh build and independent verify "+n)
    need((OUT/"dependency-commands.txt").read_text().splitlines()==[
        "cargo fetch --locked --manifest-path crates/tria-wasm/Cargo.toml",
        "cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p}",
        "cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p} --features gpu,assets"],"exact locked online dependency hydration")
    need((OUT/"studio-check-commands.txt").read_text().splitlines()==[
        "cargo fmt --manifest-path apps/studio/Cargo.toml --all -- --check",
        "cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --all-targets -- -D warnings",
        "cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --lib --target wasm32-unknown-unknown -- -D warnings"],"exact ordinary isolated Studio strict format/native+wasm Clippy commands")
    need((OUT/"notices.log").read_text().splitlines()==["packages/tria-web/THIRD_PARTY.txt matches 78 crates"],"unchanged exact 78-crate notices actual check")
    abi={n:raw_exports(p,n) for n in ("tria_wasm","tria_wasm_gpu")}
    src=(OUT/"sdk.log").read_text();npm=(OUT/"npm-consumer.log").read_text();source_lines=parse_sdk(src,829)
    taps=p["priorTapCounts"]+[8,8];need(len(taps)==61 and sum(taps)==461,"exact installed totals")
    installed=parse_tap(npm,taps)
    # Exact prior named source/installed results, not merely the same totals.
    previous=rd(HERE/"prior-r88-scoped-independent.json")
    re_names=re.compile(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$")
    actual_names=[re_names.fullmatch(x)[1]for x in source_lines if re_names.fullmatch(x)]
    current_names=[x for x in actual_names if re.fullmatch(r"(?:CPU|GPU-capable CPU): R89 .+",x)]
    need(len(current_names)==16 and [x for x in actual_names if x not in current_names]==previous["sourceTestNames"],"all exact813 prior actual named source tests plus sixteen")
    tapblocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm)
    need(len(tapblocks)==61,"all61 exact actual installed TAP")
    old_named=[]
    for bl,count in zip(tapblocks[:59],taps[:59],strict=True):
        names=re.findall(r"(?m)^ok \d+ - [^\n]+$",bl)
        need(len(names)==count and [int(x.split()[1])for x in names]==list(range(1,count+1))and not re.search(r"(?m)^not ok ",bl),"actual complete prior packed named outcomes")
        old_named.append(dict(tests=count,namedSha256=H("\n".join(names).encode())))
    need(old_named==previous["installedTap"],"all59 prior named installed TAP exact")
    report=rd(OUT/"npm/web-package-report.json");ar=OUT/"npm/tria-rs-web-1.0.0.tgz"
    need(report["name"]=="@tria-rs/web" and report["archive"]==ar.name and report["archiveBytes"]==ar.stat().st_size and report["archiveSha256"]==sha_file(ar) and report["toolchain"]["typescript"]=="Version 6.0.2" and report["toolchain"]["node"]=="v24.22.3" and report["toolchain"]["npm"]=="11.19.1","actual package/report/toolchain exact")
    prev={x["path"]:(x["bytes"],x["sha256"]) for x in p["packageFiles"]};rows={x["path"]:(x["bytes"],x["sha256"]) for x in report["files"]};need(len(rows)==len(report["files"])==70 and set(rows)==set(prev),"exact complete previous70 package names")
    packed={}
    with tarfile.open(ar,"r:gz") as tar:
        for m in tar:
            safe(m.name);need(m.isfile() and m.name.startswith("package/"),"regular tar package entry")
            n=m.name.removeprefix("package/");need(n in rows and n not in packed and n.casefold() not in {x.casefold() for x in packed},"distinct expected package entry")
            b=tar.extractfile(m).read();need((len(b),H(b))==rows[n] and m.size==len(b) and b==(ROOT/"packages/tria-web"/n).read_bytes(),"packed actual canonical identity "+n)
            if not n.startswith(("dist/","wasm/")):need(b==direct("HEAD","packages/tria-web/"+n),"packed tracked source "+n)
            packed[n]=H(b)
    need(set(packed)==set(rows) and report["unpackedBytes"]==sum(z for z,h in rows.values()),"exact package byte inventory")
    emission=rd(OUT/"sdk-emission.json");need(emission==current_emission(pins) and all(packed[n]==h for n,h in {**emission["sourceHashes"],**emission["outputHashes"]}.items()),"exact actual source/packed emission")
    expected_changed=set(pins["sdkPackage"])|{"dist/engine.d.ts","dist/engine.js","dist/engine.js.map","dist/types.d.ts"}|{n.removeprefix("packages/tria-web/") for n in changed}
    actual_changed={n for n,h in packed.items() if h!=prev[n][1]};need(actual_changed==expected_changed,"exact package delta and retention "+str(sorted(actual_changed^expected_changed)))
    witnesses={k:v for k,v in report.items() if k.endswith("Witness")};need(len(witnesses)==63,"exact current63 witnesses")
    new={k:witnesses.pop(k) for k in ("visibilitySnapshotWitness","pcdExportWitness")};need(len(witnesses)==61 and {k:H(C(v)) for k,v in witnesses.items()}==p["priorWitnesses"] and H(C(witnesses))==p["allPriorWitnessesSha256"],"all61 exact prior canonical witnesses")
    allw={**witnesses,**new};types={k:v["types"] for k,v in allw.items() if "types" in v};tf=p["priorTypes"]+["r89-visibility-snapshot.types.ts","r89-pcd-export.types.ts"]
    need(len(types)==len(tf)==53 and {v["fixtureSha256"] for v in types.values()}=={sha_file(ROOT/"packages/tria-web/test"/n) for n in tf} and all(v["resolutions"]==["Bundler","NodeNext"] for v in types.values()),"all53 actual strict installed fixtures both modes")
    for name,pin in p["retainedRawMarkers"].items():
        a=[x[len(name)+1:] for x in source_lines if x.startswith(name+" ")];b=[x[len(name)+3:] for x in installed if x.startswith("# "+name+" ")]
        need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==pin,"exact47 prior source/installed marker groups "+name)
    rawrows={}
    for mark,k,count in (("R89_VISIBILITY_WEB","visibilitySnapshotWitness",8),("R89_PCD_EXPORT_WEB","pcdExportWitness",8)):
        if k=="pcdExportWitness":
            payloads,current_rows=pcd_rows(source_lines,False);packed_payloads,packed_rows=pcd_rows(installed,True)
            need(payloads==packed_payloads and current_rows==packed_rows==new[k]["markers"]and H("\n".join(payloads).encode())==new[k]["rawMarkerSha256"]and H(C(current_rows))==new[k]["markerRowsSha256"],"exact full PCD source and installed logical marker bytes after scoped TAP continuation")
        else:
            current_rows=[load(x.removeprefix(mark+" "))for x in source_lines if x.startswith(mark+" ")]
            packed_rows=[load(x.removeprefix("# "+mark+" "))for x in installed if x.startswith("# "+mark+" ")]
            need(current_rows==packed_rows==new[k]["cases"],"exact full visibility raw rows")
        need(len(current_rows)==count,"all eight current actual rows "+k);rawrows[k]=current_rows
    owner=rd(OUT/"visibility-snapshot/visibility-snapshot-join.json")
    need(all(owner[k]for k in ("allExact","allEightCases","priorExactControls","oldOfficialReferenceRetained","oldScopedNodeSuccess","priorWholeProviderFailureRetained","bothCpuAndAssetEntries","authoredPreorder","externalAncestorsCounted","oneFreshProducer"))and not owner["repeatFocusedSourceRuntime"]and owner["currentCanonicalWitness"]==new["visibilitySnapshotWitness"]and owner["source"]["witnesses"]==owner["installed"]["witnesses"]==rawrows["visibilitySnapshotWitness"]and owner["strictModes"]==["Bundler","NodeNext"]and set(owner["strictSource"])=={"Bundler","NodeNext"},"exact current owner visibility and retained old")
    pcd=rd(OUT/"pcd-export/pcd-export-join.json")
    need(all(pcd[k]for k in ("allExact","priorV1FailureRetained","priorNativeActualExact","priorV2ActualExact","retainedHealthyExact")) and pcd["sourceMarkers"]==pcd["installedMarkers"]==rawrows["pcdExportWitness"]and pcd["canonicalWitness"]==new["pcdExportWitness"]and pcd["strictModes"]==["Bundler","NodeNext"]and set(pcd["strictSource"])=={"Bundler","NodeNext"}and pcd["oneCanonicalProducer"]and not pcd["additionalPackedRuntimeExecuted"]and pcd["markerRowsSha256"]==new["pcdExportWitness"]["markerRowsSha256"]and pcd["sourceMarkerSha256"]==pcd["installedMarkerSha256"]==new["pcdExportWitness"]["rawMarkerSha256"],"exact PCD owner current actual source/installed and strictly retained prior V1/V2")
    for own,consumerKey in ((owner,"consumerLog"),(pcd,"npmLog")):
        for k,n in (("sdkLog","sdk.log"),(consumerKey,"npm-consumer.log"),("archive","npm/tria-rs-web-1.0.0.tgz"),("report","npm/web-package-report.json"),("emission","sdk-emission.json")):need(own[k]==M((OUT/n).read_bytes()),"one actual current producer "+k)
    inv=H(C([[n,h] for n,h in sorted(packed.items())]));lessons=parse_lessons(npm,p["lessons"])
    prior_wasm={n:prev["wasm/"+n+"_bg.wasm"][1] for n in ("tria_wasm","tria_wasm_gpu")};current_wasm={n:packed["wasm/"+n+"_bg.wasm"] for n in prior_wasm}
    for cur,prev_lesson in zip(lessons,p["lessons"],strict=True):
        need(cur["archiveSha256"]==report["archiveSha256"] and cur["inventoryBefore"]==cur["inventoryAfter"]==inv and cur["packageMembers"]==70,"actual nine lesson package identities")
        norm=json.loads(json.dumps(cur));norm["archiveSha256"]=prev_lesson["archiveSha256"];norm["inventoryBefore"]=norm["inventoryAfter"]=prev_lesson["inventoryBefore"]
        if "wasmSha256" in prev_lesson.get("witness",{}):
            old_sha=prev_lesson["witness"]["wasmSha256"];stem=next(n for n,h in prior_wasm.items() if h==old_sha)
            need(norm["witness"]["wasmSha256"]==current_wasm[stem],"actual current lesson wasm identity")
            norm["witness"]["wasmSha256"]=old_sha
        need(norm==prev_lesson,"exact prior full lesson semantic objects; only current package/module identities vary")
    receipt=dict(scope="R89 actual single fresh CPU/GPU Web build, complete source/installed SDK and exact retained prior package/witness/lesson controls",checkout=git("rev-parse","HEAD").decode().strip(),inputCount=len(snap["files"]),outputCount=11,bindingSha256=sha_file(WASM/"BUILD_BINDING.json"),inputSha256=snap["sha256"],inputNamesSha256=H(C(sorted(snap["files"]))),inputDelta=pins["web"]["delta"],generatedMembers=10,changedGenerated=changed,sdkTests=829,installedTests=461,installedTapBlocks=61,installedTypeFixtures=53,resolutions=["Bundler","NodeNext"],retainedWitnesses=61,retainedRawMarkerGroups=47,all63Witnesses=True,rawPublicExports=abi,emittedMembers=30,emissionSha256=sha_file(OUT/"sdk-emission.json"),changedPackageMembers=sorted(actual_changed),archiveSha256=sha_file(ar),archiveBytes=ar.stat().st_size,reportSha256=sha_file(OUT/"npm/web-package-report.json"),packageMembers=70,installedInventorySha256=inv,lessons=[dict(scope=x["scope"],canonicalSha256=H(C(x)))for x in lessons],allNinePriorLessonSemanticsExact=True,priorActualStrictReceipt=p["priorActualStrict"],priorWholeProviderConclusion="success",priorScopedProducerConclusion="success",priorR88FreshWebV1FailureRetained=True,priorR88FreshWebV1NoProducerExecuted=True,priorR88FreshWebV2ActualSuccess=True,priorR88AcceptedMainIndependentReceipt=p["priorIndependentMainReceipt"],priorR89OldWholeProviderFailureRetained=True,priorR89PcdNodeV1FailureRetained=True,priorR89FreshWebV1FailureRetained=True,priorR89FreshWebV1NoProducerExecuted=True,priorR89NativeScopedSuccessRetained=True,priorR89CorrectedV1Receipts={k:pins["correctedV1"][k]for k in ("freshWebV1Failure","nativeV1Actual")},priorR89FreshWebV2FailureRetained=True,priorR89FreshWebV2NoWebProducerExecuted=True,priorR89StudioV2ActualReused=True,priorR89GpuStrictV2ActualReused=True,priorR89StudioStrictV2ActualReused=True,priorR89CorrectedV2Receipts={k:pins["correctedV2"][k]for k in ("freshWebV2Failure","studioV2Actual","gpuStrictV2LogSlice")},priorV2ReuseReceipt=M((OUT/"prior-v2-reuse.json").read_bytes()),studioReuseReceipt=M((OUT/"studio-reused-v2.json").read_bytes()),newStudioCompileExecuted=False,newStudioNativeRunExecuted=False,newStudioBrowserRunExecuted=False,newGpuStrictRunExecuted=False,newStudioStrictRunExecuted=False,newSdkNativeRunExecuted=False,newFreshWebCompile=True,studioOwnerSeparateHardJoinRequired=True,newOwnerReceipts={"visibilitySnapshot":M((OUT/"visibility-snapshot/visibility-snapshot-join.json").read_bytes()),"pcdExport":M((OUT/"pcd-export/pcd-export-join.json").read_bytes())},allExact=True)
    path=OUT/"strict-receipt.json";need(not path.exists(),"never replace actual receipt");path.write_text(json.dumps(receipt,indent=2)+"\n");print(path.read_text(),end="")
def main():
    mode=sys.argv[1] if len(sys.argv)>1 else ""
    if mode=="pre":
        _,_,_,snap=source(True);print(json.dumps(dict(inputCount=len(snap["files"]),inputSha256=snap["sha256"],allExact=True)))
    elif mode=="hydrate-v2":
        need(len(sys.argv)==3,"exact expanded prior V2 path");p,_,pins,_=source(True);print(json.dumps(reuse_v2(Path(sys.argv[2]),pins,p,True),sort_keys=True))
    elif mode=="emission":
        pins=rd(HERE/"source-pins.json");p=OUT/"sdk-emission.json";need(not p.exists(),"never replace actual emission");p.write_text(json.dumps(current_emission(pins),indent=2)+"\n")
    elif mode=="post":post()
    else:raise ValueError("expected pre / hydrate-v2 / emission / post")
if __name__=="__main__":main()
