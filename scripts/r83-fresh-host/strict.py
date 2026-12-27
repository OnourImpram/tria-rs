#!/usr/bin/env python3
"""Exact R83 fresh Web build and canonical npm/SDK evidence join; not a producer."""
import base64,hashlib,json,os,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
ROOT=Path.cwd().resolve()
OUT=ROOT/"dist/r83-combined-fresh-web"
WASM=ROOT/"packages/tria-web/wasm"
HERE=ROOT/"scripts/r83-fresh-host"
BASE="db331d60c9483d7e58698197f5a393886e9b0063"
BT="29486d0027e82ad7bc3ec615d67f7d008941165d"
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
    need(M(raw)==o["successfulScopedStrictReceipt"]==dict(bytes=6243,sha256="a68eb5b08ad54f88e9349891b51577e90f17ad569b4e01edabd24346271f020e") and s["allExact"] and s["checkout"]=="f6778dce6a4d25df8c2e97c5cf4af5181e184fbe" and o["actualFreshCompile"] is True and s["all52Witnesses"] and s["allNinePriorLessonSemanticsExact"] and s["priorHistoricalWholeProviderFailureRetained"] is True,"exact admitted prior R82 actual successful full fresh strict receipt")
    need(o["original"]==dict(bytes=6136892,sha256="d055672abefbbaa5498734d47ad2c5ed648e956849c7a9e2f22e3f63356600d6") and (o["run"],o["job"],o["artifact"],o["acceptedMainQuality"])==(52156228436,161278459471,17995276637,52165849767) and o["acceptedMainSource"]==BASE and o["acceptedMainTree"]==BT and o["wholeProviderConclusion"]=="failure" and o["scopedProducerConclusion"]=="success" and o["separateGpuDiagnosticRecovery"]==dict(run=52157747514,conclusion="success") and o["historicalR80FailureRetained"] is True and o["independentScopedProducerReceipt"]==dict(bytes=104532,sha256="744284ad511ccedc8d245fad89028a3921b8def14642fc53415926a990b21a47") and o["acceptedMainIndependentReceipt"]==dict(bytes=22331,sha256="2df7ed37e21315134cc6f80a000f65cab18846b1b2434e6449c5ccde536288ae") and len(p["priorWitnesses"])==52 and len(p["retainedRawMarkers"])==37 and len(p["lessons"])==9,"exact prior scoped successful Web producer in failed overall R82 run with separate GPU diagnostic recovery; independently admitted ordinary main and historical R80 failure retained")
    need(s["archiveSha256"]==p["archive"]["sha256"] and s["reportSha256"]==p["report"]["sha256"] and s["emissionSha256"]==p["emission"]["sha256"] and s["installedInventorySha256"]==p["inventorySha256"] and s["sdkTests"]==745 and s["installedTests"]==377 and s["installedTapBlocks"]==50 and s["installedTypeFixtures"]==43 and s["packageMembers"]==70,"prior actual package identity and counts")
    b=direct(BASE,"packages/tria-web/wasm/BUILD_BINDING.json");need(M(b)==p["priorBinding"] and git("rev-parse",BASE+"^{tree}").decode().strip()==BT,"direct accepted base and prior fresh binding")
    old=load(b);ins=old["inputs"]["files"];outs=old["outputs"]
    need(old["mode"]=="fresh_build" and len(ins)==p["priorWebInputCount"]==323 and H(C(sorted(ins)))==p["priorWebInputNamesSha256"] and H(C(ins))==p["priorWebInputSha256"] and len(outs)==11 and H(C(sorted(outs)))==p["priorOutputNamesSha256"],"prior complete bound input/output inventory")
    need(all(H(direct(BASE,n))==h for n,h in {**ins,**outs}.items()),"all323+11 prior direct Git")
    need(direct(BASE,"packages/tria-web/wasm/SOURCES.sha256")=="".join(f"{h}  {n}\n" for n,h in sorted({**ins,**outs}.items())).encode(),"prior stamp334")
    oldfiles={x["path"]:(x["bytes"],x["sha256"]) for x in p["packageFiles"]}
    need(len(oldfiles)==70 and H(C([[n,h] for n,(_,h) in sorted(oldfiles.items())]))==p["inventorySha256"],"complete prior70 inventoried")
    need(len([n for n in oldfiles if not n.startswith("dist/")])==40 and all(M(direct(BASE,"packages/tria-web/"+n))==dict(bytes=z,sha256=h) for n,(z,h) in oldfiles.items() if not n.startswith("dist/")),"all40 accepted tracked package bytes")
    return p,old,oldfiles
