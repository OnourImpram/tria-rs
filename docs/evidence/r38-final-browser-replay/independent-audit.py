#!/usr/bin/env python3
"""Independent final R38 actual raw browser replay audit.
Uses pinned original R34/R35 independent audit functions, independently
reconstructs complete fresh ZIP/tar provenance, replays the exact original late/dual guards plus new R38 reentrant native guard
and scope-only old guard. No browser, Tria imports, renderer or rebuild.
"""
import argparse,hashlib,io,json,re,sys,tarfile,tempfile,zipfile,subprocess,types
from pathlib import Path,PurePosixPath
D=lambda b:hashlib.sha256(b).hexdigest()
G=lambda b:hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
PINS={
  "BOUND_PARENT_COMMIT": "ba4386130c07d47457573a2be0f2dcd422e81285",
  "BOUND_PARENT_TREE": "fb87b78676b69c8ecdc9e561e033592b71c39ce6",
  "BUILD_EVIDENCE_COMMIT": "36b0213e7aebff362c7c97a38abf49a4dfa4f9df",
  "BUILD_EVIDENCE_TREE": "a1fb8cdf758be5d9f0b88319555043c2de3bd4a0",
  "BUILD_EVIDENCE_DIFF_COUNT": "13",
  "BUILD_EVIDENCE_DIFF_SHA256": "d2db6a1ddd78c97995e7aaf2350ec57d36109bb118136f409368faaa1b29d688",
  "BUILD_TO_PARENT_DIFF_SHA256": "36591037ca0876d4f02ed37e0d6e5e7b6f8a49c1edfe964b3b090a02ab3bba0e",
  "BUILD_ARCHIVE_MANIFEST_SHA256": "b13a6faff4f9437fd5269fb048833e66ff9b7e7a7428d86a9cb57218cd6c8ac7",
  "CPU_WASM_BYTES": "1538377",
  "GPU_WASM_BYTES": "4696459",
  "BOUND_COMMIT": "69b8a755554b7fd90c144fede2c0e7d691866d0d",
  "BOUND_TREE": "3890c8cd37ad6c0988068bda9f99a21178ca29c3",
  "BUILD_SOURCE_COMMIT": "d55de736fbfe953dd08545937e8ac6243c4eaf86",
  "BUILD_RUN_HEAD": "79d73e9170681838342026eaca3f111929c739b1",
  "BUILD_RUN_ID": "51693804300",
  "BUILD_RUN_CONCLUSION": "success",
  "BUILD_JOB_ID": "159798443814",
  "BUILD_ARTIFACT_ID": "17813265103",
  "BUILD_ARTIFACT_NAME": "tria-r38-clippy-first-fresh-web-v2",
  "BUILD_ARTIFACT_SHA256": "9e89646818cfc176154f9df75863dd8f21bd68958161175456143d3934f63717",
  "NPM_ARCHIVE_SHA256": "e1f6cc2ad9b1a134519dae8f8243911c184d24f5805e6e9165e471758b20521e",
  "BINDING_SHA256": "085b32975d3772aed7dd4a85f03a1f1c788c226fc32ee7af1ffe9f58fa2257e0",
  "BINDING_INPUT_SHA256": "47ec9dcb6d391851d61045ad5f1c570b7940813def47ac6318d985382c7c4dbf",
  "BINDING_INPUT_COUNT": "208",
  "CPU_WASM_SHA256": "577befb04d307b1da0beec97ea13bab7d82e21f66925e2615eed71316f48b389",
  "GPU_WASM_SHA256": "576380640aebba194e2e91d8526268d26ec850b5d947a7d40fccf9e93e421905",
  "VERIFIER_BLOB": "1330bfbfd892afe07404536c1841d5201a816094",
  "LAUNCH_BLOB": "950dd5063f6c077b1ed0f212f87172bb787b96be",
  "FENCE_BLOB": "a892ff92195d409f054048dc991d1744ae55b5f5",
  "BUILD_SOURCE_TREE": "93c43269c3bad391630c75f351c78b0f9f8d1b44",
  "BUILD_HELPER_TREE": "f7bd95f72b77faf20d419b7a49da14e8e32a1341",
  "BUILD_RUN_ATTEMPT": "1",
  "BUILD_ARTIFACT_BYTES": "4948876",
  "ARCHIVE_FILE_COUNT": "215",
  "ARCHIVE_MANIFEST_COUNT": "214",
  "ARCHIVE_PATHS_SHA256": "1c3895f77b38312b29f11e518e580a02694587ae44fd3f69fc824227376130bd",
  "NPM_ARCHIVE_BYTES": "2426319",
  "NPM_FILE_COUNT": "65",
  "NPM_PATHS_SHA256": "5419a75fa8b79c8128ddb4a2b24861e96e252daaa9553458c73ef41497a2cfe0",
  "BINDING_OUTPUT_COUNT": "11",
  "INHERITED_BINDING_INPUT_SHA256": "b6e4fcd16123fee4e7b167b13b4fd8394f09a17f8c87544efb7fe50272f191e3",
  "BUILD_HELPER_PATHS_SHA256": "530bbdacf660119572b97ba6059a18e7da3cb6a9a0e01bdc26703fad52f45c3a",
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
  "BUILD_TO_PARENT_DIFF_COUNT": "232",
  "CANVAS_VERIFIER_BLOB": "295c7025962caa3c872d55a399e69c0189586e96",
  "CANVAS_DOC_BLOB": "4c5edb2a289092c00eefd790e45d480af8882e1f",
  "ORBIT_VERIFIER_BLOB": "ffdc023b90f5cb33c8591241d4fcfdae894c042e",
  "ORBIT_DOC_BLOB": "e0816efd0a131005221d30b61c85815f15b4c9f5",
  "ORBIT_CONTROLS_BLOB": "0b4cc19433382ba47baa682c47049a60c1f15dce",
  "ORBIT_PARSER_TEMPLATE_BLOB": "1d474302f71bcf845dcc14cbf56e69d4b495fba4",
  "ORBIT_PARSER_TEMPLATE_SHA256": "8d3b5b4b360fff7a1f91bf5230b186c542f2568117d3317c587e10d7d15c42d5",
  "ORBIT_RUNNER_TEMPLATE_SHA256": "bf3b67a3086715ca9e0518107ee7b8d7285ed0d3c5402486afc6039e8d9a9320",
  "ORBIT_REFERENCE_JSON_SHA256": "82aa7baf4e17ef57bd2a1767be7a7a91075780ce55da84ee3ada937c9f750ebd",
  "ORBIT_EXPECTED_FILES_JSON_SHA256": "74aa8549a06390b833376b80b6b80b88b0fb7e7c82a6b07abe2b58f95ae87766",
  "CANVAS_PARSER_SHA256": "689afa550a526a0a5effa4286840acabdd047691042144d03764e1e370addf05",
  "GL2_LATE_VERIFIER_BLOB": "2dee068da24083736a2955975fc24aee8b6e1c03",
  "GL2_LATE_DOC_BLOB": "64cb38453f5dda2294451883b18d67ebfc02442f",
  "GL2_LATE_VERIFIER_SHA256": "d15d482a38915fcd11ac3957c55904d0263194a7151acd56dcef95a9dd3e5ecb",
  "GL2_LATE_ORIGINAL_PARSER_SHA256": "cd22ce58bb501d2ba6c83963ac9a6e4cdc52b7029cdb5803a4d22297064c2138",
  "GL2_LATE_FINAL_PARSER_SHA256": "849c53bba41d14d2561d9331eac00632dd9d48cc68acbac3e9dedddfcd77a211",
  "OFFSCREEN_HELPER_BLOB": "b82596c3e06c47955b5325b92380fa4dfa22c770",
  "OFFSCREEN_VERIFIER_BLOB": "95cd92574cfa545e4c3b5392c73608cbf71e3817",
  "OFFSCREEN_FIXTURE_BLOB": "9130878e997acb93b0a8537f19a794521e4b2e82",
  "OFFSCREEN_HELPER_SHA256": "651f212b0738a560ae4f17eda7a8ff04fd324ed6adb413d84697c4034e8ce6d6",
  "OFFSCREEN_VERIFIER_SHA256": "eba6310271ba4c35d500db23c7feb6c8e977e39e36144535f3754d685e9e1225",
  "OFFSCREEN_FIXTURE_SHA256": "e5feec5929d6e164d61cbe8229013939da4242620950e78f01bb74480531daf5",
  "OFFSCREEN_ADAPTER_CODE_SHA256": "570cdf5104eb2c2a158d83dffeb4ca3a120c97adc22a3d968b15222e800d08c7",
  "OFFSCREEN_RUNTIME_WRAPPER_SHA256": "7887b8708bf8b296adb91f095bc15a328372a61807b75bc6c39793e8f0fc1d7a",
  "OFFSCREEN_RUNTIME_PARSER_SHA256": "99e7f94b727eeb8757fdb6b46b396db4cd998908a52887fd411d7094879e9e3f",
  "OFFSCREEN_FINAL_ENGINE_BLOB": "968f7950e4753c96322593e6b04e1ae0a64d300b",
  "OFFSCREEN_FINAL_REFERENCE_SHA256": "f8bbe9b171fb119c518808c90ea5e58982a41cb0cd59162c0b92d52cdd950597",
  "OFFSCREEN_FINAL_FILES_SHA256": "e88639c2d52323ce450734c63bf0d13f60953492bd81ff9c659669b456628661",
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
  "FINAL_DUAL_REFERENCE_PIN_SHA256": "0aab17c082c7cf32454ff0737cd490123adb70e1a8a83c6421f32dbf527aa4aa",
  "FINAL_DUAL_REFERENCE_JSON": "{\"css\":{\"engineBlob\":\"968f7950e4753c96322593e6b04e1ae0a64d300b\",\"engineSourceBytes\":68479,\"engineSourceSha256\":\"e6f63a63b12069b8f36db59d3830f82e0eb1d3545785b3ca3e3fcdd605ca9ea7\",\"final\":{\"archiveBytes\":4948876,\"archiveSha256\":\"9e89646818cfc176154f9df75863dd8f21bd68958161175456143d3934f63717\",\"artifact\":17813265103,\"assetWasmSha256\":\"576380640aebba194e2e91d8526268d26ec850b5d947a7d40fccf9e93e421905\",\"bindingInputSha256\":\"47ec9dcb6d391851d61045ad5f1c570b7940813def47ac6318d985382c7c4dbf\",\"bindingInputs\":208,\"bindingOutputs\":11,\"bindingSha256\":\"085b32975d3772aed7dd4a85f03a1f1c788c226fc32ee7af1ffe9f58fa2257e0\",\"commit\":\"69b8a755554b7fd90c144fede2c0e7d691866d0d\",\"cpuWasmSha256\":\"577befb04d307b1da0beec97ea13bab7d82e21f66925e2615eed71316f48b389\",\"engineJsSha256\":\"737384f728004f7773343328be99a8cbdd5a570b3e5c2e087a45b086559b9b7a\",\"job\":159798443814,\"npmBytes\":2426319,\"npmMembers\":65,\"npmReportSha256\":\"7ad3ff60fc2a33ea046de2eff1446a620a0ee55936b07541eb49a1cc7988b852\",\"npmSha256\":\"e1f6cc2ad9b1a134519dae8f8243911c184d24f5805e6e9165e471758b20521e\",\"run\":51693804300,\"tree\":\"3890c8cd37ad6c0988068bda9f99a21178ca29c3\"},\"sourceCommit\":\"d55de736fbfe953dd08545937e8ac6243c4eaf86\",\"sourceTree\":\"93c43269c3bad391630c75f351c78b0f9f8d1b44\"},\"gl2\":{\"archiveSha256\":\"9e89646818cfc176154f9df75863dd8f21bd68958161175456143d3934f63717\",\"artifactId\":17813265103,\"bindingInputSha256\":\"47ec9dcb6d391851d61045ad5f1c570b7940813def47ac6318d985382c7c4dbf\",\"bindingInputs\":208,\"bindingOutputs\":11,\"bindingSha256\":\"085b32975d3772aed7dd4a85f03a1f1c788c226fc32ee7af1ffe9f58fa2257e0\",\"buildHelper\":\"79d73e9170681838342026eaca3f111929c739b1\",\"buildSource\":\"d55de736fbfe953dd08545937e8ac6243c4eaf86\",\"commit\":\"69b8a755554b7fd90c144fede2c0e7d691866d0d\",\"cpuWasmSha256\":\"577befb04d307b1da0beec97ea13bab7d82e21f66925e2615eed71316f48b389\",\"freshJob\":159798443814,\"freshRun\":51693804300,\"gpuBlob\":\"40ffb8dccc9ede33c123fb400dec0a1e4957dfe4\",\"gpuJsSha256\":\"e73869b368a5e816083a4bd1094526bed07e0bfca8517dda765980b55777eb76\",\"gpuSourceBytes\":17426,\"gpuSourceSha256\":\"8a71a7664891511868629f46fac1ba2802d5ff8b155e5215a1e834eb48c0c86c\",\"gpuWasmSha256\":\"576380640aebba194e2e91d8526268d26ec850b5d947a7d40fccf9e93e421905\",\"npmBytes\":2426319,\"npmMembers\":65,\"npmReportSha256\":\"7ad3ff60fc2a33ea046de2eff1446a620a0ee55936b07541eb49a1cc7988b852\",\"npmSha256\":\"e1f6cc2ad9b1a134519dae8f8243911c184d24f5805e6e9165e471758b20521e\",\"stampSha256\":\"611bfff8310085a4395ffc43dd6a26fcac78edd76622e6e67fe2924e1c754304\",\"tree\":\"3890c8cd37ad6c0988068bda9f99a21178ca29c3\",\"typesBlob\":\"c4b37b75b269eaaa9974dbce2ddeb2bccfcea948\",\"typesSourceBytes\":29279,\"typesSourceSha256\":\"0d7f68ba8269c3dbe103c504b908f70016ee7a2e20de1eb6386f2d63a31a9a1e\",\"unpackedBytes\":7519416},\"schema\":1}",
  "FINAL_GPU_SOURCE_BLOB": "40ffb8dccc9ede33c123fb400dec0a1e4957dfe4",
  "FINAL_TYPES_SOURCE_BLOB": "c4b37b75b269eaaa9974dbce2ddeb2bccfcea948",
  "R38_LOSS_RESIZE_VERIFIER_BLOB": "2a5dc84f570b2d006e6f7aa8960fc1364850fcf1",
  "R38_LOSS_RESIZE_VERIFIER_SHA256": "a8b46fb4c15200a27510db48da9e266b487533d0cf368c63f51675cb73c72f9a",
  "R38_LOSS_RESIZE_GUARD_BLOB": "bbbd4d040b126d5f4243ca0c17ce62938fa81618",
  "R38_LOSS_RESIZE_GUARD_SHA256": "09881ad474b525eecb1c541452a7b5ce1c48ec50a830f0977d0c1c69a25e7a3a",
  "R38_LOSS_RESIZE_DOC_BLOB": "a0dca00e99bc3dbead9d0e7f2d2c27a0765645cd",
  "R38_LOSS_RESIZE_ADAPTER_SHA256": "1defd423c3e31c7e666dc4e29c6759644370c434e83bccf52cb15f4b9347a6d0",
  "R38_LOSS_RESIZE_REFERENCE_SHA256": "a7c11e42e5dc6a1d37717c7b5e57814efae455ced2f1c30cd5eec0b0593e4838",
  "PLAYWRIGHT_VERSION": "1.62.1",
  "PYTHONDONTWRITEBYTECODE": "1"
}
R34_SHA="d320a96c659aa089795c7d1a40dd49aa52ebf106b497d4de8cefc084b34ccff6"
R35_SHA="708f6dcf6b233cf0d673a43fe46ca8ab0714872215c3ef07f6b1321fb1bb2687"
R37_MANIFEST_SHA="2ddc22c7daced615c3bac2bf86285c764ac4fa4133b5d042e2b664160e118ba8"
RUN="51697336041";HEAD="440879e44ac4ee1492a516c76b75321f3ac5aced";JOB=159810116855;ARTIFACT=17812988779
RAW_BYTES=759186;RAW_SHA="fc33e30498d77fe8c599eae1e89893c37b17b93c7225e7aa1ba31b765726fc7a"
NPM_REPORT_SHA="7ad3ff60fc2a33ea046de2eff1446a620a0ee55936b07541eb49a1cc7988b852"
MANIFEST="d8ccefe74e5568514c964d6848ffaa208f3821415b44e749ccf91bba52d33a06";RAW_FILES=586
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
        names=old.all_names(z,215);mf=old.manifest(z,names)
        need(len(mf)==214 and D(z.read("SHA256SUMS"))==PINS["BUILD_ARCHIVE_MANIFEST_SHA256"]and path_hash(names)==PINS["ARCHIVE_PATHS_SHA256"],"all exact actual fresh manifest/paths")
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
        need(m==expected and len(m)==len(report["files"])==65 and sum(v["bytes"]for v in m.values())==report["unpackedBytes"]==7519416 and path_hash(m)==PINS["NPM_PATHS_SHA256"],"all actual original installed package member pins")
        bind=src["wasm/BUILD_BINDING.json"];b=json.loads(bind)
        need(bind==z.read("wasm/BUILD_BINDING.json")and D(bind)==PINS["BINDING_SHA256"]and b["schema"]=="tria-build-input-binding-v1"and b["kind"]=="web"and b["mode"]=="fresh_build","exact actual new fresh binding")
        need(src["wasm/SOURCES.sha256"]==z.read("wasm/SOURCES.sha256")and D(src["wasm/SOURCES.sha256"])=="611bfff8310085a4395ffc43dd6a26fcac78edd76622e6e67fe2924e1c754304","exact new stamp")
        need(D(canon(b["inputs"]["files"]))==b["inputs"]["sha256"]==PINS["BINDING_INPUT_SHA256"]and len(b["inputs"]["files"])==208 and len(b["outputs"])==11,"exact canonical actual inputs/outputs")
        need(all(n.startswith("packages/tria-web/")and D(src[n.removeprefix("packages/tria-web/")])==h for n,h in b["outputs"].items()),"every actual generated output")
        for n,p in (("tria_wasm_bg.wasm","CPU"),("tria_wasm_gpu_bg.wasm","GPU")):
            v=src["wasm/"+n];need(v==z.read("wasm/"+n)and D(v)==PINS[p+"_WASM_SHA256"]and len(v)==int(PINS[p+"_WASM_BYTES"]),"exact actual module "+n)
        return m,src,report,rb
