#!/usr/bin/env python3
"""Temporary R78 hosted evidence gate. Not a product file or a WASM producer."""
import hashlib, json, os, re, subprocess, sys, tarfile
from pathlib import Path

ROOT = Path.cwd().resolve()
WASM = ROOT / "packages/tria-web/wasm"
OUT = ROOT / "dist/r78-combined-fresh-web"
BASE = '860977d59977eb43b973dde5b2b6e5995aa0b95c'
BASE_TREE = 'fd949c44a2362553485cae86de718d832626a163'
BASE_INPUT_NAMES = '2785e0e6b9957ac887df20c2c14dc03d7277b1f2b80ed35183f99fd855951048'
BASE_OUTPUT_NAMES = '8ca08b3373dce1f3226610a05b6a00a4813893a3a86dba6fa9c240b96f1dccbc'
BASE_PACKAGE_NAMES = 'd1021a6f8c69b255ed3763eed88130469af752e42cea6591a33648b144c1b415'
BASE_UNCHANGED_PACKAGE = '362eacec70c81b48d76f5b0a9811a0bfa87b6a4cfa18b902ca9919ab1f9efa68'
BASE_VARIABLE_PACKAGE = {'README.md': '00a988fb51cf71ec64bd69980d450b5c78f858f6ec405dc93632cc554fddaf50', 'dist/engine.d.ts': '81a03555d920492813a8b7e4e9d521d048aaf8225ec62a2f2661f7bd899056cf', 'dist/engine.js': 'a8493d02896e552def154cb2a36daaa08df3c14bff086442f67ee36e89629a0a', 'dist/engine.js.map': 'fa589bca2881e6ec500f70eb45ef4a302d2463e23f2957484988b02d3a24d968', 'dist/types.d.ts': 'a594bd17b4457684736d331886d9bf946186167b3291f2c82a59a4946529f9f4', 'dist/views.d.ts': '640933f28a8a8dc098c4044523b53343dd280df41594b7011291303fe640a6f1', 'dist/views.js': '2399786cb9d6bbccbce2764491fc48a73332dd267d088a343238610e2d73985b', 'dist/views.js.map': 'ebfbffc5259acf4439167fc2eebc3f2dba78ab780863f6d2ea662c5f326be800', 'src/engine.ts': '9342aed18ae348d23d598454dc8ab260beb3d27ad8d76b9820fd1906069732a0', 'src/types.ts': '23415ae3f82f1fce582b600b83c98b87b1fe704ed2f6c2de51e3fb3efa78d82e', 'src/views.ts': '1514ee009f63c9411de32be47012679f3bd399ea9c6491b679e2fb7d4010652f', 'wasm/BUILD_BINDING.json': '33449f025a50aaa684f0780024278c65ea7e6f144ce5e59f5bebdcd0640c216a', 'wasm/SOURCES.sha256': 'a5a623edf461e6ba18e2178664b21407d03f24434ffb39dc186f557df6a608fd', 'wasm/tria_wasm.d.ts': '147a230bd53754d99bb1669a1b8a103fa4c7b64b56468a7487e5f0f454a24517', 'wasm/tria_wasm.js': '621034044e6519bad0f433bde32c8387db6d2b01a6e24723faa6412129e6ee4b', 'wasm/tria_wasm_bg.wasm': '15b8bff7945a31c608c571163024c06304e486506b05ed66e57ec3ed01e2d5f8', 'wasm/tria_wasm_bg.wasm.d.ts': '7f602959a064bdfc405a4ae7d1e3d2ab1a1e3f9446f369e36001af7425b99ee6', 'wasm/tria_wasm_gpu.d.ts': '3df8ae794837cb4c51ee069421c50ff24da408cabd5a2175a71acaed9017b73a', 'wasm/tria_wasm_gpu.js': 'be7acd744c86191baf72b5e8311d5fe4b2dc9ad4295d04103499d9ebf07a6e1b', 'wasm/tria_wasm_gpu_bg.wasm': 'cfc09d32487eccc07c9858f9d17e32b5116779c916a0096e9f0cf55949162a9a', 'wasm/tria_wasm_gpu_bg.wasm.d.ts': '09e6cba0433ae65a5dce9355177c8984956d541ac78e06bda282a383a1acb433'}
SDK_EXPECTED_PACKAGE = {'README.md': '42fdda085a039cdf90b5b9a8f1fa4f0f6fe8ee3b3bb21dd49bb3b7887df462dc', 'src/engine.ts': 'b4a943315203a8c52ea9a6ff13125fb1b68624fad386e444733df2e8693001c6', 'src/types.ts': 'f1d170715121fb47ca5637fd55aeb400f1ad5e757fd7412a09052deb4c3ddb5d', 'src/views.ts': '9c89bd490e897d4ebe651fb0ca86b5bb907eb492a7aa834e5568e3dae0555cb2'}
SDK_EXPECTED_EMITTED = {'dist/views.d.ts', 'dist/types.d.ts', 'dist/engine.js.map', 'dist/engine.js', 'dist/engine.d.ts', 'dist/views.js.map', 'dist/views.js'}
BASE_PUBLIC_EXPORTS = {'tria_wasm': [147, 'a6e27183bd6936f1d2cc1ba5273542ee20aa7b1e10109b03970b0561af8380b4'], 'tria_wasm_gpu': [171, '31dd127b8992550017dac657b7e6f0c402a8f284804c4c0242a7982989175a96']}
EXPECTED_PUBLIC_EXPORTS = {'tria_wasm': [148, '7ee55bd2ea198ecbf2dce2fd427b40232b7fde10d5b334879127fd884766115e'], 'tria_wasm_gpu': [172, 'eae21b2a91f2bb8fe0f8ba9491bcef4894716fe992734a9b504757529824db3c']}
BASE_BINDING_SHA = '33449f025a50aaa684f0780024278c65ea7e6f144ce5e59f5bebdcd0640c216a'
BASE_WITNESSES = "5a726d5d22f3ada551e67a5fee990080410ca77942411db197629b858a290393"
BASE_R65_ALL_WITNESSES = "00661f5e85cfacf17265b3f678ba4faffd21901790b19444f68eec6645b8240a"
BASE_CPU = '15b8bff7945a31c608c571163024c06304e486506b05ed66e57ec3ed01e2d5f8'
BASE_GPU = 'cfc09d32487eccc07c9858f9d17e32b5116779c916a0096e9f0cf55949162a9a'
TAP_COUNTS = [6, 8, 8, 4, 10, 7, 3, 10, 4, 8, 9, 10, 6, 5, 8, 8, 8, 8, 8, 8, 10, 12, 8, 12, 8, 10, 6, 8, 8, 4, 6, 6, 6, 6, 5, 6, 5, 9, 8, 8, 8, 8, 8, 8]
TYPES = ['r43-primitive-placement.types.ts', 'r44-light-inspection.types.ts', 'r45-node-inspection.types.ts', 'r46-texture-sampling.types.ts', 'r47-material-attachment.types.ts', 'r49-structural-material-options.types.ts', 'r52-post-process-structural.types.ts', 'r53-export-glb.types.ts', 'r54-hdr-environment.types.ts', 'r55-subtree-copy.types.ts', 'r56-geometry-readback.types.ts', 'r57-material-variants.types.ts', 'r58-batch-reparent.types.ts', 'r59-geometry-clone.types.ts', 'r60-texture-readpixels.types.ts', 'r62-recompute-smooth-normals.types.ts', 'r63-material-clone.types.ts', 'r64-transform-snapshot.types.ts', 'r65-texture-clone.types.ts', 'r66-geometry-merge.types.ts', 'r67-geometry-affine.types.ts', 'r68-texture-colorspace.types.ts', 'r69-stl-geometry.types.ts', 'r69-orthographic-camera.types.ts', 'r70-raw-ray.types.ts', 'r71-draw-layers.types.ts', 'r72-local-world.types.ts', 'r73-manual-morph.types.ts', 'r74-draw-hits.types.ts', 'r74-obj-sidecars.types.ts', 'r75-geometry-at.types.ts', 'r75-ply-geometry.types.ts', 'r76-position-range.types.ts', 'r76-spz-v3.types.ts', 'r77-orthographic-bounds.types.ts', 'r77-ply-export.types.ts', 'r78-raw-point-pixel.types.ts']
LESSONS = [
    "six actual Node CPU learning recipes; separate from SDK unit-test totals",
    "One separate actual installed Node CPU retained-animation export/reopen lesson",
    "One separate actual installed Node CPU stored-mesh inspection/edit lesson",
    "One separate actual installed Node CPU authored material variant lesson",
    "One separate actual installed Node CPU atomic grouping lesson",
    "One separate actual installed Node CPU static geometry uniqueness lesson",
    "One separate actual installed Node CPU stored texture inspection/edit lesson",
    "One separate actual installed Node CPU static scene JSON save/reopen lesson",
    "One separate actual installed Node CPU stored normal repair lesson",
]
BASE_INPUT_DIGEST = '07e671ee3ffa5b278c44a10c529727932212d5fbebd8fe229b6eb7956dfbb1e4'
REPARENT_FIXTURE_SHA = "64abe4a87a3a6625e1dcbef48f899d050d22f4a09c692258dc5c52937f4bae2d"
REPARENT_INSTALLED_SHA = "1c837826ca1f4acd0ab6fb775421fd6eb8650b936442b72741a0c360f17354f4"
REPARENT_TYPE_SHA = "cf6981f4624160daa1b6b810471d095696fc1e1eae7c9b0541ab043362288535"
CLONE_FIXTURE_SHA = "47b02f257ae9a7297e9113a08c267af1d852cca200722208dd5a0363050ce538"
CLONE_INSTALLED_SHA = "35faa09df28d4818857a84c3776bc82d2235ff3ca30dd7bc353e82c5101ef363"
CLONE_TYPE_SHA = "a5f6cd947f45343a7a0e3f9b120a45232700ccc6293751bb9017279f1580c8d5"
TEXTURE_FIXTURE_SHA = "a969e0126660f7969e3ec540b2b50ce342473e35a4aeb71abba8982f19e42fc9"
TEXTURE_INSTALLED_SHA = "24108089af72f98cfd7498149cdb14a3cd4557b86ad7eee25a13c6d89417dda9"
TEXTURE_TYPE_SHA = "5d1b46bcd1154d38d64575f2d7734285b8038d04848c685f28212fe38717af77"
EXPECTED_TYPE_SCRIPT = "6.0.2"
BASE_GROUPING_WITNESS = "f3495696c61bb04f6806191340cf754397774e66e34955bee36d550a89932a9f"
UNIQUE_GEOMETRY_REFERENCE = "4b043a6fcfdc803aaed1ab16331d3192098f043c4212730065b53d7eeea35ed5"
UNIQUE_GEOMETRY_SCRIPT = "scripts/pages-tasks/ownership/make-geometry-unique.mjs"
UNIQUE_GEOMETRY_SCRIPT_SHA = "4e7c9569e83452ace1f8aa23ce14266dcc6ec252612fa32687442f413f6632a6"
UNIQUE_GEOMETRY_SCRIPT_BYTES = 9521
INDEX_FIXTURE_SHA = "165cee506999f8e2637671d0c2863d0da62fed8ad219851ce8d1c7a9bee6453b"
INDEX_INSTALLED_SHA = "1fd171d0cb3c4b4b235e70590a7d7f69e4ee096db5e5fedaf7d9674034f163a7"
INDEX_WITNESS_SHA = "948364e4bd51920a9c7c660e42951e91ffe330e9d0f4b8b6f661236f03e435db"
INDEX_UPPER = "08109353a16add5a1cd4e680fd8195b36ffce511d861780f33a6c85b5aa103fa"
INDEX_LOWER = "3707ff6ce6e31e4969c6b8cfc306f1a730fed4aa61b6c21a03d32e5b5a8ba33c"
TEXTURE_LESSON_SCRIPT = "scripts/pages-tasks/texture/inspect-and-edit-texture.mjs"
TEXTURE_LESSON_REFERENCE = "5fe117b38d59b9e7e60988edee5b9cc96105738fdd4d79eeb25f59fd84196f78"
NORMAL_FIXTURE_SHA = "17cadd1e38eed4ca0fd26ded760f34829f202be59db492e31b84d608cf1b5274"
NORMAL_INSTALLED_SHA = "bd36a5b978a90afc9c45d2153b076f3f07b358bf797cea887cddf891304b2803"
NORMAL_TYPE_SHA = "9b8249f9f3d42b8577c6e7fdba6ec89b165b2faa33240d3f3f12ae5408f72dc7"
NORMAL_WITNESS_SHA = "298cae49f01d5f9fa87a995f2f1e6ea1a958d98c2b5750ca09c54b78d779329f"
NORMAL_BEFORE = "2ba8715555c886c31fc3fadedf2bfe35b2d2d4665ce8bca79e7186fb5b55e31e"
NORMAL_AFTER = "4170ba1d5fd952a559a7b974d5de92f6f0f1f02a1ee4f895a0acdcdc90967585"
SCENE_JSON_LESSON_SCRIPT = "scripts/pages-tasks/scene-json/save-reopen-static-scene.mjs"
SCENE_JSON_LESSON_SCRIPT_SHA = "e6e0780b730c03ac9e5e3e395691d373e802e05b365fcbbda8c53f4160fafa99"
SCENE_JSON_LESSON_SCRIPT_BYTES = 9757
SCENE_JSON_LESSON_GUARD = "scripts/pages-tasks/verify-scene-json-lesson.py"
SCENE_JSON_LESSON_GUARD_SHA = "4f34dd09e470234fcdfb8755c63a4676c653d17c75b445e4799ace3985db302d"
SCENE_JSON_LESSON_REFERENCE = "27198f061701ce081b987d837e0b51ee8f8ce3cf9ad7c4a7b8b774fdcd6a7477"

MATERIAL_CLONE_FIXTURE_SHA = "efb9b85747851f7206a124dd37c9dc67ccb52d2ed418de0cfe30f74f0d0b66ba"
MATERIAL_CLONE_INSTALLED_SHA = "c9b40085fcdc8e2898bf1f34eca5d6f9006a868f1add97a179e42492e893e34f"
MATERIAL_CLONE_TYPE_SHA = "51df7931da00f3c50e9e5b9a750ec9f896104a11d511b94d1907f7121122bb9d"
MATERIAL_CLONE_GUARD_SHA = "32c81e3df0a849c1fe97e2711d90297a283d023b43e948f3cda45515a1bc3d01"
MATERIAL_CLONE_WITNESS_SHA = "3d938de28f4d0771133dee09ff74ef0b352a67fa01b39448e803e3f959b6711d"
TRANSFORM_FIXTURE_SHA = "3295c2c4fbe3d679d4e6ef5a65d7ce5a05e91f8d4651fca948ba84f85ad8e3ce"
TRANSFORM_INSTALLED_SHA = "7d6318c2e0fdcd3ec2c854939cde4c78bccabb9024395c10e5926b8db41361b7"
TRANSFORM_TYPE_SHA = "61b560f31dd82227b931f2fbf6624a2b4d50480314457294278be89e77762ced"
TRANSFORM_GUARD_SHA = "4e2756bb5234077196e7eeadfb6822732704fc290569c8030a0d181da8cb462c"
TRANSFORM_WITNESS_SHA = "9aee92b35e6f342bcbf4db6f40775bde1e45569f6063f3f4718b34aba31a82b5"
TEXTURE_CLONE_FIXTURE_SHA = "cee9be1d9355715f407983d7b610025feaca8544271a59c3083734c88091ed2b"
TEXTURE_CLONE_INSTALLED_SHA = "d86526b1e3cef51b0912e48f86f4fcc133f9d04294113cd80fd137dc9976ae61"
TEXTURE_CLONE_TYPE_SHA = "b99d2c9bb6bf4e40b9da21c4fd7ef849c8d131e6a3c14ed8689949fef5cd5769"
TEXTURE_CLONE_GUARD_SHA = "0d3de1bf32394905c9d72e435d8cb340f1fb3cd1314e955295df08177dd642db"
TEXTURE_CLONE_WITNESS_SHA = "6498843bd85237c711d90d541c219fc1ad4a6dfe7c696d78b570133e797346ac"
MERGE_FIXTURE_SHA = "9a3dcf58161111a52e58838ff3d4eb419d2808f41ea1949c6c0a7fd19631690b"
MERGE_INSTALLED_SHA = "fa969ca495459dbd6d1b18b8d2dcc7a8e3ee50477139837113eb55ac98ffc3b3"
MERGE_TYPE_SHA = "77b1dd76b4d529354aeaaf1ad845a94a73798b842cce47bc118542358d804b62"
MERGE_GUARD_SHA = "908332da5e422b8ffe9eb73a5e54ed1a6270e410199e135a75e97458d593644a"
MERGE_WITNESS_SHA = "1ae365932720817d354ceb71cd8517e14f44c83ad436ffaad449c2d1dec3977f"
BASE_R66_ALL_WITNESSES = "5a5e3f9fd005136a6298b3ffd2e3f9d2fe3df51b777a9f00d5c1d1c9de9ad7b7"
BASE_R67_ALL_WITNESSES = "b1587b43bed2064622ad263ed1ae3f6bd652b30aa3da37b59147ac774fab92cd"
BASE_R67_REPORT_SHA = "4eadb8d9a24e6700640a31bb95bbc949d73328cf0157b85a8f0c88bd704e5f73"
BASE_R67_ARCHIVE_SHA = "6e91bea2015556a7add610b400c802b13d43ce3dfb0d1e7f52782be019ff4221"
AFFINE_FIXTURE_SHA = "541376e10edd20a7548a372b7c55e61fe925abb64198f581ed9efa815834eb38"
AFFINE_INSTALLED_SHA = "4fc6770f32f404a571fa1928d07605712b230cbbcbc12281dffde1a9e0ef4e46"
AFFINE_TYPE_SHA = "0900055a1e28340ba5805575ddd312c90ed8713191f452b2a18e1a0abf0fab3f"
AFFINE_GUARD_SHA = "74a1f4f1d45bbae5749f864088a7f60612f7893f377a3e2e6627c6c54e1de59c"
AFFINE_WITNESS_SHA = "53208d97eb977725ca838b51d48c0202007679aa2b7a5cd45cc655bb525aa1da"
AFFINE_OLD_SHA = {"source":"6bf3e402d61b2f3461ad2fbeb28d82b2cbc6ff3721a1fd5e27da68eb49a52b80",
                  "installed":"33f10bb1abe9344429accf29cca02a871c28f7a517895646bbe9edbaf01d862f"}
AFFINE_OLD_RAW_SHA = {"source":"69c7298d0320f3fbf4d16931dcc8c728f87722d7713111f55c1363a4b633b936",
                      "installed":"def07a0800f915a3a0d580e57dd9bb720ed793334c4f9364a2b63644551e1b15"}
NORMAL_REPAIR_LESSON_SCRIPT = "scripts/pages-tasks/normals/repair-mesh-normals.mjs"
NORMAL_REPAIR_LESSON_SCRIPT_SHA = "772d664b5134acb2b2826a4842a8b91d29c4cbbd17a0082ec254892df125dfcc"
NORMAL_REPAIR_LESSON_SCRIPT_BYTES = 8961
NORMAL_REPAIR_LESSON_GUARD = "scripts/pages-tasks/verify-normal-repair-lesson.py"
NORMAL_REPAIR_LESSON_GUARD_SHA = "43663d953934fd415a4d2066b40bb1ec9fce2f91c1c11cea70e39f2068d0bd16"
NORMAL_REPAIR_LESSON_REFERENCE = "5a1c142148bdfade6e4dafc6b5ae552d042dda5afb0c857455c4a6f31b9f4be6"

