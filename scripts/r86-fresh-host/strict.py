#!/usr/bin/env python3
"""Exact R86 fresh Web build and canonical npm/SDK evidence join; not a producer."""
import base64,hashlib,json,os,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
ROOT=Path.cwd().resolve()
OUT=ROOT/"dist/r86-combined-fresh-web"
WASM=ROOT/"packages/tria-web/wasm"
HERE=ROOT/"scripts/r86-fresh-host"
BASE="3f928c115d7b200ce60cceada805025ab216a18b"
BT="e3b972e1166dc280f12ffde8afb1cb370a3fd9de"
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
    need(M(raw)==p["priorActualStrict"]==dict(bytes=6514,sha256="36fc9338baec7f5d14059b365e955688648ba9a10ee666b992b855acd05e8e3e") and s["allExact"] and s["checkout"]=="9878a8997279cee9593f4663e9783f78e168c03b" and o["actualPriorWasmCompile"] is True and s["all58Witnesses"] and s["allNinePriorLessonSemanticsExact"] and s["priorR83V1FailedRetained"] is True and s["priorHistoricalWholeProviderFailureRetained"] is True and s["originalR85V1NativeFailureRetained"] is True,"exact admitted R85 actual scoped newly compiled Web, complete strict receipt and prior failures retained")
    need((o["originalBytes"],o["originalSha256"],o["run"],o["job"],o["artifact"])==(6294623,"92768d820ffc379932cb152c5bc427364f47e6143117c70ce10dcb1a446a431c",52274251819,161658476092,18042885744) and o["wholeProviderConclusion"]=="failure" and o["scopedProducerConclusion"]=="success","original R85 shared whole failure, scoped fresh Web success retained")
    need(o["separateStudioRecoveryRun"]==52276922499 and o["separateStudioRecoveryConclusion"]=="success" and o["separateStudioRecoveryJob"]==161667353278 and o["separateStudioRecoveryArtifact"]==18043136314 and o["separateStudioRecoveryIndependentReceipt"]==dict(bytes=128514,sha256="06439b90415157e5f143dd37b07a975c438237bfdfe55e88166ea1013c6b2961"),"exact separate R85 Studio recovery actual")
    need(o["acceptedMainQualityRun"]=="52285089901" and o["acceptedMainSource"]==BASE==p["priorAcceptedMain"] and o["acceptedMainTree"]==BT==p["priorAcceptedMainTree"] and p["priorIndependentScopedReceipt"]==dict(bytes=114441,sha256="7f9043b6f1191fa41489e22ec8811abf18aeed8610b895bbdabeb94225b684d6") and p["priorIndependentMainReceipt"]==dict(bytes=32493,sha256="1ae3079d465a110c4b05547a0bcbe5c21b54422493a613201486a56b3eecd4d2") and o["acceptedMainIndependentReceiptSha256"]==p["priorIndependentMainReceipt"]["sha256"] and o["acceptedMainCrossOwnerReceiptSha256"]=="bbbfaac107e1f01c863c5394fd7c01e9b5fb17f8084bcf9f5fdfcd733559bc92" and o["acceptedOrdinaryPrQualityRun"]==52278945998 and o["acceptedOrdinaryPrIndependentReceiptSha256"]=="55698d193ff250740b5712b4826e2799bb9f08787e32f8cb03d00f391ba7695f","exact accepted ordinary R85 main/PR quality and independent scoped proof")
    need(len(p["priorWitnesses"])==58 and len(p["retainedRawMarkers"])==44 and len(p["lessons"])==9 and s["archiveSha256"]==p["archive"]["sha256"] and s["reportSha256"]==p["report"]["sha256"] and s["emissionSha256"]==p["emission"]["sha256"] and s["installedInventorySha256"]==p["inventorySha256"] and s["sdkTests"]==789 and s["installedTests"]==421 and s["installedTapBlocks"]==56 and s["installedTypeFixtures"]==48 and s["packageMembers"]==70,"prior actual complete package identity/counts")
    b=direct(BASE,"packages/tria-web/wasm/BUILD_BINDING.json");need(M(b)==p["priorBinding"] and git("rev-parse",BASE+"^{tree}").decode().strip()==BT,"direct accepted base and prior fresh binding")
    old=load(b);ins=old["inputs"]["files"];outs=old["outputs"]
    need(old["mode"]=="fresh_build" and len(ins)==p["priorWebInputCount"]==344 and H(C(sorted(ins)))==p["priorWebInputNamesSha256"] and H(C(ins))==p["priorWebInputSha256"] and len(outs)==11 and H(C(sorted(outs)))==p["priorOutputNamesSha256"],"prior complete bound input/output inventory")
    need(all(H(direct(BASE,n))==h for n,h in {**ins,**outs}.items()),"all344+11 prior direct Git")
    need(direct(BASE,"packages/tria-web/wasm/SOURCES.sha256")=="".join(f"{h}  {n}\n" for n,h in sorted({**ins,**outs}.items())).encode(),"prior stamp355")
    oldfiles={x["path"]:(x["bytes"],x["sha256"]) for x in p["packageFiles"]}
    need(len(oldfiles)==70 and H(C([[n,h] for n,(_,h) in sorted(oldfiles.items())]))==p["inventorySha256"],"complete prior70 inventoried")
    need(len([n for n in oldfiles if not n.startswith("dist/")])==40 and all(M(direct(BASE,"packages/tria-web/"+n))==dict(bytes=z,sha256=h) for n,(z,h) in oldfiles.items() if not n.startswith("dist/")),"all40 accepted tracked package bytes")
    return p,old,oldfiles
