#!/usr/bin/env python3
"""R97 exact actual prior scoped producer and accepted-main canonical join: no compilation, pack, or extraction."""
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
LEGACY_PIN={'bytes': 37640, 'sha256': '08c4196ec788f317f711b13c8350f505ffc73e6b899c426460c2ffb506bb4b6a'}
def binary_exports(b):
    need(b[:8]==b"\0asm\1\0\0\0","actual WASM binary header")
    def leb(i,e):
        v=0
        for sh in range(0,35,7):
            need(i<e,"bounded wasm uleb");x=b[i];i+=1;v|=(x&127)<<sh
            if x<128:
                need(v<=0xffffffff,"bounded u32");return v,i
        raise ValueError("uleb overflow")
    i=8;out=[];found=False
    while i<len(b):
        k=b[i];n,j=leb(i+1,len(b));end=j+n;need(end<=len(b),"complete WASM section")
        if k==7:
            need(not found,"one exact WASM export section");found=True;c,j=leb(j,end)
            for _ in range(c):
                n,j=leb(j,end);need(j+n<end,"actual export name");name=b[j:j+n].decode();j+=n;k0=b[j];j+=1;_,j=leb(j,end);need(k0<5,"valid export kind")
                if name.startswith("triaengine_"):out.append([name,("function","table","memory","global","tag")[k0]])
            need(j==end and len(out)==len({x[0]for x in out}),"complete exact unique export entries")
        i=end
    need(found,"actual exports section")
    return sorted(out)
def prior_pins(here):
    ob=(here/"prior-r96-sdk-supplement-origin.json").read_bytes();rb=(here/"prior-r96-sdk-supplement-independent.json").read_bytes();lb=(here/"prior-r95-source-control-pins.json").read_bytes()
    need(M(ob)==dict(bytes=24400,sha256="1da460c47258321e260e30e9c77d9909b79fb2a021d1f1a5bca3b30d74f40876") and M(rb)==dict(bytes=16038,sha256="17c376e97c8e7672745a9c442ebed559c4647dcf1d76cf82a23cb5ad6095b922") and M(lb)==LEGACY_PIN,"exact independent original V3 origin, SDK pure supplemental and historical control map")
    o,s,l=L(ob),L(rb),L(lb)
    need(s["allExact"] is True and s["originSeal"]==M(ob) and s["originalOrigin"]==o["origin"] and s["originalArchive"]==o["original"] and s["originalLog"]==o["log"] and s["originalStrictReceipt"]==o["strictReceipt"],"exact linked original archive, log and independent provenance")
    origin=o["origin"]
    need(origin["wholeConclusion"]==origin["sdkHardConclusion"]=="failure" and origin["sdkObserverConclusion"]==origin["vtkHardConclusion"]==origin["globalHardConclusion"]==origin["globalStrictConclusion"]=="success" and all(s[k] is True for k in ("originalWholeFailureRetained","originalSortedReceiptFailureReproduced","pureSdkHardJoinRepaired","rawInsertionOrderFromOriginalSourceAndInstalled","sortedReceiptValuesEqual","priorV1AndV2OriginalFailuresRetained","priorGpuStrictCarryExact")),"original V3 overall failure and exact pure SDK hard-join correction, not new runtime")
    need(all(s[k] is True for k in ("actualOriginalGlobalHardSuccess","actualOriginalInstalled563","actualOriginalSdkObserverSuccess","actualOriginalSource931","actualOriginalStrict64","actualOriginalVtkHardSuccess","all109OriginalMembersExact","all62RawMarkerGroups","all76Witnesses","allNinePriorLessonSemanticsExact","localOriginalCompressedAndLogReread")) and all(s[k] is False for k in ("newBrowserRuntime","newGpuStrict","newNativeRuntime","newPack","newSdkRuntime","newTypeScriptCompiler","newWebBuild")),"prior scoped producer actual; supplemental only pure archive verification")
    need([s[k]for k in ("sourceSdkTests","installedTests","installedTapBlocks","strictTypeFixtures","compilerInputs","compilerOutputs","emittedMembers")]==[931,563,74,64,406,11,30] and len(s["packageMembers"])==70 and len(s["currentGenerated"])==10 and len(o["members"])==109,"exact prior actual counts")
    return o,s,l