def source(pre=False):
    p,old,_=prior();pins=rd(HERE/"source-pins.json");chain=pins["chain"]
    need(len(chain)==5 and chain[0]==["6df8dc0a5f2034927d093dcd409af57e624dccc9","6cbb6e17140a090452fe7bf77ba5cd6a05c6deff"] and chain[1]==["624705c0e96131b8117d25a51feb50e0daea99e0","b26290c5dead8919cee55ffe2a260fe6dbe3e156"] and chain[-2]==["058af78723d7b598d5ed876f7de982ce379d6c7d","564061d55ce91c1477032f71eb716df5b9a01478"] and chain[-1]==[BASE,BT],"bound current source exact chain; exact canonical sole accepted base")
    normalized,tree=chain[0]
    need(git("diff","--name-only",chain[1][0],normalized).decode().splitlines()==["packages/tria-web/README.md"],"only exact README documentation recovery child")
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
    oldpins=rd(HERE/"prior-source-pins.json");need(len(oldpins)==320 and all(M(direct(BASE,n))==v for n,v in oldpins.items()),"all320 historical direct prior source pins")
    need(pins["retainedSourcePins"]=={n:v for n,v in oldpins.items() if n not in pins["sourcePins"]},"every prior unchanged path retained, all changed prior paths in exact source delta")
    for n,v in pins["retainedSourcePins"].items():
        b=(ROOT/n).read_bytes();need(M(b)==v and b==direct(BASE,n)==direct(normalized,n)==direct("HEAD",n),"exact retained prior fixture/control "+n)
    # Only the two additive new canonical consumer types, functions and report hooks.
    original=direct(BASE,"scripts/npm_consumer.py");now=(ROOT/"scripts/npm_consumer.py").read_bytes()
    need(M(original)==p["oldConsumer"] and M(now)==pins["sourcePins"]["scripts/npm_consumer.py"],"current/prior exact npm source pins")
    inverse=now
    for name,fixture,witness in (("part_layer_mask","r83-part-layer-mask.types.ts","partLayerMaskWitness"),("authored_cameras","r83-authored-cameras.types.ts","authoredCamerasWitness")):
        item=(","+json.dumps(fixture)).encode();hooks=(f'        package_report["{witness}"]=check_packed_{name}(stage,consumer)\n' f'        package_report["{witness}"]["types"]=packed_types["{fixture}"]\n').encode()
        marker=("def check_packed_"+name+"(").encode();need(inverse.count(item)==inverse.count(hooks)==inverse.count(marker)==1,"exact one owner consumer tuple/function/hooks "+name)
        first=inverse.index(marker);match=re.search(rb"(?m)^def ",inverse[first+1:]);need(match is not None,"exact following function boundary");last=first+1+match.start();inverse=(inverse[:first]+inverse[last:]).replace(item,b"",1).replace(hooks,b"",1)
    need(inverse==original,"exact literal inverse of ONLY two additive R83 consumer changes")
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
    want=[["triaengine_set_node_draw_layer_mask_at","function"]]+([["triaengine_model_authored_camera_snapshot","function"]] if stem.endswith("_gpu") else [])
    need(added==want and all(pub.count(x)==1 for x in added) and (len(old),H(C(old)))==(expected["oldCount"],expected["oldSha256"]) and (len(pub),H(C(pub)))==(expected["newCount"],expected["newSha256"]),"only exact additive raw exports "+stem)
    d=(WASM/(stem+".d.ts")).read_bytes()
    new_decls=[b"  set_node_draw_layer_mask_at(id: number, part_index: number, mask: number): void;"]
    if stem.endswith("_gpu"):new_decls.append(b"  model_authored_camera_snapshot(id: number, max_bytes: number): Uint8Array;")
    else:need(b"model_authored_camera_snapshot" not in d,"authored-camera model API absent CPU-only")
    previous=(b"  set_node_draw_layer_mask(id: number, mask: number): void;",b"  node_draw_layer_masks(id: number): Uint32Array;",b"  import_pcd(bytes: Uint8Array): number;",b"  node_local_normal_to_world(id: number, normal: Float32Array): Float32Array;",b"  node_world_normal_to_local(id: number, normal: Float32Array): Float32Array;")
    need(all(d.count(x)==1 for x in (*new_decls,*previous)),"exact additive and prior raw public declarations "+stem)
    new_names=[n.removeprefix("triaengine_").encode() for n,_ in added]
    for suffix in (".js",".d.ts","_bg.wasm.d.ts"):
        b=(WASM/(stem+suffix)).read_bytes();oldb=direct(BASE,"packages/tria-web/wasm/"+stem+suffix)
        need(all(n in b and n not in oldb for n in new_names) and all(n in b and n in oldb for n in (b"set_node_draw_layer_mask",b"node_draw_layer_masks",b"import_pcd",b"node_local_normal_to_world",b"node_world_normal_to_local")),"exact additive raw binding "+stem+suffix)
        if not stem.endswith("_gpu"):need(b"model_authored_camera_snapshot" not in b and b"model_authored_camera_snapshot" not in oldb,"camera metadata asset-only "+stem+suffix)
    return dict(count=len(pub),sha256=H(C(pub)),added=added)
