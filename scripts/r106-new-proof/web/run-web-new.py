#!/usr/bin/env python3
"""R106 shared asset/SDK NEW producer: one real Web build, emit, pack and consumer."""
import argparse, hashlib, io, json, os, re, runpy, subprocess, sys, tarfile
from pathlib import Path
sys.dont_write_bytecode=True
BASE="827fcf19ead697b1dbd6f53f69fdf1b98658bb22"
BASE_TREE="63e7d0e4fb8154e955d89b589541c2beff28cde1"
TREE="11daf2feff6d8cd40be45d8fd07c2504c1349c42"
OLD_BINDING="e5c25c0f4e6fca6e36dd0406217caf9cd82d86d303902bab4f49bbf637ed9b75"
OLD_STAMP="5569f889ad9c31a2c646751a7f7b559d4d67621c0dd29c53e5fd547f1f39bbf4"
OLD_INPUT="1895efda67149e1c4b8ebf82725a4c3df89677c737971a05fb51e203c1731820"
NEW_INPUT="ec47cab849195e04ff9c5b4a98f463fa71da6882d5ce0e7810ca31564b948ecc"
OLD_CANONICAL="e9ab6f03fe168792dc5e54fdf36f4f33563b66bafb939d9768eaf3e2967ddfb0"
OLD_RUNTIME_RECEIPT="bf912bfcc817e0e191c02af671e171dfdfb004679d6b46f70521073cb1ed2f49"
OLD_CANONICAL_RECEIPT="7525f780a38c7292049ae7ae30e01aef91e933ba9925446963df5253327215fe"
LOCK="c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037"
COMPILER="adf50afe53b315792fe4b0527b0d0f5e4568b523c32f18a4cb64457b6db18d88"
OLD_MARKER="1840c1ae860ff6c234f0af667c4ee6ff91dd017695c60a270314823f0046f088"
NEW_MARKER="221b982221f9d008c8194fdc93ddfe7ca210b9ea9b9f0c603b789eb11c73fba8"
ASSET_HELPER="773bdac74c18952747a7d8d046a5efd2c9779d18a42f33fd78a109e3917c4ffb"
ADDED={
    "packages/tria-web/test/r106-transform-batch.test.mjs":"85ce18f92db1d5656f35f4cf6cfc6319f3b14aea40492d430694fe13be5a8777",
    "packages/tria-web/test/r106-transform-batch.types.ts":"e39b5e3b8037703ddb4a1e7869361276a705ab889c5a90e5d6d4a0758b3ec48d",
    "crates/tria-wasm/tests/r106_transform_batch_legacy.rs":"fc1cf16b79f50ed9b26e09660090929bcd7fa6f1568bd3338a7b61c62b1c2f8a",
    "scripts/verify-r106-transform-batch.py":"5970a7da8db1af18ed022aeb0348bc82978de6f029c19f1b58b5ca9031d2dbcd",
    "packages/tria-web/test/r106-tga-rgb555.test.mjs":"884226ae5ebd304325e5ceabdf8b18daefa2facb06da7de90fde672f0f3c267d",
    "crates/tria/tests/r106-tga-rgb555.tsv":"53abe913bb805cc28ff319dd20e0218b3844055135781846baca2c831d18c037",
    "scripts/verify-r106-tga-rgb555.py":"32399dea835f48e6d91091a4006798e1682b6073e5e576ad0432912a440fbc54",
}
PRODUCT={
    "crates/tria-wasm/src/graph.rs":"0c3e7a392c1c1c7065a30f889773aadc30ff86613f7ae98ee379b2d1fde923f0",
    "crates/tria-assets/src/image_decoders.rs":"98ca76f4fe9fb6189c77a0c922fe28c4c62d5f4c39068f3313be8014e63ba26d",
    "packages/tria-web/src/engine.ts":"9176203eebcf4f4b00a3b50b94bf12acb6b91c07ba6b77d93e7e98a3f1fda125",
    "packages/tria-web/src/types.ts":"9df3a1b9348c49ea3cdbe34befd4282b7bfa09ea781ae04da040933860b63303",
    "packages/tria-web/src/views.ts":"342b9371c2d2d2c771b0939824807a51893ab8951fa081385ef0c43d14390303",
}
def sha(b): return hashlib.sha256(b).hexdigest()
def compact(v): return json.dumps(v,sort_keys=True,separators=(",",":")).encode()
def dump(p,v): p.write_bytes((json.dumps(v,indent=2,sort_keys=True)+"\n").encode())
def read(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
    return p.read_bytes()
def git(lane,*args):
    return subprocess.check_output(["git","-C",str(lane),*args],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"})
def gt(lane,*args): return git(lane,*args).decode().strip()
def inventory(root):
    assert root.is_dir() and not root.is_symlink() and root.resolve()==root,root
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
def success(out,label,args,cwd):
    r=capture(out,label,args,cwd)
    assert r.returncode==0,(label,r.returncode)
    return r
def origin(lane):
    assert gt(lane,"rev-parse","HEAD^{tree}")==TREE
    assert gt(lane,"rev-parse","HEAD^^{tree}")==BASE_TREE
    assert [l[7:] for l in gt(lane,"cat-file","-p","HEAD").splitlines() if l.startswith("parent ")]==[BASE]
    diff=gt(lane,"diff","--name-status",BASE,"HEAD").splitlines()
    want=[("A\t" if n in ADDED else "M\t")+n for n in sorted(set(ADDED)|set(PRODUCT))]
    assert diff==want,diff
    pins={**ADDED,**PRODUCT}
    for n,h in pins.items(): assert sha(read(lane/n))==h==sha(git(lane,"show","HEAD:"+n)),n
    return {"head":gt(lane,"rev-parse","HEAD"),"tree":TREE,"parent":BASE,"parentTree":BASE_TREE,"diff":diff,"pins":pins}
def dirty(lane,allow):
    lines=git(lane,"status","--porcelain").decode().splitlines()
    assert all(x.startswith(" M ") and x[3:] in allow for x in lines),lines
    return [x[3:] for x in lines]
def methods(b):
    c=b.decode().partition("export class TriaEngine {")[2].partition("\n}")[0]
    a=re.findall(r"^  (?:static )?([A-Za-z_][A-Za-z_0-9]*)\(",c,re.M)
    assert a and len(a)==len(set(a))
    return sorted(a)
def canonical_inventory(lane,web,archive,old,consumer=None):
    data=read(archive)
    assert 0<len(data)<10*1024*1024 and sha(data)!=OLD_CANONICAL
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:gz") as tar:
        ms=tar.getmembers()
        assert len(ms)==len({m.name for m in ms})==70
        assert all(m.isfile() and m.name.startswith("package/") and ".." not in Path(m.name).parts for m in ms)
        files={m.name.removeprefix("package/"):tar.extractfile(m).read() for m in ms}
    hashes={n:sha(b) for n,b in files.items()}
    assert set(hashes)==set(old["members"])
    assert all(read(web/n)==v for n,v in files.items())
    if consumer is not None:
        pkg=consumer/"node_modules/@tria-rs/web"
        assert inventory(pkg)==hashes and all(read(pkg/n)==v for n,v in files.items())
    emit={n:h for n,h in hashes.items() if n.startswith("dist/")}
    assert len(emit)==30 and len(hashes)-len(emit)==40
    assert emit=={"dist/"+n:h for n,h in inventory(web/"dist").items()}
    assert sum(n.endswith(".js") for n in emit)==10 and sum(n.endswith(".d.ts") for n in emit)==10 and sum(n.endswith(".map") for n in emit)==10
    return {"archiveSha256":sha(data),"archiveBytes":len(data),"members":hashes,
            "memberCount":70,"nonemitCount":40,"emittedCount":30,"emittedSha256":sha(compact(emit)),
            "emittedMembers":emit}
def manifest(out):
    names=sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    (out/"SHA256SUMS").write_text("".join(f"{sha(read(out/n))}  {n}\n" for n in names))
    return len(names)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("lane","out","old-sdk-receipt","old-canonical-report","asset-helper"):
        p.add_argument("--"+name,required=True,type=Path)
    p.add_argument("--tree",required=True)
    x=p.parse_args()
    lane,out=x.lane.resolve(),x.out.resolve()
    assert x.tree==TREE and not out.exists() and out!=lane and lane not in out.parents
    asset_helper=x.asset_helper.resolve()
    assert sha(read(asset_helper))==ASSET_HELPER
    old_r=read(x.old_sdk_receipt.resolve()); old_c=read(x.old_canonical_report.resolve())
    assert sha(old_r)==OLD_RUNTIME_RECEIPT and sha(old_c)==OLD_CANONICAL_RECEIPT
    old,oldpack=json.loads(old_r),json.loads(old_c)
    assert old["phase"]=="old" and old["markerSha256"]==OLD_MARKER and old["tests"]==10 and old["passed"]==4 and old["requiredRed"]==6
    assert oldpack["archiveSha256"]==OLD_CANONICAL and oldpack["memberCount"]==70 and oldpack["emittedCount"]==30
    out.mkdir(parents=True)
    web=lane/"packages/tria-web"
    o=origin(lane);assert not dirty(lane,set())
    dump(out/"origin.json",o)
    (out/"actual-old-sdk.receipt.json").write_bytes(old_r)
    (out/"actual-old-canonical.receipt.json").write_bytes(old_c)
    sys.path.insert(0,str(lane/"scripts"))
    from package import project
    from artifact_inputs import WEB_REBUILD_FILES,input_snapshot
    from web_sources import verify_current
    names={n for n,_ in project(lane)}
    old_binding=read(web/"wasm/BUILD_BINDING.json");old_stamp=read(web/"wasm/SOURCES.sha256")
    assert sha(old_binding)==OLD_BINDING and sha(old_stamp)==OLD_STAMP
    prev=json.loads(old_binding)
    assert prev["inputs"]["sha256"]==OLD_INPUT and len(prev["inputs"]["files"])==462 and len(prev["outputs"])==11
    assert len(WEB_REBUILD_FILES)==13
    assert all(read(lane/n)==git(lane,"show",BASE+":"+n) for n in WEB_REBUILD_FILES)
    updated=dict(prev["inputs"]["files"])
    changes={n:h for n,h in PRODUCT.items() if n in updated}
    assert set(changes)=={"crates/tria-wasm/src/graph.rs","crates/tria-assets/src/image_decoders.rs"}
    updated.update(changes)
    assert sha(compact(updated))==NEW_INPUT
    pre={"sha256":NEW_INPUT,"files":updated}
    assert input_snapshot(lane,names,"web")==pre
    assert all(sha(read(lane/n))==h for n,h in updated.items())
    (out/"accepted-BUILD_BINDING.json").write_bytes(old_binding)
    (out/"accepted-SOURCES.sha256").write_bytes(old_stamp)
    dump(out/"fresh-inputs.json",pre)
    old_api={}
    for name,count in (("tria_wasm.d.ts",187),("tria_wasm_gpu.d.ts",217)):
        old_api[name]=methods(read(web/"wasm"/name))
        assert len(old_api[name])==count and "node_transforms_batch" not in old_api[name]
    for k,args,prefix in (("rustc",["rustc","--version"],b"rustc 1.101.0 "),
                          ("cargo",["cargo","--version"],b"cargo 1.101.0 "),
                          ("bindgen",["wasm-bindgen","--version"],b"wasm-bindgen 0.2.105\n"),
                          ("node",["node","--version"],b"v24.24.0\n")):
        r=success(out,k+"-version",args,lane);assert r.stdout.startswith(prefix) and not r.stderr,k
    # Exactly one actual producer generates CPU and GPU modules; package scripts not invoked.
    success(out,"web-build",["python3","-B","scripts/web_sources.py","--build"],lane)
    binding=verify_current(lane,names,require_tracked=True)
    assert binding["mode"]=="fresh_build" and binding["inputs"]==pre and len(binding["outputs"])==11
    assert set(binding["outputs"])==set(prev["outputs"])
    bound={**binding["inputs"]["files"],**binding["outputs"]}
    stamp=read(web/"wasm/SOURCES.sha256")
    assert len(bound)==473 and len(stamp.decode().splitlines())==473
    assert {n:h for h,n in (l.split("  ",1) for l in stamp.decode().splitlines())}==bound
    assert all(sha(read(lane/n))==h for n,h in bound.items())
    for n in ("tria_wasm_bg.wasm","tria_wasm_gpu_bg.wasm"):
        k="packages/tria-web/wasm/"+n
        assert binding["outputs"][k]!=prev["outputs"][k]
    assert "rustc 1.101.0 " in binding["tools"]["rustc"] and binding["tools"]["cargo"].startswith("cargo 1.101.0 ") and binding["tools"]["wasm-bindgen"]=="wasm-bindgen 0.2.105"
    dirty_paths=dirty(lane,WEB_REBUILD_FILES)
    assert set(dirty_paths)<=WEB_REBUILD_FILES and set(dirty_paths)
    new_api={name:methods(read(web/"wasm"/name)) for name in old_api}
    for n,a in old_api.items(): assert set(new_api[n])-set(a)=={"node_transforms_batch"} and not set(a)-set(new_api[n])
    dump(out/"abi.json",{"old":old_api,"current":new_api,"added":["node_transforms_batch"],"removed":[]})
    generated={}
    for n in sorted(WEB_REBUILD_FILES):
        b=read(lane/n);target=out/"generated"/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
        generated[n]={"sha256":sha(b),"bytes":len(b)}
    assert len(generated)==13
    dump(out/"binding-verified.json",{"binding":binding,"generated":generated,"stampRows":473,"trackedDirty":dirty_paths})
    lock=read(web/"package-lock.json")
    assert sha(lock)==LOCK and json.loads(lock)["packages"]["node_modules/typescript"]["version"]=="6.0.2"
    assert not (web/"node_modules").exists() and not (web/"dist").exists()
    success(out,"compiler-install",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],web)
    compiler=web/"node_modules/typescript/bin/tsc"
    assert json.loads(read(compiler.parent.parent/"package.json"))["version"]=="6.0.2"
    ci=inventory(compiler.parent.parent);assert len(ci)==140
    dump(out/"compiler-file-inventory.json",ci);assert sha(read(out/"compiler-file-inventory.json"))==COMPILER
    r=success(out,"typescript-version",["node",compiler,"--version"],web)
    assert r.stdout==b"Version 6.0.2\n" and not r.stderr
    success(out,"emit",["node",compiler,"--project",web/"tsconfig.json"],web)
    assert len(inventory(web/"dist"))==30
    pack=out/"pack";pack.mkdir()
    r=success(out,"npm-pack",["npm","pack","--ignore-scripts","--json","--pack-destination",pack],web)
    pr=json.loads(r.stdout);assert len(pr)==1 and pr[0]["filename"]=="tria-rs-web-1.0.0.tgz"
    archive=pack/pr[0]["filename"]
    package=canonical_inventory(lane,web,archive,oldpack)
    assert list(pack.iterdir())==[archive]
    assert {row["path"]:row["size"] for row in pr[0]["files"]}=={n:(web/n).stat().st_size for n in package["members"]}
    assert len(pr[0]["files"])==70 and pr[0]["entryCount"]==70
    dump(out/"canonical-verified.json",package)
    # Consumer is outside both lane and retained evidence; source fixtures are exact.
    import tempfile
    with tempfile.TemporaryDirectory(prefix="r106-current-consumer-") as td:
        consumer=Path(td).resolve();dump(consumer/"package.json",{"private":True,"type":"module"})
        success(out,"consumer-install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--no-package-lock",archive],consumer)
        assert canonical_inventory(lane,web,archive,oldpack,consumer)==package
        sdk=out/"sdk";sdk.mkdir()
        guard=runpy.run_path(str(lane/"scripts/verify-r106-transform-batch.py"),run_name="r106_sdk_new_guard")
        source=web/"test/r106-transform-batch.test.mjs";types=web/"test/r106-transform-batch.types.ts"
        installed=consumer/source.name;itypes=consumer/types.name
        assert not installed.exists() and not itypes.exists()
        installed.write_bytes(guard["installed"](read(source)))
        itypes.write_bytes(guard["installed"](read(types),True))
        for label,path in (("source-fixture.mjs",source),("installed-fixture.mjs",installed),("source-types.ts",types),("installed-types.ts",itypes)):
            (sdk/label).write_bytes(read(path))
        runtime={"sdk-source":capture(sdk,"sdk-source",["node","--test","--test-reporter=tap",source],web),
                 "sdk-installed":capture(sdk,"sdk-installed",["node","--test","--test-reporter=tap",installed],consumer)}
        strict={}
        for where,path in (("source",types),("installed",itypes)):
            for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
                label=f"types-{where}-{resolution}"
                config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                         "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                         "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(path)]}
                cf=sdk/(label+".json");dump(cf,config)
                strict[label]=capture(sdk,label,["node",compiler,"--project",cf,"--pretty","false"],consumer)
        assets=capture(out,"assets-helper",["python3","-B",asset_helper,"--lane",lane,"--tree",TREE,"--consumer",consumer,"--canonical",archive,"--out",out/"assets-web"],lane)
        actual={};type_receipts={}
        for label,r in runtime.items():
            q=guard["validate"](r.stdout.decode(),r.stderr.decode(),r.returncode,"new")
            assert q["tests"]==q["passed"]==10 and q["requiredRed"]==0 and q["markerSha256"]==NEW_MARKER
            dump(sdk/(label+".receipt.json"),q);actual[label]=q
        assert actual["sdk-source"]==actual["sdk-installed"]
        cur=actual["sdk-source"]["literalRows"]
        assert len(old["literalRows"])==len(cur)==10
        for i,(a,b) in enumerate(zip(old["literalRows"],cur)):
            if i in (0,1,5,6): assert a==b
            else:
                aa,bb=json.loads(a),json.loads(b)
                assert aa["entry"]==bb["entry"] and aa["case"]==bb["case"]+"-absent" and aa["gold"]==bb["gold"]
                assert aa["types"]==["undefined","undefined"] and aa["missingFacadeInvocations"]==1 and aa["unchanged"] is True
        for label,r in strict.items():
            q=guard["validate_types"](r.stdout.decode(),r.stderr.decode(),r.returncode,"new")
            assert q=={"phase":"new","diagnostics":[]}
            dump(sdk/(label+".receipt.json"),q);type_receipts[label]=q
        assert assets.returncode==0
        aj=json.loads(read(out/"assets-web/joined.json"))
        assert aj["status"]=="PASS" and aj["rows"]==44 and aj["old"]==0 and aj["sourceInstalledLiteralExact"] is True
        assert origin(lane)==o and dirty(lane,WEB_REBUILD_FILES)==dirty_paths
        assert verify_current(lane,names,require_tracked=True)==binding
        assert all(sha(read(lane/n))==row["sha256"] for n,row in generated.items())
        assert canonical_inventory(lane,web,archive,oldpack,consumer)==package
        assert inventory(compiler.parent.parent)==ci
        assert sha(read(installed))==guard["INSTALLED_SHA"] and sha(read(itypes))==guard["INSTALLED_TYPE_SHA"]
    joined={"schema":"tria-r106-shared-web-new-v1","origin":o,"canonical":package,"binding":binding,"generated":generated,
            "compilerFileCount":140,"compilerInventorySha256":COMPILER,"compilerLockSha256":LOCK,
            "actualRuntime":actual,"actualStrict":type_receipts,"actualAssets":aj,"sameLiteralRuntimeRows":True,
            "actualOldReceiptSha256":OLD_RUNTIME_RECEIPT,"actualOldCanonicalReceiptSha256":OLD_CANONICAL_RECEIPT,
            "oldRuntimeMarkersSha256":OLD_MARKER,"newRuntimeMarkersSha256":NEW_MARKER,"sdkRuntimeInvocations":2,"sdkStrictInvocations":4,
            "assetRuntimeInvocations":2,"webBuildInvocations":1,"emitInvocations":1,"packagePackInvocations":1,
            "compilerInstallInvocations":1,"consumerInstallInvocations":1}
    dump(out/"joined.json",joined)
    count=manifest(out)
    print(json.dumps({"schema":joined["schema"],"status":"PASS","head":o["head"],"tree":TREE,
          "sdkRuntimeEach":{"tests":10,"passed":10},"sdkMarkerSha256":NEW_MARKER,"assetRows":44,
          "strictModes":list(type_receipts),"manifestRows":count,"canonical":package["archiveSha256"],
          "inputCount":462,"outputs":11,"stampRows":473,"generatedCount":13},sort_keys=True,separators=(",",":")))
if __name__=="__main__": main()
