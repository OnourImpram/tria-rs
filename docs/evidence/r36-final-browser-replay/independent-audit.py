#!/usr/bin/env python3
"""Independent final R36 actual raw browser replay audit.
Uses pinned original R34/R35 independent audit functions, independently
reconstructs complete fresh ZIP/tar provenance, replays two new exact raw guards
and scope-only old guard. No browser, Tria imports, renderer or rebuild.
"""
import argparse,hashlib,io,json,re,sys,tarfile,tempfile,zipfile,subprocess,types
from pathlib import Path,PurePosixPath
D=lambda b:hashlib.sha256(b).hexdigest()
G=lambda b:hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
PINS={
  "BOUND_PARENT_COMMIT": "fc614e267edbee761769f3b073981d2ea13def53",
  "BOUND_PARENT_TREE": "996b9d412160ee38c0aa1ed92528132e6b6237bf",
  "BUILD_TO_PARENT_DIFF_SHA256": "66ca539a94cdb08c3bd1047ae4f2cc5b8b94ce63423aff0f8ab4a90ec17b5dd0",
  "BUILD_ARCHIVE_MANIFEST_SHA256": "3242bd515ed0d16ed33d24b70223a589eb7faa3a4ef3faafa7bfcce7fe16263a",
  "CPU_WASM_BYTES": "1534758",
  "GPU_WASM_BYTES": "4691300",
  "BOUND_COMMIT": "adba2a2cb25644afb3b2635ae07ba8c3d5adbd02",
  "BOUND_TREE": "c5ffdebe58a80923230c90c0117dac00ee333e3a",
  "BUILD_SOURCE_COMMIT": "dfecd756ff1201f1751f8a677bf851b2bf31ec6a",
  "BUILD_RUN_HEAD": "97b99efc811ba21b1c9227ffe0887880d10e06b7",
  "BUILD_RUN_ID": "51675238130",
  "BUILD_RUN_CONCLUSION": "success",
  "BUILD_JOB_ID": "159737061951",
  "BUILD_ARTIFACT_ID": "17803969158",
  "BUILD_ARTIFACT_NAME": "tria-r36-clippy-first-fresh-web",
  "BUILD_ARTIFACT_SHA256": "c26383e055851427ad6c04386182870ea53ece055fab133b3213924d7da5c55d",
  "NPM_ARCHIVE_SHA256": "075339f5278e96e95086ccba356adc4d8c68c3cf12f49d6d598a89eaa05c859a",
  "BINDING_SHA256": "4f92f62642db28168a9d7ead7640e14d6aa05bc029ad3f10bed1eaf40fcb06e0",
  "BINDING_INPUT_SHA256": "346d0ae8ffbc572ab543cb9cf4c40af9944f8fb5d94fcc9327445c8dd7b1452c",
  "BINDING_INPUT_COUNT": "208",
  "CPU_WASM_SHA256": "04b8574c498bd041fe235924b03ae4b5b5f70ac988b06b0bf99b950a615740f4",
  "GPU_WASM_SHA256": "ff8c23f40323a2c38f954bd737b0ecac0efa778d84ecc55e01a5daceedcf934e",
  "VERIFIER_BLOB": "1330bfbfd892afe07404536c1841d5201a816094",
  "LAUNCH_BLOB": "950dd5063f6c077b1ed0f212f87172bb787b96be",
  "FENCE_BLOB": "a892ff92195d409f054048dc991d1744ae55b5f5",
  "BUILD_SOURCE_TREE": "da56c6b5bbdbbcb785cd96798e05c62d73c93af0",
  "BUILD_HELPER_TREE": "155a700d72416eb47cc8e1acbd41577512e44cb8",
  "BUILD_RUN_ATTEMPT": "1",
  "BUILD_ARTIFACT_BYTES": "4890750",
  "ARCHIVE_FILE_COUNT": "163",
  "ARCHIVE_MANIFEST_COUNT": "162",
  "ARCHIVE_PATHS_SHA256": "78865b5ebd6b20ab839ca5a44405042ac6458b5aa6230d0f927207078efd610f",
  "NPM_ARCHIVE_BYTES": "2422382",
  "NPM_FILE_COUNT": "65",
  "NPM_PATHS_SHA256": "5419a75fa8b79c8128ddb4a2b24861e96e252daaa9553458c73ef41497a2cfe0",
  "BINDING_OUTPUT_COUNT": "11",
  "INHERITED_BINDING_INPUT_SHA256": "7e0fa5a5094841c0eef5a87693b0516e927624ebdd26e1509030347c682c1790",
  "BUILD_HELPER_PATHS_SHA256": "90b5e83a535d5cdbca62077fe2bc31b9c272aa83b5de4e306769f1506aee2b85",
  "RECOVERY_VERIFIER_BLOB": "84bde0d26a346cc32abdd9dfe85edadfa0b9dc44",
  "RECOVERY_DOC_BLOB": "dcda5565248ba386f021aada01be5179b4d72d11",
  "TYPESCRIPT_VERSION": "Version 6.0.2",
  "PACKAGE_VERSION": "1.0.0",
  "FIRST_RESIZE_VERIFIER_BLOB": "7752648b36b6f347d4ab74e36cba3124d82c5935",
  "FIRST_RESIZE_DOC_BLOB": "e32a64502fb97098651942e8b79b054c5b31c0d0",
  "WORKER_VERIFIER_BLOB": "b17041fb51dc786cccb43de3551c221c3aeb47e6",
  "WORKER_FIXTURE_BLOB": "a860678b160bd1ff0b0628dc7158d32d92758263",
  "WORKER_DOC_BLOB": "25641cdd5a197fcaa6c4da775a3ef2297cc7c960",
  "BOUNDARY_CODE_SHA256": "004b90c8a15bb23886f6df59f4e5d46c32d94a9e5db0bda1a8c243849290c0b6",
  "WORKER_PRIOR_RGBA_SHA256": "7659e2e535150b1e922c10f0e4196b3b94a6fa14b8aed80734c53f6c7ae95738",
  "WORKER_SUCCESS_RGBA_SHA256": "5badc93b1f68aa4e5aec704b7840955677df535e3cb5fd618a7d7ad3af7dd62f",
  "BUILD_TO_PARENT_DIFF_COUNT": "159",
  "CANVAS_VERIFIER_BLOB": "295c7025962caa3c872d55a399e69c0189586e96",
  "CANVAS_DOC_BLOB": "4c5edb2a289092c00eefd790e45d480af8882e1f",
  "ORBIT_VERIFIER_BLOB": "ffdc023b90f5cb33c8591241d4fcfdae894c042e",
  "ORBIT_DOC_BLOB": "e0816efd0a131005221d30b61c85815f15b4c9f5",
  "ORBIT_CONTROLS_BLOB": "17f42897f8044c6ce11e2307c65d4d5ae2d75eae",
  "ORBIT_PARSER_TEMPLATE_BLOB": "1d474302f71bcf845dcc14cbf56e69d4b495fba4",
  "ORBIT_PARSER_TEMPLATE_SHA256": "8d3b5b4b360fff7a1f91bf5230b186c542f2568117d3317c587e10d7d15c42d5",
  "ORBIT_RUNNER_TEMPLATE_SHA256": "bf3b67a3086715ca9e0518107ee7b8d7285ed0d3c5402486afc6039e8d9a9320",
  "ORBIT_REFERENCE_JSON_SHA256": "22f3fb3d3ac2c1355171315339678b7388ed01421b9efd16b6eea23a7a53b3e0",
  "ORBIT_EXPECTED_FILES_JSON_SHA256": "ab42319b45a101a87ed296e6a3bbc6b4542cc0dd07a88c42722ef4dbbd3f77df",
  "CANVAS_PARSER_SHA256": "689afa550a526a0a5effa4286840acabdd047691042144d03764e1e370addf05",
  "GL2_LATE_VERIFIER_BLOB": "2dee068da24083736a2955975fc24aee8b6e1c03",
  "GL2_LATE_DOC_BLOB": "64cb38453f5dda2294451883b18d67ebfc02442f",
  "GL2_LATE_VERIFIER_SHA256": "d15d482a38915fcd11ac3957c55904d0263194a7151acd56dcef95a9dd3e5ecb",
  "GL2_LATE_ORIGINAL_PARSER_SHA256": "cd22ce58bb501d2ba6c83963ac9a6e4cdc52b7029cdb5803a4d22297064c2138",
  "GL2_LATE_FINAL_PARSER_SHA256": "3b6bee183563199fe31204610843abdab8a6c0aa737ec96a99df52b20ba60eda",
  "OFFSCREEN_HELPER_BLOB": "b82596c3e06c47955b5325b92380fa4dfa22c770",
  "OFFSCREEN_VERIFIER_BLOB": "95cd92574cfa545e4c3b5392c73608cbf71e3817",
  "OFFSCREEN_FIXTURE_BLOB": "9130878e997acb93b0a8537f19a794521e4b2e82",
  "OFFSCREEN_HELPER_SHA256": "651f212b0738a560ae4f17eda7a8ff04fd324ed6adb413d84697c4034e8ce6d6",
  "OFFSCREEN_VERIFIER_SHA256": "eba6310271ba4c35d500db23c7feb6c8e977e39e36144535f3754d685e9e1225",
  "OFFSCREEN_FIXTURE_SHA256": "e5feec5929d6e164d61cbe8229013939da4242620950e78f01bb74480531daf5",
  "OFFSCREEN_ADAPTER_CODE_SHA256": "570cdf5104eb2c2a158d83dffeb4ca3a120c97adc22a3d968b15222e800d08c7",
  "OFFSCREEN_RUNTIME_WRAPPER_SHA256": "a538128ab83cfd20f24837838e5fd4204a9ab932ac63f95e74f0f0ced971d7e5",
  "OFFSCREEN_RUNTIME_PARSER_SHA256": "99e7f94b727eeb8757fdb6b46b396db4cd998908a52887fd411d7094879e9e3f",
  "OFFSCREEN_FINAL_ENGINE_BLOB": "4e6685a3c27908c31343e6fb436e7858ce62012e",
  "OFFSCREEN_FINAL_REFERENCE_SHA256": "d6eaea14ba07b63650edca56c257c32d918640b5b4ac7781b36eb0f9af19b3a3",
  "OFFSCREEN_FINAL_FILES_SHA256": "4a23ce36944b3c4109b8733597929fd5372a8e3efe52d04c826b5a13b6f7254a",
  "SCOPED_R35_CORRECTED_ARTIFACT_ID": "17801586026",
  "FIXED_OPTIONS_VERIFIER_BLOB": "198f08ab2af86acd98962a5ac2ee014954ae170a",
  "FIXED_OPTIONS_VERIFIER_SHA256": "2431da9f81e05edc92c51b64715fa4b3135dee85f8e36f4ecf4e690762220675",
  "FIXED_OPTIONS_DOC_BLOB": "2b226a3f70cd663c22858a0be86d4f3fef2bd6b3",
  "FIXED_OPTIONS_GUARD_SHA256": "6f8f28bebafb5f8618be2a4fe2f739b0c45f10b167ea85771e0d011efa376786",
  "CSS_CONTENT_VERIFIER_BLOB": "1b545f5dbb305c3103653687d3dcf2bacd668bbe",
  "CSS_CONTENT_VERIFIER_SHA256": "ddb6d169ed8c98f2a9d42af114fc385fc46f3b82974f7a36996c61a45bf07bcf",
  "CSS_CONTENT_FIXTURE_BLOB": "3f1a9289dd55cb27a645ece5b581516b7d7fb345",
  "CSS_CONTENT_FIXTURE_SHA256": "c3a43788fb89ed99aecba1d6e9f29ccb1a72bb22fd97630045b4452ba66743ef",
  "CSS_CONTENT_DOC_BLOB": "d079af393306eef2a9f7cc2a15e537c8b18d34d2",
  "CSS_CONTENT_GUARD_SHA256": "d9c1baf6ec45492127a4ae9e2135a18eaf367e7c6551e044a66da1bb1e648c5c",
  "FINAL_DUAL_REFERENCE_ADAPTER_SHA256": "6d06c32f98d4c976fe644692ec766d4a7201b1a81ee36c7faf8b870986938ddd",
  "FINAL_DUAL_REFERENCE_PIN_SHA256": "48f6e2d582caa4ecc69c2cc7aa4b518b4c53b64e736badc8a39e6f9be96182a7",
  "FINAL_GPU_SOURCE_BLOB": "5d13aaccd8306b60e07ba05398bff786a3af91fb",
  "FINAL_TYPES_SOURCE_BLOB": "c4b37b75b269eaaa9974dbce2ddeb2bccfcea948",
  "PLAYWRIGHT_VERSION": "1.62.1",
  "PYTHONDONTWRITEBYTECODE": "1"
}
R34_SHA="d320a96c659aa089795c7d1a40dd49aa52ebf106b497d4de8cefc084b34ccff6"
R35_SHA="708f6dcf6b233cf0d673a43fe46ca8ab0714872215c3ef07f6b1321fb1bb2687"
R35_MANIFEST_SHA="ef4da83f757076869268e8dbb705a0f8771bf8d780300a48c4d214c923664e5e"
R36_SCOPED_AUDIT_SHA="4392639ffc8d8e994f7ff28d91ed4cd9a0a74e867535a63a54dd55508bfc9395"
RUN="51678061568";HEAD="cdb883a96eaafb50e9724ee62b46ce5d5b764822";JOB=159746416665;ARTIFACT=17804478970
RAW_BYTES=629001;RAW_SHA="843302bf53bc83a7efa5056d404088e9cf7d16c022f815f7f7d27cde7ad23e23"
NPM_REPORT_SHA="c6466ae3b0af720be210f058f6629077dff860078692e3ad62479ccc8a66abc6"
MANIFEST="a108d2e5a99a0bcec8cbb859c51eaf99d8482001940ce65b9c642aabcc86ae3e"
CALLBACKS=["A:lost:a-loss","A:restored:a-manual","B:lost:b-loss","B:restored:b-return"]
def need(ok,msg):
    if not ok:raise ValueError(msg)