def h(data): return hashlib.sha256(data).hexdigest()
def canonical(obj): return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def ch(obj): return h(canonical(obj))
def git(*args): return subprocess.check_output(["git",*args],cwd=ROOT)
def sha_file(path): return h(path.read_bytes())
def req(condition,message):
    if not condition: raise ValueError(message)

def read_json(path): return json.loads(path.read_bytes())
def final_inputs():
    pin=os.environ["R78_EXPECTED_WEB_INPUT_SHA256"]
    count=os.environ["R78_EXPECTED_WEB_INPUT_COUNT"]
    names=os.environ["R78_EXPECTED_WEB_INPUT_NAMES_SHA256"]
    req(re.fullmatch("[0-9a-f]{64}",pin) is not None and
        re.fullmatch("[0-9a-f]{64}",names) is not None and re.fullmatch("[1-9][0-9]*",count) is not None,
        "Unresolved final R73 source closure pin")
    delta=json.loads(os.environ["R78_EXPECTED_WEB_INPUT_DELTA_JSON"])
    req(set(delta)=={"added","changed","removed"} and all(isinstance(v,list) and v==sorted(set(v)) and
        all(isinstance(n,str) for n in v) for v in delta.values()),"Unresolved or malformed exact R73 source delta")
    req(all(not (set(delta[a])&set(delta[b])) for a,b in (("added","changed"),("added","removed"),("changed","removed"))),
        "Overlapping R73 source delta categories")
    return pin,int(count),names,delta

def accepted_old_binding():
    path="packages/tria-web/wasm/BUILD_BINDING.json"
    req(git("rev-parse",BASE+"^{tree}").decode().strip()==BASE_TREE,"Accepted R77 tree differs")
    raw=git("cat-file","blob",BASE+":"+path)
    req(h(raw)==BASE_BINDING_SHA and git("cat-file","blob","HEAD:"+path)==raw,
        "Exact accepted R77 binding bytes not retained at pre-build HEAD")
    old=json.loads(raw)
    files=old["inputs"]["files"]
    req(old["mode"]=="fresh_build" and len(files)==297 and
        ch(sorted(files))==BASE_INPUT_NAMES and old["inputs"]["sha256"]==ch(files)==BASE_INPUT_DIGEST,
        "Unexpected exact pre-build accepted R77 binding")
    req(len(old["outputs"])==11 and ch(sorted(old["outputs"]))==BASE_OUTPUT_NAMES,
        "Accepted output inventory differs")
    for n,digest in {**files,**old["outputs"]}.items():
        req(h(git("cat-file","blob",BASE+":"+n))==digest,"Accepted actual prior direct input/output differs: "+n)
    stamp=git("cat-file","blob",BASE+":packages/tria-web/wasm/SOURCES.sha256")
    req(stamp=="".join(f"{d}  {n}\n" for n,d in sorted({**files,**old["outputs"]}.items())).encode(),
        "Wrong actual prior 308-row stamp")
    for n in sorted(BASE_VARIABLE_PACKAGE):
        if n.startswith("wasm/"):
            full="packages/tria-web/"+n
            prior=git("cat-file","blob",BASE+":"+full)
            req(h(prior)==BASE_VARIABLE_PACKAGE[n] and git("cat-file","blob","HEAD:"+full)==prior,
                "Pre-build generated file not exact accepted original: "+n)
    return old

def grouping_script():
    path=os.environ["R78_GROUPING_SCRIPT_PATH"]
    digest=os.environ["R78_GROUPING_SCRIPT_SHA256"]
    size=os.environ["R78_GROUPING_SCRIPT_BYTES"]
    req(path.startswith("scripts/pages-tasks/") and path.endswith(".mjs") and re.fullmatch("[0-9a-f]{64}",digest) is not None
        and re.fullmatch("[1-9][0-9]*",size) is not None,"Unresolved exact authored grouping script")
    data=git("cat-file","blob","HEAD:"+path)
    req(data==(ROOT/path).read_bytes() and len(data)==int(size) and h(data)==digest,
        "Exact authored grouping script differs")
    return int(size),digest

def unique_script():
    data=git("cat-file","blob","HEAD:"+UNIQUE_GEOMETRY_SCRIPT)
    req(data==(ROOT/UNIQUE_GEOMETRY_SCRIPT).read_bytes() and len(data)==UNIQUE_GEOMETRY_SCRIPT_BYTES and
        h(data)==UNIQUE_GEOMETRY_SCRIPT_SHA,"Exact authored uniqueness script differs")
    return len(data),h(data)

def texture_lesson_script():
    path=TEXTURE_LESSON_SCRIPT
    size=os.environ["R78_TEXTURE_LESSON_BYTES"]
    digest=os.environ["R78_TEXTURE_LESSON_SHA256"]
    req(re.fullmatch("[1-9][0-9]*",size) is not None and re.fullmatch("[0-9a-f]{64}",digest) is not None,
        "Unresolved exact authored R61 texture lesson pins")
    data=git("cat-file","blob","HEAD:"+path)
    req(data==(ROOT/path).read_bytes() and len(data)==int(size) and h(data)==digest,
        "Exact authored texture lesson source differs")
    return int(size),digest

def index_sdk_source():
    for path,digest in (("packages/tria-web/src/options.ts","40b5004b1761b7be7cf851e1a18c145e1043011953b5b17e92d264c1430b44a8"),
                        ("packages/tria-web/test/r61-index-snapshot.test.mjs",INDEX_FIXTURE_SHA)):
        data=git("cat-file","blob","HEAD:"+path)
        req(data==(ROOT/path).read_bytes() and h(data)==digest,"Exact R61 SDK source differs: "+path)

def normal_sdk_source():
    for path,digest in (
        ("packages/tria-web/src/engine.ts",SDK_EXPECTED_PACKAGE['src/engine.ts']),
        ("packages/tria-web/README.md",SDK_EXPECTED_PACKAGE["README.md"]),
        ("packages/tria-web/test/r62-recompute-smooth-normals.test.mjs",NORMAL_FIXTURE_SHA),
        ("packages/tria-web/test/r62-recompute-smooth-normals.types.ts",NORMAL_TYPE_SHA)):
        data=git("cat-file","blob","HEAD:"+path)
        req(data==(ROOT/path).read_bytes() and h(data)==digest,"Exact R62 SDK source differs: "+path)

def scene_json_lesson_script():
    for path,digest,size in ((SCENE_JSON_LESSON_SCRIPT,SCENE_JSON_LESSON_SCRIPT_SHA,SCENE_JSON_LESSON_SCRIPT_BYTES),
                             (SCENE_JSON_LESSON_GUARD,SCENE_JSON_LESSON_GUARD_SHA,6472)):
        data=git("cat-file","blob","HEAD:"+path)
        req(data==(ROOT/path).read_bytes() and len(data)==size and h(data)==digest,
            "Exact static scene JSON lesson source differs: "+path)
    return SCENE_JSON_LESSON_SCRIPT_BYTES,SCENE_JSON_LESSON_SCRIPT_SHA

def material_clone_sdk_source():
    for path,digest in (
        ("packages/tria-web/test/r63-material-clone.test.mjs",MATERIAL_CLONE_FIXTURE_SHA),
        ("packages/tria-web/test/r63-material-clone.types.ts",MATERIAL_CLONE_TYPE_SHA),
        ("scripts/verify-r63-material-clone.py",MATERIAL_CLONE_GUARD_SHA)):
        data=git("cat-file","blob","HEAD:"+path)
        req(data==(ROOT/path).read_bytes() and h(data)==digest,"Exact R63 material clone fixture/guard differs: "+path)

def transform_snapshot_sdk_source():
    for path,digest in (
        ("packages/tria-web/test/r64-transform-snapshot.test.mjs",TRANSFORM_FIXTURE_SHA),
        ("packages/tria-web/test/r64-transform-snapshot.types.ts",TRANSFORM_TYPE_SHA),
        ("scripts/verify-r64-transform-snapshot.py",TRANSFORM_GUARD_SHA)):
        data=git("cat-file","blob","HEAD:"+path)
        req(data==(ROOT/path).read_bytes() and h(data)==digest,"Exact R64 snapshot fixture/guard differs: "+path)

def texture_clone_sdk_source():
    for path,digest in (
        ("packages/tria-web/test/r65-texture-clone.test.mjs",TEXTURE_CLONE_FIXTURE_SHA),
        ("packages/tria-web/test/r65-texture-clone.types.ts",TEXTURE_CLONE_TYPE_SHA),
        ("scripts/verify-r65-texture-clone.py",TEXTURE_CLONE_GUARD_SHA)):
        data=git("cat-file","blob","HEAD:"+path)
        req(data==(ROOT/path).read_bytes() and h(data)==digest,"Exact R65 texture clone fixture/guard differs: "+path)

def merge_sdk_source():
    for path,digest in (
        ("packages/tria-web/test/r66-geometry-merge.test.mjs",MERGE_FIXTURE_SHA),
        ("packages/tria-web/test/r66-geometry-merge.types.ts",MERGE_TYPE_SHA),
        ("scripts/verify-r66-geometry-merge.py",MERGE_GUARD_SHA)):
        data=git("cat-file","blob","HEAD:"+path)
        req(data==(ROOT/path).read_bytes() and h(data)==digest,"Exact R66 geometry merge fixture/guard differs: "+path)

def affine_sdk_source():
    for path,digest in (
        ("packages/tria-web/test/r67-geometry-affine.test.mjs",AFFINE_FIXTURE_SHA),
        ("packages/tria-web/test/r67-geometry-affine.types.ts",AFFINE_TYPE_SHA),
        ("scripts/verify-r67-geometry-affine.py",AFFINE_GUARD_SHA)):
        data=git("cat-file","blob","HEAD:"+path)
        req(data==(ROOT/path).read_bytes() and h(data)==digest,"Exact R67 affine fixture/guard differs: "+path)
    for name,digest in AFFINE_OLD_SHA.items():
        path="scripts/r78-fresh-host/old-"+name+".receipt.json"
        data=git("cat-file","blob","HEAD:"+path)
        req(data==(ROOT/path).read_bytes() and h(data)==digest,"Exact admitted prior R67 raw guard receipt differs: "+name)
        old=json.loads(data)
        req(old["classification"]=="confirmed_guarded_red" and old["rc"]==1 and
            old["tests"]==8 and old["positive"]==3 and old["guardedRed"]==5 and
            old["rawSha256"]==AFFINE_OLD_RAW_SHA[name],"Wrong admitted old R67 raw witness")

def normal_repair_lesson_script():
    for path,digest,size in ((NORMAL_REPAIR_LESSON_SCRIPT,NORMAL_REPAIR_LESSON_SCRIPT_SHA,NORMAL_REPAIR_LESSON_SCRIPT_BYTES),
                             (NORMAL_REPAIR_LESSON_GUARD,NORMAL_REPAIR_LESSON_GUARD_SHA,5688)):
        data=git("cat-file","blob","HEAD:"+path)
        req(data==(ROOT/path).read_bytes() and len(data)==size and h(data)==digest,
            "Exact independently authored normal repair lesson source differs: "+path)
    return NORMAL_REPAIR_LESSON_SCRIPT_BYTES,NORMAL_REPAIR_LESSON_SCRIPT_SHA

R68_TEXTURE_COLORSPACE_SOURCES = {
    "crates/tria-wasm/src/textures.rs": "3a418de656fc37b7069850d4616cb26d67ab3db2ebc6eb1c1a9343736b8f4dcb",
    "crates/tria-wasm/src/textures/r68_colorspace_controls.rs": "3c38f2336763122f37cfa49cb92d493165d3f4b17b98c5aa3126040c0ce7cd4b",
    "crates/tria-wasm/src/textures/r68_colorspace_tests.rs": "d4d80aa4127975f93f28b2b154cf5d3c0d881d2cf7c807f3f37ed5b00b575e47",
    "packages/tria-web/test/r68-texture-colorspace.test.mjs": "4d5cd0e65396b93d824e380083f27eb0bca13a0c4356aabb6cc9e6c715f6d0ba",
    "packages/tria-web/test/r68-texture-colorspace.types.ts": "9461a9fcadd2d37c2eb1adf2790ff84a0e85ae5419532e33f7bf3b82b6ef363e",
    "scripts/verify-r68-texture-colorspace.py": "87ef4103047783c9dca6fa515a339dcfe18016dbaf22065175e5c5bc07288a33",
}
R68_RETAINED_RAW_MARKERS = {
    "R54_ANIMATION": {
        "count": 9,
        "bytes": 1728,
        "sha256": "b7efd0829930471cca0d06f80c489cb8d6928b2270f9b9cbd97b461a05a14765"
    },
    "R54_HDR_ENVIRONMENT": {
        "count": 14,
        "bytes": 4553,
        "sha256": "1586dcbc6572a094cc07ed137e612fb80ca4d6fbb4e1fa217e7dbde57a9916de"
    },
    "R55_SUBTREE_COPY": {
        "count": 14,
        "bytes": 3341,
        "sha256": "7e379f75b434ffdbd4ce3450c5177e23d66580bba2422d64844293609ee6533a"
    },
    "R56_READ_MESH": {
        "count": 10,
        "bytes": 2323,
        "sha256": "aab84c0047dbe40bc121041e8f47acb75de5c17e7b4bcf5296d453bece72e6a5"
    },
    "R57_MATERIAL_VARIANTS": {
        "count": 8,
        "bytes": 2629,
        "sha256": "708c61fb6ecd021a669217dea80c033baf0541c9dee7f0bbfe3cae2597a812ab"
    },
    "R58_ATOMIC_REPARENT": {
        "count": 8,
        "bytes": 2409,
        "sha256": "0cfacc489bc04997fdc7a7998edbde72e2d6b6aa906518588e9cbf9c0d03e6f2"
    },
    "R59_GEOMETRY_CLONE": {
        "count": 8,
        "bytes": 2747,
        "sha256": "f05fee3d13a32f586bcc596e9a3a843e4eb30fcc6a13a1954a7987914b9735af"
    },
    "R60_TEXTURE_SNAPSHOT": {
        "count": 10,
        "bytes": 3160,
        "sha256": "a58b29507b13be13329e7b6ef35c76f69fbe6849b77e2eb8c281de688b770dfc"
    },
    "R61_INDEX_SNAPSHOT": {
        "count": 12,
        "bytes": 10671,
        "sha256": "b5ea4c490e73d7c6e797b959f745d53d61ff106db43f19c79d66c89472ecb328"
    },
    "R62_RECOMPUTE_NORMALS": {
        "count": 8,
        "bytes": 3461,
        "sha256": "e767beca11b4b86fc98c42f5bd30875a8f882f0d99dfa19d9d2959fbfe3eed72"
    },
    "R63_MATERIAL_CLONE": {
        "count": 12,
        "bytes": 7175,
        "sha256": "bd49b1ea42eb3f15bfc980138dd3b63221f096e263398d242b0a2dcd64a6655b"
    },
    "R64_TRANSFORM_SNAPSHOT": {
        "count": 8,
        "bytes": 4409,
        "sha256": "d9a37879f84d8935a4460a18b7ab0cf586767b7cf06d16fc60e6c47f29cea852"
    },
    "R65_TEXTURE_CLONE": {
        "count": 10,
        "bytes": 10153,
        "sha256": "6e8472f8286f00b58aad0e5dbd94113f46dfca53b38ee666ce1fa9d0bda2fd2d"
    },
    "R66_GEOMETRY_MERGE": {
        "count": 6,
        "bytes": 3617,
        "sha256": "6dae88fdc689c396e26bceebe72cdec97751da82fe0389c17c416ca6e481efc9"
    },
    "R67_GEOMETRY_AFFINE": {
        "count": 8,
        "bytes": 6169,
        "sha256": "933d24d833dae3d9f7f9e4766f12857b1fdba6ba2fad4cd4ca32e8eb5d41453a"
    }
}
R68_RETAINED_RAW_MARKERS["R68_TEXTURE_COLORSPACE"] = {'count': 8, 'bytes': 8595, 'sha256': 'd7e92cc98de48671d35de700e6c816e949552160660ed1c299f5fdead8f85737'}
R68_RETAINED_RAW_MARKERS['R69_ORTHOGRAPHIC'] = {'count': 6, 'bytes': 3721, 'sha256': '862ca880da2a4df99301a7873077be0848e35b604bc6ef0ea3857d0b714e6784'}
R68_RETAINED_RAW_MARKERS['R69_WEB_STL'] = {'count': 4, 'bytes': 1350, 'sha256': '2e27ef18098eecc6a3ef5ae8c46df5492c4880e399a052db751d8180a3165908'}

R68_RETAINED_RAW_MARKERS["R70_RAW_RAY"] = {'count': 6, 'bytes': 3741, 'sha256': 'da2b5cab5c571187198969330edd1d90ee583ce1aeb3a67ba6c271208cf5c8ff'}

R68_RETAINED_RAW_MARKERS["R71_DRAW_LAYERS"] = {'count': 6, 'bytes': 4165, 'sha256': 'bdbf39b1ec84a2e9fa7de051d36112e8da9ff913c8b638146eb848acc180c482'}

R68_RETAINED_RAW_MARKERS['R72_LOCAL_WORLD'] = {'count': 6, 'bytes': 3261, 'sha256': '1246de29e72c7900cdeee933cc2c3c74ee5d30b7815abf4bc65552849205c60c'}
R68_RETAINED_RAW_MARKERS['R73_MANUAL_MORPH'] = {'count': 5, 'bytes': 2055, 'sha256': 'dad396e253fb38f3a24efe38516bb3214dc4293ee0c2058442a407fd37010a59'}

R68_RETAINED_RAW_MARKERS.update({'R74_DRAW_HITS': {'count': 6, 'bytes': 3207, 'sha256': '716ceee4607979b920660e1a4d4688d57ac9b15bdd2645c2ce267c1ec14093e5'}, 'R74_OBJ_WEB': {'count': 5, 'bytes': 2294, 'sha256': '6e35b366f8b1173ce35f230e5e6a333b65ebe6ac7647446e3b4bba04547cd47c'}})

R68_OLD_NODE_RECEIPTS = {
    "source":"46f7bf723dc2556dfcedcf86216cc0c747c8fcdfd2a4741363358968996d6231",
    "installed":"65938f69f4288c1116b29c3d8a7bf622cee7695c1261966847a8b548a3fae971",
}
R68_OLD_NODE_MANIFEST = "438da890495e94c4e160078cae937ebadc63800917d6bd5b96d5284215dc9168"
R68_CORRECTED_HELPER = "14d3001379b0d9af199cf7c18051c1d114c3128481d330a394760317fa8ea10e"

