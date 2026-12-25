#!/usr/bin/env python3
"""Independent final R39 actual raw browser replay audit.
Uses pinned original R34/R35 independent audit functions, independently
reconstructs complete fresh ZIP/tar provenance, replays the exact original late/dual guards plus R38 reentrant and R39 first-lost render native guards
and scope-only old guard. No browser, Tria imports, renderer or rebuild.
"""
import argparse,hashlib,io,json,re,sys,tarfile,tempfile,zipfile,subprocess,types
from pathlib import Path,PurePosixPath
D=lambda b:hashlib.sha256(b).hexdigest()
G=lambda b:hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
PINS={
  "ARCHIVE_FILE_COUNT": "227",
  "ARCHIVE_MANIFEST_COUNT": "226",
  "ARCHIVE_PATHS_SHA256": "c7fb3ad2abb9f1f378569d13e2229d884a3071aa60470aae826de4aa16f858e3",
  "BINDING_INPUT_COUNT": "208",
  "BINDING_INPUT_SHA256": "acab25971ba495884e6113e27c6d2a209d420861bf252f2f75e8dfa752c6d10c",
  "BINDING_OUTPUT_COUNT": "11",
  "BINDING_SHA256": "33b2e64ab255a4f1cfddc446cc244ddb567593a18fa52658729fbf1cda78c092",
  "BOUNDARY_CODE_SHA256": "004b90c8a15bb23886f6df59f4e5d46c32d94a9e5db0bda1a8c243849290c0b6",
  "BOUND_COMMIT": "1f5a977e8ba2483683a30eb0477fcaf36140da16",
  "BOUND_PARENT_COMMIT": "e32c037798b0e2e6f2d3aa1afeba1c26ad7bd4fa",
  "BOUND_PARENT_TREE": "c977c5472c0c071a608329964817a158eb6db283",
  "BOUND_TREE": "66008101d278b87d60c81bd4cd431864d75f2cb4",
  "BUILD_ARCHIVE_MANIFEST_SHA256": "a9d5037297bef06b69b28b9c834ca2b9c48931da275d38d10e4ea20543f3b2e3",
  "BUILD_ARTIFACT_BYTES": "4969057",
  "BUILD_ARTIFACT_ID": "17816762699",
  "BUILD_ARTIFACT_NAME": "tria-r39-clippy-first-fresh-web",
  "BUILD_ARTIFACT_SHA256": "59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d",
  "BUILD_EVIDENCE_V2_COMMIT": "910e465cb315269c0bf6bd70ae0a727019e45aa4",
  "BUILD_EVIDENCE_V2_DIFF_COUNT": "16",
  "BUILD_EVIDENCE_V2_DIFF_SHA256": "04843bdd3ef9259aec096c90c1462f1ce1985f88787535299d000f56c9a6bae7",
  "BUILD_EVIDENCE_V2_TREE": "3edfa3f24b78db69cdc6486719829217dc9715c5",
  "BUILD_EVIDENCE_V3_COMMIT": "413bbdf9a741e5b8bf64ca1c014c100f933ca650",
  "BUILD_EVIDENCE_V3_DIFF_COUNT": "6",
  "BUILD_EVIDENCE_V3_DIFF_SHA256": "43566a9055b6af1cca1072b62358297fe6ebd88f22c2cca98de97e7d96151ec0",
  "BUILD_EVIDENCE_V3_TREE": "9e81df75210914a0ceea9e7391b7ec2282620560",
  "BUILD_HELPER_PATHS_SHA256": "b89d94e6164bc9a8ee25330b3930c0aba7fbdb2a46701c128ea8533bca046008",
  "BUILD_HELPER_TREE": "196aeb786fc6dcc491025e85399e47ec02269450",
  "BUILD_JOB_ID": "159831301524",
  "BUILD_RUN_ATTEMPT": "1",
  "BUILD_RUN_CONCLUSION": "success",
  "BUILD_RUN_HEAD": "d1b3d5ac2f95aa2b04ffbba5c185bc3d7886f723",
  "BUILD_RUN_ID": "51703811442",
  "BUILD_SOURCE_COMMIT": "04ffe8631f285cbea4fd8d1aba6966dad6e6412f",
  "BUILD_SOURCE_TREE": "4acee80649a232c4eacc0783bcbe9b39323d15ea",
  "BUILD_TO_PARENT_DIFF_COUNT": "254",
  "BUILD_TO_PARENT_DIFF_SHA256": "5fe4c367117cc8428cff6ef610c3a8bd658ae16bfcbfd8ee344c466b9f8452ff",
  "CANVAS_DOC_BLOB": "4c5edb2a289092c00eefd790e45d480af8882e1f",
  "CANVAS_PARSER_SHA256": "689afa550a526a0a5effa4286840acabdd047691042144d03764e1e370addf05",
  "CANVAS_VERIFIER_BLOB": "295c7025962caa3c872d55a399e69c0189586e96",
  "CPU_WASM_BYTES": "1538838",
  "CPU_WASM_SHA256": "53558547f5fa7703bd9942abb3492cd430c6f990449b13bf9817e9187556185c",
  "CSS_CONTENT_DOC_BLOB": "d079af393306eef2a9f7cc2a15e537c8b18d34d2",
  "CSS_CONTENT_FIXTURE_BLOB": "3f1a9289dd55cb27a645ece5b581516b7d7fb345",
  "CSS_CONTENT_FIXTURE_SHA256": "c3a43788fb89ed99aecba1d6e9f29ccb1a72bb22fd97630045b4452ba66743ef",
  "CSS_CONTENT_GUARD_SHA256": "d9c1baf6ec45492127a4ae9e2135a18eaf367e7c6551e044a66da1bb1e648c5c",
  "CSS_CONTENT_VERIFIER_BLOB": "1b545f5dbb305c3103653687d3dcf2bacd668bbe",
  "CSS_CONTENT_VERIFIER_SHA256": "ddb6d169ed8c98f2a9d42af114fc385fc46f3b82974f7a36996c61a45bf07bcf",
  "FENCE_BLOB": "a892ff92195d409f054048dc991d1744ae55b5f5",
  "FINAL_DUAL_REFERENCE_ADAPTER_SHA256": "6d06c32f98d4c976fe644692ec766d4a7201b1a81ee36c7faf8b870986938ddd",
  "FINAL_DUAL_REFERENCE_JSON": "{\"css\":{\"engineBlob\":\"968f7950e4753c96322593e6b04e1ae0a64d300b\",\"engineSourceBytes\":68479,\"engineSourceSha256\":\"e6f63a63b12069b8f36db59d3830f82e0eb1d3545785b3ca3e3fcdd605ca9ea7\",\"final\":{\"archiveBytes\":4969057,\"archiveSha256\":\"59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d\",\"artifact\":17816762699,\"assetWasmSha256\":\"b8ddec1339a747f54088311d371a25c4be2164aa0336ed753f850efa398fa5ee\",\"bindingInputSha256\":\"acab25971ba495884e6113e27c6d2a209d420861bf252f2f75e8dfa752c6d10c\",\"bindingInputs\":208,\"bindingOutputs\":11,\"bindingSha256\":\"33b2e64ab255a4f1cfddc446cc244ddb567593a18fa52658729fbf1cda78c092\",\"commit\":\"1f5a977e8ba2483683a30eb0477fcaf36140da16\",\"cpuWasmSha256\":\"53558547f5fa7703bd9942abb3492cd430c6f990449b13bf9817e9187556185c\",\"engineJsSha256\":\"737384f728004f7773343328be99a8cbdd5a570b3e5c2e087a45b086559b9b7a\",\"job\":159831301524,\"npmBytes\":2426951,\"npmMembers\":65,\"npmReportSha256\":\"b2eb234194b975df7cbbc8670175408045f4b5dd3dff0e6605d1692e0e755655\",\"npmSha256\":\"9ad289284523729e57b30fb07013977c1c0d55e1a532ce80170411d36e75b7e7\",\"run\":51703811442,\"tree\":\"66008101d278b87d60c81bd4cd431864d75f2cb4\"},\"sourceCommit\":\"04ffe8631f285cbea4fd8d1aba6966dad6e6412f\",\"sourceTree\":\"4acee80649a232c4eacc0783bcbe9b39323d15ea\"},\"gl2\":{\"archiveSha256\":\"59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d\",\"artifactId\":17816762699,\"bindingInputSha256\":\"acab25971ba495884e6113e27c6d2a209d420861bf252f2f75e8dfa752c6d10c\",\"bindingInputs\":208,\"bindingOutputs\":11,\"bindingSha256\":\"33b2e64ab255a4f1cfddc446cc244ddb567593a18fa52658729fbf1cda78c092\",\"buildHelper\":\"d1b3d5ac2f95aa2b04ffbba5c185bc3d7886f723\",\"buildSource\":\"04ffe8631f285cbea4fd8d1aba6966dad6e6412f\",\"commit\":\"1f5a977e8ba2483683a30eb0477fcaf36140da16\",\"cpuWasmSha256\":\"53558547f5fa7703bd9942abb3492cd430c6f990449b13bf9817e9187556185c\",\"freshJob\":159831301524,\"freshRun\":51703811442,\"gpuBlob\":\"40ffb8dccc9ede33c123fb400dec0a1e4957dfe4\",\"gpuJsSha256\":\"e73869b368a5e816083a4bd1094526bed07e0bfca8517dda765980b55777eb76\",\"gpuSourceBytes\":17426,\"gpuSourceSha256\":\"8a71a7664891511868629f46fac1ba2802d5ff8b155e5215a1e834eb48c0c86c\",\"gpuWasmSha256\":\"b8ddec1339a747f54088311d371a25c4be2164aa0336ed753f850efa398fa5ee\",\"npmBytes\":2426951,\"npmMembers\":65,\"npmReportSha256\":\"b2eb234194b975df7cbbc8670175408045f4b5dd3dff0e6605d1692e0e755655\",\"npmSha256\":\"9ad289284523729e57b30fb07013977c1c0d55e1a532ce80170411d36e75b7e7\",\"stampSha256\":\"f6807eceb8d997250f321e62255912bf668a025d7ee7d009394688734a7bbf1f\",\"tree\":\"66008101d278b87d60c81bd4cd431864d75f2cb4\",\"typesBlob\":\"bccc6bd6b011e13f48655e0a6fc29bfa6512ea6c\",\"typesSourceBytes\":29543,\"typesSourceSha256\":\"156194b27f7561f554c2adfe45afcf4d8ff39e1cde2b16c56ee7014d967e6e13\",\"unpackedBytes\":7522214},\"schema\":1}",
  "FINAL_DUAL_REFERENCE_PIN_SHA256": "f10601aaa066845ece9e00be41cbbdb9348afaf896d444209949651308492b9b",
  "FINAL_GPU_SOURCE_BLOB": "40ffb8dccc9ede33c123fb400dec0a1e4957dfe4",
  "FINAL_TYPES_SOURCE_BLOB": "bccc6bd6b011e13f48655e0a6fc29bfa6512ea6c",
  "FIRST_RESIZE_DOC_BLOB": "e32a64502fb97098651942e8b79b054c5b31c0d0",
  "FIRST_RESIZE_VERIFIER_BLOB": "7752648b36b6f347d4ab74e36cba3124d82c5935",
  "FIXED_OPTIONS_DOC_BLOB": "2b226a3f70cd663c22858a0be86d4f3fef2bd6b3",
  "FIXED_OPTIONS_GUARD_SHA256": "6f8f28bebafb5f8618be2a4fe2f739b0c45f10b167ea85771e0d011efa376786",
  "FIXED_OPTIONS_VERIFIER_BLOB": "198f08ab2af86acd98962a5ac2ee014954ae170a",
  "FIXED_OPTIONS_VERIFIER_SHA256": "2431da9f81e05edc92c51b64715fa4b3135dee85f8e36f4ecf4e690762220675",
  "GL2_LATE_DOC_BLOB": "64cb38453f5dda2294451883b18d67ebfc02442f",
  "GL2_LATE_FINAL_PARSER_SHA256": "41242ec838c5966aceaf9d3305d7302532ba6073b4e9f7f7cccc345e7c2f204a",
  "GL2_LATE_ORIGINAL_PARSER_SHA256": "cd22ce58bb501d2ba6c83963ac9a6e4cdc52b7029cdb5803a4d22297064c2138",
  "GL2_LATE_VERIFIER_BLOB": "2dee068da24083736a2955975fc24aee8b6e1c03",
  "GL2_LATE_VERIFIER_SHA256": "d15d482a38915fcd11ac3957c55904d0263194a7151acd56dcef95a9dd3e5ecb",
  "GPU_WASM_BYTES": "4697673",
  "GPU_WASM_SHA256": "b8ddec1339a747f54088311d371a25c4be2164aa0336ed753f850efa398fa5ee",
  "INHERITED_BINDING_INPUT_SHA256": "47ec9dcb6d391851d61045ad5f1c570b7940813def47ac6318d985382c7c4dbf",
  "LAUNCH_BLOB": "950dd5063f6c077b1ed0f212f87172bb787b96be",
  "NPM_ARCHIVE_BYTES": "2426951",
  "NPM_ARCHIVE_SHA256": "9ad289284523729e57b30fb07013977c1c0d55e1a532ce80170411d36e75b7e7",
  "NPM_FILE_COUNT": "65",
  "NPM_PATHS_SHA256": "5419a75fa8b79c8128ddb4a2b24861e96e252daaa9553458c73ef41497a2cfe0",
  "OFFSCREEN_ADAPTER_CODE_SHA256": "570cdf5104eb2c2a158d83dffeb4ca3a120c97adc22a3d968b15222e800d08c7",
  "OFFSCREEN_FINAL_ENGINE_BLOB": "968f7950e4753c96322593e6b04e1ae0a64d300b",
  "OFFSCREEN_FINAL_FILES_SHA256": "0e98bf427dd5620c5e05bba70fdaaf8026ea706d88e9f1c5553df17d8236fe94",
  "OFFSCREEN_FINAL_REFERENCE_SHA256": "ce2302ced8d039407b17a8f512d59533bc5b704f51d8554ffe47be6e91ce6670",
  "OFFSCREEN_FIXTURE_BLOB": "9130878e997acb93b0a8537f19a794521e4b2e82",
  "OFFSCREEN_FIXTURE_SHA256": "e5feec5929d6e164d61cbe8229013939da4242620950e78f01bb74480531daf5",
  "OFFSCREEN_HELPER_BLOB": "b82596c3e06c47955b5325b92380fa4dfa22c770",
  "OFFSCREEN_HELPER_SHA256": "651f212b0738a560ae4f17eda7a8ff04fd324ed6adb413d84697c4034e8ce6d6",
  "OFFSCREEN_RUNTIME_PARSER_SHA256": "99e7f94b727eeb8757fdb6b46b396db4cd998908a52887fd411d7094879e9e3f",
  "OFFSCREEN_RUNTIME_WRAPPER_SHA256": "e7272c6da5359c5fe53d84d8b4744f8b655cf600c75f9112ca41eeac4ca00abe",
  "OFFSCREEN_VERIFIER_BLOB": "95cd92574cfa545e4c3b5392c73608cbf71e3817",
  "OFFSCREEN_VERIFIER_SHA256": "eba6310271ba4c35d500db23c7feb6c8e977e39e36144535f3754d685e9e1225",
  "ORBIT_CONTROLS_BLOB": "0b4cc19433382ba47baa682c47049a60c1f15dce",
  "ORBIT_DOC_BLOB": "e0816efd0a131005221d30b61c85815f15b4c9f5",
  "ORBIT_EXPECTED_FILES_JSON_SHA256": "2f027d0fab99f312ae647b607c5546da34f5e5325abf6081b0390dc7065d5aca",
  "ORBIT_PARSER_TEMPLATE_BLOB": "1d474302f71bcf845dcc14cbf56e69d4b495fba4",
  "ORBIT_PARSER_TEMPLATE_SHA256": "8d3b5b4b360fff7a1f91bf5230b186c542f2568117d3317c587e10d7d15c42d5",
  "ORBIT_REFERENCE_JSON_SHA256": "6b766f2dc4860c0083631c28f5755145a6b3fb45460913ea18578aba12c8f877",
  "ORBIT_RUNNER_TEMPLATE_SHA256": "bf3b67a3086715ca9e0518107ee7b8d7285ed0d3c5402486afc6039e8d9a9320",
  "ORBIT_VERIFIER_BLOB": "ffdc023b90f5cb33c8591241d4fcfdae894c042e",
  "PACKAGE_VERSION": "1.0.0",
  "PLAYWRIGHT_VERSION": "1.62.1",
  "PYTHONDONTWRITEBYTECODE": "1",
  "R38_LOSS_RESIZE_ADAPTER_SHA256": "1defd423c3e31c7e666dc4e29c6759644370c434e83bccf52cb15f4b9347a6d0",
  "R38_LOSS_RESIZE_DOC_BLOB": "a0dca00e99bc3dbead9d0e7f2d2c27a0765645cd",
  "R38_LOSS_RESIZE_GUARD_BLOB": "bbbd4d040b126d5f4243ca0c17ce62938fa81618",
  "R38_LOSS_RESIZE_GUARD_SHA256": "09881ad474b525eecb1c541452a7b5ce1c48ec50a830f0977d0c1c69a25e7a3a",
  "R38_LOSS_RESIZE_REFERENCE_SHA256": "e5193c41b3ea52cda9908d7f95adcf7983618738b3076256b3a53ce52f743e17",
  "R38_LOSS_RESIZE_VERIFIER_BLOB": "2a5dc84f570b2d006e6f7aa8960fc1364850fcf1",
  "R38_LOSS_RESIZE_VERIFIER_SHA256": "a8b46fb4c15200a27510db48da9e266b487533d0cf368c63f51675cb73c72f9a",
  "R39_LOST_RENDER_ADAPTER_SHA256": "fa4ccd952e5c67444efa57940f8742fd2238796553fd57f3713370175256fd9e",
  "R39_LOST_RENDER_DOC_BLOB": "e4f1ace9af59850a71a7e06d1696bf1a8536b33a",
  "R39_LOST_RENDER_GUARD_BLOB": "4eb52ec4aff569c3e91d44bdbb36115837220488",
  "R39_LOST_RENDER_GUARD_SHA256": "148390f6ea04db3123f2ac5d9370e361811f47162796514f7aa86cc6850badfa",
  "R39_LOST_RENDER_REFERENCE_SHA256": "06bc8fc08de800892a87a9e8187718d14f8b9046937cf19d93ffa1455aa4d867",
  "R39_LOST_RENDER_VERIFIER_BLOB": "fc346da0bd6f4760417a0da17982965b3ce68c95",
  "R39_LOST_RENDER_VERIFIER_SHA256": "5a3db8a990e7efe3f5c05462dbfdb9b27b04e2f694eb6ca61614741ae335ca0b",
  "R39_WASM_GPU_SOURCE_SHA256": "a47c024f2ebe24e69d2d2b57a67e2377c136e43be4e6c1d1589278d7bed4aa2e",
  "R39_WGPU_GPU_SOURCE_SHA256": "0ddfa178b301a237cbce210af3b3c727cfcb21101820ac4e467571e06eb38977",
  "RECOVERY_DOC_BLOB": "dcda5565248ba386f021aada01be5179b4d72d11",
  "RECOVERY_VERIFIER_BLOB": "84bde0d26a346cc32abdd9dfe85edadfa0b9dc44",
  "SCOPED_R35_CORRECTED_ARTIFACT_ID": "17801586026",
  "TYPESCRIPT_VERSION": "Version 6.0.2",
  "VERIFIER_BLOB": "1330bfbfd892afe07404536c1841d5201a816094",
  "WORKER_DOC_BLOB": "25641cdd5a197fcaa6c4da775a3ef2297cc7c960",
  "WORKER_FIXTURE_BLOB": "a860678b160bd1ff0b0628dc7158d32d92758263",
  "WORKER_PRIOR_RGBA_SHA256": "7659e2e535150b1e922c10f0e4196b3b94a6fa14b8aed80734c53f6c7ae95738",
  "WORKER_SUCCESS_RGBA_SHA256": "5badc93b1f68aa4e5aec704b7840955677df535e3cb5fd618a7d7ad3af7dd62f",
  "WORKER_VERIFIER_BLOB": "b17041fb51dc786cccb43de3551c221c3aeb47e6"
}
R34_SHA="d320a96c659aa089795c7d1a40dd49aa52ebf106b497d4de8cefc084b34ccff6"
R35_SHA="708f6dcf6b233cf0d673a43fe46ca8ab0714872215c3ef07f6b1321fb1bb2687"
R38_MANIFEST_SHA="d8ccefe74e5568514c964d6848ffaa208f3821415b44e749ccf91bba52d33a06"
RUN="51706615901";HEAD="2e0db2e724ae91fb29a4338c055183f6deb896db";JOB=159840433696;ARTIFACT=17816609035
RAW_BYTES=895098;RAW_SHA="67257e159c80a3aab4e9c9a25a411f32f9b5224e0bef011bcc8ee16a7a6307e0"
NPM_REPORT_SHA="b2eb234194b975df7cbbc8670175408045f4b5dd3dff0e6605d1692e0e755655"
MANIFEST="801c762cdbf0de42ab39d3d5245c5b827903787d553b3c3a9bc71a58ea6a9729";RAW_FILES=671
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
        names=old.all_names(z,227);mf=old.manifest(z,names)
        need(len(mf)==226 and D(z.read("SHA256SUMS"))==PINS["BUILD_ARCHIVE_MANIFEST_SHA256"]and path_hash(names)==PINS["ARCHIVE_PATHS_SHA256"],"all exact actual fresh manifest/paths")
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
        need(m==expected and len(m)==len(report["files"])==65 and sum(v["bytes"]for v in m.values())==report["unpackedBytes"]==7522214 and path_hash(m)==PINS["NPM_PATHS_SHA256"],"all actual original installed package member pins")
        bind=src["wasm/BUILD_BINDING.json"];b=json.loads(bind)
        need(bind==z.read("wasm/BUILD_BINDING.json")and D(bind)==PINS["BINDING_SHA256"]and b["schema"]=="tria-build-input-binding-v1"and b["kind"]=="web"and b["mode"]=="fresh_build","exact actual new fresh binding")
        need(src["wasm/SOURCES.sha256"]==z.read("wasm/SOURCES.sha256")and D(src["wasm/SOURCES.sha256"])=="f6807eceb8d997250f321e62255912bf668a025d7ee7d009394688734a7bbf1f","exact new stamp")
        need(D(canon(b["inputs"]["files"]))==b["inputs"]["sha256"]==PINS["BINDING_INPUT_SHA256"]and len(b["inputs"]["files"])==208 and len(b["outputs"])==11,"exact canonical actual inputs/outputs")
        need(all(n.startswith("packages/tria-web/")and D(src[n.removeprefix("packages/tria-web/")])==h for n,h in b["outputs"].items()),"every actual generated output")
        for n,p in (("tria_wasm_bg.wasm","CPU"),("tria_wasm_gpu_bg.wasm","GPU")):
            v=src["wasm/"+n];need(v==z.read("wasm/"+n)and D(v)==PINS[p+"_WASM_SHA256"]and len(v)==int(PINS[p+"_WASM_BYTES"]),"exact actual module "+n)
        return m,src,report,rb