def mod(name,pin,raw):
    need(D(raw)==pin,"exact independent source "+name)
    m=types.ModuleType(name);exec(compile(raw,"<"+name+">","exec"),m.__dict__);return m
def canon(x,lf=False):return (json.dumps(x,sort_keys=True,separators=(",",":"))+("\n"if lf else"")).encode()
def path_hash(names):return D("".join(n+"\n"for n in sorted(names)).encode())
def item(b):return {"bytes":len(b),"sha256":D(b)}
def package(fresh,old):
    raw=fresh.read_bytes()
    need(len(raw)==int(PINS["BUILD_ARTIFACT_BYTES"])and D(raw)==PINS["BUILD_ARTIFACT_SHA256"],"exact original fresh producer archive")
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names=old.all_names(z,163);mf=old.manifest(z,names)
        need(len(mf)==162 and D(z.read("SHA256SUMS"))==PINS["BUILD_ARCHIVE_MANIFEST_SHA256"]and path_hash(names)==PINS["ARCHIVE_PATHS_SHA256"],"all exact actual fresh manifest/paths")
        rb=z.read("npm/web-package-report.json");need(D(rb)==NPM_REPORT_SHA,"exact actual producer npm report")
        report=json.loads(rb);tb=z.read("npm/"+report["archive"])
        need(len(tb)==int(PINS["NPM_ARCHIVE_BYTES"])and D(tb)==PINS["NPM_ARCHIVE_SHA256"] and report["archiveSha256"]==D(tb)and report["archiveBytes"]==len(tb)and report.get("causalOverlay")is None,"original exact fresh tar, not derived view")
        src={};m={}
        with tarfile.open(fileobj=io.BytesIO(tb),mode="r:gz")as t:
            for q in t:
                need(q.isfile()and q.name.startswith("package/")and not PurePosixPath(q.name).is_absolute()and ".."not in PurePosixPath(q.name).parts,"safe regular actual package member")
                n=q.name.removeprefix("package/");need(n not in src,"unique actual member")
                b=t.extractfile(q).read();src[n]=b;m[n]=item(b)
        expected={q["path"]:{"bytes":q["bytes"],"sha256":q["sha256"]}for q in report["files"]}
        need(m==expected and len(m)==len(report["files"])==65 and sum(v["bytes"]for v in m.values())==report["unpackedBytes"]==7507608 and path_hash(m)==PINS["NPM_PATHS_SHA256"],"all actual original installed package member pins")
        bind=src["wasm/BUILD_BINDING.json"];b=json.loads(bind)
        need(bind==z.read("wasm/BUILD_BINDING.json")and D(bind)==PINS["BINDING_SHA256"]and b["schema"]=="tria-build-input-binding-v1"and b["kind"]=="web"and b["mode"]=="fresh_build","exact actual new fresh binding")
        need(src["wasm/SOURCES.sha256"]==z.read("wasm/SOURCES.sha256")and D(src["wasm/SOURCES.sha256"])=="8c063ae815b5002d481b534856bc676ff77057aec97ebbf2ab46d82c493f6c6d","exact new stamp")
        need(D(canon(b["inputs"]["files"]))==b["inputs"]["sha256"]==PINS["BINDING_INPUT_SHA256"]and len(b["inputs"]["files"])==208 and len(b["outputs"])==11,"exact canonical actual inputs/outputs")
        need(all(n.startswith("packages/tria-web/")and D(src[n.removeprefix("packages/tria-web/")])==h for n,h in b["outputs"].items()),"every actual generated output")
        for n,p in (("tria_wasm_bg.wasm","CPU"),("tria_wasm_gpu_bg.wasm","GPU")):
            v=src["wasm/"+n];need(v==z.read("wasm/"+n)and D(v)==PINS[p+"_WASM_SHA256"]and len(v)==int(PINS[p+"_WASM_BYTES"]),"exact actual module "+n)
        return m,src,report,rb
