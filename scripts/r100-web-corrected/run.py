#!/usr/bin/env python3
"""R100 V3 targeted recovery: adopt exact V2 producer, run only missing asset and strict types.
The control host is a sole child of the immutable test-only plus frozen-generated
normalized product. Original V2 artifact remains failed, all raw data preserved.
No cargo/Web build, TypeScript emit, npm pack, or SDK runtime is repeated.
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
import io
import tarfile
import zipfile
from pathlib import PurePosixPath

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
    ASSET_GUARD: "0935d057b7c9bbe519d5a739639ee3e38c97c56b1d029f2d8b2736a1666cb937",
    ASSET_PINS: "82014ee436e437526edba27c7813fdea4e6153e9cce6f4e8def4b23942f42810",
    PREFIX + "test/" + SDK + ".test.mjs": "97705720d99ac0b4bfca9d77f91b9fc4a9f14e268ed670d592270dd7db10bf7f",
    PREFIX + "test/" + SDK + ".types.ts": "9978452022975757880f5cff35f03edbada5e602f117be488dea8fb58a157521",
    PREFIX + "test/" + ASSET + ".test.mjs": "fbde8f3c473519679a3f71d0f84876493478863642351bc8a742263a2af7d195",
    PREFIX + "test/" + LEGACY + ".types.ts": "8554b848a1bc63136c1147e94955a855069dc51176e1c57adf5af8c2972dbbd4",
}
INSTALLED = {
    SDK + ".test.mjs": "0c069479d246586283692b8089cd9565b61a916040fe6f2b0dc4add4848ed225",
    SDK + ".types.ts": "336f2a0ebde768ff640a704637aa87b98476d09c13d873f2bd14701db75d4459",
    ASSET + ".test.mjs": "7afe8f803a50599e8d2aefdfd7a03c3967d56941be88df39666ca74ace67ee81",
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

PRIOR_HOST="817c045830ca38ca5159dadafbae1b665b1feb37"
PRIOR_HOST_TREE="5276859af4a87c4d69c55f9db0d7cfe49036648e"
PRIOR_PRODUCT="9e9c721f3276a5fe5af81c36a7e453947ef6ab42"
PRIOR_PRODUCT_TREE="9039cc3930535102347a2a80e5af8b4b115be568"
BASE="cbb08792f5fd235deb08765d616d39da9b6d7da5"
BASE_TREE="17cec5b0d434d328a4d15879d3483603a9ee7715"
PRIOR_ARTIFACT={"id":18277586005,"bytes":6899641,"sha256":"27722440ce62e6fe664262f526822fed0ed0435688baee3e38464de08fe8ec01"}
PRIOR_INPUT="94c8ba7a3cef474ea67de74af73833dfa346356fef515fd99a3b9e2cac13c348"
PRIOR_PACKAGE={"bytes":3438037,"sha256":"97c71000bbc4d74ae697308c592017d468bf8e17c63b41a892f0d6ecf6207086"}
PRIOR_ASSET_TAP="a1465ae7849518ca844b9e148957e649a6be96dff2800b473541359e1e8b9341"
PRIOR_ASSET_RAW_MARKER_SHA="da7a609a63a0c70dc5d55fe1de7597a200e5006c1001d8866a3024f4525fcea1"
PRIOR_SDK_MARKER="b4f7b196d687111f9fb0ee8f7be399a61e58ae233dc253e962adaaa774c74ed8"
PRIOR_FROZEN={**PINNED,
 ASSET_GUARD:"1fcc5dcde94cb680747efe657f4c8e1248d416657802b8614c3f0b857fb5a9d3",
 ASSET_PINS:"2e2564fd2cd3ce0b137c3d8a8e78ed6837a713635a713f511dd3cd2baf6f6814",
 PREFIX+"test/"+ASSET+".test.mjs":"2d4eb5b6dd5c92df3de9f302f2c88f7f5b598d8b915f621595b5056b0ffb75ca"}
REQUIRED_PRODUCT_CHANGES={ASSET_GUARD,ASSET_PINS,PREFIX+"test/"+ASSET+".test.mjs","BUNDLE.json","SHA256SUMS"}|{
 PREFIX+"wasm/"+n for n in ("BUILD_BINDING.json","SOURCES.sha256","tria_wasm.d.ts","tria_wasm.js","tria_wasm_bg.wasm",
 "tria_wasm_bg.wasm.d.ts","tria_wasm_gpu.d.ts","tria_wasm_gpu.js","tria_wasm_gpu_bg.wasm","tria_wasm_gpu_bg.wasm.d.ts")}

def safe_name(n):
    p=PurePosixPath(n)
    return bool(n not in ("",".") and not p.is_absolute() and p.as_posix()==n and
              not any(c in n for c in "\\\r\n") and all(x not in (".","..") for x in p.parts))

def establish(out,work):
    pins=load(regular(HERE/"product.json"))
    need(pins["schema"]=="r100-web-recovery-product-v3" and pins["priorProduct"]==PRIOR_PRODUCT and
         pins["priorProductTree"]==PRIOR_PRODUCT_TREE,"wrong recovery pin schema")
    product,tree=pins["productCommit"],pins["productTree"]
    need(all(re.fullmatch("[a-f0-9]{40}",v) for v in (product,tree)),"unbound product placeholder")
    head,host_tree=identify(HOST)
    need(os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("GITHUB_SHA")==head,"actual hosted source required")
    need(git(HOST,"rev-list","--parents","-n","1",head).decode().split()==[head,product] and
         git(HOST,"rev-parse",product+"^{tree}").decode().strip()==tree,"wrong exact recovery parent")
    need(git(HOST,"rev-list","--parents","-n","1",product).decode().split()==[product,PRIOR_PRODUCT] and
         git(HOST,"rev-parse",PRIOR_PRODUCT+"^{tree}").decode().strip()==PRIOR_PRODUCT_TREE and
         git(HOST,"rev-list","--parents","-n","1",PRIOR_PRODUCT).decode().split()==[PRIOR_PRODUCT,BASE] and
         git(HOST,"rev-parse",BASE+"^{tree}").decode().strip()==BASE_TREE,"wrong original product ancestry")
    host_changes=git(HOST,"diff","--name-status",product,head).decode().splitlines()
    need(set(host_changes)=={"M\t.github/workflows/ci.yml","A\tscripts/r100-web-corrected/product.json",
         "A\tscripts/r100-web-corrected/run.py"} and len(host_changes)==3,"not exact control-only host")
    changes=git(HOST,"diff","--name-only",PRIOR_PRODUCT,product).decode().splitlines()
    need(set(changes)==REQUIRED_PRODUCT_CHANGES and len(changes)==15,"wrong recovery product paths")
    need(not clean(HOST,head,host_tree),"control host not clean")
    origin={"schema":"r100-web-recovery-v3-source","hostCommit":head,"hostTree":host_tree,"hostParents":[product],
        "productCommit":product,"productTree":tree,"productParents":[PRIOR_PRODUCT],
        "priorProduct":PRIOR_PRODUCT,"priorProductTree":PRIOR_PRODUCT_TREE,"base":BASE,"baseTree":BASE_TREE,
        "hostChanges":host_changes,"productChanges":changes,"provider":{k:os.environ.get(k) for k in (
        "GITHUB_REPOSITORY","GITHUB_SHA","GITHUB_RUN_ID","GITHUB_RUN_ATTEMPT","GITHUB_JOB","GITHUB_REF","GITHUB_WORKFLOW_REF")},
        "controlFiles":{x.split("\t")[1]:meta(regular(HOST/x.split("\t")[1])) for x in host_changes}}
    dump(out/"source-origin.json",origin)
    repo=work/"product"
    capture(out,"checkout-product",["git","worktree","add","--detach",repo,product],HOST)
    need(not clean(repo,product,tree),"recovery product not clean")
    need(not (repo/PREFIX/"dist").exists() and not (repo/PREFIX/"node_modules").exists(),"stale dist/compiler")
    for path,digest in PINNED.items():
        b=regular(repo/path)
        need(sha(b)==digest and b==direct(repo,product,path),"exact recovery frozen file mismatch")
        save(out/"frozen"/path,b)
    return repo,origin

def original(out,archive,repo):
    setup=tree_files(out/"setup")
    need(set(setup)=={"prior-artifact.json","metadata.stderr","metadata.exit","download.stderr",
         "download.exit","download.sha256","npm.stdout","npm.stderr","npm.exit"} and
         all(regular(out/"setup"/(n+".exit"))==b"0\n" for n in ("metadata","download","npm")) and
         regular(out/"setup/download.sha256").decode().split()==[PRIOR_ARTIFACT["sha256"],str(archive)],
         "actual V3 original acquisition and tool setup receipts incomplete")
    data=regular(archive)
    need(meta(data)=={k:v for k,v in PRIOR_ARTIFACT.items() if k!="id"},"original V2 archive digest/size mismatch")
    external=load(regular(out/"setup/prior-artifact.json"))
    need(external["id"]==PRIOR_ARTIFACT["id"] and external["size_in_bytes"]==len(data) and
         external["digest"]=="sha256:"+PRIOR_ARTIFACT["sha256"] and external["workflow_run"]["id"]==52837884322 and
         external["workflow_run"]["head_sha"]==PRIOR_HOST and not external["expired"],"original V2 provider metadata mismatch")
    files={}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for x in z.infolist():
            n=x.filename
            need(safe_name(n) and n not in files and not x.is_dir() and
                 stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFREG),"unsafe original member")
            files[n]=z.read(x)
            need(len(files[n])==x.file_size,"original ZIP size")
    need(len(files)==171 and len({n.casefold() for n in files})==171,"actual V2 original member count")
    sums={}
    for line in files["SHA256SUMS"].decode().splitlines():
        m=re.fullmatch(r"([a-f0-9]{64})  (.+)",line)
        need(m is not None and m[2] not in sums,"actual original checksum row")
        sums[m[2]]=m[1]
    need(sums=={n:sha(b) for n,b in files.items() if n!="SHA256SUMS"},"all original 170 checksums")
    manifest=load(files["manifest.json"])
    need(manifest["schema"]=="r100-web-raw-evidence-v1" and
         manifest["files"]=={n:meta(b) for n,b in files.items() if n not in ("manifest.json","SHA256SUMS")},"exact V2 manifest")
    need(load(files["summary.json"])=={"schema":"r100-focused-current-web-summary-v1","status":"failed",
        "error":"ValueError: r100-unlit-glb-source failed; original streams retained","proof":None},
        "original V2 failure must remain recorded")
    source=load(files["source-origin.json"])
    need(source["hostCommit"]==PRIOR_HOST and source["hostTree"]==PRIOR_HOST_TREE and
         source["hostParents"]==[PRIOR_PRODUCT] and source["productCommit"]==PRIOR_PRODUCT and
         source["productTree"]==PRIOR_PRODUCT_TREE and source["provider"]["GITHUB_RUN_ID"]=="52837884322",
         "actual V2 producer identity")
    for path,digest in PRIOR_FROZEN.items():
        b=files["frozen/"+path]
        need(sha(b)==digest and b==direct(repo,PRIOR_PRODUCT,path),"old frozen original blob mismatch: "+path)
    original_commands={}
    for name in sorted(n.removesuffix(".command.json") for n in files if n.endswith(".command.json")):
        row=load(files[name+".command.json"])
        code=1 if name==ASSET+"-source" else 0
        need(row["exit"]==code and files[name+".exit"]==(str(code)+"\n").encode()
             and row["stdout"]==meta(files[name+".stdout"]) and row["stderr"]==meta(files[name+".stderr"]),
             "incorrect original command receipt "+name)
        original_commands[name]=row
    need(set(original_commands)=={"checkout-product","tool-rustc","tool-cargo","tool-wasm-bindgen","tool-node","tool-npm",
        "tool-python","cargo-fetch","cargo-tree-cpu","cargo-tree-gpu-assets","web-build","web-check","web-notices",
        "web-binding-check","npm-ci","tool-tsc","tsc-emit","npm-pack","npm-install","installed-binding-check",
        SDK+"-source",SDK+"-installed",ASSET+"-source"},"exact old completed stage inventory")
    need(original_commands["web-build"]["argv"]==["python3","scripts/web_sources.py","--build"] and
         original_commands["npm-pack"]["argv"][:3]==["npm","pack","--ignore-scripts"] and
         not files["tsc-emit.stdout"] and not files["tsc-emit.stderr"] and
         files["tool-node.stdout"]==b"v24.22.3\n" and files["tool-npm.stdout"]==b"11.19.1\n" and
         files["tool-tsc.stdout"]==b"Version 6.0.2\n","actual old build/emit/pack and pinned tools")
    save(out/"prior-v2-summary.json",files["summary.json"])
    save(out/"prior-v2-source-origin.json",files["source-origin.json"])
    dump(out/"prior-v2-readback.json",{"artifact":PRIOR_ARTIFACT,"members":171,"hashRows":170,
        "manifest":meta(files["manifest.json"]),"summary":meta(files["summary.json"]),
        "source":source,"completedCommandReceipts":original_commands,
        "allOldFrozenSourceExact":True,"verifiedOriginalZipNotReassembled":True})
    return files

def reuse(repo,origin,out,work,files):
    sys.path.insert(0,str(repo/"scripts"))
    from artifact_inputs import WEB_REBUILD_FILES,input_snapshot
    from web_sources import verify_current
    from npm_package_inventory import expected_members,verify_tarball
    pkg=repo/PREFIX;product=origin["productCommit"]
    names=tracked(repo)
    old_input=load(files["prebuild-inputs.json"])
    current_input=input_snapshot(repo,names,"web")
    need(current_input==old_input and len(current_input["files"])==440 and
         current_input["sha256"]==PRIOR_INPUT and not (REQUIRED_PRODUCT_CHANGES & set(current_input["files"])),"actual unchanged compiler closure")
    need(all(sha(direct(repo,product,n))==sha(direct(repo,PRIOR_PRODUCT,n))==v
             for n,v in current_input["files"].items()),"literal old/new product inputs differ")
    binding=verify_current(repo,names,require_tracked=True)
    prior_binding=load(files["binding-after-build.json"])
    need(binding==prior_binding["binding"] and binding["mode"]=="fresh_build" and
         binding["inputs"]==current_input and len(binding["outputs"])==11,"exact current original fresh binding")
    generated={n.removeprefix("generated/"):meta(b)for n,b in files.items()if n.startswith("generated/")}
    need(set(generated)==set(WEB_REBUILD_FILES) and len(generated)==13 and
         generated==prior_binding["generated"] and
         all(regular(repo/n)==files["generated/"+n]==direct(repo,product,n)for n in generated),
         "existing committed generated files not exact original (no rewrite)")
    need(all(generated[n]["sha256"]==v for n,v in binding["outputs"].items()),"original output digest mismatch")
    capture(out,"web-check-reused",["python3","scripts/web_sources.py"],repo)
    capture(out,"web-binding-check-reused",["node","packages/tria-web/check-wasm-binding.mjs"],repo)
    dump(out/"current-reused-binding.json",{"actualProduct":origin["productCommit"],"inputCount":440,
        "inputDigest":PRIOR_INPUT,"outputCount":11,"generated":generated,"binding":binding,
        "sameOriginalV2CompilerInputsAndOutputs":True,"committedGeneratedNotRewritten":True})
    # Literal original emitted files are reused, not regenerated by TypeScript.
    emitted={n.removeprefix("typescript-dist/"):meta(b)for n,b in files.items()if n.startswith("typescript-dist/")}
    emission=load(files["typescript-emission.json"])
    need(len(emitted)==30 and emitted==emission["files"] and emission["version"]=="6.0.2","V2 original emitted inventory")
    for name in emitted:save(pkg/"dist"/name,files["typescript-dist/"+name])
    need(tree_files(pkg/"dist")==emitted,"adopted V2 dist bytes")
    tar=files["npm/tria-rs-web-1.0.0.tgz"];need(meta(tar)==PRIOR_PACKAGE,"actual canonical V2 package")
    archive=work/"consumer-input/tria-rs-web-1.0.0.tgz";save(archive,tar)
    public_names={n.removeprefix(PREFIX) for n in names if n.startswith(PREFIX)}
    expected=expected_members(public_names,load(regular(pkg/"package.json")))
    need(len(expected)==70,"new normalized package boundary changed")
    package=verify_tarball(archive,pkg,expected)
    old_package=load(files["npm-package-inventory.json"])
    need(all(package[k]==old_package[k]for k in package) and len(package["files"])==70,"canonical previous pack vs exact current package bytes")
    for n in expected:
        if not n.startswith("dist/") and PREFIX+n not in generated:
            need(regular(pkg/n)==direct(repo,product,PREFIX+n)==direct(repo,PRIOR_PRODUCT,PREFIX+n),
                 "authored packed file changed: "+n)
    old_receipt=load(files["npm-pack.stdout"])[0]
    need(old_receipt==old_package["npmPackReport"] and old_receipt["entryCount"]==70 and
         old_receipt["shasum"]==hashlib.sha1(tar).hexdigest() and
         old_receipt["integrity"]=="sha512-"+base64.b64encode(hashlib.sha512(tar).digest()).decode(),"actual prior pack receipt")
    wanted={x["path"]:{k:x[k] for k in ("bytes","sha256")} for x in package["files"]}
    need(wanted==load(files["installed-before.json"]),"actual original installed package member bytes")
    dump(out/"reused-producer.json",{"oldV2Artifact":PRIOR_ARTIFACT,"generated":generated,"emission":emitted,
        "sameCanonical70MemberPackage":package,"priorActualPackageReport":old_package,
        "completePriorActualInstall":wanted,"actualOriginalFreshProducerOnly":True,"newBuild":False,"newEmit":False,"newPack":False})
    # Re-read actual old SDK receipt without running either SDK runtime.
    guard=runpy.run_path(str(repo/SDK_GUARD))
    old_sdk=[];markers=[]
    for route in ("source","installed"):
        n=SDK+"-"+route;tap=files[n+".stdout"].decode("utf-8")
        need(not files[n+".stderr"] and files[n+".exit"]==b"0\n","prior actual SDK failed")
        receipt=guard["validate"](tap,"green")
        need(receipt==load(files[n+".verified.json"]) and receipt["markerSha256"]==PRIOR_SDK_MARKER,"prior actual SDK receipt")
        old_sdk.append(receipt)
        markers.append([line.removeprefix("# R100_LIGHT_BINDING ")for line in tap.splitlines()if line.startswith("# R100_LIGHT_BINDING ")])
        save(out/("prior-v2-"+n+".stdout"),files[n+".stdout"])
        save(out/("prior-v2-"+n+".exit"),files[n+".exit"])
    need(old_sdk[0]==old_sdk[1] and markers[0]==markers[1],"prior actual 14 source/installed differ")
    sdk_source=files["frozen/"+PREFIX+"test/"+SDK+".test.mjs"]
    need(reversible(sdk_source,IMPORTS+URLS+RAW_IMPORTS)==files["installed-fixtures/"+SDK+".test.mjs"],"old SDK inverse exact")
    dump(out/"prior-v2-sdk-reused.json",{"actualSource":14,"actualInstalled":14,"markerSha256":PRIOR_SDK_MARKER,
        "exactBothOriginalRuntimeReceipts":old_sdk[0],"sourceInstalledExact":True,"newSdkRuntimeRuns":0})
    # Keep exact original red TAP evidence and prove only fixture changed; all marker rows already matched.
    old_tap=files[ASSET+"-source.stdout"]
    need(sha(old_tap)==PRIOR_ASSET_TAP and files[ASSET+"-source.exit"]==b"1\n" and not files[ASSET+"-source.stderr"],"wrong original V2 asset failure")
    old_lines=old_tap.decode().splitlines()
    old_markers=[l.removeprefix("# R100_UNLIT_GLB ")for l in old_lines if l.startswith("# R100_UNLIT_GLB ")]
    pins=load(regular(repo/ASSET_PINS))
    need(len(old_markers)==24 and sha("\n".join(old_markers).encode())==PRIOR_ASSET_RAW_MARKER_SHA and
         canonical([load(m)for m in old_markers])==canonical(pins["rows"]) and
         old_lines.count("# tests 20")==old_lines.count("# pass 8")==old_lines.count("# fail 12")==1,
         "old actual 24 rows or original failure counts changed")
    reds=[]
    for i,line in enumerate(old_lines):
        if not line.startswith("not ok "): continue
        end=next((j for j in range(i+1,len(old_lines)) if old_lines[j].startswith("# Subtest:") or old_lines[j].startswith("1..")),len(old_lines))
        b=old_lines[i:end];start=b.index("  error: |-")
        stop=next(j for j,x in enumerate(b) if x.startswith("  code:"))
        dif=[x for x in b[start+1:stop]if x.startswith(("    + ","    - ")) and x!="    + actual - expected"]
        need(dif==["    +         layerMask: 1,","    -         layerMask: 4294967295,"],"prior failure was not exclusively caller restoration")
        reds.append(line)
    need(len(reds)==12,"prior asset 12 errors required")
    save(out/"prior-v2-asset-source.stdout",old_tap)
    save(out/"prior-v2-asset-source.exit",files[ASSET+"-source.exit"])
    dump(out/"prior-v2-asset-failure.json",{"originalArtifact":PRIOR_ARTIFACT,"tap":meta(old_tap),
        "actualPassed":8,"actualFailed":12,"exactAll24MarkerRows":True,"rawMarkerSHA256":PRIOR_ASSET_RAW_MARKER_SHA,
        "onlyFinalLayerMaskRestorationDiff":True,"originalFailures":reds})
    return archive, package, wanted, emission, generated, current_input, emitted, old_markers, old_sdk[0]

def remaining(repo,origin,out,work,archive,package,wanted,emission,generated,current_input,emitted,old_markers,old_sdk):
    from web_sources import verify_current
    pkg=repo/PREFIX
    for label,cmd,expected in (("node",["node","--version"],b"v24.22.3\n"),("npm",["npm","--version"],b"11.19.1\n")):
        data,err,_=capture(out,"tool-"+label,cmd,pkg)
        need(data==expected and not err,"exact tool mismatch")
    lock=load(regular(pkg/"package-lock.json"))
    ts_lock=lock["packages"]["node_modules/typescript"]
    need(ts_lock["version"]=="6.0.2" and ts_lock["integrity"]=="sha512-bGdAIrZ0wiGDo5l8c++HWtbaNCWTS4UTv7RaTH/ThVIgjkveJt83m74bBHMJkuCbslY8ixgLBVZJIOiQlQTjfQ==",
         "exact original strict compiler lock")
    capture(out,"npm-ci-types-only",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],pkg)
    compiler=pkg/"node_modules/typescript/bin/tsc"
    data,err,_=capture(out,"tool-tsc",["node",compiler,"--version"],pkg)
    need(data==b"Version 6.0.2\n" and not err and
         meta(regular(compiler))==emission["actualCompiler"] and
         meta(regular(compiler.parent.parent/"package.json"))==emission["compilerPackage"],"exact original installed TS compiler")
    need(tree_files(pkg/"dist")==emitted,"compiler install altered original dist")
    consumer=work/"installed"
    save(consumer/"package.json",b'{"name":"tria-r100-v3-local-consumer","private":true,"type":"module"}\n')
    capture(out,"npm-install-same-canonical",["npm","install","--offline","--ignore-scripts","--no-save","--no-package-lock",
                 "--no-audit","--no-fund",archive],consumer)
    installed=consumer/"node_modules/@tria-rs/web"
    before=tree_files(installed)
    need(before==wanted,"actual new installation not original 70 members")
    dump(out/"installed-before.json",before)
    capture(out,"installed-binding-check",["node",installed/"check-wasm-binding.mjs"],consumer)
    # The only runtime rerun/new runtime is asset V3; SDK retained from V2.
    filename=ASSET+".test.mjs"
    source=regular(pkg/"test"/filename);converted=reversible(source,IMPORTS+URLS)
    need(sha(converted)==INSTALLED[filename],"frozen V3 installed transformation mismatch")
    save(consumer/filename,converted);save(out/"installed-fixtures"/filename,converted)
    g=runpy.run_path(str(repo/ASSET_GUARD));observed={}
    for route,cwd,fixture in (("source",pkg,pkg/"test"/filename),("installed",consumer,consumer/filename)):
        tap,err,command=capture(out,ASSET+"-"+route,["node","--test","--test-reporter=tap",fixture],cwd)
        need(not err,"V3 asset runtime stderr")
        receipt=g["sdk_observation"](tap.decode("utf-8"))
        actual=[l.removeprefix("# R100_UNLIT_GLB ")for l in tap.decode().splitlines()if l.startswith("# R100_UNLIT_GLB ")]
        need(actual==old_markers and receipt["tests"]==20,"V3 actual marker bytes differ from retained original V2")
        observed[route]=receipt
        dump(out/(ASSET+"-"+route+".verified.json"),receipt)
    need(observed["source"]==observed["installed"],"actual asset source vs installed V3 mismatch")
    # Four missing strict type positives: exact new and original legacy fixture each.
    type_source=work/"source-types"
    source_names=sorted(n.removeprefix(PREFIX) for n in tracked(repo) if n.startswith((PREFIX+"src/",PREFIX+"wasm/")))
    need(len(source_names)==20,"source type mirror inventory")
    source_map={}
    for name in ["package.json",*source_names]:
        data=regular(pkg/name);save(type_source/name,data);source_map[name]=meta(data)
    source_type=regular(pkg/"test"/(SDK+".types.ts"))
    translated=reversible(source_type,IMPORTS)
    need(sha(translated)==INSTALLED[SDK+".types.ts"],"strict installed SDK type fixture drift")
    legacy_inst=regular(pkg/"test"/(LEGACY+".types.ts"))
    legacy_src=reversible(legacy_inst,tuple((b,a)for a,b in IMPORTS))
    for name,src,inst in ((SDK+".types.ts",source_type,translated),(LEGACY+".types.ts",legacy_src,legacy_inst)):
        save(type_source/"test"/name,src);save(consumer/name,inst)
        save(out/"source-types-fixtures"/name,src);save(out/"installed-fixtures"/name,inst)
    strict={}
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
            strict[label]={"route":route,"resolution":resolution,"actual":command,
                "newFixture":meta(regular(root/(folder+SDK+".types.ts"))),
                "legacyFixture":meta(regular(root/(folder+LEGACY+".types.ts")))}
    after=tree_files(installed);need(after==before,"actual installed package mutated")
    dump(out/"installed-after.json",after)
    need(tree_files(pkg/"dist")==emitted and meta(regular(archive))==PRIOR_PACKAGE and
         all(meta(regular(repo/n))==v for n,v in generated.items()),"reused producer bytes changed")
    final=verify_current(repo,tracked(repo),require_tracked=True)
    need(final["inputs"]==current_input and final==load(regular(out/"current-reused-binding.json"))["binding"],"binding changed in recovery")
    need(not clean(repo,origin["productCommit"],origin["productTree"]) and
         not clean(HOST,origin["hostCommit"],origin["hostTree"]),"source worktree or host changed")
    result={"schema":"r100-web-focused-recovery-v3-proof","source":origin,"originalFailedV2":PRIOR_ARTIFACT,
        "reusedFreshProducer":{"inputs":440,"inputDigest":PRIOR_INPUT,"generated":generated,"outputs":11,
        "emitted":emitted,"package":package,"sameActualOriginalPackage":True},"actualOldSdk":old_sdk,
        "currentAsset":observed["source"],"currentAssetSource":20,"currentAssetInstalled":20,"strict":strict,
        "actualOldSdkSource":14,"actualOldSdkInstalled":14,"totalAdmittedSourceRuntime":34,"totalAdmittedInstalledRuntime":34,
        "strictTypePositiveCount":4,"sourceTypeMirror":source_map,"allCurrentAssetMarkerBytesEqualOriginalV2":True,
        "priorV2FailureRetained":True,"installedBeforeAfterAll70Exact":True,"sourceAndHostClean":True,
        "newWebBuildCount":0,"newTypeScriptEmitCount":0,"newPackCount":0,"newSdkRuntimeCount":0,"broadNpmConsumerRuns":0}
    dump(out/"proof.json",result)
    print("R100_WEB_RECOVERY_V3",sha(regular(out/"proof.json")),
        "admitted actual V2 SDK14+14, current asset20+20, current strict4; exact prior producer reused",flush=True)

def finalize(out,error):
    dump(out/"summary.json",{"schema":"r100-web-recovery-v3-summary","status":"passed" if error is None else "failed",
        "error":error,"proof":meta(regular(out/"proof.json")) if error is None else None})
    members=tree_files(out)
    dump(out/"manifest.json",{"schema":"r100-web-recovery-v3-raw-evidence","files":members})
    complete={**members,"manifest.json":meta(regular(out/"manifest.json"))}
    save(out/"SHA256SUMS","".join(f"{v['sha256']}  {k}\n"for k,v in sorted(complete.items())).encode())

def main():
    ap=argparse.ArgumentParser()
    for n in ("out","work","original"):ap.add_argument("--"+n,type=Path,required=True)
    a=ap.parse_args();out=a.out.resolve();work=a.work.resolve();original_zip=a.original.resolve()
    need(not out.is_relative_to(HOST) and not work.is_relative_to(HOST) and
         not work.is_relative_to(out) and not out.is_relative_to(work),"isolated work/evidence required")
    need(not work.exists() and out.is_dir() and {p.name for p in out.iterdir()}=={"setup"},"fresh output/work with setup logs")
    need(not os.environ.get("NODE_OPTIONS") and not os.environ.get("PYTHONOPTIMIZE"),"unexpected runner override")
    work.mkdir(parents=True)
    error=None
    try:
        repo,origin=establish(out,work)
        files=original(out,original_zip,repo)
        remaining(repo,origin,out,work,*reuse(repo,origin,out,work,files))
    except Exception as exc:
        error=f"{type(exc).__name__}: {exc}"
        save(out/"failure.txt",traceback.format_exc().encode())
        print(error,file=sys.stderr)
    finally:finalize(out,error)
    return 0 if error is None else 1
if __name__=="__main__":sys.exit(main())
