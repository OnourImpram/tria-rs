#!/usr/bin/env python3
"""R107 SDK OLD shared Web runner: use only the already-installed canonical package and pinned compiler."""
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
BASE="0e579d037f6efdcce8376e1d4838f16261943333"
BASE_TREE="10c59554dfed2a94ade304525ba84038a31d1d37"
CANONICAL="a7976ba5e3aecf23c6b56cbc1abd3155e50fc41e995ce061310a95c86b24ce47"
BINDING="5687a21b3cb0db7ed9abfb3b21093452e0d7130cd9df57d7a6f683fdcbbfdaac"
STAMP="38cd28a1a208d945db294dfa992b355b88c9d27d9e4fa3fffb16f076e4f15ada"
INPUT="98f875b5504b27b0eb33446f5888916230919f1456186455cb66922e01d2e918"
EMITS="96b9e188c61ac10601a634d0385ad1d00443da7cd2152c480a080043be914d9e"
LOCK="c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037"
COMPILER="adf50afe53b315792fe4b0527b0d0f5e4568b523c32f18a4cb64457b6db18d88"
OLD_MARKER="e7aa0bb1f167dd9b7c4ad7935427befe99dcce65827552de04f3b8d40ea2e903"
PIN={
    "packages/tria-web/test/r107-batch-transport.test.mjs":"02df87685d31efdc1f6316ecf3b865730fc625cadca9d58c3f53dc846c11cc8c",
    "packages/tria-web/test/r107-batch-transport.types.ts":"e4f84d58909000c67c0ab8fc0e05d8d383afa2758a584e3b43e8ccf299171244",
    "crates/tria-wasm/tests/r107_batch_transport_legacy.rs":"5005ba128d6a8734a1ce1c572d873e2f4a835f951eee2181d49d910efbb15de7",
    "scripts/verify-r107-batch-transport.py":"19a7ca7d08a3b6bbde505494e3e1680d4e2c3df60dca161e5f8c18ce421b4bf1",
}
def test_only_path(n):
    return bool(re.fullmatch(r"crates/[^/]+/(?:tests|fixtures)/[^/].*",n)) or n.startswith("packages/tria-web/test/r107-") or n.startswith("scripts/verify-r107-") or n.startswith("scripts/r107-")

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
    assert len(paths)==len(diff) and set(PIN)<=paths and all(test_only_path(n) for n in paths),paths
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
    assert len(value["inputs"]["files"])==466 and len(value["outputs"])==11
    assert sha(compact(value["inputs"]["files"]))==INPUT
    all_paths={**value["inputs"]["files"],**value["outputs"]}
    assert len(all_paths)==477
    assert {n:h for h,n in (line.split("  ",1) for line in s.decode().splitlines())}==all_paths
    assert len(s.decode().splitlines())==477
    for n,h in all_paths.items():
        assert sha(read(lane/n))==h==sha(git(lane,"show","HEAD:"+n)),n
    assert len(WEB_REBUILD_FILES)==13 and set(value["outputs"])<=WEB_REBUILD_FILES
    assert all(read(lane/n)==git(lane,"show","HEAD:"+n) for n in WEB_REBUILD_FILES)
    return {"inputs":value["inputs"],"outputs":value["outputs"],"inputCount":466,
            "outputCount":11,"stampRows":477,"generatedCount":13,
            "bindingSha256":BINDING,"stampSha256":STAMP}

def verify_consumer(lane,web,consumer,canonical):
    assert consumer.is_dir() and json.loads(read(consumer/"package.json"))["type"]=="module"
    data=read(canonical)
    assert len(data)==3480653 and sha(data)==CANONICAL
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
    guard=runpy.run_path(str(lane/"scripts/verify-r107-batch-transport.py"),run_name="r107_sdk_old_guard")
    source=web/"test/r107-batch-transport.test.mjs";types=web/"test/r107-batch-transport.types.ts"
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
        assert q["tests"]==14 and q["passed"]==6 and q["requiredRed"]==8 and q["markerSha256"]==OLD_MARKER
        dump(out/(label+".receipt.json"),q);actual[label]=q
    assert actual["sdk-source"]==actual["sdk-installed"]
    for label,r in strict.items():
        assert r.returncode==0
        q=guard["validate_types"](r.stdout.decode(),r.stderr.decode(),r.returncode,"old")
        assert q["phase"]=="old" and q["diagnostics"]==[]
        dump(out/(label+".receipt.json"),q);type_receipts[label]=q
    assert origin(lane,x.tree)==o and binding(lane,web)==b
    assert verify_consumer(lane,web,consumer,canonical)==pkg
    assert inventory(compiler.parent.parent)==compiler_inventory
    assert sha(read(installed))==guard["INSTALLED_SHA"] and sha(read(itypes))==guard["INSTALLED_TYPE_SHA"]
    joined={"schema":"tria-r107-sdk-old-shared-web-v1","origin":o,"canonical":pkg,"binding":b,
            "compilerFileCount":140,"compilerInventorySha256":COMPILER,"compilerLockSha256":LOCK,
            "actualRuntime":actual,"actualStrict":type_receipts,"sameLiteralRuntimeRows":True,
            "oldRuntimeMarkersSha256":OLD_MARKER,"runtimeInvocations":2,"strictInvocations":4,
            "buildInvocations":0,"packagePackInvocations":0,"compilerInstallInvocations":0,
            "consumerInstallInvocations":0,"noProductEdits":True}
    dump(out/"joined.json",joined)
    count=manifest(out)
    print(json.dumps({"schema":joined["schema"],"status":"PASS","head":o["head"],"tree":x.tree,
        "runtimeEach":{"tests":14,"passed":6,"requiredRed":8},"markerSha256":OLD_MARKER,
        "strictModes":list(type_receipts),"manifestRows":count,"canonical":CANONICAL,
        "inputCount":466,"outputs":11,"stampRows":477},sort_keys=True,separators=(",",":")))

if __name__=="__main__": main()