def reuse_evidence():
    p1=rd(HERE/"prior-v1-fresh.json");v1=Path(os.environ["R83_V1_ACTUAL_DIR"]).resolve()
    need(v1.is_dir() and not v1.is_relative_to(ROOT),"exact external failed V1 evidence directory")
    actual={}
    for f in sorted(v1.rglob("*")):
        need(not f.is_symlink(),"unsafe prior actual member")
        if f.is_file():actual[f.relative_to(v1).as_posix()]=M(f.read_bytes())
    need(actual==p1["all78Members"] and len(actual)==78,"complete exact original failed V1 actual raw member map")
    z=v1/"dist/r83-combined-fresh-web";reused=rd(OUT/"wasm-reused-v1.json")
    need(reused["allExact"] is True and reused["newWasmCompile"] is False and reused["priorV1JobFailed"] is True and reused["priorV1SdkFailed"] is True and reused["priorV1StrictNotRun"] is True and reused["priorV1FocusedOwnersNotRun"] is True and reused["priorMemberCount"]==78 and reused["priorMemberMapSha256"]==H(C(actual)) and reused["origin"]==p1["origin"] and reused["priorArchive"]==p1["actualArchive"] and reused["priorIndependentReceipt"]==p1["independentPartialReceipt"] and reused["source"]==p1["currentDocSource"] and reused["tree"]==p1["currentDocTree"] and reused["originalCompiledSource"]==p1["source"] and reused["originalCompiledTree"]==p1["sourceTree"] and reused["allCompilerClosuresIdentical"]==p1["closures"] and reused["actualGenerated"]==p1["actualWasmGenerated"],"honest actual source-identical V1 reuse; no new WASM compile")
    need(reused["helper"]==git("rev-parse","HEAD").decode().strip() and reused["helperTree"]==git("rev-parse","HEAD^{tree}").decode().strip() and all(M((ROOT/n).read_bytes())=={k:m[k] for k in ("bytes","sha256")} and (ROOT/n).read_bytes()==(v1/n).read_bytes() for n,m in p1["actualWasmGenerated"].items()),"exact current adopted all ten V1 producer outputs")
    need((z/"sdk.exit").read_bytes()==b"1\n" and (z/"sdk-tee.exit").read_bytes()==b"0\n" and not (z/"strict-receipt.json").exists(),"prior actual failed SDK outcome and no strict post")
    for n in ("build","verify","tsc","npm-consumer","dependency-fetch","dependency-cpu-tree","dependency-gpu-tree","notices","standalone-fmt","standalone-clippy","studio-fmt","studio-clippy","studio-wasm-clippy"):
        need((z/(n+".exit")).read_bytes()==(z/(n+"-tee.exit")).read_bytes()==b"0\n" and (z/(n+".log")).is_file(),"literal prior V1 actual successful gate "+n)
    studio=rd(OUT/"studio-reused-v1.json")
    need(studio["allExact"] is True and studio["allStudioInputBytesIdentical256"] is True and studio["exactAllOriginalMembers392"] is True and studio["newStudioCompile"] is False and studio["newBrowserOrNativeObservation"] is False and studio["priorStudioHardJoinSuccess"] is True and studio["priorSharedJobConclusion"]=="failure" and studio["oldRaw135Exact"] is True and studio["rawFiles"]==363 and studio["typedDenials58"]==58,"exact current source-identical genuine prior Studio reuse, no new observation")
    need(studio["current"]["commit"]==reused["helper"] and studio["current"]["tree"]==reused["helperTree"] and studio["current"]["job"]=="fresh-web" and studio["producer"]["commit"]==p1["helper"] and studio["producer"]["tree"]==p1["helperTree"] and studio["producer"]["runId"]==52176388837 and studio["producer"]["jobId"]==161343301691 and studio["producer"]["artifact"]==18001699709,"exact Studio current role and independent prior producer")
    return p1,z,reused,studio

