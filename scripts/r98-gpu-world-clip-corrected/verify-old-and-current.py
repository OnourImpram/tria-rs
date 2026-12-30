#!/usr/bin/env python3
"""Exact independently admitted R98 old origin and fresh corrected raw/retained joins."""
import argparse,base64,gzip,hashlib,json,re
from pathlib import Path
ORIGIN=json.loads("{\"schema\":\"tria-r98-world-clip-corrected-old-origin-v1\",\"run\":52680421024,\"job\":163033389598,\"artifact\":18212355372,\"conclusion\":\"success\",\"archive\":{\"bytes\":734819,\"sha256\":\"5f77ed61914b967794893886dfda7b0d6baf50602592f9bab925c441de4db95e\"},\"log\":{\"bytes\":1121082,\"sha256\":\"17b81c3241cee9ecedee01e7842231b5a27e722426386b0509bcf2d2e24ab545\"},\"canonical\":\"072a357ee3d71b2f980ef3ae8e5e347e72c7f54d\",\"canonicalTree\":\"fe6867b98237bd60ed9629ca2531130405c8c418\",\"helper\":\"b1ad7322931e9406515616c0775e513cdc41e2f2\",\"helperTree\":\"0baeed6780c149bbf3c62c69b78fe0dbd4545259\",\"independent\":{\"bytes\":381339,\"sha256\":\"ffa3b1357fb8107f68938d5a38fb0851531b9b14f6e51d11138285793c06de92\"},\"gzip\":{\"bytes\":33867,\"sha256\":\"533d8c9e78edd5fbf45b8b4549a1368babb91115a3329ffa7842b375160c0f99\"},\"transport\":{\"bytes\":45156,\"sha256\":\"53a2c1689a8c622e7ac745cf41d060219af196832aff90590f5409ee00bac316\"},\"primary\":{\"bytes\":119846,\"sha256\":\"689f1e391f5e0eb1e2b11edbc0096250cbc16b8ebfe6e29958884197d4084dcd\"},\"retained\":{\"bytes\":65379,\"sha256\":\"96cd156aa6e4324c29c16839a87440ca4d71e7688451fde2689c3d6a428e1aed\"},\"retainedCurrent\":{\"bytes\":104360,\"sha256\":\"2996dd1349c8107d55fdfb1fce197d3fce8fa7a2bbe44793b3f4103fef9b39b9\"},\"manifest\":{\"bytes\":102532,\"sha256\":\"e5145d35d209ea25c0d7c936bb352a4f082de74819a2dd306d75ccbc82304388\"},\"source\":{\"bytes\":269306,\"sha256\":\"97f9fde574e9d233e9b2aa8c5fa4958f2b8676b8215bc514ebd33412eaa9a97b\"},\"root\":{\"bytes\":2885,\"sha256\":\"6e5c314b3225ac91b457eb796ddb0adc7e70fa0a948e62217fa8f1581b647883\"},\"hard\":{\"bytes\":359,\"sha256\":\"1800049b59879dee95438dad3a775f971030e53fecaeb748c033d506015aee9c\"},\"official\":{\"run\":52680421024,\"job\":163032897419,\"artifact\":18211022856,\"archive\":{\"bytes\":4489862,\"sha256\":\"bde35d61aa79714b4e0dc15620de4e71f0588e7724db2ef88c431fba858641dd\"},\"inner\":{\"bytes\":4490394,\"sha256\":\"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9\"},\"log\":{\"bytes\":109042,\"sha256\":\"77262618ed932c7534b3a6a7af09b3ff725916e810b05ab8ae22c1d844ef00fb\"}},\"crc\":948,\"manifestRows\":947,\"statusPairs\":28,\"raw436\":436,\"oldNoCall129\":129,\"markers199\":199,\"rawBytes\":74270224,\"compilerExactSpans\":[[\"E0432\",4,\"GpuClipKeep\"],[\"E0432\",4,\"GpuDrawClipVolume\"],[\"E0432\",4,\"GpuWorldClipPlane\"],[\"E0432\",4,\"GpuWorldClipVolumeError\"],[\"E0599\",13,\"render_with_world_clip_volumes\"]],\"historyPolicy\":\"Previously independently read exact original archive and provider log retained by their final digest-bound complete member receipt. This corrected provider run does not reread that original outer ZIP or rerun old native. R97 adjacent current actual is newly run on the same corrected host; R96 original failure and separately admitted comparison supplement remain historical only.\"}")
PRIVATE=("world_clip::tests::r98_world_clip_private_shader_binding_scope","world_clip::tests::r98_world_clip_private_admission_witness")
def need(v,m):
    if not v:raise AssertionError(m)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def ser(x):return (json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
def old(read):
    p=strict(read("old-origin.json"));need(p==ORIGIN,"literal original independent old origin")
    enc=read("r98-old-independent.gzip64");z=base64.b64decode(enc,validate=True);b=gzip.decompress(z)
    need(rec(enc)==p["transport"] and rec(z)==p["gzip"] and rec(b)==p["independent"],"complete independently received actual receipt")
    q=strict(b);need(q["schema"]=="tria-r98-gpu-world-clip-old-independent-actual-v1" and all(q[k]==p[k]for k in ("run","job","artifact","conclusion","archive","log")),"literal successful original old provider identity")
    m=q["members"];need(len(m)==q["allCrcMembers"]==p["crc"]==948 and q["manifestRows"]==p["manifestRows"]==len(m)-1 and m["SHA256SUMS"]==q["manifest"]==p["manifest"],"original independent complete CRC/member/manifest inventory")
    need(q["pureExactThreeGuardsAndHistorical"] and q["sourceProviderActualBeforeAfterLiteral"] and q["ownerSourceDirectBeforeDispatchPreviouslyIndependentlySealed"] and q["directActualSource"]["all1133FullDirectLiteral"] and q["directActualSource"]["frozen5Exact"],"original actual full independent source/guard")
    s=q["source"];need(s["canonical"]==p["canonical"] and s["canonicalTree"]==p["canonicalTree"] and s["helper"]==p["helper"] and s["helperTree"]==p["helperTree"] and s["trackedClean"] and s["sourceMap"]==p["source"]==m["source-pins.json"] and s["paths"]==1133 and s["sourceBytes"]==16050689,"literal original full tested source")
    need(q["rootLog"]==p["root"]==m["root-guard.log"] and q["exactHard"]==p["hard"]==m["hard-join.txt"] and q["providerActualJoins"]["gpuFinalArtifactID"]>q["providerActualJoins"]["gpuHard"],"original actual root+hard+publication")
    need(q["officialActual"]["run"]==p["official"]["run"] and q["officialActual"]["job"]==p["official"]["job"] and q["officialActual"]["artifact"]==p["official"]["artifact"] and q["officialActual"]["archive"]==p["official"]["archive"] and q["officialActual"]["log"]==p["official"]["log"] and q["officialInner"]==q["officialActual"]["inner"]==p["official"]["inner"] and q["officialActual"]["currentConsumerExact"],"exact original shared official source")
    st=q["statuses"];need(len(st)==p["statusPairs"]==28 and all(v["process"]==(101 if n=="compile"else 0) and v["tee"]==0 and v["log"]==m[n+".log"] for n,v in st.items()),"original actual 28 process/tee pairs, only intended compiler red")
    need(q["compilerExactSpans"]==p["compilerExactSpans"],"exact genuine old missing API spans")
    a,r,c=q["primary"],q["retained"],q["retainedCurrent"]
    for key,value,pin,member in [("primary",a,"primaryReceipt","primary-receipt.json"),("retained",r,"retainedReceipt","retained-receipt.json"),("retainedCurrent",c,"retainedCurrentReceipt","r97-current-receipt.json")]:
        need(rec(ser(value))==q[pin]==p[key]==m[member],"literal original independently archived receipt "+key)
    need(a["phase"]=="old" and a["compile"]["exit"]==101 and a["runtime"]["exit"]==0 and a["oldNoCallPairs"]==p["oldNoCall129"]==129 and a["actualTypedDenials"]==0 and a["prior"] is None and a["completeRawMembers"]==p["raw436"]==len(a["raw"])==436 and a["completeRawBytes"]==p["rawBytes"]==sum(x["bytes"]for x in a["raw"].values())==74270224 and len(a["orderedMarkers"])==p["markers199"]==199,"complete genuine old missing API, healthy runtime and no-call controls")
    need({n[4:]:v for n,v in m.items()if n.startswith("raw/")}==a["raw"],"all436 old physical raw rows literally joined")
    need(c["phase"]=="corrected" and c["compile"]["exit"]==c["runtime"]["exit"]==0 and c["completeRawMembers"]==len(c["raw"])==407 and c["actualTypedDenials"]==109 and c["oldNoCallPairs"]==0 and len(c["orderedMarkers"])==157,"actual old-host adjacent R97")
    need({n[len("retained-r97/"):]:v for n,v in m.items()if n.startswith("retained-r97/")}==c["raw"]==r["raw"] and r["currentReceipt"]==p["retainedCurrent"] and r["actualRetainedRaw"]==407 and r["actualRetainedTyped"]==109 and r["actualRetainedMarkers"]==157 and len(r["private"])==2 and r["sameHost"]==q["sameHost"] and r["actualSoftwareVulkanOnly"] and r["noOlderRuntime"],"literal all407 prior adjacent member rows and two named private")
    h=q["historical"];need(h==r["prior"] and h["oldRaw"]==332 and h["currentRaw"]==407 and h["newRaw"]==75 and h["historicalR96FailurePreserved"] and h["historicalR96SeparateArchiveSupplement"] and not h["priorOriginalArchivesPhysicallyRereadHere"],"earlier failure and distinct archive supplement retained as historical only")
    return q,{"schema":"tria-r98-old-independent-archive-replay-v1","prior":p,"oldRaw":436,"oldNoCall":129,"oldMarkers":199,"actualOldTyped":0,"adjacentRaw":407,"adjacentTyped":109,"adjacentMarkers":157,"adjacentPrivate":2,"exactOriginalReceipt":True,"originalZipPhysicallyRereadInThisRun":False,"oldNativeRuntimeRepeated":False,"historicalR96FailurePreserved":True,"historicalR96SeparateArchiveSupplement":True}
def status(proof,n,expected=0):
    need((proof/(n+".exit")).read_bytes()==(str(expected)+"\n").encode() and (proof/(n+"-tee.exit")).read_bytes()==b"0\n","actual process and tee "+n)
def selected(proof,n,test):
    status(proof,n);b=(proof/(n+".log")).read_bytes();t=b.decode()
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",t)==["1"] and re.findall(r"(?m)^test (.+) \.\.\. ok$",t)==[test] and t.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"one actual named private test "+test)
    return {"test":test,"log":rec(b),"actualExit":0}
def current(q,proof):
    olda=q["primary"];oldc=q["retainedCurrent"];oldr=q["retained"]
    need((proof/"r98-old-primary.json").read_bytes()==ser(olda) and (proof/"r98-old-adjacent.json").read_bytes()==ser(oldc) and (proof/"r98-old-retained.json").read_bytes()==ser(oldr),"exact old compact inputs")
    b=(proof/"primary-receipt.json").read_bytes();a=strict(b);rdata=(proof/"retained-receipt.json").read_bytes();r=strict(rdata);cdata=(proof/"r97-current-receipt.json").read_bytes();c=strict(cdata)
    need(a["phase"]=="corrected" and a["compile"]["exit"]==a["runtime"]["exit"]==0 and a["completeRawMembers"]==len(a["raw"])==597 and a["completeRawBytes"]==sum(v["bytes"]for v in a["raw"].values())==76892440 and a["actualTypedDenials"]==129 and a["oldNoCallPairs"]==0 and a["prior"]=={"receipt":q["primaryReceipt"],"literalOldRaw":436,"newActualRaw":161},"actual new corrected raw/typed versus genuine old no-call")
    need((a["oldGapCharts"],a["healthyCharts"],len(a["orderedMarkers"]))==(38,6,199),"all corrected charts and actual marker inventory")
    need(all(a[k]==olda[k]for k in ("summary","adapter","deviceLimits","official","independentPureIdeal")),"literal original scoped comparator/ideal/calibration and device")
    need(all(a["raw"].get(n)==v for n,v in olda["raw"].items()),"literal all436 genuine old raw; no tolerance")
    new={n:v for n,v in a["raw"].items()if n not in olda["raw"]};need(len(new)==161,"genuine complete161 new raw")
    projected=[l.replace("actual_mapped=true","actual_mapped=false").replace("actual_empty=true","actual_empty=false").replace(re.search(r"observed=([^ ]+)",l).group(0),"observed=not-called") if l.startswith("R98_DENIAL ")else l.replace("actual_mapped=true","actual_mapped=false").replace("actual_empty=true","actual_empty=false").replace("mapped_draws=3","mapped_draws=0").replace("mapped_draws=1","mapped_draws=0")for l in a["orderedMarkers"]]
    need(projected==olda["orderedMarkers"],"literal full old marker projection, actual new typed")
    files={f.relative_to(proof/"raw").as_posix():f for f in (proof/"raw").rglob("*")if f.is_file()}
    need(set(files)==set(a["raw"]) and all(not f.is_symlink() and f.resolve()==f.absolute() and rec(f.read_bytes())==a["raw"][n]for n,f in files.items()),"all597 current actual raw direct")
    need(r["actualRetainedRaw"]==407 and r["actualRetainedTyped"]==109 and r["actualRetainedMarkers"]==157 and len(r["private"])==2 and r["currentReceipt"]==rec(cdata) and r["raw"]==c["raw"] and r["actualSoftwareVulkanOnly"] and r["noOlderRuntime"] and r["prior"]==oldr["prior"],"actual same-host R97 retained and historical prior exact")
    need(all(c[k]==oldc[k]for k in ("raw","orderedMarkers","summary","adapter","deviceLimits","official","independentPureIdeal","completeRawBytes")),"all407 prior actual adjacent literal again")
    for n in ("compile","runtime","primary-guard","r97-compile","r97-runtime","r97-private-shader","r97-private-witness","r97-guard","retained-guard","primary-host","retained-before-host","retained-after-host","old-actual","archived-prior"):status(proof,n)
    host=(proof/"primary-host.json").read_bytes();need(host==(proof/"retained-before-host.json").read_bytes()==(proof/"retained-after-host.json").read_bytes() and strict(host)==r["sameHost"],"same corrected host boot/CPU/ICD/toolchain")
    need(a["adapter"]==c["adapter"] and a["official"]["tar"]==c["official"]["tar"]==q["officialInner"],"exact shared actual software adapter and official source")
    private=[selected(proof,n,t)for n,t in zip(("current-private-shader","current-private-witness"),PRIVATE,strict=True)]
    return {"schema":"tria-r98-corrected-current-join-v1","oldIndependent":ORIGIN["independent"],"oldPrimary":q["primaryReceipt"],"correctedPrimary":rec(b),"literalOldRaw":olda["raw"],"newActualRaw":new,"allCorrectedRaw":a["raw"],"actualTypedDenials":129,"oldNoCallPairs":129,"currentNoCallPairs":0,"markers":a["orderedMarkers"],"retainedCurrent":rec(cdata),"retainedReceipt":rec(rdata),"actualAdjacentRaw":407,"actualAdjacentTyped":109,"actualAdjacentMarkers":157,"privateCurrent":private,"privateAdjacent":r["private"],"sameCorrectedHost":strict(host),"originalOldProviderSuccessDistinct":True,"oldNativeRuntimeRepeated":False,"originalOldZipPhysicallyRereadHere":False,"historicalR96FailurePreserved":True,"historicalR96ArchiveSupplementPreserved":True,"noTolerance":True,"softwareVulkanOnly":True}
def main():
    p=argparse.ArgumentParser();p.add_argument("--owner",type=Path,required=True);p.add_argument("--proof",type=Path);p.add_argument("--prepare",action="store_true");a=p.parse_args()
    q,summary=old(lambda n:(a.owner/n).read_bytes())
    if a.proof is None:
        need(not a.prepare,"prepare requires proof directory");print(json.dumps(summary,sort_keys=True,indent=2));return
    if a.prepare:
        for n,value in [("r98-old-primary.json",q["primary"]),("r98-old-adjacent.json",q["retainedCurrent"]),("r98-old-retained.json",q["retained"])]:
            f=a.proof/n;need(not f.exists(),"fresh exact old compact input");f.write_bytes(ser(value))
        print(json.dumps(summary,sort_keys=True,indent=2));return
    print(json.dumps(current(q,a.proof),sort_keys=True,indent=2))
if __name__=="__main__":main()