def run_guard(z,names,lane,guard,receipt):
    with tempfile.TemporaryDirectory(prefix="r38-final-independent-")as temp:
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
    need(D(raw)==PINS["GL2_LATE_FINAL_PARSER_SHA256"],"exact R38 late guard scope-only")
    before=b"Actual final freshly bound installed R38 GL2; exact raw restoration state; no physical hardware or synthetic event claim"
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
def reentrant(z,names,m,src,report,rb):
    pin=z.read("r38-reference-pins.json")
    need(D(pin)==PINS["R38_LOSS_RESIZE_REFERENCE_SHA256"],"exact new full-package canonical reference")
    ref=json.loads(pin)
    need(ref==json.loads(z.read("r36-reference-pins.json"))["gl2"],"same actual full-package reference")
    need(ref["gpuBlob"]==G(src["src/gpu.ts"])==PINS["FINAL_GPU_SOURCE_BLOB"] and ref["gpuSourceSha256"]==m["src/gpu.ts"]["sha256"] and ref["gpuSourceBytes"]==len(src["src/gpu.ts"]) and ref["gpuJsSha256"]==m["dist/gpu.js"]["sha256"],"actual exact corrected GPU source and emitted runtime")
    need(ref["npmReportSha256"]==D(rb)==NPM_REPORT_SHA and ref["unpackedBytes"]==report["unpackedBytes"],"actual exact producer report")
    ad=mod("r38_adapter",PINS["R38_LOSS_RESIZE_ADAPTER_SHA256"],z.read("r38-fresh-reference-adapter.py"))
    ori=z.read("r38-reference-originals/runner.cjs");guard=z.read("r38-reference-originals/guard.py")
    need(D(ori)==PINS["R38_LOSS_RESIZE_VERIFIER_SHA256"] and G(ori)==PINS["R38_LOSS_RESIZE_VERIFIER_BLOB"] and D(guard)==PINS["R38_LOSS_RESIZE_GUARD_SHA256"] and G(guard)==PINS["R38_LOSS_RESIZE_GUARD_BLOB"],"exact original corrected CSS v2 fixture and immutable external guard")
    ar,ag,proof=ad.adapt(ori,guard,pin,PINS["R38_LOSS_RESIZE_REFERENCE_SHA256"])
    need(ar==z.read("r38-reference-adapted/verify-webgpu-reentrant-loss-resize.cjs") and ag==z.read("r38-reference-adapted/verify-webgpu-reentrant-loss-resize-receipt.py") and ad.canonical(proof)==z.read("r38-reference-adapted/receipt.json") and proof["allInverseExact"]is True,"independent exact reversible reference-only copies")
    need(G(z.read("r38-reference-adapted/browser-launch.cjs"))==PINS["LAUNCH_BLOB"] and G(z.read("r38-reference-adapted/studio-gpu-fence.cjs"))==PINS["FENCE_BLOB"],"exact original adjacent launch/fence")
    raw=json.loads(z.read("reentrant-loss-resize/report.json"));need(raw["package"]==raw["packageAfter"]=={"reference":ref,"members":65,"exactAllBytes":True} and raw["pass"]is True and raw["status"]=="REENTRANT_NEWER_RESIZE_RETAINED","actual installed runtime and exact target status")
    r=run_guard(z,names,"reentrant-loss-resize",ag,"reentrant-loss-resize-receipt.json")
    need((r["actualCases"],r["healthyControls"],r["actualIntentionalNativeLosses"],r["actualPngFiles"],r["actualRgbaFiles"],r["actualSceneFiles"])==(3,2,3,18,36,18),"all three actual cases/losses and physical frames")
    need([q["classification"]for q in r["cases"]]==["no_gap_observed","healthy_control","healthy_control"],"strict exact no-gap/controls")
    a,b,c=[q["target"]for q in r["cases"]]
    need(a["callbackEntry"]==[97,65] and a["innerReturn"]==a["outerReturn"]==a["finalDesired"]==a["restoredExtent"]==[81,49] and b["restoredExtent"]==[97,65] and c["restoredExtent"]==[81,49],"newer nested desired viewport retained, independent outer/control")
    for q in r["cases"]:
        need(q["target"]["actualLossBarrier"]is True and q["target"]["controlsPass"]is True and len(q["nativeDevices"])==len(set(q["nativeDevices"]))==3,"actual device identities and true barrier per case")
        need(len(q["rawSha256"])==25 and all(D(z.read("reentrant-loss-resize/"+q["case"]+"/"+n))==s for n,s in q["rawSha256"].items()),"all actual case raw file digests")
    return {"receipt":r,"referenceInverse":proof,"exactGuardReplay":True,"actualNativeCases":3,"actualPng":18,"actualRgba":36,"actualScenes":18}

