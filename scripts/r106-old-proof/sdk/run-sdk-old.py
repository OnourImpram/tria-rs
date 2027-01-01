#!/usr/bin/env python3
"""R106 SDK OLD shared Web runner: use only the already-installed canonical package and pinned compiler."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tarfile

sys.dont_write_bytecode=True
BASE="827fcf19ead697b1dbd6f53f69fdf1b98658bb22"
BASE_TREE="63e7d0e4fb8154e955d89b589541c2beff28cde1"
CANONICAL="e9ab6f03fe168792dc5e54fdf36f4f33563b66bafb939d9768eaf3e2967ddfb0"
BINDING="e5c25c0f4e6fca6e36dd0406217caf9cd82d86d303902bab4f49bbf637ed9b75"
STAMP="5569f889ad9c31a2c646751a7f7b559d4d67621c0dd29c53e5fd547f1f39bbf4"
INPUT="1895efda67149e1c4b8ebf82725a4c3df89677c737971a05fb51e203c1731820"
EMITS="d1656d04e4494653ae435814e407df5c167c6d28fb2bf10e7deec049155e66cb"
LOCK="c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037"
COMPILER="adf50afe53b315792fe4b0527b0d0f5e4568b523c32f18a4cb64457b6db18d88"
OLD_MARKER="1840c1ae860ff6c234f0af667c4ee6ff91dd017695c60a270314823f0046f088"
PIN={
    "packages/tria-web/test/r106-transform-batch.test.mjs":"85ce18f92db1d5656f35f4cf6cfc6319f3b14aea40492d430694fe13be5a8777",
    "packages/tria-web/test/r106-transform-batch.types.ts":"e39b5e3b8037703ddb4a1e7869361276a705ab889c5a90e5d6d4a0758b3ec48d",
    "scripts/verify-r106-transform-batch.py":"5970a7da8db1af18ed022aeb0348bc82978de6f029c19f1b58b5ca9031d2dbcd",
    "packages/tria-web/test/r106-tga-rgb555.test.mjs":"884226ae5ebd304325e5ceabdf8b18daefa2facb06da7de90fde672f0f3c267d",
    "crates/tria/tests/r106-tga-rgb555.tsv":"53abe913bb805cc28ff319dd20e0218b3844055135781846baca2c831d18c037",
    "scripts/verify-r106-tga-rgb555.py":"32399dea835f48e6d91091a4006798e1682b6073e5e576ad0432912a440fbc54",
}
OPTIONAL={
    "crates/tria-wasm/tests/r106_transform_batch_legacy.rs",
    "crates/tria/tests/r106_tga_rgb555.rs",
    "scripts/r106-tga-rgb555-reference.mjs",
}

def sha(b): return hashlib.sha256(b).hexdigest()
def compact(v): return json.dumps(v,sort_keys=True,separators=(",",":")).encode()
def dump(path,v): path.write_bytes((json.dumps(v,indent=2,sort_keys=True)+"\n").encode())
def read(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
    return p.read_bytes()
def git(lane,*args):
    return subprocess.check_output(["git","-C",str(lane),*args],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"})
def git_text(lane,*args): return git(lane,*args).decode().strip()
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
    r=subprocess.run(command,cwd=cwd,check=False,capture_output=True,
                     env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"})
    (out/(label+".stdout")).write_bytes(r.stdout)
    (out/(label+".stderr")).write_bytes(r.stderr)
    (out/(label+".exit")).write_text(str(r.returncode)+"\n")
    return r

def origin(lane,tree):
    assert re.fullmatch("[a-f0-9]{40}",tree),tree
    assert git_text(lane,"rev-parse","HEAD^{tree}")==tree
    assert [l[7:] for l in git_text(lane,"cat-file","-p","HEAD").splitlines() if l.startswith("parent ")]==[BASE]
    assert git_text(lane,"rev-parse","HEAD^^{tree}")==BASE_TREE
    assert git_text(lane,"status","--porcelain")==""
    diff=git_text(lane,"diff","--name-status",BASE,"HEAD").splitlines()
    assert all(x.startswith("A\t") and x.count("\t")==1 for x in diff),diff
    paths={x.split("\t",1)[1] for x in diff}
    assert len(paths)==len(diff) and set(PIN)<=paths<=set(PIN)|OPTIONAL,paths
    for n in paths:
        actual=read(lane/n)
        assert actual==git(lane,"show","HEAD:"+n),n
        if n in PIN: assert sha(actual)==PIN[n],n
    return {"head":git_text(lane,"rev-parse","HEAD"),"tree":tree,"parent":BASE,
            "parentTree":BASE_TREE,"diff":diff,"pins":{n:sha(read(lane/n)) for n in sorted(paths)}}

def binding(lane,web):
    import importlib
    sys.path.insert(0,str(lane/"scripts"))
    from package import project
    from web_sources import verify_current
    from artifact_inputs import WEB_REBUILD_FILES
    names={n for n,_ in project(lane)}
    b=read(web/"wasm/BUILD_BINDING.json")
    s=read(web/"wasm/SOURCES.sha256")
    assert sha(b)==BINDING and sha(s)==STAMP
    value=json.loads(b)
    assert value==verify_current(lane,names,require_tracked=True)
    assert value["mode"]=="fresh_build" and value["inputs"]["sha256"]==INPUT
    assert len(value["inputs"]["files"])==462 and len(value["outputs"])==11
    assert sha(compact(value["inputs"]["files"]))==INPUT
    all_paths={**value["inputs"]["files"],**value["outputs"]}
    assert len(all_paths)==473
    assert {n:h for h,n in (line.split("  ",1) for line in s.decode().splitlines())}==all_paths
    assert len(s.decode().splitlines())==473
    for n,h in all_paths.items():
        assert sha(read(lane/n))==h==sha(git(lane,"show","HEAD:"+n)),n
    assert len(WEB_REBUILD_FILES)==13 and set(value["outputs"])<=WEB_REBUILD_FILES
    assert all(read(lane/n)==git(lane,"show","HEAD:"+n) for n in WEB_REBUILD_FILES)
    return {"inputs":value["inputs"],"outputs":value["outputs"],"inputCount":462,
            "outputCount":11,"stampRows":473,"generatedCount":13,
            "bindingSha256":BINDING,"stampSha256":STAMP}

def verify_consumer(lane,web,consumer,canonical):
    assert consumer.is_dir() and json.loads(read(consumer/"package.json"))["type"]=="module"
    data=read(canonical)
    assert len(data)==3475164 and sha(data)==CANONICAL
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:gz") as tar:
        members=tar.getmembers()
        assert len(members)==len({m.name for m in members})==70
        assert all(m.isfile() and m.name.startswith("package/") and ".." not in Path(m.name).parts for m in members)
        files={m.name.removeprefix("package/"):tar.extractfile(m).read() for m in members}
    pkg=consumer/"node_modules/@tria-rs/web"
    hashes={n:sha(v) for n,v in files.items()}
    assert inventory(pkg)==hashes
    assert all(read(pkg/n)==v for n,v in files.items())
    for n,v in files.items():
        if not n.startswith("dist/"):
            assert read(web/n)==v==git(lane,"show","HEAD:packages/tria-web/"+n),n
    emits={n:h for n,h in hashes.items() if n.startswith("dist/")}
    assert len(emits)==30 and len(hashes)-len(emits)==40 and sha(compact(emits))==EMITS
    return {"archiveSha256":CANONICAL,"archiveBytes":len(data),"members":hashes,
            "memberCount":70,"nonemitCount":40,"emittedCount":30,"emittedSha256":EMITS}

def manifest(out):
    paths=sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    (out/"SHA256SUMS").write_text("".join(f"{sha(read(out/n))}  {n}\n" for n in paths))
    return len(paths)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("lane","consumer","compiler","out","canonical"):
        p.add_argument("--"+n,required=True,type=Path)
    p.add_argument("--tree",required=True)
    x=p.parse_args()
    lane,consumer,compiler,out,canonical=(v.resolve() for v in (x.lane,x.consumer,x.compiler,x.out,x.canonical))
    assert not out.exists() and out!=lane and lane not in out.parents
    assert consumer!=lane and lane not in consumer.parents
    out.mkdir(parents=True)
    web=lane/"packages/tria-web"
    o=origin(lane,x.tree)
    b=binding(lane,web)
    pkg=verify_consumer(lane,web,consumer,canonical)
    lock=read(web/"package-lock.json")
    assert sha(lock)==LOCK and json.loads(lock)["packages"]["node_modules/typescript"]["version"]=="6.0.2"
    assert compiler.name=="tsc" and compiler.parent.name=="bin" and compiler.parent.parent.name=="typescript"
    assert json.loads(read(compiler.parent.parent/"package.json"))["version"]=="6.0.2"
    compiler_inventory=inventory(compiler.parent.parent)
    assert len(compiler_inventory)==140
    dump(out/"compiler-file-inventory.json",compiler_inventory)
    assert sha(read(out/"compiler-file-inventory.json"))==COMPILER
    dump(out/"origin.json",o)
    dump(out/"binding-verified.json",b)
    dump(out/"canonical-verified.json",pkg)
    (out/"accepted-BUILD_BINDING.json").write_bytes(read(web/"wasm/BUILD_BINDING.json"))
    (out/"accepted-SOURCES.sha256").write_bytes(read(web/"wasm/SOURCES.sha256"))
    node=capture(out,"node-version",["node","--version"],consumer)
    assert node.returncode==0 and node.stdout==b"v24.24.0\n" and not node.stderr
    tsv=capture(out,"typescript-version",["node",compiler,"--version"],consumer)
    assert tsv.returncode==0 and tsv.stdout==b"Version 6.0.2\n" and not tsv.stderr
    guard=runpy.run_path(str(lane/"scripts/verify-r106-transform-batch.py"),run_name="r106_sdk_old_guard")
    source=web/"test/r106-transform-batch.test.mjs";types=web/"test/r106-transform-batch.types.ts"
    installed=consumer/source.name;itypes=consumer/types.name
    assert not installed.exists() and not itypes.exists()
    installed.write_bytes(guard["installed"](read(source)))
    itypes.write_bytes(guard["installed"](read(types),True))
    for label,path in (("source-fixture.mjs",source),("installed-fixture.mjs",installed),
                       ("source-types.ts",types),("installed-types.ts",itypes)):
        (out/label).write_bytes(read(path))
    # Capture both actual runtimes and all four strict compilers, then judge.
    runtime={
        "sdk-source":capture(out,"sdk-source",["node","--test","--test-reporter=tap",source],web),
        "sdk-installed":capture(out,"sdk-installed",["node","--test","--test-reporter=tap",installed],consumer),
    }
    strict={}
    for where,path in (("source",types),("installed",itypes)):
        for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            label=f"types-{where}-{resolution}"
            config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                    "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                    "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(path)]}
            conf=out/(label+".json");dump(conf,config)
            strict[label]=capture(out,label,["node",compiler,"--project",conf,"--pretty","false"],consumer)
    actual={};type_receipts={}
    for label,r in runtime.items():
        q=guard["validate"](r.stdout.decode(),r.stderr.decode(),r.returncode,"old")
        assert q["tests"]==10 and q["passed"]==4 and q["requiredRed"]==6 and q["markerSha256"]==OLD_MARKER
        dump(out/(label+".receipt.json"),q);actual[label]=q
    assert actual["sdk-source"]==actual["sdk-installed"]
    for label,r in strict.items():
        assert r.returncode==2
        q=guard["validate_types"](r.stdout.decode(),r.stderr.decode(),r.returncode,"old")
        assert q["phase"]=="old" and len(q["diagnostics"])==4
        dump(out/(label+".receipt.json"),q);type_receipts[label]=q
    assert origin(lane,x.tree)==o and binding(lane,web)==b
    assert verify_consumer(lane,web,consumer,canonical)==pkg
    assert inventory(compiler.parent.parent)==compiler_inventory
    assert sha(read(installed))==guard["INSTALLED_SHA"] and sha(read(itypes))==guard["INSTALLED_TYPE_SHA"]
    joined={"schema":"tria-r106-sdk-old-shared-web-v1","origin":o,"canonical":pkg,"binding":b,
            "compilerFileCount":140,"compilerInventorySha256":COMPILER,"compilerLockSha256":LOCK,
            "actualRuntime":actual,"actualStrict":type_receipts,"sameLiteralRuntimeRows":True,
            "oldRuntimeMarkersSha256":OLD_MARKER,"runtimeInvocations":2,"strictInvocations":4,
            "buildInvocations":0,"packagePackInvocations":0,"compilerInstallInvocations":0,
            "consumerInstallInvocations":0,"noProductEdits":True}
    dump(out/"joined.json",joined)
    count=manifest(out)
    print(json.dumps({"schema":joined["schema"],"status":"PASS","head":o["head"],"tree":x.tree,
        "runtimeEach":{"tests":10,"passed":4,"requiredRed":6},"markerSha256":OLD_MARKER,
        "strictModes":list(type_receipts),"manifestRows":count,"canonical":CANONICAL,
        "inputCount":462,"outputs":11,"stampRows":473},sort_keys=True,separators=(",",":")))

if __name__=="__main__": main()
