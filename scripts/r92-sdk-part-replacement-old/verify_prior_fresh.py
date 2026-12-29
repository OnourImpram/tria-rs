#!/usr/bin/env python3
"""R92 exact prior producer and supplemental reuse: no compilation, pack, or extraction."""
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
    need(not splits or splits==["CPU","GPU-capable CPU"],"only exactly expected two PCD continuations")
    return res
def verify_scope(r,base,c,m,v):
    need(len(m)==106 and {n:M(b)for n,b in m.items()}==v["members"],"all106 exact original R91 V2 prior raw members")
    root="dist/r91-combined-fresh-web/";B=lambda n:m[root+n];s=L(B("strict-supplement.json"))
    need(M(B("strict-supplement.json"))==v["strict"] and M(B("npm/tria-rs-web-1.0.0.tgz"))==v["archive"] and M(B("npm/web-package-report.json"))==v["report"] and M(B("sdk-emission.json"))==v["emission"],"prior exact actual strict/canonical pack/report/emission")
    need(s==v["strictReceipt"] and s["allExact"] and all(not s[k]for k in ("newFreshWebCompile","newCanonicalPack","newSdkRuntime","newStudioBuild","newStudioStrictRunExecuted","newTscEmission","newBrowserObservation","newNativeObservation")) and all(s[k]for k in ("newPureGlobalReplay","newPlyPureSupplement","newStudioPureReuse","priorV1WholeFailureRetained","priorV1GlobalStrictNeverExecuted","noOriginalV1GlobalStrictReceiptFabricated","priorV1ActualWebCompileReused","priorV1ActualPackReused","priorV1ActualSdkRuntimeReused","priorV1ActualSdkHardSuccess","priorV1ActualStudioScopeReused","priorV1PlyOwnerHardFailed")),"truthful actual V1 producer and SDK/Studio success, whole V1 failure preserved; V2 pure supplement only")
    need([s[k]for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","packageMembers","inputCount","outputCount","emittedMembers")]==[851,483,64,55,70,371,11,30] and s["all66Witnesses"] and s["all52RawMarkerGroups"] and s["resolutions"]==["Bundler","NodeNext"],"exact complete prior actual producer counts")
    need(v["origin"]=={'archive': {'bytes': 6559703, 'sha256': '55bc9912fd92e8ccb0f6953d69e8cd002685a939267d5fb441377401ca79073f'}, 'artifact': 18118777212, 'artifactName': 'r91-combined-fresh-web-v2-supplemental', 'attempt': 1, 'conclusion': 'success', 'helper': 'b469b7ef63e306474fcf7a04d537d65bf91fb212', 'helperTree': 'e8a4be218d69f922dc7e8f5335c56468c85527ee', 'job': 162286323321, 'log': {'bytes': 124121, 'sha256': '7093f4b8ae47232a3b3ddcfa670a2f6ddd89edbae0ddc2c9a37975d70055b859'}, 'run': 52459996179} and v["priorV1Original"]=={'bytes': 6536402, 'sha256': '9a58b7912f860f821c264328bd8a82547b3c0620014a6e52038d871e3443ba90'} and v["priorV1ScopedIndependentReceipt"]=={'bytes': 278312, 'sha256': 'dd0add58c5fec5390e9034ebae5b6c3987cc0fdc3049b50f86d6019605770c8a'},"exact historical V1/V2 immutable original provenance")
    for n,k in (("part-bindings/part-bindings-join.json","actualSdkOwner"),("prior-v1-hydration.json","priorHydration"),("studio-reused-v1.json","studioPureReuse"),("ply-connectivity/ply-connectivity-join.json","plyPureSupplement")):
        need(M(B(n))==v[k],"exact prior actual scope and pure supplement "+n)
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
    w={k:x for k,x in report.items() if k.endswith("Witness")};need(len(w)==66 and {k:H(C(x))for k,x in w.items()}==v["witnesses"] and {k:x["types"]for k,x in w.items()if "types"in x}==v["strictTypes"],"all66 actual witnesses, prior strict receipts")
    source=B("sdk.log").decode().splitlines();npm=B("npm-consumer.log").decode();lines=npm.splitlines()
    names=[x[1]for n in source if (x:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",n))]
    need(len(names)==851 and H(C(names))==v["sourceTestNamesSha256"],"all851 exact actual prior names")
    taps=[]
    for t in re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm):
        ns=re.findall(r"(?m)^ok \d+ - [^\n]+$",t);need([int(x.split()[1])for x in ns]==list(range(1,len(ns)+1))and not re.search(r"(?m)^not ok ",t),"actual prior TAP named order")
        taps.append(dict(tests=len(ns),namedSha256=H("\n".join(ns).encode())))
    need(taps==v["installedTap"] and len(taps)==64 and sum(x["tests"]for x in taps)==483,"all64 exact prior actual packed suites")
    for tag,q in v["rawMarkerGroups"].items():
        a,b=rows(source,tag,False),rows(lines,tag,True);need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==q,"all prior actual raw logical group "+tag)
    need(len(v["rawMarkerGroups"])==52,"exact 52, including PCD logical TAP continuation")
    dec=json.JSONDecoder();ls=[]
    wanted=[x["scope"] for x in v["lessons"]]
    for match in re.finditer(r'(?m)^\{\n  "scope": ',npm):
        x,_=dec.raw_decode(npm[match.start():])
        if x.get("scope")in wanted:ls.append(dict(scope=x["scope"],canonicalSha256=H(C(x))))
    need(ls==v["lessons"]==s["lessons"] and len(ls)==9,"all nine actual prior lesson objects")
    return dict(pkg=pkg,inv=inv)
def verify(repo,prior_dir):
    r=Path(repo).resolve();p=Path(prior_dir).resolve();here=r/"scripts/r92-sdk-part-replacement-old";pin=L((here/"source-pins.json").read_bytes());base=pin["acceptedMain"];c=pin["canonical"]
    b=(here/"prior-r91-scoped-pins.json").read_bytes()
    need(M(b)=={'bytes': 77026, 'sha256': 'e23f37700badfe0ce6872d88425450848b83baf25e0c06c04e4c714898616ccc'},"immutable independent full R91 prior map")
    v=L(b);proof=verify_scope(r,base,c,members(p),v);pkg,inv=proof["pkg"],proof["inv"]
    accepted=(here/"prior-r91-main-sdk-independent.json").read_bytes();need(M(accepted)==pin["acceptedMainSdkIndependent"],"accepted R91 main actual independent SDK binding")
    main=L(accepted)
    need(main["allExact"] and main["source"]==base and main["tree"]==pin["acceptedMainTree"] and main["canonicalArchive"]==v["archive"] and main["canonicalReport"]==v["report"] and main["canonicalEmission"]==v["emission"] and main["sdkTests"]==851 and main["installedTests"]==483 and main["installedTapBlocks"]==64 and main["strictTypeFixtures"]==55 and main["sourceNamedSha256"]==v["sourceTestNamesSha256"] and main["installedTap"]==v["installedTap"] and main["markerGroups"]==v["rawMarkerGroups"] and main["lessons"]==v["lessons"] and main["rawAbi"]==v["rawAbi"] and main["boundInputs"]==371 and main["boundOutputs"]==11,"exact main-to-prior canonical package, names and marker groups")
    return dict(allExact=True,acceptedMainCanonicalIdentityExact=True,priorRawMembers=106,priorPackageFiles=pkg,priorPackageMembers=70,priorInventorySha256=inv,priorInventoryMapSha256=H(C(pkg)),priorActualOrigin=pin["priorV2"],priorIndependentMainReceipt=M(accepted),priorActualStrict=v["strict"],priorActualEmission=v["emission"],priorCanonicalArchive=v["archive"],priorCanonicalReport=v["report"],priorMarkerGroups=52,priorWitnesses=66,priorLessons=9,priorInputCount=371,priorOutputCount=11,priorR91V1FailureRetained=True,priorR91V1ActualReused=True,priorR91V2PureSupplementSuccess=True,newWebBuild=False,newPack=False)
