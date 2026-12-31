#!/usr/bin/env python3
"""One fresh exact combined R104 Web producer and scoped source/installed receipts."""
import argparse
import base64
import hashlib
import shutil
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import runpy
import sys
import tarfile
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import B, B_TREE, capture, dump, git, manifest, need, sha, sha_file, verify_lane

PATCHES = [
    ("assets-native.patch", "815e789d2ca30bd94805080c9c9c2e8acae676c8a032ebef590b6e04dbf9868c"),
    ("assets-web.patch", "53ca5390879b7660a69b153675a45ef6dadbaf426fb097f2b466d8a886142dd5"),
    ("sdk-web.patch", "103912ea8319d36ab4b5b51d390985a0b6da319f4abb672142ebfa09317ae3ab"),
    ("assets-product.patch", "8426ef78b89ce1f9b43066297fa6a7b50df2dc01cad8855d1cca39cea32b041e"),
    ("sdk-product.patch", "97b50d0820b28a909dbb91865556615469a711ec8e88767c71dee9ddfaef2095"),
]
TREE="9b8a68ef77636002fe724c0621df70cb3a034d6c"
CHANGED={
    "crates/tria-assets/src/image_decoders.rs":"c9dbc058c7e0808337080c0897c43a37693d88ff",
    "crates/tria-assets/src/model.rs":"9d0065bc26e69e9ce67311d89b7771edea3be963",
    "crates/tria-geometry/src/mesh.rs":"2c4a6488610789cbb24ee707012c0ce6bacd73f7",
    "crates/tria-wasm/src/geometry.rs":"23c0ea30a7df74544c4dcb08e9fb3d51e89e0aa3",
    "crates/tria/tests/r104_dds_bc2.rs":"2abae549071e997bc931675a5e118d3e1e0030d6",
    "packages/tria-web/src/engine.ts":"353eb1f13131d34e33e21489becfcdad982837ad",
    "packages/tria-web/test/r104-dds-bc2.test.mjs":"d48563bd65ede15618e6d60ea359edeecfcfa37c",
    "packages/tria-web/test/r104-uv-range-update.test.mjs":"5624abba6836fcdbc2a1998af27e96d4fd5a20f3",
    "packages/tria-web/test/r104-uv-range-update.types.ts":"6e8292acccf0428bdbcb6a024609237133ec742b",
    "scripts/r104-dds-bc2-official.mjs":"84e5a811e6ba62d69512633ef96da9c439da6f67",
    "scripts/verify-r104-dds-bc2-web.py":"acda92eb32279d7b4b86086141969c9c4c7f8770",
    "scripts/verify-r104-dds-bc2.py":"69c480a933a13aab1e6fe981abe894f6f5ce6908",
    "scripts/verify-r104-uv-range-update.py":"3558f4a272c274f533b81706e0d030be17602cc1",
}
INPUT_SHA="c71cc108082b52ed0d7dd7711e9c91401d29081fd0fc99daa2b10e2816788d21"
OLD_INPUT_SHA="cc7590fb7d390d1b5cc68af295a7bdbab316a30e6ca0c26a688821d6a2047c24"
OLD_BINDING_SHA="7466ddb069a76f5479742b7e1105f4b5eeb64b3c4860a2172a5eb024af5271ac"
CURRENT_SDK_MARKER="3cf946512d039ef1cb694cbb7ddb8ad2d07ebd82a70b296e54096581313e305b"
ASSET_JOIN_SHA="3a4e4912e3a5040403e1483c117ab0cee23f2013c654ffa2fd19bf70598f2eee"
OLD_SDK_MARKER = "405422d8177cd30f125cfba8e8cd0a609fd39dc7bd96b4734612c97674826977"
OLD_ASSET_MARKER = "e6fa46e64b1489899053926f42b52967785a18b48c086d6d9f014e51b1f18a98"
SDK_GUARD = "8b6197325e7b72670cb29586d0f34378296fe5f35330ce5cfac45650a3c24778"
ASSET_GUARD = "8dd8a8fd0958485972c070e3afdf0b68381215ffbc643ba383e3bf9ce06b3436"
ASSET_NATIVE_GUARD = "799ecb23c40f90f9b0028b08234370f9f4b59291fcc2c4f090439a29c1960af4"
SOURCE_ASSET = "fe09a7c31b15f8c45af026c793737007b4ec20217a432701d3a3411bdbdcfd25"
INST_ASSET = "9d63f7d6651c2272c8bfd8b0232b32e23a13d48b027e64c3709b9fa18c298e99"
SDK_RUNTIME = "r104-uv-range-update.test.mjs"
SDK_TYPES = "r104-uv-range-update.types.ts"
ASSET_RUNTIME = "r104-dds-bc2.test.mjs"