def verify_scope(r,base,c,m,o,s,l):
    need(len(m)==109 and {n:M(b)for n,b in m.items()}==o["members"],"all109 literal prior V3 original raw members including failed hard join")
    root="dist/r96-combined-fresh-web/";B=lambda n:m[root+n];strict=L(B("strict-receipt.json"))
    need(M(B("strict-receipt.json"))==o["strictReceipt"]==s["originalStrictReceipt"] and M(B("npm/tria-rs-web-1.0.0.tgz"))==s["package"] and M(B("npm/web-package-report.json"))==s["canonicalReport"] and M(B("sdk-emission.json"))==s["sdkEmission"],"actual V3 strict/canonical pack/report/emission")
    need(strict["allExact"] and strict["checkout"]==o["origin"]["helper"] and all(strict[k]for k in ("newFreshWebCompile","newCanonicalPack","newSdkRuntime","newStandaloneStrictRunExecuted","studioOwnerSeparateJobHardJoinRequired","all76Witnesses","all62RawMarkerGroups","allNinePriorLessonSemanticsExact")) and not strict["newStudioStrictRunExecuted"],"original scoped fresh producer/strict receipt")
    need([strict[k]for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","packageMembers","inputCount","outputCount","emittedMembers")]==[931,563,74,64,70,406,11,30] and strict["resolutions"]==["Bundler","NodeNext"],"all actual original producer counts")
    for n,k in (("resource-uses/resource-uses-join.json","originalSdkOwner"),("vtk-import/vtk-import-join.json","originalVtkOwner")):
        need(M(B(n))==s[k] and L(B(n))["allExact"],"exact original distinct owner observation "+n)
    binding=L(m["packages/tria-web/wasm/BUILD_BINDING.json"])
    need(binding==L(direct(r,base,"packages/tria-web/wasm/BUILD_BINDING.json")) and binding["mode"]=="fresh_build" and binding["kind"]=="web" and len(binding["inputs"]["files"])==406 and binding["inputs"]["sha256"]==s["compilerInputSha256"] and len(binding["outputs"])==11 and all(H(direct(r,base,n))==h for n,h in {**binding["inputs"]["files"],**binding["outputs"]}.items()) and strict["bindingSha256"]==H(m["packages/tria-web/wasm/BUILD_BINDING.json"]),"direct accepted main prior compiler input/output binding")
    need(m["packages/tria-web/wasm/SOURCES.sha256"]=="".join(f"{h}  {n}\n" for n,h in sorted({**binding["inputs"]["files"],**binding["outputs"]}.items())).encode(),"exact complete compiler stamp")
    for n,q in s["currentGenerated"].items():need(M(m[n])==q and m[n]==direct(r,base,n)==direct(r,c,n)==(r/n).read_bytes(),"accepted main generated literal "+n)
    report=L(B("npm/web-package-report.json"));emission=L(B("sdk-emission.json"));pkg={};abi={}
    with tarfile.open(fileobj=io.BytesIO(B("npm/tria-rs-web-1.0.0.tgz")),mode="r:gz")as t:
        for f in t:
            n=f.name.removeprefix("package/");need(f.isfile() and f.name.startswith("package/") and all(x not in ("",".","..")for x in n.split("/")) and "\\" not in n and n not in pkg and n.casefold() not in {x.casefold()for x in pkg},"exact regular canonical member")
            b=t.extractfile(f).read();need(f.size==len(b) and M(b)==s["packageMembers"][n],"exact canonical member bytes "+n);pkg[n]=M(b)
            if not n.startswith("dist/"):
                n0="packages/tria-web/"+n;need(b==direct(r,base,n0)==direct(r,c,n0)==(r/n0).read_bytes(),"accepted main and canonical tracked package member "+n)
            for stem in ("tria_wasm","tria_wasm_gpu"):
                if n=="wasm/"+stem+"_bg.wasm":abi[stem]=binary_exports(b)
    need(len(pkg)==70 and pkg==s["packageMembers"] and {x["path"]:dict(bytes=x["bytes"],sha256=x["sha256"])for x in report["files"]}==pkg and sum(x["bytes"]for x in pkg.values())==report["unpackedBytes"],"all70 exact package rows/bytes")
    need(set(abi)==set(s["rawAbi"]) and all(len(v)==s["rawAbi"][k]["count"] and H(C(v))==s["rawAbi"][k]["sha256"]for k,v in abi.items()),"all exact actual raw ABI exports")
    inv=H(C([[n,x["sha256"]]for n,x in sorted(pkg.items())]));need(inv==strict["installedInventorySha256"],"same actual canonical package inventory")
    need(len(emission["sourceHashes"])==10 and len(emission["outputHashes"])==30 and all(pkg[n]["sha256"]==h for n,h in {**emission["sourceHashes"],**emission["outputHashes"]}.items()) and emission["compiler"]=="Version 6.0.2","all actual 10 source and 30 emitted TS outputs")
    w={k:x for k,x in report.items() if k.endswith("Witness")};new={"resourceUsesWitness","vtkImportWitness"}
    need(len(w)==76 and {k:H(C(x))for k,x in w.items()if k not in new}==l["witnesses"] and {k:x["types"]for k,x in w.items()if "types"in x and k not in new}==l["strictTypes"] and len([x for x in w.values()if "types"in x])==64,"all76 actual witnesses and all64 packed strict fixtures")
    source=B("sdk.log").decode().splitlines();npm=B("npm-consumer.log").decode();lines=npm.splitlines()
    for k,n in (("tests",931),("suites",0),("pass",931),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        prefix="ℹ "+k+" ";need([x for x in source if x.startswith(prefix)]==[prefix+str(n)],"exact actual prior source totals "+k)
    names=[x[1]for n in source if (x:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",n))]
    new_names=[n for n in names if re.fullmatch(r"(?:CPU|GPU-capable CPU): R96 .+",n)]
    need(len(names)==931 and len(new_names)==16 and H(C([n for n in names if n not in new_names]))==l["sourceTestNamesSha256"],"all915 prior source plus sixteen actual R96 names")
    taps=[];counts=[]
    for t in re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm):
        ns=re.findall(r"(?m)^ok \d+ - [^\n]+$",t);need([int(x.split()[1])for x in ns]==list(range(1,len(ns)+1))and not re.search(r"(?m)^not ok ",t),"actual prior TAP named order")
        counts.append(len(ns));taps.append(dict(tests=len(ns),namedSha256=H("\n".join(ns).encode())))
    need(len(taps)==74 and taps[:72]==l["installedTap"] and counts[72:]==[8,8] and sum(counts)==563,"all74 exact actual installed suites")
    for k in ("tests","pass","suites","fail","cancelled","skipped","todo"):
        expect=counts if k in ("tests","pass")else [0]*len(counts);pre="# "+k+" ";need([x for x in lines if x.startswith(pre)]==[pre+str(n)for n in expect],"exact installed totals "+k)
    need([x for x in lines if re.fullmatch(r"1\.\.\d+",x)]==["1.."+str(n)for n in counts] and lines.count("Packed strict declarations passed: Bundler")==lines.count("Packed strict declarations passed: NodeNext")==1,"exact installed plans and both strict declaration modes")
    groups={}
    for tag,q in l["rawMarkerGroups"].items():
        a,b=rows(source,tag,False),rows(lines,tag,True);groups[tag]=dict(count=len(a),**M("\n".join(a).encode()));need(a==b and groups[tag]==q,"all60 literal prior logical marker groups "+tag)
    for tag,key in (("R96_RESOURCE_USES_WEB","resourceUsesWitness"),("R96_VTK_WEB","vtkImportWitness")):
        a,b=rows(source,tag,False),rows(lines,tag,True);cur=w[key];groups[tag]=dict(count=len(a),**M("\n".join(a).encode()))
        need(a==b and len(a)==8 and [L(x)for x in a]==cur["markers"] and H(C(cur["markers"]))==cur["markerRowsSha256"] and H("\n".join(a).encode())==cur["rawMarkerSha256"],"literal eight actual prior scoped marker rows "+tag)
        if tag=="R96_RESOURCE_USES_WEB":
            ordered=[L(x)for x in a];owner=L(B("resource-uses/resource-uses-join.json"))
            need(ordered==owner["source"]["witnesses"]==owner["installed"]["witnesses"] and H(C(ordered))==s["sdkRowsSha256"] and groups[tag]["sha256"]==s["rawRowsSha256"],"exact original raw ordered values with pure SDK supplement, no rerun")
    need(len(groups)==62,"all62 actual prior marker groups")
    dec=json.JSONDecoder();ls=[];wanted=[x["scope"]for x in strict["lessons"]]
    for match in re.finditer(r'(?m)^\{\n  "scope": ',npm):
        x,_=dec.raw_decode(npm[match.start():])
        if x.get("scope") in wanted:ls.append(dict(scope=x["scope"],canonicalSha256=H(C(x))))
    need(ls==strict["lessons"] and len(ls)==9,"all nine actual prior lessons")
    return dict(pkg=pkg,inv=inv,abi=abi,names=H(C(names)),taps=taps,groups=groups,lessons=ls)
def verify(repo,prior_dir):
    r=Path(repo).resolve();p=Path(prior_dir).resolve();here=r/"scripts/r97-sdk-part-batch-old";pin=L((here/"source-pins.json").read_bytes());base=pin["acceptedMain"];c=pin["canonical"]
    o,s,l=prior_pins(here);proof=verify_scope(r,base,c,members(p),o,s,l);pkg,inv=proof["pkg"],proof["inv"]
    accepted=(here/"prior-r96-main-sdk-independent.json").read_bytes();need(M(accepted)==pin["acceptedMainSdkIndependent"]=={'bytes': 66318, 'sha256': 'f149e6199a542520f4521178b8a04ee1ceec07afe8e65a4a8c7a8a07f206cd89'},"exact accepted current main independent SDK")
    main=L(accepted)
    need(main["allExact"] and main["source"]==base and main["tree"]==pin["acceptedMainTree"] and main["mode"]=="main" and main["run"]==52642260119 and main["job"]==162906719945 and main["canonicalArchive"]==s["package"] and main["canonicalReport"]==s["canonicalReport"] and main["canonicalEmission"]==s["sdkEmission"] and main["sdkTests"]==931 and main["installedTests"]==563 and main["installedTapBlocks"]==74 and main["strictTypeFixtures"]==64 and main["sourceNamedSha256"]==proof["names"] and main["installedTap"]==proof["taps"] and main["markerGroups"]==proof["groups"] and main["lessons"]==proof["lessons"] and main["rawAbi"]==proof["abi"] and main["boundInputs"]==406 and main["boundOutputs"]==11 and main["canonicalPackageMapSha256"]==H(C(pkg)),"exact accepted-main actual continuity of prior original scoped producer and canonical package")
    return dict(allExact=True,acceptedMainCanonicalIdentityExact=True,priorRawMembers=109,priorPackageFiles=pkg,priorPackageMembers=70,priorInventorySha256=inv,priorInventoryMapSha256=H(C(pkg)),priorActualOrigin=o["origin"],priorIndependentMainReceipt=M(accepted),priorActualStrict=s["originalStrictReceipt"],priorActualEmission=s["sdkEmission"],priorCanonicalArchive=s["package"],priorCanonicalReport=s["canonicalReport"],priorMarkerGroups=62,priorWitnesses=76,priorLessons=9,priorInputCount=406,priorOutputCount=11,priorR96CorrectedWebV1AndV2OriginalFailuresRetained=True,priorR96CorrectedWebV3OriginalWholeFailureRetained=True,priorR96CorrectedWebV3PureSdkSupplementAdmitted=True,priorR96CorrectedWebV3ScopedActualProducerSuccess=True,priorR96V3OriginalSdkHardFailure=s["originalSdkHardFailure"],priorR96V3SdkSupplementIndependent=pin["priorFreshIndependentReceipt"],newWebBuild=False,newPack=False)
