#!/usr/bin/env python3
"""R87 V2 exact prior V1 Web producer reuse and two actual missing focused strict source checks; never a producer."""
import base64,hashlib,json,os,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
ROOT=Path.cwd().resolve()
OUT=ROOT/"dist/r87-combined-fresh-web"
WASM=ROOT/"packages/tria-web/wasm"
HERE=ROOT/"scripts/r87-fresh-host"
BASE="92d12cbbfe4c77533b3a1467ae7dcac908418f69"
BT="713be7e1139f384a3cbd9c2cfbd5a901301d721b"
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def unique(xs):
    d={}
    for k,v in xs:need(k not in d,"duplicate key "+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def rd(p):return load(p.read_bytes())
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT)
def direct(rev,n):return git("show",rev+":"+n)
def sha_file(p):return H(p.read_bytes())
def safe(n):
    p=PurePosixPath(n);need(p.as_posix()==n and not p.is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")),"unsafe member "+n)
def prior():
    p=rd(HERE/"prior-actual.json");raw=base64.b64decode(p["oldStrictBase64"],validate=True);s=load(raw);o=p["origin"]
    need(M(raw)==p["priorActualStrict"]==dict(bytes=7175,sha256="2e8c461d1ba4594b78842718564086495eea8f4fa96731bdb60bdb03370fb027") and s["allExact"] and s["checkout"]=="da1518dc4e9ac46dacc43c39f1fd07fb35f8b346" and s["all59Witnesses"] and s["allNinePriorLessonSemanticsExact"] and s["newFreshWebCompile"] and s["nativeAliasCurrentFourPass"] and s["priorR86FreshWebV1FailureRetained"] and s["priorHistoricalWholeProviderFailureRetained"] and not s["newStudioCompileExecuted"] and not s["newStudioObservationExecuted"],"actual prior targeted V2 fresh Web success; historical V1 failure and separate Studio observation retained")
    need((o["originalBytes"],o["originalSha256"],o["run"],o["job"],o["artifact"])==(6333716,"94cb89541d6c5b3d616ce70d5927e60c504e205f13eed43b835f7fda84729f5e",52310086786,161778233021,18055669107) and o["wholeProviderConclusion"]=="success" and o["scopedProducerConclusion"]=="success" and o["priorV1SharedFailure"]==dict(run=52303935266,job=161757419808,artifact=18053862031,conclusion="failure"),"actual whole V2 success and exact failed V1 original retained")
    need(o["acceptedMainQualityRun"]==52320920363 and o["acceptedMainSource"]==p["priorAcceptedMain"]==BASE and o["acceptedMainTree"]==p["priorAcceptedMainTree"]==BT and p["priorIndependentScopedReceipt"]==dict(bytes=93755,sha256="0872da98f21e43756b14811e3b1be5c350dab5e1a846097b49d0108452cb963f") and p["priorIndependentMainReceipt"]==dict(bytes=32453,sha256="e3cf3173533bd737e673485402686e382b4499cc1ab2c32a05843eb5bdc52778") and p["priorIndependentPrReceipt"]==dict(bytes=30619,sha256="d7c6a274e0c7ecd56df74275405039737130cae27116b4df13df78044c191b9d"),"exact admitted ordinary R86 main/PR and scoped independent source receipts")
    need(len(p["priorWitnesses"])==59 and len(p["retainedRawMarkers"])==45 and len(p["lessons"])==9 and s["archiveSha256"]==p["archive"]["sha256"] and s["reportSha256"]==p["report"]["sha256"] and s["emissionSha256"]==p["emission"]["sha256"] and s["installedInventorySha256"]==p["inventorySha256"] and s["sdkTests"]==797 and s["installedTests"]==429 and s["installedTapBlocks"]==57 and s["installedTypeFixtures"]==49 and s["packageMembers"]==70,"exact prior actual package counters/identity")
    b=direct(BASE,"packages/tria-web/wasm/BUILD_BINDING.json");need(M(b)==p["priorBinding"] and git("rev-parse",BASE+"^{tree}").decode().strip()==BT,"exact direct accepted main binding")
    old=load(b);ins=old["inputs"]["files"];outs=old["outputs"]
    need(old["mode"]=="fresh_build" and len(ins)==p["priorWebInputCount"]==349 and H(C(sorted(ins)))==p["priorWebInputNamesSha256"] and H(C(ins))==p["priorWebInputSha256"] and len(outs)==11 and H(C(sorted(outs)))==p["priorOutputNamesSha256"],"exact previous bound input/output inventory")
    need(all(H(direct(BASE,n))==h for n,h in {**ins,**outs}.items()),"all349+11 prior direct Git")
    need(direct(BASE,"packages/tria-web/wasm/SOURCES.sha256")=="".join(f"{h}  {n}\n" for n,h in sorted({**ins,**outs}.items())).encode(),"prior complete360 stamp")
    oldfiles={x["path"]:(x["bytes"],x["sha256"]) for x in p["packageFiles"]}
    need(len(oldfiles)==70 and H(C([[n,h] for n,(_,h) in sorted(oldfiles.items())]))==p["inventorySha256"],"complete prior70 inventory")
    need(len([n for n in oldfiles if not n.startswith("dist/")])==40 and all(M(direct(BASE,"packages/tria-web/"+n))==dict(bytes=z,sha256=h) for n,(z,h) in oldfiles.items() if not n.startswith("dist/")),"all40 ordinary accepted tracked package bytes")
    return p,old,oldfiles
def source(pre=False):
    p,old,_=prior();pins=rd(HERE/"source-pins.json");chain=pins["chain"]
    need(len(chain)==4 and chain[-2]==["29de6b10a490806515af308d08c1f45a199c6707","b8ec40f58e573b6f1b6355322b6727271290923e"] and chain[-1]==[BASE,BT],"bound current source exact chain; exact canonical sole accepted base")
    normalized,tree=chain[0]
    need(git("show","-s","--format=%P","HEAD").decode().strip()==normalized,"helper sole exact normalized parent")
    for i,(c,t) in enumerate(chain):
        need(git("rev-parse",c+"^{tree}").decode().strip()==t,"direct lineage exact tree")
        if i+1<len(chain):need(git("show","-s","--format=%P",c).decode().strip()==chain[i+1][0],"direct lineage exact parent")
    if pre:
        need(not git("status","--porcelain","--untracked-files=all"),"clean exact helper before any tracked emission")
        for n,v in p["priorGenerated"].items():need(M((ROOT/n).read_bytes())==v==M(direct(BASE,n))==M(direct("HEAD",n)),"prior generated exact before one fresh compile "+n)
    delta_names=git("diff","--name-only","--no-renames",BASE,normalized).decode().splitlines()
    need(len(delta_names)==len(pins["sourcePins"]) and set(delta_names)==set(pins["sourcePins"]),"full exact current product delta inventory")
    for n,v in pins["sourcePins"].items():
        b=(ROOT/n).read_bytes();need(M(b)==v and b==direct(normalized,n)==direct("HEAD",n),"exact current normalized source "+n)
    oldpins=rd(HERE/"prior-source-pins.json");need(len(oldpins)==p["priorSourcePinsCount"] and all(M(direct(BASE,n))==v for n,v in oldpins.items()),"all exact historical direct prior source pins")
    need(pins["retainedSourcePins"]=={n:v for n,v in oldpins.items() if n not in pins["sourcePins"]},"every prior unchanged path retained, all changed prior paths in exact source delta")
    for n,v in pins["retainedSourcePins"].items():
        b=(ROOT/n).read_bytes();need(M(b)==v and b==direct(BASE,n)==direct(normalized,n)==direct("HEAD",n),"exact retained prior fixture/control "+n)
    # One additive SDK consumer function/hook and one strict type fixture.
    original=direct(BASE,"scripts/npm_consumer.py");now=(ROOT/"scripts/npm_consumer.py").read_bytes()
    need(M(original)==p["oldConsumer"] and M(now)==pins["sourcePins"]["scripts/npm_consumer.py"],"current/prior exact npm source pins")
    inverse=now
    for name,fixture,witness in (("model_animation_actions","r87-model-actions.types.ts","modelAnimationActionsWitness"),):
        item=(","+json.dumps(fixture)).encode() if fixture else b""
        hooks=f'        package_report["{witness}"]=check_packed_{name}(stage,consumer)\n'.encode()
        if fixture:hooks+=f'        package_report["{witness}"]["types"]=packed_types["{fixture}"]\n'.encode()
        marker=("def check_packed_"+name+"(").encode();need(inverse.count(hooks)==inverse.count(marker)==1 and (not item or inverse.count(item)==1),"exact one owner consumer tuple/function/hooks "+name)
        first=inverse.index(marker);match=re.search(rb"(?m)^def ",inverse[first+1:]);need(match is not None,"exact following function boundary");last=first+1+match.start()
        inverse=(inverse[:first]+inverse[last:]).replace(hooks,b"",1)
        if item:inverse=inverse.replace(item,b"",1)
    need(inverse==original,"exact literal inverse of ONLY one additive R87 owner function/hook and one TS fixture")
    sys.path.insert(0,str(ROOT/"scripts"))
    from artifact_inputs import input_snapshot
    from package import project
    snap=input_snapshot(ROOT,{n for n,_ in project(rebuilding_web=True)},"web")
    files=snap["files"];need(snap["sha256"]==H(C(files))==pins["web"]["sha256"] and len(files)==pins["web"]["count"] and H(C(sorted(files)))==pins["web"]["namesSha256"],"exact normalized Web closure")
    need(all(H(direct(normalized,n))==h==H(direct("HEAD",n)) for n,h in files.items()),"all current direct Git inputs")
    before=old["inputs"]["files"];delta={"added":sorted(set(files)-set(before)),"removed":sorted(set(before)-set(files)),"changed":sorted(n for n in set(files)&set(before) if files[n]!=before[n])}
    need(delta==pins["web"]["delta"],"exact accepted/current input delta")
    return p,old,pins,snap
def parse_sdk(text,count):
    lines=text.splitlines()
    for k,v in (("tests",count),("suites",0),("pass",count),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        prefix="ℹ "+k+" ";need([s for s in lines if s.startswith(prefix)]==[prefix+str(v)],"source exact outcome "+k)
    need(len(re.findall(r"^[ \t]*✔ ",text,re.M))==count,"all exact source SDK pass rows")
    return lines
def parse_tap(text,counts):
    lines=text.splitlines();need(lines.count("TAP version 13")==len(counts),"exact installed TAP blocks")
    for k in ("tests","pass","suites","fail","cancelled","skipped","todo"):
        expect=counts if k in ("tests","pass") else [0]*len(counts);prefix="# "+k+" "
        need([s for s in lines if s.startswith(prefix)]==[prefix+str(n) for n in expect],"exact installed outcome "+k)
    need([s for s in lines if re.fullmatch(r"1\.\.\d+",s)]==["1.."+str(n) for n in counts] and lines.count("Packed strict declarations passed: Bundler")==lines.count("Packed strict declarations passed: NodeNext")==1,"exact installed TAP plans and both declaration modes")
    return lines
def parse_lessons(text,prior_lessons):
    result=[];dec=json.JSONDecoder();scopes=[x["scope"] for x in prior_lessons]
    for m in re.finditer(r'(?m)^\{\n  "scope": ',text):
        x,_=dec.raw_decode(text[m.start():])
        if x.get("scope") in scopes:result.append(x)
    need([x["scope"] for x in result]==scopes,"exact nine actual canonical lessons")
    return result
def archived_emission(pins):
    pkg=ROOT/"packages/tria-web";version=subprocess.check_output(["node",str(pkg/"node_modules/typescript/bin/tsc"),"--version"],cwd=ROOT).decode().strip()
    need(version=="Version 6.0.2","one actual pinned compiler")
    src={}
    for p in sorted((pkg/"src").rglob("*.ts")):
        n=p.relative_to(pkg).as_posix();data=p.read_bytes()
        need(not p.is_symlink() and data==direct("HEAD","packages/tria-web/"+n),"actual direct TS source "+n);src[n]=H(data)
    need(len(src)==10,"exact source TS inventory")
    expected={"dist/"+n.removeprefix("src/").removesuffix(".ts")+suffix for n in src for suffix in (".js",".js.map",".d.ts")}
    paths={p.relative_to(pkg).as_posix() for p in (pkg/"dist").rglob("*") if p.is_file()}
    need(paths==expected and len(paths)==30,"actual emitted30 inventory")
    output={}
    for n in sorted(paths):
        p=pkg/n;need(not p.is_symlink() and p.resolve()==p,"safe emission "+n);output[n]=sha_file(p)
    for n in src:
        stem=n.removeprefix("src/").removesuffix(".ts");m=rd(pkg/("dist/"+stem+".js.map"))
        need(m["file"]==Path(stem).name+".js" and m["sources"]==["../"+n] and (m["mappings"]=="" if stem=="types" else bool(m["mappings"])),"exact emitted source maps")
    need(all(sha_file(pkg/n)==h for n,h in pins["sdkPackage"].items()),"exact current product package source pins")
    return dict(scope="Actual pinned TypeScript source emission before isolated canonical npm pack",compiler=version,sourceHashes=src,outputHashes=output)
def raw_exports(p,stem):
    path=WASM/(stem+"_bg.wasm")
    # Parse the actual immutable archived Wasm export section; no module instantiation or producer.
    def leb(b,i):
        value=0
        for shift in range(0,35,7):
            n=b[i];i+=1;value|=(n&127)<<shift
            if n<128:return value,i
        raise ValueError("overlong unsigned Wasm LEB")
    b=path.read_bytes()
    need(b[:8]==b"\0asm\1\0\0\0","actual archived Wasm magic/version")
    i=8;exp=None;kinds=["function","table","memory","global","tag"]
    while i<len(b):
        k=b[i];n,j=leb(b,i+1);end=j+n;need(end<=len(b),"bounded Wasm section")
        if k==7:
            need(exp is None,"single Wasm export section");exp=[];count,j=leb(b,j)
            for _ in range(count):
                length,j=leb(b,j);name=b[j:j+length].decode();j+=length;kind=b[j];_,j=leb(b,j+1)
                exp.append([name,kinds[kind]])
            need(j==end and len({n for n,_ in exp})==len(exp),"complete unique Wasm exports")
        i=end
    need(exp is not None and i==len(b),"complete actual archive Wasm")
    pub=sorted(x for x in exp if x[0].startswith("triaengine_"))
    expected=p["rawExports"][stem];added=expected["added"];old=[x for x in pub if x not in added]
    want=[["triaengine_model_action_snapshot","function"]] if stem.endswith("_gpu") else []
    need(added==want and all(pub.count(x)==1 for x in added) and (len(old),H(C(old)))==(expected["oldCount"],expected["oldSha256"]) and (len(pub),H(C(pub)))==(expected["newCount"],expected["newSha256"]),"exact sole GPU additive, CPU unchanged raw exports "+stem)
    d=(WASM/(stem+".d.ts")).read_bytes()
    previous=[b"  geometry_closest_surface_point(id: number, point: Float32Array, max_distance: number, max_triangles: number, matrix: Float32Array): Float64Array;",b"  pick_draw_surface_hits(origin: Float32Array, direction: Float32Array, max_draws: number): Float64Array;",b"  pick_draw_hits(origin: Float32Array, direction: Float32Array, max_draws: number): Float64Array;",b"  camera_view_matrices(region: Uint32Array): Float32Array;",b"  export_geometry_obj(id: number, max_bytes: number): Uint8Array;",b"  set_node_draw_layer_mask_at(id: number, part_index: number, mask: number): void;",b"  set_node_draw_layer_mask(id: number, mask: number): void;",b"  node_draw_layer_masks(id: number): Uint32Array;"]
    # The action route exists only in the asset-capable module.
    previous += [b"  import_pcd(bytes: Uint8Array): number;",b"  node_local_normal_to_world(id: number, normal: Float32Array): Float32Array;",b"  node_world_normal_to_local(id: number, normal: Float32Array): Float32Array;",b"  unproject_point(x: number, y: number, depth: number): Float32Array;"]
    if stem.endswith("_gpu"):
        previous.append(b"  model_authored_camera_snapshot(id: number, max_bytes: number): Uint8Array;")
        previous.append(b"  model_action_snapshot(id: number, max_actions: number): Float64Array;")
    else:need(b"model_authored_camera_snapshot" not in d and b"model_action_snapshot" not in d,"asset model APIs remain absent CPU")
    need(all(d.count(x)==1 for x in previous),"all retained and new exact raw declarations "+stem)
    for suffix in (".js",".d.ts","_bg.wasm.d.ts"):
        b=(WASM/(stem+suffix)).read_bytes();oldb=direct(BASE,"packages/tria-web/wasm/"+stem+suffix)
        n=b"model_action_snapshot";need((n in b)==stem.endswith("_gpu") and n not in oldb,"exact new asset-only binding "+stem+suffix)
        need(all(v in b and v in oldb for v in (b"geometry_closest_surface_point",b"pick_draw_surface_hits",b"pick_draw_hits",b"camera_view_matrices",b"export_geometry_obj",b"set_node_draw_layer_mask_at",b"unproject_point",b"node_draw_layer_masks",b"import_pcd",b"node_local_normal_to_world",b"node_world_normal_to_local")),"all retained prior raw bindings "+stem+suffix)
        need((b"model_authored_camera_snapshot" in b)==stem.endswith("_gpu") and (b"model_authored_camera_snapshot" in oldb)==stem.endswith("_gpu"),"retained asset-only camera metadata "+stem+suffix)
    return dict(count=len(pub),sha256=H(C(pub)),added=added)
def post():
    prior_doc,old,pins,snap=source();p=prior_doc
    reuse=rd(OUT/"web-reused-v1.json");history=rd(HERE/"prior-web-v1.json");v1=history["priorWeb"];studio_reuse=rd(OUT/"studio-reused-v1.json");native_reuse=reuse["priorNativeReuse"]
    need(reuse["schema"]=="tria-r87-web-v1-reused-v2" and reuse["allExact"] and reuse["source"]["checkout"]==git("rev-parse","HEAD").decode().strip() and reuse["source"]["normalized"]==pins["chain"][0][0] and reuse["actualV1WholeFailureRetained"] and reuse["all61PriorMembersExact"] and reuse["all353InputBytesIdentical"] and reuse["allTenGeneratedExact"] and reuse["allThirtyArchivedEmissionExact"] and reuse["all70CanonicalPackageExact"] and reuse["onlyMissingTwoFocusedSourceStrictPlanned"],"exact immutable prior actual V1 producer adoption")
    need(all(not reuse[k] for k in ("newWebBuildExecuted","newTypeScriptEmissionExecuted","newCanonicalPackExecuted","newSdkRuntimeExecuted","newStudioBuildExecuted","newStudioBrowserExecuted","newNativeTestExecuted")) and reuse["originalArchive"]==v1["archive"] and reuse["oldV1PartialOwnerFailure"]==v1["rawFailure"] and reuse["actualPriorProducer"]["wholeConclusion"]=="failure","prior V1 failure preserved, no second producer or native/Studio observation")
    need(native_reuse["priorNativeActualSuccess"] and native_reuse["all33MembersExact"] and native_reuse["allFourProfilesExact"] and native_reuse["actualPassed"]==8 and not native_reuse["newNativeTestExecuted"] and native_reuse["actualNativeReceipt"]==history["priorNative"]["independentReceipt"],"exact prior V1 native actual all four profiles reused")
    need(studio_reuse["schema"]=="tria-r87-studio-reused-v1" and studio_reuse["allExact"] and studio_reuse["priorWholeProviderFailureRetained"] and studio_reuse["priorStudioScopeActualSuccess"] and studio_reuse["rawFiles"]==402 and studio_reuse["all431PriorMembersExact"] and studio_reuse["oldAll172SamePathLiteral"] and studio_reuse["newOnly230ExactInventory"] and all(not studio_reuse[k]for k in("newStudioCompileExecuted","newStudioObservationExecuted","newNativeOracleExecuted")) and reuse["studioReuse"]==M((OUT/"studio-reused-v1.json").read_bytes()),"exact separately verified Studio scope, original whole failure retained")
    need(reuse["canonicalArchive"]==M((OUT/"npm/tria-rs-web-1.0.0.tgz").read_bytes())==v1["archivePackage"] and reuse["canonicalReport"]==M((OUT/"npm/web-package-report.json").read_bytes())==v1["report"] and reuse["canonicalEmission"]==M((OUT/"sdk-emission.json").read_bytes())==v1["emission"],"exact already actual historical canonical archive/report/emission")
    binding=rd(WASM/"BUILD_BINDING.json");need(binding["mode"]=="fresh_build" and binding["kind"]=="web" and binding["inputs"]==snap and len(binding["outputs"])==11 and H(C(sorted(binding["outputs"])))==p["priorOutputNamesSha256"],"actual exact fresh bound input/output")
    need(binding["tools"]["rustc"].splitlines()[0].startswith("rustc 1.101.0 ") and binding["tools"]["cargo"].startswith("cargo 1.101.0 ") and binding["tools"]["wasm-bindgen"]=="wasm-bindgen 0.2.105" and binding["options"]["contract"]==old["options"]["contract"],"actual pinned build recipe/tools")
    need(all(sha_file(ROOT/n)==h for n,h in binding["outputs"].items()),"all actual bound generated/license bytes")
    need((WASM/"SOURCES.sha256").read_bytes()=="".join(f"{h}  {n}\n" for n,h in sorted({**snap["files"],**binding["outputs"]}.items())).encode(),"exact complete current stamp")
    gen={x.relative_to(ROOT).as_posix():M(x.read_bytes()) for x in WASM.iterdir()};need(len(gen)==10 and set(gen)==set(p["priorGenerated"]),"exact generated module inventory")
    changed=sorted(n for n in gen if gen[n]!=p["priorGenerated"][n]);need(set(changed)==set((OUT/"changed.txt").read_text().splitlines()) and {"packages/tria-web/wasm/BUILD_BINDING.json","packages/tria-web/wasm/SOURCES.sha256"}<=set(changed),"actual generated delta exact")
    need({n:h for h,n in (x.split("  ",1) for x in (OUT/"wasm.sha256").read_text().splitlines())}=={Path(n).name:v["sha256"] for n,v in gen.items()},"actual generated digest file exact")
    for n in ("build","verify","tsc","sdk","npm-consumer","dependency-fetch","dependency-cpu-tree","dependency-gpu-tree","notices","standalone-fmt","standalone-clippy","studio-fmt","studio-clippy","studio-wasm-clippy"):
        need((OUT/(n+".exit")).read_bytes()==(OUT/(n+"-tee.exit")).read_bytes()==b"0\n" and (OUT/(n+".log")).is_file(),"actual producer/canonical/locked dependency gate exit "+n)
    for n in ("build","verify"):
        lines=(OUT/(n+".log")).read_text().splitlines();need(lines.count("Fresh Web binding matches current sources and both module output inventories.")==1 and lines.count(f"Bound {len(snap['files'])} source files and 11 generated files")==1,"actual fresh build and independent verify "+n)
    need((OUT/"dependency-commands.txt").read_text().splitlines()==[
        "cargo fetch --locked --manifest-path crates/tria-wasm/Cargo.toml",
        "cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p}",
        "cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p} --features gpu,assets"],"exact locked online dependency hydration")
    need((OUT/"studio-check-commands.txt").read_text().splitlines()==[
        "cargo fmt --manifest-path apps/studio/Cargo.toml --all -- --check",
        "cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --all-targets -- -D warnings",
        "cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --lib --target wasm32-unknown-unknown -- -D warnings"],"exact ordinary isolated Studio strict format/native+wasm Clippy commands")
    need((OUT/"notices.log").read_text().splitlines()==["packages/tria-web/THIRD_PARTY.txt matches 78 crates"],"unchanged exact 78-crate notices actual check")
    abi={n:raw_exports(p,n) for n in ("tria_wasm","tria_wasm_gpu")}
    src=(OUT/"sdk.log").read_text();npm=(OUT/"npm-consumer.log").read_text();source_lines=parse_sdk(src,805)
    taps=p["priorTapCounts"]+[8];need(len(taps)==58 and sum(taps)==437,"exact installed totals")
    installed=parse_tap(npm,taps)
    report=rd(OUT/"npm/web-package-report.json");ar=OUT/"npm/tria-rs-web-1.0.0.tgz"
    need(report["name"]=="@tria-rs/web" and report["archive"]==ar.name and report["archiveBytes"]==ar.stat().st_size and report["archiveSha256"]==sha_file(ar) and report["toolchain"]["typescript"]=="Version 6.0.2" and report["toolchain"]["node"]=="v24.22.3" and report["toolchain"]["npm"]=="11.19.1","actual package/report/toolchain exact")
    prev={x["path"]:(x["bytes"],x["sha256"]) for x in p["packageFiles"]};rows={x["path"]:(x["bytes"],x["sha256"]) for x in report["files"]};need(len(rows)==len(report["files"])==70 and set(rows)==set(prev),"exact complete previous70 package names")
    packed={}
    with tarfile.open(ar,"r:gz") as tar:
        for m in tar:
            safe(m.name);need(m.isfile() and m.name.startswith("package/"),"regular tar package entry")
            n=m.name.removeprefix("package/");need(n in rows and n not in packed and n.casefold() not in {x.casefold() for x in packed},"distinct expected package entry")
            b=tar.extractfile(m).read();need((len(b),H(b))==rows[n] and m.size==len(b) and b==(ROOT/"packages/tria-web"/n).read_bytes(),"packed actual canonical identity "+n)
            if not n.startswith(("dist/","wasm/")):need(b==direct("HEAD","packages/tria-web/"+n),"packed tracked source "+n)
            packed[n]=H(b)
    need(set(packed)==set(rows) and report["unpackedBytes"]==sum(z for z,h in rows.values()),"exact package byte inventory")
    emission=rd(OUT/"sdk-emission.json");need(emission==archived_emission(pins) and all(packed[n]==h for n,h in {**emission["sourceHashes"],**emission["outputHashes"]}.items()),"exact actual source/packed emission")
    expected_changed=set(pins["sdkPackage"])|{"dist/models.d.ts","dist/models.js","dist/models.js.map","dist/types.d.ts"}|{n.removeprefix("packages/tria-web/") for n in changed}
    actual_changed={n for n,h in packed.items() if h!=prev[n][1]};need(actual_changed==expected_changed,"exact package delta and retention "+str(sorted(actual_changed^expected_changed)))
    witnesses={k:v for k,v in report.items() if k.endswith("Witness")};need(len(witnesses)==60,"exact current60 witnesses")
    new={k:witnesses.pop(k) for k in ("modelAnimationActionsWitness",)};need(len(witnesses)==59 and {k:H(C(v)) for k,v in witnesses.items()}==p["priorWitnesses"] and H(C(witnesses))==p["allPriorWitnessesSha256"],"all59 exact prior canonical witnesses")
    allw={**witnesses,**new};types={k:v["types"] for k,v in allw.items() if "types" in v};tf=p["priorTypes"]+["r87-model-actions.types.ts"]
    need(len(types)==len(tf)==50 and {v["fixtureSha256"] for v in types.values()}=={sha_file(ROOT/"packages/tria-web/test"/n) for n in tf} and all(v["resolutions"]==["Bundler","NodeNext"] for v in types.values()),"all50 actual strict installed fixtures both modes")
    for name,pin in p["retainedRawMarkers"].items():
        a=[x[len(name)+1:] for x in source_lines if x.startswith(name+" ")];b=[x[len(name)+3:] for x in installed if x.startswith("# "+name+" ")]
        need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==pin,"exact45 prior source/installed marker groups "+name)
    rawrows={}
    for mark,k,count in (("R87_ACTION_WEB","modelAnimationActionsWitness",8),):
        current_rows=[load(x.removeprefix(mark+" ")) for x in source_lines if x.startswith(mark+" ")]
        packed_rows=[load(x.removeprefix("# "+mark+" ")) for x in installed if x.startswith("# "+mark+" ")]
        need(len(current_rows)==count and current_rows==packed_rows==new[k]["cases"],"exact complete actual source/installed rows "+mark);rawrows[k]=current_rows
    owner=rd(OUT/"model-actions/model-actions-join.json")
    need(owner["allExact"] and owner["allEightCases"] and owner["priorExactControls"] and owner["oldOfficialReferenceRetained"] and owner["oldScopedNodeSuccess"] and owner["rawPacketWords"]==10 and owner["assetOnly"] and owner["storedFadeWeightsNotEffectiveInfluence"] and owner["currentCanonicalWitness"]==new["modelAnimationActionsWitness"] and owner["source"]["witnesses"]==owner["installed"]["witnesses"]==rawrows["modelAnimationActionsWitness"] and owner["strictModes"]==["Bundler","NodeNext"] and set(owner["strictSource"])=={"Bundler","NodeNext"} and owner["oneFreshProducer"] and not owner["repeatFocusedSourceRuntime"],"exact current source, installed and prior model-action owner actual")
    for k,n in (("sdkLog","sdk.log"),("consumerLog","npm-consumer.log"),("archive","npm/tria-rs-web-1.0.0.tgz"),("report","npm/web-package-report.json"),("emission","sdk-emission.json")):need(owner[k]==M((OUT/n).read_bytes()),"exact one actual current producer "+k)
    for mode in ("Bundler","NodeNext"):
        q=OUT/"model-actions";n="source-type-"+mode
        cfg=rd(q/(n+".json"));command=rd(q/(n+".command.json"));raw=(q/(n+".stdout")).read_bytes()
        need(cfg["compilerOptions"]["strict"] and cfg["compilerOptions"]["noEmit"] and not cfg["compilerOptions"]["skipLibCheck"] and cfg["compilerOptions"]["moduleResolution"]==mode and cfg["files"]==[str(ROOT/"packages/tria-web/test/r87-model-actions.types.ts")],"only current actual focused noEmit declaration mode "+mode)
        need(command["exit"]==0 and command["argv"][0:3]==["node",str(ROOT/"packages/tria-web/node_modules/typescript/bin/tsc"),"--project"] and command["argv"][4:]==["--pretty","false"] and Path(command["argv"][3]).name==n+".json" and (q/(n+".exit")).read_bytes()==b"0\n" and raw==b"" and (q/(n+".stderr")).read_bytes()==b"","genuine new exact focused strict source exit "+mode)
        need(rd(q/(n+".receipt.json"))==owner["strictSource"][mode],"actual owner current strict raw receipt "+mode)
    inv=H(C([[n,h] for n,h in sorted(packed.items())]));lessons=parse_lessons(npm,p["lessons"])
    prior_wasm={n:prev["wasm/"+n+"_bg.wasm"][1] for n in ("tria_wasm","tria_wasm_gpu")};current_wasm={n:packed["wasm/"+n+"_bg.wasm"] for n in prior_wasm}
    for cur,prev_lesson in zip(lessons,p["lessons"],strict=True):
        need(cur["archiveSha256"]==report["archiveSha256"] and cur["inventoryBefore"]==cur["inventoryAfter"]==inv and cur["packageMembers"]==70,"actual nine lesson package identities")
        norm=json.loads(json.dumps(cur));norm["archiveSha256"]=prev_lesson["archiveSha256"];norm["inventoryBefore"]=norm["inventoryAfter"]=prev_lesson["inventoryBefore"]
        if "wasmSha256" in prev_lesson.get("witness",{}):
            old_sha=prev_lesson["witness"]["wasmSha256"];stem=next(n for n,h in prior_wasm.items() if h==old_sha)
            need(norm["witness"]["wasmSha256"]==current_wasm[stem],"actual current lesson wasm identity")
            norm["witness"]["wasmSha256"]=old_sha
        need(norm==prev_lesson,"exact prior full lesson semantic objects; only current package/module identities vary")
    receipt=dict(scope="R87 V2 exact single prior V1 actual fresh CPU/GPU Web producer reuse, two new focused strict source checks, current complete package/witness/lesson and historical failure joins",checkout=git("rev-parse","HEAD").decode().strip(),inputCount=len(snap["files"]),outputCount=11,bindingSha256=sha_file(WASM/"BUILD_BINDING.json"),inputSha256=snap["sha256"],inputNamesSha256=H(C(sorted(snap["files"]))),inputDelta=pins["web"]["delta"],generatedMembers=10,changedGenerated=changed,sdkTests=805,installedTests=437,installedTapBlocks=58,installedTypeFixtures=50,resolutions=["Bundler","NodeNext"],retainedWitnesses=59,retainedRawMarkerGroups=45,all60Witnesses=True,rawPublicExports=abi,emittedMembers=30,emissionSha256=sha_file(OUT/"sdk-emission.json"),changedPackageMembers=sorted(actual_changed),archiveSha256=sha_file(ar),archiveBytes=ar.stat().st_size,reportSha256=sha_file(OUT/"npm/web-package-report.json"),packageMembers=70,installedInventorySha256=inv,lessons=[dict(scope=x["scope"],canonicalSha256=H(C(x))) for x in lessons],allNinePriorLessonSemanticsExact=True,priorActualStrictReceipt=p["priorActualStrict"],priorWholeProviderConclusion="success",priorScopedProducerConclusion="success",priorR86FreshWebV1FailureRetained=True,priorR86FreshWebV2ActualSuccess=True,priorR86AcceptedMainIndependentReceipt=p["priorIndependentMainReceipt"],priorHistoricalWholeProviderFailureRetained=True,newFreshWebCompile=False,priorR87FreshWebV1FailureRetained=True,priorR87FreshWebV1ProducerScopeSuccess=True,reusedPriorR87FreshWebV1=True,priorV1WebActualOrigin=reuse["actualPriorProducer"],priorV1WebReuse=M((OUT/"web-reused-v1.json").read_bytes()),priorV1NativeReuse=native_reuse,priorV1StudioReuse=M((OUT/"studio-reused-v1.json").read_bytes()),newFocusedSourceStrictChecks=2,newTypeScriptEmissionExecuted=False,newCanonicalPackExecuted=False,newSdkRuntimeExecuted=False,newStudioCompileExecuted=False,newStudioObservationExecuted=False,newNativeTestExecuted=False,studioOwnerSeparateHardJoinRequired=True,newOwnerReceipts={"modelAnimationActions":M((OUT/"model-actions/model-actions-join.json").read_bytes())},allExact=True)
    path=OUT/"strict-receipt.json";need(not path.exists(),"never replace actual receipt");path.write_text(json.dumps(receipt,indent=2)+"\n");print(path.read_text(),end="")
if __name__=="__main__":
    need(sys.argv[1:]==["post"],"V2 recovery only; no fresh producer/emission mode")
    post()
