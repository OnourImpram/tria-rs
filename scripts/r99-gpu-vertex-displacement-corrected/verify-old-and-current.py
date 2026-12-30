#!/usr/bin/env python3
"""Independently admitted R99 old raw archive and fresh corrected/adjacent native join."""
import argparse,base64,gzip,hashlib,json,re
from pathlib import Path,PurePosixPath
ORIGIN=json.loads("{\"schema\":\"tria-r99-gpu-displacement-corrected-old-origin-v1\",\"run\":52723094718,\"job\":163173987076,\"artifact\":18229009484,\"conclusion\":\"success\",\"archive\":{\"bytes\":999261,\"sha256\":\"38f386f43dbba7cd35be4f83b888d4d6621e23c6583c57ae78f9e092cdcf8131\"},\"log\":{\"bytes\":1351732,\"sha256\":\"dc4333e01cc5a5a92e678d3b85b4e8877164096e944b16c8e60052a7501bbf08\"},\"canonical\":\"5134efd9b883f93dea8a60bb6629c37dfccf39ee\",\"canonicalTree\":\"3c7f7c348218fc70bccb0d522f438f1f5fbedce0\",\"helper\":\"a232e404c98605c06f14fa53a438f551a423cea3\",\"helperTree\":\"d4c227a924414aba084e4178be423a6706bee7ad\",\"independent\":{\"bytes\":763148,\"sha256\":\"ca7ca47630bf90fe95c7c73fa3166b3217992918f6b066949264771fd31cead8\"},\"gzip\":{\"bytes\":64187,\"sha256\":\"4f84032a4c8a38bb58928a74790319490b0bc4034328fe77f38df0018cc13666\"},\"transport\":{\"bytes\":85584,\"sha256\":\"a0090ba9ee91b85e2575f4e5929734904703eb2a86209af21a82d75d0470df18\"},\"primary\":{\"bytes\":148605,\"sha256\":\"7ce57500e7161779d47e7325b2af3214e1351168375dac70e7b89f60e4dc3a02\"},\"retainedCurrent\":{\"bytes\":141748,\"sha256\":\"069e5bd8fdb23d14b8e9c281b868cb4bfd605d4b7623c350d721d8bb1407714a\"},\"retained\":{\"bytes\":96831,\"sha256\":\"f7dd500e5c8d1dee09680f61a16c8d80bd9e5004c1b190acd18185ab9cec7f51\"},\"source\":{\"bytes\":275141,\"sha256\":\"9962c2f05bfb90abfd4b3138045b733359b924162ffce89529aaf6b6bd568cc3\"},\"crc\":1240,\"manifestRows\":1239,\"statusPairs\":28,\"oldRaw\":540,\"oldRawBytes\":50257536,\"oldNoCall\":147,\"oldMarks\":227,\"cpuCases\":8,\"adjacentRaw\":597,\"adjacentTyped\":129,\"adjacentMarks\":199,\"official\":{\"run\":52723094718,\"job\":163173539298,\"artifact\":18227884334,\"archive\":{\"bytes\":4489862,\"sha256\":\"334acf9c63ed78ba4998395928c4e590849f04cbe3a3cf6fd33485bf290cf2fe\"},\"inner\":{\"bytes\":4490394,\"sha256\":\"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9\"},\"log\":{\"bytes\":109233,\"sha256\":\"69faeb37500a644590d875bd8c0acaa2fe529554192d746b0347dbe2985aa467\"}},\"historyPolicy\":\"Exact originally independently physically read ZIP, log, all CRCs, manifest, raw maps and three archived receipts. The corrected runner consumes their complete sealed independent receipt, does not reread the previous outer ZIP or rerun old native. Adjacent R98 selected actual is run only once fresh on the same corrected host; historical R96 original failure and archive supplement remain distinct.\"}")
PRIVATE=("vertex_displacement::tests::r99_displacement_private_vertex_binding_scope","vertex_displacement::tests::r99_displacement_private_interval_and_limits")
def need(c,m):
    if not c:raise AssertionError(m)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite")))