def run_guard(z,names,lane,guard,receipt):
    with tempfile.TemporaryDirectory(prefix="r36-final-independent-")as temp:
        p=Path(temp);items=[n for n in names if n.startswith(lane+"/")or n in (lane+"-exit.txt",lane+".log")]
        for n in items:
            file=p/n;file.parent.mkdir(parents=True,exist_ok=True);file.write_bytes(z.read(n))
        script=p/"guard.py";script.write_bytes(guard);out=p/"receipt.json"
        r=subprocess.run([sys.executable,"-B",str(script),str(p/lane),str(p/(lane+"-exit.txt")),str(p/(lane+".log")),str(out)],capture_output=True,text=True)
        need(r.returncode==0 and out.read_bytes()==z.read(receipt),"full independent exact raw guard replay "+lane)
    result=json.loads(z.read(receipt))
    need(result["classificationVerified"]is True and result["targetPass"]is True and result["classification"]=="no_gap_observed"and result["originalExit"]==0,"strict actual target green "+lane)
    return result
def late(z,names):
    raw=z.read("gl2-late-final-guard.py")
    need(D(raw)==PINS["GL2_LATE_FINAL_PARSER_SHA256"],"exact R36 late guard scope-only")
    before=b"Actual final freshly bound installed R36 GL2; exact raw restoration state; no physical hardware or synthetic event claim"
    after=b"Actual corrected isolated TypeScript GL2 view with original R34 WASM; exact raw restoration state; no physical hardware or synthetic event claim"
    need(raw.count(before)==1 and D(raw.replace(before,after))==PINS["GL2_LATE_ORIGINAL_PARSER_SHA256"],"exact historical late guard inverse")
    j=run_guard(z,names,"gl2-late",raw,"gl2-late-receipt.json")
    need((j["actualCases"],j["healthyControls"],j["actualPngFiles"],j["actualRgbaFiles"],j["actualSceneFiles"])==(3,2,12,24,12),"all actual late frame counts")
    need([x["status"]for x in j["cases"]]==["LATE_INVALID_REJECTED_ATOMICALLY","VALID_LATE_RESTORED","UNCHANGED_RESTORED"]and all(x["barrierObserved"]is True for x in j["cases"]),"actual restoring barriers and controls")
    for c in j["cases"]:need(all(D(z.read("gl2-late/"+c["case"]+"/"+n))==h for n,h in c["allRawSha256"].items()),"all late raw file digests")
    return j
