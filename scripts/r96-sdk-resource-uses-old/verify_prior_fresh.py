#!/usr/bin/env python3
"""R96 exact actual prior producer and accepted-main canonical join: no compilation, pack, or extraction."""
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
    need(len(m)==108 and {n:M(b)for n,b in m.items()}==v["members"],"all108 literal actual prior R95 fresh raw members")
    root="dist/r95-combined-fresh-web/";B=lambda n:m[root+n];s=L(B("strict-receipt.json"))
    need(M(B("strict-receipt.json"))==v["strict"] and M(B("npm/tria-rs-web-1.0.0.tgz"))==v["archive"] and M(B("npm/web-package-report.json"))==v["report"] and M(B("sdk-emission.json"))==v["emission"],"exact actual prior strict/canonical pack/report/emission")
    need(s==v["strictReceipt"] and all(s[k]for k in ("allExact","newFreshWebCompile","newCanonicalPack","newSdkRuntime","newGpuStrictRunExecuted","newStandaloneStrictRunExecuted","studioOwnerSeparateJobHardJoinRequired","priorR91V2PureSupplementRetained","priorR92FreshProducerSuccess","priorR92OldV1FailureRetained","priorR92OldV2CarryforwardRetained","priorR92OrdinaryV1FailureRetained","priorR93OldActualWholeSuccess","priorR94FreshV1OriginalWholeFailureRetained","priorR94FreshV2ActualSuccess","priorR94OldV1FailureRetained","priorR94OldV2ActualSuccess","priorR94Original109ArchiveMembersExact","priorR94PriorGpuStrictActualReused","priorR95OldV1FailureRetained","priorR95OldV2ActualSuccess","priorR95OldV3ActualSuccess")) and not s["newStudioStrictRunExecuted"],"actual complete R95 producer and earlier old failures continued")
    need([s[k]for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","packageMembers","inputCount","outputCount","emittedMembers")]==[915,547,72,62,70,398,11,30] and s["all74Witnesses"] and s["all60RawMarkerGroups"] and s["resolutions"]==["Bundler","NodeNext"],"all actual R95 producer counts")
    need(v["origin"]=={'artifact': {'bytes': 6896794, 'sha256': '0d630dd9e367c459ed39f4b89d60eaa5f41c1a1052167206faaeea8260a443b9'}, 'artifactId': 18173687890, 'attempt': 1, 'conclusion': 'success', 'helper': 'a86d457707efead56cd057b21d0b69aea4713b07', 'helperTree': '9aee07d7f21a3da89a9106624467afc4aca76c4e', 'job': 162731472570, 'log': {'bytes': 4500220, 'sha256': '2e12cd6cfc0e77fe60cac2699c0ce127aaa41197cf3752c6453869be036de300'}, 'run': 52590797854} and v["independentReceipt"]=={'bytes': 723105, 'sha256': 'fb8b9417b296fd183112b7951e8be5c8aaacb7e07cf21039b2a9301770f794c2'},"independently admitted R95 actual origin")
    for n,k in (("vertex-attribute-range/vertex-attribute-range-join.json","actualSdkOwner"),("xyz-import/xyz-import-join.json","actualXyzOwner")):
        need(M(B(n))==v[k] and L(B(n))["allExact"],"exact actual independently verified R95 owner joins "+n)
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
    w={k:x for k,x in report.items() if k.endswith("Witness")};need(len(w)==74 and {k:H(C(x))for k,x in w.items()}==v["witnesses"] and {k:x["types"]for k,x in w.items()if "types"in x}==v["strictTypes"],"all74 actual witnesses, prior strict receipts")
    source=B("sdk.log").decode().splitlines();npm=B("npm-consumer.log").decode();lines=npm.splitlines()
    names=[x[1]for n in source if (x:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",n))]
    need(len(names)==915 and H(C(names))==v["sourceTestNamesSha256"],"all915 exact actual prior names")
    taps=[]
    for t in re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm):
        ns=re.findall(r"(?m)^ok \d+ - [^\n]+$",t);need([int(x.split()[1])for x in ns]==list(range(1,len(ns)+1))and not re.search(r"(?m)^not ok ",t),"actual prior TAP named order")
        taps.append(dict(tests=len(ns),namedSha256=H("\n".join(ns).encode())))
    need(taps==v["installedTap"] and len(taps)==72 and sum(x["tests"]for x in taps)==547,"all72 exact prior actual packed suites")
    for tag,q in v["rawMarkerGroups"].items():
        a,b=rows(source,tag,False),rows(lines,tag,True);need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==q,"all prior actual raw logical group "+tag)
    need(len(v["rawMarkerGroups"])==60,"exact 60, PCD logical TAP continuation and R94 embedded JSON transport")
    dec=json.JSONDecoder();ls=[]
    wanted=[x["scope"] for x in v["lessons"]]
    for match in re.finditer(r'(?m)^\{\n  "scope": ',npm):
        x,_=dec.raw_decode(npm[match.start():])
        if x.get("scope")in wanted:ls.append(dict(scope=x["scope"],canonicalSha256=H(C(x))))
    need(ls==v["lessons"]==s["lessons"] and len(ls)==9,"all nine actual prior lesson objects")
    return dict(pkg=pkg,inv=inv)
def verify(repo,prior_dir):
    r=Path(repo).resolve();p=Path(prior_dir).resolve();here=r/"scripts/r96-sdk-resource-uses-old";pin=L((here/"source-pins.json").read_bytes());base=pin["acceptedMain"];c=pin["canonical"]
    b=(here/"prior-r95-scoped-pins.json").read_bytes();need(M(b)=={'bytes': 127647, 'sha256': 'c00bb16b1ae7efcd25fdd2618a490e9404c48b8766ea5d8e6744727180fb2b26'},"immutable complete R95 prior actual compact map")
    v=L(b);proof=verify_scope(r,base,c,members(p),v);pkg,inv=proof["pkg"],proof["inv"]
    accepted=(here/"prior-r95-main-sdk-independent.json").read_bytes();need(M(accepted)==pin["acceptedMainSdkIndependent"]=={'bytes': 37084, 'sha256': 'c11be01204ef35f716c99ae10c00be87559d5ccf05c48ef638c79a5945d4ee62'},"exact accepted main independent SDK")
    main=L(accepted)
    need(main["allExact"] and main["source"]==base and main["tree"]==pin["acceptedMainTree"] and main["mode"]=="main" and main["run"]==52600479295 and main["job"]==162764777111 and main["canonicalArchive"]==v["archive"] and main["canonicalReport"]==v["report"] and main["canonicalEmission"]==v["emission"] and main["sdkTests"]==915 and main["installedTests"]==547 and main["installedTapBlocks"]==72 and main["strictTypeFixtures"]==62 and main["sourceNamedSha256"]==v["sourceTestNamesSha256"] and main["installedTap"]==v["installedTap"] and main["markerGroups"]==v["rawMarkerGroups"] and main["lessons"]==v["lessons"] and main["rawAbi"]==v["rawAbi"] and main["boundInputs"]==398 and main["boundOutputs"]==11 and main["canonicalPackageMapSha256"]==H(C(pkg)) and all(main[k]for k in ("priorR92OrdinaryV1SixNativeClippyFailuresRetained","priorR94OldV1FailureRetained","priorR94OldV2ActualSuccess","priorR94FreshV1OriginalWholeFailureRetained","priorR94FreshV2ActualSuccess","priorR94PriorGpuStrictActualReused","priorR95OldV1FailureRetained","priorR95OldV2ActualSuccess","priorR95OldV3ActualSuccess","currentCorrectedGpuStrictActual")),"exact accepted-main/current prior archive and canonical package continuity")
    return dict(allExact=True,acceptedMainCanonicalIdentityExact=True,priorRawMembers=108,priorPackageFiles=pkg,priorPackageMembers=70,priorInventorySha256=inv,priorInventoryMapSha256=H(C(pkg)),priorActualOrigin=pin["priorFresh"],priorIndependentMainReceipt=M(accepted),priorActualStrict=v["strict"],priorActualEmission=v["emission"],priorCanonicalArchive=v["archive"],priorCanonicalReport=v["report"],priorMarkerGroups=60,priorWitnesses=74,priorLessons=9,priorInputCount=398,priorOutputCount=11,priorR91V2PureSupplementRetained=True,priorR92FreshProducerSuccess=True,priorR92OldV1FailureRetained=True,priorR92OldV2CarryforwardRetained=True,priorR92OrdinaryV1FailureRetained=True,priorR93OldWholeSuccess=True,priorR94OldV1FailureRetained=True,priorR94OldV2ActualSuccess=True,priorR94FreshV1OriginalWholeFailureRetained=True,priorR94FreshV2ActualSuccess=True,priorR94PriorGpuStrictActualReused=True,priorR95OldV1FailureRetained=True,priorR95OldV2ActualSuccess=True,priorR95OldV3ActualSuccess=True,priorR95CorrectedGpuStrictActual=True,newWebBuild=False,newPack=False)