def ser(x):return (json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
# Only three already-public exact software ICD observations are present in
# this full independent receipt. Other rooted or opaque locators are denied.
ROOTED=re.compile(r"""(?<![\w./-])/(?!/)[^\s"'()<>\[\]{},;]+|(?<![\w])(?:[A-Za-z]:[\\/]+|[\\/]{2})[^\s"'()<>\[\]{},;]+""")
OPAQUE=re.compile(r"\b[A-Za-z][A-Za-z0-9_-]*_b64_[A-Za-z0-9_-]*\b")
ICD_PATH="/usr/share/vulkan/icd.d/lvp_icd.json"
def no_other_locators(data):
    expected={("icd","allMatchingNames",0):[ICD_PATH],("icd","candidates",0):[ICD_PATH],("icd","path"):[ICD_PATH]}
    observed={}
    def visit(v,where):
        if isinstance(v,dict):
            for k,x in v.items():visit(k,where+(None,));visit(x,where+(k,))
        elif isinstance(v,list):
            for i,x in enumerate(v):visit(x,where+(i,))
        elif isinstance(v,str):
            need(not OPAQUE.search(v),"opaque locator forbidden in original actual transport")
            hits=ROOTED.findall(v)
            if hits:
                need(where in expected,"unexpected rooted locator in original actual transport");observed[where]=hits
    visit(data,());need(observed==expected,"exact public original software ICD path inventory")
def old(read):
    p=strict(read("old-origin.json"));need(p==ORIGIN,"literal admitted old actual origin")
    enc=read("r99-old-independent.gzip64");z=base64.b64decode(enc,validate=True);raw=gzip.decompress(z)
    need(rec(enc)==p["transport"]and rec(z)==p["gzip"]and rec(raw)==p["independent"],"exact complete independently admitted original actual receipt")
    q=strict(raw);need(q["schema"]=="tria-r99-gpu-vertex-displacement-old-independent-actual-v1","exact original actual receipt schema")
    no_other_locators(q)
    v=q["provider"];need((v["run"],v["job"],v["artifact"],v["terminal"],v["officialJob"],v["officialArtifact"],v["officialTerminal"])==(p["run"],p["job"],p["artifact"],p["conclusion"],p["official"]["job"],p["official"]["artifact"],"success")and v["rootOnceOriginal"] and not v["providerRetrievalOrRuntimeByAuditor"] and q["archive"]==p["archive"] and q["providerLog"]==p["log"],"literal original current provider and original artifact")
    m=q["members"];need(q["physicalOriginalCrc"] and len(m)==p["crc"]==1240 and len({n.casefold()for n in m})==len(m)and q["manifestRows"]==p["manifestRows"]==1239 and sum(v["bytes"]for v in m.values())==q["archiveMemberBytes"]==129782334,"original complete physical archive inventory")
    manifest=q["manifest"].encode();need(rec(manifest)==m["SHA256SUMS"],"literal whole original manifest")
    rows={}
    for line in manifest.decode().splitlines():
        match=re.fullmatch(r"([0-9a-f]{64})  (\./.+)",line);need(match is not None,"strict original manifest row")
        n=match[2][2:];path=PurePosixPath(n);need(not path.is_absolute()and ".."not in path.parts and path.as_posix()==n and n not in rows and n in m and m[n]["sha256"]==match[1],"exact original checksum row "+n);rows[n]=match[1]
    need(len(rows)==1239 and set(rows)==set(m)-{"SHA256SUMS"}and list(rows)==sorted(rows),"entire exact original member/checksum inventory")
    st=q["statuses"];need(set(st)=={n for n in m if n.endswith(".exit")}and len(st)==2*p["statusPairs"]==56 and all(v==("101\n"if n=="compile.exit"else"0\n")and rec(v.encode())==m[n]for n,v in st.items()),"all56 literal original process/tee statuses")
    for n in st:need((n[:-9]+".exit"if n.endswith("-tee.exit")else n[:-5]+"-tee.exit")in st,"complete named original process/tee pairs")
    s=q["source"];sd=s["actualSource"]
    need((s["canonical"],s["canonicalTree"],s["helper"],s["helperTree"])==(p["canonical"],p["canonicalTree"],p["helper"],p["helperTree"])and sd["canonical"]==p["canonical"]and sd["helper"]==p["helper"] and sd["sourceMap"]==p["source"]==m["source-pins.json"] and sd["paths"]==1157 and sd["sourceBytes"]==16391908 and sd["allLiteral"] and sd["trackedClean"],"exact original full canonical and observed old helper source")
    need(rec(ser(sd))==s["directSourceBeforeAfter"]==m["source-before.json"]==m["source-after.json"]==m["source-before.log"]==m["source-after.log"]and s["rootGuard"]==m["root-guard.log"] and rec((q["hardJoin"]+"\n").encode())==m["hard-join.txt"],"exact original source pre/post root and terminal receipts")
    need(q["allPureFrozenAndPriorReplaysLiteral"]and q["actualGpuDeviceIsCpuSoftwareVulkan"]and q["noR99DesiredOldRuntime"]and q["allEarlierHistoricalNotRerun"]and q["noPhysicalPerformanceOrGpuDepthClaim"],"original bounded observed scope only")
    need(q["providerManifestChecks"]==[[11966,13204],[13256,14494]]and q["providerExactLogRanges"]["runner.log"]==[[1109,11949]]and q["providerUpload"]["upload"]==[13231]and set(q["providerExactLogRanges"])=={n for n in m if n.endswith(".log")},"exact original provider full log/seal/upload/hard joins")
    official=q["official"];need(official["archive"]==p["official"]["archive"]and official["providerLog"]==p["official"]["log"]and official["tar"]==p["official"]["inner"]and official["packageVersion"]=="0.188.0"and official["innerAlsoLiteralR98"],"original single shared immutable r188 source")
    a,c,r=q["primary"],q["retainedCurrent"],q["retainedJoin"]
    for k,data,member in [("primary",a,"primary-receipt.json"),("retainedCurrent",c,"r98-current-receipt.json"),("retained",r,"retained-receipt.json")]:
        pk="retainedJoinReceipt"if k=="retained"else k+"Receipt"
        need(rec(ser(data))==q[pk]==p[k]==m[member],"literal actual original receipt "+k)
    need(a["phase"]=="old"and a["compile"]["exit"]==101 and a["runtime"]["exit"]==0 and [e["code"]for e in a["compile"]["errors"]]==["E0432","E0599"]and a["compile"]["log"]==m["compile.log"] and a["runtime"]["log"]==m["runtime.log"],"exact genuine old compile red and separate actual healthy runtime")
    for e in a["compile"]["errors"]:
        need(e["primary"] and all(x["file_name"].endswith("tests/r99_gpu_vertex_displacement_api.rs") and x["line_start"]==(4 if e["code"]=="E0432"else 13)for x in e["primary"]),"exact original missing API primary spans")
        need(all(n in e["message"]for n in (("GpuDisplacementMapError","GpuDisplacementMapUv","GpuDrawDisplacementMap")if e["code"]=="E0432"else("render_with_displacement_maps",))),"exact original missing API names")
    need(a["prior"] is None and a["completeRawMembers"]==len(a["raw"])==540 and a["completeRawBytes"]==sum(v["bytes"]for v in a["raw"].values())==50257536 and (a["oldGapCharts"],a["healthyCharts"],a["oldNoCallPairs"],a["actualTypedDenials"],len(a["orderedMarkers"]),len(a["cpu"]))==(40,4,147,0,227,8),"all genuine original 540 raw/227 markers, old no-call not typed")
    need({"raw/"+n:v for n,v in a["raw"].items()}=={n:v for n,v in m.items()if n.startswith("raw/")},"every original actual raw digest/member")
    need(c["phase"]=="corrected"and c["compile"]["exit"]==c["runtime"]["exit"]==0 and c["compile"]["log"]==m["r98-compile.log"] and c["runtime"]["log"]==m["r98-runtime.log"]and c["completeRawMembers"]==len(c["raw"])==597 and c["actualTypedDenials"]==129 and c["oldNoCallPairs"]==0 and len(c["orderedMarkers"])==199,"prior same-original-host actual R98 adjacent, not old no-call")
    need({"retained-r98/"+n:v for n,v in c["raw"].items()}=={n:v for n,v in m.items()if n.startswith("retained-r98/")} and r["raw"]==c["raw"]and r["currentReceipt"]==p["retainedCurrent"]and r["actualRetainedRaw"]==597 and r["actualRetainedTyped"]==129 and r["actualRetainedMarkers"]==199 and len(r["private"])==2 and r["actualSoftwareVulkanOnly"]and r["noOlderRuntime"],"literal all597 actual old-host adjacent raw and named private results")
    need(r["sameHost"]==m["primary-host.json"]==m["retained-before-host.json"]==m["retained-after-host.json"] and q["sameActualHost"]["icdSha256"]==q["icd"]["sha256"] and a["adapter"]==c["adapter"]and a["official"]["tar"]==c["official"]["tar"]==p["official"]["inner"],"actual same original host/adapter and official source")
    h=q["exactArchivedPrior"];need(h==r["prior"]and (h["oldRaw"],h["currentRaw"],h["newRaw"],h["typed"],h["markers"])==(436,597,161,129,199)and h["historicalR96FailureAndSeparateSupplementPreserved"] and h["originalHistoricalPhysicalRereadAtPreparation"] and h["priorOriginalArchiveNotRereadInCurrentHostedRunner"] and h["olderR97ActualHistoricallyAdmittedNotRepeated"],"still distinct older actual/historical R96 failure and supplement")
    return q,{"schema":"tria-r99-old-independent-archive-replay-v1","prior":p,"oldRaw":540,"oldNoCall":147,"oldMarkers":227,"actualOldTyped":0,"cpuCases":8,"adjacentRaw":597,"adjacentTyped":129,"adjacentMarkers":199,"adjacentPrivate":2,"exactOriginalReceipt":True,"originalZipPhysicallyRereadInThisRun":False,"oldNativeRuntimeRepeated":False,"historicalR96FailureAndSeparateSupplementPreserved":True}
def status(proof,n,expected=0):
    need((proof/(n+".exit")).read_bytes()==(str(expected)+"\n").encode() and (proof/(n+"-tee.exit")).read_bytes()==b"0\n","actual process/tee "+n)
def selected(proof,n,test):
    status(proof,n);b=(proof/(n+".log")).read_bytes();t=b.decode()
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",t)==["1"]and re.findall(r"(?m)^test (.+) \.\.\. ok$",t)==[test]and t.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"one actual named private test "+test)
    return {"test":test,"log":rec(b),"actualExit":0}
def project(marker):
    s=marker.replace("actual_mapped=true","actual_mapped=false").replace("actual_empty=true","actual_empty=false")
    def field(name,value):
        nonlocal s
        s,n=re.subn(r"\b"+name+r"=[^ ]+",name+"="+value,s);need(n==1,"exact marker field "+name)
    if s.startswith("R99_CHART "):
        field("height_cold_upload","0");field("mesh_selected_upload","0")
    elif s.startswith("R99_GROUP "):
        field("mapped_draws","0");field("new_height","0")
    elif s.startswith("R99_DENSE "):
        for n in ("selected_mesh_uploads","selected_resident","selected_texture_uploads"):field(n,"not-called")
    elif s.startswith("R99_LIFECYCLE "):field("late_warm","false")
    elif s.startswith("R99_DENIAL "):field("observed","not-called")
    elif s.startswith("R99_RECOVERY "):field("cold_retry","false")
    return s
def raw_files(proof,name,expected):
    root=proof/name;files={f.relative_to(root).as_posix():f for f in root.rglob("*")if f.is_file()}
    need(set(files)==set(expected)and all(not f.is_symlink()and f.resolve()==f.absolute()and rec(f.read_bytes())==expected[n]for n,f in files.items()),"all actual complete raw "+name)
def current(q,proof):
    olda,oldc,oldr=q["primary"],q["retainedCurrent"],q["retainedJoin"]
    for n,x in [("r99-old-primary.json",olda),("r99-old-adjacent.json",oldc),("r99-old-retained.json",oldr)]:
        need((proof/n).read_bytes()==ser(x),"literal prepared exact original actual "+n)
    b=(proof/"primary-receipt.json").read_bytes();a=strict(b);cd=(proof/"r98-current-receipt.json").read_bytes();c=strict(cd);rd=(proof/"retained-receipt.json").read_bytes();r=strict(rd)
    need(a["phase"]=="corrected"and a["compile"]["exit"]==a["runtime"]["exit"]==0 and a["compile"]["log"]==rec((proof/"compile.log").read_bytes()) and a["runtime"]["log"]==rec((proof/"runtime.log").read_bytes())and a["completeRawMembers"]==len(a["raw"])==671 and a["completeRawBytes"]==sum(v["bytes"]for v in a["raw"].values())==77455752 and (a["oldGapCharts"],a["healthyCharts"],a["oldNoCallPairs"],a["actualTypedDenials"],len(a["orderedMarkers"]),len(a["cpu"]))==(40,4,0,147,227,8),"genuine corrected current raw, typed values and CPU geometry witness")
    need(a["prior"]=={"receipt":q["primaryReceipt"],"literalOldRaw":540,"newActualRaw":131}and all(a[k]==olda[k]for k in ("summary","adapter","deviceLimits","official","independentPureIdeal","cpu")),"exact original old receipt/device/CPU geometry/independent comparator")
    need(all(a["raw"].get(n)==v for n,v in olda["raw"].items()),"literal all540 genuine old raw, no tolerance")
    new={n:v for n,v in a["raw"].items()if n not in olda["raw"]};need(len(new)==131 and [project(s)for s in a["orderedMarkers"]]==olda["orderedMarkers"],"genuine 131 new raw and exact old-to-current marker projection")
    dd=[s for s in a["orderedMarkers"]if s.startswith("R99_DENIAL ")];need(len(dd)==147 and all(re.search(r"\bexpected=([^ ]+)",s)[1]==re.search(r"\bobserved=([^ ]+)",s)[1]and "observed=not-called"not in s for s in dd),"actual all147 observed typed denials, not old sentinels")
    raw_files(proof,"raw",a["raw"]);raw_files(proof,"retained-r98",c["raw"])
    need(all(c[k]==oldc[k]for k in ("raw","orderedMarkers","summary","adapter","deviceLimits","official","independentPureIdeal","completeRawBytes","prior")), "every current adjacent R98 raw/marker literal prior original")
    need(r["raw"]==c["raw"]and r["currentReceipt"]==rec(cd)and (r["actualRetainedRaw"],r["actualRetainedTyped"],r["actualRetainedMarkers"],len(r["private"]))==(597,129,199,2)and r["prior"]==oldr["prior"]and r["actualSoftwareVulkanOnly"]and r["noOlderRuntime"],"actual fresh same-host R98 retained and historical old identities")
    for n in ("compile","runtime","primary-guard","r98-compile","r98-runtime","r98-private-shader","r98-private-witness","r98-guard","retained-guard","primary-host","retained-before-host","retained-after-host","old-actual","archived-prior"):status(proof,n)
    host=(proof/"primary-host.json").read_bytes();need(host==(proof/"retained-before-host.json").read_bytes()==(proof/"retained-after-host.json").read_bytes()and rec(host)==r["sameHost"],"actual same corrected host witness")
    need(a["adapter"]==c["adapter"]and a["official"]["tar"]==c["official"]["tar"]==q["official"]["tar"],"actual same shared r188/software adapter")
    private=[selected(proof,n,t)for n,t in zip(("current-private-shader","current-private-witness"),PRIVATE,strict=True)]
    return {"schema":"tria-r99-corrected-current-join-v1","oldIndependent":ORIGIN["independent"],"oldPrimary":q["primaryReceipt"],"correctedPrimary":rec(b),"literalOldRaw":olda["raw"],"newActualRaw":new,"allCorrectedRaw":a["raw"],"actualTypedDenials":147,"oldNoCallPairs":147,"currentNoCallPairs":0,"markers":a["orderedMarkers"],"cpuCases":len(a["cpu"]),"retainedCurrent":rec(cd),"retainedReceipt":rec(rd),"actualAdjacentRaw":597,"actualAdjacentTyped":129,"actualAdjacentMarkers":199,"privateCurrent":private,"privateAdjacent":r["private"],"sameCorrectedHost":rec(host),"originalOldProviderSuccessDistinct":True,"oldNativeRuntimeRepeated":False,"originalOldZipPhysicallyRereadHere":False,"historicalR96FailureAndSeparateSupplementPreserved":True,"noTolerance":True,"softwareVulkanOnly":True}
def main():
    p=argparse.ArgumentParser();p.add_argument("--owner",type=Path,required=True);p.add_argument("--proof",type=Path);p.add_argument("--prepare",action="store_true");a=p.parse_args()
    q,s=old(lambda n:(a.owner/n).read_bytes())
    if a.proof is None:
        need(not a.prepare,"prepare requires proof directory");print(json.dumps(s,sort_keys=True,indent=2));return
    if a.prepare:
        for n,v in [("r99-old-primary.json",q["primary"]),("r99-old-adjacent.json",q["retainedCurrent"]),("r99-old-retained.json",q["retainedJoin"])]:
            f=a.proof/n;need(not f.exists(),"fresh exact old compact inputs");f.write_bytes(ser(v))
        print(json.dumps(s,sort_keys=True,indent=2));return
    print(json.dumps(current(q,a.proof.resolve()),sort_keys=True,indent=2))
if __name__=="__main__":main()
