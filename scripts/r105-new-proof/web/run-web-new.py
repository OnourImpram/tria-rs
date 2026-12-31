#!/usr/bin/env python3
"""R105 NEW shared SDK + assets: one fresh build, one emit, one canonical package, exact frozen witnesses."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile

BASE="e962137a1b61ae4a4b923966d8e082dcef0f54ac"
BASE_TREE="5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0"
TREE="914edec0b561dffa995175c4aedea61bd4425d34"
INPUT_SHA="609bb885eb2d2f5aaf52ec7b19efb7f1573aecf307c20b1f24cd7ef37464d29b"
OLD_INPUT_SHA="56eeeee41b0ec808f6a4d4be4639c5cddddadde554336bcbf99424c7d6859b06"
PIN={
  "crates/tria-assets/fixtures/r105-morph-quantization.json": "70918259bbf91686b6fae9076459009d84fa40d9d9e07e11d2c53793c9bf0f98",
  "packages/tria-web/test/r105-morph-quantization.test.mjs": "5cb87e1576538fb5049e458449b395d9be67cd01356491964d20de8e97833441",
  "packages/tria-web/test/r105-node-direction.test.mjs": "a1970bd6e3fb925af994714ddc0e09f2b663d32482b01218795381b79ea3d1ab",
  "packages/tria-web/test/r105-node-direction.types.ts": "69cb484ba74bc61c61d83ac6b899edb8f240a9f932076b07a0c50dce543385bf",
  "scripts/r105-node-direction-reference.mjs": "6443baedb888d447055f106ba2f498dec4173988569aa2fa71bb40676a5c8341",
  "scripts/verify-r105-morph-quantization.py": "8337dcc30bfbdef47a21ed064c2d700f7e5bc1f533e5da813ce389795b6dd2cc",
  "scripts/verify-r105-node-direction.py": "040696116053ee290afef3c2e325ab1378c38159ccd2938e2a3ed5267beae48e",
  "crates/tria-assets/src/gltf/access.rs": "1e75a5d16cf3a3ccf0e85af83242d0559e6d3c1712177a5fe8751f672fec1150",
  "crates/tria-assets/src/gltf/geometry.rs": "9e45acfb3d7531413b16acad6bfd6459926087845b37f25e0d9b68bd61b4cc09",
  "crates/tria-wasm/src/graph.rs": "39a1f295895de1ce9b422aa5f39ea5a719c77be9b78a95cdf4ec4e9b0f025c0d",
  "packages/tria-web/src/engine.ts": "e52eefbafc004924fa922a7dbec3516531a0f9a39e798558985a5c235d5324e2"
}
CHANGED_INPUTS={n for n in PIN if n.endswith(".rs")}
OLD_RECEIPT_SHA="1d189fa3382a294c8fec9fd03fd4106cada4778f34b62ba8df0f7c77fdac7c94"
OLD_MARKER_SHA="0faa3ad12ec213922e41b848a331041fda2bd79fd5e1ba881da2c8010b2ad765"
GREEN_MARKER_SHA="d3738b7c7f9aa45d113185e2427b35e885f8b601ef1763adfdaf15a951e3f62c"
OLD_TAR_SHA="90dffe2710682bfcf469bd17b9083a566351b15bab89428432ced235b69665c1"
OLD_COMPILER_SHA="adf50afe53b315792fe4b0527b0d0f5e4568b523c32f18a4cb64457b6db18d88"
ASSET_HELPER_SHA="2d0a166e26d70d0509b5c5eb3bc4d3e2a604e0c04bcda2af404338bd4a0cdab7"
ABI={"node_local_direction_to_world","node_world_direction_to_local"}

def sha(b): return hashlib.sha256(b).hexdigest()
def compact(v): return json.dumps(v,sort_keys=True,separators=(",",":")).encode()
def dump(path,v): path.write_bytes((json.dumps(v,indent=2,sort_keys=True)+"\n").encode())
def read(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
    return p.read_bytes()
def git(lane,*args): return subprocess.check_output(["git","-C",str(lane),*args])
def git_text(lane,*args): return git(lane,*args).decode().strip()
def names(lane): return git(lane,"ls-files","-z").decode().rstrip("\0").split("\0")
def inventory(root):
    assert root.is_dir() and root.resolve()==root and not root.is_symlink(),root
    result={}
    for p in sorted(root.rglob("*")):
        assert not p.is_symlink() and p.resolve()==p,p
        if p.is_file(): result[p.relative_to(root).as_posix()]=sha(read(p))
        else: assert p.is_dir()
    return result
def capture(out,label,args,cwd):
    command=[str(x) for x in args]
    dump(out/(label+".argv.json"),{"argv":command,"cwd":str(cwd)})
    r=subprocess.run(command,cwd=cwd,check=False,capture_output=True,env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"})
    (out/(label+".stdout")).write_bytes(r.stdout)
    (out/(label+".stderr")).write_bytes(r.stderr)
    (out/(label+".exit")).write_text(str(r.returncode)+"\n")
    return r
def require_success(r,label):
    if r.returncode!=0:
        sys.stderr.buffer.write(r.stderr)
        sys.stdout.buffer.write(r.stdout)
        raise RuntimeError(f"{label} exit {r.returncode}")
def origin(lane):
    assert git_text(lane,"rev-parse","HEAD^")==BASE
    assert git_text(lane,"rev-parse","HEAD^^{tree}")==BASE_TREE
    assert git_text(lane,"rev-parse","HEAD^{tree}")==TREE
    diff=git_text(lane,"diff","--name-status",BASE,"HEAD").splitlines()
    assert diff==sorted((("M" if n in CHANGED_INPUTS or n=="packages/tria-web/src/engine.ts" else "A")+"\t"+n for n in PIN),key=lambda r:r.split("\t",1)[1])
    for n,h in PIN.items():
        assert sha(read(lane/n))==h==sha(git(lane,"show","HEAD:"+n)),n
    return {"head":git_text(lane,"rev-parse","HEAD"),"parent":BASE,"tree":TREE,"parentTree":BASE_TREE,"diff":diff,"pins":PIN}
def generated_only(lane,allowed):
    assert not git_text(lane,"ls-files","--others","--exclude-standard")
    dirty=set(git(lane,"diff","--name-only","HEAD","-z").decode().rstrip("\0").split("\0"))-{""}
    assert dirty and dirty<=allowed,dirty
    return dirty
def package_members(archive):
    with tarfile.open(fileobj=io.BytesIO(read(archive)),mode="r:gz") as tf:
        members=tf.getmembers()
        assert len(members)==len({m.name for m in members})==70
        assert all(m.isfile() and m.name.startswith("package/") and ".." not in m.name.split("/") for m in members)
        return {m.name.removeprefix("package/"):tf.extractfile(m).read() for m in members}
def validate_package(web,consumer,archive,old,pack_report):
    files=package_members(archive)
    hashes={n:sha(v) for n,v in files.items()}
    assert set(hashes)==set(old["canonical"]["memberHashes"])
    for n,value in files.items(): assert read(web/n)==value,n
    consumer_pkg=consumer/"node_modules/@tria-rs/web"
    assert inventory(consumer_pkg)==hashes
    assert all(read(consumer_pkg/n)==value for n,value in files.items())
    assert isinstance(pack_report,list) and len(pack_report)==1
    assert {v["path"]:v["size"] for v in pack_report[0]["files"]}=={n:len(v) for n,v in files.items()}
    assert pack_report[0]["filename"]==archive.name
    emits={n:v for n,v in hashes.items() if n.startswith("dist/")}
    assert len(emits)==30 and inventory(web/"dist")=={n.removeprefix("dist/"):v for n,v in emits.items()}
    assert sha(read(archive))!=OLD_TAR_SHA
    return {"archiveBytes":len(read(archive)),"archiveSha256":sha(read(archive)),"memberCount":70,
            "members":hashes,"emittedCount":30,"emittedSHA":sha(compact(emits))}
def snapshot_generated(lane,out,binding,allowed,old_binding):
    files={}
    for path in sorted(allowed):
        data=read(lane/path)
        target=out/"generated"/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
        files[path]=sha(data)
    assert len(files)==13 and len(binding["outputs"])==11
    assert all(files[n]==v for n,v in binding["outputs"].items())
    assert all(files["packages/tria-web/wasm/"+n]!=sha(git(lane,"show",BASE+":packages/tria-web/wasm/"+n))
               for n in ("tria_wasm_bg.wasm","tria_wasm_gpu_bg.wasm"))
    abi={}
    for module in ("tria_wasm","tria_wasm_gpu"):
        path="packages/tria-web/wasm/"+module+".d.ts"
        baseline=git(lane,"show",BASE+":"+path).decode()
        actual=read(lane/path).decode()
        methods=lambda text:set(re.findall(r"^  (\w+)\(",text,re.M))
        former=methods(baseline);curr=methods(actual)
        assert not ABI&former and curr-former==ABI and former<=curr
        for method in ABI: assert f"  {method}(id: number, direction: Float32Array): Float32Array;" in actual
        abi[module]={"old":len(former),"new":len(curr),"added":sorted(curr-former),"removed":sorted(former-curr)}
    return {"files":files,"ABI":abi,"oldBindingSha":sha(compact(old_binding))}
def main(lane,out,old_receipt,asset_helper):
    assert not out.exists();out.mkdir(parents=True)
    assert sha(read(old_receipt))==OLD_RECEIPT_SHA
    old=json.loads(read(old_receipt))
    assert old["origin"]["base"]==BASE and old["origin"]["baseTree"]==BASE_TREE
    assert old["canonical"]["archiveSha256"]==OLD_TAR_SHA
    assert old["runtime"]["sdk-source"]==old["runtime"]["sdk-installed"]
    old_rows=old["runtime"]["sdk-source"]["literalRows"]
    assert len(old_rows)==8 and sha("\n".join(old_rows).encode())==OLD_MARKER_SHA
    (out/"old-sdk-receipt.json").write_bytes(read(old_receipt))
    assert sha(read(asset_helper))==ASSET_HELPER_SHA
    src_origin=origin(lane);dump(out/"source-origin.json",src_origin)
    assert not git_text(lane,"status","--porcelain")
    sys.path.insert(0,str(lane/"scripts"))
    from artifact_inputs import input_snapshot,WEB_REBUILD_FILES
    from web_sources import verify_current
    tracked=names(lane)
    initial=input_snapshot(lane,tracked,"web")
    assert len(initial["files"])==458 and initial["sha256"]==INPUT_SHA
    old_binding=json.loads(git(lane,"show",BASE+":packages/tria-web/wasm/BUILD_BINDING.json"))
    assert old_binding["inputs"]["sha256"]==OLD_INPUT_SHA and set(initial["files"])==set(old_binding["inputs"]["files"])
    assert {n for n,h in initial["files"].items() if h!=old_binding["inputs"]["files"][n]}==CHANGED_INPUTS
    assert all(initial["files"][n]==PIN[n] for n in CHANGED_INPUTS)
    assert all(read(lane/n)==git(lane,"show",BASE+":"+n) for n in WEB_REBUILD_FILES)
    dump(out/"current-inputs-before.json",initial)
    web=lane/"packages/tria-web"
    assert not (web/"dist").exists() and not (web/"node_modules").exists()
    for label,args,prefix in (
        ("node-version",["node","--version"],b"v24.24.0\n"),
        ("rustc-version",["rustc","--version"],b"rustc 1.101.0 "),
        ("cargo-version",["cargo","--version"],b"cargo 1.101.0 "),
        ("wasm-bindgen-version",["wasm-bindgen","--version"],b"wasm-bindgen 0.2.105"),
    ):
        r=capture(out,label,args,lane);require_success(r,label);assert r.stdout.startswith(prefix) and not r.stderr
    build=capture(out,"web-build",[sys.executable,"scripts/web_sources.py","--build"],lane)
    require_success(build,"one fresh Web producer")
    binding=verify_current(lane,tracked,require_tracked=True)
    assert binding["inputs"]==initial and binding["mode"]=="fresh_build"
    assert binding["tools"]["rustc"].startswith("rustc 1.101.0 ") and binding["tools"]["cargo"].startswith("cargo 1.101.0 ")
    assert binding["tools"]["wasm-bindgen"]=="wasm-bindgen 0.2.105"
    allowed=set(WEB_REBUILD_FILES); dirty=generated_only(lane,allowed)
    gen=snapshot_generated(lane,out,binding,allowed,old_binding);dump(out/"generated-receipt.json",gen)
    dump(out/"current-binding.json",binding)
    assert origin(lane)==src_origin
    lock=json.loads(read(web/"package-lock.json"))["packages"]["node_modules/typescript"]
    assert lock["version"]=="6.0.2" and sha(read(web/"package-lock.json"))=="c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037"
    cmd=capture(out,"compiler-install",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],web);require_success(cmd,"pinned compiler install")
    compiler=web/"node_modules/typescript/bin/tsc"
    cinv=inventory(compiler.parent.parent);assert len(cinv)==140
    dump(out/"compiler-file-inventory.json",cinv)
    assert sha(read(out/"compiler-file-inventory.json"))==OLD_COMPILER_SHA
    r=capture(out,"typescript-version",["node",compiler,"--version"],web);require_success(r,"compiler version");assert r.stdout==b"Version 6.0.2\n" and not r.stderr
    r=capture(out,"typescript-emit",["node",compiler,"-p",web/"tsconfig.json"],web);require_success(r,"single TypeScript emit");assert not r.stdout and not r.stderr
    assert len(inventory(web/"dist"))==30
    r=capture(out,"canonical-pack",["npm","pack","--ignore-scripts","--json","--pack-destination",out],web);require_success(r,"single canonical pack")
    report=json.loads(r.stdout);archive=out/"tria-rs-web-1.0.0.tgz"
    assert archive.exists() and report[0]["filename"]==archive.name
    with tempfile.TemporaryDirectory(prefix="r105-web-consumer-",dir=os.environ.get("RUNNER_TEMP")) as tmp:
        consumer=Path(tmp).resolve()
        (consumer/"package.json").write_text('{"private":true,"type":"module"}\n')
        r=capture(out,"canonical-install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--no-save","--no-package-lock",archive],consumer);require_success(r,"single clean offline canonical install")
        pkg=validate_package(web,consumer,archive,old,report);dump(out/"canonical-package.json",pkg)
        # Run asset and SDK scoped proofs on the same installed package.
        asset=capture(out,"assets-helper",["bash",asset_helper,lane,consumer,out/"assets-web"],lane)
        sdk=out/"sdk";sdk.mkdir()
        guard=runpy.run_path(str(lane/"scripts/verify-r105-node-direction.py"),run_name="r105_sdk_new_guard")
        src=web/"test/r105-node-direction.test.mjs";typ=web/"test/r105-node-direction.types.ts"
        installed=consumer/src.name;installed_types=consumer/typ.name
        assert not installed.exists() and not installed_types.exists()
        installed.write_bytes(guard["installed"](read(src)));installed_types.write_bytes(guard["installed"](read(typ),True))
        for label,path in (("source-fixture.mjs",src),("installed-fixture.mjs",installed),("source-types.ts",typ),("installed-types.ts",installed_types)):
            (sdk/label).write_bytes(read(path))
        runtime={
            "sdk-source":capture(sdk,"sdk-source",["node","--test","--test-reporter=tap",src],web),
            "sdk-installed":capture(sdk,"sdk-installed",["node","--test","--test-reporter=tap",installed],consumer),
        }
        tsc={}
        for where,path in (("source",typ),("installed",installed_types)):
            for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
                label=f"types-{where}-{resolution}"
                config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                        "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                        "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(path)]}
                conf=sdk/(label+".json");dump(conf,config)
                tsc[label]=capture(sdk,label,["node",compiler,"--project",conf,"--pretty","false"],consumer)
        raw_results={}
        for label,r in runtime.items():
            q=guard["validate"](r.stdout.decode(),r.stderr.decode(),r.returncode,"new")
            assert q["tests"]==q["passed"]==8 and q["requiredRed"]==0 and q["markerSha256"]==GREEN_MARKER_SHA
            dump(sdk/(label+".receipt.json"),q);raw_results[label]=q
        assert raw_results["sdk-source"]==raw_results["sdk-installed"]
        current=raw_results["sdk-source"]["literalRows"]
        for index in (0,4): assert current[index]==old_rows[index]
        for i,(former,now) in enumerate(zip(old_rows,current)):
            a,b=json.loads(former),json.loads(now)
            assert a["entry"]==b["entry"] and a["gold"]==b["gold"]
            if i not in (0,4): assert a["case"]==b["case"]+"-absent" and a["types"]==["undefined"]*4 and a["missingFacadeInvocations"]==2 and a["unchanged"] is True
        typ_results={}
        for label,r in tsc.items():
            q=guard["validate_types"](r.stdout.decode(),r.stderr.decode(),r.returncode,"new")
            assert q=={"phase":"new","diagnostics":[]}
            dump(sdk/(label+".receipt.json"),q);typ_results[label]=q
        assert origin(lane)==src_origin and verify_current(lane,tracked,require_tracked=True)==binding and generated_only(lane,allowed)==dirty
        assert all(sha(read(lane/n))==h for n,h in gen["files"].items())
        assert validate_package(web,consumer,archive,old,report)==pkg and inventory(compiler.parent.parent)==cinv
        result={"schema":"tria-r105-new-shared-web-v1","origin":src_origin,
                "currentBinding":binding["inputs"]["sha256"],"generated":gen,"canonical":pkg,
                "runtime":raw_results,"strictTypes":typ_results,"oldArtifact":18362205429,
                "oldMarkerSHA":OLD_MARKER_SHA,"oldReceiptSHA":OLD_RECEIPT_SHA,"officialOldReferenceSHA":old["officialStdoutSha"],
                "buildInvocations":1,"compilerInstallInvocations":1,"emitInvocations":1,"packInvocations":1,
                "canonicalInstallInvocations":1,"runtimeInvocationsSDK":2,"strictTypeInvocations":4,
                "assetHelperExit":asset.returncode,"oldReferenceReplays":0,"otherExistingSuiteReplays":0}
        dump(out/"sdk-receipt.json",result)
        require_success(asset,"asset frozen NEW")
        assert (out/"assets-web/source.receipt.json").is_file() and (out/"assets-web/installed.receipt.json").is_file()
    print("R105_SHARED_WEB_NEW_HARD_PASS one fresh Web build, one emit, one package and exact current source/consumer proofs")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("lane","out","old-receipt","asset-helper"):p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    main(a.lane.resolve(),a.out.resolve(),a.old_receipt.resolve(),a.asset_helper.resolve())