BASE_R68_ALL_WITNESSES = '285c8c6e229f8e671ffc37e0537579b76984e2167c2940f2eb1c89dc87f4b8fd'
BASE_R68_COLORSPACE_WITNESS = '9a98cf7aa97e3809bcf14d6515d6a60b0360db1c001033263afbf838fd45d0e6'
R69_FIXTURE_PINS = {'packages/tria-web/test/r69-stl-geometry.test.mjs': 'b0fd8ecef55b318aae16c3d3fa05a4ff05f4690248df1e9fbb871f3d3e8fa31c', 'packages/tria-web/test/r69-stl-geometry.types.ts': '50fb6e4503f5d475dc754af0c53a43cfe5f297acc6aec872fbfe750f469290ce', 'packages/tria-web/test/r69-orthographic-camera.test.mjs': '8c174f62145ee79b5565f9851506d0bcda4c17a466279f95577c32515f604a48', 'packages/tria-web/test/r69-orthographic-camera.types.ts': 'f676c20ee60860931077f4b364c3212453f9385397ca6ae3da2de314c24532f0', 'scripts/verify-r69-orthographic-camera.py': 'bb57d0fef1a1377e127188076f3038e92f53f37e6fe5a62379a160ebe2101d4c', 'scripts/npm_consumer.py': '7b416fe857ed6af738b8c3c961b6ade00165b285a2d761e4c78144b510ad92e3', 'packages/tria-web/test/r70-raw-ray.test.mjs': 'c63d5b98daa593328c52e33072011a65a46dedfede5c01102db7d785effb9645', 'packages/tria-web/test/r70-raw-ray.types.ts': 'd56f9da213d9199362abd6f4664e327f35aceeef612d86531f59f78e29b25c03', 'scripts/verify-r70-raw-ray.py': 'c6b5827f8e5174af1274869bf802cb5034c6cbada50f157f764fc8f8749faf8c', 'packages/tria-web/test/r71-draw-layers.test.mjs': '2219c9a9736fce0e3adc98a5850d16839987a2592e4a63054b33660bce97ea98', 'packages/tria-web/test/r71-draw-layers.types.ts': 'ff2d65d858a0ddd3e38621b070a3272ed30eeaa4312de0aff9ea4a59d570dbad', 'scripts/verify-r71-draw-layers.py': '4d407d60988382e84d59b02f0ad719ef6d10c646feac11f90fa951cfac73b92f', 'packages/tria-web/test/r72-local-world.test.mjs': 'c21a8aeb4238ec4102e3f432905d6d71fdd718b8eb97c1f6938f77bb78cfe3ca', 'packages/tria-web/test/r72-local-world.types.ts': 'c90743169c4d12c72002ceaaf098de4f5b1a45fcfa2719e9031f212e22026d3a', 'scripts/verify-r72-local-world.py': 'a703763081836703dbc8cdaf190d640dc755bfc229566807a910d57cef384a66'}

def verify_r78_consumer_append(prior,current):
    # Historical full consumer hash stays pinned to accepted R77. The current
    # file is independently pinned and must invert exactly to those bytes by
    # removing only R78's appended strict fixture, witness function, and hooks.
    path="scripts/npm_consumer.py"
    req((len(prior),h(prior))==(124858,R69_FIXTURE_PINS[path]),
        "Exact historical accepted entire package consumer differs")
    req((len(current),h(current))==(127760,"0b11e6e4657cf2347147e42cdc5cba762d93b9e6e00ebde3c3d54abe216e4a4e")
        ==tuple(R78_SOURCE_PINS[path]),"Exact current R78 entire package consumer differs")
    suffix=b',"r78-raw-point-pixel.types.ts"'
    hooks=(b'        package_report["rawPointPixelWitness"]=check_packed_raw_point_pixel(stage,consumer)\n'
           b'        package_report["rawPointPixelWitness"]["types"]=packed_types["r78-raw-point-pixel.types.ts"]\n')
    start=b"def check_packed_raw_point_pixel(stage, consumer):\n"
    end=b"def main():\n"
    req(all(current.count(part)==1 and part not in prior for part in (suffix,hooks,start))
        and current.count(end)==prior.count(end)==1,"Exact isolated R78 package consumer append anchors")
    at=current.index(start)
    following=current.index(end,at)
    appended=current[at:following]
    req((len(appended),h(appended))==(2678,"4e0dc05e3950460bef7f81c62498f383053a43b617cb9d71a94498f2ec736afd"),
        "Exact full new R78 canonical package witness function differs")
    restored=current.replace(suffix,b"",1).replace(appended,b"",1).replace(hooks,b"",1)
    req(restored==prior,"R78 package consumer must preserve every earlier byte")

def texture_colorspace_sdk_source():
    for path,digest in R68_TEXTURE_COLORSPACE_SOURCES.items():
        data=git("cat-file","blob","HEAD:"+path)
        req(data==(ROOT/path).read_bytes()==git("cat-file","blob","HEAD^:"+path) and h(data)==digest,
            "R68 exact normalized product/fixture source differs: "+path)

    # Both new JS and strict declaration fixtures plus complete merged package hook.
    # The exact native fixture closure is independently pinned in direct source inputs.
    for path in sorted(R69_FIXTURE_PINS):
        data=git("cat-file","blob","HEAD:"+path)
        prior=git("cat-file","blob",BASE+":"+path)
        req(data==(ROOT/path).read_bytes()==git("cat-file","blob","HEAD^:"+path) and h(prior)==R69_FIXTURE_PINS[path],
            "Exact R69/R70 direct or historical fixture/source differs: "+path)
        if path=="scripts/npm_consumer.py":
            verify_r78_consumer_append(prior,data)
        else:
            req(data==prior,"Exact retained R69/R70 fixture/source differs: "+path)


R73_SOURCE_PINS = {'crates/tria-wasm/src/models/r73_manual_morph_controls.rs': (6476, 'f3e68788c6c8bb747984ef6e6d7454cc92d5c0b323747f91d99f75e5ddfadac6'), 'crates/tria-wasm/src/models/r73_manual_morph_tests.rs': (6393, '6f2e08b96f341ad61a13ede91551c15537d4b66dbbd4e1556940a456b614e4c8'), 'packages/tria-web/test/r73-manual-morph.test.mjs': (10988, '5db1c27f8e5f0149d1caa87ebe8ba72bcb6db8e46b85c1e8979f78401aebdb37'), 'packages/tria-web/test/r73-manual-morph.types.ts': (377, '37f4de5273534ff10034c064a69ebd00834e2967e19a864f98fc426329d85aaf'), 'scripts/verify-r73-manual-morph.py': (10638, 'a6fbf3926aadda361e7d7c0f9261bb1bed1ecdbb93a2db36bc048490c88afac0')}
R74_SOURCE_PINS = {'crates/tria-wasm/src/graph.rs': (38361, 'f258a609e31a9efe46075e6c2dc5e65c422a19723f318ccef9b77e477d5a01fd'), 'crates/tria-wasm/src/graph/r74_draw_hits_controls.rs': (9487, '3e59d053dfa78ba3214b84278a9074a3c9f4e3f2c911af80e36ba9e73aa65a10'), 'crates/tria-wasm/src/graph/r74_draw_hits_tests.rs': (4639, '0feae9610d9fc211dd045fdbdde471498e3fa1a6d10f535b91735c91a1dcaa9d'), 'docs/THREEJS_REFERENCE.md': (30281, '496a08e4361a06385357c5b6e8ee1ca09cf898e61c904617a2fce583075f291f'), 'packages/tria-web/README.md': (83525, 'b884e41dbdd5baee98fb916bf83fd7d4aae55ae90c930129437d23d7e1638dcd'), 'packages/tria-web/src/engine.ts': (113111, '7555bf258eaf20b3891f09e4abf31bb054ab607f982f9b247dde1f5e8137d1d5'), 'packages/tria-web/src/models.ts': (21541, '45fc1be9271b17f135ab4ce61d922d7ce1c951a517edb01f830ebfe7ab322ac4'), 'packages/tria-web/src/types.ts': (38122, 'fb0852626873c0e40d6e953070798567a90f2bd1fc67c11b2ac57d08f5a4d383'), 'scripts/npm_consumer.py': (112854, '219bafcdc2f541dd9d31aa044432bf7075f7a9a29a73926d1592e8f88c3474d7'), 'packages/tria-web/test/r74-draw-hits.test.mjs': (11707, '07bdfab084b9f983a04e7f5e3c8de35e4ae23a7e6335ef3e6988f0b58feeb3b9'), 'packages/tria-web/test/r74-draw-hits.types.ts': (939, '86090c112ede61437c20d66d76a9ede44d13dd9cf6c2a11aa04206085c405837'), 'scripts/verify-r74-draw-hits.py': (13992, '053824623d94fa27661c03eee991c44f8d811dce0c1c55d9edeafddb4fbf440b'), 'crates/tria-wasm/src/models.rs': (59108, 'dfebfe3e401a477b9f718d2839ed9b86de98b4c602a917af4c2e6e0b26464630'), 'crates/tria-wasm/src/models/r74_obj_sidecars_controls.rs': (11578, 'a93b0fb2da355bf4f9dc15c8b30141caa721a96e3c80798423cfee8a8c09f1e4'), 'crates/tria-wasm/src/models/r74_obj_sidecars_tests.rs': (9521, '06b796957226924140ab6f58e48941550b4f775cfcd05612b75244e7ecb82bda'), 'packages/tria-web/test/r74-obj-sidecars.test.mjs': (13985, '6664fcd6fbf2ae386be4c3da40ede0b69aeb7d023ee38952b6e0832d28e5dba4'), 'packages/tria-web/test/r74-obj-sidecars.types.ts': (898, 'd4d3e89e7efb2119ef5a02b6997b165278d577d7d0bf84b2a104f07b9ad9c81f'), 'docs/ASSETS.md': (96546, '033ce7bfd2a9c0f215f4e0151182e6e16377e435cca4f7ae3ee932f87c42e8ab')}

R75_SOURCE_PINS = {'crates/tria-wasm/src/graph.rs': (38361, 'f258a609e31a9efe46075e6c2dc5e65c422a19723f318ccef9b77e477d5a01fd'), 'crates/tria-wasm/src/geometry.rs': (35317, 'bb010759a0f5e537ba4f8b9ee3779afe1b09ab5f9beac48adb56cce4117169da'), 'crates/tria-geometry/src/formats.rs': (77834, '936f3a1378201aab03cb086afd3f3dbb005dcb75ed5ee9d34b6c258b9324359d'), 'crates/tria-geometry/src/lib.rs': (1470, 'f1acf695099992edf7c365281874efa15d1e22675d28d6152d95326e1ede7510'), 'docs/THREEJS_REFERENCE.md': (30281, '496a08e4361a06385357c5b6e8ee1ca09cf898e61c904617a2fce583075f291f'), 'docs/ASSETS.md': (96546, '033ce7bfd2a9c0f215f4e0151182e6e16377e435cca4f7ae3ee932f87c42e8ab'), 'packages/tria-web/README.md': (83525, 'b884e41dbdd5baee98fb916bf83fd7d4aae55ae90c930129437d23d7e1638dcd'), 'packages/tria-web/src/engine.ts': (113111, '7555bf258eaf20b3891f09e4abf31bb054ab607f982f9b247dde1f5e8137d1d5'), 'scripts/npm_consumer.py': (112854, '219bafcdc2f541dd9d31aa044432bf7075f7a9a29a73926d1592e8f88c3474d7'), 'packages/tria-web/test/r75-geometry-at.test.mjs': (14669, '1cf192a6616d059376cc473e38f2832914172b37f7154745c536356cd6953b6e'), 'packages/tria-web/test/r75-geometry-at.types.ts': (655, 'b3e115ac536bb4775bc812589d64b5a0bec26b086bf8385d30a3173c96e57809'), 'scripts/verify-r75-geometry-at.py': (14519, '3040d9f2ea731a2f88fbb30eb0e16edd0fc9290ed20c2c930255a55b998b7e18'), 'packages/tria-web/test/r75-ply-geometry.test.mjs': (16228, '746285476b4cca744d74188b0bc2487aa4cdd73ce1c92792c53b7576380802c8'), 'packages/tria-web/test/r75-ply-geometry.types.ts': (773, 'ea134fbd42b7a258de6c17271757112601986ddd3a1cb12c74a99c0988b7577b'), 'crates/tria-geometry/tests/r75_ply_bounded.rs': (6432, '4456749ea9cdbbb0b36c763176a349fcdac25088776a4d27a3dcbfa05fa3535f'), 'crates/tria-geometry/tests/r75_wide_ray_nearest.rs': (10959, '4bfa341c4b5c27cf95364226e7637a3b43e7f1ce95e376569c5130c7f7c82ce8'), 'crates/tria-wasm/src/geometry/r75_ply_controls.rs': (10492, '024848247505e169db966478d55f4b4a00f6125f646e9c797305e7e72708b3ac'), 'crates/tria-wasm/src/geometry/r75_ply_import_tests.rs': (5814, 'd5a8d308c3af26f2d7153f9e7dbd17ba0d4296cd7d6d1c3287182ab0b5224dbb'), 'crates/tria-wasm/src/graph/r75_geometry_at_controls.rs': (7724, '4a6df6e0d2a76923ef5566a24581be5622e4637598e8b70f53d65b11d666016a'), 'crates/tria-wasm/src/graph/r75_geometry_at_tests.rs': (8137, '416a78ffb6bd53c252bbfa9c76d44d0d5d30cbeaee68e985f8ba4e21cc128796')}