def comparison(mf,prior_manifest):
    raw=prior_manifest.read_bytes();need(D(raw)==R37_MANIFEST_SHA,"exact archived prior actual R37 final raw manifest")
    prior={n.removeprefix("./"):h for h,n in (l.split("  ",1)for l in raw.decode().splitlines())if n.endswith((".png",".rgba"))}
    now={n:h for n,h in mf.items()if n.endswith((".png",".rgba"))}
    need(len(prior)==303 and len(now)==357 and set(prior)<=set(now),"all prior image paths retained plus new 54 actual raw image files")
    change=[{"name":n,"priorSha256":prior[n],"currentSha256":now[n]}for n in sorted(prior)if prior[n]!=now[n]]
    return {"priorR37ImageFiles":len(prior),"currentR38ImageFiles":len(now),"sameHistoricalSha256":len(prior)-len(change),"changedHistorical":change,"newImageFiles":len(set(now)-set(prior)),
            "qualification":"Diagnostic cross-round hashes only; current independent same-engine semantic and reference controls remain mandatory. No exact raw equality required across legitimate renderer changes. New targeted R38 nested viewport changed by design."}

def audit(a):
    prior=mod("r34_prior",R34_SHA,a.prior_r34.read_bytes());old=mod("r35_prior",R35_SHA,a.prior_r35.read_bytes())
    prior.PINS.update(PINS);prior.RUN=RUN;prior.HEAD=HEAD;old.PINS.update(PINS);old.RUN=RUN;old.HEAD=HEAD;old.OFFSCREEN_WRAPPER_SHA=PINS["OFFSCREEN_RUNTIME_WRAPPER_SHA256"]
    prior.INPUT_KEYS.update({
     "gl2LateVerifierBlob":"GL2_LATE_VERIFIER_BLOB","gl2LateDocBlob":"GL2_LATE_DOC_BLOB","offscreenHelperBlob":"OFFSCREEN_HELPER_BLOB","offscreenVerifierBlob":"OFFSCREEN_VERIFIER_BLOB","offscreenFixtureBlob":"OFFSCREEN_FIXTURE_BLOB","offscreenEngineBlob":"OFFSCREEN_FINAL_ENGINE_BLOB","offscreenReferenceSha256":"OFFSCREEN_FINAL_REFERENCE_SHA256","offscreenMemberPinsSha256":"OFFSCREEN_FINAL_FILES_SHA256",
     "fixedOptionsVerifierBlob":"FIXED_OPTIONS_VERIFIER_BLOB","fixedOptionsDocBlob":"FIXED_OPTIONS_DOC_BLOB","fixedOptionsGuardSha256":"FIXED_OPTIONS_GUARD_SHA256","cssContentVerifierBlob":"CSS_CONTENT_VERIFIER_BLOB","cssContentFixtureBlob":"CSS_CONTENT_FIXTURE_BLOB","cssContentDocBlob":"CSS_CONTENT_DOC_BLOB","cssContentGuardSha256":"CSS_CONTENT_GUARD_SHA256","dualReferencePinSha256":"FINAL_DUAL_REFERENCE_PIN_SHA256","dualReferenceAdapterSha256":"FINAL_DUAL_REFERENCE_ADAPTER_SHA256","gpuSourceBlob":"FINAL_GPU_SOURCE_BLOB","typesSourceBlob":"FINAL_TYPES_SOURCE_BLOB","buildEvidenceCommit":"BUILD_EVIDENCE_COMMIT","buildEvidenceTree":"BUILD_EVIDENCE_TREE","buildEvidenceDiffSha256":"BUILD_EVIDENCE_DIFF_SHA256","r38LossResizeVerifierBlob":"R38_LOSS_RESIZE_VERIFIER_BLOB","r38LossResizeGuardBlob":"R38_LOSS_RESIZE_GUARD_BLOB","r38LossResizeDocBlob":"R38_LOSS_RESIZE_DOC_BLOB","r38LossResizeVerifierSha256":"R38_LOSS_RESIZE_VERIFIER_SHA256","r38LossResizeGuardSha256":"R38_LOSS_RESIZE_GUARD_SHA256","r38LossResizeAdapterSha256":"R38_LOSS_RESIZE_ADAPTER_SHA256","r38LossResizeReferenceSha256":"R38_LOSS_RESIZE_REFERENCE_SHA256"})
    raw=a.archive.read_bytes();need(len(raw)==RAW_BYTES and D(raw)==RAW_SHA,"actual final original whole ZIP")
    m,src,report,rb=package(a.fresh,old)
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names=old.all_names(z,RAW_FILES);mf=old.manifest(z,names);need(len(mf)==RAW_FILES-1 and D(z.read("SHA256SUMS"))==MANIFEST,"all exact actual raw manifest")
        result={"artifactId":ARTIFACT,"run":RUN,"job":JOB,"artifactBytes":len(raw),"artifactSha256":D(raw),"zipFiles":len(names),"manifestRows":len(mf),"manifestSha256":D(z.read("SHA256SUMS")),"input":prior.check_input(z,a.fresh)}
        epaths=z.read("build-to-evidence-paths.txt")
        need(epaths.count(b"\n")==13 and len(epaths)==902 and D(epaths)==PINS["BUILD_EVIDENCE_DIFF_SHA256"] and all(q.startswith(b"A\tdocs/evidence/")for q in epaths.splitlines()),"exact evidence-only lineage paths")
        whole=z.read("build-to-bound-parent-paths.txt")
        need(whole.count(b"\n")==232 and len(whole)==16553 and D(whole)==PINS["BUILD_TO_PARENT_DIFF_SHA256"],"exact entire fresh-to-promotion lineage")
        need(z.read("bound-metadata-paths.txt")==b"M\tBUNDLE.json\nM\tCHANGELOG.md\nM\tSHA256SUMS\n","exact final metadata-only paths")
        result["lineage"]={"source":PINS["BUILD_SOURCE_COMMIT"],"evidence":PINS["BUILD_EVIDENCE_COMMIT"],"promotion":PINS["BOUND_PARENT_COMMIT"],"final":PINS["BOUND_COMMIT"],"intermediatePaths":13,"wholePaths":232,"exact":True}
        joined=json.loads(z.read("replay-receipt.json"));prior.check_id(joined)
        need(joined["pass"]is True and joined["verifiedInstalledMembersAfterAllLanes"]==65 and joined["inputReceiptSha256"]==D(z.read("input-receipt.json"))and all(v=="success"for v in joined["outcomes"].values())and len(joined["outcomes"])==21,"all actual final outcomes and installed rehash")
        need(joined["expectedVisibleStages"]==98 and joined["expectedRawRgbaFiles"]==259 and joined["dualReferenceInverseVerified"]is True and len(joined["receipts"])==11,"strict final all14/eleven independent receipts")
        need(z.read("workflow.txt").decode().splitlines()[:4]==["workflow_head="+HEAD,"workflow_run="+RUN,"workflow_attempt=1","workflow_ref=refs/heads/hezarfen/r38-final-browser-replay"],"exact actual sole workflow")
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
        result["reentrantLossResize"]=reentrant(z,names,m,src,report,rb)
        for key in ("gl2-late","offscreen-worker","fixed-options","css-content-box","reentrant-loss-resize"):
            need(joined["receipts"][key]["sha256"]==D(z.read(key+"-receipt.json"))and joined["receipts"][key]["pass"]is True,"exact joined strict raw receipt "+key)
        pngs=[prior.orphan(z,n,names)for n in sorted(names)if n.endswith(".png")]
        need(len(pngs)==98 and all(q.get("archivedGpuRgbaEqual")is True for q in pngs),"all 98 actual PNG fully physically decoded match native RGBA")
        need(len([n for n in names if n.endswith(".rgba")])==259,"all 259 raw RGBA preserved")
        result["allActualPngs"]=pngs;result["pngDecodeExactCount"]=98;result["rawRgbaFiles"]=259
        result["comparison"]=comparison(mf,a.prior_manifest)
        result["pass"]=True;result["qualification"]="Actual final R38 freshly bound installed software browser gates; native WebGPU/WebGL2 selected in their lanes, including three intentional real WebGPU losses; worker CSS/Offscreen CPU path separately. No physical GPU, broad parity, performance or BFCache claim."
        return result
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("archive","fresh","prior_r34","prior_r35","prior_manifest"):p.add_argument(n,type=Path)
    try:print(json.dumps(audit(p.parse_args()),indent=2))
    except Exception as ex:print(json.dumps({"pass":False,"error":str(ex)or type(ex).__name__},indent=2));sys.exit(1)
