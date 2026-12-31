#!/usr/bin/env python3
"""R105 single scoped OLD SDK gate. Shared canonical package/compiler/reference are inputs, not rebuilt."""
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
import tempfile

B="e962137a1b61ae4a4b923966d8e082dcef0f54ac"
B_TREE="5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0"
TAR_BYTES=3470665
TAR_SHA="90dffe2710682bfcf469bd17b9083a566351b15bab89428432ced235b69665c1"
INPUT_SHA="56eeeee41b0ec808f6a4d4be4639c5cddddadde554336bcbf99424c7d6859b06"
EMIT_SHA="87b02a3f17eb06292c8a5e0030ab32595be7227daa20353c881efa412ea3eebe"
OLD_MARKERS="0faa3ad12ec213922e41b848a331041fda2bd79fd5e1ba881da2c8010b2ad765"
THREE_SHA="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
OFFICIAL_LOG="643e157bbd5e8013de556b470c7eb5e30619981bb15e53d9a18b524cc5936756"
FILES={
    "packages/tria-web/test/r105-node-direction.test.mjs":("47dfb914f778ed7999580f95da57f9f1e32e438c","a1970bd6e3fb925af994714ddc0e09f2b663d32482b01218795381b79ea3d1ab"),
    "packages/tria-web/test/r105-node-direction.types.ts":("e7ad05ae38e22dae97ece17b2f9291e20cb2df0a","69cb484ba74bc61c61d83ac6b899edb8f240a9f932076b07a0c50dce543385bf"),
    "scripts/r105-node-direction-reference.mjs":("e59dbedea9eb6aa439e33ab985a28b7d23c4aafc","6443baedb888d447055f106ba2f498dec4173988569aa2fa71bb40676a5c8341"),
    "scripts/verify-r105-node-direction.py":("8332205f5378d1d5251c7923010a955efaf28db4","040696116053ee290afef3c2e325ab1378c38159ccd2938e2a3ed5267beae48e")}
PKG_PINS={"package.json":"ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840",
          "package-lock.json":"c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037",
          "tsconfig.json":"8c556da3e8185816a118a4e1b8f422d85e200f8b0ad8b4cd5c6c22c2ac9a0404",
          "wasm/BUILD_BINDING.json":"0e922dc2a819be904f533f6d5693356d67f5e48df699720513eef82fbd9979f2",
          "wasm/SOURCES.sha256":"616aa76beb846ba69dea131251635fafcac71a6f98e1d889385ce175c4274c2b"}
TSC_INTEGRITY="sha512-bGdAIrZ0wiGDo5l8c++HWtbaNCWTS4UTv7RaTH/ThVIgjkveJt83m74bBHMJkuCbslY8ixgLBVZJIOiQlQTjfQ=="
RUNTIME="r105-node-direction.test.mjs"
TYPES="r105-node-direction.types.ts"

def need(value,message):
    if not value:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def compact(value):
    return json.dumps(value,sort_keys=True,separators=(",",":")).encode()

def json_bytes(value):
    return (json.dumps(value,indent=2,sort_keys=True)+"\n").encode()

def dump(path,value):
    path.write_bytes(json_bytes(value))

def real_file(path):
    need(path.is_file() and not path.is_symlink() and path.resolve()==path,"unsafe file "+str(path))
    return path.read_bytes()

def git_bytes(lane,*args):
    return subprocess.check_output(["git","-C",str(lane),*args])

def git(lane,*args):
    return git_bytes(lane,*args).decode("utf-8").strip()

def inventory(root):
    need(root.is_dir() and root.resolve()==root and not root.is_symlink(),"unsafe inventory root")
    result={}
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink() and path.resolve()==path,"unsafe inventory path "+str(path))
        if path.is_file():
            result[path.relative_to(root).as_posix()]=sha(real_file(path))
        else:
            need(path.is_dir(),"nonregular inventory path "+str(path))
    return result

