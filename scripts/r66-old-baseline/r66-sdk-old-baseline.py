#!/usr/bin/env python3
"""R66 test-only old baseline driver. No generated rebuild or product correction."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

BASE = "7d3a5a56d7a3a470e930f78ccfe04a30d96c20cd"
BASE_TREE = "9584d87ed75e6c1ee58935bb0ba0630d9d95c39c"
TAR_SHA = "c6e21444cb525bb0517a3ce31cb494f318d34bf35e70aef017152445716720b9"
REPORT_SHA = "9edecb4dfbe2d8e72a9e44995e610370753bbd595ff52f558c1ad2f652fc4c1b"
TAR_BYTES = 2713841
REPORT_BYTES = 199978
UNPACKED = 8383102
FIXTURE = "r66-geometry-merge.test.mjs"
TYPE_FIXTURE = "r66-geometry-merge.types.ts"
ROOT_REL = "packages/tria-web"
NATIVE_REL = "crates/tria-wasm/src/geometry.rs"
REMOVAL = b"#[cfg(test)]\nmod r66_merge_tests;\n"
REPLACEMENTS = (
    (b'"../src/index.ts"',b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
    (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
    (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),
    (b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
)

def need(v,m):
    if not v:raise ValueError(m)

def sha(v):return hashlib.sha256(v).hexdigest()

def safe_write(path,raw):
    with path.open("xb") as f:f.write(raw)

def json_write(path,obj):
    safe_write(path,(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode())

def cmd(argv,cwd):
    return subprocess.check_output([str(p) for p in argv],cwd=cwd)

def capture(argv,cwd,out,name):
    with (out/(name+".stdout")).open("xb") as o,(out/(name+".stderr")).open("xb") as e:
        rc=subprocess.run([str(p) for p in argv],cwd=cwd,stdout=o,stderr=e).returncode
    safe_write(out/(name+".exit"),(str(rc)+"\n").encode())
    json_write(out/(name+".command.json"),{"argv":[str(x) for x in argv],"cwd":str(cwd),"exit":rc})
    return rc

def classify(root,out,name,kind):
    common=[sys.executable,root/"scripts/verify-r66-geometry-merge.py","--kind",kind,"--mode","red",
            "--log",out/(name+".stdout"),"--stderr",out/(name+".stderr"),
            "--exit",out/(name+".exit"),"--receipt",out/(name+".receipt.json")]
    rc=capture(common,root,out,name+"-guard")
    return rc==0

def inventory(root,package,expected):
    rows=[]
    for p in sorted(package.rglob("*")):
        need(not p.is_symlink(),"symlink in installed public package")
        if not p.is_file():continue
        b=p.read_bytes();rows.append({"path":p.relative_to(package).as_posix(),"bytes":len(b),"sha256":sha(b)})
    need(rows==expected,"exact installed 70 inventory mismatch")
    return rows

def source_pin(root,out,expected_head,expected_tree):
    actual_head=cmd(["git","rev-parse","HEAD"],root).decode().strip()
    actual_tree=cmd(["git","rev-parse","HEAD^{tree}"],root).decode().strip()
    need(actual_head==expected_head and actual_tree==expected_tree,"exact hosted helper identity")
    need(cmd(["git","status","--porcelain"],root)==b"","expected pristine hosted helper checkout before tests")
    need(cmd(["git","rev-parse",BASE+"^{tree}"],root).decode().strip()==BASE_TREE,"accepted old base")
    files=[ROOT_REL+"/test/"+FIXTURE,ROOT_REL+"/test/"+TYPE_FIXTURE,NATIVE_REL,
           "crates/tria-wasm/src/geometry/r66_merge_controls.rs","crates/tria-wasm/src/geometry/r66_merge_tests.rs",
           "scripts/verify-r66-geometry-merge.py"]
    rows=[]
    for n in files:
        b=(root/n).read_bytes()
        need(b==cmd(["git","show",expected_head+":"+n],root),"direct test-only file mismatch "+n)
        rows.append({"path":n,"bytes":len(b),"sha256":sha(b)})
    json_write(out/"source-pin.json",{"head":actual_head,"tree":actual_tree,"base":BASE,"baseTree":BASE_TREE,"files":rows})

def node(root,out,archive,report,compiler):
    tar=archive.read_bytes();rep=report.read_bytes()
    need((len(tar),sha(tar))==(TAR_BYTES,TAR_SHA),"old archive exact pins")
    need((len(rep),sha(rep))==(REPORT_BYTES,REPORT_SHA),"old report exact pins")
    r=json.loads(rep);expected=r["files"]
    need(r["archiveSha256"]==TAR_SHA and r["archiveBytes"]==TAR_BYTES and
         r["unpackedBytes"]==UNPACKED and len(expected)==70,"exact old canonical report")
    safe_write(out/"package-source-report.json",rep)
    members=[]
    with tarfile.open(archive,"r:gz") as t:
        for m in t:
            need(m.isfile() and m.name.startswith("package/"),"regular old tar entries")
            p=m.name.removeprefix("package/");b=t.extractfile(m).read()
            need(len(b)==m.size and not any(x.startswith(".") for x in p.split("/")) and "\\" not in p,"safe exact member")
            members.append({"path":p,"bytes":len(b),"sha256":sha(b)})
            if not p.startswith("dist/"):
                path=ROOT_REL+"/"+p
                old=cmd(["git","show",BASE+":"+path],root);current=(root/path).read_bytes()
                need(b==old==current,"unchanged actual package/source file "+p)
    need(sorted(members,key=lambda x:x["path"])==expected,"all 70 archive member matches")
    need(cmd(["node",compiler,"--version"],root).strip()==b"Version 6.0.2","exact pinned TypeScript 6.0.2")
    json_write(out/"toolchain.json",{"node":cmd(["node","--version"],root).decode().strip(),
        "npm":cmd(["npm","--version"],root).decode().strip(),"typescript":"6.0.2","archiveSha256":TAR_SHA,"reportSha256":REPORT_SHA})
    fixture=root/ROOT_REL/"test"/FIXTURE
    source=fixture.read_bytes();installed=source
    for before,after in REPLACEMENTS:
        need(installed.count(before)==1 and installed.count(after)==0,"exact literal installed adapter match")
        installed=installed.replace(before,after)
    inverse=installed
    for before,after in reversed(REPLACEMENTS):
        need(inverse.count(after)==1,"exact inverse")
        inverse=inverse.replace(after,before)
    need(inverse==source,"byte exact inverse")
    safe_write(out/"source-fixture.mjs",source);safe_write(out/"installed-fixture.mjs",installed)
    json_write(out/"adapter.json",{"sourceSha256":sha(source),"installedSha256":sha(installed),
        "inverseExact":True,"literalReplacements":len(REPLACEMENTS),"archiveSha256":TAR_SHA})
    failures=[]
    capture(["node","--test","--test-reporter=tap",fixture],root,out,"source")
    if not classify(root,out,"source","node"):failures.append("source")
    with tempfile.TemporaryDirectory(prefix="r66-real-installed-") as tmp:
        consumer=Path(tmp)
        safe_write(consumer/"package.json",b'{"name":"r66-old-consumer","private":true,"type":"module"}\n')
        rc=capture(["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",archive],consumer,out,"npm-offline")
        if rc!=0:raise ValueError("actual offline install failed")
        package=consumer/"node_modules/@tria-rs/web"
        before=inventory(root,package,expected);json_write(out/"installed-before.json",before)
        safe_write(consumer/FIXTURE,installed)
        source_type=(root/ROOT_REL/"test"/TYPE_FIXTURE).read_bytes()
        safe_write(consumer/TYPE_FIXTURE,source_type);safe_write(out/TYPE_FIXTURE,source_type)
        capture(["node","--test","--test-reporter=tap",FIXTURE],consumer,out,"installed")
        if not classify(root,out,"installed","node"):failures.append("installed")
        for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                "lib":["ES2022","DOM"],"strict":True,"skipLibCheck":False,"noEmit":True,"types":[]},"files":[TYPE_FIXTURE]}
            cfg=consumer/("tsconfig-"+resolution+".json")
            json_write(cfg,config);safe_write(out/cfg.name,cfg.read_bytes())
            name="type-"+resolution
            capture(["node",compiler,"--project",cfg,"--pretty","false"],consumer,out,name)
            if not classify(root,out,name,"types"):failures.append(name)
        after=inventory(root,package,expected);json_write(out/"installed-after.json",after)
        need(before==after,"installed bytes changed")
        json_write(out/"installed-inventory.json",{"immutable":True,"members":70,"totalBytes":UNPACKED,
            "beforeSha256":sha((out/"installed-before.json").read_bytes()),"afterSha256":sha((out/"installed-after.json").read_bytes())})
    if not failures:
        left=json.loads((out/"source.receipt.json").read_text());right=json.loads((out/"installed.receipt.json").read_text())
        need(left["controls"]==right["controls"] and left["witnesses"]==right["witnesses"],"source and installed actual markers differ")
    return failures

def native(root,out):
    path=root/NATIVE_REL;original=path.read_bytes()
    need(original.count(REMOVAL)==1,"exact desired module declaration")
    at=original.index(REMOVAL)
    control=original[:at]+original[at+len(REMOVAL):]
    need(control[:at]+REMOVAL+control[at:]==original,"exact control-only inverse")
    failures=[]
    profiles=[(feature,profile) for feature in ("base","assets") for profile in ("debug","release")]
    def args(feature,profile):
        return ["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features",
                *(["--features","assets"] if feature=="assets" else []),*(["--release"] if profile=="release" else [])]
    for feature,profile in profiles:
        name="native-"+feature+"-"+profile+"-compile"
        capture([*args(feature,profile),"--no-run","--message-format=json"],root,out,name)
        if not classify(root,out,name,"native-compile"):failures.append(name)
    try:
        path.write_bytes(control)
        json_write(out/"native-control-projection.json",{"originalSha256":sha(original),"controlOnlySha256":sha(control),
            "removedLiteral":REMOVAL.decode(),"inverseExact":True})
        for feature,profile in profiles:
            name="native-"+feature+"-"+profile+"-healthy"
            capture([*args(feature,profile),"geometry::r66_merge_controls::r66_merge_legacy_control",
                     "--","--exact","--show-output","--test-threads=1"],root,out,name)
            if not classify(root,out,name,"native-host"):failures.append(name)
    finally:
        path.write_bytes(original)
    need(path.read_bytes()==original,"restore original exact module declaration")
    return failures

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--head",required=True)
    p.add_argument("--tree",required=True)
    p.add_argument("--lane",choices=("node","native"),required=True)
    p.add_argument("--archive",type=Path);p.add_argument("--report",type=Path);p.add_argument("--tsc",type=Path)
    a=p.parse_args();root=a.root.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    source_pin(root,out,a.head,a.tree)
    if a.lane=="node":
        need(a.archive and a.report and a.tsc,"actual old tar/report/compiler required")
        failures=node(root,out,a.archive.resolve(),a.report.resolve(),a.tsc.resolve())
    else:failures=native(root,out)
    # Native temporary exclusion must be exactly restored. npm ci may make ignored files only.
    need(cmd(["git","status","--porcelain"],root)==b"","final unchanged helper checkout")
    json_write(out/"summary.json",{"lane":a.lane,"classification":"confirmed_guarded_red" if not failures else "inconclusive","failedGuards":failures})
    print("confirmed_guarded_red" if not failures else "inconclusive")
    if failures:sys.exit(1)

if __name__=="__main__":main()
