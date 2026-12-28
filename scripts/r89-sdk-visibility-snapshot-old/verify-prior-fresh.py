#!/usr/bin/env python3
"""Exact admitted R88 V2 actual fresh canonical package and distinct main proof.
Read-only replay of one shared expanded previous original; no Web build or pack.
"""
import hashlib,io,json,re,subprocess,tarfile
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def direct(r,rev,n):return subprocess.check_output(["git","-C",str(r),"show",rev+":"+n])
def files(root):
    result={}
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink(),"unsafe previous raw file "+str(path))
        if path.is_file():result[path.relative_to(root).as_posix()]=path.read_bytes()
    need(len(result)==len({n.casefold()for n in result}),"casefold distinct previous raw members")
    return result
PREFIX="dist/r88-combined-fresh-web/"
FRESH=dict(bytes=302810,sha256="aee30bf3ee55029ddf5c7a14e3d90f60b6f71380e41cadaaa0872f6b3bfdd15f")
MAIN=dict(bytes=38326,sha256="989338c613ded341e31172cf9238565c134f6667777c2b11d308fb6b0d863fa3")
ORIGINAL=dict(bytes=6391321,sha256="2792fca5d74e8e0a0918539902f1ba0def765d4fc1a61020f3eb4ce68cf1762b")
IDENTITY=dict(run=52380384382,job=162019092195,artifact=18085799038,name="r88-combined-fresh-web-v2")
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def verify_rows(r,pin,src,proofraw,mainraw,rows):
    need(M(proofraw)==pin["priorFreshReceipt"]==FRESH and M(mainraw)==pin["priorMainSdkReceipt"]==MAIN,"both exact prior independent actual receipts")
    fp=load(proofraw);main=load(mainraw);base=src["acceptedMain"];origin=main["actualFreshProvider"]
    need(main["mode"]=="main"and main["allExact"]and main["source"]==base=="6ed7ff8397fcfb49ac061867947e83d28545a8fa"and main["tree"]==src["acceptedMainTree"]=="44542958b40ee8b7e568b28ce1d5b079bb2ef201"and
         (main["run"],main["job"],main["artifact"],main["distributionArtifact"])==(52392274954,162059560062,18094170151,18093467279)and main["actualFreshIndependentReceipt"]==M(proofraw)and main["all70Exact"]and main["all30Exact"]and main["all61WitnessesExact"]and main["pr56Comparison"]["distinctMainActual"]and main["pr56Comparison"]["sameCanonicalArchiveAndReport"]and main["ordinaryCurrentWebWasmBuildExecuted"]is False and main["ordinaryCurrentCanonicalPackExecuted"]and main["ordinaryCurrentSourceSdkRuntimeExecuted"],"distinct actual accepted R88 main package/sdk source and exact scoped fresh origin")
    need(fp["providerConclusion"]==origin["conclusion"]=="success"and (fp["run"],fp["job"],fp["artifact"])==(origin["run"],origin["job"],origin["artifact"])==(52380384382,162019092195,18085799038)and pin["priorFreshIdentity"]==IDENTITY and fp["original"]==origin["original"]==pin["priorFreshOriginal"]==ORIGINAL,"exact actual prior V2 producer identity")
    need(pin["priorFreshProof"]==dict(wholeConclusion="success",priorV1WholeFailureRetained=True,priorV1NoProducerExecuted=True,newCompileInV2=True,newPackInV2=True,newSdkRuntimeInV2=True),"exact prior actual producer history pin")
    old=fp["priorV1Failure"]
    need(all(fp[k]for k in ("allExact","all70PackageMembersExact","all30EmissionExact","all10GeneratedExact","all61WitnessesExact","all46PriorRawMarkersExact","newActualFreshWebCompile","newActualCanonicalPack","newActualSdkRuntime","noInheritedOnlyClaim","globalStrictLiteralReconstruction","studioSeparateActualHardJoinObserved"))and all(origin[k]for k in ("newFreshWebCompile","newCanonicalPack","newSdkRuntime","priorR88V1SharedFailureRetained"))and old["providerConclusion"]==old["currentWholeProviderConclusion"]=="failure"and old["allExact"]and old["all10InheritedOnlyExact"]and old["allThreeMandatoryHardJoinsFailed"]and old["priorWholeProviderFailureRetained"]and old["currentWholeJobs"]==dict(failure=1,success=7,total=8)and all(old[k]is False for k in ("newCanonicalPackExecuted","newSdkRuntimeExecuted","newStudioCompileExecuted","newStudioObservationExecuted","newTypeScriptEmissionExecuted","newWebCompileExecuted")),"truthful V1 failed partial/no producer vs genuinely fresh successful V2")
    need(fp["source"]["checkout"]=="e730d5e45d99a60186b8f70cfd82ab6a6f533410"and fp["source"]["tree"]=="fac7ad81110c16cb6f2b09990f59e22b2d55e720"and fp["source"]["normalized"]=="057f9d254e72b9b4ea7118c803394faff1006c6f","exact prior actual normalized source lineage from independently admitted receipt")
    need(fp["crc"]==len(rows)==94 and {n:M(b)for n,b in rows.items()}==fp["allMembers"],"every94 exact previous actual V2 raw evidence member")
    b=rows[PREFIX+"npm/tria-rs-web-1.0.0.tgz"];report=rows[PREFIX+"npm/web-package-report.json"];em=rows[PREFIX+"sdk-emission.json"];strict=rows[PREFIX+"strict-receipt.json"]
    need(M(b)==fp["archive"]==main["canonicalArchive"]==dict(bytes=3211163,sha256="cc3b1aad63608d7cf6b0bc7c1a4b993c14e65c35ee56de61fb862b6e557b6127")and M(report)==fp["report"]==main["canonicalReport"]==dict(bytes=668343,sha256="86b19cfed24640a7e288c1d12fa074f899f14e804c770515583617b9bed62822")and M(em)==fp["emission"]==main["canonicalEmission"]==dict(bytes=3846,sha256="4c614fe3f9b28990abc9e49c97affa9ce5394995423e4883ed045ec340749532")and M(strict)==fp["strictReceipt"]==dict(bytes=7077,sha256="80c0d2e9e57ffe79e5e7facd926f83ca1caf239da0bb3010e209c024197096e8"),"exact prior scoped actual and ordinary main canonical archive/report/emission and success strict receipt")
    s=load(strict)
    need(s==fp["globalStrict"]and all(s[k]for k in ("allExact","all61Witnesses","allNinePriorLessonSemanticsExact","newFreshWebCompile","priorR88FreshWebV1FailureRetained","priorR88FreshWebV1Inherited10Only","priorR88FreshWebV1NoProducerExecuted","priorR88NativeScopedSuccessRetained","studioOwnerSeparateHardJoinRequired"))and s["newSdkNativeRunExecuted"]is False and
         [s[k]for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","retainedWitnesses","retainedRawMarkerGroups","packageMembers","inputCount","outputCount")]==[813,445,59,51,60,46,70,357,11]and s["resolutions"]==fp["sourceFocusedModes"]==["Bundler","NodeNext"],"exact old full retained/current counts and prior recovery history")
    need([main[k]for k in ("sdkTests","installedTests","installedTapBlocks","strictTypeFixtures","boundInputs","boundOutputs","stampRows")]==[813,445,59,51,357,11,368]and main["lessons"]==s["lessons"]and len(main["lessons"])==len(fp["lessons"])==9 and main["markerGroups"]==fp["markerGroups"]and len(fp["markerGroups"])==47 and main["installedTap"]==fp["installedTap"]and main["sourceNamedSha256"]==fp["sourceNamedSha256"],"distinct accepted main same source/installed names, raw rows, and nine learning scopes")
    sdk=rows[PREFIX+"sdk.log"].decode().splitlines();nt=rows[PREFIX+"npm-consumer.log"].decode();npm=nt.splitlines()
    for k,v in (("tests",813),("suites",0),("pass",813),("fail",0),("skipped",0),("cancelled",0),("todo",0)):
        need([x for x in sdk if x.startswith("ℹ "+k+" ")]==[f"ℹ {k} {v}"],"exact prior actual sdk "+k)
    names=[]
    for x in sdk:
        m=re.fullmatch(r"[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)",x)
        if m:names.append(m[1])
        elif re.match(r"^[ \t]*✔ ",x):raise ValueError("unparsed actual named source result")
    need(len(names)==813 and names==fp["sourceTestNames"]and H("\n".join(names).encode())==fp["sourceNamedSha256"]and not any(re.match(r"^[ \t]*✖ ",x)for x in sdk),"all813 exact actual named source results")
    counts=[q["tests"]for q in fp["installedTap"]];need(len(counts)==59 and sum(counts)==445,"exact prior packed TAP count")
    for k in ("tests","pass","suites","fail","cancelled","skipped","todo"):
        target=counts if k in ("tests","pass")else [0]*59
        need([x for x in npm if x.startswith("# "+k+" ")]==["# "+k+" "+str(v)for v in target],"all actual prior packed "+k)
    blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",nt);need(len(blocks)==59,"exact all previous TAP blocks")
    observed=[]
    for bl,c in zip(blocks,counts,strict=True):
        named=re.findall(r"(?m)^ok \d+ - [^\n]+$",bl)
        need(len(named)==c and [int(v.split()[1])for v in named]==list(range(1,c+1))and not re.search(r"(?m)^not ok ",bl),"all exact installed named outcomes")
        observed.append(dict(tests=c,namedSha256=H("\n".join(named).encode())))
    need(observed==fp["installedTap"]and [x for x in npm if re.fullmatch(r"1\.\.\d+",x)]==["1.."+str(c)for c in counts]and npm.count("Packed strict declarations passed: Bundler")==npm.count("Packed strict declarations passed: NodeNext")==1,"all59 exact previous named TAP and both aggregate strict modes")
    for tag,meta in fp["markerGroups"].items():
        source_rows=[x[len(tag)+1:]for x in sdk if x.startswith(tag+" ")];installed_rows=[x[len(tag)+3:]for x in npm if x.startswith("# "+tag+" ")]
        need(source_rows and source_rows==installed_rows and dict(M("\n".join(source_rows).encode()),count=len(source_rows))==meta,"all47 exact actual prior raw markers "+tag)
    lesson=[];decoder=json.JSONDecoder()
    names=[q["scope"]for q in fp["lessons"]]
    for m in re.finditer(r'(?m)^\{\n  "scope": ',nt):
        q,_=decoder.raw_decode(nt,m.start())
        if q.get("scope")in names:lesson.append(q)
    need(lesson==fp["lessons"],"all9 previous actual full learning objects exact")
    rep=load(report);need(rep["archiveSha256"]==H(b)and rep["archiveBytes"]==len(b)and len([k for k in rep if k.endswith("Witness")])==61 and
        {k:v["types"]for k,v in rep.items()if k.endswith("Witness")and "types"in v}==fp["strictFixtures"]and len(fp["strictFixtures"])==51,"exact prior package report and61 witnesses/51 strict fixture pins")
    package={};fold=set()
    with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz")as t:
        for member in t:
            n=member.name;need(member.isfile()and n.startswith("package/")and not n.startswith("/")and "\\"not in n and all(x not in ("",".","..")for x in n.split("/")),"safe package member")
            n=n.removeprefix("package/");need(n.casefold()not in fold,"distinct member");fold.add(n.casefold())
            v=t.extractfile(member).read();need(len(v)==member.size,"exact package member size");package[n]=v
    inv={n:M(v)for n,v in package.items()}
    # Distinct canonical digest definitions: ordered path/hash pairs vs full
    # name->size/hash map, never equate the two representation hashes.
    inv_sha=H(C([[n,H(v)]for n,v in sorted(package.items())]));map_sha=H(C(inv))
    need(len(package)==70 and inv==fp["packageMemberMap"]and rep["files"]==[{"path":n,**M(v)}for n,v in sorted(package.items())]and rep["unpackedBytes"]==sum(map(len,package.values()))==9929517 and inv_sha==s["installedInventorySha256"]=="8c3216eb3119f97d6512ac7b226fa936900f0259c458eb3cb64fc0ecaaa457f2","all70 exact previous package bytes and both defined inventory representations")
    e=load(em);need(len(e["sourceHashes"])==10 and len(e["outputHashes"])==30 and all(H(package[n])==h for n,h in (e["sourceHashes"]|e["outputHashes"]).items())and len([n for n in package if not n.startswith("dist/")])==40,"all10 input and30 actual emitted canonical files")
    for n,v in package.items():
        if not n.startswith("dist/"):need(v==direct(r,base,"packages/tria-web/"+n)==(r/"packages/tria-web"/n).read_bytes(),"direct accepted previous canonical package "+n)
    generated={n:v for n,v in rows.items()if n.startswith("packages/tria-web/wasm/")}
    need(len(generated)==10 and {n:M(v)for n,v in generated.items()}==main["generated"]==fp["generated"]and all(v==direct(r,base,n)==(r/n).read_bytes()for n,v in generated.items()),"all10 actual accepted old generated files literal")
    binding=load(generated["packages/tria-web/wasm/BUILD_BINDING.json"])
    need(binding==fp["binding"]and binding["mode"]=="fresh_build"and len(binding["inputs"]["files"])==357 and len(binding["outputs"])==11 and binding["inputs"]["sha256"]=="f9da6decccca418115950e35bacadda05fead525860c1964a4dea607f7d252fb"and all(H(direct(r,base,n))==h for n,h in (binding["inputs"]["files"]|binding["outputs"]).items()),"all357+11 exact immutable accepted prior source and output binding")
    stamp=generated["packages/tria-web/wasm/SOURCES.sha256"];need(M(stamp)==fp["stamp"]and stamp=="".join(f"{h}  {n}\n"for n,h in sorted((binding["inputs"]["files"]|binding["outputs"]).items())).encode(),"all368 exact prior tracked stamp")
    need(fp["rawAbi"]==main["rawAbi"]==s["rawPublicExports"]and all("node_visibility_snapshot"not in generated["packages/tria-web/wasm/"+n].decode()for n in ("tria_wasm.d.ts","tria_wasm_gpu.d.ts","tria_wasm.js","tria_wasm_gpu.js")),"prior exact binary ABI pins and old raw JS/declarations absence")
    need("visibilitySnapshot"not in package["dist/engine.d.ts"].decode()and "visibilitySnapshot"not in package["src/engine.ts"].decode(),"old public typed method absence; actual source+installed mandatory")
    return dict(allExact=True,acceptedMainCanonicalIdentityExact=True,source=src,priorRawMembers=94,priorOriginal=fp["original"],priorActualOrigin=origin,priorIndependentReceipt=M(proofraw),priorMainSdkReceipt=M(mainraw),priorCanonicalArchive=M(b),priorCanonicalReport=M(report),priorActualEmission=M(em),priorActualStrict=M(strict),priorInputCount=357,priorOutputCount=11,priorPackageMembers=70,priorPackageFiles=inv,priorInventorySha256=inv_sha,priorInventoryMapSha256=map_sha,priorRawMarkerGroups=47,priorWitnesses=61,priorTypeFixtures=51,priorLessons=9,historicalV1FailureRetained=True,priorWholeProviderConclusion="success",priorV1WholeProviderConclusion="failure",priorV1ProducerScopeSuccess=False,priorV2GenuineFreshProducer=True,newWebBuild=False,newPack=False)
def verify(r,prior):
    here=r/"scripts/r89-sdk-visibility-snapshot-old";common=here/"common.py"
    # Asset and SDK observers share this verifier but have different owner
    # modules named "common". Load the exact SDK sibling without sys.modules.
    ns={"__name__":"r89_sdk_visibility_shared_source","__file__":str(common)}
    exec(compile(common.read_bytes(),str(common),"exec"),ns)
    pin,src=ns["source"](r)
    need(not prior.resolve().is_relative_to(r),"isolated prior actual expanded artifact")
    return verify_rows(r,pin,src,(here/"prior-fresh-receipt.json").read_bytes(),(here/"prior-main-sdk-receipt.json").read_bytes(),files(prior))