def post():
    prior_doc,old,pins,snap=source();p=prior_doc
    p1,old_v1,reused,studio=reuse_evidence()
    binding=rd(WASM/"BUILD_BINDING.json");need(binding["mode"]=="fresh_build" and binding["kind"]=="web" and binding["inputs"]==snap and len(binding["outputs"])==11 and H(C(sorted(binding["outputs"])))==p["priorOutputNamesSha256"],"actual exact fresh bound input/output")
    need(binding["tools"]["rustc"].splitlines()[0].startswith("rustc 1.101.0 ") and binding["tools"]["cargo"].startswith("cargo 1.101.0 ") and binding["tools"]["wasm-bindgen"]=="wasm-bindgen 0.2.105" and binding["options"]["contract"]==old["options"]["contract"],"actual pinned build recipe/tools")
    need(all(sha_file(ROOT/n)==h for n,h in binding["outputs"].items()),"all actual bound generated/license bytes")
    need((WASM/"SOURCES.sha256").read_bytes()=="".join(f"{h}  {n}\n" for n,h in sorted({**snap["files"],**binding["outputs"]}.items())).encode(),"exact complete current stamp")
    gen={x.relative_to(ROOT).as_posix():M(x.read_bytes()) for x in WASM.iterdir()};need(len(gen)==10 and set(gen)==set(p["priorGenerated"]),"exact generated module inventory")
    changed=sorted(n for n in gen if gen[n]!=p["priorGenerated"][n]);need(set(changed)==set((OUT/"changed.txt").read_text().splitlines()) and {"packages/tria-web/wasm/BUILD_BINDING.json","packages/tria-web/wasm/SOURCES.sha256"}<=set(changed),"actual generated delta exact")
    need({n:h for h,n in (x.split("  ",1) for x in (OUT/"wasm.sha256").read_text().splitlines())}=={Path(n).name:v["sha256"] for n,v in gen.items()},"actual generated digest file exact")
    for n in ("adopt","verify","tsc","sdk","npm-consumer","dependency-fetch","dependency-cpu-tree","dependency-gpu-tree","notices"):
        need((OUT/(n+".exit")).read_bytes()==(OUT/(n+"-tee.exit")).read_bytes()==b"0\n" and (OUT/(n+".log")).is_file(),"actual producer/canonical/locked dependency gate exit "+n)
    for folder,n in ((old_v1,"build"),(old_v1,"verify"),(OUT,"verify")):
        lines=(folder/(n+".log")).read_text().splitlines();need(lines.count("Fresh Web binding matches current sources and both module output inventories.")==1 and lines.count(f"Bound {len(snap['files'])} source files and 11 generated files")==1,"actual prior build/verify and current independent verify "+n)
    need((OUT/"dependency-commands.txt").read_text().splitlines()==[
        "cargo fetch --locked --manifest-path crates/tria-wasm/Cargo.toml",
        "cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p}",
        "cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p} --features gpu,assets"],"exact locked online dependency hydration")
    need((old_v1/"studio-check-commands.txt").read_text().splitlines()==[
        "cargo fmt --manifest-path apps/studio/Cargo.toml --all -- --check",
        "cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --all-targets -- -D warnings",
        "cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --lib --target wasm32-unknown-unknown -- -D warnings"],"exact retained prior actual ordinary isolated Studio strict format/native+wasm Clippy commands")
    need((OUT/"notices.log").read_text().splitlines()==["packages/tria-web/THIRD_PARTY.txt matches 78 crates"],"unchanged exact 78-crate notices actual check")
    abi={n:raw_exports(p,n) for n in ("tria_wasm","tria_wasm_gpu")}
    src=(OUT/"sdk.log").read_text();npm=(OUT/"npm-consumer.log").read_text();source_lines=parse_sdk(src,761)
    taps=p["priorTapCounts"]+[8,8];need(len(taps)==52 and sum(taps)==393,"exact installed totals")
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
    expected_changed=set(pins["sdkPackage"])|{"dist/engine.d.ts","dist/engine.js","dist/engine.js.map","dist/models.d.ts","dist/models.js","dist/models.js.map","dist/types.d.ts"}|{n.removeprefix("packages/tria-web/") for n in changed}
    actual_changed={n for n,h in packed.items() if h!=prev[n][1]};need(actual_changed==expected_changed,"exact package delta and retention "+str(sorted(actual_changed^expected_changed)))
    v1pkg=p1["canonicalPackageMembers"];need(set(v1pkg)==set(packed) and {n for n,h in packed.items() if h!=v1pkg[n]["sha256"]}=={"README.md"},"current actual all70 package bytes differ from exact failed V1 partial package only corrected README")
    need(v1pkg["README.md"]==p1["oldReadme"] and dict(bytes=rows["README.md"][0],sha256=rows["README.md"][1])==p1["newReadme"] and M((OUT/"sdk-emission.json").read_bytes())==p1["emission"],"exact old/new README package and current identical TypeScript emission")
    v1report=rd(old_v1/"npm/web-package-report.json")
    need({k:v for k,v in report.items() if k.endswith("Witness")}=={k:v for k,v in v1report.items() if k.endswith("Witness")},"all54 actual current canonical witnesses literal V1 despite doc package identity change")
    witnesses={k:v for k,v in report.items() if k.endswith("Witness")};need(len(witnesses)==54,"exact current54 witnesses")
    new={k:witnesses.pop(k) for k in ("partLayerMaskWitness","authoredCamerasWitness")};need(len(witnesses)==52 and {k:H(C(v)) for k,v in witnesses.items()}==p["priorWitnesses"] and H(C(witnesses))==p["allPriorWitnessesSha256"],"all52 exact prior canonical witnesses")
    allw={**witnesses,**new};types={k:v["types"] for k,v in allw.items() if "types" in v};tf=p["priorTypes"]+["r83-part-layer-mask.types.ts","r83-authored-cameras.types.ts"]
    need(len(types)==len(tf)==45 and {v["fixtureSha256"] for v in types.values()}=={sha_file(ROOT/"packages/tria-web/test"/n) for n in tf} and all(v["resolutions"]==["Bundler","NodeNext"] for v in types.values()),"all45 actual strict installed fixtures both modes")
    for name,pin in p["retainedRawMarkers"].items():
        a=[x[len(name)+1:] for x in source_lines if x.startswith(name+" ")];b=[x[len(name)+3:] for x in installed if x.startswith("# "+name+" ")]
        need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==pin,"exact37 prior source/installed marker groups "+name)
    rawrows={}
    for mark,k in (("R83_PART_LAYER","partLayerMaskWitness"),("R83_CAM_WEB","authoredCamerasWitness")):
        current_rows=[load(x.removeprefix(mark+" ")) for x in source_lines if x.startswith(mark+" ")]
        packed_rows=[load(x.removeprefix("# "+mark+" ")) for x in installed if x.startswith("# "+mark+" ")]
        need(len(current_rows)==8 and current_rows==packed_rows==new[k]["cases"],"exact all8 actual source/installed rows "+mark);rawrows[k]=current_rows
    tag="R83_CAM_WEB_PACKET"
    source_packet=[load(x.removeprefix(tag+" ")) for x in source_lines if x.startswith(tag+" ")]
    installed_packet=[load(x.removeprefix("# "+tag+" ")) for x in installed if x.startswith("# "+tag+" ")]
    need(len(source_packet)==len(installed_packet)==1 and source_packet==installed_packet==[new["authoredCamerasWitness"]["packet"]],"exact source/installed raw camera packet marker")
    layer=rd(OUT/"part-layer/part-layer-join.json");camera=rd(OUT/"authored-cameras/authored-cameras-join.json")
    need(layer["allExact"] and layer["allEightCases"] and layer["priorExactControls"] and layer["priorV1FailedRetained"] and layer["currentCanonicalWitness"]==new["partLayerMaskWitness"] and layer["source"]["witnesses"]==layer["installed"]["witnesses"]==rawrows["partLayerMaskWitness"] and layer["strictModes"]==["Bundler","NodeNext"] and set(layer["strictSource"])=={"Bundler","NodeNext"},"exact focused actual part-layer owner join")
    need(camera["allExact"] and camera["allEightCases"] and camera["priorExactControls"] and camera["priorV1FailureRetained"] is True and camera["priorFailedWebV1"]==M((OUT/"authored-cameras/prior-web-v1.json").read_bytes()) and camera["canonicalWitness"]==new["authoredCamerasWitness"] and camera["sourceMarkers"]==camera["installedMarkers"]==rawrows["authoredCamerasWitness"] and camera["sourcePacket"]==camera["installedPacket"]==source_packet[0] and camera["sourceStrictModes"]==camera["installedStrictModes"]==["Bundler","NodeNext"] and camera["sdkLog"]==M((OUT/"sdk.log").read_bytes()) and camera["consumerLog"]==M((OUT/"npm-consumer.log").read_bytes()) and camera["archive"]==M(ar.read_bytes()) and camera["report"]==M((OUT/"npm/web-package-report.json").read_bytes()) and camera["emission"]==M((OUT/"sdk-emission.json").read_bytes()),"exact actual authored camera owner join")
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
    receipt=dict(scope="R83 V2 reused exact actual V1 source-identical CPU/GPU WASM, current actual full source/installed SDK, both owner focused proofs and retained lessons",checkout=git("rev-parse","HEAD").decode().strip(),inputCount=len(snap["files"]),outputCount=11,bindingSha256=sha_file(WASM/"BUILD_BINDING.json"),inputSha256=snap["sha256"],inputNamesSha256=H(C(sorted(snap["files"]))),inputDelta=pins["web"]["delta"],generatedMembers=10,changedGenerated=changed,sdkTests=761,installedTests=393,installedTapBlocks=52,installedTypeFixtures=45,resolutions=["Bundler","NodeNext"],retainedWitnesses=52,retainedRawMarkerGroups=37,all54Witnesses=True,rawPublicExports=abi,emittedMembers=30,emissionSha256=sha_file(OUT/"sdk-emission.json"),changedPackageMembers=sorted(actual_changed),archiveSha256=sha_file(ar),archiveBytes=ar.stat().st_size,reportSha256=sha_file(OUT/"npm/web-package-report.json"),packageMembers=70,installedInventorySha256=inv,lessons=[dict(scope=x["scope"],canonicalSha256=H(C(x))) for x in lessons],allNinePriorLessonSemanticsExact=True,priorActualStrictReceipt=p["origin"]["successfulScopedStrictReceipt"],priorWholeProviderConclusion="failure",priorScopedProducerConclusion="success",priorSeparateGpuDiagnosticRecovery=p["origin"]["separateGpuDiagnosticRecovery"],priorHistoricalWholeProviderFailureRetained=True,newOwnerReceipts={"partLayerMask":M((OUT/"part-layer/part-layer-join.json").read_bytes()),"authoredCameras":M((OUT/"authored-cameras/authored-cameras-join.json").read_bytes())},newWasmCompile=False,priorR83V1Origin=p1["origin"],priorR83V1FailedRetained=True,priorR83V1StrictNotRun=True,priorR83V1OwnerFocusedNotRun=True,wasmReuseReceipt=M((OUT/"wasm-reused-v1.json").read_bytes()),studioReuseReceipt=M((OUT/"studio-reused-v1.json").read_bytes()),allCurrentPackageExceptReadmeExactV1=True,allExact=True)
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
