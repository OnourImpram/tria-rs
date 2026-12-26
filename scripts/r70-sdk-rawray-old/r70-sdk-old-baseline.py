#!/usr/bin/env python3
"""R70 prospective old SDK witness runner, helper-only. Raw negative is never success absent its exact guard."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile

# Exact prior actual canonical R69 bytes are already bound to the final tree.
# Root supplies accepted main and combined test-only commits only after merge.
BASE_TREE = "086418123a95bc12842c2067e6c64dfe74f598d8"
PACKAGE = "packages/tria-web/"
RUNTIME_PATH = PACKAGE + "test/r70-raw-ray.test.mjs"
TYPE_PATH = PACKAGE + "test/r70-raw-ray.types.ts"
NATIVE_PATH = "crates/tria-wasm/src/graph.rs"
GUARD = "scripts/verify-r70-raw-ray.py"
PINS = {
    'crates/tria-wasm/src/graph.rs': (25732, '8da4b6edb599d25fd314ada6f209fcfb743848998c479cbf10de1c7ed6c2a9ab'),
    'crates/tria-wasm/src/graph/r70_raw_ray_controls.rs': (5644, '4f869512f72e8896062a0a41938989b1ec4d664d5231f978f5cdbcec5e5829fd'),
    'crates/tria-wasm/src/graph/r70_raw_ray_tests.rs': (3452, '2501ac153f6f198420bc6f515f1dd0aef4c6f4e67efcc14d62a029f77c9207db'),
    'packages/tria-web/test/r70-raw-ray.test.mjs': (11112, 'c63d5b98daa593328c52e33072011a65a46dedfede5c01102db7d785effb9645'),
    'packages/tria-web/test/r70-raw-ray.types.ts': (1215, 'd56f9da213d9199362abd6f4664e327f35aceeef612d86531f59f78e29b25c03'),
    'scripts/verify-r70-raw-ray.py': (14489, 'c6b5827f8e5174af1274869bf802cb5034c6cbada50f157f764fc8f8749faf8c'),
}
PRE_GRAPH = (25656,"1b68629e16c841bf0c8aecaa0f4c8291aad9f9e5197170585b480f264d0eba2e")
NATIVE_FILES = tuple(n for n in PINS if n.startswith("crates/tria-wasm/src/graph"))
REMOVAL = b"#[cfg(test)]\nmod r70_raw_ray_tests;\n"
TAR_PATH = "dist/r69-combined-fresh-web/npm/tria-rs-web-1.0.0.tgz"
REPORT_PATH = "dist/r69-combined-fresh-web/npm/web-package-report.json"
EMISSION_PATH = "dist/r69-combined-fresh-web/sdk-emission.json"
TAR = (int("2771104"),"cb2d1d232e7eba5248110e686a4540b61006a7edb46412e7ba00169a9c731ee3")
REPORT = (int("265044"),"c6090271987cdef355372590707b80c075dfceaeb296ea95d3d91a5341b4a7c8")
EMISSION = (int("3846"),"1114d167989828571a820bb1b2243cac038ff8879151095d5c70b6431ea4d77e")
BINDING = (int("32529"),"4df7142861a28889de1987b04939b5c3db056ea2ef74e023d53336195f7add87")
STAMP = (int("27944"),"1f1d8b06d126a633b97ccf8cf36c28ccbd9e2adfb9954049d88195bf73914405")
INVENTORY = "8963bab68b271f30a387e424636897888b3d2d6351d571f5b32e01f1b9d43d62"
UNPACKED = int("8560503")
REPLACEMENTS = (
    (b'"../src/index.ts"',b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
    (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
    (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),
    (b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
)
INSTALLED_FIXTURE = (11147, 'c9e9db9b7198fdb2ccf9c44302a6dc6c0dc48093f1e7e51a0a6dac28effeecf8')

def need(ok, why):
    if not ok:
        raise ValueError(why)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def meta(b):
    return {"bytes":len(b),"sha256":sha(b)}
def exact(b,pin):
    return (len(b),sha(b))==pin
def dump(path,value):
    path.write_text(json.dumps(value,indent=2,sort_keys=True)+"\n",encoding="utf-8")
def unique(pairs):
    result={}
    for k,v in pairs:
        need(k not in result,"duplicate JSON key "+k)
        result[k]=v
    return result
def load(raw):
    return json.loads(raw,object_pairs_hook=unique)
def git(repo,*args):
    return subprocess.check_output(["git","-C",str(repo),*args])
def direct(repo,commit,path):
    return git(repo,"show",commit+":"+path)
def clean(repo):
    return git(repo,"status","--porcelain=v1","--untracked-files=all")==b""

def capture(root,name,argv,cwd):
    need(not any((root/(name+s)).exists() for s in (".stdout",".stderr",".exit",".command.json")),"refuse overwrite "+name)
    cmd=[str(x) for x in argv]
    try:
        result=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
        rc=result.returncode
        out,err=result.stdout,result.stderr
    except OSError as exc:
        # Failure to launch is setup failure, never a candidate-visible rejection.
        rc=127
        out=b""
        err=(type(exc).__name__+": "+str(exc)+"\n").encode()
    (root/(name+".stdout")).write_bytes(out)
    (root/(name+".stderr")).write_bytes(err)
    (root/(name+".exit")).write_text(str(rc)+"\n")
    dump(root/(name+".command.json"),{"argv":cmd,"cwd":str(cwd),"exit":rc})
    return rc,out,err

def guard(root,repo,name,kind):
    receipt=root/(name+".receipt.json")
    args=[sys.executable,repo/GUARD,"--kind",kind,"--mode","red","--log",root/(name+".stdout"),
          "--stderr",root/(name+".stderr"),"--exit",root/(name+".exit"),"--receipt",receipt]
    rc,out,err=capture(root,name+"-guard",args,repo)
    want=b"old_healthy_control\n" if kind=="native-host" else b"confirmed_guarded_red\n"
    return rc==0 and out==want and err==b"" and receipt.is_file()

def pins(repo,root,base,test,test_tree):
    # Parent root supplies exact accepted main and combined test source. The
    # helper must be their direct child, not a different checkout or product.
    need(re.fullmatch(r"[a-f0-9]{40}",base) and re.fullmatch(r"[a-f0-9]{40}",test) and re.fullmatch(r"[a-f0-9]{40}",test_tree),"exact Git pins")
    head,tree,parent,ancestor=git(repo,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~2").decode().splitlines()
    need(parent==test and ancestor==base,"exact helper/test/base ancestry")
    need(git(repo,"rev-parse",test+"^{tree}",base+"^{tree}").decode().splitlines()==[test_tree,BASE_TREE],"exact accepted/test trees")
    need(clean(repo),"dirty test-only helper checkout before scope")
    files=[]
    for path,pin in sorted(PINS.items()):
        b=(repo/path).read_bytes()
        need(exact(b,pin) and b==direct(repo,head,path)==direct(repo,test,path),"frozen test-only pin "+path)
        files.append({"path":path,**meta(b)})
    old=direct(repo,base,NATIVE_PATH)
    need(exact(old,PRE_GRAPH),"unchanged accepted SDK raw-ray native module")
    original=(repo/NATIVE_PATH).read_bytes()
    insertion=b"\n#[cfg(test)]\nmod r70_raw_ray_controls;\n#[cfg(test)]\nmod r70_raw_ray_tests;\n"
    need(original.count(insertion)==1 and original.replace(insertion,b"",1)==old,"no product mutation in SDK raw-ray module")
    for path in PINS.keys()-{NATIVE_PATH}:
        need(path not in git(repo,"ls-tree","-r","--name-only",base).decode().splitlines(),"new test-only file collided "+path)
    dump(root/"source-pin.json",{"head":head,"tree":tree,"test":test,"testTree":test_tree,"base":base,"baseTree":BASE_TREE,"files":files})
    (root/"checkout.txt").write_bytes(git(repo,"log","-3","--format=%H %T %P"))
    (root/"test-only-delta.txt").write_bytes(git(repo,"diff","--name-status",base,test))
    (root/"helper-delta.txt").write_bytes(git(repo,"diff","--name-status",test,head))
    return head

def native_projection_status(repo):
    return git(repo,"status","--porcelain=v1","--untracked-files=all").decode().splitlines()

def native_lane(proof_repo,root,head,base):
    """Only this lane's three native fixtures exist in detached accepted worktree.
    The asset lane's independent missing methods never enter this compile.
    """
    failed=[]
    rustc=capture(root,"rustc",["rustc","-vV"],proof_repo)
    cargo=capture(root,"cargo",["cargo","--version"],proof_repo)
    need(rustc[0]==cargo[0]==0 and rustc[1].startswith(b"rustc 1.101.0 ") and b"host: x86_64-unknown-linux-gnu\n" in rustc[1] and cargo[1].startswith(b"cargo 1.101.0 "),"exact native toolchain")
    with tempfile.TemporaryDirectory(prefix="r70-accepted-rawray-only-") as td:
        repo=Path(td)/"source"
        git(proof_repo,"worktree","add","--detach",str(repo),base)
        old=direct(proof_repo,base,NATIVE_PATH)
        try:
            need(git(repo,"rev-parse","HEAD").decode().strip()==base and clean(repo),"pristine accepted detached native scope")
            complete={}
            for n in NATIVE_FILES:
                b=direct(proof_repo,head,n);need(exact(b,PINS[n]),"frozen direct native fixture "+n)
                target=repo/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b);complete[n]=b
            expected=sorted([" M "+NATIVE_PATH]+["?? "+n for n in NATIVE_FILES if n!=NATIVE_PATH])
            need(sorted(native_projection_status(repo))==expected,"only three owner fixture changes in independent native scope")
            dump(root/"native-isolation.json",{"accepted":base,"acceptedTree":BASE_TREE,"helper":head,"files":{n:meta(b) for n,b in complete.items()},"status":expected,"noOtherDesiredModules":True})
            path=repo/NATIVE_PATH;original=complete[NATIVE_PATH]
            need(original.count(REMOVAL)==1,"one exact desired module declaration")
            at=original.index(REMOVAL);control=original[:at]+original[at+len(REMOVAL):]
            need(control[:at]+REMOVAL+control[at:]==original and exact(control,(25696,"4c86b1183ff1922cc419c5589a36fa43b7c4241b8680e4aa409c8435aacce4dd")),"native positive-only exact inverse")
            dump(root/"native-control-projection.json",{"originalSha256":sha(original),"controlOnlySha256":sha(control),"removedLiteral":REMOVAL.decode(),"inverseExact":True})
            for feature in ("base","assets"):
                for profile in ("debug","release"):
                    name="native-"+feature+"-"+profile
                    args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
                    if feature=="assets":args+=["--features","assets"]
                    if profile=="release":args+=["--release"]
                    need(all((repo/n).read_bytes()==b for n,b in complete.items()) and sorted(native_projection_status(repo))==expected,"exact complete native source before compile")
                    capture(root,name+"-compile",args+["--no-run","--message-format=json"],repo)
                    if not guard(root,proof_repo,name+"-compile","native-compile"):failed.append(name+"-compile")
                    try:
                        path.write_bytes(control)
                        need(path.read_bytes()==control,"control-only declaration projection")
                        capture(root,name+"-healthy",args+["graph::r70_raw_ray_controls::r70_raw_ray_legacy_and_native_analytic_control","--","--exact","--show-output","--test-threads=1"],repo)
                        if not guard(root,proof_repo,name+"-healthy","native-host"):failed.append(name+"-healthy")
                    finally:path.write_bytes(original)
                    need(all((repo/n).read_bytes()==b for n,b in complete.items()) and sorted(native_projection_status(repo))==expected,"exact owner projection restored")
        finally:
            # Remove only our two new fixture paths and restore exact accepted graph.
            # The temp worktree is owned by this lane, never the shared helper.
            (repo/NATIVE_PATH).write_bytes(old)
            for n in NATIVE_FILES:
                if n!=NATIVE_PATH and (repo/n).is_file():(repo/n).unlink()
            need(clean(repo),"exact accepted worktree restored")
            git(proof_repo,"worktree","remove","--force",str(repo))
    need(clean(proof_repo),"shared combined helper source unchanged")
    return failed

def archive_members(archive,report):
    need(exact(archive,TAR) and exact(report,REPORT),"accepted prior R69 original canonical tar/report")
    r=load(report)
    need((r["archiveSha256"],r["archiveBytes"],r["unpackedBytes"])==(TAR[1],TAR[0],UNPACKED),"actual source report pins")
    files={}
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:gz") as tar:
        for m in tar:
            p=PurePosixPath(m.name)
            need(m.isfile() and m.name.startswith("package/") and not p.is_absolute() and "\\" not in m.name,"safe regular package member")
            n=m.name.removeprefix("package/")
            need(n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"no duplicate or unsafe member")
            b=tar.extractfile(m).read()
            need(len(b)==m.size,"actual package member bytes")
            files[n]=b
    need(len(files)==len(set(n.casefold() for n in files))==70,"canonical exact70")
    rows=[{"path":n,**meta(b)} for n,b in sorted(files.items())]
    need(rows==r["files"] and sum(len(b) for b in files.values())==UNPACKED,"complete package report")
    return r,files,rows

def inventory(package):
    need(package.is_dir() and not package.is_symlink(),"actual installed package")
    rows=[]
    for p in sorted(package.rglob("*")):
        need(not p.is_symlink(),"installed symlink "+str(p))
        if p.is_dir():continue
        need(p.is_file(),"nonregular installed package member")
        rows.append({"path":p.relative_to(package).as_posix(),**meta(p.read_bytes())})
    need(len(rows)==len(set(r["path"].casefold() for r in rows))==70,"exact all70 installed members")
    return sorted(rows,key=lambda r:r["path"])

def verify_source_package(repo,head,base,files,rows,emission):
    need(exact(emission,EMISSION),"same actual prior R69 pinned TypeScript emission report")
    em=load(emission)
    tracked={n:v for n,v in files.items() if not n.startswith("dist/")}
    emitted={n:v for n,v in files.items() if n.startswith("dist/")}
    need(len(tracked)==40 and len(emitted)==30,"exact tracked/emitted count")
    for n,b in tracked.items():
        p=PACKAGE+n
        need(b==direct(repo,base,p)==direct(repo,head,p)==(repo/p).read_bytes(),"actual old tracked current checkout equivalence "+p)
    need(em=={"scope":"Actual pinned TypeScript source emission before isolated canonical npm pack",
              "compiler":"Version 6.0.2","sourceHashes":{n:sha(b) for n,b in sorted(tracked.items()) if n.startswith("src/") and n.endswith(".ts")},
              "outputHashes":{n:sha(b) for n,b in sorted(emitted.items())}},"exact source and all30 old emitted bytes")
    need(len(em["sourceHashes"])==10 and len(em["outputHashes"])==30,"actual old emission inventory")
    need(exact(files["wasm/BUILD_BINDING.json"],BINDING) and exact(files["wasm/SOURCES.sha256"],STAMP),"old binding and stamp")
    # The R70 additional cfg(test) paths intentionally change the full Web
    # closure, but the executable old modules are byte-exact accepted R69.
    old=load(files["wasm/BUILD_BINDING.json"])
    need(old["mode"]=="fresh_build" and len(old["inputs"]["files"])==263 and len(old["outputs"])==11,"accepted fresh only")
    need(all(sha(direct(repo,base,n))==d for n,d in {**old["inputs"]["files"],**old["outputs"]}.items()),"old source binding exact direct accepted base")
    need(files["wasm/SOURCES.sha256"]=="".join(f"{d}  {n}\n" for n,d in sorted({**old["inputs"]["files"],**old["outputs"]}.items())).encode(),"old source stamp exact")
    compact=json.dumps([[r["path"],r["sha256"]] for r in rows],separators=(",",":"),ensure_ascii=False).encode()
    need(sha(compact)==INVENTORY,"same exact accepted all70 inventory")

def adapt_fixture(original):
    b=original
    for before,after in REPLACEMENTS:
        need(b.count(before)==1 and b.count(after)==0,"unique literal adaptation")
        b=b.replace(before,after)
    inverse=b
    for before,after in reversed(REPLACEMENTS):
        need(inverse.count(after)==1,"unique literal inverse")
        inverse=inverse.replace(after,before)
    need(inverse==original and exact(b,INSTALLED_FIXTURE),"exact six replacement/inverse and installed fixture hash")
    return b

def node_lane(repo,root,head,base,prior,compiler):
    failed=[]
    need(prior and prior.is_dir(),"one existing prior artifact extraction required")
    tar=prior/TAR_PATH;raw_report=(prior/REPORT_PATH).read_bytes()
    emission=(prior/EMISSION_PATH).read_bytes()
    report,files,rows=archive_members(tar.read_bytes(),raw_report)
    verify_source_package(repo,head,base,files,rows,emission)
    (root/"package-source-report.json").write_bytes(raw_report)
    (root/"package-source-emission.json").write_bytes(emission)
    original=(repo/RUNTIME_PATH).read_bytes()
    installed=adapt_fixture(original)
    types=(repo/TYPE_PATH).read_bytes()
    (root/"source-fixture.mjs").write_bytes(original)
    (root/"installed-fixture.mjs").write_bytes(installed)
    (root/"r70-raw-ray.types.ts").write_bytes(types)
    dump(root/"adapter.json",{"archiveSha256":TAR[1],"sourceSha256":sha(original),"installedSha256":sha(installed),"inverseExact":True,"literalReplacements":6})
    node=capture(root,"node-version",["node","--version"],repo)
    npm=capture(root,"npm-version",["npm","--version"],repo)
    need(node[0]==npm[0]==0 and node[1]==b"v24.22.3\n" and npm[1]==b"11.19.1\n" and node[2]==npm[2]==b"","pinned actual Node/npm")
    # The shared Node job installs TypeScript once from exact accepted lock.
    # This lane consumes that compiler read-only, verifying the actual version.
    need(compiler and compiler.is_dir(),"shared pinned compiler required")
    for n in ("package.json","package-lock.json"):
        b=direct(repo,base,PACKAGE+n)
        need(b==direct(repo,head,PACKAGE+n)==(repo/(PACKAGE+n)).read_bytes()==(compiler/n).read_bytes(),"exact shared compiler lock "+n)
    tsc=compiler/"node_modules/typescript/bin/tsc"
    tsver=capture(root,"typescript-version",["node",tsc,"--version"],compiler)
    need(tsver[0]==0 and tsver[1]==b"Version 6.0.2\n" and not tsver[2],"pinned actual TypeScript")
    dump(root/"toolchain.json",{"node":"v24.22.3","npm":"11.19.1","typescript":"6.0.2","archiveSha256":TAR[1],"reportSha256":REPORT[1],"emissionSha256":EMISSION[1]})
    with tempfile.TemporaryDirectory(prefix="r70-real-installed-") as tmp:
        consumer=Path(tmp)
        (consumer/"package.json").write_text('{"private":true,"type":"module"}\n')
        rc,stdout,stderr=capture(root,"npm-offline",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",tar.resolve()],consumer)
        need(rc==0 and not stderr and re.search(rb"added 1 package",stdout),"actual offline one-package install")
        package=consumer/"node_modules/@tria-rs/web"
        before=inventory(package)
        need(before==rows and all((package/n).read_bytes()==b for n,b in files.items()),"actual all70 before exact canonical bytes")
        dump(root/"installed-before.json",before)
        fixture=consumer/"r70-raw-ray.test.mjs"
        fixture.write_bytes(installed)
        (consumer/"r70-raw-ray.types.ts").write_bytes(types)
        capture(root,"source",["node","--test","--test-reporter=tap",repo/RUNTIME_PATH],repo)
        if not guard(root,repo,"source","node"):failed.append("source")
        capture(root,"installed",["node","--test","--test-reporter=tap",fixture.name],consumer)
        if not guard(root,repo,"installed","node"):failed.append("installed")
        if not any(n in failed for n in ("source","installed")):
            a=load((root/"source.receipt.json").read_bytes());b=load((root/"installed.receipt.json").read_bytes())
            need(a["controls"]==b["controls"] and a["witnesses"]==b["witnesses"],"actual source / installed old witness exact")
        for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            name="type-"+resolution
            cfg={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,"lib":["ES2022","DOM"],"strict":True,"skipLibCheck":False,"noEmit":True,"types":[]},"files":["r70-raw-ray.types.ts"]}
            p=consumer/("tsconfig-"+resolution+".json");dump(p,cfg)
            (root/p.name).write_bytes(p.read_bytes())
            capture(root,name,["node",tsc,"--project",p,"--pretty","false"],consumer)
            if not guard(root,repo,name,"types"):failed.append(name)
        after=inventory(package)
        need(before==after==rows and all((package/n).read_bytes()==b for n,b in files.items()),"actual all70 after exact canonical bytes")
        dump(root/"installed-after.json",after)
        a=(root/"installed-before.json").read_bytes();b=(root/"installed-after.json").read_bytes()
        need(a==b,"before/after manifest byte exact")
        dump(root/"installed-inventory.json",{"immutable":True,"members":70,"totalBytes":UNPACKED,"beforeSha256":sha(a),"afterSha256":sha(b)})
    return failed

def manifest(root):
    files={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"evidence symlink")
        if p.is_dir():continue
        need(p.is_file() and p.name!="manifest.json","nonregular or duplicate manifest")
        files[p.relative_to(root).as_posix()]=meta(p.read_bytes())
    dump(root/"manifest.json",{"scope":"complete or partial actual R70 test-only old SDK baseline","files":files})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",required=True,type=Path)
    p.add_argument("--lane",required=True,choices=("native","node"))
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--accepted",required=True)
    p.add_argument("--test",required=True)
    p.add_argument("--test-tree",required=True)
    p.add_argument("--prior-dir",type=Path)
    p.add_argument("--compiler-dir",type=Path)
    a=p.parse_args()
    repo=a.repo.resolve();root=a.out.resolve()
    need(not root.is_relative_to(repo) and not root.exists(),"new evidence directory outside tracked checkout")
    root.mkdir(parents=True)
    rc=1
    try:
        head=pins(repo,root,a.accepted,a.test,a.test_tree)
        failed=native_lane(repo,root,head,a.accepted) if a.lane=="native" else node_lane(repo,root,head,a.accepted,a.prior_dir.resolve() if a.prior_dir else None,a.compiler_dir.resolve() if a.compiler_dir else None)
        need(clean(repo),"exact clean checkout after actual scope")
        classification="confirmed_guarded_red" if not failed else "inconclusive"
        dump(root/"summary.json",{"classification":classification,"failedGuards":failed,"lane":a.lane})
        rc=0 if not failed else 1
    except Exception as exc:
        # Full partial raw is still sealed, but never treated as old missing API.
        dump(root/"setup-failure.json",{"class":type(exc).__name__,"message":str(exc)})
        dump(root/"summary.json",{"classification":"inconclusive","failedGuards":["setup_or_unexpected"],"lane":a.lane})
    finally:
        (root/"checkout-status-after.txt").write_bytes(git(repo,"status","--porcelain=v1","--untracked-files=all"))
        manifest(root)
    print(load((root/"summary.json").read_bytes())["classification"])
    sys.exit(rc)

if __name__=="__main__":
    main()