R76_SOURCE_PINS = {'crates/tria-wasm/src/geometry.rs': (38474, '8106009004a798f15d081f1cfd5b38febbf2c9ce3bf6d6c658b39cf7f86da1c3'), 'crates/tria-wasm/src/geometry/r76_position_range_controls.rs': (6841, '476e3471344eb7a6326591645e04070b742cc8d8685232eb284bb6189795d0c6'), 'crates/tria-wasm/src/geometry/r76_position_range_tests.rs': (7119, 'e9a247761aa1bd4161ae457a10c5c730665ab49580cebbc5453f8e7705e46ae7'), 'crates/tria-wasm/src/lib.rs': (46971, '196ac7ec8f30d4734665d13e27fcf74c1d04b368963318369e315eb30ec5b6ae'), 'crates/tria-wasm/src/r76_spz_controls.rs': (6899, '97fe83c1744eaba83faf1fc88d2286a21fdfe0e41c2204eb895dbe66a11d451e'), 'crates/tria-wasm/src/r76_spz_tests.rs': (5028, '29d6ba10c16e9e0f97e0c6bee769ce78cd491ad932aaa4132f4de2b471cf628a'), 'docs/ASSETS.md': (97244, '263217577beec5f3ed8ab03e2c1e46174ceb8a1a690e32323eb3a168fc92828a'), 'docs/EXTERNAL_ASSET_WORKFLOW.md': (16869, 'c803e9201f543dda34ec2d48235e1863a0f31bcf9c5acabe7dfa5e48aa836768'), 'docs/THREEJS_REFERENCE.md': (31036, '008623fa7b6cb1e4981521fbd04f9dd029b42ab20d0dd461c4c056d9bd293d73'), 'packages/tria-web/README.md': (85853, 'e91c08a772dd8f4cb73bf35719d38dd36bae7d1d7107bd44bb868240525fe069'), 'packages/tria-web/src/engine.ts': (116514, '64789b2010f755a9a95a9951a67f00bcd4ceced89419695006313ef71d98a283'), 'packages/tria-web/src/types.ts': (38536, 'f5580adfd6398e0f91f1aa02232b6eeaadb3d437faf06d099d7f8a2afe51ff95'), 'packages/tria-web/test/r76-position-range.test.mjs': (11593, 'c2e6a01d0211d8c5bbddca64c00bb775d3fcb9b30fd0a6aef38d9089610f0d07'), 'packages/tria-web/test/r76-position-range.types.ts': (747, '52538f7be9c8642bdd8631c6e1fbb501c20b9b46123f045b9adeb4831b7c41ce'), 'packages/tria-web/test/r76-spz-v3.test.mjs': (11163, '00d9110e42186bd77293d2e6888952825a48241fc4a800e38af63338c87c5ef4'), 'packages/tria-web/test/r76-spz-v3.types.ts': (377, '21d8017589f1aabf7109fdd063b20c742c254fd08a5bb221d7ebacb5ab35b79e'), 'scripts/npm_consumer.py': (119289, '1746b8b1aafd58f76bf5ce13798f014a5626c26e9fa7a64fc3f61501568e4d01'), 'scripts/verify-r76-position-range.py': (13747, 'a4220d361a0a357320961d6ea545829602864e5e5b6dbb89ee6f7caedd21e3fb')}
R77_SOURCE_PINS = {'README.md': (16517, 'a121d3831bb75cfe0654e694d261b4fdaeaf3c815c7c2bcbee392a6441fdbe26'), 'apps/studio/node_editor.js': (16451, '69e6dba521fe67ee496794d31a9802f1884ec473dac087cb315aa3cfaa71adf9'), 'apps/studio/src/lib.rs': (68028, '24e3d82542b12d4e2d112c940b063cc9b3d58faa71718153b75e268f6fe7ae7c'), 'apps/studio/src/r77_shader_editor_tests.rs': (6194, 'f2e73b163c2e95c1ff2f2a5da9223ee646849599808851ea456df282577b06cc'), 'crates/tria-geometry/src/formats.rs': (81365, '383a5e7039ca6039736c76710191faeada33f517934ece1e21f0c336034178d1'), 'crates/tria-geometry/src/lib.rs': (1486, '81257150b35902f2ae05a97ccb0b88d817b52c809071fa2a77a68cb683b90f05'), 'crates/tria-geometry/src/tools.rs': (33196, '1fe483b90939138ebd9b797b972d0ae2a79f5e5874b3f3c8ff46d49a6112a4a5'), 'crates/tria-geometry/tests/r77_reflected_affine_bake.rs': (12585, 'bfe1217ca7e2d95f88e9482247b19a0df3a1dab202b31bd008fa0991067aedb7'), 'crates/tria-render/src/depth_only.rs': (5033, 'a899c9d7db6487ec12c8fcfd30f45e42548a1d41d1c6264d528d82bc3f51e8de'), 'crates/tria-render/src/lib.rs': (3164, '94a6fe28d36b35b8bca6d951dc978a828f50c572f7e82d21cc155fa81ece9596'), 'crates/tria-render/src/raster.rs': (218935, '679270fa3b503bbb4b1779ed0de20123d9eca91351932da569e74f18ec28fddd'), 'crates/tria-render/tests/r77_depth_only_api.rs': (352, 'c200fec6e6861151a96700878738599c2cbe493b0d91a9b141310f5bd0feea16'), 'crates/tria-render/tests/r77_depth_only_desired.rs': (9071, '34b782138241d9d6c28ac01f5b700fa78ed5a40c53a208c151b772b0a4bb4f7d'), 'crates/tria-render/tests/r77_depth_only_legacy.rs': (1892, '0e5cbecc009491f8ef943b5dd5c69f498498db1e7943fe1f3dfa72703625cb93'), 'crates/tria-render/tests/r77_depth_only_support/mod.rs': (15492, 'a063f0d7f5c7c31146356cd897312600dfc4c1457f2fd6358641ecc9e669a9d8'), 'crates/tria-wasm/src/controls.rs': (15579, 'f6d35715b6edbe471be1c3f032e9ea6232e65c9a9ef6bf8940a987e01bc29ca0'), 'crates/tria-wasm/src/controls/r77_ortho_bounds_controls.rs': (6691, 'cc299a9a279a5e1bb7cc02cfac9805eef257b81a8973b281dd6d2253455645c0'), 'crates/tria-wasm/src/controls/r77_ortho_bounds_tests.rs': (7040, '95aa1b5ee5da2004d6168a393dc4244dcb9c78739d4f5e7b4e7b8a42b0ab1ac6'), 'crates/tria-wasm/src/geometry.rs': (39176, 'b3008f0bafe24837bab96fca821fb0cf0bf8ae53756c9b990e1a7847e30469d9'), 'crates/tria-wasm/src/geometry/r77_ply_export_controls.rs': (7957, '4a4ec393d1a6e03d6516fc4804b4f70bd3c9154e21a9b82bef3ff6c5fe0380eb'), 'crates/tria-wasm/src/geometry/r77_ply_export_tests.rs': (7820, '3afabe4e3bb3dd5516e729eed883b85290e11fa3f9aae9a4064d86167fd7ad44'), 'crates/tria-wgpu/shaders/opacity_map.wgsl': (937, 'f447000de90b783d0ab6340650636a6c74c9c83102b18bb437fe0017cc6336af'), 'crates/tria-wgpu/src/baked_lightmap.rs': (22747, 'e55be5056e1b8b940fa55445de4e9df967bdf27756f0c8ded5d25eafb061931d'), 'crates/tria-wgpu/src/gpu.rs': (238075, '24851bb8ed1823d60312f53dee9fef47c187fdade902347c557ce175943efea7'), 'crates/tria-wgpu/src/lib.rs': (1654, 'be986ff8724d96fac340a38ca941a1413d8221fbea345ad7c4aaac8f3bd5fb73'), 'crates/tria-wgpu/src/opacity_map.rs': (13519, '9406ad03b4deae0d2371833c99a84de466355b353a952342c491fdb9fe1d501b'), 'crates/tria-wgpu/src/scene.rs': (142580, '8f5278a640056a480f9f942f1b2ea8e53cc0bc3e4d6c665730eef9f430f29532'), 'crates/tria-wgpu/tests/r77_gpu_opacity_map_desired.rs': (1598, 'e9ee5c28d6559c818b12dd947cbeccb10cf9566b3ce09237a00d2b4c3983cb42'), 'crates/tria-wgpu/tests/r77_gpu_opacity_map_legacy.rs': (384, 'd149810c74ec10e27d0dac307836b7c6c87d11f6168b3664f5b720969c827aa2'), 'crates/tria-wgpu/tests/r77_gpu_opacity_support/mod.rs': (27904, '1f6649ae38bc5e8da459d8e342f44161f8a6ee8054eb12e3df03ff30413fb6de'), 'crates/tria/src/lib.rs': (5567, 'bab77ff1c74ebfb2c113b66e4dcf5a3a29ed8d61225cb39e71a20591c4c96093'), 'docs/ASSETS.md': (98038, 'cf00369d42d821f4a5d516f89a8c5375cdfd700e4abd2661a907fe865596f5f6'), 'docs/CPU_DEPTH_ONLY_DRAWS.md': (2964, 'd7e0b6d6f6e52f727a1ee364f2e63b61a7739e33350a9a6e6bb0481078ff6ca0'), 'docs/EXTERNAL_ASSET_WORKFLOW.md': (17259, '895aff9412938b4e81bcfbb5f5e3f048005854471ef7350a05d0a667d0f66f6c'), 'docs/GPU_OPACITY_MASKS.md': (3042, 'a837ed2f846423d63782598f1ab1474914ccb133b0821102f8b03281e39f7c10'), 'docs/POSITION_MORPH_AFFINE_BAKE.md': (3698, '7b30a2b6747d01ee10b013617c294fb94d220c72efd2a55aa8f241b62cc89231'), 'docs/THREEJS_REFERENCE.md': (32600, '6e7c01787dfdc87660612350692064902fa5311ea3b12a638f6329dc3159bcb5'), 'packages/tria-web/README.md': (88550, '00a988fb51cf71ec64bd69980d450b5c78f858f6ec405dc93632cc554fddaf50'), 'packages/tria-web/src/engine.ts': (120062, '9342aed18ae348d23d598454dc8ab260beb3d27ad8d76b9820fd1906069732a0'), 'packages/tria-web/src/types.ts': (39513, '23415ae3f82f1fce582b600b83c98b87b1fe704ed2f6c2de51e3fb3efa78d82e'), 'packages/tria-web/test/r77-orthographic-bounds.test.mjs': (14466, 'b3af38a216351ed7a10d161176e6ecbe5f7a9ce1f571c7c2ace2e84ea2097741'), 'packages/tria-web/test/r77-orthographic-bounds.types.ts': (1372, '38d07f916ca4e68199887fc9927874092b0977de44a6d31456b2d29f465acc74'), 'packages/tria-web/test/r77-ply-export.test.mjs': (10996, '091642c7fbf68b0d03161d07e6e84fb43200970a92231098a8ced4c1ba103dd3'), 'packages/tria-web/test/r77-ply-export.types.ts': (563, 'c2c495f39624d99f85c7b8e222257773a5c2b437a68dbe6f1113ccc4875bd8cd'), 'scripts/npm_consumer.py': (124858, '7b416fe857ed6af738b8c3c961b6ade00165b285a2d761e4c78144b510ad92e3'), 'scripts/r77-studio-shader-editor/shader-editor-browser.cjs': (16153, '6afc66a5f0ee118e2dd561dbb4056c2fbf1fdfc7ea62f052ef8b9ca6aaebbbc7'), 'scripts/r77-studio-shader-editor/verify-shader-editor.py': (17421, 'daf875d87688ff09cb5a7169bbc790050515e38786cb01f7f608ecbb962906a1'), 'scripts/verify-r77-orthographic-bounds.py': (14269, '53b2173777dc87986654cc1b28ebc3efabdc5742c570cc76c0bb390438806bfa')}
R78_SOURCE_PINS = {'apps/studio/index.html': (96998, '77ab707dd4e0a5b3607d6129b6df2f1cd9f29646ca2355f479b81bc5822bfc3b'), 'apps/studio/src/browser.rs': (19722, '20054ba94bdd5d6b5ea0efeabad4c5af590d7b8b8dbc19b4f7257489479dc909'), 'apps/studio/src/lib.rs': (68890, '921bcf3bd150d7550d97268509ed966ffb4d4d006e05310e3faff2e8442ab24a'), 'apps/studio/src/r78_gizmo_controls_tests.rs': (8689, '8d9b757d989cc79c768c9cb2685d02053faa8eee402b302e5586e67b19c9e0f0'), 'crates/tria-geometry/src/lib.rs': (1519, 'e628393b4c4a182b412cd427b7be5ad437d0afdbea84114a96bfa249ad3a7243'), 'crates/tria-geometry/src/pcd.rs': (15261, '49476f2c33a1c0b617e001cd8ca3d7473a5bd2770545d41a99c65094794c9c97'), 'crates/tria-geometry/src/tangent.rs': (11233, 'f05735631684a6129ec8c9f5b034213e30314fdf260eec9b91558443b55bfbf6'), 'crates/tria-geometry/tests/r78_uv_chart_tangents.rs': (9519, 'f176c4a67b9bcce704ade36dd0faaa57720d90650172772a99e62962170119ac'), 'crates/tria-render/src/additive_blend.rs': (6376, '8fc211006ad8f75486ed74d5f90469c81fef45b734409c19481e83a34d37e823'), 'crates/tria-render/src/lib.rs': (3231, 'deedd0e460f05dd11ce3a11fd3579bed386ac523ff8c542eefdfbedb06196479'), 'crates/tria-render/src/raster.rs': (222743, 'ac4bdd3405e09fd6ef44c2432a964bbab29b7aa5c6e159d7118add567cc1fe2e'), 'crates/tria-render/tests/r78_additive_mesh_api.rs': (363, '7d13c7448e927b952e0573d64efe46bed0da05b996dd903ea07a7fa48315c56e'), 'crates/tria-render/tests/r78_additive_mesh_desired.rs': (12889, '46f850d3fb9a2df3b09e19bb2604e6cd1f36fa65689b868138e3bc253a16ada0'), 'crates/tria-render/tests/r78_additive_mesh_legacy.rs': (2048, 'bf926acc20067cf9e02188d27e60c19b11f61f76128ddad79e219ded6ee9995e'), 'crates/tria-render/tests/r78_additive_mesh_support/mod.rs': (16812, 'fa26bcfa73b9835bdde50ac88bdb84691a9bd04f9797b2848a4d306f175b6516'), 'crates/tria-wasm/src/graph.rs': (40614, 'b9b60154872f060d275fde3ebacb432076c97edd6de6bfe06782ac072a781c16'), 'crates/tria-wasm/src/graph/r78_raw_point_pixel_controls.rs': (10035, '8fd4d4324c1b2b823a578f4346f8243ed17c9aeb3e6f2089f3ee74b31dab54dd'), 'crates/tria-wasm/src/graph/r78_raw_point_pixel_tests.rs': (4814, '323960193be60b2bbc969c8e79515b1b04713e87528ec3a5f6f6699ddc7f417a'), 'crates/tria-wgpu/src/depth_only.rs': (13907, 'fa3eb4282e3d427a47af4c8de00735e4ca5401b4a6d4c28ea9208ce154c2a76b'), 'crates/tria-wgpu/src/gpu.rs': (245128, 'a1bdab4ab08003505de9480ddf8c2869c8651290372568d571b02c2087349f86'), 'crates/tria-wgpu/src/lib.rs': (1745, 'd22b731437d228ee37c16ee54d8547b3751bfe61ea0eb2072154a37583d46878'), 'crates/tria-wgpu/src/scene.rs': (143538, '9556bddbfdd4699027939dcf4ec46396fdf5f93d52bf3522deffdc8c9eef4cc7'), 'crates/tria-wgpu/tests/r78_gpu_depth_only_desired.rs': (1123, '57fb0c7747715382f95d3e645c243bd6511c69f65b1fab7d552d9a41e8881e5d'), 'crates/tria-wgpu/tests/r78_gpu_depth_only_legacy.rs': (390, '4f09edea06866daefd6c13ce10f4dc3ba2036dcaa9c9c4f921335d9fe41833c5'), 'crates/tria-wgpu/tests/r78_gpu_depth_only_support/mod.rs': (25179, '751c94b9d108cad45463af90749b0cbc3033ee4f16fe2db1e2f9309754142dac'), 'crates/tria/fixtures/r78-pcd/plain-ascii.pcd': (176, '555460fd0372a8ec315b81e4ad78c9baaf68f382ca6bcb965cf219e6d4dd9ed5'), 'crates/tria/fixtures/r78-pcd/plain-binary.pcd': (167, '34d4073bd2d7c0d6526f2523cac474b3402fa7ac1b7ecd8d038b300f6c3d54f9'), 'crates/tria/fixtures/r78-pcd/rgb-f-ascii.pcd': (358, 'cbc2bd839ddd5a2dd2d845a1c7d9597d8070f92bd5fbb2d1fdd3c6e37d152665'), 'crates/tria/fixtures/r78-pcd/rgb-f-binary.pcd': (328, 'b47ddeb1755c83e73f80188e17febbca5c627773fc8ac4da218fb4c2d6ed10bb'), 'crates/tria/fixtures/r78-pcd/rgb-u-ascii.pcd': (325, '0f9b1d79239e41fae924f5d81102e8f48bce93c03a6837f0a7e3f1f329e38dcf'), 'crates/tria/fixtures/r78-pcd/rgb-u-binary.pcd': (328, 'b95329e1c1ad259156e173507c0324a81223a2b6e32e76f1dae778621f2a8f89'), 'crates/tria/src/lib.rs': (5590, '4bed7589ebad46c0ba300e46f5306cbeab3d4b2103a946f25c98427a8ed24085'), 'crates/tria/tests/r78_pcd_desired.rs': (6977, '4f553cb44938231501d29dabdef40c60d85fa91444166a530fff36c9a6308466'), 'crates/tria/tests/r78_pcd_legacy.rs': (667, '27a363d0385ea93c06d6c6be32007249767d609af6c21d2364e72db60d5bb040'), 'crates/tria/tests/r78_pcd_support/mod.rs': (9031, 'a5ae8e15e1771a4c1e29d41b7f6b7b6c101e6159996c5cc771b206c329b08f54'), 'docs/ASSETS.md': (100684, 'cc0e8df2b61a337dd0da1bc2543ff40078c2588a879b73b3b2956b0145d51e1e'), 'docs/CPU_ADDITIVE_MESH_BLENDING.md': (3451, 'a6ed41f48af426c27a53b564b39b3dd0887bbd176f04e7a325a8a520cb4992f9'), 'docs/GPU_DEPTH_ONLY_DRAWS.md': (3580, 'c604cd59615764535e02b99803fe803d4a80b0aaf6ed94d61151469f1d16bfdf'), 'docs/RAW_POINT_PICKING.md': (4311, '5ff41fedbb589f9a89812adaf2ac2f1fa1401d9772a4f20f9fdeae672bf2c123'), 'docs/THREEJS_REFERENCE.md': (33255, 'debaad29012a5ebb2372c8efda77cef66f7afc011b90d9e0cb6e16d4c203d6ca'), 'docs/UV_CHART_TANGENT_GENERATION.md': (3348, '7356bbfe3b2b3e4aacf446e4169cd8d0d9a8cd7b268324cbc0b4b0784194e341'), 'packages/tria-web/README.md': (90071, '42fdda085a039cdf90b5b9a8f1fa4f0f6fe8ee3b3bb21dd49bb3b7887df462dc'), 'packages/tria-web/src/engine.ts': (121783, 'b4a943315203a8c52ea9a6ff13125fb1b68624fad386e444733df2e8693001c6'), 'packages/tria-web/src/types.ts': (40236, 'f1d170715121fb47ca5637fd55aeb400f1ad5e757fd7412a09052deb4c3ddb5d'), 'packages/tria-web/src/views.ts': (2585, '9c89bd490e897d4ebe651fb0ca86b5bb907eb492a7aa834e5568e3dae0555cb2'), 'packages/tria-web/test/r78-raw-point-pixel.test.mjs': (11269, 'dc2e7d30835b5898b89e48b2a668ef38e1407b20ad7797084eb4df6cf6699d48'), 'packages/tria-web/test/r78-raw-point-pixel.types.ts': (842, '217fb15a962c96b5672c35776294da1a9c41a8b287db8d6ccfc2ed5c9b8e0784'), 'scripts/npm_consumer.py': (127760, '0b11e6e4657cf2347147e42cdc5cba762d93b9e6e00ebde3c3d54abe216e4a4e'), 'scripts/r78-studio-gizmo/gizmo-browser.cjs': (22479, 'f6c626e90cf4df0e46e5cbf8b2c04943b9737a44a0c44e519169246d36f4aea4'), 'scripts/r78-studio-gizmo/verify-gizmo.py': (20198, '3899a9f29504114cb83da7c536ae74377cbfb97e944b3bdda28720af0b7ad324'), 'scripts/verify-r78-raw-point-pixel.py': (14100, '03d388c868f967cb6def185691f722b01816b8b1ce4187bd08573d255801c871')}
R78_EXACT_SOURCE_CHAIN = [{'commit': '35034aeed9ebe88c396dc40a7f95110522b4b03b', 'tree': '9a4acaa8221c3abd5204d3f3c2e78b62ca0c62c3', 'parent': 'ca01ede01161b7949b21c2042e667687a916ae67'}, {'commit': 'ca01ede01161b7949b21c2042e667687a916ae67', 'tree': '9a8198cc405fcd0783657d3a115e530511329fdd', 'parent': 'e403ee71bb84074e0be9cdc7a53a1937520e26aa'}, {'commit': 'e403ee71bb84074e0be9cdc7a53a1937520e26aa', 'tree': '174b9c3d692a9625befd116214b84792417cc4e0', 'parent': '23be97ba7bf73a95b1c237712fbca968f81b9129'}, {'commit': '23be97ba7bf73a95b1c237712fbca968f81b9129', 'tree': '3fcac4697ad0be97afe9bbaa6ceca51f7786c8fa', 'parent': '860977d59977eb43b973dde5b2b6e5995aa0b95c'}]

def validate_source():
    """Recompute tracked source closure and compare every file with direct Git."""
    sys.path.insert(0,str(ROOT/"scripts"))
    from artifact_inputs import input_snapshot
    from package import project
    parent=os.environ["R78_EXPECTED_PRODUCT_SOURCE"]
    tree=os.environ["R78_EXPECTED_PRODUCT_TREE"]
    req(git("rev-parse","HEAD^").decode().strip()==parent and git("rev-parse",parent+"^{tree}").decode().strip()==tree,
        "Wrong exact R78 normalized parent/tree")
    chain=R78_EXACT_SOURCE_CHAIN
    req(chain and (chain[0]["commit"],chain[0]["tree"])==(parent,tree),"Exact normalized R78 source chain start")
    for index,row in enumerate(chain):
        req(set(row)=={"commit","tree","parent"} and git("show","-s","--format=%H %T %P",row["commit"]).decode().strip()==
            " ".join((row["commit"],row["tree"],row["parent"])) and row["parent"]==(chain[index+1]["commit"] if index+1<len(chain) else BASE),
            "Exact immutable R78 source ancestry row")
    pin,count,names,delta=final_inputs()
    snapshot=input_snapshot(ROOT,{name for name,_ in project(rebuilding_web=True)},"web")
    files=snapshot["files"]
    req(len(files)==count and ch(sorted(files))==names,"R73 input membership changed")
    req(snapshot["sha256"]==pin==ch(files),"R73 exact source closure pin mismatch")
    for name,digest in files.items():
        req(h(git("cat-file","blob","HEAD:"+name))==digest==h(git("cat-file","blob",parent+":"+name)),"Direct Git normalized/source differs: "+name)
    old=accepted_old_binding()["inputs"]["files"]
    actual={"added":sorted(set(files)-set(old)),"removed":sorted(set(old)-set(files)),
        "changed":sorted(n for n in set(files)&set(old) if files[n]!=old[n])}
    req(actual==delta,"Unexpected direct source input changes versus accepted R77")
    grouping_script()
    unique_script()
    texture_lesson_script()
    index_sdk_source()
    normal_sdk_source()
    scene_json_lesson_script()
    material_clone_sdk_source()
    transform_snapshot_sdk_source()
    texture_clone_sdk_source()
    merge_sdk_source()
    affine_sdk_source()
    texture_colorspace_sdk_source()
    normal_repair_lesson_script()
    for path,pin in {**R73_SOURCE_PINS,**R74_SOURCE_PINS,**R75_SOURCE_PINS,**R76_SOURCE_PINS,**R77_SOURCE_PINS,**R78_SOURCE_PINS}.items():
        data=git("cat-file","blob","HEAD:"+path)
        req(data==(ROOT/path).read_bytes()==git("cat-file","blob","HEAD^:"+path) and (len(data),h(data))==tuple(pin),"Exact R78 owner source/fixture "+path)
    return snapshot