def source(pre=False):
    p,old,_=prior();pins=rd(HERE/"source-pins.json");chain=pins["chain"]
    need(len(chain)==5 and chain[-2]==["d8573f7b834a13e6554901a1245949b29e8a1321","becb30780ec7e5c486c7fef65b3529b1d1ad405d"] and chain[-1]==[BASE,BT],"bound current source exact chain; exact canonical sole accepted base")
    normalized,tree=chain[0]
    need(git("show","-s","--format=%P","HEAD").decode().strip()==normalized,"helper sole exact normalized parent")
    for i,(c,t) in enumerate(chain):
        need(git("rev-parse",c+"^{tree}").decode().strip()==t,"direct lineage exact tree")
        if i+1<len(chain):need(git("show","-s","--format=%P",c).decode().strip()==chain[i+1][0],"direct lineage exact parent")
    a=pins["aliasOnlyV2"];path=a["source"];v1=direct(chain[1][0],path);v2=direct(normalized,path)
    before=b"    let invalid: [(u32, &[f32], f32, u32, &[f32]); 15] = [\n"
    after=b"    type InvalidCase<'a> = (u32, &'a [f32], f32, u32, &'a [f32]);\n    let invalid: [InvalidCase<'_>; 15] = [\n"
    need(git("diff","--name-status",chain[1][0],normalized).decode().splitlines()==["M\t"+path] and v1.count(before)==1 and v2.count(after)==1 and v2.replace(after,before,1)==v1 and M(v1)==a["before"] and M(v2)==a["after"],"sole literal alias-only child of failed V1 normalized source")
    if pre:
        need(not git("status","--porcelain","--untracked-files=all"),"clean exact helper before any tracked emission")
        for n,v in p["priorGenerated"].items():need(M((ROOT/n).read_bytes())==v==M(direct(BASE,n))==M(direct("HEAD",n)),"prior generated exact before one fresh compile "+n)
    delta_names=git("diff","--name-only","--no-renames",BASE,normalized).decode().splitlines()
    need(len(delta_names)==len(pins["sourcePins"]) and set(delta_names)==set(pins["sourcePins"]),"full exact current product delta inventory")
    for n,v in pins["sourcePins"].items():
        b=(ROOT/n).read_bytes();need(M(b)==v and b==direct(normalized,n)==direct("HEAD",n),"exact current normalized source "+n)
    oldpins=rd(HERE/"prior-source-pins.json");need(len(oldpins)==416 and all(M(direct(BASE,n))==v for n,v in oldpins.items()),"all416 historical direct prior source pins")
    need(pins["retainedSourcePins"]=={n:v for n,v in oldpins.items() if n not in pins["sourcePins"]},"every prior unchanged path retained, all changed prior paths in exact source delta")
    for n,v in pins["retainedSourcePins"].items():
        b=(ROOT/n).read_bytes();need(M(b)==v and b==direct(BASE,n)==direct(normalized,n)==direct("HEAD",n),"exact retained prior fixture/control "+n)
    # One additive SDK consumer function/hook and one strict type fixture.
    original=direct(BASE,"scripts/npm_consumer.py");now=(ROOT/"scripts/npm_consumer.py").read_bytes()
    need(M(original)==p["oldConsumer"] and M(now)==pins["sourcePins"]["scripts/npm_consumer.py"],"current/prior exact npm source pins")
    inverse=now
    for name,fixture,witness in (("closest_surface_point","r86-closest-surface.types.ts","closestSurfacePointWitness"),):
        item=(","+json.dumps(fixture)).encode() if fixture else b""
        hooks=f'        package_report["{witness}"]=check_packed_{name}(stage,consumer)\n'.encode()
        if fixture:hooks+=f'        package_report["{witness}"]["types"]=packed_types["{fixture}"]\n'.encode()
        marker=("def check_packed_"+name+"(").encode();need(inverse.count(hooks)==inverse.count(marker)==1 and (not item or inverse.count(item)==1),"exact one owner consumer tuple/function/hooks "+name)
        first=inverse.index(marker);match=re.search(rb"(?m)^def ",inverse[first+1:]);need(match is not None,"exact following function boundary");last=first+1+match.start()
        inverse=(inverse[:first]+inverse[last:]).replace(hooks,b"",1)
        if item:inverse=inverse.replace(item,b"",1)
    need(inverse==original,"exact literal inverse of ONLY one additive R86 owner function/hook and one TS fixture")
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
def current_emission(pins):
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
    raw=subprocess.check_output(["node","--input-type=module","-e",'import fs from "node:fs"; const m=new WebAssembly.Module(fs.readFileSync(process.argv[1])); console.log(JSON.stringify(WebAssembly.Module.exports(m)));',str(path)],cwd=ROOT)
    exp=json.loads(raw);pub=sorted([[x["name"],x["kind"]] for x in exp if x["name"].startswith("triaengine_")])
    expected=p["rawExports"][stem];added=expected["added"];old=[x for x in pub if x not in added]
    want=[["triaengine_geometry_closest_surface_point","function"]]
    need(added==want and all(pub.count(x)==1 for x in added) and (len(old),H(C(old)))==(expected["oldCount"],expected["oldSha256"]) and (len(pub),H(C(pub)))==(expected["newCount"],expected["newSha256"]),"only exact additive raw exports "+stem)
    d=(WASM/(stem+".d.ts")).read_bytes()
    new_decls=[b"  geometry_closest_surface_point(id: number, point: Float32Array, max_distance: number, max_triangles: number, matrix: Float32Array): Float64Array;"]
    previous=[b"  pick_draw_surface_hits(origin: Float32Array, direction: Float32Array, max_draws: number): Float64Array;",b"  pick_draw_hits(origin: Float32Array, direction: Float32Array, max_draws: number): Float64Array;",b"  camera_view_matrices(region: Uint32Array): Float32Array;",b"  export_geometry_obj(id: number, max_bytes: number): Uint8Array;",b"  set_node_draw_layer_mask_at(id: number, part_index: number, mask: number): void;",b"  set_node_draw_layer_mask(id: number, mask: number): void;",b"  node_draw_layer_masks(id: number): Uint32Array;",b"  import_pcd(bytes: Uint8Array): number;",b"  node_local_normal_to_world(id: number, normal: Float32Array): Float32Array;",b"  node_world_normal_to_local(id: number, normal: Float32Array): Float32Array;",b"  unproject_point(x: number, y: number, depth: number): Float32Array;"]
    if stem.endswith("_gpu"):previous.append(b"  model_authored_camera_snapshot(id: number, max_bytes: number): Uint8Array;")
    else:need(b"model_authored_camera_snapshot" not in d,"authored-camera model API remains absent CPU-only")
    need(all(d.count(x)==1 for x in (*new_decls,*previous)),"exact additive and prior raw public declarations "+stem)
    new_names=[n.removeprefix("triaengine_").encode() for n,_ in added]
    for suffix in (".js",".d.ts","_bg.wasm.d.ts"):
        b=(WASM/(stem+suffix)).read_bytes();oldb=direct(BASE,"packages/tria-web/wasm/"+stem+suffix)
        need(all(n in b and n not in oldb for n in new_names) and all(n in b and n in oldb for n in (b"pick_draw_surface_hits",b"pick_draw_hits",b"camera_view_matrices",b"export_geometry_obj",b"set_node_draw_layer_mask_at",b"unproject_point",b"node_draw_layer_masks",b"import_pcd",b"node_local_normal_to_world",b"node_world_normal_to_local")),"exact additive raw binding "+stem+suffix)
        if not stem.endswith("_gpu"):need(b"model_authored_camera_snapshot" not in b and b"model_authored_camera_snapshot" not in oldb,"camera metadata remains asset-only "+stem+suffix)
    return dict(count=len(pub),sha256=H(C(pub)),added=added)
