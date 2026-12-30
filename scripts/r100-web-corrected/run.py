#!/usr/bin/env python3
"""One actual fresh Web producer, one pack, focused R100 source/installed tests.

The proof host is a sole child of the exact normalized product. Build only an
independent detached product worktree: control files are not product inputs.
Do not run broad npm_consumer.py here; its ordinary release run stays distinct.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import stat
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
HOST = HERE.parents[1]
PREFIX = "packages/tria-web/"
SDK = "r100-light-binding"
ASSET = "r100-unlit-glb"
LEGACY = "r44-light-inspection"
SDK_GUARD = "scripts/verify-r100-light-binding.py"
ASSET_GUARD = "scripts/r100-unlit-glb/verify-sdk-corrected.py"
ASSET_PINS = "scripts/r100-unlit-glb/corrected-sdk-pins.json"
PINNED = {
    SDK_GUARD: "134bf3f1da5d79a458ae59abce9a23a7fca8739cb10bf3b1f295012f287c79f2",
    ASSET_GUARD: "1fcc5dcde94cb680747efe657f4c8e1248d416657802b8614c3f0b857fb5a9d3",
    ASSET_PINS: "2e2564fd2cd3ce0b137c3d8a8e78ed6837a713635a713f511dd3cd2baf6f6814",
    PREFIX + "test/" + SDK + ".test.mjs": "97705720d99ac0b4bfca9d77f91b9fc4a9f14e268ed670d592270dd7db10bf7f",
    PREFIX + "test/" + SDK + ".types.ts": "9978452022975757880f5cff35f03edbada5e602f117be488dea8fb58a157521",
    PREFIX + "test/" + ASSET + ".test.mjs": "2d4eb5b6dd5c92df3de9f302f2c88f7f5b598d8b915f621595b5056b0ffb75ca",
    PREFIX + "test/" + LEGACY + ".types.ts": "8554b848a1bc63136c1147e94955a855069dc51176e1c57adf5af8c2972dbbd4",
}
INSTALLED = {
    SDK + ".test.mjs": "0c069479d246586283692b8089cd9565b61a916040fe6f2b0dc4add4848ed225",
    SDK + ".types.ts": "336f2a0ebde768ff640a704637aa87b98476d09c13d873f2bd14701db75d4459",
    ASSET + ".test.mjs": "a5c0f9423aa479254f0d371bd6e8164ed2e147d519c7a030298107a358d75915",
}
IMPORTS = (
    (b'"../src/index.ts"', b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
)
URLS = (
    (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)', b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)', b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
)
RAW_IMPORTS = (
    (b'"../wasm/tria_wasm.js"', b'"@tria-rs/web/wasm"'),
    (b'"../wasm/tria_wasm_gpu.js"', b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
)

def need(condition, message):
    if not condition:
        raise ValueError(message)

def sha(data): return hashlib.sha256(data).hexdigest()
def meta(data): return {"bytes": len(data), "sha256": sha(data)}
def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()

def load(data):
    def unique(pairs):
        result={}
        for key,val in pairs:
            need(key not in result,"duplicate JSON key: "+key)
            result[key]=val
        return result
    def invalid(value): raise ValueError("invalid JSON constant "+value)
    return json.loads(data,object_pairs_hook=unique,parse_constant=invalid)

def regular(path):
    need(path.is_file() and not path.is_symlink() and path.resolve()==path.absolute()
         and stat.S_ISREG(path.lstat().st_mode),"not direct regular file: "+str(path))
    return path.read_bytes()

def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f: f.write(data)
    need(regular(path)==data,"failed literal save: "+str(path))

def dump(path,value):
    save(path,(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=True)+"\n").encode())

def git(repo,*argv):
    return subprocess.check_output(["git","-C",str(repo),*argv])

def identify(repo):
    return git(repo,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()

def direct(repo,commit,name):
    return git(repo,"show",commit+":"+name)

def tracked(repo):
    rows=git(repo,"ls-files","--stage","-z").decode().split("\0")
    names=set()
    for row in filter(None,rows):
        mode,blob_stage=row.split(" ",1)
        _,stage_name=blob_stage.split(" ",1)
        stage,name=stage_name.split("\t",1)
        need(mode in ("100644","100755") and stage=="0" and name not in names,
             "unsafe/duplicate index entry: "+name)
        names.add(name)
    return names

def capture(out,name,argv,cwd,*,empty=False):
    cmd=[str(a) for a in argv]
    process=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    row={"argv":cmd,"cwd":str(cwd),"exit":process.returncode,
         "stdout":meta(process.stdout),"stderr":meta(process.stderr)}
    for suffix,data in ((".stdout",process.stdout),(".stderr",process.stderr),(".exit",
                        (str(process.returncode)+"\n").encode())):
        save(out/(name+suffix),data)
    dump(out/(name+".command.json"),row)
    print(name,"exit",process.returncode,"stdout",row["stdout"],"stderr",row["stderr"],flush=True)
    need(process.returncode==0,name+" failed; original streams retained")
    if empty: need(not process.stdout and not process.stderr,name+" diagnostics not empty")
    return process.stdout,process.stderr,row

def reversible(data, pairs):
    translated=data
    for before,after in pairs:
        need(translated.count(before)==1 and translated.count(after)==0,
             "unfrozen literal substitution: "+repr(before))
        translated=translated.replace(before,after,1)
    restored=translated
    for before,after in reversed(pairs):
        need(restored.count(after)==1,"not exactly reversible")
        restored=restored.replace(after,before,1)
    need(restored==data,"inverse literal restoration failed")
    return translated

def tree_files(directory):
    out={}
    for path in sorted(directory.rglob("*")):
        need(not path.is_symlink() and path.resolve()==path.absolute(), "unexpected link: "+str(path))
        if path.is_dir(): continue
        name=path.relative_to(directory).as_posix()
        need(name and not any(c in name for c in "\r\n\\"), "unsafe path: "+name)
        out[name]=meta(regular(path))
    need(len(out)==len({n.casefold() for n in out}),"case-fold path collision")
    return out

def clean(repo,commit,tree,allowed=()):
    need(identify(repo)==[commit,tree],"wrong actual product identity")
    need(not git(repo,"diff","--cached","--name-only","HEAD"),"index modified")
    changed=set(git(repo,"diff","--name-only","HEAD").decode().splitlines())
    need(changed<=set(allowed),"unapproved tracked product changes: "+str(changed-set(allowed)))
    need(not git(repo,"ls-files","--others","--exclude-standard"),"untracked project files")
    return sorted(changed)

def establish(out,work):
    pins=load(regular(HERE/"product.json"))
    need(pins["schema"]=="r100-normalized-web-product-v1","wrong pin schema")
    product,tree=pins["productCommit"],pins["productTree"]
    need(all(re.fullmatch("[a-f0-9]{40}",v) for v in (product,tree)),"unbound product placeholder")
    head,host_tree=identify(HOST)
    need(os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("GITHUB_SHA")==head,
         "actual hosted source SHA required")
    need(git(HOST,"rev-list","--parents","-n","1",head).decode().split()==[head,product],
         "control host must be sole child of normalized product")
    need(git(HOST,"rev-parse",product+"^{tree}").decode().strip()==tree,"wrong normalized product tree")
    base=pins["baseCommit"]
    need(base=="cbb08792f5fd235deb08765d616d39da9b6d7da5" and
         pins["baseTree"]=="17cec5b0d434d328a4d15879d3483603a9ee7715" and
         git(HOST,"rev-parse",base+"^{tree}").decode().strip()==pins["baseTree"],
         "wrong accepted R99 base")
    ancestry=[]
    cursor=product
    while cursor!=base:
        header=git(HOST,"cat-file","commit",cursor).split(b"\n\n",1)[0]
        parents=[line.removeprefix(b"parent ").decode() for line in header.splitlines() if line.startswith(b"parent ")]
        ancestry.append({"commit":cursor,"tree":git(HOST,"rev-parse",cursor+"^{tree}").decode().strip(),
                         "parents":parents})
        need(len(parents)==1 and len(ancestry)<=3,"normalized product is not a bounded sole-parent R99 descendant")
        cursor=parents[0]
    need(ancestry,"normalized product may not equal R99")
    ancestry.append({"commit":base,"tree":pins["baseTree"]})
    need(not clean(HOST,head,host_tree),"control host must start clean")
    changes=git(HOST,"diff","--name-status",product,head).decode().splitlines()
    allowed={"M\t.github/workflows/ci.yml",
             "A\tscripts/r100-web-corrected/product.json","A\tscripts/r100-web-corrected/run.py"}
    need(set(changes)==allowed and len(changes)==len(allowed),"control host changes not exactly the scoped helper")
    origin={"schema":"r100-actual-web-origin-v1","hostCommit":head,"hostTree":host_tree,
            "hostParents":[product],"hostChanges":changes,"productCommit":product,"productTree":tree,
            "baseCommit":pins["baseCommit"],"baseTree":pins["baseTree"],"normalizedAncestry":ancestry,
            "provider":{k:os.environ.get(k) for k in ("GITHUB_REPOSITORY","GITHUB_SHA","GITHUB_RUN_ID",
                          "GITHUB_RUN_ATTEMPT","GITHUB_JOB","GITHUB_REF","GITHUB_WORKFLOW_REF")},
            "controlFiles":{change.split("\t")[1]:meta(regular(HOST/change.split("\t")[1]))
                            for change in changes}}
    dump(out/"source-origin.json",origin)
    repo=work/"product"
    capture(out,"checkout-product",["git","worktree","add","--detach",repo,product],HOST)
    need(not clean(repo,product,tree),"initial detached product not exactly clean")
    need(not (repo/PREFIX/"dist").exists(),"stale emitted package dist")
    need(not (repo/PREFIX/"node_modules").exists(),"stale compiler install")
    for path,digest in PINNED.items():
        data=regular(repo/path)
        need(sha(data)==digest and direct(repo,product,path)==data,"frozen source drift: "+path)
        save(out/"frozen"/path,data)
    return repo,origin

def binding_check(repo,origin,out,inputs_before,generated,stage_name):
    from web_sources import verify_current
    names=tracked(repo)
    binding=verify_current(repo,names,require_tracked=True)
    need(binding["mode"]=="fresh_build" and len(binding["outputs"])==11,
         "fresh build and exact 11 outputs required")
    need(binding["inputs"]==inputs_before,"fresh inputs don't exactly match normalized checkout snapshot")
    need(binding["tools"]["rustc"].startswith("rustc 1.101.0 ") and
         binding["tools"]["cargo"].startswith("cargo 1.101.0 ") and
         binding["tools"]["wasm-bindgen"]=="wasm-bindgen 0.2.105","wrong observed build tools")
    need(set(binding["outputs"])|{PREFIX+"wasm/BUILD_BINDING.json",PREFIX+"wasm/SOURCES.sha256"}==generated,
         "unexpected generated binding inventory")
    need(all(sha(regular(repo/path))==digest for path,digest in binding["inputs"]["files"].items()),
         "binding input hash drift")
    need(all(sha(regular(repo/path))==digest for path,digest in binding["outputs"].items()),
         "binding output hash drift")
    actual_changes=clean(repo,origin["productCommit"],origin["productTree"],generated)
    inventory={path:meta(regular(repo/path)) for path in sorted(generated)}
    dump(out/(stage_name+".json"),{"binding":binding,"inputCount":len(binding["inputs"]["files"]),
         "inputDigest":binding["inputs"]["sha256"],"outputCount":11,"generated":inventory,
         "changedTracked":actual_changes,"exactNormalizedInputSnapshot":True})
    return binding,inventory

def toolchain(repo,out):
    for label,argv,expected,exact in (
        ("rustc",["rustc","-Vv"],b"rustc 1.101.0 ",False),
        ("cargo",["cargo","-V"],b"cargo 1.101.0 ",False),
        ("wasm-bindgen",["wasm-bindgen","--version"],b"wasm-bindgen 0.2.105\n",True),
        ("node",["node","--version"],b"v24.22.3\n",True),
        ("npm",["npm","--version"],b"11.19.1\n",True),
        ("python",["python3","--version"],b"Python 3.12.",False)):
        stdout,stderr,_=capture(out,"tool-"+label,argv,repo)
        need(not stderr and (stdout==expected if exact else stdout.startswith(expected)),
             "tool version mismatch: "+label)
    need(os.environ.get("RUSTUP_TOOLCHAIN")=="1.101.0","Rust toolchain override missing")
    need(not os.environ.get("NODE_OPTIONS") and not os.environ.get("PYTHONOPTIMIZE"),"unexpected test runner override")

def run(repo,origin,out,work):
    sys.path.insert(0,str(repo/"scripts"))
    from artifact_inputs import WEB_REBUILD_FILES, input_snapshot
    from npm_package_inventory import expected_members,verify_tarball
    pkg=repo/PREFIX
    pins=origin["productCommit"]
    names=tracked(repo)
    generated=set(WEB_REBUILD_FILES)
    need(len(generated)==13 and generated<=names,"generated exact tracked 13")
    inputs_before=input_snapshot(repo,names,"web")
    setup_files=tree_files(out/"setup")
    need(set(setup_files)=={f"{name}.{suffix}" for name in ("rust-toolchain","bindgen","npm")
        for suffix in ("command","stdout","stderr","exit")} and
        all(regular(out/"setup"/(name+".exit"))==b"0\n" for name in ("rust-toolchain","bindgen","npm")),
        "actual tool setup receipts incomplete")
    # Independently bind every input to the direct normalized commit, not host.
    need(all(sha(direct(repo,pins,path))==digest for path,digest in inputs_before["files"].items()),
         "pre-build snapshot not literal normalized commit")
    dump(out/"prebuild-inputs.json",inputs_before)
    toolchain(repo,out)
    manifest="crates/tria-wasm/Cargo.toml"
    cargo_lock=regular(repo/"crates/tria-wasm/Cargo.lock")
    need(sha(cargo_lock)==inputs_before["files"]["crates/tria-wasm/Cargo.lock"] and
         re.search(rb'^wasm-bindgen = "=0\.2\.105"$',regular(repo/manifest),re.M),
         "exact bound Rust lock and bindgen version required")
    capture(out,"cargo-fetch",["cargo","fetch","--locked","--manifest-path",manifest],repo)
    tree_command=["cargo","tree","--locked","--offline","--manifest-path",manifest,
                  "--target","wasm32-unknown-unknown","--prefix","none","--edges","normal,no-proc-macro","--format","{p}"]
    trees={}
    for label,features in (("cpu",[]),("gpu-assets",["--features","gpu,assets"])):
        data,_,command=capture(out,"cargo-tree-"+label,tree_command+features,repo)
        need(data.startswith(b"tria-wasm v") and b"wasm-bindgen v0.2.105" in data,
             "actual dependency tree missing expected crate/bindgen "+label)
        trees[label]=command
    dump(out/"resolved-dependencies.json",{"lock":meta(cargo_lock),"trees":trees})
    capture(out,"web-build",["python3","scripts/web_sources.py","--build"],repo)
    capture(out,"web-check",["python3","scripts/web_sources.py"],repo)
    capture(out,"web-notices",["python3","scripts/notices.py","--web","--check"],repo)
    capture(out,"web-binding-check",["node","packages/tria-web/check-wasm-binding.mjs"],repo)
    binding,generated_map=binding_check(repo,origin,out,inputs_before,generated,"binding-after-build")
    for path in sorted(generated): save(out/"generated"/path,regular(repo/path))
    # Actual current Rust notices; the source binding independently records tool version.
    notice=regular(pkg/"THIRD_PARTY.txt")
    need(b"THE RUST STANDARD LIBRARY" in notice and b"From rustc 1.101.0 " in notice,
         "wanted Rust standard library license notices not present")
    for license_file in ("LICENSE-MIT","LICENSE-APACHE"):
        need(regular(pkg/license_file)==regular(repo/license_file),"license drift")
    lock=load(regular(pkg/"package-lock.json"))
    lock_ts=lock["packages"]["node_modules/typescript"]
    need(lock_ts["version"]=="6.0.2" and lock_ts["integrity"]==
         "sha512-bGdAIrZ0wiGDo5l8c++HWtbaNCWTS4UTv7RaTH/ThVIgjkveJt83m74bBHMJkuCbslY8ixgLBVZJIOiQlQTjfQ==",
         "exact compiler lock missing")
    capture(out,"npm-ci",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],pkg)
    compiler=pkg/"node_modules/typescript/bin/tsc"
    cm=load(regular(compiler.parent.parent/"package.json"))
    need(cm["name"]=="typescript" and cm["version"]=="6.0.2","actual compiler metadata")
    version,err,_=capture(out,"tool-tsc",["node",compiler,"--version"],pkg)
    need(version==b"Version 6.0.2\n" and not err,"actual compiler version")
    need(not (pkg/"dist").exists(),"unexpected compiled package before single emit")
    capture(out,"tsc-emit",["node",compiler,"--project",pkg/"tsconfig.json","--pretty","false"],pkg,empty=True)
    # Inventory derived from normalized tracked source and exact package allowlist.
    public_names={n.removeprefix(PREFIX) for n in names if n.startswith(PREFIX)}
    package_json=load(regular(pkg/"package.json"))
    expected=expected_members(public_names, package_json)
    need(len(expected)==70,"unexpected canonical pack inventory")
    emitted=tree_files(pkg/"dist")
    need(len(emitted)==30 and {"dist/"+n for n in emitted}=={n for n in expected if n.startswith("dist/")},
         "exact compiler emission inventory")
    for path in emitted: save(out/"typescript-dist"/path,regular(pkg/"dist"/path))
    dump(out/"typescript-emission.json",{"files":emitted,"actualCompiler":meta(regular(compiler)),
          "compilerPackage":meta(regular(compiler.parent.parent/"package.json")),"version":"6.0.2"})
    # Explicit --ignore-scripts avoids prepack's duplicate tsc; standalone binding
    # check already succeeded. Source, dist and generated bytes rechecked below.
    for name in expected:
        if not name.startswith("dist/") and PREFIX+name not in generated:
            need(regular(pkg/name)==direct(repo,pins,PREFIX+name),"packed authored source drift: "+name)
    stage=work/"pack-stage"
    # Mirror ordinary npm_consumer staging: exact tracked package source plus
    # the one already emitted dist tree, without stale node_modules or second emit.
    for name in sorted(public_names|{"dist/"+name for name in emitted}):
        save(stage/name,regular(pkg/name))
    stage_before=tree_files(stage)
    dump(out/"npm-stage-before.json",stage_before)
    package_out=out/"npm"
    package_out.mkdir()
    packed_out,_,_=capture(out,"npm-pack",["npm","pack","--ignore-scripts","--json",
                                  "--pack-destination",package_out],stage)
    packed=load(packed_out)
    archive=package_out/"tria-rs-web-1.0.0.tgz"
    need(len(packed)==1 and packed[0]["filename"]==archive.name
         and packed[0]["name"]=="@tria-rs/web" and packed[0]["version"]=="1.0.0","wrong actual package receipt")
    need({p.name for p in package_out.iterdir()}=={archive.name},"more than one package")
    package=verify_tarball(archive,stage,expected)
    literal=regular(archive)
    receipt=packed[0]
    need(len(package["files"])==70 and
         all(stage_before[x["path"]]=={k:x[k] for k in ("bytes","sha256")} for x in package["files"]) and
         tree_files(stage)==stage_before,"pack vs staged members mismatch")
    listed=receipt["files"]
    need(receipt["entryCount"]==70 and len(listed)==70 and
         {x["path"]:x["size"] for x in listed}=={x["path"]:x["bytes"] for x in package["files"]} and
         receipt["size"]==len(literal)==package["archiveBytes"] and
         receipt["unpackedSize"]==package["unpackedBytes"] and
         receipt["shasum"]==hashlib.sha1(literal).hexdigest() and
         receipt["integrity"]=="sha512-"+base64.b64encode(hashlib.sha512(literal).digest()).decode(),
         "actual npm pack receipt mismatch")
    package["npmPackReport"]=receipt
    dump(out/"npm-package-inventory.json",package)
    consumer=work/"installed"
    save(consumer/"package.json",b'{"name":"tria-r100-local-consumer","private":true,"type":"module"}\n')
    capture(out,"npm-install",["npm","install","--offline","--ignore-scripts","--no-save","--no-package-lock",
                               "--no-audit","--no-fund",archive],consumer)
    installed=consumer/"node_modules/@tria-rs/web"
    before=tree_files(installed)
    want={x["path"]:{k:x[k] for k in ("bytes","sha256")} for x in package["files"]}
    need(before==want,"actual installed package differs from canonical pack")
    dump(out/"installed-before.json",before)
    capture(out,"installed-binding-check",["node",installed/"check-wasm-binding.mjs"],consumer)
    # Source runtime from detached normalized checkout itself, installed runtime
    # from a separate npm consumer (not extraction, alias or source resolution).
    gates={SDK:runpy.run_path(str(repo/SDK_GUARD)), ASSET:runpy.run_path(str(repo/ASSET_GUARD))}
    runtime={}
    for lane,pairs in ((SDK,IMPORTS+URLS+RAW_IMPORTS),(ASSET,IMPORTS+URLS)):
        filename=lane+".test.mjs"
        original=regular(pkg/"test"/filename)
        converted=reversible(original,pairs)
        need(sha(converted)==INSTALLED[filename],"installed runtime fixture drift")
        save(consumer/filename,converted)
        save(out/"installed-fixtures"/filename,converted)
        observed={};raw={}
        for route,cwd,fixture in (("source",pkg,pkg/"test"/filename),
                                  ("installed",consumer,consumer/filename)):
            tap,stderr,command=capture(out,lane+"-"+route,["node","--test","--test-reporter=tap",fixture],cwd)
            need(not stderr,lane+" "+route+" unexpected stderr")
            marker=("# R100_LIGHT_BINDING " if lane==SDK else "# R100_UNLIT_GLB ")
            raw[route]=[line.removeprefix(marker) for line in tap.decode("utf-8").splitlines() if line.startswith(marker)]
            # No duplicate keys, invalid constants, or nonliteral JSON equivalence.
            strict_rows=[load(v) for v in raw[route]]
            if lane==SDK:
                receipt=gates[lane]["validate"](tap.decode("utf-8"),"green")
                expected_rows=receipt["rows"]
            else:
                receipt=gates[lane]["sdk_observation"](tap.decode("utf-8"))
                expected_rows=load(regular(repo/ASSET_PINS))["rows"]
                need(len(strict_rows)==24,"wrong actual asset marker count")
            need(canonical(strict_rows)==canonical(expected_rows),"nonliteral actual marker rows")
            dump(out/(lane+"-"+route+".verified.json"),receipt)
            observed[route]=receipt
        need(observed["source"]==observed["installed"] and raw["source"]==raw["installed"],
             lane+" different source and installed actual marker bytes")
        runtime[lane]={"receipt":observed["source"],"actualRawMarkerDigest":sha("\n".join(raw["source"]).encode()),
              "literalReplacements":len(pairs),"inverseExact":True,"sourceInstalledExact":True}
    # Four strict positives (both new and original legacy fixture per command).
    # Source type mirror contains literal normalized .ts and freshly generated
    # declarations/WASM; copying only avoids leaving untracked test files in product.
    type_source=work/"source-types"
    source_names=sorted(n for n in public_names if n.startswith(("src/","wasm/")))
    need(len(source_names)==20,"unexpected source type mirror inventory")
    source_map={}
    for name in ["package.json",*source_names]:
        data=regular(pkg/name);save(type_source/name,data);source_map[name]=meta(data)
    source_type=regular(pkg/"test"/(SDK+".types.ts"))
    translated=reversible(source_type,IMPORTS)
    need(sha(translated)==INSTALLED[SDK+".types.ts"],"new type fixture drift")
    legacy_inst=regular(pkg/"test"/(LEGACY+".types.ts"))
    legacy_source=reversible(legacy_inst,tuple((b,a) for a,b in IMPORTS))
    for name,src,inst in ((SDK+".types.ts",source_type,translated),(LEGACY+".types.ts",legacy_source,legacy_inst)):
        save(type_source/"test"/name,src);save(consumer/name,inst)
        save(out/"source-types-fixtures"/name,src);save(out/"installed-fixtures"/name,inst)
    strict_types={}
    for route,root,folder in (("source",type_source,"test/"),("installed",consumer,"")):
        for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            label="type-"+route+"-"+resolution
            cfg={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                  "lib":["ES2022","DOM"],"strict":True,"skipLibCheck":False,"noEmit":True,"types":[],
                  "allowImportingTsExtensions":True,"pretty":False},
                  "files":[folder+SDK+".types.ts",folder+LEGACY+".types.ts"]}
            config=root/(label+".json")
            dump(config,cfg);save(out/(label+".config.json"),regular(config))
            _,_,command=capture(out,label,["node",compiler,"--project",config,"--pretty","false"],root,empty=True)
            strict_types[label]={"route":route,"resolution":resolution,"actual":command,
                "newFixture":meta(regular(root/(folder+SDK+".types.ts"))),
                "legacyFixture":meta(regular(root/(folder+LEGACY+".types.ts")))}
    after=tree_files(installed)
    need(after==before,"installed package mutated during focused proof")
    dump(out/"installed-after.json",after)
    need(tree_files(pkg/"dist")==emitted,"TS emission changed during proof")
    need(tree_files(stage)==stage_before,"canonical pack stage mutated")
    need(meta(regular(archive))=={"bytes":package["archiveBytes"],"sha256":package["archiveSha256"]},
         "canonical tarball changed")
    final_binding,final_generated=binding_check(repo,origin,out,inputs_before,generated,"binding-final")
    need(final_binding==binding and final_generated==generated_map,"generated build bytes changed")
    need(tree_files(out/"generated")==generated_map,"archived generated files differ from final binding")
    need(not clean(HOST,origin["hostCommit"],origin["hostTree"]),"control host changed")
    proof={"schema":"r100-focused-current-web-proof-v1","source":origin,
           "freshWebBuildCount":1,"typescriptEmitCount":1,"canonicalPackCount":1,
           "broadNpmConsumerRuns":0,"sourceRuntimeTests":34,"installedRuntimeTests":34,
           "strictTypePositiveCount":4,"runtime":runtime,"strictTypes":strict_types,
           "literalSourceTypeMirror":source_map,"sourceInputs":{"count":len(inputs_before["files"]),
              "sha256":inputs_before["sha256"]},"generated":generated_map,"package":package,
           "installedBeforeAfterExact":True,"finalProductUnchangedExceptGenerated":True}
    dump(out/"proof.json",proof)
    print("R100_WEB_CORRECTED",sha(regular(out/"proof.json")),"34 source + 34 installed, four strict type positives; fresh Web producer and package",flush=True)

def finalize(out,error):
    result={"schema":"r100-focused-current-web-summary-v1",
            "status":"passed" if error is None else "failed",
            "error":error,"proof":meta(regular(out/"proof.json")) if error is None else None}
    dump(out/"summary.json",result)
    files=tree_files(out)
    dump(out/"manifest.json",{"schema":"r100-web-raw-evidence-v1","files":files})
    complete={**files,"manifest.json":meta(regular(out/"manifest.json"))}
    save(out/"SHA256SUMS","".join(f"{v['sha256']}  {k}\n" for k,v in sorted(complete.items())).encode())

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--work",type=Path,required=True)
    a=ap.parse_args();out=a.out.resolve();work=a.work.resolve()
    need(not out.is_relative_to(HOST) and not work.is_relative_to(HOST)
         and not work.is_relative_to(out) and not out.is_relative_to(work),"isolated external work/evidence required")
    need(not work.exists(),"fresh work directory required")
    # Workflow setup captures are the only allowed prior evidence.
    out.mkdir(parents=True,exist_ok=True)
    need({p.name for p in out.iterdir()}=={"setup"},"fresh output with only setup logs")
    work.mkdir(parents=True)
    error=None
    try:
        repo,origin=establish(out,work)
        run(repo,origin,out,work)
    except Exception as exc:
        error=f"{type(exc).__name__}: {exc}"
        save(out/"failure.txt",traceback.format_exc().encode())
        print(error,file=sys.stderr)
    finally:
        finalize(out,error)
    return 0 if error is None else 1

if __name__=="__main__":
    sys.exit(main())
