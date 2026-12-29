#!/usr/bin/env python3
"""Pure R96 Web V3 SDK hard-join recovery; no producer, tests, compiler, pack or network."""
import argparse,hashlib,json,re,subprocess,os,zipfile,tarfile,io,copy
from pathlib import Path,PurePosixPath
ROOT=Path.cwd().resolve();HERE=Path(__file__).resolve().parent
E="dist/r96-combined-fresh-web/";W="packages/tria-web/wasm/";O=E+"resource-uses/";V=E+"vtk-import/"
ORIG="85056bb2c5738374683640a3ebb2ee1dc3f6ca58";OT="2a5713c3e9611d5113e030551c24420b77b9572f";EFF="24c41af59d9b4b22de6a605a435158e8c929c3e5";ET="f75b3a4b3588877c72a9e920d35f3433ff5ae83f";BASE="d7da43f150bd43a88bb3b0325ce34152840814c6"
SF="scripts/r96-fresh-host-v3/";SC="scripts/r96-sdk-resource-uses-corrected-v3/";GUARD="scripts/verify-r96-resource-uses.py";SP="scripts/r96-web-v3-supplement/"
H=lambda b:hashlib.sha256(b).hexdigest();M=lambda b:dict(bytes=len(b),sha256=H(b));C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def need(v,msg):
    if not v:raise ValueError(msg)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("invalid JSON constant")))