def fresh_binding(out,lane,names):
    from artifact_inputs import input_snapshot, WEB_REBUILD_FILES
    from web_sources import verify_current
    web=lane/"packages/tria-web"
    need(sha_file(web/"wasm/BUILD_BINDING.json")==OLD_BINDING_SHA,"exact prior accepted binding")
    old=json.loads((web/"wasm/BUILD_BINDING.json").read_bytes())
    current=input_snapshot(lane,names,"web")
    need(len(current["files"])==453 and current["sha256"]==INPUT_SHA,"exact current compiled closure")
    need(old["inputs"]["sha256"]==OLD_INPUT_SHA and set(old["inputs"]["files"])==set(current["files"]),"exact prior closure")
    changed={n for n in current["files"] if old["inputs"]["files"][n]!=current["files"][n]}
    need(changed=={"crates/tria-assets/src/image_decoders.rs","crates/tria-assets/src/model.rs",
                   "crates/tria-geometry/src/mesh.rs","crates/tria-wasm/src/geometry.rs"},"only four current compiler inputs changed")
    dump(out/"compiler-source-inputs.json",current)
    env=os.environ.copy()
    env["RUSTUP_TOOLCHAIN"]="1.101.0"
    versions={}
    for key,cmd in (("rustc",["rustc","-Vv"]),("cargo",["cargo","-V"]),("wasm-bindgen",["wasm-bindgen","--version"])):
        result=capture(out,key+"-version",cmd,lane,{0},env=env)
        versions[key]=result.stdout.decode().strip()
    need(versions["rustc"].startswith("rustc 1.101.0 ") and versions["cargo"].startswith("cargo 1.101.0 ")
         and versions["wasm-bindgen"]=="wasm-bindgen 0.2.105","exact pinned toolchain and bindgen")
    capture(out,"fresh-web-build",[sys.executable,"-B","scripts/web_sources.py","--build"],lane,{0},env=env)
    binding=verify_current(lane,names,require_tracked=True)
    need(binding["inputs"]==current and binding["mode"]=="fresh_build" and len(binding["outputs"])==11,"actual fresh build source/output binding")
    need(all(binding["tools"][k]==v for k,v in versions.items()),"actual binding tool identity")
    for k in ("packages/tria-web/wasm/tria_wasm_bg.wasm","packages/tria-web/wasm/tria_wasm_gpu_bg.wasm"):
        need(binding["outputs"][k]!=old["outputs"][k],"both WASM outputs changed")
    generated={}
    for name in sorted(WEB_REBUILD_FILES):
        src=lane/name; target=out/"generated"/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,target); generated[name]={"bytes":src.stat().st_size,"sha256":sha_file(src)}
    need(len(generated)==13,"exact 13 generated outputs including binding and stamp")
    stamp=(web/"wasm/SOURCES.sha256").read_text().splitlines()
    need(len(stamp)==464,"actual 464 bound stamp rows")
    dump(out/"fresh-generated-output-inventory.json",generated)
    return binding,generated,WEB_REBUILD_FILES