def new_dual(z,names,m,src,report,rb):
    pin=z.read("r36-reference-pins.json");need(D(pin)==PINS["FINAL_DUAL_REFERENCE_PIN_SHA256"],"independent final canonical reference pin file")
    refs=json.loads(pin);need(canon(refs,True)==pin,"canonical final actual reference bytes")
    g=refs["gl2"];c=refs["css"];f=c["final"]
    need(g["npmReportSha256"]==f["npmReportSha256"]==D(rb)and g["unpackedBytes"]==report["unpackedBytes"] and g["npmMembers"]==f["npmMembers"]==65,"actual full fresh report identity")
    for k,v in [("commit","BOUND_COMMIT"),("tree","BOUND_TREE"),("buildSource","BUILD_SOURCE_COMMIT"),("buildHelper","BUILD_RUN_HEAD"),("archiveSha256","BUILD_ARTIFACT_SHA256"),("npmSha256","NPM_ARCHIVE_SHA256"),("bindingSha256","BINDING_SHA256"),("bindingInputSha256","BINDING_INPUT_SHA256"),("cpuWasmSha256","CPU_WASM_SHA256"),("gpuWasmSha256","GPU_WASM_SHA256")]:need(g[k]==PINS[v],"exact final dual provenance "+k)
    for k,v in [("freshRun","BUILD_RUN_ID"),("freshJob","BUILD_JOB_ID"),("artifactId","BUILD_ARTIFACT_ID"),("npmBytes","NPM_ARCHIVE_BYTES"),("bindingInputs","BINDING_INPUT_COUNT"),("bindingOutputs","BINDING_OUTPUT_COUNT")]:need(g[k]==int(PINS[v]),"exact final dual numeric "+k)
    need(c["sourceCommit"]==PINS["BUILD_SOURCE_COMMIT"]and c["sourceTree"]==PINS["BUILD_SOURCE_TREE"]and f["archiveBytes"]==int(PINS["BUILD_ARTIFACT_BYTES"]),"exact CSS final source and archive")
    for name,blob,h,n in [("gpu",g["gpuBlob"],g["gpuSourceSha256"],g["gpuSourceBytes"]),("types",g["typesBlob"],g["typesSourceSha256"],g["typesSourceBytes"]),("engine",c["engineBlob"],c["engineSourceSha256"],c["engineSourceBytes"])]:
        b=src["src/"+name+".ts"];need(G(b)==blob and D(b)==h and len(b)==n,"actual exact source member "+name)
    need(g["gpuJsSha256"]==m["dist/gpu.js"]["sha256"]and f["engineJsSha256"]==m["dist/engine.js"]["sha256"]and g["stampSha256"]==m["wasm/SOURCES.sha256"]["sha256"],"actual final compiled member and stamp")
    originals={k:z.read("r36-reference-originals/"+fn)for k,fn in {"gl2-runner":"gl2-runner.cjs","gl2-guard":"gl2-guard.py","css-runner":"css-runner.cjs","css-guard":"css-guard.py"}.items()}
    adapter=mod("r36_dual_adapter",PINS["FINAL_DUAL_REFERENCE_ADAPTER_SHA256"],z.read("r36-final-dual-reference-adapter.py"))
    adjusted,proof=adapter.adapt(originals,pin,D(pin));actual=json.loads(z.read("r36-reference-adapted/receipt.json"))
    need(actual==proof and actual["allFourInverseExact"]is True,"exact independent all four inverse byte proof")
    for k,fn in {"gl2-runner":"gl2/verify-webgl2-fixed-renderer-options.cjs","gl2-guard":"gl2/fixed-options-guard.py","css-runner":"css/verify-css-content-box-queries.cjs","css-guard":"css/css-content-box-guard.py"}.items():
        need(adjusted[k]==z.read("r36-reference-adapted/"+fn),"exact independently restored/adapted "+k)
    need(G(z.read("r36-reference-adapted/gl2/browser-launch.cjs"))==PINS["LAUNCH_BLOB"]and G(z.read("r36-reference-adapted/gl2/studio-gpu-fence.cjs"))==PINS["FENCE_BLOB"]and D(z.read("r36-reference-adapted/css/r36-css-content-box-fixture.mjs"))==PINS["CSS_CONTENT_FIXTURE_SHA256"],"original exact adjacent dependencies")
    gl=run_guard(z,names,"fixed-options",adjusted["gl2-guard"],"fixed-options-receipt.json")
    css=run_guard(z,names,"css-content-box",adjusted["css-guard"],"css-content-box-receipt.json")
    need((gl["actualPngFiles"],gl["actualRgbaFiles"],gl["actualSceneFiles"],gl["actualTrustedEvents"],gl["actualCallbacks"],gl["actualNativeOwners"])==(9,18,9,4,4,2),"real independent options owner/event/frame counts")
    need(gl["target"]=={"controlsPass":True,"actualEventBarrier":True,"aRestoreMode":"manual","aReturnState":"lost","manualACalls":1,"bRestoreMode":"auto","manualBCalls":0,"callbackSequence":CALLBACKS},"actual fixed independent option ownership")
    need(len(gl["rawSha256"])==36 and all(D(z.read("fixed-options/"+n))==h for n,h in gl["rawSha256"].items()),"all options raw file hashes")
    need(css["actualEntries"]==2 and css["rawRgbaFiles"]==14 and len(css["fileSha256"])==17 and all(D(z.read("css-content-box/"+n))==h for n,h in css["fileSha256"].items()),"complete actual two CSS CPU entries")
    need(all(len(q["raw"])==7 and all(x=={"bytes":49152,"sha256":"41e120de5ccccbf16038fef62e15ca8b9699767e5dc1abe06b7bbbb7b68a18db"}for x in q["raw"].values())for q in css["guards"]),"all CSS exact prior full actual buffers")
    return {"referenceSha256":D(pin),"adapterReceiptSha256":D(z.read("r36-reference-adapted/receipt.json")),"allFourInverseExact":True,"fixedOptions":gl,"cssContentBox":css}