def run_guard(z,names,lane,guard,receipt):
    with tempfile.TemporaryDirectory(prefix="r39-final-independent-")as temp:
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
    need(D(raw)==PINS["GL2_LATE_FINAL_PARSER_SHA256"],"exact R39 late guard scope-only")
    before=b"Actual final freshly bound installed R39 GL2; exact raw restoration state; no physical hardware or synthetic event claim"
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
    need(D(ori)==PINS["R38_LOSS_RESIZE_VERIFIER_SHA256"] and G(ori)==PINS["R38_LOSS_RESIZE_VERIFIER_BLOB"] and D(guard)==PINS["R38_LOSS_RESIZE_GUARD_SHA256"] and G(guard)==PINS["R38_LOSS_RESIZE_GUARD_BLOB"],"exact original R38 fixed fixture and immutable external guard")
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

def first_lost(z,names,m,src,report,rb):
    pin=z.read("r39-reference-pins.json");need(D(pin)==PINS["R39_LOST_RENDER_REFERENCE_SHA256"],"exact final R39 full-package reference pin")
    ref=json.loads(pin);need(canon(ref,True)==pin,"canonical exact reference")
    need({k:v for k,v in ref.items()if k!="sourceInputs"}==json.loads(z.read("r36-reference-pins.json"))["gl2"],"same independently audited whole package reference")
    b=json.loads(src["wasm/BUILD_BINDING.json"]);native={"crates/tria-wasm/src/gpu.rs":PINS["R39_WASM_GPU_SOURCE_SHA256"],"crates/tria-wgpu/src/gpu.rs":PINS["R39_WGPU_GPU_SOURCE_SHA256"],"crates/tria-wasm/src/lib.rs":"80daaba175cf8c5b51ab63031e428115aa4cef35bb8de85ac6b261bd50a3cb12","crates/tria-wgpu/src/presenter.rs":"ff6de6c15d4f614d6a7d3c7bc9b9b07562a65a2c00cfb04524a77967a9f708bd"}
    need(ref["sourceInputs"]==native and all(b["inputs"]["files"][n]==h for n,h in native.items()),"exact corrected native inputs bound to actual fresh modules")
    need(ref["npmReportSha256"]==D(rb)==NPM_REPORT_SHA and ref["unpackedBytes"]==report["unpackedBytes"],"exact actual new fresh report")
    ad=mod("r39_adapter",PINS["R39_LOST_RENDER_ADAPTER_SHA256"],z.read("r39-fresh-reference-adapter.py"))
    ori=z.read("r39-reference-originals/runner.cjs");guard=z.read("r39-reference-originals/guard.py")
    need(D(ori)==PINS["R39_LOST_RENDER_VERIFIER_SHA256"] and G(ori)==PINS["R39_LOST_RENDER_VERIFIER_BLOB"] and D(guard)==PINS["R39_LOST_RENDER_GUARD_SHA256"] and G(guard)==PINS["R39_LOST_RENDER_GUARD_BLOB"],"exact original R39 test fixture and external guard")
    ar,ag,proof=ad.adapt(ori,guard,pin,D(pin))
    need(ar==z.read("r39-reference-adapted/verify-webgpu-first-lost-render-viewport.cjs")and ag==z.read("r39-reference-adapted/verify-webgpu-first-lost-render-viewport-receipt.py")and ad.canon(proof)==z.read("r39-reference-adapted/receipt.json")and proof["allInverseExact"]is True,"exact independent R39 original runner/guard inverse")
    need(G(z.read("r39-reference-adapted/browser-launch.cjs"))==PINS["LAUNCH_BLOB"]and G(z.read("r39-reference-adapted/studio-gpu-fence.cjs"))==PINS["FENCE_BLOB"],"exact launch and actual device diagnostic dependency")
    result={}
    for backend,count,healthy,cs,case_names in [("webgpu",2,1,["no_gap_observed","healthy_control"],["cross-size","same-size"]),("webgl2",1,1,["healthy_control"],["cross-size"])]:
        lane="first-lost-render-"+backend;receipt=lane+"-receipt.json"
        raw=json.loads(z.read(lane+"/report.json"));want="LOST_RENDER_PRESERVED_VIEWPORT"if backend=="webgpu"else"GL2_ACTUAL_LOST_RENDER_PRESERVED"
        need(raw["package"]==raw["packageAfter"]=={"reference":ref,"members":65,"exactAllBytes":True}and raw["backend"]==backend and raw["pass"]is True and raw["status"]==want,"actual real forced operation preserved independent viewport")
        with tempfile.TemporaryDirectory(prefix="r39-first-lost-render-independent-")as td:
            p=Path(td)
            for n in names:
                if n.startswith(lane+"/")or n in (lane+"-exit.txt",lane+".log"):
                    f=p/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(z.read(n))
            script=p/"guard.py";script.write_bytes(ag);out=p/"receipt.json"
            r=subprocess.run([sys.executable,"-B",str(script),backend,str(p/lane),str(p/(lane+"-exit.txt")),str(p/(lane+".log")),str(out)],capture_output=True,text=True)
            need(r.returncode==0 and out.read_bytes()==z.read(receipt),"independent exact full native raw classifier replay "+backend)
        r=json.loads(z.read(receipt));need((r["classificationVerified"],r["classification"],r["targetPass"],r["originalExit"])==(True,cs[0],True,0),"strict exact genuine no-harm "+backend)
        need((r["actualCases"],r["healthyControls"],r["actualIntentionalNativeLosses"],r["actualPngFiles"],r["actualRgbaFiles"],r["actualSceneFiles"])==(count,healthy,count,3*count,10*count,7*count),"actual per-backend native losses and raw counts")
        need([q["case"]for q in r["cases"]]==case_names and [q["classification"]for q in r["cases"]]==cs,"exact complete cases and healthy controls")
        for q in r["cases"]:
            t=q["target"]
            need(t["controlsPass"]is True and t["actualLossBarrier"]is True and t["before"]==t["after"]and t["beforeCpu"]==t["afterCpu"] and t["before"]["frame"]==1 and t["error"]["name"]=="TriaGpuError"and t["error"]["code"]=="device_lost","actual typed loss, zero engine mutation, frame unchanged")
            need(t["before"]["size"]==([97,65]if q["case"]=="same-size"else [81,49])and t["reference"]["size"]==[97,65] and (t["beforeCpu"]==t["referenceCpu"])==(q["case"]=="same-size"),"cross-size actual preserved versus distinct reference")
            need(len(q["rawSha256"])==21 and all(D(z.read(lane+"/"+q["case"]+"/"+n))==sha for n,sha in q["rawSha256"].items()),"all case raw exact SHA")
            if backend=="webgpu":need(len(q["nativeDevices"])==len(set(q["nativeDevices"]))==2 and not q["nativeEvents"],"distinct real replacement WebGPU device")
            else:need(q["nativeDevices"]==[]and [x["type"]for x in q["nativeEvents"]]==["webglcontextlost","webglcontextrestored"]and all(x["isTrusted"]is True for x in q["nativeEvents"]),"genuine GL2 same-task loss and context return")
        result[backend]={"receipt":r,"receiptSha256":D(z.read(receipt)),"exactGuardReplay":True}
    return {"referenceInverse":proof,"backends":result,"actualNativeCases":3,"actualPng":9,"actualRgba":30,"actualScenes":21}

