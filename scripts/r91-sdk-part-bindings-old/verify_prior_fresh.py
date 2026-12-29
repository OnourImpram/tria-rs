#!/usr/bin/env python3
"""R91 exact prior producer reuse: no compilation, pack, or extraction."""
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
    need(len(m)==99 and {n:M(b)for n,b in m.items()}==v["members"],"all99 exact original R90 V2 prior raw members")
    root="dist/r90-combined-fresh-web/";B=lambda n:m[root+n];s=L(B("strict-receipt.json"))
    need(M(B("strict-receipt.json"))==v["strict"] and M(B("npm/tria-rs-web-1.0.0.tgz"))==v["archive"] and M(B("npm/web-package-report.json"))==v["report"] and M(B("sdk-emission.json"))==v["emission"],"prior exact actual strict/canonical pack/report/emission")
    need(s["allExact"] and not s["newFreshWebCompile"] and s["newCanonicalPack"] and s["newSdkRuntime"] and s["priorR90V1WholeFailureRetained"] and s["priorR90V1FreshWebActualReused"] and s["priorR90V1SourceEmissionActualReused"] and s["priorR90V1StudioActualReused"] and s["priorR90V1NativeActualRetained"],"truthful prior whole V1 failure/current V2 source+pack success and exact V1 producer reuse")
    need([s[k] for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","packageMembers","inputCount","outputCount","emittedMembers")]==[837,469,62,54,70,368,11,30] and s["all64Witnesses"] and s["all50RawMarkerGroups"] and s["resolutions"]==["Bundler","NodeNext"] and M(B("prior-v1-reuse.json"))==v["priorReuseReceipt"] and M(B("studio-reused-v1.json"))==v["priorStudioReuseReceipt"],"exact complete prior producer counts and reuse receipts")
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
    w={k:x for k,x in report.items() if k.endswith("Witness")};need(len(w)==64 and {k:H(C(x))for k,x in w.items()}==v["witnesses"] and {k:x["types"]for k,x in w.items()if "types"in x}==v["strictTypes"],"all64 actual witnesses, prior strict receipts")
    source=B("sdk.log").decode().splitlines();npm=B("npm-consumer.log").decode();lines=npm.splitlines()
    names=[x[1]for n in source if (x:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",n))]
    need(len(names)==837 and H(C(names))==v["sourceTestNamesSha256"],"all837 exact actual prior names")
    taps=[]
    for t in re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm):
        ns=re.findall(r"(?m)^ok \d+ - [^\n]+$",t);need([int(x.split()[1])for x in ns]==list(range(1,len(ns)+1))and not re.search(r"(?m)^not ok ",t),"actual prior TAP named order")
        taps.append(dict(tests=len(ns),namedSha256=H("\n".join(ns).encode())))
    need(taps==v["installedTap"] and len(taps)==62 and sum(x["tests"]for x in taps)==469,"all62 exact prior actual packed suites")
    for tag,q in v["rawMarkerGroups"].items():
        a,b=rows(source,tag,False),rows(lines,tag,True);need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==q,"all prior actual raw logical group "+tag)
    need(len(v["rawMarkerGroups"])==50,"exact 50, including PCD logical TAP continuation")
    dec=json.JSONDecoder();ls=[]
    wanted=[x["scope"] for x in v["lessons"]]
    for match in re.finditer(r'(?m)^\{\n  "scope": ',npm):
        x,_=dec.raw_decode(npm[match.start():])
        if x.get("scope")in wanted:ls.append(dict(scope=x["scope"],canonicalSha256=H(C(x))))
    need(ls==v["lessons"]==s["lessons"] and len(ls)==9,"all nine actual prior lesson objects")
    return dict(pkg=pkg,inv=inv)
def verify(repo,prior_dir):
    r=Path(repo).resolve();p=Path(prior_dir).resolve();here=r/"scripts/r91-sdk-part-bindings-old";pin=L((here/"source-pins.json").read_bytes());base=pin["acceptedMain"];c=pin["canonical"]
    b=(here/"prior-r90-scoped-pins.json").read_bytes()
    need(M(b)==dict(bytes=65438,sha256="73a9f93aa7e16406b3848e9bdb063cd9a539a9506141ec48b9ad086a2860f63b"),"immutable independent full R90 prior map")
    v=L(b);proof=verify_scope(r,base,c,members(p),v);pkg,inv=proof["pkg"],proof["inv"]
    accepted=(here/"prior-r90-main-sdk-independent.json").read_bytes();need(M(accepted)==pin["acceptedMainSdkIndependent"],"accepted R90 main actual independent SDK binding")
    main=L(accepted)
    need(main["allExact"] and main["source"]==base and main["tree"]==pin["acceptedMainTree"] and main["canonicalArchive"]==v["archive"] and main["canonicalReport"]==v["report"] and main["canonicalEmission"]==v["emission"] and main["sdkTests"]==837 and main["installedTests"]==469 and main["installedTapBlocks"]==62 and main["strictTypeFixtures"]==54 and main["sourceNamedSha256"]==v["sourceTestNamesSha256"] and main["installedTap"]==v["installedTap"] and main["markerGroups"]==v["rawMarkerGroups"] and main["lessons"]==v["lessons"] and main["rawAbi"]==v["rawAbi"] and main["boundInputs"]==368 and main["boundOutputs"]==11,"exact main-to-prior canonical package, names and marker groups")
    return dict(allExact=True,acceptedMainCanonicalIdentityExact=True,priorRawMembers=99,priorPackageFiles=pkg,priorPackageMembers=70,priorInventorySha256=inv,priorInventoryMapSha256=H(C(pkg)),priorActualOrigin=pin["priorV2"],priorIndependentMainReceipt=M(accepted),priorActualStrict=v["strict"],priorActualEmission=v["emission"],priorCanonicalArchive=v["archive"],priorCanonicalReport=v["report"],priorMarkerGroups=50,priorWitnesses=64,priorLessons=9,priorInputCount=368,priorOutputCount=11,priorR90V1FailureRetained=True,priorR90V1ActualReused=True,newWebBuild=False,newPack=False)
