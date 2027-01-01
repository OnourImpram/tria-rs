#!/usr/bin/env python3
"""One R107 corrected shared Web producer, then two independent observers."""
import argparse,hashlib,json,os,pathlib,runpy,subprocess,sys
sys.dont_write_bytecode=True
P=pathlib.Path
H=P(__file__).resolve().parent
TREE="175416396e9e729555469f78f3e510298540edb9"
S=runpy.run_path(str(H/"run-sdk-web-new.py"),run_name="r107_shared_sdk_helpers")
sha=S["sha"];read=S["read"];dump=S["dump"];git=S["git"];capture=S["capture"];inventory=S["inventory"]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lane",required=True,type=P);p.add_argument("--tree",required=True)
    p.add_argument("--out",required=True,type=P);p.add_argument("--asset-helper",required=True,type=P)
    a=p.parse_args();lane,out,asset=(v.resolve() for v in (a.lane,a.out,a.asset_helper))
    assert a.tree==TREE and not out.exists() and out!=lane and lane not in out.parents
    assert sha(read(H/"run-sdk-web-new.py"))=="5b914a4c9df09dfe4d174282b182c781160c3a3374768a45dad918fb6fa770d5"
    assert sha(read(H/"actual-old-sdk-markers.jsonl"))==S["OLD_MARKER"]
    assert sha(read(asset))=="d8e2dd05f2ee1264895c4e2e8364072a260d08adc9f67c14d7326f3b24895a57"
    assert sha(read(asset.parent/"old-controls.json"))=="571c3e400a52e1eab32dfef0ae7e69aa60367feb352a4a455bf7c6f8c96eac5a"
    assert sha(read(asset.parent/"verify-assets-old-new-join.py"))=="a8ff60236a895c85d828481e7fd44fd9b0485460c5f16cf85ac8cf7c45e16ce3"
    sys.path.insert(0,str(lane/"scripts"))
    from package import project
    from artifact_inputs import WEB_REBUILD_FILES,input_snapshot
    out.mkdir(parents=True)
    assert os.environ.get("RUSTUP_TOOLCHAIN")=="1.101.0"
    origin=S["origin"](lane,TREE)
    dump(out/"origin.json",origin)
    web=lane/"packages/tria-web"
    assert sha(read(web/"package-lock.json"))==S["LOCK"]
    (out/"package-lock.json").write_bytes(read(web/"package-lock.json"))
    old_binding=json.loads(git(lane,"show",S["BASE"]+":packages/tria-web/wasm/BUILD_BINDING.json"))
    assert sha(read(web/"wasm/BUILD_BINDING.json"))==S["BINDING"] and sha(read(web/"wasm/SOURCES.sha256"))==S["STAMP"]
    initial=input_snapshot(lane,{n for n,_ in project(lane,rebuilding_web=True)},"web")
    expected=dict(old_binding["inputs"]["files"]);expected["crates/tria-assets/src/gltf/mod.rs"]=S["PRODUCT"]["crates/tria-assets/src/gltf/mod.rs"]
    assert len(expected)==466 and initial["files"]==expected and initial["sha256"]==S["CURRENT_INPUT"]
    dump(out/"fresh-build-inputs.json",initial)
    commands=[
        ("rustc-version",["rustc","-Vv"],lane,b"rustc 1.101.0 "),
        ("cargo-version",["cargo","-V"],lane,b"cargo 1.101.0 "),
        ("wasm-bindgen-version",["wasm-bindgen","--version"],lane,b"wasm-bindgen 0.2.105"),
        ("node-version",["node","--version"],web,b"v24.24.0"),
        ("npm-version",["npm","--version"],web,b""),
    ]
    for label,argv,cwd,prefix in commands:
        r=capture(out,label,argv,cwd);assert r.returncode==0 and not r.stderr and r.stdout.strip() and r.stdout.startswith(prefix),label
    assert not (web/"node_modules").exists() and not (web/"dist").exists()
    # Fresh two-WASM build exactly once, not an npm prepack's implicit rebuild.
    r=capture(out,"web-build",[sys.executable,"-B",lane/"scripts/web_sources.py","--build"],lane)
    assert r.returncode==0 and b"Bound 466 source files and 11 generated files" in r.stdout
    b=S["binding"](lane,web)
    dump(out/"binding-verified.json",b)
    assert S["origin"](lane,TREE,True)==origin
    generated=out/"generated"
    for n,h in b["generated"].items():
        target=generated/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(read(lane/n));assert sha(read(target))==h
    assert len(inventory(generated))==13
    r=capture(out,"compiler-install",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],web)
    assert r.returncode==0
    compiler=web/"node_modules/typescript/bin/tsc"
    cinv=inventory(compiler.parent.parent);dump(out/"compiler-file-inventory.json",cinv)
    assert len(cinv)==140 and sha(read(out/"compiler-file-inventory.json"))==S["COMPILER"]
    r=capture(out,"typescript-version",["node",compiler,"--version"],web)
    assert r.returncode==0 and r.stdout==b"Version 6.0.2\n" and not r.stderr
    r=capture(out,"typescript-emit",["node",compiler,"--project",web/"tsconfig.json"],web)
    assert r.returncode==0 and not r.stdout and not r.stderr
    emits=inventory(web/"dist");assert len(emits)==30
    emitted=out/"emitted"
    for n,h in emits.items():
        target=emitted/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(read(web/"dist"/n));assert sha(read(target))==h
    assert inventory(emitted)==emits
    dump(out/"emitted-file-inventory.json",emits)
    pack=out/"package";pack.mkdir()
    r=capture(out,"npm-pack",["npm","pack","--ignore-scripts","--json","--pack-destination",pack],web)
    assert r.returncode==0
    pack_report=json.loads(r.stdout);assert isinstance(pack_report,list) and len(pack_report)==1
    canonical=pack/"tria-rs-web-1.0.0.tgz";assert canonical.is_file() and set(p.name for p in pack.iterdir())=={canonical.name}
    assert pack_report[0]["filename"]==canonical.name
    consumer=out.parent/(out.name+"-consumer");assert not consumer.exists()
    consumer.mkdir();(consumer/"package.json").write_text('{"private":true,"type":"module"}\n')
    r=capture(out,"canonical-install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--no-save","--no-package-lock",canonical],consumer)
    assert r.returncode==0
    can=S["verify_consumer"](lane,web,consumer,canonical)
    dump(out/"canonical-verified.json",can)
    assert {n:sha(read(web/"dist"/n)) for n in emits}==emits
    assert S["origin"](lane,TREE,True)==origin and S["binding"](lane,web)==b
    # A failed observer may not suppress the other actual attempt.
    shared=["--lane",lane,"--tree",TREE,"--consumer",consumer,"--canonical",canonical]
    jobs=[
        ("assets-helper",asset,[*shared,"--out",out/"assets-web"]),
        ("sdk-helper",H/"run-sdk-web-new.py",[*shared,"--compiler",compiler,"--old-markers",H/"actual-old-sdk-markers.jsonl","--out",out/"sdk"]),
    ]
    results={}
    for label,helper,args in jobs:
        r=capture(out,label,[sys.executable,"-B",helper,*args],lane)
        results[label]={"exit":r.returncode,"stdoutBytes":len(r.stdout),"stderrBytes":len(r.stderr),"stdoutSha256":sha(r.stdout),"stderrSha256":sha(r.stderr)}
        sys.stdout.buffer.write(r.stdout);sys.stderr.buffer.write(r.stderr)
    dump(out/"observer-attempts.json",results)
    assert all(x["exit"]==0 for x in results.values()),results
    sdk=json.loads(read(out/"sdk/joined.json"))
    assert sdk["canonical"]==can and sdk["binding"]==b and sdk["origin"]==origin
    assert sdk["oldRuntimeMarkersSha256"]==S["OLD_MARKER"] and sdk["newRuntimeMarkersSha256"]==S["NEW_MARKER"]
    assert sdk["runtimeInvocations"]==2 and sdk["strictInvocations"]==4
    assert (out/"assets-web/source.receipt.json").is_file() and (out/"assets-web/installed.receipt.json").is_file()
    assert S["origin"](lane,TREE,True)==origin and S["binding"](lane,web)==b and S["verify_consumer"](lane,web,consumer,canonical)==can
    assert inventory(compiler.parent.parent)==cinv and inventory(emitted)==emits
    joined={"schema":"tria-r107-shared-web-new-v1","origin":origin,"binding":b,"canonical":can,
            "observerAttempts":results,"freshWebBuildInvocations":1,"compilerInstallInvocations":1,
            "typescriptEmitInvocations":1,"packagePackInvocations":1,"canonicalInstallInvocations":1,
            "sdkRuntimeInvocations":2,"sdkStrictInvocations":4,"assetRuntimeInvocations":2,
            "compilerFiles":140,"compilerInventorySha256":S["COMPILER"],"emittedFiles":30,"typedBatchPublicAbiUnchanged":True}
    dump(out/"joined.json",joined)
    count=S["manifest"](out)
    print(json.dumps({"schema":joined["schema"],"status":"PASS","tree":TREE,"canonicalSha256":can["archiveSha256"],
                      "inputs":466,"outputs":11,"generated":13,"emitted":30,"packageMembers":70,
                      "runtimeSDKEach":14,"strictSDK":4,"manifestRows":count},sort_keys=True,separators=(",",":")))

if __name__=="__main__": main()
