#!/usr/bin/env python3
"""R95 exact actual prior producer and accepted-main canonical join: no compilation, pack, or extraction."""
import hashlib,io,json,re,subprocess,tarfile
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda v:json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def need(x,m):
    if not x:raise ValueError(m)
def L(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def direct(r,rev,n):return subprocess.check_output(["git","-C",str(r),"show",rev+":"+n])
def members(r):
    out={}
    for p in sorted(r.rglob("*")):
        need(not p.is_symlink(),"unsafe prior raw member")
        if p.is_file():out[p.relative_to(r).as_posix()]=p.read_bytes()
    need(len(out)==len({n.casefold() for n in out}),"distinct prior raw paths")
    return out
def rows(lines,tag,tap):
    lead="# " if tap else "";prefix=lead+tag+" ";limit=65536+len(lead);res=[];splits=[]
    for i,line in enumerate(lines):
        if not line.startswith(prefix):continue
        x=line[len(prefix):]
        if tag=="R89_PCD_EXPORT_WEB" and len(line.encode())==limit and '"case":"healthy"' in x:
            need(x.count('"frame":"')==1 and ',"glb":"' not in x and i+1<len(lines),"exact scoped PCD boundary")
            a=x.split('"frame":"',1)[1];y=lines[i+1]
            need(re.fullmatch(r"[0-9a-f]+",a) and len(a)<61440 and y.startswith(lead) and len(y.encode())<limit and re.fullmatch(r'[0-9a-f]+","glb":"[0-9a-f]+"}',y[len(lead):]),"exact PCD full hex continuation")
            x+=y[len(lead):];splits.append(L(x)["entry"])
        if tag=="R89_PCD_EXPORT_WEB":
            obj=L(x)
            if obj["case"]=="healthy":need(len(obj["frame"])==61440 and re.fullmatch(r"[0-9a-f]+",obj["frame"])and re.fullmatch(r"[0-9a-f]+",obj["glb"]),"complete healthy PCD logical row")
        res.append(x)
    if tag=="R94_TEXTURE_USES_WEB":
        need(len(res)==8,"exact eight prior R94 texture logical rows")
        b=[];edits=[]
        for line in res:
            if '"case":"control"' not in line:
                need("\\" not in line and len(line.encode())<65536,"no non-control R94 reporter escapes");b.append(line);continue
            begin,end=',"json":"','","oldRemoveCount":'
            need(len(line.encode())<65536 and line.count(begin)==line.count(end)==1,"exact unsplit R94 embedded JSON field")
            lo=line.index(begin)+len(begin);hi=line.index(end,lo);field=line[lo:hi]
            count=480 if tap else 240
            need("\\" not in line[:lo] and "\\" not in line[hi:] and field.count("\\")==count,"exact only prior control field escape")
            if tap:
                need(field.count("\\\\")==240,"exact paired R94 transport")
                restored=field.replace("\\\\","\\")
                need(restored.replace("\\","\\\\")==field and restored.count("\\")==240,"literal field inverse")
            else:restored=field
            x=line[:lo]+restored+line[hi:];r=L(x)
            need(r["case"]=="control" and r["entry"]==("CPU","GPU-capable CPU")[len(edits)] and isinstance(L(r["gold"]["json"]),dict) and json.dumps(r,separators=(",",":"),ensure_ascii=False)==x,"exact complete retained R94 logical row")
            b.append(x);edits.append(r["entry"])
        need(edits==["CPU","GPU-capable CPU"],"exact two prior R94 controls");res=b
    need(not splits or splits==["CPU","GPU-capable CPU"],"only exactly expected two PCD continuations")
    return res
def verify_scope(r,base,c,m,v):
    need(len(m)==109 and {n:M(b)for n,b in m.items()}==v["members"],"all109 literal actual prior R94 fresh raw members")
    root="dist/r94-combined-fresh-web/";B=lambda n:m[root+n];s=L(B("strict-receipt.json"))
    need(M(B("strict-receipt.json"))==v["strict"] and M(B("npm/tria-rs-web-1.0.0.tgz"))==v["archive"] and M(B("npm/web-package-report.json"))==v["report"] and M(B("sdk-emission.json"))==v["emission"],"exact actual prior strict/canonical pack/report/emission")
    need(s==v["strictReceipt"] and s["allExact"] and all(s[k] for k in ("newFreshWebCompile","newCanonicalPack","newSdkRuntime","newStandaloneStrictRunExecuted","priorR91V2PureSupplementRetained","priorR92FreshProducerSuccess","priorR92OldV1FailureRetained","priorR92OldV2CarryforwardRetained","priorR92OrdinaryV1FailureRetained","priorR93OldActualWholeSuccess","priorR94OldV1FailureRetained","priorR94OldV2ActualSuccess","priorR94FreshV1CanonicalPackSuccess","priorR94FreshV1FocusedSourceStrictMissing","priorR94FreshV1Original56Exact","priorR94FreshV1OriginalWholeFailureRetained","priorGpuStrictActualReused","v1All58MarkerGroupsLiteral","v1All72WitnessesLiteral","v1AllNineLessonSemanticsLiteral","studioOwnerSeparateJobHardJoinRequired")) and not any(s[k] for k in ("newGpuStrictRunExecuted","newStudioStrictRunExecuted","priorR93PriorArchiveRepeatedDownload")) and s["priorR94FreshV1PassedSourceTests"]==898,"actual R94 V2 producer, retained V1 failure, prior GPU strict only and exact historical gates")
    need([s[k]for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","packageMembers","inputCount","outputCount","emittedMembers")]==[899,531,70,60,70,390,11,30] and s["all72Witnesses"] and s["all58RawMarkerGroups"] and s["resolutions"]==["Bundler","NodeNext"],"all actual prior producer counts")
    need(v["origin"]=={'artifact': {'bytes': 6858898, 'sha256': '1e4658f52636685be798da91b3fe62da668bc3039f87409ff7b982cf9ea351a5'}, 'artifactId': 18155294526, 'attempt': 1, 'conclusion': 'success', 'helper': 'a36d56fc0d3b0528568466151aa1d4c3f919e119', 'helperTree': '5966ee96e1903b33fadac620b6d0377f601c10fb', 'job': 162587805235, 'log': {'bytes': 4140509, 'sha256': 'edbc32376763f25a4c81810cd0fcbbaf625f62148cf32b5b954653d6385e372c'}, 'run': 52549495373} and v["independentReceipt"]=={'bytes': 920407, 'sha256': 'd0839de5d09aa1af3a98d049a69a30888218a98facde97a5c03e804568bcf85b'},"independently admitted exact prior R94 actual origin")
    for n,k in (("texture-material-uses/texture-material-uses-join.json","actualSdkOwner"),("ply-edge-export/ply-edge-export-join.json","actualPlyOwner")):
        need(M(B(n))==v[k] and L(B(n))["allExact"],"exact actual current R94 owner join "+n)
    need(M(B("prior-web-v1-carry.json"))==v["priorR94FreshV1Carry"],"literal archived prior V1 failure carry")
    need(L(m["packages/tria-web/wasm/BUILD_BINDING.json"])==v["binding"] and s["bindingSha256"]==H(m["packages/tria-web/wasm/BUILD_BINDING.json"]),"exact prior actual full binding")
    for n,q in v["generated"].items():need(M(m[n])==q and m[n]==direct(r,base,n)==direct(r,c,n)==(r/n).read_bytes(),"accepted main generated literal "+n)
    report=L(B("npm/web-package-report.json"));emission=L(B("sdk-emission.json"));pkg={}
    with tarfile.open(fileobj=io.BytesIO(B("npm/tria-rs-web-1.0.0.tgz")),mode="r:gz")as t:
        for f in t:
            n=f.name.removeprefix("package/");need(f.isfile() and f.name.startswith("package/") and all(x not in ("",".","..")for x in n.split("/")) and "\\" not in n and n not in pkg and n.casefold() not in {x.casefold() for x in pkg},"exact regular canonical member")
            b=t.extractfile(f).read();need(f.size==len(b) and M(b)==v["packageFiles"][n],"exact canonical member bytes "+n);pkg[n]=M(b)
            if not n.startswith("dist/"):
                n0="packages/tria-web/"+n;need(b==direct(r,base,n0)==direct(r,c,n0)==(r/n0).read_bytes(),"accepted main and canonical tracked package member "+n)
    need(len(pkg)==70 and pkg==v["packageFiles"] and {x["path"]:dict(bytes=x["bytes"],sha256=x["sha256"])for x in report["files"]}==pkg and sum(x["bytes"]for x in pkg.values())==report["unpackedBytes"],"all70 exact package rows/bytes")
    inv=H(C([[n,x["sha256"]]for n,x in sorted(pkg.items())]));need(inv==s["installedInventorySha256"],"canonical inventory hash definition")
    need(len(emission["sourceHashes"])==10 and len(emission["outputHashes"])==30 and all(pkg[n]["sha256"]==h for n,h in {**emission["sourceHashes"],**emission["outputHashes"]}.items()) and emission["compiler"]=="Version 6.0.2","all actual 10 source and 30 emitted")
    w={k:x for k,x in report.items() if k.endswith("Witness")};need(len(w)==72 and {k:H(C(x))for k,x in w.items()}==v["witnesses"] and {k:x["types"]for k,x in w.items()if "types"in x}==v["strictTypes"],"all72 actual witnesses, prior strict receipts")
    source=B("sdk.log").decode().splitlines();npm=B("npm-consumer.log").decode();lines=npm.splitlines()
    names=[x[1]for n in source if (x:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",n))]
    need(len(names)==899 and H(C(names))==v["sourceTestNamesSha256"],"all899 exact actual prior names")
    taps=[]
    for t in re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm):
        ns=re.findall(r"(?m)^ok \d+ - [^\n]+$",t);need([int(x.split()[1])for x in ns]==list(range(1,len(ns)+1))and not re.search(r"(?m)^not ok ",t),"actual prior TAP named order")
        taps.append(dict(tests=len(ns),namedSha256=H("\n".join(ns).encode())))
    need(taps==v["installedTap"] and len(taps)==70 and sum(x["tests"]for x in taps)==531,"all70 exact prior actual packed suites")
    for tag,q in v["rawMarkerGroups"].items():
        a,b=rows(source,tag,False),rows(lines,tag,True);need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==q,"all prior actual raw logical group "+tag)
    need(len(v["rawMarkerGroups"])==58,"exact 58, PCD logical TAP continuation and R94 embedded JSON transport")
    dec=json.JSONDecoder();ls=[]
    wanted=[x["scope"] for x in v["lessons"]]
    for match in re.finditer(r'(?m)^\{\n  "scope": ',npm):
        x,_=dec.raw_decode(npm[match.start():])
        if x.get("scope")in wanted:ls.append(dict(scope=x["scope"],canonicalSha256=H(C(x))))
    need(ls==v["lessons"]==s["lessons"] and len(ls)==9,"all nine actual prior lesson objects")
    return dict(pkg=pkg,inv=inv)
def verify(repo,prior_dir):
    r=Path(repo).resolve();p=Path(prior_dir).resolve();here=r/"scripts/r95-sdk-vertex-attribute-range-old";pin=L((here/"source-pins.json").read_bytes());base=pin["acceptedMain"];c=pin["canonical"]
    b=(here/"prior-r94-scoped-pins.json").read_bytes();need(M(b)=={'bytes': 130265, 'sha256': '2aac63c423bee68988e9321e6c30f6c45c5601e14ad35c7db05922995b072353'},"immutable full R94 prior actual map")
    v=L(b);proof=verify_scope(r,base,c,members(p),v);pkg,inv=proof["pkg"],proof["inv"]
    accepted=(here/"prior-r94-main-sdk-independent.json").read_bytes();need(M(accepted)==pin["acceptedMainSdkIndependent"]=={'bytes': 36353, 'sha256': '4cea28f35efe38e51f9b6c43dcfad9f33e0ff918da3ca91f0a93ae067f929797'},"exact accepted main independent SDK")
    main=L(accepted)
    need(main["allExact"] and main["source"]==base and main["tree"]==pin["acceptedMainTree"] and main["mode"]=="main" and main["run"]==52562774195 and main["job"]==162634077490 and main["canonicalArchive"]==v["archive"] and main["canonicalReport"]==v["report"] and main["canonicalEmission"]==v["emission"] and main["sdkTests"]==899 and main["installedTests"]==531 and main["installedTapBlocks"]==70 and main["strictTypeFixtures"]==60 and main["sourceNamedSha256"]==v["sourceTestNamesSha256"] and main["installedTap"]==v["installedTap"] and main["markerGroups"]==v["rawMarkerGroups"] and main["lessons"]==v["lessons"] and main["rawAbi"]==v["rawAbi"] and main["boundInputs"]==390 and main["boundOutputs"]==11 and main["canonicalPackageMapSha256"]==H(C(pkg)) and main["priorR92OrdinaryV1SixNativeClippyFailuresRetained"] and main["priorR94OldV1FailureRetained"] and main["priorR94OldV2ActualSuccess"] and main["priorR94FreshV1OriginalWholeFailureRetained"] and main["priorR94FreshV2ActualSuccess"] and main["priorGpuStrictActualReused"],"exact accepted-main/current prior archive and canonical package continuity")
    return dict(allExact=True,acceptedMainCanonicalIdentityExact=True,priorRawMembers=109,priorPackageFiles=pkg,priorPackageMembers=70,priorInventorySha256=inv,priorInventoryMapSha256=H(C(pkg)),priorActualOrigin=pin["priorFresh"],priorIndependentMainReceipt=M(accepted),priorActualStrict=v["strict"],priorActualEmission=v["emission"],priorCanonicalArchive=v["archive"],priorCanonicalReport=v["report"],priorMarkerGroups=58,priorWitnesses=72,priorLessons=9,priorInputCount=390,priorOutputCount=11,priorR91V2PureSupplementRetained=True,priorR92FreshProducerSuccess=True,priorR92OldV1FailureRetained=True,priorR92OldV2CarryforwardRetained=True,priorR92OrdinaryV1FailureRetained=True,priorR93OldWholeSuccess=True,priorR94OldV1FailureRetained=True,priorR94OldV2ActualSuccess=True,priorR94FreshV1OriginalWholeFailureRetained=True,priorR94FreshV2ActualSuccess=True,priorGpuStrictActualReused=True,newWebBuild=False,newPack=False)