def parse_sdk(text, count):
    lines=text.splitlines()
    for key,value in (("tests",count),("suites",0),("pass",count),
                      ("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        prefix="ℹ "+key+" "
        req([s for s in lines if s.startswith(prefix)]==[prefix+str(value)],
            "Wrong source SDK test outcome: "+key)
    return lines

def parse_tap(text, counts):
    lines=text.splitlines()
    req(lines.count("TAP version 13")==len(counts),"Wrong canonical TAP block count")
    for key in ("tests","pass","suites","fail","cancelled","skipped","todo"):
        expected=counts if key in ("tests","pass") else [0]*len(counts)
        prefix="# "+key+" "
        req([s for s in lines if s.startswith(prefix)]==[prefix+str(n) for n in expected],
            "Wrong canonical TAP outcome: "+key)
    req([s for s in lines if re.fullmatch(r"1\.\.\d+",s)]==
        ["1.."+str(n) for n in counts],"Wrong canonical TAP plan")
    req(lines.count("Packed strict declarations passed: Bundler")==
        lines.count("Packed strict declarations passed: NodeNext")==1,
        "Missing strict installed declaration mode")
    return lines

def markers(lines,prefix):
    return [json.loads(line[len(prefix):]) for line in lines if line.startswith(prefix)]

def parse_lessons(text, scopes):
    out=[]
    dec=json.JSONDecoder()
    for match in re.finditer(r'(?m)^\{\n  "scope": ',text):
        obj,_=dec.raw_decode(text[match.start():])
        if obj.get("scope") in LESSONS: out.append(obj)
    req([obj["scope"] for obj in out]==scopes,"Wrong canonical installed lesson coverage or order")
    return out

def reparent_expected():
    shear="081c908e74e55c19f3081c603c2edc469cbcddbf630416274d37fbaf8130943e"
    ordinary="a36d9e7d61cb62444065f06c49610d685cf9fb6adca3cca13efa66ad1366b9fd"
    rows=[]
    for entry in ("CPU","GPU-capable CPU"):
        rows.extend([
            {"entry":entry,"case":"legacy-control","results":[
                {"reverse":False,"partial":True,"normalizedShear":0.6,"rgba":shear,"worldAndPixelsStable":True},
                {"reverse":True,"partial":False,"normalizedShear":0.6,"rgba":shear,"worldAndPixelsStable":True}]},
            {"entry":entry,"case":"valid","prior":ordinary,"grouped":ordinary,"promoted":ordinary,
                "stableIds":12,"callerOrder":True,"noOpExact":True,"sharedResources":True},
            {"entry":entry,"case":"atomic","prior":shear,"after":shear,"failed":9,
                "emptyNoOp":True,"unchanged":True,"normalizedShear":0.6},
            {"entry":entry,"case":"raw","prior":ordinary,"deniedRaw":0,"healthyRaw":1,
                "invalidLists":11,"invalidParents":7,"actualCrossRealm":True,"rawAtomic":True,"rawPromotion":True},
        ])
    return rows

def clone_expected():
    original="8d8a901716d7a650fc9e956b8ae3e961780694c9e5502fb5e5b1f5ed91917e34"
    raw="fe00c7afce24616ad47aa7077bca679ac744dfa0ee77143b2096d93883efcdaa"
    imported="a77d8ecb964ce1a67522b986e808a1d748653bc98388c885e4bb037423fb93d5"
    retired="f8b47f108f65696d1733a4b00542527bb701172aea749f675fad9cee7dbdbdc1"
    rows=[]
    for entry in ("CPU","GPU-capable CPU"):
        rows.extend([
            {"entry":entry,"case":"legacy-control","original":original,
                "lossy":"2128e2b21b3bd7f89534634923561a061752bcc4aaed228c5f38da79f4e3c122",
                "sharedEdit":"7098a9a9e6da034e7e5936cd0d8c343e7d742ecb0423dea46e06451d820c9484",
                "sharedBefore":True,"partialReadbackLosesStreams":True},
            {"entry":entry,"case":"editable","prior":original,
                "cloneEdited":"c9f01d954505a95a52bc1851758f0cc982a31de5413c136d84f379cd689c58ec",
                "sourceEdited":"39dfaa993267f83afd9ee0db271bf28ed94d2f423da5294991955e6ad6c77d99",
                "retiredSource":retired,"independentIds":True,"sourceRemovedCloneAlive":True,
                "bothReferenceProtected":True,"wholeReferenceExact":True},
            {"entry":entry,"case":"raw","prior":raw,"topologies":["lines","points","lines"],
                "invalidLists":10,"invalidJsRawCalls":0,"staleNativeCalls":1,"healthyRawCalls":1,
                "rawCloneAfterSourceRemoval":True,"cachedPrimitiveUnchanged":True},
        ])
    rows.extend([
        {"entry":"GPU-capable CPU","case":"imported-static","prior":imported,
            "afterModelRemoval":"4569357a0094764f0ddaceae1f01345a3e8118bf761d48f0118564f0dcc8ec22",
            "edited":retired,"sourceRetired":True,"materialRetainedWhileUsed":True,"referenceExact":True},
        {"entry":"GPU-capable CPU","case":"deformation","prior":imported,
            "declined":True,"unchanged":True,"healthyClone":True},
    ])
    return rows

def texture_expected():
    original="df6999ab586393a6881894c0fb2411fc5dc9eb0847804623a302efc8e5e2456d"
    repeat="f1c93389d544aa2ba06d1fa974973cdb51582f031fc666d036b4d0c399c9d444"
    edited="e70ec269f13d39e50f7e8ca7367ae635af465c235663bf3cc48053cda9a4d1c2"
    rgba="0598ae48756ae51b19dc71a423fff4b76c6521bd12fe70267a4dfc642b6d5026"
    alpha="1b5adfe8b61fcfa6ba83a5a44b4644cd3eac975a26ddff33ff88971681c6db2d"
    new_rgba="093d1ed6cbe6f40559a3056dc19320795c2eebff6b73f3c65fd594caeafa18e5"
    imported="affaaad7917ad1b4ce047face78dd0fa3497cab3a0efd0f339705657169bf6cc"
    png="fa1726fb5372d7d859cd7a79b57f1a9b38a7e0df976b043d498927b3ade1f2de"
    gltf="bee68ce208fc2a588ab33e7ca0e3efc3e6463399cc9fec6797457f02e364ad38"
    rows=[]
    for entry in ("CPU","GPU-capable CPU"):
        rows.extend([
            {"entry":entry,"case":"prior","original":original,"repeat":repeat,
                "inputOwnership":True,"sharedBindings":True,"exactReference":True},
            {"entry":entry,"case":"stored","prior":original,"rgba":rgba,"alpha":alpha,
                "nonAliasing":True,"unchanged":True},
            {"entry":entry,"case":"edit","prior":original,"changed":edited,
                "oldSnapshot":rgba,"newSnapshot":new_rgba,"sharedBindings":True,"exactReference":True},
            {"entry":entry,"case":"denials","prior":original,"boundaries":[0,15,16],
                "unsafeCalls":0,"retainedBytes":alpha,"unrelatedOwnerHealthy":True},
        ])
    rows.extend([
        {"entry":"GPU-capable CPU","case":"imported-prior","prior":imported,
            "png":png,"gltf":gltf,"exactReference":True},
        {"entry":"GPU-capable CPU","case":"imported","prior":imported,"rgba":rgba,
            "png":png,"gltf":gltf,"explicitLevelZeroPreserved":True,"explicitLinearClears":True,
            "retainedAfterModelRemoval":True},
    ])
    return rows

def validate_unique(lesson,wasm_sha,size,digest,node):
    req(lesson["scriptBytes"]==size and lesson["scriptSha256"]==digest and
        lesson["nativeNodeVersion"]==node and lesson["repeatedOutputExact"] is True and
        lesson["noOutputFiles"] is True,"New uniqueness lesson script, runtime or repeat mismatch")
    w=lesson["witness"]
    req(w["scope"]=="Authored Node CPU static geometry uniqueness and independent edit" and
        w["wasmSha256"]==wasm_sha and w["viewport"]==[104,80],"New uniqueness lesson scope/module/viewport mismatch")
    req(w["geometry"]=={"vertices":4,"indices":6,"sourceBounds":[0.5,0.5,0],"cloneBounds":[1,0.5,0],
        "sourceArea":0.25,"cloneArea":0.5},"New uniqueness analytic mesh area/bounds differ")
    req(all(w["controls"].values()) and len(w["controls"])==8 and
        w["sourceRetiredCloneAlive"] is True and w["lastOwnerReleased"] is True and
        w["noMaterialOrNodeCloneClaim"] is True and w["noPosedOrSkinnedCloneClaim"] is True,
        "New uniqueness exact sharing/ownership controls differ")
    c=w["captures"]
    req(c["original"]==c["originalReference"]==c["cloneAttached"] and
        c["sharedEdit"]==c["sharedReference"] and c["uniqueEdit"]==c["uniqueReference"] and
        c["survivor"]==c["survivorReference"] and len({c["original"],c["partial"],c["sharedEdit"],c["uniqueEdit"],c["survivor"]})==5,
        "New uniqueness independent whole RGBA oracle differs")
    req(len(w["denials"])==4 and all(x["exactUnchanged"] is True for x in w["denials"]) and
        w["stale"]["unchanged"] is True,"New uniqueness rejection/retirement controls differ")
    req(ch({k:v for k,v in w.items() if k!="wasmSha256"})==UNIQUE_GEOMETRY_REFERENCE,
        "New uniqueness full analytic/pick/old actual reference witness differs")

def validate_grouping(lesson,wasm_sha,size,digest,node):
    """Independent fixed authored semantics and exact intra-run image equality."""
    req(lesson["scriptBytes"]==size and lesson["scriptSha256"]==digest and
        lesson["nativeNodeVersion"]==node and lesson["repeatedOutputExact"] is True and
        lesson["noOutputFiles"] is True,"New grouping lesson script, runtime or repeat mismatch")
    w=lesson["witness"]
    req(w["scope"]=="Authored Node CPU atomic grouping with world pose preservation" and
        w["wasmSha256"]==wasm_sha and w["viewport"]==[96,72] and
        w["noUndoStackClaim"] is True and w["worldPoseNotVisibilityGuarantee"] is True,
        "New grouping lesson scope, actual CPU module or viewport mismatch")
    valid=w["valid"]
    valid_probes=[{"at":[29,29],"rgba":[255,0,0,255],"node":"red tile"},
                  {"at":[64,40],"rgba":[0,0,255,255],"node":"blue tile"},
                  {"at":[48,36],"rgba":[0,0,0,255],"node":None}]
    req(valid["selectionOrder"]==["B","A"] and valid["destinationChildren"]==["existing child","B","A"] and
        valid["promotedOrder"]==["A","B"] and valid["idCount"]==8 and
        valid["stableResources"] is True and valid["stableDescendantWorld"] is True and
        valid["sourceGroupsNowEmpty"] is True and valid["probes"]==valid_probes and
        valid["exactFullRgba"] is True,"New grouping lesson successful atomic order or analytic probes differ")
    rgba=valid["rgba"]
    req(set(rgba)=={"original","reference","grouped","promoted"} and len(set(rgba.values()))==1 and
        re.fullmatch("[0-9a-f]{64}",rgba["original"]) is not None,"New grouping full RGBA intra-run equality differs")
    invalid=w["invalid"]; initial=invalid["initialRgbaSha256"]
    invalid_probes=[{"at":[29,31],"rgba":[255,0,0,255],"node":"red tile"},
                    {"at":[66,40],"rgba":[0,0,255,255],"node":"blue tile"},
                    {"at":[48,36],"rgba":[0,0,0,255],"node":None}]
    req(invalid["normalizedShear"]==0.6 and invalid["initialProbes"]==invalid_probes and
        re.fullmatch("[0-9a-f]{64}",initial) is not None and initial!=rgba["original"],
        "New grouping invalid shear or analytic prior frame differs")
    req(invalid["scalarControl"]=={"partialHierarchy":True,"parentOfAligned":"nonuniform shelf",
        "parentOfRotated":None,"worldAndPixelsStable":True,"rgbaSha256":initial},
        "New grouping true scalar partial-change control differs")
    denials=invalid["denials"]
    req([d["label"] for d in denials]==["aligned then rotated","rotated then aligned","duplicate aligned","ancestor plus child"],
        "New grouping denial order or coverage differs")
    patterns=[r"batch reparent node \d+: invalid transform: translation, rotation and scale must be finite and the rotation quaternion must not be zero",
        r"batch reparent node \d+: invalid transform: translation, rotation and scale must be finite and the rotation quaternion must not be zero",
        r"duplicate selected node \d+",r"selected node \d+ is a descendant of selected node \d+"]
    for d,pattern in zip(denials,patterns):
        req(re.fullmatch(pattern,d["error"]) is not None and
            d["serializedSceneIdsOrderTelemetryUnchanged"] is True and d["worldUnchanged"] is True and
            d["rgbaSha256"]==initial,"New grouping denial scene/world/full RGBA differs")
    req(denials[0]["error"]==denials[1]["error"],"Two invalid selection orders rejected a different transform")
    req(ch({k:v for k,v in w.items() if k!="wasmSha256"})==BASE_GROUPING_WITNESS,
        "Previously accepted exact grouping witness differs")

def validate_texture_lesson(lesson,wasm_sha,size,digest,node):
    req(lesson["scriptBytes"]==size and lesson["scriptSha256"]==digest and
        lesson["nativeNodeVersion"]==node and lesson["repeatedOutputExact"] is True and
        lesson["noOutputFiles"] is True,"New texture lesson exact source/runtime/repeat differs")
    w=lesson["witness"]
    req(w["scope"]=="Authored Node CPU stored decoded texture inspection and explicit edit" and
        w["wasmSha256"]==wasm_sha and w["viewport"]==[112,88],"New texture lesson scope/module/viewport differs")
    req(w["texture"]["budgetAccepted"]==16 and w["texture"]["budgetDenied"]==15 and
        len(w["texture"]["initial"])==16 and len(w["texture"]["edited"])==16 and len(w["texture"]["peer"])==4,
        "New texture lesson exact stored RGBA and byte admission differs")
    req(len(w["controls"])==11 and all(v is True for v in w["controls"].values()),
        "New texture lesson ownership/shared/reference controls differ")
    c=w["captures"]
    req(c["before"]==c["beforeReference"]==c["copyOnly"] and c["after"]==c["afterReference"] and
        c["survivor"]==c["survivorReference"] and len({c["before"],c["after"],c["survivor"]})==3,
        "New texture lesson independent full RGBA controls differ")
    req(set(w["probes"])=={"before","copyOnly","after","survivor"} and
        all(len(rows)==6 for rows in w["probes"].values()) and
        set(w["denials"])=={"budget","twoMaterials","oneMaterial","stale"},"New texture lesson exact probes/denials differ")
    req(ch({k:v for k,v in w.items() if k!="wasmSha256"})==TEXTURE_LESSON_REFERENCE,
        "New texture lesson full actual old independent reference witness differs")

def validate_index_witness(current,source_lines,installed_lines):
    req(current["sourceFixtureSha256"]==INDEX_FIXTURE_SHA and current["installedFixtureSha256"]==INDEX_INSTALLED_SHA and
        current["literalReplacements"]==6 and current["inverseExact"] is True and current["tests"]==12 and
        current["singleReadIndexedSnapshot"] is True and current["callerIteratorIgnored"] is True and
        current["invalidRawCalls"]==0 and current["nativeRangeRejections"]==4 and current["sharedBindingsPreserved"] is True,
        "Index snapshot actual installed source/guard identity differs")
    rows=current["cases"]
    req(len(rows)==12 and markers(source_lines,"R61_INDEX_SNAPSHOT ")==rows==markers(installed_lines,"# R61_INDEX_SNAPSHOT "),
        "Actual source/installed index snapshot rows differ")
    req(all(r["referenceUpper"]==INDEX_UPPER and r["referenceLower"]==INDEX_LOWER for r in rows),
        "Independent actual R60 triangle reference hashes changed")
    req(sum(r.get("mode")=="validated_snapshot" and r.get("indices")==[0,1,2] and
        r.get("rawCalls")==[[0,1,2]] and r.get("iteratorCalls")==0 and
        r.get("actualRgba")==INDEX_UPPER for r in rows)==8,"New single-read causal target rows differ")
    req(ch(current)==INDEX_WITNESS_SHA,"New complete actual causal index snapshot witness differs")

def validate_normal_witness(current,source_lines,installed_lines):
    req(current["sourceFixtureSha256"]==NORMAL_FIXTURE_SHA and current["installedFixtureSha256"]==NORMAL_INSTALLED_SHA and
        current["literalReplacements"]==6 and current["inverseExact"] is True and current["tests"]==8 and
        current["types"]=={"fixtureSha256":NORMAL_TYPE_SHA,"resolutions":["Bundler","NodeNext"]},
        "R62 source/installed fixture or strict declaration identity differs")
    rows=current["cases"]
    req(len(rows)==8 and markers(source_lines,"R62_RECOMPUTE_NORMALS ")==rows==markers(installed_lines,"# R62_RECOMPUTE_NORMALS "),
        "Actual source/installed base normal rows differ")
    req(all(r["before"]["sha256"]==NORMAL_BEFORE for r in rows) and
        all(r["explicit"]["sha256"]==NORMAL_AFTER for r in rows if r["case"]=="control") and
        all(r["after"]["sha256"]==NORMAL_AFTER for r in rows if r["case"] in ("shared","cache-policy")),
        "Independent actual old authored full image reference differs")
    req(current["sameGeometryIds"] is True and current["independentCloneRetained"] is True and
        current["storedBaseNormalsOnly"] is True and current["invalidRawCalls"]==0 and
        current["dependentAndStaleRejections"]==8 and current["normalPolicyRetained"] is True and
        ch(current)==NORMAL_WITNESS_SHA,"Exact complete new normal reconstruction witness differs")

def validate_scene_json_lesson(lesson,wasm_sha,size,digest,node):
    req(lesson["scriptBytes"]==size and lesson["scriptSha256"]==digest and
        lesson["nativeNodeVersion"]==node and lesson["repeatedOutputExact"] is True and
        lesson["noOutputFiles"] is True,"Exact scene JSON lesson source/runtime/repeat differs")
    w=lesson["witness"]
    req(w["scope"]=="Authored Node CPU static scene JSON save and reopen" and w["wasmSha256"]==wasm_sha and
        w["viewport"]==[112,88] and len(w["controls"])==8 and all(v is True for v in w["controls"].values()),
        "Scene JSON native module or exact controls differ")
    req(w["document"]["nodeCount"]==w["document"]["importCount"]==3 and w["document"]["deterministic"] is True and
        w["pose"]["moved"]==w["pose"]["restored"],"Scene JSON deterministic document and restored pose differ")
    c=w["captures"]
    req(c["initial"]==c["initialReference"] and c["moved"]==c["movedReference"]==c["restored"] and
        c["sentinel"]==c["sentinelDenied"] and c["textureAfter"]==c["textureWhiteReference"] and
        len({c["initial"],c["moved"],c["sentinel"],c["textureBefore"],c["textureAfter"]})==5,
        "Scene JSON independent full RGBA, denials or non-lossless texture control differs")
    req({k:len(v) for k,v in w["probes"].items()}==
        {"initial":4,"moved":4,"restored":4,"sentinel":2,"sentinelDenied":2,"textureBefore":2,"textureAfter":2} and
        set(w["denials"])=={"malformed","staleNode","staleGeometry","staleMaterial","staleTexture"},
        "Scene JSON analytic probes or handle retirement denials differ")
    req(ch({k:v for k,v in w.items() if k!="wasmSha256"})==SCENE_JSON_LESSON_REFERENCE,
        "Scene JSON complete independent actual old semantic witness differs")

def validate_material_clone_witness(current,source_lines,installed_lines):
    req(current["sourceFixtureSha256"]==MATERIAL_CLONE_FIXTURE_SHA and
        current["installedFixtureSha256"]==MATERIAL_CLONE_INSTALLED_SHA and
        current["literalReplacements"]==6 and current["inverseExact"] is True and current["tests"]==12 and
        current["types"]=={"fixtureSha256":MATERIAL_CLONE_TYPE_SHA,"resolutions":["Bundler","NodeNext"]},
        "R63 material clone exact source/installed fixture or strict declaration identity differs")
    rows=current["cases"]
    req(len(rows)==12 and rows==markers(source_lines,"R63_MATERIAL_CLONE ")==markers(installed_lines,"# R63_MATERIAL_CLONE "),
        "Actual R63 source and installed clone marker rows differ")
    req(current["independentMaterialIds"] is True and current["sharedTextureViews"] is True and
        current["unattachedCloneRetainedImportedViews"] is True and current["invalidRawCalls"]==0 and
        current["disposedRawCalls"]==0 and
        ch(current)==MATERIAL_CLONE_WITNESS_SHA,"Exact actual material clone witness differs")

def validate_normal_repair_lesson(lesson,wasm_sha,size,digest,node):
    req(lesson["scriptBytes"]==size and lesson["scriptSha256"]==digest and
        lesson["nativeNodeVersion"]==node and lesson["repeatedOutputExact"] is True and
        lesson["noOutputFiles"] is True,"Exact normal repair lesson source/runtime/repeat differs")
    w=lesson["witness"]
    req(w["scope"]=="Authored Node CPU base normal repair after position edits" and w["wasmSha256"]==wasm_sha and
        w["viewport"]==[128,112] and len(w["controls"])==9 and all(v is True for v in w["controls"].values()),
        "Normal repair actual native module/analytic controls differ")
    c=w["captures"]
    req(c["stale"]==c["staleReference"] and c["corrected"]==c["correctedReference"]==c["repeat"]==c["denied"] and
        len({c["initial"],c["stale"],c["corrected"]})==3,
        "Normal repair independent full RGBA, repeat or denied frame differ")
    req(w["geometry"]["indices"]==[0,1,2,0,3,1] and w["geometry"]["crossProducts"]==[[0,0,1],[0,2,0]] and
        len(w["geometry"]["expectedExportedNormals"])==12 and
        {k:len(v) for k,v in w["probes"].items()}=={"initial":2,"stale":2,"corrected":2} and
        w["denial"]=={"message":"index count is incompatible with mesh topology","unchanged":True},
        "Normal repair exact topology/normal/probe/atomic denial controls differ")
    req(ch({k:v for k,v in w.items() if k!="wasmSha256"})==NORMAL_REPAIR_LESSON_REFERENCE,
        "Normal repair complete prior actual semantic witness differs")

def current_emission():
    package=ROOT/"packages/tria-web"
    compiler=package/"node_modules/typescript/bin/tsc"
    version=subprocess.check_output(["node",str(compiler),"--version"],cwd=ROOT).decode().strip()
    req(version=="Version "+EXPECTED_TYPE_SCRIPT,"Wrong actual source TypeScript compiler")
    sources={}
    for p in sorted((package/"src").rglob("*.ts")):
        n=p.relative_to(package).as_posix()
        data=p.read_bytes()
        req(not p.is_symlink() and data==git("cat-file","blob","HEAD:packages/tria-web/"+n),"Emitted source differs from direct Git: "+n)
        sources[n]=h(data)
    req(len(sources)==10,"Wrong source TS inventory")
    expected={"dist/"+n.removeprefix("src/").removesuffix(".ts")+suffix
              for n in sources for suffix in (".js",".js.map",".d.ts")}
    paths={p.relative_to(package).as_posix() for p in (package/"dist").rglob("*") if p.is_file()}
    req(paths==expected and len(paths)==30,"Wrong actual clean emitted 30-member inventory")
    outputs={}
    for n in sorted(paths):
        p=package/n
        req(not p.is_symlink() and p.resolve()==p,"Unsafe member in actual source TypeScript emission: "+n)
        outputs[n]=sha_file(p)
    req(all(sha_file(package/n)==d for n,d in SDK_EXPECTED_PACKAGE.items()),"Changed direct product SDK source bytes differ")
    return {"scope":"Actual pinned TypeScript source emission before isolated canonical npm pack",
            "compiler":version,"sourceHashes":sources,"outputHashes":outputs}

def record_emission():
    path=OUT/"sdk-emission.json"
    req(not path.exists(),"Refuse to replace source emission evidence")
    path.write_text(json.dumps(current_emission(),indent=2)+"\n")

def validate_transform_snapshot_witness(witness,source_lines,installed_lines):
    req(ch(witness)==TRANSFORM_WITNESS_SHA and witness["sourceFixtureSha256"]==TRANSFORM_FIXTURE_SHA and
        witness["installedFixtureSha256"]==TRANSFORM_INSTALLED_SHA and witness["types"]==
        {"fixtureSha256":TRANSFORM_TYPE_SHA,"resolutions":["Bundler","NodeNext"]} and
        witness["literalReplacements"]==6 and witness["inverseExact"] is True and witness["tests"]==8,
        "R64 exact candidate canonical contract or literal installed adaptation differs")
    rows=witness["cases"]
    req(len(rows)==8 and rows==markers(source_lines,"R64_TRANSFORM_SNAPSHOT ")==
        markers(installed_lines,"# R64_TRANSFORM_SNAPSHOT "),
        "R64 actual source/installed snapshot rows or independent prior pixel references differ")

def validate_texture_clone_witness(witness,source_lines,installed_lines):
    req(ch(witness)==TEXTURE_CLONE_WITNESS_SHA and witness["sourceFixtureSha256"]==TEXTURE_CLONE_FIXTURE_SHA and
        witness["installedFixtureSha256"]==TEXTURE_CLONE_INSTALLED_SHA and witness["types"]==
        {"fixtureSha256":TEXTURE_CLONE_TYPE_SHA,"resolutions":["Bundler","NodeNext"]} and
        witness["literalReplacements"]==6 and witness["inverseExact"] is True and witness["tests"]==10,
        "R65 exact canonical texture clone contract or literal installed adaptation differs")
    rows=witness["cases"]
    req(len(rows)==10 and rows==markers(source_lines,"R65_TEXTURE_CLONE ")==
        markers(installed_lines,"# R65_TEXTURE_CLONE "),
        "R65 actual source/installed clone rows or independent prior full-frame references differ")

def validate_geometry_merge_witness(witness,source_lines,installed_lines):
    req(ch(witness)==MERGE_WITNESS_SHA and witness["sourceFixtureSha256"]==MERGE_FIXTURE_SHA and
        witness["installedFixtureSha256"]==MERGE_INSTALLED_SHA and witness["types"]==
        {"fixtureSha256":MERGE_TYPE_SHA,"resolutions":["Bundler","NodeNext"]} and
        witness["literalReplacements"]==6 and witness["inverseExact"] is True and witness["tests"]==6,
        "R66 exact canonical geometry merge contract or literal installed adaptation differs")
    rows=witness["cases"]
    req(len(rows)==6 and rows==markers(source_lines,"R66_GEOMETRY_MERGE ")==
        markers(installed_lines,"# R66_GEOMETRY_MERGE "),
        "R66 actual source/installed merge rows or independent old complete RGBA/GLB references differ")

def validate_geometry_affine_witness(witness,source_lines,installed_lines):
    req(ch(witness)==AFFINE_WITNESS_SHA and witness["sourceFixtureSha256"]==AFFINE_FIXTURE_SHA and
        witness["installedFixtureSha256"]==AFFINE_INSTALLED_SHA and witness["types"]==
        {"fixtureSha256":AFFINE_TYPE_SHA,"resolutions":["Bundler","NodeNext"]} and
        witness["literalReplacements"]==6 and witness["inverseExact"] is True and witness["tests"]==8,
        "R67 exact canonical affine contract or literal installed adaptation differs")
    rows=witness["cases"]
    req(len(rows)==8 and rows==markers(source_lines,"R67_GEOMETRY_AFFINE ")==
        markers(installed_lines,"# R67_GEOMETRY_AFFINE "),"R67 full source/installed affine witness mismatch")
    # Validate a separate fresh focused source TAP and extract exactly one
    # complete canonical installed TAP group from the original actual npm log.
    # Neither raw receipt is generated from expected markers or old bytes.
    import runpy
    guard=runpy.run_path(str(ROOT/"scripts/verify-r67-geometry-affine.py"))
    old_receipts={name:read_json(ROOT/"scripts/r78-fresh-host"/("old-"+name+".receipt.json")) for name in AFFINE_OLD_SHA}
    req((OUT/"affine-source.exit").read_bytes()==b"0\n" and (OUT/"affine-source.stderr").read_bytes()==b"",
        "Independent focused source failed")
    source=guard["classify_node"]((OUT/"affine-source.tap").read_bytes(),0,"green",old_receipts["source"])
    raw_lines=(OUT/"npm-consumer.log").read_bytes().splitlines(keepends=True)
    starts=[i for i,line in enumerate(raw_lines) if line==b"TAP version 13\n"]
    found=[]
    for i,start in enumerate(starts):
        block=raw_lines[start:starts[i+1] if i+1<len(starts) else len(raw_lines)]
        if any(s.startswith(b"# R67_GEOMETRY_AFFINE ") for s in block):
            ends=[j for j,s in enumerate(block) if re.fullmatch(rb"# duration_ms [0-9.]+\n",s)]
            req(len(ends)==1,"R67 installed exact TAP footer")
            found.append(b"".join(block[:ends[0]+1]))
    req(len(found)==1,"R67 unique original installed TAP block")
    installed=guard["classify_node"](found[0],0,"green",old_receipts["installed"])
    req(source["witnesses"]==installed["witnesses"]==rows and
        source["controls"]==installed["controls"],"R67 focused source/actual installed old-gold guards differ")
    (OUT/"affine-installed.tap").write_bytes(found[0])
    record={"source":source,"installed":installed,"oldReceipts":AFFINE_OLD_SHA,"allExact":True}
    (OUT/"affine-actual-receipts.json").write_text(json.dumps(record,indent=2,sort_keys=True)+"\n")
    return {"sourceTapSha256":source["rawSha256"],"installedTapSha256":installed["rawSha256"],
            "guardReceiptSha256":sha_file(OUT/"affine-actual-receipts.json"),
            "actualRows":8,"priorHealthy":3,"priorGuardedRed":5}

def validate_texture_colorspace_witness(witness,source_lines,installed_lines):
    rows=witness["cases"]
    req(ch(witness)==BASE_R68_COLORSPACE_WITNESS and len(rows)==8 and
        rows==markers(source_lines,"R68_TEXTURE_COLORSPACE ")==markers(installed_lines,"# R68_TEXTURE_COLORSPACE "),
        "Retained exact R68 canonical and actual raw color-space witnesses differ")
    return {"actualRows":8,"retainedWitnessSha256":ch(witness)}

def new_owner_manifest(folder):
    manifest=read_json(folder/"manifest.json")
    actual={}
    for p in sorted(folder.rglob("*")):
        req(not p.is_symlink(),"Unsafe supplemental evidence member")
        if p.is_dir():continue
        if p!=folder/"manifest.json":actual[p.relative_to(folder).as_posix()]={"bytes":p.stat().st_size,"sha256":sha_file(p)}
    req(actual==manifest["files"] and read_json(folder/"summary.json")=={"classification":"no_gap_observed","lane":"web"},
        "Actual exact R73 supplemental green manifest")

def validate_r74_witnesses(draw,obj,morph,localworld,drawlayers,rawray,camera,stl,source_lines,installed_lines):
    req(len(draw["cases"])==6 and ch(draw)==BASE_R74_DRAW_WITNESS and draw["cases"]==
        markers(source_lines,"R74_DRAW_HITS ")==markers(installed_lines,"# R74_DRAW_HITS "),
        "Retained R74 exact ordered draw hits actual cohort")
    req(len(obj["cases"])==5 and ch(obj)==BASE_R74_OBJ_WITNESS and obj["cases"]==
        markers(source_lines,"R74_OBJ_WEB ")==markers(installed_lines,"# R74_OBJ_WEB "),
        "Retained R74 exact caller-owned OBJ actual cohort")
    req(len(morph["cases"])==5 and morph["cases"]==markers(source_lines,"R73_MANUAL_MORPH ")==
        markers(installed_lines,"# R73_MANUAL_MORPH "),"Retained R73 exact actual manual morph cohort")
    req(len(localworld["cases"])==6 and localworld["cases"]==markers(source_lines,"R72_LOCAL_WORLD ")==
        markers(installed_lines,"# R72_LOCAL_WORLD "),"Retained R72 exact actual local/world cohort")
    req(len(drawlayers["cases"])==6 and drawlayers["cases"]==markers(source_lines,"R71_DRAW_LAYERS ")==
        markers(installed_lines,"# R71_DRAW_LAYERS "),"Retained R71 exact actual draw-layer cohort")
    req(len(rawray["cases"])==6 and rawray["cases"]==markers(source_lines,"R70_RAW_RAY ")==
        markers(installed_lines,"# R70_RAW_RAY ") and len(camera["cases"])==6 and camera["cases"]==markers(source_lines,"R69_ORTHOGRAPHIC ")==
        markers(installed_lines,"# R69_ORTHOGRAPHIC ") and len(stl["cases"])==4 and
        stl["cases"]==markers(source_lines,"R69_WEB_STL ")==markers(installed_lines,"# R69_WEB_STL "),
        "Retained R69 actual camera and STL cohorts differ")
    return {"retainedOrderedDrawHitsRows":6,"retainedObjSidecarsRows":5,
            "retainedManualMorphRows":5,"retainedLocalWorldRows":6,"retainedDrawLayerRows":6,
            "retainedRawRayRows":6,"retainedCameraRows":6,"retainedStlRows":4}

BASE_R74_ALL_WITNESSES = '4825940afa0e93246f98130c9c434cb23dc42ec74f93eac44ef4d9e9d288769d'
BASE_R74_DRAW_WITNESS = '4ac541d1cc452ff3cb2f13a32e486940d3e0a35fd821372fa5671374a24b2428'
BASE_R74_OBJ_WITNESS = 'd02130167afecf0267ebaa23c4135c62b538eb8b8199368fbd2cc582067c70bd'
BASE_R73_ALL_WITNESSES = '48c48103d502f4ae19af2079f45335927eb2d31115593c7e9c49a76a3ad907e3'

BASE_R72_ALL_WITNESSES = 'bda251a990b9305bec05ac34f060bb18ff0ab27650c101c86d7237c72d0b02f9'

BASE_R69_ALL_WITNESSES = 'f6924ab2203b4cd1e008447a7437140843667a506cb0f89824cfc18139acb9fe'

BASE_R70_ALL_WITNESSES = '60ee3856c6694a72fe0c53833f35cef376cc2ab593e6739641df8c8a402b56cb'

BASE_R71_ALL_WITNESSES = 'b00df266f543987c9b719f5860c3130f54306af8833d96302776f86d7c135ac2'


def validate_r75_witnesses(geometry,ply,source_lines,installed_lines):
    req(ch(geometry)==BASE_R75_GEOMETRY_WITNESS and len(geometry["cases"])==9 and
        geometry["cases"]==markers(source_lines,"R75_GEOMETRY_AT ")==markers(installed_lines,"# R75_GEOMETRY_AT "),
        "Retained exact R75 static attachment actual cohort")
    req(ch(ply)==BASE_R75_PLY_WITNESS and len(ply["cases"])==8 and
        ply["cases"]==markers(source_lines,"R75_PLY_WEB ")==markers(installed_lines,"# R75_PLY_WEB "),
        "Retained exact R75 ordinary PLY geometry actual cohort")
    return {"retainedGeometryAtRows":9,"retainedPlyGeometryRows":8}

BASE_R76_ALL_WITNESSES = 'c043d93add335edc328053d4667610d054156e6365ad1d460ec9fc0324808b05'
BASE_R76_POSITION_WITNESS = '330da5fd86bbb879908a21ba5b93da0a21871e6e8f95501c7e4748e0b02132bd'
BASE_R76_SPZ_WITNESS = '10bbfd5794a60d54a0807b40974973a3dceb9b1eafab521e812e854ceab3dda8'

def validate_r76_witnesses(position,spz,source_lines,installed_lines):
    req(ch(position)==BASE_R76_POSITION_WITNESS and len(position["cases"])==8 and
        position["cases"]==markers(source_lines,"R76_POSITION_RANGE ")==markers(installed_lines,"# R76_POSITION_RANGE "),
        "Retained exact R76 position-range actual cohort")
    req(ch(spz)==BASE_R76_SPZ_WITNESS and len(spz["cases"])==8 and
        spz["cases"]==markers(source_lines,"R76_SPZ_WEB ")==markers(installed_lines,"# R76_SPZ_WEB "),
        "Retained exact R76 standalone SPZ v3 actual cohort")
    return {"retainedPositionRangeRows":8,"retainedSpzV3Rows":8}


BASE_R77_ALL_WITNESSES = '2edbd651b993ca62842e7bba93636b0c924947b459b2a3dc2e7b360b7068b87d'
BASE_R77_ORTHO_WITNESS = 'd5e4ae7e66da4b223b1e48fafcbb49609179fbff97d197c9957e1701a02dc629'
BASE_R77_PLY_WITNESS = '8f2a76635958d0aca7b44bb598f19ed6df7b995b41c626959e010a1e22b5ca48'

def validate_r77_retained(ortho,ply,source_lines,installed_lines):
    for name,witness,signature,prefix in (("ortho",ortho,BASE_R77_ORTHO_WITNESS,"R77_ORTHO_BOUNDS"),
            ("ply",ply,BASE_R77_PLY_WITNESS,"R77_PLY_EXPORT_WEB")):
        req(ch(witness)==signature and len(witness["cases"])==8 and
            witness["cases"]==markers(source_lines,prefix+" ")==markers(installed_lines,"# "+prefix+" "),
            "Exact retained R77 source and installed owner rows "+name)
    return {"retainedAsymmetricOrthographicBoundsRows":8,"retainedPlyExportRows":8}

def validate_r78_owner(witness,source_lines,installed_lines):
    import runpy
    scope="raw-point-pixel";prefix="R78_RAW_POINT_PIXEL";c=OUT/scope
    consumer=(OUT/"npm-consumer.log").read_bytes()
    def meta(path):return {"bytes":path.stat().st_size,"sha256":sha_file(path)}
    new_owner_manifest(c)
    man=read_json(c/"manifest.json")
    req(man["scope"]=="R78 supplemental corrected proof; complete or partial actual" and bool(man["files"]),"Exact R78 corrected owner manifest")
    guard=runpy.run_path(str(ROOT/"scripts/verify-r78-raw-point-pixel.py"));helper=runpy.run_path(str(ROOT/"scripts/r78-sdk-raw-point-pixel-corrected/r78-raw-point-pixel-corrected-proof.py"))
    joined=read_json(c/(scope+"-join.json"));old_source=read_json(c/"old-source.receipt.json");old_inst=read_json(c/"old-installed.receipt.json")
    req(read_json(c/"summary.json")=={"classification":"no_gap_observed","lane":"web"},"Exact current R78 owner successful conclusion")
    for n in ("source","installed","type-Bundler","type-NodeNext","source-type-Bundler","source-type-NodeNext"):
        p=c/("old-"+n+".receipt.json")
        req((p.stat().st_size,sha_file(p))==tuple(helper["OLD_RECEIPTS"][n]),"Exact admitted old R78 SDK receipt "+n)
    req((c/"old-manifest.json").stat().st_size==helper["OLD_MANIFESTS"]["web"][1] and sha_file(c/"old-manifest.json")==helper["OLD_MANIFESTS"]["web"][2] and
        (c/"old-source-pin.json").stat().st_size==helper["OLD_SOURCE_PIN"]["web"][0] and sha_file(c/"old-source-pin.json")==helper["OLD_SOURCE_PIN"]["web"][1] and
        read_json(c/"old-provider.json")==helper["OLD_PROVIDER"]["web"],"Exact admitted old SDK origin")
    src=(c/"source.stdout").read_bytes();ins=(c/"installed.stdout").read_bytes()
    req((c/"source.exit").read_bytes()==(c/"canonical-consumer.exit").read_bytes()==(OUT/"npm-consumer.exit").read_bytes()==b"0\n" and
        (c/"source.stderr").read_bytes()==b"" and ins==helper["extract_tap"](consumer,("# "+prefix+" ").encode()),"Actual focused source and exact merged canonical installed TAP")
    cs=guard["node"](src,0,"green",old_source);ci=guard["node"](ins,0,"green",old_inst)
    req(cs["witnesses"]==ci["witnesses"]==witness["cases"]==markers(source_lines,prefix+" ")==markers(installed_lines,"# "+prefix+" ") and
        len(cs["witnesses"])==8 and joined["installed"]==ci and joined["currentCanonicalWitness"]==witness and
        joined["allExact"] is True and joined["allEightCases"] is True and joined["priorExactControls"] is True and
        joined["strictModes"]==["Bundler","NodeNext"] and joined["strictInstalled"]["modes"]==["Bundler","NodeNext"] and
        all(joined["source"][k]==v for k,v in cs.items()),"Actual full independent R78 owner join")
    req(read_json(c/"source-suite-origin.json")=={"sdkLog":meta(OUT/"sdk.log"),"sdkExit":meta(OUT/"sdk.exit"),"markers":8},"Exact global SDK raw origin")
    req(read_json(c/"installed-origin.json")=={"kind":"exact merged TAP stdout slice from successful canonical installed consumer",
        "childExitDerivedFromCanonicalCheck":0,"separateChildStderr":False,"consumerExit":meta(OUT/"npm-consumer.exit"),
        "consumerLog":meta(OUT/"npm-consumer.log"),"raw":meta(c/"installed.stdout")},"Exact canonical installed raw origin")
    for res in ("Bundler","NodeNext"):
        n="source-types-"+res
        raw=(c/(n+".stdout")).read_bytes();err=(c/(n+".stderr")).read_bytes();ex=(c/(n+".exit")).read_bytes()
        req(raw==err==b"" and ex==b"0\n","Actual source strict declarations "+res)
        r=guard["types"](raw,0,"green");r.update(exitSha256=h(ex),stderrBytes=0,stderrSha256=h(err))
        req(r==read_json(c/(n+".receipt.json"))==joined["strictSource"][res],"Exact strict source receipt "+res)
    return {scope:{"rows":8,"joinSha256":sha_file(c/(scope+"-join.json"))}}

R68_RETAINED_RAW_MARKERS.update({'R75_GEOMETRY_AT': {'count': 9, 'bytes': 3843, 'sha256': '06cee506e3b8c717454e44efe1f580892a16662d34024d8643dcddcc3c763f18'}, 'R75_PLY_WEB': {'count': 8, 'bytes': 4881, 'sha256': '2ccee4c46b49dad85ec272fd07453e522d52c85ce726dcfd5b03725f78670f0e'}})
R68_RETAINED_RAW_MARKERS.update({'R76_POSITION_RANGE': {'bytes': 4733, 'count': 8, 'sha256': '3156f64bc61f59e3978d557a53c5730382c5e54e87a78cfd85405ccf4c813f50'}, 'R76_SPZ_WEB': {'bytes': 10061, 'count': 8, 'sha256': 'ad24527a2c789e10ca0349bca8819cba4f88a9a8849d5aa6efacac4458d39a8d'}})
R68_RETAINED_RAW_MARKERS.update({'R77_ORTHO_BOUNDS': {'bytes': 4811, 'count': 8, 'sha256': 'd0e36ecce24973fcb5d699b204efbfc9ee69e613cf0f0f28e256fde129bb2bf6'}, 'R77_PLY_EXPORT_WEB': {'bytes': 5227, 'count': 8, 'sha256': '0f484498eda50366772a5d376e0c5de2ba3d074ecf438f1247319ecd887be8b4'}})
BASE_R75_ALL_WITNESSES = '18a8cde35fd86cc2051155f615aecb6023082b386e250e082bfd4987685ee2f8'
BASE_R75_GEOMETRY_WITNESS = 'cd9338644bf32f2fcacbb4c9257c79ae5c40250a01373c52d1f56b12477822f8'
BASE_R75_PLY_WITNESS = 'd431a0dfbc7a6c12c1cbe22808556ce9ab00219f0e2ac54dc99e2e2beabecca3'


def verify_r78_v3_reused_build():
    public=(ROOT/"scripts/r78-fresh-recovery/producer-v2.json").read_bytes()
    req(h(public)=="7e667ea1ae131f5b7135b5452fed1668dca9a2d3dfefa920de02160fcc5edb61","Exact immutable V2 partial producer receipt")
    p=read_json(ROOT/"scripts/r78-fresh-recovery/producer-v2.json")
    r=read_json(OUT/"reuse-verified.json")
    origin=read_json(OUT/"build-origin.json")
    studio=read_json(OUT/"studio-reused-v2.json")
    req(origin["current"]["source"]=="35034aeed9ebe88c396dc40a7f95110522b4b03b" and origin["current"]["tree"]=="9a4acaa8221c3abd5204d3f3c2e78b62ca0c62c3" and origin["current"]["helper"]==git("rev-parse","HEAD").decode().strip() and origin["current"]["job"]=="fresh-web" and
        origin["actualProducer"]["source"]==p["source"] and origin["actualProducer"]["helper"]==p["helper"] and origin["actualProducer"]["provider"]==p["provider"] and origin["actualProducer"]["publicReceipt"]=={"bytes":len(public),"sha256":h(public)} and
        origin["generated"]==p["generated"] and origin["binding"]==p["binding"] and origin["freshRustRebuild"] is False and origin["fixtureOnlyWithWitnessPins"] is True,"Explicit actual failed V2 build origin and exact current V3 recovery")
    req(p["provider"]["sdkExit"]==p["provider"]["npmConsumerExit"]==1 and p["provider"]["jobConclusion"]=="failure" and p["actualPartialPackage"]["reportProduced"] is False,"Historical V2 source and installed failures must remain failures")
    req(r["allExact"] is True and r["sameAll70PackageMembers"] is True and r["sameActualEmission"] is True and r["sameCompiledWebBytes"] is True and r["freshRustRebuild"] is False and r["priorWholeJobRemainsFailed"] is True and r["currentWitnesses"]==46 and
        r["origin"]=={"bytes":(OUT/"build-origin.json").stat().st_size,"sha256":sha_file(OUT/"build-origin.json")} and r["priorArchive"]==p["actualPartialPackage"]["archive"] and
        r["currentArchive"]=={"bytes":(OUT/"npm/tria-rs-web-1.0.0.tgz").stat().st_size,"sha256":sha_file(OUT/"npm/tria-rs-web-1.0.0.tgz")} and r["currentReport"]=={"bytes":(OUT/"npm/web-package-report.json").stat().st_size,"sha256":sha_file(OUT/"npm/web-package-report.json")},"Actual V3 package re-emission and canonical reuse join")
    req(studio["allExact"] is True and studio["allStudioInputBytesIdentical239"] is True and studio["exactAllOriginalMembers"]==128 and studio["newStudioCompile"] is False and studio["newBrowserOrNativeObservation"] is False and studio["current"]["source"]==origin["current"]["source"] and studio["current"]["tree"]==origin["current"]["tree"] and studio["current"]["helper"]==origin["current"]["helper"] and studio["current"]["host"]["runId"]==origin["current"]["runId"],"Actual independently admitted V2 Studio and unchanged239 input proof explicitly reused")
    return {"originSha256":sha_file(OUT/"build-origin.json"),"reuseSha256":sha_file(OUT/"reuse-verified.json"),"studioReuseSha256":sha_file(OUT/"studio-reused-v2.json"),"actualPriorProducer":p["provider"],"newRustCompile":False,"newStudioCompile":False}

def validate_reports():
    snapshot=validate_source()
    reused_v2=verify_r78_v3_reused_build()
    binding=read_json(WASM/"BUILD_BINDING.json")
    req(binding["mode"]=="fresh_build" and binding["kind"]=="web" and
        binding["inputs"]==snapshot,"Current actual fresh build binding mismatch")
    req(len(binding["outputs"])==11 and ch(sorted(binding["outputs"]))==BASE_OUTPUT_NAMES,
        "Wrong 11-output inventory")
    for name,digest in binding["outputs"].items():
        req(sha_file(ROOT/name)==digest,"Fresh generated or notice bytes differ: "+name)
    old=accepted_old_binding()
    req(binding["tools"]["rustc"].splitlines()[0].startswith("rustc 1.101.0 ") and
        binding["tools"]["cargo"].startswith("cargo 1.101.0 ") and
        binding["tools"]["wasm-bindgen"]=="wasm-bindgen 0.2.105","Wrong actual native toolchain")
    req(binding["options"]["contract"]==old["options"]["contract"],"Fresh module recipe changed")
    stamp={p:d for d,p in (line.split("  ",1) for line in (WASM/"SOURCES.sha256").read_text().splitlines())}
    req(stamp=={**snapshot["files"],**binding["outputs"]},"Wrong stamp inventory")
    generated={p.relative_to(ROOT).as_posix() for p in WASM.iterdir()}
    expected_generated={"packages/tria-web/"+n for n in BASE_VARIABLE_PACKAGE if n.startswith("wasm/")}
    req(generated==expected_generated and len(generated)==10,"Wrong complete generated wasm-directory inventory")
    changed_generated={n for n in generated if sha_file(ROOT/n)!=BASE_VARIABLE_PACKAGE[n.removeprefix("packages/tria-web/")]}
    recorded=(OUT/"changed.txt").read_text().splitlines()
    req(len(recorded)==len(set(recorded)) and set(recorded)==changed_generated and
        {"packages/tria-web/wasm/BUILD_BINDING.json","packages/tria-web/wasm/SOURCES.sha256"}<=changed_generated,
        "Actual fresh generated delta not exact compared with accepted R77")
    req(binding["inputs"]["sha256"]!=BASE_INPUT_DIGEST,"Fresh binding did not bind a changed native source closure")
    observed={p:d for d,p in (line.split("  ",1) for line in (OUT/"wasm.sha256").read_text().splitlines())}
    req(observed=={p.name:sha_file(p) for p in WASM.iterdir()},"WASM output digest file differs")
    raw_symbol="triaengine_set_node_transform"
    for stem,prior in (("tria_wasm",BASE_CPU),("tria_wasm_gpu",BASE_GPU)):
        path=WASM/(stem+"_bg.wasm")
        req(old["outputs"]["packages/tria-web/wasm/"+path.name]==prior,
            "Wrong exact accepted raw native module pin")
        js=subprocess.check_output(["node","--input-type=module","-e",
            'import fs from "node:fs"; const m=new WebAssembly.Module(fs.readFileSync(process.argv[1])); console.log(JSON.stringify(WebAssembly.Module.exports(m)));',str(path)],cwd=ROOT)
        export_objects=json.loads(js)
        exports=[r["name"] for r in export_objects]
        public=sorted([[r["name"],r["kind"]] for r in export_objects if r["name"].startswith("triaengine_")])
        added_symbols={"triaengine_pick_raw_point_pixel"}
        retained=[r for r in public if r[0] not in added_symbols]
        req([r for r in public if r[0]==raw_symbol]==[[raw_symbol,"function"]] and
            [r for r in public if r[0] in added_symbols]==sorted([[name,"function"] for name in added_symbols]) and
            [len(retained),ch(retained)]==BASE_PUBLIC_EXPORTS[stem] and
            [len(public),ch(public)]==EXPECTED_PUBLIC_EXPORTS[stem],
            "R78 must preserve complete accepted R77 raw name/kind inventory and add only explicit raw point pixel query: "+stem)
        req("triaengine_clone_texture" in exports and "triaengine_clone_material" in exports and raw_symbol in exports and "triaengine_recompute_geometry_smooth_normals" in exports and
            "triaengine_texture_pixel_snapshot" in exports and
            "triaengine_clone_geometry" in exports and "triaengine_reparent_many_preserving_world" in exports and
            "triaengine_transformed_geometry" in exports,
            "Retained raw transform/material clone/normal/texture/geometry/reparent export absent: "+stem)
        for method in ("gltf_material_variant_names","gltf_variant_dependency_names","glb_variant_dependency_names","load_gltf_variant","load_glb_variant"):
            req(("triaengine_"+method in exports)==(stem=="tria_wasm_gpu"),
                "Retained asset-only native ABI split changed: "+method)
        for name in (stem+".js",stem+".d.ts",stem+"_bg.wasm.d.ts"):
            req(b"set_node_transform" in (WASM/name).read_bytes() and b"clone_material" in (WASM/name).read_bytes() and b"recompute_geometry_smooth_normals" in (WASM/name).read_bytes() and
                b"texture_pixel_snapshot" in (WASM/name).read_bytes() and
                b"clone_geometry" in (WASM/name).read_bytes() and
                b"reparent_many_preserving_world" in (WASM/name).read_bytes() and b"clone_texture" in (WASM/name).read_bytes() and
                b"merge_compatible_geometries" in (WASM/name).read_bytes() and
                b"transformed_geometry" in (WASM/name).read_bytes() and
                b"set_texture_color_space" in (WASM/name).read_bytes(),
                "Retained raw binding surface absent: "+name)
        signature=b"  set_node_transform(node_idx: number, tx: number, ty: number, tz: number, rx: number, ry: number, rz: number, rw: number, sx: number, sy: number, sz: number): void;"
        raw_decl=(WASM/(stem+".d.ts")).read_bytes()
        req(raw_decl.count(signature)==1 and raw_decl.count(b"  clone_texture(id: number): number;")==1 and
            raw_decl.count(b"  merge_compatible_geometries(ids: Uint32Array, max_vertices: number, max_indices: number): number;")==1 and
            raw_decl.count(b"  transformed_geometry(id: number, matrix: Float32Array, max_bytes: number): number;")==1 and
            raw_decl.count(b"  set_texture_color_space(id: number, space: string): void;")==1,
            "Retained transform/texture clone or new geometry merge declaration differs: "+stem)
        for method in ("model_morph_weights","set_model_morph_weights"):
            expected=stem=="tria_wasm_gpu"
            req(all((method.encode() in (WASM/name).read_bytes())==expected for name in (stem+".js",stem+".d.ts",stem+"_bg.wasm.d.ts")) and
                (method.encode()+b"(" in git("cat-file","blob",BASE+":packages/tria-web/wasm/"+stem+".d.ts"))==expected,
                "Exact new asset-only morph ABI split: "+method)
        req(raw_decl.count(b"  model_morph_weights(id: number, node: number): Float32Array;")==int(stem=="tria_wasm_gpu") and
            raw_decl.count(b"  set_model_morph_weights(id: number, node: number, weights: Float32Array): void;")==int(stem=="tria_wasm_gpu"),
            "Exact asset-only new morph declaration signatures")
        for name in (stem+".js",stem+".d.ts",stem+"_bg.wasm.d.ts"):
            blob=(WASM/name).read_bytes()
            old_blob=git("cat-file","blob",BASE+":packages/tria-web/wasm/"+name)
            req(b"pick_draw_hits" in blob and b"pick_draw_hits" in old_blob and
                (b"load_obj" in blob)==(b"load_obj" in old_blob)==(stem=="tria_wasm_gpu") and
                all(method in blob and method in old_blob for method in (b"set_node_geometry_at",b"import_ply")) and
                all(method in blob and method in old_blob for method in (b"update_geometry_positions_range",b"load_splats_spz_v3")) and
                all(method in blob and method in old_blob for method in (b"set_orthographic_camera_bounds",b"orthographic_camera_bounds_values",b"export_geometry_ply")) and
                b"pick_raw_point_pixel" in blob and b"pick_raw_point_pixel" not in old_blob,
                "Exact R78 new raw binding and retained earlier split "+name)
        req(raw_decl.count(b"  pick_draw_hits(origin: Float32Array, direction: Float32Array, max_draws: number): Float64Array;")==1 and
            raw_decl.count(b"  load_obj(source: Uint8Array, names: Uint8Array, name_offsets: Uint32Array, data: Uint8Array, data_offsets: Uint32Array, name: string): number;")==int(stem=="tria_wasm_gpu"),
            "Retained R74 raw declarations")
        req(raw_decl.count(b"  set_node_geometry_at(id: number, part_index: number, geometry: number): void;")==1 and
            raw_decl.count(b"  import_ply(bytes: Uint8Array): number;")==1,"Exact new static attachment and PLY raw declarations")
        req(raw_decl.count(b"  update_geometry_positions_range(id: number, first_vertex: number, positions: Float32Array, max_bytes: number): void;")==1 and
            raw_decl.count(b"  load_splats_spz_v3(bytes: Uint8Array, max_splats: number): Uint32Array;")==1,
            "Exact new R76 raw declarations "+stem)
        req(raw_decl.count(b"  set_orthographic_camera_bounds(eye: Float32Array, target: Float32Array, up: Float32Array, left: number, right: number, bottom: number, top: number, near: number, far: number): void;")==1 and
            raw_decl.count(b"  orthographic_camera_bounds_values(): Float32Array;")==1 and
            raw_decl.count(b"  export_geometry_ply(id: number, max_bytes: number): Uint8Array;")==1,
            "Retained three R77 raw declaration signatures "+stem)
        req(raw_decl.count(b"  pick_raw_point_pixel(x: number, y: number): Float64Array;")==1,"Exact additive R78 raw point pixel declaration "+stem)
        req(raw_decl.count(b"  set_orthographic_camera(eye: Float32Array, target: Float32Array, up: Float32Array, x_mag: number, y_mag: number, near: number, far: number): void;")==1 and
            raw_decl.count(b"  orthographic_camera_values(): Float32Array;")==1 and
            raw_decl.count(b"  import_stl(bytes: Uint8Array): number;")==1 and
            raw_decl.count(b"  pick_raw_ray(origin: Float32Array, direction: Float32Array, radius: number, near: number, far: number): Float64Array;")==1,
            "Retained raw declarations differ: "+stem)
        req(raw_decl.count(b"  set_node_draw_layer_mask(id: number, mask: number): void;")==1 and
            raw_decl.count(b"  node_draw_layer_masks(id: number): Uint32Array;")==1 and
            raw_decl.count(b"  set_active_draw_layer_mask(mask: number): void;")==1 and
            raw_decl.count(b"  active_draw_layer_mask(): number;")==1,
            "Retained four draw-layer raw declarations differ: "+stem)
        req(raw_decl.count(b"  node_local_to_world(id: number, point: Float32Array): Float32Array;")==1 and
            raw_decl.count(b"  node_world_to_local(id: number, point: Float32Array): Float32Array;")==1,
            "Exact two new point raw declarations differ: "+stem)

    for dep in ("dependency-fetch","dependency-cpu-tree","dependency-gpu-tree","notices"):
        req((OUT/(dep+".exit")).read_bytes()==(OUT/(dep+"-tee.exit")).read_bytes()==b"0\n" and (OUT/(dep+".log")).is_file(),
            "Actual locked dependency/notice gate failed or missing: "+dep)
    req((OUT/"dependency-commands.txt").read_text().splitlines()==[
        "cargo fetch --locked --manifest-path crates/tria-wasm/Cargo.toml",
        "cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p}",
        "cargo tree --locked --manifest-path crates/tria-wasm/Cargo.toml --target wasm32-unknown-unknown --prefix none --edges normal,no-proc-macro --format {p} --features gpu,assets"],
        "Exact online locked source hydration commands differ")
    req((OUT/"notices.log").read_text().splitlines()==["packages/tria-web/THIRD_PARTY.txt matches 78 crates"],"Actual unchanged Web notices did not match exact 78 crates")
    src=(OUT/"sdk.log").read_text()
    npm=(OUT/"npm-consumer.log").read_text()
    for log in ("producer-v2/build.log","verify.log"):
        rows=(OUT/log).read_text().splitlines()
        req(rows.count("Fresh Web binding matches current sources and both module output inventories.")==1 and
            rows.count(f"Bound {len(snapshot['files'])} source files and 11 generated files")==1,
            "Missing actual strict source-bound output proof: "+log)
    source_lines=parse_sdk(src,697)
    req(len(re.findall(r"^[ \t]*✔ ",src,re.M))==697,"Actual complete source SDK pass rows differ")
    installed_lines=parse_tap(npm,TAP_COUNTS)
    req(len(TAP_COUNTS)==44 and sum(TAP_COUNTS)==329,"Wrong installed count constant")
    report=read_json(OUT/"npm/web-package-report.json")
    package=OUT/"npm/tria-rs-web-1.0.0.tgz"
    req(report["name"]=="@tria-rs/web" and report["archive"]==package.name and
        report["archiveBytes"]==package.stat().st_size and report["archiveSha256"]==sha_file(package),
        "Package report identity differs")
    req(report["toolchain"]["typescript"]=="Version "+EXPECTED_TYPE_SCRIPT and
        report["toolchain"]["node"]=="v24.22.3" and report["toolchain"]["npm"]=="11.19.1",
        "Wrong actual installed TypeScript compiler")
    rows=report["files"]
    req(len(rows)==70 and len({r["path"] for r in rows})==70 and
        ch(sorted(r["path"] for r in rows))==BASE_PACKAGE_NAMES,"Wrong tarball member inventory")
    inventory={row["path"]:(row["bytes"],row["sha256"]) for row in rows}
    packed={}
    with tarfile.open(package,"r:gz") as tar:
        for member in tar:
            req(member.isfile() and member.name.startswith("package/"),"Unsafe or non-file tar entry")
            name=member.name.removeprefix("package/")
            req(name in inventory and name not in packed,"Duplicate or unexpected npm member: "+name)
            data=tar.extractfile(member).read()
            req((len(data),h(data))==inventory[name] and member.size==len(data),"Packed byte mismatch: "+name)
            source=ROOT/"packages/tria-web"/name
            req(data==source.read_bytes(),"Packed/clean source or local emitter mismatch: "+name)
            if not name.startswith(("dist/","wasm/")):
                req(data==git("cat-file","blob","HEAD:packages/tria-web/"+name),
                    "Packed tracked source mismatch: "+name)
            packed[name]=h(data)
    req(set(packed)==set(inventory) and report["unpackedBytes"]==sum(size for size,_ in inventory.values()),
        "Packed byte totals differ")
    src_names={n for n in packed if n.startswith("src/") and n.endswith(".ts")}
    emit_names={n for n in packed if n.startswith("dist/")}
    req(len(src_names)==10 and len(emit_names)==30 and emit_names=={
        "dist/"+n.removeprefix("src/").removesuffix(".ts")+suffix
        for n in src_names for suffix in (".js",".js.map",".d.ts")},
        "Actual emitted 30-member TypeScript inventory differs")
    for n in src_names:
        stem=n.removeprefix("src/").removesuffix(".ts")
        m=read_json(ROOT/"packages/tria-web"/("dist/"+stem+".js.map"))
        req(m["file"]==Path(stem).name+".js" and m["sources"]==["../"+n],
            "Actual emitted map not bound to expected TS source: "+n)
        req((m["mappings"]=="" if stem=="types" else bool(m["mappings"])),
            "Unexpected emitted mapping: "+n)
    emission=read_json(OUT/"sdk-emission.json")
    req(emission==current_emission() and all(packed[n]==d for n,d in emission["outputHashes"].items()),
        "Actual separate source and packed TypeScript emissions differ")
    changed_package=set(SDK_EXPECTED_PACKAGE)|SDK_EXPECTED_EMITTED|{n.removeprefix("packages/tria-web/") for n in changed_generated}
    req(len(BASE_VARIABLE_PACKAGE)==21 and set(SDK_EXPECTED_PACKAGE)<=set(BASE_VARIABLE_PACKAGE) and
        all(packed[n]==d for n,d in SDK_EXPECTED_PACKAGE.items()) and
        all((packed[n]!=prior)==(n in changed_package) for n,prior in BASE_VARIABLE_PACKAGE.items()) and
        ch({n:v for n,v in packed.items() if n not in BASE_VARIABLE_PACKAGE})==BASE_UNCHANGED_PACKAGE,
        "Actual SDK changed bytes or untouched prior package bytes differ")
    witnesses={n:v for n,v in report.items() if n.endswith("Witness")}
    req(len(witnesses)==46,"Wrong total canonical witness count before any pop")
    raw_point=witnesses.pop("rawPointPixelWitness")
    req(len(witnesses)==45 and ch(witnesses)==BASE_R77_ALL_WITNESSES,"Accepted exact complete45 prior R77 canonical witnesses changed")
    ortho=witnesses.pop("asymmetricOrthographicBoundsWitness"); pexport=witnesses.pop("plyExportWitness")
    req(len(witnesses)==43 and ch(witnesses)==BASE_R76_ALL_WITNESSES,"Accepted exact complete 43 prior R76 canonical witnesses changed")
    position=witnesses.pop("positionRangeWitness");spz=witnesses.pop("spzV3Witness")
    req(len(witnesses)==41 and ch(witnesses)==BASE_R75_ALL_WITNESSES,"Accepted exact complete 41 prior R75 witnesses changed")
    geometry_at=witnesses.pop("staticGeometryAtWitness"); ply=witnesses.pop("plyGeometryWitness")
    req(len(witnesses)==39 and ch(witnesses)==BASE_R74_ALL_WITNESSES,"Accepted complete 39 prior R74 witnesses changed")
    draw=witnesses.pop("orderedDrawHitsWitness"); obj=witnesses.pop("objSidecarsWitness")
    req(len(witnesses)==37 and ch(witnesses)==BASE_R73_ALL_WITNESSES,"Accepted complete 37 prior R73 witnesses changed")
    morph=witnesses.pop("manualMorphWeightsWitness")
    req(len(witnesses)==36 and ch(witnesses)==BASE_R72_ALL_WITNESSES,"Accepted complete 36 prior R72 witnesses changed")
    localworld=witnesses.pop("localWorldPointsWitness")
    req(len(witnesses)==35 and ch(witnesses)==BASE_R71_ALL_WITNESSES,"Accepted complete 35 prior R71 witnesses changed")
    drawlayers=witnesses.pop("drawLayerMasksWitness")
    req(len(witnesses)==34 and ch(witnesses)==BASE_R70_ALL_WITNESSES,"Accepted complete 34 prior R70 witnesses changed")
    rawray=witnesses.pop("rawRayPickingWitness")
    req(len(witnesses)==33 and ch(witnesses)==BASE_R69_ALL_WITNESSES,"Accepted complete 33 prior R69 witnesses changed")
    camera=witnesses.pop("orthographicCameraWitness")
    stl=witnesses.pop("stlGeometryWitness")
    req(len(witnesses)==31 and ch(witnesses)==BASE_R68_ALL_WITNESSES,"Accepted complete 31 prior R68 witnesses changed")
    texture_colorspace=witnesses.pop("textureColorSpaceWitness")
    req(len(witnesses)==30 and ch(witnesses)==BASE_R67_ALL_WITNESSES,"Accepted 30 prior R67 canonical witnesses changed")
    geometry_affine=witnesses.pop("geometryAffineWitness")
    req(len(witnesses)==29 and ch(witnesses)==BASE_R66_ALL_WITNESSES,"Accepted 29 prior R66 canonical witnesses changed")
    geometry_merge=witnesses.pop("compatibleGeometryMergeWitness")
    req(len(witnesses)==28 and ch(witnesses)==BASE_R65_ALL_WITNESSES,
        "Accepted 28 prior R65 canonical witnesses changed")
    material_clone=witnesses.pop("materialCloneWitness")
    transform_snapshot=witnesses.pop("transformSnapshotWitness")
    texture_clone=witnesses.pop("textureCloneWitness")
    normal=witnesses["recomputeNormalsWitness"]
    index=witnesses["indexSnapshotWitness"]
    current=witnesses["textureSnapshotWitness"]
    clone=witnesses["geometryCloneWitness"]
    req(len(witnesses)==25 and ch(witnesses)==BASE_WITNESSES,"Accepted 25 prior canonical witnesses changed")
    types={name:v["types"] for name,v in {**witnesses,"materialCloneWitness":material_clone,"transformSnapshotWitness":transform_snapshot,"textureCloneWitness":texture_clone,"compatibleGeometryMergeWitness":geometry_merge,"geometryAffineWitness":geometry_affine,"textureColorSpaceWitness":texture_colorspace,"orthographicCameraWitness":camera,"stlGeometryWitness":stl,"rawRayPickingWitness":rawray,"drawLayerMasksWitness":drawlayers,"localWorldPointsWitness":localworld,"manualMorphWeightsWitness":morph,"orderedDrawHitsWitness":draw,"objSidecarsWitness":obj,"staticGeometryAtWitness":geometry_at,"plyGeometryWitness":ply,"positionRangeWitness":position,"spzV3Witness":spz,"asymmetricOrthographicBoundsWitness":ortho,"plyExportWitness":pexport,"rawPointPixelWitness":raw_point}.items() if "types" in v}
    req(len(types)==37 and {v["fixtureSha256"] for v in types.values()}==
        {sha_file(ROOT/"packages/tria-web/test"/t) for t in TYPES} and
        all(v["resolutions"]==["Bundler","NodeNext"] for v in types.values()),"Strict fixture coverage differs")
    reparent=witnesses["atomicReparentWitness"]
    req(reparent=={"sourceFixtureSha256":REPARENT_FIXTURE_SHA,"installedFixtureSha256":REPARENT_INSTALLED_SHA,
        "literalReplacements":6,"inverseExact":True,"tests":8,"cases":reparent_expected(),
        "transaction":True,"legacySingleMoveUnchanged":True,"invalidRawCalls":0,
        "preservedResources":True,"types":{"fixtureSha256":REPARENT_TYPE_SHA,"resolutions":["Bundler","NodeNext"]}},
        "Retained canonical atomic reparent witness differs")
    req(markers(source_lines,"R58_ATOMIC_REPARENT ")==reparent["cases"]==
        markers(installed_lines,"# R58_ATOMIC_REPARENT "),"Retained actual source/installed raw reparent rows differ")
    req(clone=={"sourceFixtureSha256":CLONE_FIXTURE_SHA,"installedFixtureSha256":CLONE_INSTALLED_SHA,
        "literalReplacements":6,"inverseExact":True,"tests":8,"cases":clone_expected(),
        "independentGeometryIds":True,"legacySharingUnchanged":True,"allStoredStreams":True,
        "invalidRawCalls":0,"deformationRejected":True,
        "types":{"fixtureSha256":CLONE_TYPE_SHA,"resolutions":["Bundler","NodeNext"]}},
        "Retained canonical static geometry clone witness differs")
    req(markers(source_lines,"R59_GEOMETRY_CLONE ")==clone["cases"]==
        markers(installed_lines,"# R59_GEOMETRY_CLONE "),"Retained actual source/installed raw geometry clone rows differ")
    req(current=={"sourceFixtureSha256":TEXTURE_FIXTURE_SHA,"installedFixtureSha256":TEXTURE_INSTALLED_SHA,
        "literalReplacements":6,"inverseExact":True,"tests":10,"cases":texture_expected(),
        "storedLevelZeroRGBA8":True,"ownedSnapshot":True,"sameMaterialBindings":True,
        "boundedReadRejections":True,"invalidRawCalls":0,
        "types":{"fixtureSha256":TEXTURE_TYPE_SHA,"resolutions":["Bundler","NodeNext"]}},
        "New canonical stored texture snapshot witness differs")
    req(markers(source_lines,"R60_TEXTURE_SNAPSHOT ")==current["cases"]==
        markers(installed_lines,"# R60_TEXTURE_SNAPSHOT "),"Actual source/installed texture snapshot rows differ")
    validate_index_witness(index,source_lines,installed_lines)
    validate_normal_witness(normal,source_lines,installed_lines)
    validate_material_clone_witness(material_clone,source_lines,installed_lines)
    validate_transform_snapshot_witness(transform_snapshot,source_lines,installed_lines)
    validate_texture_clone_witness(texture_clone,source_lines,installed_lines)
    validate_geometry_merge_witness(geometry_merge,source_lines,installed_lines)
    affine=validate_geometry_affine_witness(geometry_affine,source_lines,installed_lines)
    colorspace=validate_texture_colorspace_witness(texture_colorspace,source_lines,installed_lines)
    retained_owners=validate_r74_witnesses(draw,obj,morph,localworld,drawlayers,rawray,camera,stl,source_lines,installed_lines)
    retained_owners.update(validate_r75_witnesses(geometry_at,ply,source_lines,installed_lines))
    retained_owners.update(validate_r76_witnesses(position,spz,source_lines,installed_lines))
    retained_owners.update(validate_r77_retained(ortho,pexport,source_lines,installed_lines))
    owners=validate_r78_owner(raw_point,source_lines,installed_lines)
    req((OUT/"sdk.exit").read_bytes()==(OUT/"sdk-tee.exit").read_bytes()==(OUT/"npm-consumer.exit").read_bytes()==(OUT/"npm-consumer-tee.exit").read_bytes()==b"0\n",
        "Actual complete source and canonical consumer exits")
    for name,pin in R68_RETAINED_RAW_MARKERS.items():
        s=[x[len(name)+1:] for x in source_lines if x.startswith(name+" ")]
        i=[x[len(name)+3:] for x in installed_lines if x.startswith("# "+name+" ")]
        joined="\n".join(s).encode()
        req(s==i and len(s)==pin["count"] and len(joined)==pin["bytes"] and h(joined)==pin["sha256"],
            "Retained exact prior raw source/installed marker group changed: "+name)
    installed_inventory=h(json.dumps([[n,packed[n]] for n in sorted(packed)],separators=(",",":")).encode())
    lessons=parse_lessons(npm,LESSONS)
    for obj in lessons:
        req(obj["packageMembers"]==70 and obj["archiveSha256"]==report["archiveSha256"] and
            obj["inventoryBefore"]==obj["inventoryAfter"]==installed_inventory,
            "Separate learning lesson package identity or immutability mismatch")
    req([v["id"] for v in lessons[0]["results"]]==["render-and-pick","derive-mesh-edges","parent-and-place",
        "batch-node-transforms","share-and-release","sample-a-model-clip"],"Wrong six original recipes")
    req(ch(lessons[0]["results"])=="47d9a0c63055e60894ad29fc42726612505b72f7d4ab53cde39b98dbed581640",
        "Previous six actual analytic recipe witnesses differ")
    for obj,size,digest in zip(lessons[1:4],[6463,7098,7235],[
        "e297c0aadf0f432dfda6f992e1959ef3c44bc3e3f5b2610acf5a1699acc0ad6b",
        "a9538c152e43d39fd9388bd4d4b1924325911848bc5b909e7b06d7e4eb5408b1",
        "e442b813dfb7baccce8ba626e85142298f72410decdf74510781c6ff3187f369"]):
        req(obj["scriptBytes"]==size and obj["scriptSha256"]==digest and obj["repeatedOutputExact"] is True,
            "Separate lesson script or repeat witness mismatch")
    req(lessons[2]["noOutputFiles"] is True and lessons[3]["noOutputFiles"] is True and
        lessons[2]["witness"]["wasmSha256"]==packed["wasm/tria_wasm_bg.wasm"] and
        lessons[3]["witness"]["wasmSha256"]==packed["wasm/tria_wasm_gpu_bg.wasm"],
        "Separate actual installed mesh or material lesson stale module")
    req(ch(lessons[1]["witness"])=="7575aee66b9131968f468c28013066e7e8bdbd8a772a241a979fcadac918a733" and
        ch(lessons[1]["denials"])=="075ebcbdbcc2104f6ae54564bf81cf461e5aadeb93b5c2bb10eccb963d2d433a" and
        ch({n:v for n,v in lessons[2]["witness"].items() if n!="wasmSha256"})==
            "e595ec1adcf73eae1e2283f6c84fed1d8bc73445d8a63bc74ce663ce1ea38654",
        "Previous actual animation or stored-mesh lesson oracle differs")
    req(lessons[3]["witness"]["names"]==["Finish","Finish",""] and
        len(lessons[3]["witness"]["captures"])==4 and len(lessons[3]["witness"]["denials"])==2,
        "Missing authored material choice controls")
    req(ch({n:v for n,v in lessons[3]["witness"].items() if n!="wasmSha256"})==
        "798a9804d577a3230d21d8ed7b0465cc0b375759e71000d4becf066ec6a2bd10",
        "Previous exact authored material lesson witness changed")
    size,digest=grouping_script()
    validate_grouping(lessons[4],packed["wasm/tria_wasm_bg.wasm"],size,digest,report["toolchain"]["node"])
    size,digest=unique_script()
    validate_unique(lessons[5],packed["wasm/tria_wasm_bg.wasm"],size,digest,report["toolchain"]["node"])
    size,digest=texture_lesson_script()
    validate_texture_lesson(lessons[6],packed["wasm/tria_wasm_bg.wasm"],size,digest,report["toolchain"]["node"])
    size,digest=scene_json_lesson_script()
    validate_scene_json_lesson(lessons[7],packed["wasm/tria_wasm_bg.wasm"],size,digest,report["toolchain"]["node"])
    size,digest=normal_repair_lesson_script()
    validate_normal_repair_lesson(lessons[8],packed["wasm/tria_wasm_bg.wasm"],size,digest,report["toolchain"]["node"])
    receipt={"scope":"R78 actual V2 compiled Web and Studio reused for fixture-only V3; new complete SDK, canonical installed and exact raw point-pixel proof",
        "compiledOutputReuse":reused_v2,
        "checkout":git("rev-parse","HEAD").decode().strip(),"inputCount":len(snapshot["files"]),"outputCount":11,
        "bindingSha256":sha_file(WASM/"BUILD_BINDING.json"),"inputSha256":snapshot["sha256"],
        "inputNamesSha256":ch(sorted(snapshot["files"])),"inputDelta":final_inputs()[3],
        "generatedMembers":len(generated),"changedGenerated":sorted(changed_generated),"sdkTests":697,"installedTests":329,"installedTapBlocks":44,
        "installedTypeFixtures":37,"resolutions":["Bundler","NodeNext"],"retainedWitnesses":45,
        "retainedReparentRows":8,"retainedGeometryCloneRows":8,"retainedTextureSnapshotRows":10,"retainedIndexSnapshotRows":12,"retainedRecomputeNormalsRows":8,"retainedMaterialCloneRows":12,"retainedTransformSnapshotRows":8,"retainedTextureCloneRows":10,"retainedGeometryMergeRows":6,"retainedGeometryAffineRows":8,"affine":affine,"retainedTextureColorSpaceRows":8,"textureColorspace":colorspace,"retainedRawMarkerGroups":30,"retainedOwnerReceipts":retained_owners,"newOwnerReceipts":owners,
        "emittedMembers":30,"emissionSha256":sha_file(OUT/"sdk-emission.json"),"changedPackageMembers":sorted(changed_package),"archiveSha256":report["archiveSha256"],"archiveBytes":report["archiveBytes"],
        "reportSha256":sha_file(OUT/"npm/web-package-report.json"),"packageMembers":70,"dependencyHydrationAndNoticeExact":True,
        "installedInventorySha256":installed_inventory,"lessons":[{"scope":v["scope"],"canonicalSha256":ch(v)} for v in lessons],
        "allExact":True}
    (OUT/"strict-receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print("R78 strict actual join PASS:",json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    req(len(sys.argv)==2 and sys.argv[1] in ("pre","emission","post"),"Usage: gate.py pre|emission|post")
    if sys.argv[1]=="pre":
        snapshot=validate_source()
        print("R78 exact direct Git Web input closure:",len(snapshot["files"]),snapshot["sha256"])
    elif sys.argv[1]=="emission": record_emission()
    else: validate_reports()
