#!/usr/bin/env python3
"""R94 exact actual prior producer and accepted-main canonical join: no compilation, pack, or extraction."""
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
    need(len(m)==102 and {n:M(b)for n,b in m.items()}==v["members"],"all102 literal actual prior R93 fresh raw members")
    root="dist/r93-combined-fresh-web/";B=lambda n:m[root+n];s=L(B("strict-receipt.json"))
    need(M(B("strict-receipt.json"))==v["strict"] and M(B("npm/tria-rs-web-1.0.0.tgz"))==v["archive"] and M(B("npm/web-package-report.json"))==v["report"] and M(B("sdk-emission.json"))==v["emission"],"exact actual prior strict/canonical pack/report/emission")
    need(s==v["strictReceipt"] and s["allExact"] and all(s[k]for k in ("newFreshWebCompile","newCanonicalPack","newSdkRuntime","newGpuStrictRunExecuted","newStandaloneStrictRunExecuted","newStudioStrictRunExecuted","priorR91V2PureSupplementRetained","priorR92FreshProducerSuccess","priorR92OldV1FailureRetained","priorR92OldV2CarryforwardRetained","priorR92OrdinaryV1FailureRetained","priorR93OldActualWholeSuccess")),"actual R93 fresh producer success and exact historical failure/carryforward")
    need([s[k]for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","packageMembers","inputCount","outputCount","emittedMembers")]==[883,515,68,58,70,383,11,30] and s["all70Witnesses"] and s["all56RawMarkerGroups"] and s["resolutions"]==["Bundler","NodeNext"],"all actual prior producer counts")
    need(v["origin"]=={'artifact': {'bytes': 6695776, 'sha256': 'e27bf44b34204de08596e3ddca0073912a5fb9a1f73a51a5e12a150087e8953f'}, 'artifactId': 18138124708, 'attempt': 1, 'conclusion': 'success', 'helper': '0aa3a94d5da6ee08b0080fe04f8872b22152246b', 'helperTree': 'aacf8c2cea5d39516aaab2123ce5f357cf4bda41', 'job': 162444887390, 'log': {'bytes': 3815615, 'sha256': '45fb549d45186547687037a6810b9e803eaf4904d5b1254b10302ec3a3c153e1'}, 'run': 52507580669} and v["independentReceipt"]=={'bytes': 1148690, 'sha256': '5cc72d87e797bd5a1fb1122f25c0623f4056e6612b580c43fad306a3eae04b64'},"independently admitted exact prior R93 actual origin")
    for n,k in (("color-range/color-range-join.json","actualSdkOwner"),("pcd-organized/pcd-organized-join.json","actualPcdOwner")):
        need(M(B(n))==v[k] and L(B(n))["allExact"],"exact actual current R93 owner join "+n)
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
    w={k:x for k,x in report.items() if k.endswith("Witness")};need(len(w)==70 and {k:H(C(x))for k,x in w.items()}==v["witnesses"] and {k:x["types"]for k,x in w.items()if "types"in x}==v["strictTypes"],"all70 actual witnesses, prior strict receipts")
    source=B("sdk.log").decode().splitlines();npm=B("npm-consumer.log").decode();lines=npm.splitlines()
    names=[x[1]for n in source if (x:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",n))]
    need(len(names)==883 and H(C(names))==v["sourceTestNamesSha256"],"all883 exact actual prior names")
    taps=[]
    for t in re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm):
        ns=re.findall(r"(?m)^ok \d+ - [^\n]+$",t);need([int(x.split()[1])for x in ns]==list(range(1,len(ns)+1))and not re.search(r"(?m)^not ok ",t),"actual prior TAP named order")
        taps.append(dict(tests=len(ns),namedSha256=H("\n".join(ns).encode())))
    need(taps==v["installedTap"] and len(taps)==68 and sum(x["tests"]for x in taps)==515,"all68 exact prior actual packed suites")
    for tag,q in v["rawMarkerGroups"].items():
        a,b=rows(source,tag,False),rows(lines,tag,True);need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==q,"all prior actual raw logical group "+tag)
    need(len(v["rawMarkerGroups"])==56,"exact 56, including PCD logical TAP continuation")
    dec=json.JSONDecoder();ls=[]
    wanted=[x["scope"] for x in v["lessons"]]
    for match in re.finditer(r'(?m)^\{\n  "scope": ',npm):
        x,_=dec.raw_decode(npm[match.start():])
        if x.get("scope")in wanted:ls.append(dict(scope=x["scope"],canonicalSha256=H(C(x))))
    need(ls==v["lessons"]==s["lessons"] and len(ls)==9,"all nine actual prior lesson objects")
    return dict(pkg=pkg,inv=inv)
def verify(repo,prior_dir):
    r=Path(repo).resolve();p=Path(prior_dir).resolve();here=r/"scripts/r94-sdk-texture-material-uses-old-v2";pin=L((here/"source-pins.json").read_bytes());base=pin["acceptedMain"];c=pin["canonical"]
    b=(here/"prior-r93-scoped-pins.json").read_bytes();need(M(b)=={'bytes': 123920, 'sha256': 'e3e6d193b1f86880727067085d7b2f5731b5f90922c3a3179b62263bd04fcbf2'},"immutable independently admitted full R93 prior actual map")
    v=L(b);proof=verify_scope(r,base,c,members(p),v);pkg,inv=proof["pkg"],proof["inv"]
    accepted=(here/"prior-r93-main-sdk-independent.json").read_bytes();need(M(accepted)==pin["acceptedMainSdkIndependent"]=={'bytes': 36475, 'sha256': '438996649311c02989bab427761e08753aa4886659cd885282b93ff6f86d828d'},"accepted R93 main actual independent SDK")
    main=L(accepted)
    need(main["allExact"] and main["source"]==base and main["tree"]==pin["acceptedMainTree"] and main["mode"]=="main" and main["run"]==52522379645 and main["job"]==162494802952 and main["canonicalArchive"]==v["archive"] and main["canonicalReport"]==v["report"] and main["canonicalEmission"]==v["emission"] and main["sdkTests"]==883 and main["installedTests"]==515 and main["installedTapBlocks"]==68 and main["strictTypeFixtures"]==58 and main["sourceNamedSha256"]==v["sourceTestNamesSha256"] and main["installedTap"]==v["installedTap"] and main["markerGroups"]==v["rawMarkerGroups"] and main["lessons"]==v["lessons"] and main["rawAbi"]==v["rawAbi"] and main["boundInputs"]==383 and main["boundOutputs"]==11 and main["canonicalPackageMapSha256"]==H(C(pkg)) and main["priorR92OrdinaryV1SixNativeClippyFailuresRetained"] and main["priorR93OldWholeSuccess"] and not main["priorFreshOriginalPhysicallyReread"] and main["priorFreshHistoricalStrictAndOwnersReconstructedExact"] and main["priorStandaloneEmissionReconstructedExact"] and all(x["literalEqualCurrent"]for x in main["priorOrdinaryActualLiteralJoin"].values()),"exact accepted main/current prior archive and canonical package continuity")
    return dict(allExact=True,acceptedMainCanonicalIdentityExact=True,priorRawMembers=102,priorPackageFiles=pkg,priorPackageMembers=70,priorInventorySha256=inv,priorInventoryMapSha256=H(C(pkg)),priorActualOrigin=pin["priorFresh"],priorIndependentMainReceipt=M(accepted),priorActualStrict=v["strict"],priorActualEmission=v["emission"],priorCanonicalArchive=v["archive"],priorCanonicalReport=v["report"],priorMarkerGroups=56,priorWitnesses=70,priorLessons=9,priorInputCount=383,priorOutputCount=11,priorR91V2PureSupplementRetained=True,priorR92FreshProducerSuccess=True,priorR92OldV1FailureRetained=True,priorR92OldV2CarryforwardRetained=True,priorR92OrdinaryV1FailureRetained=True,priorR93OldWholeSuccess=True,newWebBuild=False,newPack=False)