def git(*a):return subprocess.check_output(["git","-C",str(ROOT),*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
def direct(c,n):return git("show",c+":"+n)
def safe(n):
    p=PurePosixPath(n);need(p.as_posix()==n and not p.is_absolute() and "\\"not in n and all(x not in ("",".","..")for x in n.split("/")),"unsafe member "+n)
def atom(n,p):
    q={"__name__":"r96_archive_"+n};exec(compile(direct(ORIG,p),p,"exec"),q);return q
def all_files(path):
    out={}
    for p in sorted(path.rglob("*")):
        need(not p.is_symlink(),"unsafe expanded archive symlink")
        if p.is_file():
            n=p.relative_to(path).as_posix();safe(n);out[n]=p.read_bytes()
    need(len(out)==len({n.casefold()for n in out}),"duplicate raw path");return out
def local_zip(path,o):
    raw=path.read_bytes();need(M(raw)==o["original"],"literal original compressed ZIP")
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names=z.namelist();need(z.testzip()is None and len(names)==len(set(names))==len({n.casefold()for n in names})==109 and all(not i.is_dir()for i in z.infolist()),"all109 original CRC and names")
        for n in names:safe(n)
        return {n:z.read(n)for n in names}
def source_gate(o,local):
    head,tree=git("rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(git("show","-s","--format=%T %P",ORIG).decode().strip()==OT+" "+EFF and git("rev-parse",EFF+"^{tree}").decode().strip()==ET,"exact actual original V3 helper and effective parent")
    if local:need((head,tree)==(ORIG,OT),"independent local original helper")
    else:
        need(os.environ["GITHUB_SHA"]==head and os.environ["GITHUB_REF"]=="refs/heads/dot/r96-web-v3-supplement" and git("show","-s","--format=%P","HEAD").decode().strip()==EFF,"exact hosted separate supplement sole parent")
        diff=git("diff","--name-status","--no-renames",EFF,"HEAD").decode().splitlines()
        expected=["M\t.github/workflows/ci.yml"]+["A\t"+SP+n for n in ("helper.sha256","origin.json","verify.py")]
        need(sorted(diff)==sorted(expected),"exact sole helper paths, no product changes")
        for n in ("helper.sha256","origin.json","verify.py"):need((ROOT/SP/n).read_bytes()==direct("HEAD",SP+n),"literal current helper")
    need(not git("status","--porcelain","--untracked-files=all"),"clean source before pure archive verification")
    for n,v in o["originalHelperFiles"].items():need(M(direct(ORIG,n))==v,"exact archived original actual helper file "+n)
    p=load(direct(ORIG,SF+"source-pins.json"));op=load(direct(ORIG,SC+"source-pins.json"))
    need(p["chain"]==op["chain"]and p["chain"][0]==[EFF,ET] and len(p["chain"])==6 and len(p["sourcePins"])==52 and len(p["retainedSourcePins"])==417 and len(op["files"])==458 and len(op["canonicalFixtures"])==10,"exact original V3 source closures")
    for i,(c,t) in enumerate(p["chain"]):
        need(git("rev-parse",c+"^{tree}").decode().strip()==t,"exact source tree")
        if i+1<len(p["chain"]):need(git("show","-s","--format=%P",c).decode().strip()==p["chain"][i+1][0],"exact source ancestry")
    for n,v in {**p["sourcePins"],**p["retainedSourcePins"],**op["files"]}.items():need(M(direct(EFF,n))==v and direct(ORIG,n)==direct("HEAD",n)==(ROOT/n).read_bytes()==direct(EFF,n),"literal entire original effective/current source "+n)
    for n,v in p["rootEvidence"].items():need(M(direct(ORIG,n))==v,"original V3 exact root evidence "+n)
    return head,tree,p,op
def log_gate(path,o,f):
    raw=path.read_bytes();need(M(raw)==o["log"],"exact original provider log")
    lines=raw.decode("utf-8-sig").splitlines()
    need([i+1 for i,l in enumerate(lines)if "##[error]Process completed with exit code 1."in l]==[o["failedLine"]],"exact sole original process failure")
    lo,hi=o["tracebackLines"];need(H("\n".join(lines[lo-1:hi]).encode())==o["tracebackSha256"],"literal original traceback")
    need("verify-result.py\", line 22, in main"in "\n".join(lines[lo-1:hi]) and lines[hi-1].endswith("ValueError: exact desired versus sole absence row CPU identity"),"frozen original hard verifier refusal")
    for k,v in o["terminalLinePins"].items():need(H(lines[v["line"]-1].encode())==v["sha256"],"exact actual terminal line "+k)
    need(load(lines[o["strictPrintLine"]-1].split("Z ",1)[1])==load(f[E+"strict-receipt.json"]),"actual printed strict receipt literal")
def validate(f,o,p,op):
    need(len(f)==109 and {n:M(b)for n,b in f.items()}==o["members"],"all109 archived actual original bytes")
    for n in f:safe(n)
    need(len([n for n in f if n.startswith(W)])==10 and len([n for n in f if n.startswith(O)])==36 and len([n for n in f if n.startswith(V)])==19,"exact original generated and both owner inventories")
    q=load(direct(ORIG,SF+"prior-r95-scoped-pins.json"));g=atom("frozen_guard",GUARD);a=atom("prior_archive",SF+"prior_archive.py");strict=atom("strict_original",SF+"strict.py")
    h=load(direct(ORIG,SC+"old-actual.json"));old=h["node"];s=load(f[E+"strict-receipt.json"]);rep=load(f[E+"npm/web-package-report.json"]);em=load(f[E+"sdk-emission.json"])
    need(s["checkout"]==ORIG and s["allExact"] and s["all76Witnesses"] and s["all62RawMarkerGroups"] and s["allNinePriorLessonSemanticsExact"]and [s[k]for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","packageMembers","inputCount","outputCount","emittedMembers")]==[931,563,74,64,70,406,11,30],"actual producer strict scope")
    need(all(s[k]for k in ("newStandaloneStrictRunExecuted","newFreshWebCompile","newCanonicalPack","newSdkRuntime","priorR96GpuStrictActualReused","priorR96FreshWebV1WholeFailureRetained","priorR96FreshWebV1NoNewProducer","priorR96FreshWebV2WholeFailureRetained","priorR96FreshWebV2NoNewProducer","priorR96CorrectedNativeV1ScopedCarried","priorR96OldSdkNativeNodeAndOfficialScopedActualSuccess","priorR96OriginalSharedOfficialWholeFailureRetained","priorR95Original108ArchiveMembersExact","priorR95FreshActualSuccess"))and not s["newGpuStrictRunExecuted"]and not s["newStudioStrictRunExecuted"],"literal prior failures and current actual sole producer")
    need(M(f[E+"strict-receipt.json"])==o["strictReceipt"]and s["resourceUsesOwner"]==M(f[O+"resource-uses-join.json"])and s["vtkImportOwner"]==M(f[V+"vtk-import-join.json"]),"actual prior strict and both owner joins")
    carry=load(f[E+"gpu-strict-carried-v1.json"]);need(s["gpuStrictCarry"]==M(f[E+"gpu-strict-carried-v1.json"])and carry["all19OriginalExpandedMembersExact"]and carry["all17V2OriginalExpandedMembersExact"]and carry["priorActual"]["wholeConclusion"]==carry["priorV2Actual"]["wholeConclusion"]=="failure"and not carry["newGpuStrictRunExecuted"] and carry["gpuAllTargetClosure"]==s["gpuStrictOriginalClosure"]==dict(count=416,sha256="04ec8219682719395f03e6c50e26e72e765b726df2e15b30a0eadd42c4546f45"),"actual V3 original V1/V2 prior scope carry")
    need(carry["currentSource"]["helper"]==ORIG and carry["currentSource"]["helperTree"]==OT and carry["currentSource"]["effective"]==EFF,"actual prior carry current source")
    for n,v in carry["carriedGpuFiles"].items():need(M(f[E+n])==v,"actual original GPU carried bytes")
    for n in ("build","verify","tsc","sdk","npm-consumer","dependency-fetch","dependency-cpu-tree","dependency-gpu-tree","notices","gpu-clippy","standalone-fmt","standalone-clippy"):
        need(f[E+n+".exit"]==f[E+n+"-tee.exit"]==b"0\n"and E+n+".log"in f,"exact successful actual raw process and tee "+n)
    need(not f[E+"standalone-fmt.log"] and f[E+"notices.log"]==b"packages/tria-web/THIRD_PARTY.txt matches 78 crates\n","actual standalone fmt and exact notices")
    need(f[E+"dependency-commands.txt"].decode().splitlines()==["cargo fetch --locked --manifest-path crates/tria-wasm/Cargo.toml","cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p}","cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p} --features gpu,assets"],"exact actual locked dependency commands")
    for n in ("build","verify"):
        ls=f[E+n+".log"].decode().splitlines();need(ls.count("Fresh Web binding matches current sources and both module output inventories.")==ls.count("Bound 406 source files and 11 generated files")==1,"actual binding checks")
    binding=load(f[W+"BUILD_BINDING.json"]);need(binding["inputs"]==p["web"]["snapshot"]and binding["mode"]=="fresh_build"and binding["kind"]=="web"and len(binding["inputs"]["files"])==406 and len(binding["outputs"])==11 and set(binding["outputs"])==set(q["binding"]["outputs"]) and binding["options"]["contract"]==q["binding"]["options"]["contract"],"exact current actual compiler contract and full closure")
    need(binding["tools"]["rustc"].splitlines()[0].startswith("rustc 1.101.0 ")and binding["tools"]["cargo"].startswith("cargo 1.101.0 ")and binding["tools"]["wasm-bindgen"]=="wasm-bindgen 0.2.105","actual pinned compiler toolchain")
    for n,v in binding["inputs"]["files"].items():need(H(direct(EFF,n))==H(direct(ORIG,n))==H(direct("HEAD",n))==v,"current literal compiler input "+n)
    for n,v in binding["outputs"].items():need(H(f[n]if n in f else direct(EFF,n))==v,"exact output or directly tracked notice/license "+n)
    need(f[W+"SOURCES.sha256"]=="".join(f"{v}  {n}\n"for n,v in sorted({**binding["inputs"]["files"],**binding["outputs"]}.items())).encode()and s["bindingSha256"]==H(f[W+"BUILD_BINDING.json"])and s["inputSha256"]==binding["inputs"]["sha256"],"all exact generated source/output stamp")
    generated={n:M(b)for n,b in f.items()if n.startswith(W)}
    need(set(generated)==set(q["generated"]) and all(v!=q["generated"][n]for n,v in generated.items()) and sorted(generated)==s["changedGenerated"]==f[E+"changed.txt"].decode().splitlines() and {n:x for x,n in (v.split("  ",1)for v in f[E+"wasm.sha256"].decode().splitlines())}=={Path(n).name:v["sha256"]for n,v in generated.items()},"all ten genuine current new generated bytes")
    abi={}
    for stem in ("tria_wasm","tria_wasm_gpu"):
        oldabi=strict["binary_exports"](direct(BASE,W+stem+"_bg.wasm"));newabi=strict["binary_exports"](f[W+stem+"_bg.wasm"]);add=[["triaengine_resource_node_uses","function"],["triaengine_import_vtk","function"]]
        need(len(oldabi)==(198 if stem.endswith("_gpu")else 172)and newabi==sorted(oldabi+add) and H(C(oldabi))==q["rawAbi"][stem]["sha256"],"exact two additive ABI names")
        abi[stem]=dict(count=len(newabi),sha256=H(C(newabi)),added=add)
        d=f[W+stem+".d.ts"];need(d.count(b"  resource_node_uses(kind: number, id: number, max_nodes: number, max_parts: number): Uint32Array;")==d.count(b"  import_vtk(bytes: Uint8Array): number;")==1,"exact two fresh declarations")
        for suffix in (".js",".d.ts","_bg.wasm.d.ts"):
            b=f[W+stem+suffix];oldb=direct(BASE,W+stem+suffix);need(all(x in b and x not in oldb for x in (b"resource_node_uses",b"import_vtk")),"fresh exact ABI textual binding")
            for x in (b"geometry_attribute_range",b"import_xyz",b"texture_material_uses",b"export_geometry_ply_edges",b"update_geometry_colors_range",b"replace_node_part_binding",b"export_geometry_stl_magics",b"node_part_bindings_snapshot",b"texture_metadata_snapshot",b"node_geometries",b"node_materials",b"node_draw_layer_masks",b"texture_pixel_snapshot",b"texture_size",b"texture_region",b"export_geometry_pcd",b"node_visibility_snapshot",b"recompute_geometry_tangents",b"geometry_closest_surface_point",b"pick_draw_surface_hits"):
                if x in oldb:need(x in b,"retained earlier raw binding")
            for x in (b"model_action_snapshot",b"model_authored_camera_snapshot"):need((x in b)==(x in oldb)==stem.endswith("_gpu"),"asset-only raw route retained")
    need(abi==s["rawPublicExports"],"literal original strict ABI receipt")
    ar=f[E+"npm/tria-rs-web-1.0.0.tgz"];rows={x["path"]:dict(bytes=x["bytes"],sha256=x["sha256"])for x in rep["files"]};pkg={}
    with tarfile.open(fileobj=io.BytesIO(ar),mode="r:gz")as tar:
        for v in tar:
            safe(v.name);n=v.name.removeprefix("package/");need(v.isfile()and v.name.startswith("package/") and n.casefold()not in {k.casefold()for k in pkg},"safe canonical regular unique entry");b=tar.extractfile(v).read();need(v.size==len(b),"canonical actual extent");pkg[n]=b
    need(len(pkg)==len(rows)==len(rep["files"])==70 and {n:M(b)for n,b in pkg.items()}==rows and set(rows)==set(q["packageFiles"]) and sum(v["bytes"]for v in rows.values())==rep["unpackedBytes"],"all70 canonical raw actual names/bytes")
    need(rep["archiveBytes"]==len(ar)==s["archiveBytes"] and rep["archiveSha256"]==H(ar)==s["archiveSha256"] and rep["name"]=="@tria-rs/web"and rep["version"]=="1.0.0"and rep["toolchain"]["typescript"]=="Version 6.0.2"and rep["toolchain"]["node"]=="v24.22.3"and rep["toolchain"]["npm"]=="11.19.1","exact original canonical archive/tools")
    for n,b in pkg.items():
        if not n.startswith("dist/"):need(b==(f["packages/tria-web/"+n]if "packages/tria-web/"+n in f else direct(EFF,"packages/tria-web/"+n)),"literal generated or direct source canonical member "+n)
    need(len(em["sourceHashes"])==10 and len(em["outputHashes"])==30 and em["compiler"]=="Version 6.0.2" and all(H(pkg[n])==v for n,v in {**em["sourceHashes"],**em["outputHashes"]}.items()) and H(f[E+"sdk-emission.json"])==s["emissionSha256"],"exact actual emitted 30 and source 10 from canonical original")
    for n in em["sourceHashes"]:
        stem=n.removeprefix("src/").removesuffix(".ts");sm=load(pkg["dist/"+stem+".js.map"]);need(sm["file"]==Path(stem).name+".js" and sm["sources"]==["../"+n]and (sm["mappings"]==""if stem=="types"else bool(sm["mappings"])),"exact emitted source map")
    need(sorted(n for n in rows if rows[n]!=q["packageFiles"][n])==s["changedPackageMembers"],"exact canonical current package delta")
    sdk=f[E+"sdk.log"].decode();npm=f[E+"npm-consumer.log"].decode();sl=strict["parse_sdk"](sdk,931);counts=[x["tests"]for x in q["installedTap"]]+[8,8];ml=strict["parse_tap"](npm,counts)
    names=[x[1]for l in sl if (x:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",l))];new=[n for n in names if re.fullmatch(r"(?:CPU|GPU-capable CPU): R96 .+",n)];need(len(names)==931 and len(new)==16 and H(C([n for n in names if n not in new]))==q["sourceTestNamesSha256"],"all prior915 plus sixteen actual new names")
    blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm);need(len(blocks)==74 and sum(counts)==563,"actual74 plans/563 tests")
    tap=[]
    for b,count in zip(blocks,counts,strict=True):
        ns=re.findall(r"(?m)^ok \d+ - [^\n]+$",b);need(len(ns)==count and [int(x.split()[1])for x in ns]==list(range(1,count+1))and not re.search(r"(?m)^not ok ",b),"actual exact installed names");tap.append(dict(tests=count,namedSha256=H("\n".join(ns).encode())))
    need(tap[:72]==q["installedTap"],"literal prior72 installed suites")
    w={k:v for k,v in rep.items()if k.endswith("Witness")};neww={"resourceUsesWitness","vtkImportWitness"}
    need(len(w)==76 and {k:H(C(v))for k,v in w.items()if k not in neww}==q["witnesses"],"all prior74 literal witnesses")
    types={k:v["types"]for k,v in w.items()if "types"in v};need(len(types)==64 and {k:v for k,v in types.items()if k not in neww}==q["strictTypes"]and all(v["resolutions"]==["Bundler","NodeNext"]for v in types.values()),"all64 declaration pairs")
    for k,n in (("resourceUsesWitness","r96-resource-uses.types.ts"),("vtkImportWitness","r96-vtk-import.types.ts")):need(types[k]["fixtureSha256"]==H(direct(EFF,"packages/tria-web/test/"+n)),"literal declaration fixture")
    for tag,pin in q["rawMarkerGroups"].items():
        x,y=a["rows"](sl,tag,False),a["rows"](ml,tag,True);need(x==y and dict(count=len(x),**M("\n".join(x).encode()))==pin,"all60 prior actual raw marker groups literal "+tag)
    rowtexts={}
    for tag,k in (("R96_RESOURCE_USES_WEB","resourceUsesWitness"),("R96_VTK_WEB","vtkImportWitness")):
        x,y=a["rows"](sl,tag,False),a["rows"](ml,tag,True);need(x==y and len(x)==8 and [load(t)for t in x]==w[k]["markers"] and H(C(w[k]["markers"]))==w[k]["markerRowsSha256"] and H("\n".join(x).encode())==w[k]["rawMarkerSha256"],"all actual eight logical/raw current rows");rowtexts[k]=x
    for prefix,count in ((O,36),(V,19)):
        sub={n.removeprefix(prefix):b for n,b in f.items()if n.startswith(prefix)}
        need(len(sub)==count and load(sub["manifest.json"])["files"]=={n:M(b)for n,b in sub.items()if n!="manifest.json"},"all owner raw members and exact manifest")
    j=load(f[O+"resource-uses-join.json"]);v=load(f[V+"vtk-import/vtk-import-join.json"]) if V+"vtk-import/vtk-import-join.json"in f else load(f[V+"vtk-import-join.json"])
    need(load(f[O+"summary.json"])==dict(classification="no_gap_observed",lane="web",failedGuards=[]),"actual SDK observer success")
    oldsrc=f[O+"prior-old-source.stdout"];oldexit=f[O+"prior-old-source.exit"]
    need(M(oldsrc)==old["members"]["source.stdout"]and M(oldexit)==old["members"]["source.exit"],"literal genuine old actual SDK source raw")
    prior=g["node"](oldsrc,int(oldexit),"red");need(H(C(prior["witnesses"]))==old["logicalOldRowsSha256"]and H(C(prior["controls"]))==old["healthyControlsSha256"],"literal original complete healthy and missing method")
    bb=[b for b in blocks if "# R96_RESOURCE_USES_WEB "in b];need(len(bb)==1 and bb[0].encode()==f[O+"installed-canonical.stdout"],"actual canonical installed TAP block literal")
    installed=g["node"](f[O+"installed-canonical.stdout"],0,"green",prior);need(installed==j["installed"]==load(f[O+"installed.receipt.json"]),"frozen original installed raw guard exact")
    need(all(j[k]for k in ("allExact","allEightCases","priorExactControls","oldOfficialReferenceRetained","oldScopedNodeSuccess","oldSharedSetupExact","originalSharedOfficialWholeFailureRetained","allFourOldStrictModes","bothCpuAndAssetEntries","orderedOwnedRegisteredHandleUses","wholeRegisteredNodeAndPartCaps","oneRawCallPerQuery","oneFreshProducer"))and j["maxNodes"]==j["maxParts"]==65536 and not j["repeatFocusedSourceRuntime"]and j["strictModes"]==["Bundler","NodeNext"],"exact original SDK owner flags")
    rawtexts=[l.removeprefix(g["MARK"])for l in sl if l.startswith(g["MARK"])]
    ins=[l.removeprefix("# "+g["MARK"])for l in f[O+"installed-canonical.stdout"].decode().splitlines()if l.startswith("# "+g["MARK"])]
    need(len(rawtexts)==8 and rawtexts==ins==rowtexts["resourceUsesWitness"],"sole insertion-order-preserving reconstruction from literal actual source and installed reporter markers")
    rr=[g["L"](x)for x in rawtexts]
    need(all(json.dumps(v,separators=(",",":"),ensure_ascii=False)==x for v,x in zip(rr,rawtexts,strict=True))and rr==j["source"]["witnesses"]==j["installed"]["witnesses"]==j["currentCanonicalWitness"]["markers"]and j["currentCanonicalWitness"]==w["resourceUsesWitness"],"actual source/installed/raw reporter bytes and exact sorted receipt value identity")
    need(H(C(rr))=="674af299fe816e4ae2c6cac69795d939b74afbd117781afad237ef4d19896329"and H("\n".join(rawtexts).encode())=="389ebc76d1a9934453b496b1c4f7af99b52db2f9ee23a9ee4be954eb1aef3b94","exact complete expected logical and raw current SDK rows")
    # Preserve and explicitly reproduce the sole original hard verifier failure.
    sorted_row=j["source"]["witnesses"]
    try:g["rows_validate"](sorted_row,"green",prior)
    except ValueError as exc:need(str(exc)=="exact desired versus sole absence row CPU identity","exact original hard failed guard")
    else:raise ValueError("original sorted receipt unexpectedly passed")
    need(g["gd"](rr[0]["gold"])==rr[1]["goldDigest"]=="fba6c423a7e38e0b4af456c5194584bb97516dbb48c96b17067a0f5d7338d170"and g["gd"](sorted_row[0]["gold"])=="f20d57f352c4541cd1ba4553d202264b631a59086e12c48db52286bb65e3ab25","exact order-sensitive original raw and sorted gold hashes")
    need(g["rows_validate"](rr,"green",prior)==prior["controls"],"corrected raw-only pure replay of every original guard assertion")
    # Reconstruct original source receipt, but do not overwrite the actual sorted receipt.
    want=[e+": R96 "+t for e in g["ENTRIES"]for t in g["TITLES"]];need([n for n in names if n in want]==want,"actual exact SDK source names")
    source=dict(classification="no_gap_observed",actualSpecReporter=True,actualNamedTests=want,actualNamedCount=8,witnesses=rr,controls=prior["controls"],sourceLog=M(f[E+"sdk.log"]),noNewSourceRuntime=True)
    need(source==j["source"]==load(f[O+"source.receipt.json"]),"actual sorted receipt values exact to freshly parsed raw order")
    oo=load(f[O+"old-node-origin.json"]);need(oo["all58OldNodeMembersExact"]and oo["all21OldSetupMembersExact"]and oo["allFourOldStrictModes"]and oo["oldInstalledBeforeAfterExact"]and oo["oldIndependent"]==h["independent"]and load(f[O+"installed-origin.json"])["actualInstalledStrictBothModes"],"literal archived prior actual old Node/setup and canonical TS")
    for mode,module in (("Bundler","ESNext"),("NodeNext","NodeNext")):
        n="source-type-"+mode;cmd=load(f[O+n+".command.json"]);cfg=load(f[O+n+".json"]);cwd="/home/runner/work/_temp/r96-resource-uses-source-types";root="/home/runner/work/tria-rs/tria-rs/packages/tria-web";compiler=root+"/node_modules/typescript/bin/tsc"
        expected=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[],paths={"@tria-rs/web":[root+"/src/index.ts"],"@tria-rs/web/gpu":[root+"/src/gpu.ts"]}),files=[root+"/test/r96-resource-uses.types.ts"])
        need(cmd==dict(argv=["node",compiler,"--project",cwd+"/"+n+".json","--pretty","false"],cwd=cwd,exit=0)and cfg==expected and f[O+n+".exit"]==b"0\n"and not f[O+n+".stderr"] and g["types"](f[O+n+".stdout"],0,"green")==load(f[O+n+".receipt.json"])==j["strictSource"][mode],"genuine exact actual focused TS compiler raw command/config/receipt "+mode)
    for k,n in (("sdkLog","sdk.log"),("consumerLog","npm-consumer.log"),("archive","npm/tria-rs-web-1.0.0.tgz"),("report","npm/web-package-report.json"),("emission","sdk-emission.json")):need(j[k]==M(f[E+n]),"same one actual producer "+k)
    need(v["allExact"] and v["allFourStrictPassed"] and v["priorCorrectedNativeActualCarried"]and v["effectiveV2FixtureOnly"] and v["effectiveV3FixtureOnly"]and v["originalCorrectedSharedWebV2FailureRetained"]and v["markers"]==w["vtkImportWitness"]["markers"]and v["sourceRawMarkerSha256"]==v["installedRawMarkerSha256"]==w["vtkImportWitness"]["rawMarkerSha256"]and v["installedStrict"]==w["vtkImportWitness"]["types"]and set(v["sourceStrictModes"])=={"Bundler","NodeNext"},"separate actual VTK observer and actual hard terminal scoped success")
    for k,n in (("sourceSdkLog","sdk.log"),("sourceSdkExit","sdk.exit"),("installedNpmLog","npm-consumer.log"),("installedNpmExit","npm-consumer.exit"),("sdkEmission","sdk-emission.json"),("canonicalArchive","npm/tria-rs-web-1.0.0.tgz"),("canonicalReport","npm/web-package-report.json")):need(v[k]==M(f[E+n]),"VTK same actual producer "+k)
    for mode in ("Bundler","NodeNext"):
        need(mode in v["sourceStrictModes"] and v["sourceStrictModes"][mode]["actual"],"actual VTK focused source strict")
    inv=H(C([[n,v["sha256"]]for n,v in sorted(rows.items())]));need(inv==s["installedInventorySha256"],"actual canonical package exact inventory digest")
    lessons=strict["parse_lessons"](npm,q["lessons"]);need([dict(scope=x["scope"],canonicalSha256=H(C(x)))for x in lessons]==s["lessons"],"all nine actual current canonical learning lessons")
    currentW={n:H(f[W+n+"_bg.wasm"])for n in abi};oldW={n:q["packageFiles"]["wasm/"+n+"_bg.wasm"]["sha256"]for n in abi}
    for cur,prev in zip(lessons,q["lessons"],strict=True):
        need(cur["archiveSha256"]==H(ar) and cur["inventoryBefore"]==cur["inventoryAfter"]==inv and cur["packageMembers"]==70,"same one actual learning package")
        z=copy.deepcopy(cur);z["archiveSha256"]=q["archive"]["sha256"];z["inventoryBefore"]=z["inventoryAfter"]=q["strictReceipt"]["installedInventorySha256"]
        if "wasmSha256"in z.get("witness",{}):
            names=[n for n,x in currentW.items()if x==z["witness"]["wasmSha256"]];need(len(names)==1,"exact current learning module");z["witness"]["wasmSha256"]=oldW[names[0]]
        need(H(C(z))==prev["canonicalSha256"],"exact previous all nine lesson semantics apart from identity")
    return dict(allExact=True,originalWholeFailureRetained=True,originalSdkHardFailure="exact desired versus sole absence row CPU identity",actualOriginalSource931=True,actualOriginalInstalled563=True,actualOriginalStrict64=True,actualOriginalGlobalHardSuccess=True,actualOriginalVtkHardSuccess=True,actualOriginalSdkObserverSuccess=True,pureSdkHardJoinRepaired=True,originalSortedReceiptFailureReproduced=True,rawInsertionOrderFromOriginalSourceAndInstalled=True,sortedReceiptValuesEqual=True,rawRowsSha256=w["resourceUsesWitness"]["rawMarkerSha256"],sdkRowsSha256=w["resourceUsesWitness"]["markerRowsSha256"],rawGoldDigest=g["gd"](rr[0]["gold"]),sortedGoldDigest=g["gd"](sorted_row[0]["gold"]),originalStrictReceipt=M(f[E+"strict-receipt.json"]),originalSdkOwner=M(f[O+"resource-uses-join.json"]),originalVtkOwner=M(f[V+"vtk-import-join.json"]),currentGenerated=generated,compilerInputs=406,compilerInputSha256=binding["inputs"]["sha256"],compilerOutputs=11,package=M(ar),packageMembers=rows,canonicalReport=M(f[E+"npm/web-package-report.json"]),sdkEmission=M(f[E+"sdk-emission.json"]),emittedMembers=30,sourceSdkTests=931,installedTests=563,installedTapBlocks=74,strictTypeFixtures=64,all76Witnesses=True,all62RawMarkerGroups=True,rawAbi=abi,allNinePriorLessonSemanticsExact=True,priorV1AndV2OriginalFailuresRetained=True,priorGpuStrictCarryExact=True,all109OriginalMembersExact=True,newWebBuild=False,newSdkRuntime=False,newPack=False,newTypeScriptCompiler=False,newNativeRuntime=False,newBrowserRuntime=False,newGpuStrict=False)
def main():
    p=argparse.ArgumentParser();p.add_argument("--source-only",action="store_true");p.add_argument("--archive",type=Path);p.add_argument("--local-zip",type=Path);p.add_argument("--local-log",type=Path);p.add_argument("--out",type=Path);p.add_argument("--hard",action="store_true");a=p.parse_args();o=load((HERE/"origin.json").read_bytes());local=a.local_zip is not None
    head,tree,pins,op=source_gate(o,local)
    if a.source_only:print("R96 Web V3 supplement source exact");return
    need((a.archive is None)==local and a.out is not None,"one original expanded artifact or original local ZIP plus output")
    f=local_zip(a.local_zip,o)if local else all_files(a.archive);need(local==(a.local_log is not None),"local original log available only for independent audit")
    if local:log_gate(a.local_log,o,f)
    result=validate(f,o,pins,op);result.update(schema="tria-r96-web-v3-pure-sdk-hard-join-supplement",originalOrigin=o["origin"],originalArchive=o["original"],originalLog=o["log"],localOriginalCompressedAndLogReread=local,hostedOriginalExpandedBytesMatchIndependent=True,currentSource=dict(helper=head,tree=tree,effective=EFF,effectiveTree=ET),originalSource=dict(helper=ORIG,tree=OT,effective=EFF),originSeal=M((HERE/"origin.json").read_bytes()))
    b=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    if a.hard:need(a.out.read_bytes()==b,"exact pure supplement repeated receipt")
    else:need(not a.out.exists(),"never overwrite evidence");a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(b)
    print("R96 pure SDK hard-join supplement PASS",len(f),M(b))
if __name__=="__main__":main()