def comparison(mf,prior_manifest,scoped):
    raw=prior_manifest.read_bytes();need(D(raw)==R35_MANIFEST_SHA,"exact archived prior actual R35 raw manifest")
    prev={n.removeprefix("./"):h for h,n in (l.split("  ",1)for l in raw.decode().splitlines())if n.endswith((".png",".rgba"))}
    need(len(prev)==262,"71+191 actual prior raw image files")
    before=scoped.read_bytes();need(D(before)==R36_SCOPED_AUDIT_SHA,"exact previous scoped corrected GL2 independent audit")
    q=json.loads(before);need(q["verified"]is True and q["classification"]=="no_gap_observed"and len(q["rawSha256"])==36,"prior scoped actual guard")
    options={"fixed-options/"+n:h for n,h in q["rawSha256"].items()}
    def compare(p):
        change=[n for n,h in sorted(p.items())if mf.get(n)!=h]
        return {"priorFiles":len(p),"sameSha256":len(p)-len(change),"changedOrMissing":change}
    return {"priorR35Images":compare(prev),"priorR36ScopedOptionsImagesAndScenes":compare(options)}
def audit(a):
    prior=mod("r34_prior",R34_SHA,a.prior_r34.read_bytes());old=mod("r35_prior",R35_SHA,a.prior_r35.read_bytes())
    prior.PINS.update(PINS);prior.RUN=RUN;prior.HEAD=HEAD;old.PINS.update(PINS);old.RUN=RUN;old.HEAD=HEAD;old.OFFSCREEN_WRAPPER_SHA=PINS["OFFSCREEN_RUNTIME_WRAPPER_SHA256"]
    prior.INPUT_KEYS.update({
     "gl2LateVerifierBlob":"GL2_LATE_VERIFIER_BLOB","gl2LateDocBlob":"GL2_LATE_DOC_BLOB","offscreenHelperBlob":"OFFSCREEN_HELPER_BLOB","offscreenVerifierBlob":"OFFSCREEN_VERIFIER_BLOB","offscreenFixtureBlob":"OFFSCREEN_FIXTURE_BLOB","offscreenEngineBlob":"OFFSCREEN_FINAL_ENGINE_BLOB","offscreenReferenceSha256":"OFFSCREEN_FINAL_REFERENCE_SHA256","offscreenMemberPinsSha256":"OFFSCREEN_FINAL_FILES_SHA256",
     "fixedOptionsVerifierBlob":"FIXED_OPTIONS_VERIFIER_BLOB","fixedOptionsDocBlob":"FIXED_OPTIONS_DOC_BLOB","fixedOptionsGuardSha256":"FIXED_OPTIONS_GUARD_SHA256","cssContentVerifierBlob":"CSS_CONTENT_VERIFIER_BLOB","cssContentFixtureBlob":"CSS_CONTENT_FIXTURE_BLOB","cssContentDocBlob":"CSS_CONTENT_DOC_BLOB","cssContentGuardSha256":"CSS_CONTENT_GUARD_SHA256","dualReferencePinSha256":"FINAL_DUAL_REFERENCE_PIN_SHA256","dualReferenceAdapterSha256":"FINAL_DUAL_REFERENCE_ADAPTER_SHA256","gpuSourceBlob":"FINAL_GPU_SOURCE_BLOB","typesSourceBlob":"FINAL_TYPES_SOURCE_BLOB"})
    raw=a.archive.read_bytes();need(len(raw)==RAW_BYTES and D(raw)==RAW_SHA,"actual final original whole ZIP")
    m,src,report,rb=package(a.fresh,old)
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names=old.all_names(z,494);mf=old.manifest(z,names);need(len(mf)==493 and D(z.read("SHA256SUMS"))==MANIFEST,"all 494 actual raw manifest")
        result={"artifactId":ARTIFACT,"run":RUN,"job":JOB,"artifactBytes":len(raw),"artifactSha256":D(raw),"zipFiles":len(names),"manifestRows":len(mf),"manifestSha256":D(z.read("SHA256SUMS")),"input":prior.check_input(z,a.fresh)}
        joined=json.loads(z.read("replay-receipt.json"));prior.check_id(joined)
        need(joined["pass"]is True and joined["verifiedInstalledMembersAfterAllLanes"]==65 and joined["inputReceiptSha256"]==D(z.read("input-receipt.json"))and all(v=="success"for v in joined["outcomes"].values())and len(joined["outcomes"])==18,"all actual final outcomes and installed rehash")
        need(joined["expectedVisibleStages"]==80 and joined["expectedRawRgbaFiles"]==223 and joined["dualReferenceInverseVerified"]is True and len(joined["receipts"])==10,"strict final all13/ten independent receipts")
        need(z.read("workflow.txt").decode().splitlines()[:4]==["workflow_head="+HEAD,"workflow_run="+RUN,"workflow_attempt=1","workflow_ref=refs/heads/hezarfen/r36-final-browser-replay"],"exact actual sole workflow")
        result["joinedReceipt"]=joined;result["joinedReceiptSha256"]=D(z.read("replay-receipt.json"));result["lanes"]={}
        for kind,fn in (("visual",prior.audit_visual),("recovery",prior.audit_recovery),("first-resize",prior.audit_first_resize)):
            prior.manifest(z,names,kind+"/");receipt=json.loads(z.read(kind+"/receipt.json"));prior.check_id(receipt)
            need(joined["receipts"][kind]["sha256"]==D(z.read(kind+"/receipt.json"))and receipt["pass"]is True,"exact actual earlier lane receipt")
            if kind=="first-resize":
                need(receipt["status"]=="OBSERVED_NO_HARM"and receipt["barrierObserved"]is True,"actual observed scheduling barrier mandatory")
                result["lanes"][kind+"/webgl2"]=fn(z,names,receipt)
            else:
                for backend in ("webgpu","webgl2"):result["lanes"][kind+"/"+backend]=fn(z,names,backend,receipt["backends"][backend])
        need(all(q["pass"]is True and not q["errors"]for q in result["lanes"].values()),"all five actual prior visual and recovery lanes")
        result["worker"]=prior.audit_worker(z,names,joined);result["canvas"]=prior.audit_canvas(z,names,joined);result["orbit"]=prior.audit_orbit_join(z,names,joined,a.fresh)
        need(all(result[x]["pass"]is True for x in ("worker","canvas","orbit")),"strict original worker/canvas/orbit raw checks")
        result["gl2Late"]=late(z,names);result["offscreen"]=old.offscreen_guard(z,names,m,src)
        result["newDual"]=new_dual(z,names,m,src,report,rb)
        for key in ("gl2-late","offscreen-worker","fixed-options","css-content-box"):
            need(joined["receipts"][key]["sha256"]==D(z.read(key+"-receipt.json"))and joined["receipts"][key]["pass"]is True,"exact joined strict raw receipt "+key)
        pngs=[prior.orphan(z,n,names)for n in sorted(names)if n.endswith(".png")]
        need(len(pngs)==80 and all(q.get("archivedGpuRgbaEqual")is True for q in pngs),"all 80 actual PNG fully physically decoded match native RGBA")
        need(len([n for n in names if n.endswith(".rgba")])==223,"all 223 raw RGBA preserved")
        result["allActualPngs"]=pngs;result["pngDecodeExactCount"]=80;result["rawRgbaFiles"]=223
        result["comparison"]=comparison(mf,a.prior_manifest,a.prior_scoped)
        result["pass"]=True;result["qualification"]="Actual final R36 freshly bound installed software browser gates; native WebGPU/WebGL2 selected in their lanes; worker CSS/Offscreen CPU path separately. No physical GPU, broad parity, performance or BFCache claim."
        return result
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("archive","fresh","prior_r34","prior_r35","prior_manifest","prior_scoped"):p.add_argument(n,type=Path)
    try:print(json.dumps(audit(p.parse_args()),indent=2))
    except Exception as ex:print(json.dumps({"pass":False,"error":str(ex)or type(ex).__name__},indent=2));sys.exit(1)