def post():
    prior_doc,old,pins,snap=source();p=prior_doc
    binding=rd(WASM/"BUILD_BINDING.json");need(binding["mode"]=="fresh_build" and binding["kind"]=="web" and binding["inputs"]==snap and len(binding["outputs"])==11 and H(C(sorted(binding["outputs"])))==p["priorOutputNamesSha256"],"actual exact fresh bound input/output")
    need(binding["tools"]["rustc"].splitlines()[0].startswith("rustc 1.101.0 ") and binding["tools"]["cargo"].startswith("cargo 1.101.0 ") and binding["tools"]["wasm-bindgen"]=="wasm-bindgen 0.2.105" and binding["options"]["contract"]==old["options"]["contract"],"actual pinned build recipe/tools")
    need(all(sha_file(ROOT/n)==h for n,h in binding["outputs"].items()),"all actual bound generated/license bytes")
    need((WASM/"SOURCES.sha256").read_bytes()=="".join(f"{h}  {n}\n" for n,h in sorted({**snap["files"],**binding["outputs"]}.items())).encode(),"exact complete current stamp")
    gen={x.relative_to(ROOT).as_posix():M(x.read_bytes()) for x in WASM.iterdir()};need(len(gen)==10 and set(gen)==set(p["priorGenerated"]),"exact generated module inventory")
    changed=sorted(n for n in gen if gen[n]!=p["priorGenerated"][n]);need(set(changed)==set((OUT/"changed.txt").read_text().splitlines()) and {"packages/tria-web/wasm/BUILD_BINDING.json","packages/tria-web/wasm/SOURCES.sha256"}<=set(changed),"actual generated delta exact")
    need({n:h for h,n in (x.split("  ",1) for x in (OUT/"wasm.sha256").read_text().splitlines())}=={Path(n).name:v["sha256"] for n,v in gen.items()},"actual generated digest file exact")
    for n in ("build","verify","tsc","sdk","npm-consumer","dependency-fetch","dependency-cpu-tree","dependency-gpu-tree","notices","standalone-fmt","standalone-clippy"):
        need((OUT/(n+".exit")).read_bytes()==(OUT/(n+"-tee.exit")).read_bytes()==b"0\n" and (OUT/(n+".log")).is_file(),"actual producer/canonical/locked dependency gate exit "+n)
    for n in ("build","verify"):
        lines=(OUT/(n+".log")).read_text().splitlines();need(lines.count("Fresh Web binding matches current sources and both module output inventories.")==1 and lines.count(f"Bound {len(snap['files'])} source files and 11 generated files")==1,"actual fresh build and independent verify "+n)
    need((OUT/"dependency-commands.txt").read_text().splitlines()==[
        "cargo fetch --locked --manifest-path crates/tria-wasm/Cargo.toml",
        "cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p}",
        "cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p} --features gpu,assets"],"exact locked online dependency hydration")
    need((OUT/"studio-prior-strict/studio-check-commands.txt").read_text().splitlines()==[
        "cargo fmt --manifest-path apps/studio/Cargo.toml --all -- --check",
        "cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --all-targets -- -D warnings",
        "cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --lib --target wasm32-unknown-unknown -- -D warnings"],"exact ordinary isolated Studio strict format/native+wasm Clippy commands")
    v1raw=(HERE/"prior-web-v1-partial.json").read_bytes();v1=load(v1raw)
    need(M(v1raw)==dict(bytes=10572,sha256="a54d658c36bf7b9727805823a712e1a990582b6fcee4fa072c62e038c267ed82") and v1["historicalIndependentReceipt"]==dict(bytes=13361,sha256="293921c8a1041a075cb781a2b4b6fe81e22c7bb61201090ed31e63b60a47c006") and v1["reconstructedFromExactOriginalNotClaimingHistoricalReceiptByteIdentity"],"exact failed V1 reconstructed raw proof with historical independent pin retained")
    reused=rd(OUT/"web-v1-partial-reused.json")
    need(reused["schema"]=="tria-r86-web-v1-partial-reused-v1" and reused["allExact"] and reused["prior"]==v1["origin"] and reused["priorOriginal"]==v1["original"] and reused["priorIndependentReceipt"]==M(v1raw) and reused["priorHistoricalIndependentReceipt"]==v1["historicalIndependentReceipt"] and reused["priorAllRawMembers"]==43 and reused["priorJobFailureRetained"] and reused["priorStandaloneClippyExit"]==101 and reused["priorWebGeneratedOnlyR85Exact"] and not reused["priorNewWebCompile"] and not reused["priorNewSdkOrPack"] and reused["sourceAliasOnlyExact"] and reused["priorStudioStrictActualSuccess"] and not reused["newStudioStrictExecuted"] and reused["priorStudioStrictMembers"]==v1["studioStrictOriginalMembers"],"exact original R86 V1 failure and separately successful strict Studio raw reuse")
    need({f.name:M(f.read_bytes()) for f in (OUT/"studio-prior-strict").iterdir()}==v1["studioStrictOriginalMembers"],"all10 exact prior Studio strict raw; no new runtime claim")
    for n in ("studio-fmt","studio-clippy","studio-wasm-clippy"):
        need((OUT/"studio-prior-strict"/(n+".exit")).read_bytes()==(OUT/"studio-prior-strict"/(n+"-tee.exit")).read_bytes()==b"0\n","exact prior Studio strict actual exit")
    studio=rd(OUT/"studio-reused-v1.json")
    need(studio["schema"]=="tria-r86-studio-v1-reuse-v1" and studio["allExact"] and studio["sourceUnchanged"] and studio["studioInputs"]==269 and studio["studioInputSha256"]==pins["studio"]["sha256"] and studio["members"]==191 and studio["manifestRows"]==190 and studio["rawFiles"]==162 and studio["nativeRaw"]==60 and studio["browserRaw"]==102 and studio["priorStudioHardJoinSuccess"] and not studio["priorSharedJobSuccess"] and all(studio[k] is False for k in ("newStudioBuild","newStudioObservation","newNativeExecution","newBrowserExecution")) and (studio["priorRun"],studio["priorJob"],studio["priorArtifact"])==(52303935266,161757419808,18052648946) and studio["priorIndependentActualReceipt"]==dict(bytes=64212,sha256="1ebb640df77ca99a14fdca7cb2e858cc5cd805999fd5b7f647a453770f577826"),"exact separate prior Studio actual + unchanged269 source; no repeat build/observation")
    alias=rd(OUT/"native-alias/native-alias-join.json");aout=OUT/"native-alias"
    need(alias["allExact"] and alias["sourceAliasOnlyExact"] and alias["priorNativeAll33Exact"] and alias["priorNativeScopeSuccess"] and alias["priorWholeFailureRetained"] and alias["priorNativeTotalPassed"]==12 and alias["currentFourFocusedTestsPassed"]==4 and alias["currentNormalized"]==pins["chain"][0][0] and (alias["priorOrigin"]["run"],alias["priorOrigin"]["job"],alias["priorOrigin"]["artifact"])==(52303935266,161757419120,18053751679) and alias["priorIndependentReceipt"]==dict(bytes=11513,sha256="555ed0ea59d1c9b59e73fa5f5dc538e192d0c60cbafb04b12744202d3f5c0ed4") and alias["priorHistoricalIndependentReceipt"]==dict(bytes=21024,sha256="c237945e21011ab3281e39fa472d2bdf1071a1c75f830c34c0295c0680fc5fe4"),"actual focused alias-denials native four profiles and complete prior native reuse")
    need(rd(aout/"summary.json")==dict(classification="no_gap_observed",lane="native-alias") and rd(aout/"manifest.json")["files"]=={f.relative_to(aout).as_posix():M(f.read_bytes()) for f in aout.rglob("*") if f.is_file() and f.name!="manifest.json"},"complete focused actual native manifest")
    need((OUT/"notices.log").read_text().splitlines()==["packages/tria-web/THIRD_PARTY.txt matches 78 crates"],"unchanged exact 78-crate notices actual check")
    abi={n:raw_exports(p,n) for n in ("tria_wasm","tria_wasm_gpu")}
    src=(OUT/"sdk.log").read_text();npm=(OUT/"npm-consumer.log").read_text();source_lines=parse_sdk(src,797)
    taps=p["priorTapCounts"]+[8];need(len(taps)==57 and sum(taps)==429,"exact installed totals")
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
    emission=rd(OUT/"sdk-emission.json");need(emission==current_emission(pins) and all(packed[n]==h for n,h in {**emission["sourceHashes"],**emission["outputHashes"]}.items()),"exact actual source/packed emission")
    expected_changed=set(pins["sdkPackage"])|{"dist/engine.d.ts","dist/engine.js","dist/engine.js.map","dist/types.d.ts"}|{n.removeprefix("packages/tria-web/") for n in changed}
    actual_changed={n for n,h in packed.items() if h!=prev[n][1]};need(actual_changed==expected_changed,"exact package delta and retention "+str(sorted(actual_changed^expected_changed)))
    witnesses={k:v for k,v in report.items() if k.endswith("Witness")};need(len(witnesses)==59,"exact current59 witnesses")
    new={k:witnesses.pop(k) for k in ("closestSurfacePointWitness",)};need(len(witnesses)==58 and {k:H(C(v)) for k,v in witnesses.items()}==p["priorWitnesses"] and H(C(witnesses))==p["allPriorWitnessesSha256"],"all58 exact prior canonical witnesses")
    allw={**witnesses,**new};types={k:v["types"] for k,v in allw.items() if "types" in v};tf=p["priorTypes"]+["r86-closest-surface.types.ts"]
    need(len(types)==len(tf)==49 and {v["fixtureSha256"] for v in types.values()}=={sha_file(ROOT/"packages/tria-web/test"/n) for n in tf} and all(v["resolutions"]==["Bundler","NodeNext"] for v in types.values()),"all49 actual strict installed fixtures both modes")
    for name,pin in p["retainedRawMarkers"].items():
        a=[x[len(name)+1:] for x in source_lines if x.startswith(name+" ")];b=[x[len(name)+3:] for x in installed if x.startswith("# "+name+" ")]
        need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==pin,"exact44 prior source/installed marker groups "+name)
    rawrows={}
    for mark,k,count in (("R86_CLOSEST_SURFACE","closestSurfacePointWitness",8),):
        current_rows=[load(x.removeprefix(mark+" ")) for x in source_lines if x.startswith(mark+" ")]
        packed_rows=[load(x.removeprefix("# "+mark+" ")) for x in installed if x.startswith("# "+mark+" ")]
        need(len(current_rows)==count and current_rows==packed_rows==new[k]["cases"],"exact complete actual source/installed rows "+mark);rawrows[k]=current_rows
    surface=rd(OUT/"closest-surface/closest-surface-join.json")
    need(surface["allExact"] and surface["allEightCases"] and surface["priorExactControls"] and surface["oldOfficialReferenceRetained"] and surface["originalV1WholeFailureRetained"] and surface["oldScopedNodeSuccess"] and surface["rawPacketWords"]==11 and surface["noPhysicsFallbackDependency"] and surface["currentCanonicalWitness"]==new["closestSurfacePointWitness"] and surface["source"]["witnesses"]==surface["installed"]["witnesses"]==rawrows["closestSurfacePointWitness"] and surface["strictModes"]==["Bundler","NodeNext"] and set(surface["strictSource"])=={"Bundler","NodeNext"},"exact focused actual bounded closest-surface SDK owner")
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
    receipt=dict(scope="R86 actual single fresh CPU/GPU Web build, actual source/installed SDK and exact prior retained package/witness/lesson controls",checkout=git("rev-parse","HEAD").decode().strip(),inputCount=len(snap["files"]),outputCount=11,bindingSha256=sha_file(WASM/"BUILD_BINDING.json"),inputSha256=snap["sha256"],inputNamesSha256=H(C(sorted(snap["files"]))),inputDelta=pins["web"]["delta"],generatedMembers=10,changedGenerated=changed,sdkTests=797,installedTests=429,installedTapBlocks=57,installedTypeFixtures=49,resolutions=["Bundler","NodeNext"],retainedWitnesses=58,retainedRawMarkerGroups=44,all59Witnesses=True,rawPublicExports=abi,emittedMembers=30,emissionSha256=sha_file(OUT/"sdk-emission.json"),changedPackageMembers=sorted(actual_changed),archiveSha256=sha_file(ar),archiveBytes=ar.stat().st_size,reportSha256=sha_file(OUT/"npm/web-package-report.json"),packageMembers=70,installedInventorySha256=inv,lessons=[dict(scope=x["scope"],canonicalSha256=H(C(x))) for x in lessons],allNinePriorLessonSemanticsExact=True,priorActualStrictReceipt=p["priorActualStrict"],priorWholeProviderConclusion="failure",priorScopedProducerConclusion="success",priorR85ScopedFreshCompile=True,priorR85OriginalSharedFailureRetained=True,priorR85SeparateStudioRecoverySuccess=True,priorR85AcceptedMainIndependentReceipt=p["priorIndependentMainReceipt"],priorR83V1FailedRetained=True,priorR83V1Origin=dict(run=52176388837,job=161343301691,artifact=18002263496,conclusion="failure"),priorHistoricalWholeProviderFailureRetained=True,originalR85V1NativeFailureRetained=True,originalR86V1WholeFailureRetained=True,newFreshWebCompile=True,newStudioCompileExecuted=False,newStudioObservationExecuted=False,priorR86FreshWebV1FailureRetained=True,priorR86FreshWebV1Original=v1["original"],priorR86FreshWebV1Reuse=M((OUT/"web-v1-partial-reused.json").read_bytes()),priorStudioStrictReused=True,priorStudioActualReused=M((OUT/"studio-reused-v1.json").read_bytes()),nativeAliasCurrentFourPass=True,nativeAliasReceipt=M((OUT/"native-alias/native-alias-join.json").read_bytes()),newOwnerReceipts={"closestSurfacePoint":M((OUT/"closest-surface/closest-surface-join.json").read_bytes())},allExact=True)
    path=OUT/"strict-receipt.json";need(not path.exists(),"never replace actual receipt");path.write_text(json.dumps(receipt,indent=2)+"\n");print(path.read_text(),end="")
def main():
    mode=sys.argv[1] if len(sys.argv)==2 else ""
    if mode=="pre":
        _,_,_,snap=source(True);print(json.dumps(dict(inputCount=len(snap["files"]),inputSha256=snap["sha256"],allExact=True)))
    elif mode=="emission":
        pins=rd(HERE/"source-pins.json");p=OUT/"sdk-emission.json";need(not p.exists(),"never replace actual emission");p.write_text(json.dumps(current_emission(pins),indent=2)+"\n")
    elif mode=="post":post()
    else:raise ValueError("expected pre / emission / post")
if __name__=="__main__":main()
