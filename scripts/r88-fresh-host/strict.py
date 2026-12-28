#!/usr/bin/env python3
"""Exact R88 fresh Web build and canonical npm/SDK evidence join; not a producer."""
import base64,hashlib,json,os,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
ROOT=Path.cwd().resolve()
OUT=ROOT/"dist/r88-combined-fresh-web"
WASM=ROOT/"packages/tria-web/wasm"
HERE=ROOT/"scripts/r88-fresh-host"
BASE="e5ab42d05b891e39f356ba754d6b190f7b034cad"
BT="692c4c20b5714f2a889e74ec76c55338cfce6603"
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
    scoped_raw=(HERE/"prior-r87-scoped-independent.json").read_bytes();main_raw=(HERE/"prior-r87-main-sdk-independent.json").read_bytes()
    need(M(scoped_raw)==p["priorIndependentScopedReceipt"]==dict(bytes=58712,sha256="352151768a0c6dcd00224ec575f96e552186045438506feb748f960f045c8d4a")and M(main_raw)==p["priorIndependentMainReceipt"]==dict(bytes=35109,sha256="fd1b493b61d2bebce569d12b7d41beea1e32dcc8a4e0a06f9bc9496a8b737326"),"exact prior admitted independent scoped and ordinary main actual receipts")
    fp=load(scoped_raw);m=load(main_raw)
    need(M(raw)==p["priorActualStrict"]==fp["strictReceipt"]==dict(bytes=8239,sha256="70f289cec28a3a0aacbd4cd7a02014d8c194e4dc6d36c130a200043bb6a985da") and s==fp["globalStrict"]and s["allExact"] and s["checkout"]=="53204902e19b5d76dd468755b97b64e15f656840"and s["all60Witnesses"]and s["allNinePriorLessonSemanticsExact"]and s["reusedPriorR87FreshWebV1"]and s["priorR87FreshWebV1FailureRetained"]and s["priorR87FreshWebV1ProducerScopeSuccess"]and s["newFocusedSourceStrictChecks"]==2 and all(not s[k]for k in ("newFreshWebCompile","newCanonicalPackExecuted","newSdkRuntimeExecuted","newStudioCompileExecuted","newStudioObservationExecuted","newNativeTestExecuted","newTypeScriptEmissionExecuted")),"truthful admitted R87 V2 actual reuse, two new noEmit only and failed V1 retained")
    need((o["originalBytes"],o["originalSha256"],o["run"],o["job"],o["artifact"])==(6370810,"fffa833fade0aa85f77adc486809b7a0c34762db57c22965331512ffa2898884",52340636450,161882776951,18069177142) and o["wholeProviderConclusion"]=="success"and o["scopedProducerConclusion"]=="success" and o["priorV1SharedFailure"]==dict(run=52336749458,job=161869410383,artifact=18069045238,conclusion="failure") and fp["providerConclusion"]=="success"and fp["priorV1Producer"]["providerConclusion"]=="failure"and fp["priorV1Producer"]["all61OriginalBytesExact"]and fp["priorV1Producer"]["allCurrentPriorActualTestsExact"]and fp["allExact"],"exact prior actual V2 and historical original failed V1 producer identity")
    need(o["acceptedMainQualityRun"]==52353874944 and o["acceptedMainSource"]==p["priorAcceptedMain"]==BASE and o["acceptedMainTree"]==p["priorAcceptedMainTree"]==BT and o["acceptedMainLinuxAttempt"]==1 and o["initialMacAttemptFailureRetained"] and m["source"]==BASE and m["tree"]==BT and m["run"]==52353874944 and m["actualFreshIndependentReceipt"]==M(scoped_raw) and m["originalR87V1SharedFailureRetained"]and m["originalR87OrdinaryV1PagesFailureRetained"]and m["pr55V2Comparison"]["distinctMainActual"]and m["allExact"],"exact distinct accepted R87 ordinary main and initial failed Mac attempt retained")
    need(len(p["priorWitnesses"])==60 and len(p["retainedRawMarkers"])==46 and len(p["lessons"])==9 and s["archiveSha256"]==p["archive"]["sha256"] and s["reportSha256"]==p["report"]["sha256"] and s["emissionSha256"]==p["emission"]["sha256"] and s["installedInventorySha256"]==p["inventorySha256"] and [s[k]for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","packageMembers")]==[805,437,58,50,70]and p["retainedRawMarkers"]==m["markerGroups"]and p["archive"]==fp["archive"]==m["canonicalArchive"]and p["report"]==fp["report"]==m["canonicalReport"]and p["emission"]==fp["emission"]==m["canonicalEmission"],"exact prior actual package counters/identity")
    b=direct(BASE,"packages/tria-web/wasm/BUILD_BINDING.json");need(M(b)==p["priorBinding"] and git("rev-parse",BASE+"^{tree}").decode().strip()==BT,"exact direct accepted main binding")
    old=load(b);ins=old["inputs"]["files"];outs=old["outputs"]
    need(old["mode"]=="fresh_build"and len(ins)==p["priorWebInputCount"]==353 and H(C(sorted(ins)))==p["priorWebInputNamesSha256"] and H(C(ins))==p["priorWebInputSha256"]and len(outs)==11 and H(C(sorted(outs)))==p["priorOutputNamesSha256"],"exact prior bound input/output inventory")
    need(all(H(direct(BASE,n))==h for n,h in {**ins,**outs}.items()),"all353+11 exact prior direct Git")
    need(direct(BASE,"packages/tria-web/wasm/SOURCES.sha256")=="".join(f"{h}  {n}\n"for n,h in sorted({**ins,**outs}.items())).encode(),"prior complete364 stamp")
    oldfiles={x["path"]:(x["bytes"],x["sha256"])for x in p["packageFiles"]}
    need(len(oldfiles)==70 and {n:dict(bytes=z,sha256=h)for n,(z,h)in oldfiles.items()}==fp["packageMemberMap"]and H(C([[n,h]for n,(_,h)in sorted(oldfiles.items())]))==p["inventorySha256"],"complete all70 prior canonical inventory")
    need(len([n for n in oldfiles if not n.startswith("dist/")])==40 and all(M(direct(BASE,"packages/tria-web/"+n))==dict(bytes=z,sha256=h)for n,(z,h)in oldfiles.items()if not n.startswith("dist/")),"all40 prior direct tracked byte exact")
    return p,old,oldfiles
def prior_corrected_v1(prior_doc,pins):
    a=pins["priorCorrectedV1"]
    fr=(HERE/"prior-r88-fresh-web-v1-failed.json").read_bytes();nr=(HERE/"prior-r88-sdk-native-v1-independent.json").read_bytes()
    need(M(fr)==a["failedFreshWebIndependent"]==dict(bytes=4002,sha256="189c81693b26fa6829ee6171e0b2cf4fc4cea9cafc17b87c4d56c740022ef2f6") and M(nr)==a["nativeIndependent"]==dict(bytes=113254,sha256="4c0cea15a4810e44fe34af324a0fe60836428162acc66cc7b7fcfa7cd7a40da9"),"exact two independently verified R88 V1 current receipts")
    w=load(fr);n=load(nr);helper,tree=a["helper"]
    need(a["helper"]==["44e23bd721e1e9dd9578a0c2d0895a7533cb1622","031474fa085d806eedce17b42dcce85c9126361a"] and git("rev-parse",helper+"^{tree}").decode().strip()==tree and git("show","-s","--format=%P",helper).decode().strip()==pins["normalizedV1"][0],"exact prior V1 helper sibling and sole V1 normalized source")
    need(w["allExact"]and n["allExact"]and [w["head"],w["tree"]]==[n["head"],n["tree"]]==a["helper"]and w["normalized"]==n["normalized"]==pins["normalizedV1"][0] and w["run"]==n["run"]==52377253073 and a["wholeProviderConclusion"]==w["currentWholeProviderConclusion"]==n["currentWholeProviderConclusion"]=="failure" and a["jobCounts"]==w["currentWholeJobs"]==n["currentWholeJobs"]==dict(success=7,failure=1,total=8),"exact original whole failure with truthful separately admitted native scope")
    need((w["job"],w["artifact"],w["providerConclusion"],w["original"],w["decodedLog"])==(162008342200,18085171215,"failure",dict(bytes=2907605,sha256="9f9352f7b713696a9e1c752d4a7d202eee91b4fb154cbfe9541fe31508f080f9"),dict(bytes=174772,sha256="63d1d89a6a67c8123e155bc5551b80f064dbbebdbb7068768e53c4b1237ee340")) and w["allZipCRC"]==10 and w["all10InheritedOnlyExact"] and w["partialInheritedUploadSuccess"] and w["allThreeMandatoryHardJoinsFailed"] and w["actualClippyExit"]==101 and w["sourceGateActualSuccess"],"original failed shared Web producer identity and partial output retained")
    need(w["actualSkipped"]==["STANDALONE","STUDIO_CHECKS","DEPENDENCY","BUILD","SDK","NPM","TANGENTS","OBSERVE"] and all(not w[k]for k in ("newStudioCompileExecuted","newStudioObservationExecuted","newWebCompileExecuted","newSdkRuntimeExecuted","newCanonicalPackExecuted","newTypeScriptEmissionExecuted")),"no previous Studio/Web producer, runtime, emission or package to reuse")
    diag=w["soleMissingDocsDiagnostic"];need(diag["path"]==pins["docRepair"]["path"] and (diag["line"],diag["column"])==(6,1) and diag["actualSource"]==pins["docRepair"]["before"] and any("error: missing documentation for a function" in q for q in diag["rawLines"]),"actual sole missing docs diagnostic matches repaired test-only path")
    need(w["members"]==prior_doc["priorGenerated"] and len(w["members"])==10 and all(M(direct(BASE,k))==M(direct(pins["chain"][0][0],k))==M(direct(helper,k))==v for k,v in w["members"].items()),"all10 inherited historical generated bytes exact; no current emission reused")
    need((n["job"],n["artifact"],n["providerConclusion"],n["original"],n["decodedLog"])==(162008342135,18083218565,"success",dict(bytes=24681,sha256="35401ab2a486c69c26916f1b3d279e45a18d54d105b2b1f2997d6f7438d79eea"),dict(bytes=95388,sha256="6c4ff27006f04b4476b6dd405462a3e9445c81c46dfb70ff6759cadb05437985"))and n["allCRC"]==33 and n["actualPassed"]==16 and n["scopeHardJoinActualSuccess"] and n["allEightAnalyticChartRowsExact"]and n["allOldRetainedRowsExact"],"exact original successful native separate scope; no repeat native SDK tests")
    need(len(n["source"]["files"])==25 and n["source"]["chain"]==pins["chain"][1:] and all(M(direct(pins["chain"][0][0],k))==M(direct(pins["normalizedV1"][0],k))==v for k,v in n["source"]["files"].items()),"all25 admitted native inputs exact unchanged across documentation-only child")
    return a
def source(pre=False):
    p,old,_=prior();pins=rd(HERE/"source-pins.json");chain=pins["chain"]
    need(len(chain)==6 and chain[0]==['057f9d254e72b9b4ea7118c803394faff1006c6f', '68e2e3d61130dc0e9fb95c6d756e0aca0169fd2c'] and chain[1]==pins["normalizedV1"]==['e2c06144ba5352bed430f815bce0973006345aa9', '36abc6cbb59cd410586a1f6a809098649fa220cb'] and chain[-1]==[BASE,BT] and chain[-2]==pins["originalCanonical"]==['aa6745582393a57601a5a215efc0b27f58df373a', '81a3644cbd13ceb0e0b00961fcdef7059f8646f3'] and chain[-3]==pins["currentCanonical"]==['8973931060e66f2ab0b95d0a00552d02863a542f', '8dc3055c1b3f0f7d8c9f4d961db5d4ddbedff396'],"bound normalized/preformat/effective V2/original V1/accepted main")
    normalized,tree=chain[0]
    need(git("show","-s","--format=%P","HEAD").decode().strip()==normalized,"helper sole exact normalized parent")
    for i,(c,t) in enumerate(chain):
        need(git("rev-parse",c+"^{tree}").decode().strip()==t,"direct lineage exact tree")
        if i+1<len(chain):need(git("show","-s","--format=%P",c).decode().strip()==chain[i+1][0],"direct lineage exact parent")
    delta=git("diff","--name-only","--no-renames",chain[-2][0],chain[-3][0]).decode().splitlines()
    need(delta==['crates/tria-wgpu/tests/r88_gpu_depth_resolve_support/mod.rs', 'scripts/r88-gpu-depth-resolve/verify.py'] and set(delta)==set(pins["gpuFixtureOnlyV2"]),"exact calibration-only canonical V1 to V2 delta")
    for n,v in pins["gpuFixtureOnlyV2"].items():
        need(M(direct(chain[-2][0],n))==v["v1"] and M(direct(chain[-3][0],n))==v["v2"],"exact original and calibrated GPU fixture bytes "+n)
    repair=pins["docRepair"];n=repair["path"]
    need(n=="crates/tria-wgpu/tests/r88_gpu_depth_resolve_api.rs" and git("diff","--name-only","--no-renames",chain[1][0],chain[0][0]).decode().splitlines()==[n],"only exact GPU integration test docs child")
    b=direct(chain[1][0],n);v=direct(chain[0][0],n);comment=repair["comment"].encode()
    need(comment==b"/// Type-check the explicit Full4 minimum-depth capture signature.\n" and M(b)==repair["before"] and M(v)==repair["after"] and v.count(comment)==1 and v.replace(comment,b"",1)==b and len(v)-len(b)==67,"literal one-line documentation-only inverse")
    prior_corrected_v1(p,pins)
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
    for name,fixture,witness in (("tangent_regeneration","r88-tangent-regeneration.types.ts","tangentRegenerationWitness"),):
        item=(","+json.dumps(fixture)).encode() if fixture else b""
        hooks=f'        package_report["{witness}"]=check_packed_{name}(stage,consumer)\n'.encode()
        if fixture:hooks+=f'        package_report["{witness}"]["types"]=packed_types["{fixture}"]\n'.encode()
        marker=("def check_packed_"+name+"(").encode();need(inverse.count(hooks)==inverse.count(marker)==1 and (not item or inverse.count(item)==1),"exact one owner consumer tuple/function/hooks "+name)
        first=inverse.index(marker);match=re.search(rb"(?m)^def ",inverse[first+1:]);need(match is not None,"exact following function boundary");last=first+1+match.start()
        inverse=(inverse[:first]+inverse[last:]).replace(hooks,b"",1)
        if item:inverse=inverse.replace(item,b"",1)
    need(inverse==original,"exact literal inverse of ONLY one additive R88 owner function/hook and one TS fixture")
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
    want=[["triaengine_recompute_geometry_tangents","function"]]
    need(added==want and all(pub.count(x)==1 for x in added) and (len(old),H(C(old)))==(expected["oldCount"],expected["oldSha256"]) and (len(pub),H(C(pub)))==(expected["newCount"],expected["newSha256"]),"exact sole additive both CPU/GPU raw exports "+stem)
    d=(WASM/(stem+".d.ts")).read_bytes()
    previous=[b"  geometry_closest_surface_point(id: number, point: Float32Array, max_distance: number, max_triangles: number, matrix: Float32Array): Float64Array;",b"  pick_draw_surface_hits(origin: Float32Array, direction: Float32Array, max_draws: number): Float64Array;",b"  pick_draw_hits(origin: Float32Array, direction: Float32Array, max_draws: number): Float64Array;",b"  camera_view_matrices(region: Uint32Array): Float32Array;",b"  export_geometry_obj(id: number, max_bytes: number): Uint8Array;",b"  set_node_draw_layer_mask_at(id: number, part_index: number, mask: number): void;",b"  set_node_draw_layer_mask(id: number, mask: number): void;",b"  node_draw_layer_masks(id: number): Uint32Array;"]
    # The action route exists only in the asset-capable module.
    previous += [b"  import_pcd(bytes: Uint8Array): number;",b"  node_local_normal_to_world(id: number, normal: Float32Array): Float32Array;",b"  node_world_normal_to_local(id: number, normal: Float32Array): Float32Array;",b"  unproject_point(x: number, y: number, depth: number): Float32Array;"]
    if stem.endswith("_gpu"):
        previous.append(b"  model_authored_camera_snapshot(id: number, max_bytes: number): Uint8Array;")
        previous.append(b"  model_action_snapshot(id: number, max_actions: number): Float64Array;")
    else:need(b"model_authored_camera_snapshot" not in d and b"model_action_snapshot" not in d,"asset model APIs remain absent CPU")
    previous.append(b"  recompute_geometry_tangents(id: number, max_bytes: number): void;")
    need(all(d.count(x)==1 for x in previous),"all retained and new exact raw declarations "+stem)
    for suffix in (".js",".d.ts","_bg.wasm.d.ts"):
        b=(WASM/(stem+suffix)).read_bytes();oldb=direct(BASE,"packages/tria-web/wasm/"+stem+suffix)
        n=b"recompute_geometry_tangents";need(n in b and n not in oldb,"exact new both-entry binding "+stem+suffix)
        need((b"model_action_snapshot" in b)==stem.endswith("_gpu")and (b"model_action_snapshot" in oldb)==stem.endswith("_gpu"),"exact retained R87 asset-only model action binding "+stem+suffix)
        need(all(v in b and v in oldb for v in (b"geometry_closest_surface_point",b"pick_draw_surface_hits",b"pick_draw_hits",b"camera_view_matrices",b"export_geometry_obj",b"set_node_draw_layer_mask_at",b"unproject_point",b"node_draw_layer_masks",b"import_pcd",b"node_local_normal_to_world",b"node_world_normal_to_local")),"all retained prior raw bindings "+stem+suffix)
        need((b"model_authored_camera_snapshot" in b)==stem.endswith("_gpu") and (b"model_authored_camera_snapshot" in oldb)==stem.endswith("_gpu"),"retained asset-only camera metadata "+stem+suffix)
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
    src=(OUT/"sdk.log").read_text();npm=(OUT/"npm-consumer.log").read_text();source_lines=parse_sdk(src,813)
    taps=p["priorTapCounts"]+[8];need(len(taps)==59 and sum(taps)==445,"exact installed totals")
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
    expected_changed=set(pins["sdkPackage"])|{"dist/engine.d.ts","dist/engine.js","dist/engine.js.map"}|{n.removeprefix("packages/tria-web/") for n in changed}
    actual_changed={n for n,h in packed.items() if h!=prev[n][1]};need(actual_changed==expected_changed,"exact package delta and retention "+str(sorted(actual_changed^expected_changed)))
    witnesses={k:v for k,v in report.items() if k.endswith("Witness")};need(len(witnesses)==61,"exact current61 witnesses")
    new={k:witnesses.pop(k) for k in ("tangentRegenerationWitness",)};need(len(witnesses)==60 and {k:H(C(v)) for k,v in witnesses.items()}==p["priorWitnesses"] and H(C(witnesses))==p["allPriorWitnessesSha256"],"all60 exact prior canonical witnesses")
    allw={**witnesses,**new};types={k:v["types"] for k,v in allw.items() if "types" in v};tf=p["priorTypes"]+["r88-tangent-regeneration.types.ts"]
    need(len(types)==len(tf)==51 and {v["fixtureSha256"] for v in types.values()}=={sha_file(ROOT/"packages/tria-web/test"/n) for n in tf} and all(v["resolutions"]==["Bundler","NodeNext"] for v in types.values()),"all51 actual strict installed fixtures both modes")
    for name,pin in p["retainedRawMarkers"].items():
        a=[x[len(name)+1:] for x in source_lines if x.startswith(name+" ")];b=[x[len(name)+3:] for x in installed if x.startswith("# "+name+" ")]
        need(a==b and dict(count=len(a),**M("\n".join(a).encode()))==pin,"exact46 prior source/installed marker groups "+name)
    rawrows={}
    for mark,k,count in (("R88_TANGENT_WEB","tangentRegenerationWitness",8),):
        current_rows=[load(x.removeprefix(mark+" ")) for x in source_lines if x.startswith(mark+" ")]
        packed_rows=[load(x.removeprefix("# "+mark+" ")) for x in installed if x.startswith("# "+mark+" ")]
        need(len(current_rows)==count and current_rows==packed_rows==new[k]["cases"],"exact complete actual source/installed rows "+mark);rawrows[k]=current_rows
    owner=rd(OUT/"tangent-regeneration/tangent-regeneration-join.json")
    need(owner["allExact"]and owner["allEightCases"]and owner["priorExactControls"]and owner["oldOfficialReferenceRetained"]and owner["oldScopedNodeSuccess"]and owner["priorWholeProviderFailureRetained"]and owner["bothCpuAndAssetEntries"]and owner["sameGeometryId"]and owner["storedStaticTangentsOnly"]and owner["currentCanonicalWitness"]==new["tangentRegenerationWitness"]and owner["source"]["witnesses"]==owner["installed"]["witnesses"]==rawrows["tangentRegenerationWitness"]and owner["strictModes"]==["Bundler","NodeNext"]and set(owner["strictSource"])=={"Bundler","NodeNext"}and owner["oneFreshProducer"]and not owner["repeatFocusedSourceRuntime"],"exact current source/installed/prior tangent owner actual")
    for k,n in (("sdkLog","sdk.log"),("consumerLog","npm-consumer.log"),("archive","npm/tria-rs-web-1.0.0.tgz"),("report","npm/web-package-report.json"),("emission","sdk-emission.json")):need(owner[k]==M((OUT/n).read_bytes()),"exact one actual current producer "+k)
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
    receipt=dict(scope="R88 actual single fresh CPU/GPU Web build, source/installed SDK and exact retained prior package/witness/lesson controls",checkout=git("rev-parse","HEAD").decode().strip(),inputCount=len(snap["files"]),outputCount=11,bindingSha256=sha_file(WASM/"BUILD_BINDING.json"),inputSha256=snap["sha256"],inputNamesSha256=H(C(sorted(snap["files"]))),inputDelta=pins["web"]["delta"],generatedMembers=10,changedGenerated=changed,sdkTests=813,installedTests=445,installedTapBlocks=59,installedTypeFixtures=51,resolutions=["Bundler","NodeNext"],retainedWitnesses=60,retainedRawMarkerGroups=46,all61Witnesses=True,rawPublicExports=abi,emittedMembers=30,emissionSha256=sha_file(OUT/"sdk-emission.json"),changedPackageMembers=sorted(actual_changed),archiveSha256=sha_file(ar),archiveBytes=ar.stat().st_size,reportSha256=sha_file(OUT/"npm/web-package-report.json"),packageMembers=70,installedInventorySha256=inv,lessons=[dict(scope=x["scope"],canonicalSha256=H(C(x))) for x in lessons],allNinePriorLessonSemanticsExact=True,priorActualStrictReceipt=p["priorActualStrict"],priorWholeProviderConclusion="success",priorScopedProducerConclusion="success",priorR87FreshWebV1FailureRetained=True,priorR87FreshWebV2ActualSuccess=True,priorR87FreshWebV2OnlyTwoFocusedNoEmit=True,priorR87AcceptedMainIndependentReceipt=p["priorIndependentMainReceipt"],priorR87InitialMacAttemptFailureRetained=True,priorR88OldWholeProviderFailureRetained=True,priorHistoricalWholeProviderFailureRetained=True,priorR88FreshWebV1FailureRetained=True,priorR88FreshWebV1Inherited10Only=True,priorR88FreshWebV1NoProducerExecuted=True,priorR88NativeScopedSuccessRetained=True,priorR88CorrectedV1Receipts=pins["priorCorrectedV1"],newSdkNativeRunExecuted=False,newFreshWebCompile=True,studioOwnerSeparateHardJoinRequired=True,newOwnerReceipts={"tangentRegeneration":M((OUT/"tangent-regeneration/tangent-regeneration-join.json").read_bytes())},allExact=True)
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