def fresh_package(out,web,compiler):
    # Build JS/declarations once; do not invoke prepack/a second build.
    need(not (web/"dist").exists(),"fresh emitted directory")
    capture(out,"typescript-emit",["node",compiler,"--project",web/"tsconfig.json"],web,{0})
    emit={p.relative_to(web).as_posix():sha_file(p) for p in sorted((web/"dist").rglob("*")) if p.is_file()}
    need(len(emit)==30,"exact 30 emitted JS/declaration/sourcemap files")
    dump(out/"emitted-file-inventory.json",emit)
    capture(out,"fresh-package-binding-check",["node","check-wasm-binding.mjs"],web,{0})
    packed=capture(out,"npm-pack",["npm","pack","--ignore-scripts","--json","--pack-destination",out],web,{0})
    meta=json.loads(packed.stdout)
    need(len(meta)==1 and meta[0]["filename"]=="tria-rs-web-1.0.0.tgz","one canonical npm pack")
    archive=out/meta[0]["filename"]; data=archive.read_bytes()
    need(meta[0]["size"]==len(data) and meta[0]["shasum"]==hashlib.sha1(data).hexdigest()
         and meta[0]["integrity"]=="sha512-"+base64.b64encode(hashlib.sha512(data).digest()).decode(),"actual npm archive integrity")
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:gz") as tar:
        members=tar.getmembers()
        need(all(m.isfile() and m.name.startswith("package/") and ".." not in PurePosixPath(m.name).parts
                 for m in members),"regular safe npm members")
        files={m.name.removeprefix("package/"):tar.extractfile(m).read() for m in members}
    need(len(members)==len(files)==70 and meta[0]["entryCount"]==70,"exact actual package member count")
    paths=json.loads((HERE/"old-package-member-paths.json").read_bytes())
    need(sorted(files)==paths,"same exact canonical member names as admitted B")
    need({f["path"]:f["size"] for f in meta[0]["files"]}=={k:len(v) for k,v in files.items()},"actual npm pack member report")
    need(all((web/k).read_bytes()==v for k,v in files.items()),"every packed byte exact actual source/emitted/generated")
    need({k:sha(v) for k,v in files.items() if k.startswith("dist/")}==emit,"literal actual emitted package bytes")
    info={"archiveBytes":len(data),"archiveSha256":sha(data),"members":70,"emittedFiles":30,
          "emittedDigest":sha(json.dumps(emit,sort_keys=True,separators=(",",":")).encode()),
          "files":[{"path":k,"bytes":len(v),"sha256":sha(v)} for k,v in sorted(files.items())],
          "allActualPackageBytesExact":True,"actualFreshBuild":True}
    dump(out/"current-package-report.json",info)
    return archive,files,info


def literal_markers(result, prefix, count, expected_sha, out, name):
    rows = [line[len(prefix):] for line in result.stdout.splitlines() if line.startswith(prefix)]
    need(len(rows) == count and (expected_sha is None or sha(b"\n".join(rows)) == expected_sha), f"{name} literal marker oracle")
    (out / f"{name}.raw.jsonl").write_bytes(b"\n".join(rows))
    return rows