def comparison(mf,prior_manifest):
    raw=prior_manifest.read_bytes();need(D(raw)==R38_MANIFEST_SHA,"exact archived prior actual R38 final raw manifest")
    prior={n.removeprefix("./"):h for h,n in (l.split("  ",1)for l in raw.decode().splitlines())if n.endswith((".png",".rgba"))}
    now={n:h for n,h in mf.items()if n.endswith((".png",".rgba"))}
    need(len(prior)==357 and len(now)==396 and set(prior)<=set(now),"all prior image paths retained plus new 39 actual raw image files")
    change=[{"name":n,"priorSha256":prior[n],"currentSha256":now[n]}for n in sorted(prior)if prior[n]!=now[n]]
    return {"priorR38ImageFiles":len(prior),"currentR39ImageFiles":len(now),"sameHistoricalSha256":len(prior)-len(change),"changedHistorical":change,"newImageFiles":len(set(now)-set(prior)),
            "qualification":"Diagnostic cross-round hashes only; current independent same-engine semantic and reference controls remain mandatory. No exact raw equality required across legitimate renderer changes. R39 adds independent first-lost render captures; historical cross-round equality remains diagnostic."}

def audit(a):
    prior=mod("r34_prior",R34_SHA,a.prior_r34.read_bytes());old=mod("r35_prior",R35_SHA,a.prior_r35.read_bytes())
    prior.PINS.update(PINS);prior.RUN=RUN;prior.HEAD=HEAD;old.PINS.update(PINS);old.RUN=RUN;old.HEAD=HEAD;old.OFFSCREEN_WRAPPER_SHA=PINS["OFFSCREEN_RUNTIME_WRAPPER_SHA256"]
    prior.INPUT_KEYS.update({
     "gl2LateVerifierBlob":"GL2_LATE_VERIFIER_BLOB","gl2LateDocBlob":"GL2_LATE_DOC_BLOB","offscreenHelperBlob":"OFFSCREEN_HELPER_BLOB","offscreenVerifierBlob":"OFFSCREEN_VERIFIER_BLOB","offscreenFixtureBlob":"OFFSCREEN_FIXTURE_BLOB","offscreenEngineBlob":"OFFSCREEN_FINAL_ENGINE_BLOB","offscreenReferenceSha256":"OFFSCREEN_FINAL_REFERENCE_SHA256","offscreenMemberPinsSha256":"OFFSCREEN_FINAL_FILES_SHA256",
     "fixedOptionsVerifierBlob":"FIXED_OPTIONS_VERIFIER_BLOB","fixedOptionsDocBlob":"FIXED_OPTIONS_DOC_BLOB","fixedOptionsGuardSha256":"FIXED_OPTIONS_GUARD_SHA256","cssContentVerifierBlob":"CSS_CONTENT_VERIFIER_BLOB","cssContentFixtureBlob":"CSS_CONTENT_FIXTURE_BLOB","cssContentDocBlob":"CSS_CONTENT_DOC_BLOB","cssContentGuardSha256":"CSS_CONTENT_GUARD_SHA256","dualReferencePinSha256":"FINAL_DUAL_REFERENCE_PIN_SHA256","dualReferenceAdapterSha256":"FINAL_DUAL_REFERENCE_ADAPTER_SHA256","gpuSourceBlob":"FINAL_GPU_SOURCE_BLOB","typesSourceBlob":"FINAL_TYPES_SOURCE_BLOB","buildEvidenceV2Commit":"BUILD_EVIDENCE_V2_COMMIT","buildEvidenceV2Tree":"BUILD_EVIDENCE_V2_TREE","buildEvidenceV2DiffSha256":"BUILD_EVIDENCE_V2_DIFF_SHA256","buildEvidenceV2DiffCount":"BUILD_EVIDENCE_V2_DIFF_COUNT","buildEvidenceV3Commit":"BUILD_EVIDENCE_V3_COMMIT","buildEvidenceV3Tree":"BUILD_EVIDENCE_V3_TREE","buildEvidenceV3DiffSha256":"BUILD_EVIDENCE_V3_DIFF_SHA256","buildEvidenceV3DiffCount":"BUILD_EVIDENCE_V3_DIFF_COUNT","r38LossResizeVerifierBlob":"R38_LOSS_RESIZE_VERIFIER_BLOB","r38LossResizeGuardBlob":"R38_LOSS_RESIZE_GUARD_BLOB","r38LossResizeDocBlob":"R38_LOSS_RESIZE_DOC_BLOB","r38LossResizeVerifierSha256":"R38_LOSS_RESIZE_VERIFIER_SHA256","r38LossResizeGuardSha256":"R38_LOSS_RESIZE_GUARD_SHA256","r38LossResizeAdapterSha256":"R38_LOSS_RESIZE_ADAPTER_SHA256","r38LossResizeReferenceSha256":"R38_LOSS_RESIZE_REFERENCE_SHA256","r39LostRenderVerifierBlob":"R39_LOST_RENDER_VERIFIER_BLOB","r39LostRenderGuardBlob":"R39_LOST_RENDER_GUARD_BLOB","r39LostRenderDocBlob":"R39_LOST_RENDER_DOC_BLOB","r39LostRenderVerifierSha256":"R39_LOST_RENDER_VERIFIER_SHA256","r39LostRenderGuardSha256":"R39_LOST_RENDER_GUARD_SHA256","r39LostRenderAdapterSha256":"R39_LOST_RENDER_ADAPTER_SHA256","r39LostRenderReferenceSha256":"R39_LOST_RENDER_REFERENCE_SHA256","r39WasmGpuSourceSha256":"R39_WASM_GPU_SOURCE_SHA256","r39WgpuGpuSourceSha256":"R39_WGPU_GPU_SOURCE_SHA256"})
    raw=a.archive.read_bytes();need(len(raw)==RAW_BYTES and D(raw)==RAW_SHA,"actual final original whole ZIP")
    m,src,report,rb=package(a.fresh,old)
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names=old.all_names(z,RAW_FILES);mf=old.manifest(z,names);need(len(mf)==RAW_FILES-1 and D(z.read("SHA256SUMS"))==MANIFEST,"all exact actual raw manifest")
        result={"artifactId":ARTIFACT,"run":RUN,"job":JOB,"artifactBytes":len(raw),"artifactSha256":D(raw),"zipFiles":len(names),"manifestRows":len(mf),"manifestSha256":D(z.read("SHA256SUMS")),"input":prior.check_input(z,a.fresh)}
        for suffix,count,size in (("v2",16,1156),("v3",6,399)):
            epaths=z.read("build-evidence-"+suffix+"-paths.txt")
            need(epaths.count(b"\n")==count and len(epaths)==size and D(epaths)==PINS["BUILD_EVIDENCE_"+suffix.upper()+"_DIFF_SHA256"]and all(q.startswith(b"A\tdocs/evidence/")for q in epaths.splitlines()),"exact evidence-only lineage paths "+suffix)
        whole=z.read("build-to-bound-parent-paths.txt")
        need(whole.count(b"\n")==254 and len(whole)==18210 and D(whole)==PINS["BUILD_TO_PARENT_DIFF_SHA256"],"exact entire fresh-to-promotion lineage")
        need(z.read("bound-metadata-paths.txt")==b"M\tBUNDLE.json\nM\tCHANGELOG.md\nM\tSHA256SUMS\n","exact final metadata-only paths")
        result["lineage"]={"source":PINS["BUILD_SOURCE_COMMIT"],"evidenceV2":PINS["BUILD_EVIDENCE_V2_COMMIT"],"evidenceV3":PINS["BUILD_EVIDENCE_V3_COMMIT"],"promotion":PINS["BOUND_PARENT_COMMIT"],"final":PINS["BOUND_COMMIT"],"intermediatePaths":22,"wholePaths":254,"exact":True}
        joined=json.loads(z.read("replay-receipt.json"));prior.check_id(joined)
        need(joined["pass"]is True and joined["verifiedInstalledMembersAfterAllLanes"]==65 and joined["inputReceiptSha256"]==D(z.read("input-receipt.json"))and all(v=="success"for v in joined["outcomes"].values())and len(joined["outcomes"])==26,"all actual final outcomes and installed rehash")
        need(joined["expectedVisibleStages"]==107 and joined["expectedRawRgbaFiles"]==289 and joined["dualReferenceInverseVerified"]is True and joined["r39ReferenceInverseVerified"]is True and len(joined["receipts"])==13,"strict final all16/thirteen independent receipts")
        need(z.read("workflow.txt").decode().splitlines()[:4]==["workflow_head="+HEAD,"workflow_run="+RUN,"workflow_attempt=1","workflow_ref=refs/heads/hezarfen/r39-final-browser-replay"],"exact actual sole workflow")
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
        result["firstLostRender"]=first_lost(z,names,m,src,report,rb)
        for key in ("gl2-late","offscreen-worker","fixed-options","css-content-box","reentrant-loss-resize","first-lost-render-webgpu","first-lost-render-webgl2"):
            need(joined["receipts"][key]["sha256"]==D(z.read(key+"-receipt.json"))and joined["receipts"][key]["pass"]is True,"exact joined strict raw receipt "+key)
        pngs=[prior.orphan(z,n,names)for n in sorted(names)if n.endswith(".png")]
        need(len(pngs)==107 and all(q.get("archivedGpuRgbaEqual")is True for q in pngs),"all 107 actual PNG fully physically decoded match native RGBA")
        need(len([n for n in names if n.endswith(".rgba") ])==289,"all 289 raw RGBA preserved")
        result["allActualPngs"]=pngs;result["pngDecodeExactCount"]=107;result["rawRgbaFiles"]=289
        result["comparison"]=comparison(mf,a.prior_manifest)
        result["pass"]=True;result["qualification"]="Actual final R39 freshly bound installed software browser gates; native WebGPU/WebGL2 selected in their lanes, including five intentional real WebGPU losses and a genuine new GL2 loss control; worker CSS/Offscreen CPU path separately. No physical GPU, broad parity, performance or BFCache claim."
        return result
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("archive","fresh","prior_r34","prior_r35","prior_manifest"):p.add_argument(n,type=Path)
    try:print(json.dumps(audit(p.parse_args()),indent=2))
    except Exception as ex:print(json.dumps({"pass":False,"error":str(ex)or type(ex).__name__},indent=2));sys.exit(1)
