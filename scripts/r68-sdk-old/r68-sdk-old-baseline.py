#!/usr/bin/env python3
"""R68 prospective old SDK witness runner, helper-only. Raw negative is never success absent its exact guard."""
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

BASE_TREE = "be664522efa33ff16afde0b61bfc7d49a16d279e"
FINAL_CANDIDATE = "ba9c6a2fa276a18fee07dd7a117e8557435938bf"
PACKAGE = "packages/tria-web/"
RUNTIME_PATH = PACKAGE + "test/r68-texture-colorspace.test.mjs"
TYPE_PATH = PACKAGE + "test/r68-texture-colorspace.types.ts"
NATIVE_PATH = "crates/tria-wasm/src/textures.rs"
GUARD = "scripts/verify-r68-texture-colorspace.py"
PINS = {
    "crates/tria-wasm/src/textures.rs": (15912,"1c74874e547b3374e108d1a31addcc8a76ac34cf75ab7a3229ec69874ff80c32"),
    "crates/tria-wasm/src/textures/r68_colorspace_controls.rs": (4895,"bb88f9855251f5ddce14c114e581f0444cc403aaf62573da22f38ea7253b53f1"),
    "crates/tria-wasm/src/textures/r68_colorspace_tests.rs": (8308,"a5f8f559d2c16412d66f16173be5262563e54f676e39f829bdd8e7de88dd6aee"),
    "packages/tria-web/test/r68-texture-colorspace.test.mjs": (22316,"4d5cd0e65396b93d824e380083f27eb0bca13a0c4356aabb6cc9e6c715f6d0ba"),
    "packages/tria-web/test/r68-texture-colorspace.types.ts": (975,"9461a9fcadd2d37c2eb1adf2790ff84a0e85ae5419532e33f7bf3b82b6ef363e"),
    "scripts/verify-r68-texture-colorspace.py": (17997,"87ef4103047783c9dca6fa515a339dcfe18016dbaf22065175e5c5bc07288a33"),
}
PRE_TEXTURES = (15830,"1fb6e29671e1dfa198a4a729c78b9e7c95965eaad1ed85355461ab12b5fec7ee")
# The only checkout-local projection, solely for the healthy native control.
REMOVAL = b"#[cfg(test)]\nmod r68_colorspace_tests;\n"
TAR_PATH = "dist/r67-combined-fresh-web/npm/tria-rs-web-1.0.0.tgz"
REPORT_PATH = "dist/r67-combined-fresh-web/npm/web-package-report.json"
EMISSION_PATH = "dist/r67-combined-fresh-web/sdk-emission.json"
TAR = (2737586,"6e91bea2015556a7add610b400c802b13d43ce3dfb0d1e7f52782be019ff4221")
REPORT = (221539,"4eadb8d9a24e6700640a31bb95bbc949d73328cf0157b85a8f0c88bd704e5f73")
EMISSION = (3846,"fdd45f032c62a4d535cf9c23c6bd85035cb5dece6270e48de4147317f148f004")
BINDING = (31120,"6a41c859a1598596758554fc42866d891f85a79072535bcb76b35f4247fc68d5")
STAMP = (26656,"300865d30b4b0246461c55fbdbb29c88aba07ac167f4064e0a28a05f504dc288")
INVENTORY = "4e4260daec890ac67d59fc296b4fc9ae1e0d381af3079dc21229a3ee26ee754a"
UNPACKED = 8458705
REPLACEMENTS = (
    (b'"../src/index.ts"',b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
    (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
    (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),
    (b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
)
INSTALLED_FIXTURE = (22351,"59406f982c45e1225f78ef709e606cecfaa5f7a09a1a56022e618f46c30dbee9")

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
    need(exact(old,PRE_TEXTURES),"unchanged accepted SDK native source")
    original=(repo/NATIVE_PATH).read_bytes()
    insertion=b"\n#[cfg(test)]\nmod r68_colorspace_controls;\n#[cfg(test)]\nmod r68_colorspace_tests;\n"
    need(original.count(insertion)==1 and original.replace(insertion,b"",1)==old,"no product mutation in SDK texture module")
    for path in PINS.keys()-{NATIVE_PATH}:
        need(path not in git(repo,"ls-tree","-r","--name-only",base).decode().splitlines(),"new test-only file collided "+path)
    dump(root/"source-pin.json",{"head":head,"tree":tree,"test":test,"testTree":test_tree,"base":base,"baseTree":BASE_TREE,"files":files})
    (root/"checkout.txt").write_bytes(git(repo,"log","-3","--format=%H %T %P"))
    (root/"test-only-delta.txt").write_bytes(git(repo,"diff","--name-status",base,test))
    (root/"helper-delta.txt").write_bytes(git(repo,"diff","--name-status",test,head))
    return head

def native_lane(repo,root):
    failed=[]
    rustc=capture(root,"rustc",["rustc","-vV"],repo)
    cargo=capture(root,"cargo",["cargo","--version"],repo)
    need(rustc[0]==cargo[0]==0 and rustc[1].startswith(b"rustc 1.101.0 ") and b"host: x86_64-unknown-linux-gnu\n" in rustc[1] and cargo[1].startswith(b"cargo 1.101.0 "),"exact native toolchain")
    path=repo/NATIVE_PATH;original=path.read_bytes()
    need(original.count(REMOVAL)==1,"one exact desired module declaration")
    at=original.index(REMOVAL);control=original[:at]+original[at+len(REMOVAL):]
    need(control[:at]+REMOVAL+control[at:]==original,"native control exact inverse")
    dump(root/"native-control-projection.json",{"originalSha256":sha(original),"controlOnlySha256":sha(control),"removedLiteral":REMOVAL.decode(),"inverseExact":True})
    for feature in ("base","assets"):
        for profile in ("debug","release"):
            name="native-"+feature+"-"+profile
            args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
            if feature=="assets":args+=["--features","assets"]
            if profile=="release":args+=["--release"]
            need(path.read_bytes()==original,"prior complete test source must be restored")
            capture(root,name+"-compile",args+["--no-run","--message-format=json"],repo)
            if not guard(root,repo,name+"-compile","native-compile"):failed.append(name+"-compile")
            # Keep independent native positive even if target compile was invalid.
            try:
                path.write_bytes(control)
                need(path.read_bytes()==control,"control-only declaration projection")
                capture(root,name+"-healthy",args+["textures::r68_colorspace_controls::r68_texture_colorspace_legacy_controls","--","--exact","--show-output","--test-threads=1"],repo)
                if not guard(root,repo,name+"-healthy","native-host"):failed.append(name+"-healthy")
            finally:
                path.write_bytes(original)
            need(path.read_bytes()==original and clean(repo),"source restoration and clean exact checkout")
    return failed

def archive_members(archive,report):
    need(exact(archive,TAR) and exact(report,REPORT),"accepted prior R67 original canonical tar/report")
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
    need(exact(emission,EMISSION),"same actual prior pinned TypeScript emission report")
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
    # The R68 additional cfg(test) paths intentionally change the full Web
    # closure, but the executable old modules are byte-exact accepted R67.
    old=load(files["wasm/BUILD_BINDING.json"])
    need(old["mode"]=="fresh_build" and len(old["inputs"]["files"])==252 and len(old["outputs"])==11,"accepted fresh only")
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

def node_lane(repo,root,head,base,prior):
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
    (root/"r68-texture-colorspace.types.ts").write_bytes(types)
    dump(root/"adapter.json",{"archiveSha256":TAR[1],"sourceSha256":sha(original),"installedSha256":sha(installed),"inverseExact":True,"literalReplacements":6})
    node=capture(root,"node-version",["node","--version"],repo)
    npm=capture(root,"npm-version",["npm","--version"],repo)
    need(node[0]==npm[0]==0 and node[1]==b"v24.22.3\n" and npm[1]==b"11.19.1\n" and node[2]==npm[2]==b"","pinned actual Node/npm")
    # One existing pinned TypeScript installation in separate temp dir. No
    # native/wasm build, no emitted source rebuild or repack.
    with tempfile.TemporaryDirectory(prefix="r68-ts-compiler-") as tmp:
        compiler=Path(tmp)
        for n in ("package.json","package-lock.json"):
            b=direct(repo,base,PACKAGE+n)
            need(b==direct(repo,head,PACKAGE+n)==(repo/(PACKAGE+n)).read_bytes(),"pinned compiler lock and package")
            (compiler/n).write_bytes(b)
        rc,_,_=capture(root,"npm-ci",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],compiler)
        need(rc==0,"pinned compiler setup failed")
        tsc=compiler/"node_modules/typescript/bin/tsc"
        tsver=capture(root,"typescript-version",["node",tsc,"--version"],compiler)
        need(tsver[0]==0 and tsver[1]==b"Version 6.0.2\n" and not tsver[2],"pinned actual TypeScript")
        dump(root/"toolchain.json",{"node":"v24.22.3","npm":"11.19.1","typescript":"6.0.2","archiveSha256":TAR[1],"reportSha256":REPORT[1],"emissionSha256":EMISSION[1]})
        with tempfile.TemporaryDirectory(prefix="r68-real-installed-") as tmp:
            consumer=Path(tmp)
            (consumer/"package.json").write_text('{"private":true,"type":"module"}\n')
            rc,stdout,stderr=capture(root,"npm-offline",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",tar.resolve()],consumer)
            need(rc==0 and not stderr and re.search(rb"added 1 package",stdout),"actual offline one-package install")
            package=consumer/"node_modules/@tria-rs/web"
            before=inventory(package)
            need(before==rows and all((package/n).read_bytes()==b for n,b in files.items()),"actual all70 before exact canonical bytes")
            dump(root/"installed-before.json",before)
            fixture=consumer/"r68-texture-colorspace.test.mjs"
            fixture.write_bytes(installed)
            (consumer/"r68-texture-colorspace.types.ts").write_bytes(types)
            capture(root,"source",["node","--test","--test-reporter=tap",repo/RUNTIME_PATH],repo)
            if not guard(root,repo,"source","node"):failed.append("source")
            capture(root,"installed",["node","--test","--test-reporter=tap",fixture.name],consumer)
            if not guard(root,repo,"installed","node"):failed.append("installed")
            if not any(n in failed for n in ("source","installed")):
                a=load((root/"source.receipt.json").read_bytes());b=load((root/"installed.receipt.json").read_bytes())
                need(a["controls"]==b["controls"] and a["witnesses"]==b["witnesses"],"actual source / installed old witness exact")
            for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
                name="type-"+resolution
                cfg={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,"lib":["ES2022","DOM"],"strict":True,"skipLibCheck":False,"noEmit":True,"types":[]},"files":["r68-texture-colorspace.types.ts"]}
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
    dump(root/"manifest.json",{"scope":"complete or partial actual R68 test-only old SDK baseline","files":files})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",required=True,type=Path)
    p.add_argument("--lane",required=True,choices=("native","node"))
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--accepted",required=True)
    p.add_argument("--test",required=True)
    p.add_argument("--test-tree",required=True)
    p.add_argument("--prior-dir",type=Path)
    a=p.parse_args()
    repo=a.repo.resolve();root=a.out.resolve()
    need(not root.is_relative_to(repo) and not root.exists(),"new evidence directory outside tracked checkout")
    root.mkdir(parents=True)
    rc=1
    try:
        head=pins(repo,root,a.accepted,a.test,a.test_tree)
        failed=native_lane(repo,root) if a.lane=="native" else node_lane(repo,root,head,a.accepted,a.prior_dir.resolve() if a.prior_dir else None)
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