def asset_convert(original):
    pairs = [
        (b'"../src/index.ts"', b'"@tria-rs/web"'),
        (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
        (b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)', b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
        (b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)', b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
    ]
    need(sha(original) == SOURCE_ASSET, "asset source fixture hash")
    converted = original
    for before, after in pairs:
        need(converted.count(before) == 1 and after not in converted, "literal asset import replacement")
        converted = converted.replace(before, after)
    need(sha(converted) == INST_ASSET, "installed asset fixture hash")
    reverse = converted
    for before, after in reversed(pairs):
        need(reverse.count(after) == 1 and before not in reverse, "inverse asset import replacement")
        reverse = reverse.replace(after, before)
    need(reverse == original, "asset inverse exact source")
    return converted


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("host", "lane", "out", "consumer"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    host, lane, out, consumer = (getattr(a, n).resolve() for n in ("host","lane","out","consumer"))
    origin = verify_lane(host, lane, out, [(HERE / name, h) for name, h in PATCHES], CHANGED, TREE)
    web = lane / "packages/tria-web"
    names = set(git(lane, "ls-files").splitlines())
    sys.path.insert(0, str(lane / "scripts"))
    from web_sources import verify_current
    binding,generated,allowed=fresh_binding(out,lane,names)
    sdk_path = lane / "scripts/verify-r104-uv-range-update.py"
    asset_path = lane / "scripts/verify-r104-dds-bc2-web.py"
    need(sha_file(sdk_path) == SDK_GUARD and sha_file(asset_path) == ASSET_GUARD
         and sha_file(lane / "scripts/verify-r104-dds-bc2.py") == ASSET_NATIVE_GUARD, "exact frozen guards")
    sdk = runpy.run_path(str(sdk_path), run_name="r104_sdk_guard")
    assets = runpy.run_path(str(asset_path), run_name="r104_assets_guard")
    old_runtime = (web / "test" / SDK_RUNTIME).read_bytes()
    old_types = (web / "test" / SDK_TYPES).read_bytes()
    old_asset = (web / "test" / ASSET_RUNTIME).read_bytes()
    installed_sdk = sdk["installed"](old_runtime,False)
    installed_types = sdk["installed"](old_types,True)
    installed_asset = asset_convert(old_asset)
    for name, data in (("sdk-source-fixture.mjs",old_runtime),("sdk-source-types.ts",old_types),
                       ("sdk-installed-fixture.mjs",installed_sdk),("sdk-installed-types.ts",installed_types),
                       ("asset-source-fixture.mjs",old_asset),("asset-installed-fixture.mjs",installed_asset)):
        (out / name).write_bytes(data)
    package_pins = {"package.json":"ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840",
                    "package-lock.json":"c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037",
                    "tsconfig.json":"8c556da3e8185816a118a4e1b8f422d85e200f8b0ad8b4cd5c6c22c2ac9a0404"}
    need(all(sha_file(web / k) == v for k,v in package_pins.items()), "exact locked source compiler config")
    lock = json.loads((web / "package-lock.json").read_bytes())["packages"]["node_modules/typescript"]
    need(lock["version"] == "6.0.2" and lock["integrity"] ==
         "sha512-bGdAIrZ0wiGDo5l8c++HWtbaNCWTS4UTv7RaTH/ThVIgjkveJt83m74bBHMJkuCbslY8ixgLBVZJIOiQlQTjfQ==",
         "exact locked TypeScript compiler")
    dump(out / "compiler-lock.json", {"files":package_pins,"typescript":lock})
    capture(out,"node-version",["node","--version"],web,{0})
    capture(out,"npm-version",["npm","--version"],web,{0})
    # One lockfile install of the compiler only; never prepack, build, emit or pack.
    capture(out,"npm-compiler-ci",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],web,{0})
    compiler_root=web / "node_modules/typescript"
    compiler=compiler_root / "bin/tsc"
    need(json.loads((compiler_root / "package.json").read_bytes())["version"] == "6.0.2", "actual compiler version")
    version=capture(out,"typescript-version",["node",compiler,"--version"],web,{0})
    need(version.stdout.strip()==b"Version 6.0.2", "actual TSC identity")
    compiler_inventory={f.relative_to(compiler_root).as_posix():sha_file(f) for f in sorted(compiler_root.rglob("*")) if f.is_file()}
    need(len(compiler_inventory)==140, "complete actual TypeScript file inventory")
    dump(out/"compiler-file-inventory.json",compiler_inventory)
    archive,files,canonical=fresh_package(out,web,compiler)
    need(not consumer.exists(), "fresh isolated package consumer")
    consumer.mkdir()
    (consumer/"package.json").write_text('{"private":true,"type":"module"}\n')
    capture(out,"npm-canonical-install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",
             "--no-save","--no-package-lock",archive],consumer,{0})
    package=consumer/"node_modules/@tria-rs/web"
    actual={f.relative_to(package).as_posix():f.read_bytes() for f in package.rglob("*") if f.is_file()}
    need(actual==files and len(actual)==70, "all actual offline-installed member bytes canonical")
    dump(out/"installed-member-proof.json",{"members":70,"literalCanonicalExact":True})
    for name,data in ((SDK_RUNTIME,installed_sdk),(SDK_TYPES,installed_types),(ASSET_RUNTIME,installed_asset)):
        (consumer/name).write_bytes(data)
    receipts={}
    marker_sets={}
    for label,cwd,fixture in (("sdk-source",web,web/"test"/SDK_RUNTIME),
                              ("sdk-installed",consumer,consumer/SDK_RUNTIME),
                              ("assets-source",web,web/"test"/ASSET_RUNTIME),
                              ("assets-installed",consumer,consumer/ASSET_RUNTIME)):
        r=capture(out,label,["node","--test","--test-reporter=tap",fixture],cwd,{0})
        need(not r.stderr,f"{label} empty fixture stderr")
        if label.startswith("sdk"):
            q=sdk["validate"](r.stdout.decode(),r.stderr.decode(),r.returncode,"green")
            need(q["passes"]==6 and q["requiredRed"]==0 and q["tests"]==6, "actual exact SDK current status")
            rows=literal_markers(r,b"# R104_UV_RANGE_UPDATE ",6,CURRENT_SDK_MARKER,out,label)
        else:
            q=assets["guard"](lane,"new",r.stdout.decode(),r.stderr.decode(),r.returncode)
            need(q["passed"]==4 and q["failed"]==0 and q["tests"]==4,"actual exact assets current status")
            rows=literal_markers(r,b"# R104_BC2_WEB ",21,None,out,label)
        dump(out/f"{label}.receipt.json",q)
        receipts[label]=q
        marker_sets[label]=rows
    need(marker_sets["sdk-source"]==marker_sets["sdk-installed"] and
         marker_sets["assets-source"]==marker_sets["assets-installed"], "actual literal source installed streams identical")
    prior=(HERE/"actual-old-sdk-markers.jsonl").read_bytes()
    need(sha(prior)==OLD_SDK_MARKER,"actual old Web marker bytes")
    old_rows=prior.splitlines()
    need(len(old_rows)==6 and all(marker_sets["sdk-source"][i]==old_rows[i] for i in (0,3)),"both literal OLD healthy controls retained")
    for i in (1,2,4,5):
        past=sdk["strict_json"](old_rows[i].decode()); now=sdk["strict_json"](marker_sets["sdk-source"][i].decode())
        need(past["entry"]==now["entry"] and past["case"]==now["case"]+"-absent" and past["types"]==["undefined","undefined"] and past["unchanged"] is True,"actual prior target absence now recovered")
    dump(out/"sdk-current-old-join.json",{"oldArtifact":18351098198,"oldArchiveSHA":"2bfd9d1a4caea64ba719601eb98e51181bdd38a3529b3a7c006a8eeb83fd9190",
         "oldMarkerSHA":OLD_SDK_MARKER,"currentMarkerSHA":CURRENT_SDK_MARKER,"literalHealthyOldControls":2,"intendedOldTargetsRecovered":4,"noOldReplay":True})
    join_path=HERE/"verify-r104-dds-bc2-web-current-join.py"
    need(sha_file(join_path)==ASSET_JOIN_SHA and sha_file(HERE/"actual-old-web-markers.jsonl")==OLD_ASSET_MARKER,"exact independent asset join and prior actual raw")
    joiner=runpy.run_path(str(join_path),run_name="r104_current_asset_join")["join"]
    join=joiner(lane,(HERE/"actual-old-web-markers.jsonl").read_bytes(),
                 (out/"assets-source.stdout").read_bytes(),(out/"assets-source.stderr").read_bytes(),int((out/"assets-source.exit").read_text()),
                 (out/"assets-installed.stdout").read_bytes(),(out/"assets-installed.stderr").read_bytes(),int((out/"assets-installed.exit").read_text()))
    dump(out/"assets-current-old-join.json",join)
    type_receipts={}
    for where,fixture in (("source",web/"test"/SDK_TYPES),("installed",consumer/SDK_TYPES)):
        for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            label=f"types-{where}-{resolution}"
            config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                    "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                    "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(fixture.resolve())]}
            config_file=out/f"{label}.json"
            dump(config_file,config)
            r=capture(out,label,["node",compiler,"--project",config_file,"--pretty","false"],consumer,{0})
            q=sdk["validate_types"](r.stdout.decode(),r.stderr.decode(),r.returncode,"green")
            need(not q["diagnostics"],"strict actual current declarations")
            dump(out/f"{label}.receipt.json",q)
            type_receipts[label]=q
    need(set(git(lane,"diff","--name-only","HEAD").splitlines())<=allowed,"only generated tracked bytes changed after actual proofs")
    need(verify_current(lane,names,require_tracked=True)==binding,"binding unchanged after tests")
    dump(out/"receipt.json",{"schema":"r104-current-shared-web-v1","origin":origin,"canonical":canonical,"binding":binding,"generated":generated,
         "compiler":"6.0.2","compilerFiles":140,"sourceAndInstalledLiteralExact":True,
         "sdk":{k:receipts[k]for k in ("sdk-source","sdk-installed")},
         "assets":{k:receipts[k]for k in ("assets-source","assets-installed")},
         "types":type_receipts,"freshWasmBuildInvocations":1,"tsEmitInvocations":1,"npmPackInvocations":1,"runtimeInvocations":4,"noOldReplay":True})
    manifest(out)


if __name__=="__main__":
    main()