def capture(out,label,argv,cwd):
    command=[str(x) for x in argv]
    dump(out/(label+".argv.json"),{"argv":command,"cwd":str(cwd)})
    r=subprocess.run(command,cwd=cwd,check=False,capture_output=True,
                     env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"})
    (out/(label+".stdout")).write_bytes(r.stdout)
    (out/(label+".stderr")).write_bytes(r.stderr)
    (out/(label+".exit")).write_text(str(r.returncode)+"\n",encoding="ascii")
    return r

def verify_origin(lane,tree):
    head=git(lane,"rev-parse","HEAD")
    need(git(lane,"rev-parse","HEAD^{tree}")==tree,"exact combined old lane tree")
    need(git(lane,"show","-s","--format=%P",head)==B,"exact single B parent")
    need(git(lane,"rev-parse",B+"^{tree}")==B_TREE,"exact accepted B tree")
    need(not git(lane,"status","--porcelain"),"lane not clean")
    diff=git(lane,"diff","--name-status",B,head).splitlines()
    for path,(blob,want) in FILES.items():
        need(git(lane,"rev-parse",head+":"+path)==blob and sha(real_file(lane/path))==want,"frozen test-only blob "+path)
        need("A\t"+path in diff,"expected additive SDK frozen path "+path)
    return {"head":head,"tree":tree,"base":B,"baseTree":B_TREE,"completeDiff":diff,"frozenFiles":FILES}

def verify_binding(lane):
    sys.path.insert(0,str(lane/"scripts"))
    from artifact_inputs import input_snapshot
    from web_sources import verify_current
    names=git_bytes(lane,"ls-files","-z").decode("utf-8").rstrip("\0").split("\0")
    actual=input_snapshot(lane,names,"web")
    need(len(actual["files"])==458 and actual["sha256"]==INPUT_SHA,"unchanged accepted compiled input closure")
    need(all(sha(git_bytes(lane,"show",B+":"+name))==v for name,v in actual["files"].items()),
         "all compiler input bytes exact B")
    b=verify_current(lane,names,require_tracked=True)
    need(b["mode"]=="fresh_build" and b["inputs"]==actual and len(b["outputs"])==11,"actual old binding reused")
    return b

def verify_package(lane,consumer,tar):
    raw=real_file(tar)
    need(len(raw)==TAR_BYTES and sha(raw)==TAR_SHA,"exact accepted R104 canonical tar")
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as tf:
        rows=tf.getmembers()
        need(len(rows)==70 and len({r.name for r in rows})==70,"literal canonical 70-member inventory")
        need(all(r.isfile() and r.name.startswith("package/") and ".." not in r.name.split("/") for r in rows),
             "unsafe canonical archive member")
        data={r.name.removeprefix("package/"):tf.extractfile(r).read() for r in rows}
    hashes={k:sha(v) for k,v in data.items()}
    emitted={k:v for k,v in hashes.items() if k.startswith("dist/")}
    need(len(emitted)==30 and sha(compact(emitted))==EMIT_SHA,"old actual 30 emitted files")
    for k,v in data.items():
        if not k.startswith("dist/"):
            need(real_file(lane/"packages/tria-web"/k)==v,"packed source/generated literal mismatch "+k)
    pkg=consumer/"node_modules/@tria-rs/web"
    need(inventory(pkg)==hashes,"installed shared exact canonical package")
    need(all(real_file(pkg/k)==v for k,v in data.items()),"installed literal member bytes")
    return {"archiveBytes":len(raw),"archiveSha256":sha(raw),"allMembers":70,
            "memberHashes":hashes,"emittedFiles":30,"emittedDigest":sha(compact(emitted)),
            "archiveOriginArtifact":18360373040,
            "archiveOriginOuterSha256":"429b649350bcb3f90865d3cf4cbe639271ec2a6e10d167e33cc7e7b0326c255c"}

def main(lane,tree,consumer,compiler,out,tar,three):
    need(not out.exists(),"fresh SDK evidence destination required")
    out.mkdir(parents=True)
    origin=verify_origin(lane,tree)
    dump(out/"origin.json",origin)
    web=lane/"packages/tria-web"
    need(consumer.is_dir() and consumer.resolve()==consumer and consumer!=web,"isolated shared consumer")
    need(json.loads(real_file(consumer/"package.json"))["type"]=="module","isolated consumer ESM package.json")
    for k,v in PKG_PINS.items():
        need(sha(real_file(web/k))==v,"exact accepted lock/config/binding "+k)
    lock=json.loads(real_file(web/"package-lock.json"))["packages"]["node_modules/typescript"]
    need(lock["version"]=="6.0.2" and lock["integrity"]==TSC_INTEGRITY,"exact locked compiler")
    dump(out/"compiler-lock.json",{"lock":lock,"pins":PKG_PINS})
    need(compiler==web/"node_modules/typescript/bin/tsc","one exact lane compiler required")
    cr=compiler.parent.parent
    need(json.loads(real_file(cr/"package.json"))["version"]=="6.0.2","actual compiler version")
    cinv=inventory(cr)
    need(len(cinv)==140,"complete actual compiler file inventory")
    dump(out/"compiler-file-inventory.json",cinv)
    binding=verify_binding(lane)
    dump(out/"accepted-binding.json",binding)
    package=verify_package(lane,consumer,tar)
    dump(out/"canonical-package.json",package)
    src=web/"test"/RUNTIME
    typ=web/"test"/TYPES
    sdk=runpy.run_path(str(lane/"scripts/verify-r105-node-direction.py"),run_name="r105_sdk_old_guard")
    inst=consumer/RUNTIME
    insttyp=consumer/TYPES
    need(not inst.exists() and not insttyp.exists(),"SDK installed fixtures must not preexist")
    inst.write_bytes(sdk["installed"](real_file(src)))
    insttyp.write_bytes(sdk["installed"](real_file(typ),True))
    for label,path in (("source-fixture.mjs",src),("installed-fixture.mjs",inst),
                       ("source-types.ts",typ),("installed-types.ts",insttyp)):
        (out/label).write_bytes(real_file(path))

    node=capture(out,"node-version",["node","--version"],web)
    compiler_version=capture(out,"typescript-version",["node",compiler,"--version"],web)
    # Capture both OLD runtimes and all four actual strict compiler invocations
    # before interpreting reds; a failed fixture never triggers a retry.
    runs={
        "sdk-source":capture(out,"sdk-source",["node","--test","--test-reporter=tap",src],web),
        "sdk-installed":capture(out,"sdk-installed",["node","--test","--test-reporter=tap",inst],consumer)}
    types={}
    for where,path in (("source",typ),("installed",insttyp)):
        for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            label=f"types-{where}-{resolution}"
            config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                   "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                   "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(path)]}
            config_file=out/(label+".json")
            dump(config_file,config)
            types[label]=capture(out,label,["node",compiler,"--project",config_file,"--pretty","false"],consumer)
    # Official comparison uses the same already available exact r188 tar,
    # extracting only the necessary reference files, with no package install.
    raw_three=real_file(three)
    need(sha(raw_three)==THREE_SHA,"exact official Three.js r188 tar")
    with tempfile.TemporaryDirectory(prefix="r105-direction-official-") as temp:
        tr=Path(temp).resolve()
        official_files={}
        with tarfile.open(fileobj=io.BytesIO(raw_three),mode="r:gz") as tf:
            for n in ("package/build/three.core.js","package/package.json"):
                m=tf.getmember(n);need(m.isfile(),"nonregular official reference member")
                data=tf.extractfile(m).read()
                dest=tr/n.removeprefix("package/");dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
                official_files[n]={"bytes":len(data),"sha256":sha(data)}
        dump(out/"official-reference-files.json",{"archiveBytes":len(raw_three),"archiveSha256":sha(raw_three),"files":official_files})
        official=capture(out,"official",["node",lane/"scripts/r105-node-direction-reference.mjs",tr],consumer)
    # All actual bodies now retained. Interpret only the precise frozen outcome.
    need(node.returncode==0 and node.stdout==b"v24.24.0\n" and not node.stderr,"exact Node24.24.0")
    need(compiler_version.returncode==0 and compiler_version.stdout==b"Version 6.0.2\n" and not compiler_version.stderr,"exact TSC6.0.2")
    receipts={}
    for label,result in runs.items():
        q=sdk["validate"](result.stdout.decode("utf-8"),result.stderr.decode("utf-8"),result.returncode,"old")
        need(q["passed"]==2 and q["requiredRed"]==6 and q["markerSha256"]==OLD_MARKERS,"exact intended old runtime")
        dump(out/(label+".receipt.json"),q);receipts[label]=q
    need(receipts["sdk-source"]==receipts["sdk-installed"],"literal source/installed old marker evidence")
    type_receipts={}
    for label,result in types.items():
        q=sdk["validate_types"](result.stdout.decode("utf-8"),result.stderr.decode("utf-8"),result.returncode,"old")
        need(len(q["diagnostics"])==4,"exact four missing direction properties, no unrelated diagnostic")
        dump(out/(label+".receipt.json"),q);type_receipts[label]=q
    for resolution in ("Bundler","NodeNext"):
        need(type_receipts["types-source-"+resolution]==type_receipts["types-installed-"+resolution],
             "source and installed missing-method diagnostics exactly equal "+resolution)
    need(official.returncode==0 and not official.stderr and len(official.stdout)==559 and sha(official.stdout)==OFFICIAL_LOG,"exact five official healthy reference rows")
    need(verify_origin(lane,tree)==origin and verify_binding(lane)==binding,"source and original binding unchanged")
    need(verify_package(lane,consumer,tar)==package,"original installed package unchanged")
    need(inventory(cr)==cinv,"compiler bytes unchanged")
    receipt={"schema":"tria-r105-old-direction-shared-web-v1","origin":origin,"canonical":package,
             "bindingInputCount":458,"bindingInputDigest":INPUT_SHA,"boundOutputs":11,
             "runtime":receipts,"strictTypes":type_receipts,"compilerFiles":len(cinv),
             "compilerInventoryCompactSha":sha(compact(cinv)),"compilerInventoryFileSha":sha(real_file(out/"compiler-file-inventory.json")),
             "officialRows":5,"officialStdoutSha":sha(official.stdout),
             "runtimeInvocations":2,"strictTypeInvocations":4,"officialInvocations":1,
             "packageBuildInvocations":0,"packageInstallInvocations":0,"compilerInstallInvocations":0,
             "noExistingSuiteReplay":True,"sourceAndInstalledLiteralExact":True}
    dump(out/"sdk-receipt.json",receipt)
    # All evidence files newly created by this runner, except this manifest.
    physical=inventory(out)
    (out/"SDK-SHA256SUMS").write_text("".join(f"{v}  {k}\n" for k,v in physical.items()),encoding="utf-8")
    print("R105_SDK_OLD exact two source/installed controls, six intended reds each, four strict compiler gates and five official controls",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("lane","consumer","compiler","out","canonical","three-archive"):
        p.add_argument("--"+arg,type=Path,required=True)
    p.add_argument("--tree",required=True)
    a=p.parse_args();need(re.fullmatch(r"[0-9a-f]{40}",a.tree),"exact full combined tree pin")
    main(a.lane.resolve(),a.tree,a.consumer.resolve(),a.compiler.resolve(),a.out.resolve(),
         a.canonical.resolve(),a.three_archive.resolve())
