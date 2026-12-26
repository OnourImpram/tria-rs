#!/usr/bin/env python3
"""R68 supplemental corrected proof: never builds or repacks WASM/SDK in the Web lane.

Use alongside (not instead of) the exact existing full fresh Web gate. The
native lane runs four focused host tests; all prior platform gates remain.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile

OLD = {
    "head": "aa6ab868b1c416982986da29fef7ef0f846e6265",
    "tree": "d788ddc32e9098b2c7ccef34942b42963c6aeb62",
    "test": "388ba9a22aeec200aa1685ce564ce48028dfb9fc",
    "testTree": "17a09126d4a7767258866200c02777c3e5dec0f0",
    "base": "ad845e7d3c6435d3fa74d65a88683f8d4a88ab49",
    "baseTree": "be664522efa33ff16afde0b61bfc7d49a16d279e",
}
OLD_MANIFESTS = {
    "native": (87, 13465, "15580b5e1a717af33a4d02ed2e51e9cc890e7fa934de3118594be1e415985305"),
    "web": (74, 10441, "438da890495e94c4e160078cae937ebadc63800917d6bd5b96d5284215dc9168"),
}
GUARD = "scripts/verify-r68-texture-colorspace.py"
FIXTURE = "packages/tria-web/test/r68-texture-colorspace.test.mjs"
TYPES = "packages/tria-web/test/r68-texture-colorspace.types.ts"
PINS = {
    GUARD: (17997, "87ef4103047783c9dca6fa515a339dcfe18016dbaf22065175e5c5bc07288a33"),
    FIXTURE: (22316, "4d5cd0e65396b93d824e380083f27eb0bca13a0c4356aabb6cc9e6c715f6d0ba"),
    TYPES: (975, "9461a9fcadd2d37c2eb1adf2790ff84a0e85ae5419532e33f7bf3b82b6ef363e"),
}
INSTALLED = (22351, "59406f982c45e1225f78ef709e606cecfaa5f7a09a1a56022e618f46c30dbee9")
OLD_RECEIPTS = {
    "source": (37034, "46f7bf723dc2556dfcedcf86216cc0c747c8fcdfd2a4741363358968996d6231"),
    "installed": (37034, "65938f69f4288c1116b29c3d8a7bf622cee7695c1261966847a8b548a3fae971"),
}

def need(ok, msg):
    if not ok:
        raise ValueError(msg)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def meta(b):
    return {"bytes":len(b), "sha256":sha(b)}
def exact(b, pair):
    return (len(b),sha(b))==tuple(pair)
def uniq(pairs):
    d={}
    for k,v in pairs:
        need(k not in d,"duplicate JSON key "+k)
        d[k]=v
    return d
def load(b):
    return json.loads(b,object_pairs_hook=uniq)
def canonical(v):
    return (json.dumps(v,indent=2,sort_keys=True)+"\n").encode()
def dump(p,v):
    p.write_bytes(canonical(v))
def git(repo,*args):
    return subprocess.check_output(["git","-C",str(repo),*args])
def show(repo,commit,p):
    return git(repo,"show",commit+":"+p)

def lineage(repo, source, tree, root):
    head,ht,parent,pt=git(repo,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}").decode().splitlines()
    need(parent==source and pt==tree and re.fullmatch(r"[a-f0-9]{40}",source) and re.fullmatch(r"[a-f0-9]{40}",tree),"exact helper direct normalized parent")
    for path,pin in PINS.items():
        b=(repo/path).read_bytes()
        need(exact(b,pin) and b==show(repo,source,path)==show(repo,head,path),"frozen fixture/guard "+path)
    for path in ("crates/tria-wasm/src/textures.rs","crates/tria-wasm/src/textures/r68_colorspace_tests.rs",
                 "crates/tria-wasm/src/textures/r68_colorspace_controls.rs","packages/tria-web/src/engine.ts","scripts/npm_consumer.py"):
        b=(repo/path).read_bytes()
        need(b==show(repo,source,path)==show(repo,head,path),"exact current product/normalized fixture "+path)
    dump(root/"source-pin.json",{"helper":head,"helperTree":ht,"source":source,"sourceTree":tree,
                                "fixtures":{p:meta((repo/p).read_bytes()) for p in PINS}})
    return head

def old_proof(folder,lane,root):
    count,size,digest=OLD_MANIFESTS[lane]
    raw=(folder/"manifest.json").read_bytes()
    need(exact(raw,(size,digest)),"actual old manifest pin")
    m=load(raw)
    actual={}
    for p in sorted(folder.rglob("*")):
        need(not p.is_symlink(),"unsafe old path")
        if p.is_dir():continue
        need(p.is_file(),"unsafe old member")
        if p==folder/"manifest.json":continue
        actual[p.relative_to(folder).as_posix()]=meta(p.read_bytes())
    need(len(actual)==count and actual==m["files"],"complete immutable old manifest")
    pin=(folder/"source-pin.json").read_bytes()
    need(exact(pin,(1453,"50426cf0e0e6c05f7b66fab083bea4b74107372bc0cdd60b93810aa2d6a171c2")),"actual old source pin")
    obj=load(pin)
    need(all(obj[k]==v for k,v in OLD.items()),"actual old lineage")
    need((folder/"checkout-status-after.txt").read_bytes()==b"","old checkout restored")
    need(load((folder/"summary.json").read_bytes())=={"classification":"confirmed_guarded_red","failedGuards":[],"lane":"node" if lane=="web" else "native"},"admitted old scope")
    (root/"old-manifest.json").write_bytes(raw)
    (root/"old-source-pin.json").write_bytes(pin)

def capture(root,name,argv,cwd):
    command=[str(x) for x in argv]
    try:
        p=subprocess.run(command,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
        rc,out,err=p.returncode,p.stdout,p.stderr
    except OSError as e:
        rc,out,err=127,b"",str(e).encode()
    (root/(name+".stdout")).write_bytes(out)
    (root/(name+".stderr")).write_bytes(err)
    (root/(name+".exit")).write_text(str(rc)+"\n")
    dump(root/(name+".command.json"),{"argv":command,"cwd":str(cwd),"exit":rc})
    return rc,out,err
def guard_receipt(f,name,g,kind,mode,prior=None):
    raw=(f/(name+".stdout")).read_bytes()
    err=(f/(name+".stderr")).read_bytes()
    ex=(f/(name+".exit")).read_bytes()
    need(re.fullmatch(rb"(?:0|1|2|101)\n",ex) is not None,"exact exit "+name)
    rc=int(ex)
    if kind=="native-compile":
        d=g["classify_native_compile"](raw,err,rc)
    elif kind=="native-host":
        d=g["classify_native_host"](raw,err,rc,mode)
    else:
        need(not err,"unexpected stderr "+name)
        d=g["classify_node"](raw,rc,mode,prior) if kind=="node" else g["classify_types"](raw,rc,mode)
    d.update(exitSha256=sha(ex),stderrBytes=len(err),stderrSha256=sha(err))
    return d
def prior_receipt(old,root,g,name,kind):
    d=guard_receipt(old,name,g,kind,"red")
    raw=(old/(name+".receipt.json")).read_bytes()
    need(canonical(d)==raw,"independent actual old guard replay "+name)
    if name in OLD_RECEIPTS:need(exact(raw,OLD_RECEIPTS[name]),"exact old node receipt")
    (root/("old-"+name+".receipt.json")).write_bytes(raw)
    return d
def native(repo,root,old,g):
    for tool,cmd in (("rustc",["rustc","-vV"]),("cargo",["cargo","--version"])):
        rc,b,e=capture(root,tool,cmd,repo)
        need(rc==0 and not e and b.startswith((tool+" 1.101.0 ").encode()),"pinned native tool")
    failed=[]
    for feature in ("base","assets"):
        for profile in ("debug","release"):
            prefix="native-"+feature+"-"+profile
            prior_receipt(old,root,g,prefix+"-compile","native-compile")
            healthy=prior_receipt(old,root,g,prefix+"-healthy","native-host")
            argv=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
            if feature=="assets":argv+=["--features","assets"]
            if profile=="release":argv+=["--release"]
            argv+=["textures::r68_colorspace","--","--show-output","--test-threads=1"]
            capture(root,prefix,argv,repo)
            try:
                d=guard_receipt(root,prefix,g,"native-host","green")
                need(d["passed"]==4 and all(m in d["markers"] for m in healthy["markers"]),"corrected exact old positive marker")
                dump(root/(prefix+".receipt.json"),d)
            except (ValueError,KeyError,TypeError) as e:
                failed.append({"scope":prefix,"error":str(e)})
    need(not failed,"native corrected failures "+str(failed))
    need(not git(repo,"status","--porcelain","--untracked-files=all"),"exact source remains clean")

def extract_tap(raw,marker):
    lines=raw.splitlines(keepends=True)
    starts=[i for i,line in enumerate(lines) if line==b"TAP version 13\n"]
    chunks=[]
    for i in starts:
        end=next((j for j in range(i+1,len(lines)) if lines[j]==b"TAP version 13\n"),len(lines))
        block=lines[i:end]
        if not any(x.startswith(marker) for x in block):continue
        finishes=[j for j,x in enumerate(block) if re.fullmatch(rb"# duration_ms [0-9]+(?:\.[0-9]+)?\n",x)]
        need(len(finishes)==1,"single actual TAP terminal summary")
        need(not any(x.startswith(marker) for x in block[finishes[0]+1:]),"marker outside actual TAP summary")
        chunks.append(b"".join(block[:finishes[0]+1]))
    need(len(chunks)==1,"one actual installed R68 TAP block")
    return chunks[0]
def package(repo,source,root,archive,report):
    ar=archive.read_bytes();rp=report.read_bytes();r=load(rp)
    need(r["archiveBytes"]==len(ar) and r["archiveSha256"]==sha(ar),"actual current canonical archive")
    files={}
    with tarfile.open(fileobj=io.BytesIO(ar),mode="r:gz") as tar:
        for member in tar:
            p=PurePosixPath(member.name)
            need(member.isfile() and member.name.startswith("package/") and not p.is_absolute() and "\\" not in member.name,"regular safe package path")
            n=member.name.removeprefix("package/")
            need(n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"unique safe package member")
            b=tar.extractfile(member).read()
            need(len(b)==member.size,"actual archive content")
            files[n]=b
    need(len(files)==len(set(n.casefold() for n in files))==70,"current exact70 package")
    rows=[{"path":n,**meta(b)} for n,b in sorted(files.items())]
    need(rows==r["files"] and sum(len(b) for b in files.values())==r["unpackedBytes"],"all70 current package report")
    b=load(files["wasm/BUILD_BINDING.json"]);st=files["wasm/SOURCES.sha256"]
    need(b["mode"]=="fresh_build" and len(b["outputs"])==11,"actual freshly built both native modules")
    inputs=b["inputs"]["files"];outputs=b["outputs"]
    need(all(sha(show(repo,source,p))==d and sha((repo/p).read_bytes())==d for p,d in inputs.items()),"all bound inputs exact direct product source")
    need(all(sha((repo/p).read_bytes())==d for p,d in outputs.items()),"all actual bound outputs")
    need(st=="".join(f"{d}  {p}\n" for p,d in sorted({**inputs,**outputs}.items())).encode(),"exact fresh input/output stamp")
    tracked={n:v for n,v in files.items() if not n.startswith("dist/")}
    need(len(tracked)==40 and len(files)-len(tracked)==30,"retained tracked/emitted package scope")
    need(all((repo/"packages/tria-web"/n).read_bytes()==v for n,v in tracked.items()),"actual current tracked package bytes")
    dump(root/"package-pin.json",{"archive":meta(ar),"report":meta(rp),"members":70,"boundInputs":len(inputs),
                                  "boundOutputs":len(outputs),"stampRows":len(inputs)+len(outputs)})
    return r
def web(repo,source,root,old,g,consumer_log,consumer_exit,archive,report):
    r=package(repo,source,root,archive,report)
    prior_s=prior_receipt(old,root,g,"source","node")
    prior_i=prior_receipt(old,root,g,"installed","node")
    for resolution in ("Bundler","NodeNext"):prior_receipt(old,root,g,"type-"+resolution,"types")
    need(prior_s["controls"]==prior_i["controls"] and prior_s["witnesses"]==prior_i["witnesses"],"exact actual old source/installed")
    n,version,e=capture(root,"node-version",["node","--version"],repo)
    need(n==0 and version==b"v24.22.3\n" and not e,"exact fresh Node")
    capture(root,"source",["node","--test","--test-reporter=tap",repo/FIXTURE],repo)
    d=guard_receipt(root,"source",g,"node","green",prior_s)
    dump(root/"source.receipt.json",d)
    whole=consumer_log.read_bytes()
    ex=consumer_exit.read_bytes()
    need(ex==b"0\n","actual enclosing canonical installed consumer command exit")
    raw=extract_tap(whole,g["MARKER"].encode())
    # The canonical runner merges child stderr and requires child RC0 via
    # result.check_returncode(). Preserve the actual merged TAP slice and
    # outer process status; do not fabricate a separate child stderr/exit.
    (root/"installed.stdout").write_bytes(raw)
    (root/"canonical-consumer.exit").write_bytes(ex)
    dump(root/"installed-origin.json",{"kind":"exact merged TAP stdout slice from successful canonical installed consumer",
                                      "childExitDerivedFromCanonicalCheck":0,"separateChildStderr":False,
                                      "consumerExit":meta(ex),"consumerLog":meta(whole),"raw":meta(raw)})
    i=g["classify_node"](raw,0,"green",prior_i)
    dump(root/"installed.receipt.json",i)
    need(d["controls"]==i["controls"] and d["witnesses"]==i["witnesses"],"exact current source and installed cases")
    w=r["textureColorSpaceWitness"]
    want={"sourceFixtureSha256":PINS[FIXTURE][1],"installedFixtureSha256":INSTALLED[1],"literalReplacements":6,
          "inverseExact":True,"tests":8,"cases":i["witnesses"],"decodedLevelZeroReinterpretation":True,
          "sameTextureId":True,"preservesImportedSamplingView":True,"dataSlotAdmission":True,"noColorConversion":True,
          "invalidJsRawCalls":0,"disposedRawCalls":0,
          "types":{"fixtureSha256":PINS[TYPES][1],"resolutions":["Bundler","NodeNext"]}}
    need(canonical(w)==canonical(want),"exact corrected canonical installed witness and both strict resolution receipts")
    for resolution in ("Bundler","NodeNext"):
        need(whole.splitlines().count(("Packed strict declarations passed: "+resolution).encode())==1,"actual strict type mode")
    need(any(line.startswith(b"Verified packed consumer: ") for line in whole.splitlines()),"actual successful canonical package summary")
    dump(root/"texture-colorspace-join.json",{"source":d,"installed":i,"currentCanonicalWitness":w,
                                             "priorExactControls":True,"allEightCases":True,"strictModes":["Bundler","NodeNext"]})

def manifest(root):
    files={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe evidence path")
        if p.is_dir():continue
        need(p.is_file() and p.name!="manifest.json","evidence member")
        files[p.relative_to(root).as_posix()]=meta(p.read_bytes())
    dump(root/"manifest.json",{"files":files,"scope":"R68 supplemental corrected proof; complete or partial actual"})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","old-proof","out"):p.add_argument("--"+n,required=True,type=Path)
    p.add_argument("--source",required=True);p.add_argument("--source-tree",required=True)
    p.add_argument("--lane",choices=("native","web"),required=True)
    p.add_argument("--consumer-log",type=Path);p.add_argument("--consumer-exit",type=Path)
    p.add_argument("--archive",type=Path);p.add_argument("--report",type=Path)
    a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();old=a.old_proof.resolve()
    need(not out.exists() and not out.is_relative_to(repo),"new evidence directory outside tracked checkout")
    out.mkdir(parents=True)
    rc=1
    try:
        lineage(repo,a.source,a.source_tree,out)
        old_proof(old,a.lane,out)
        g={};exec(compile((repo/GUARD).read_bytes(),GUARD,"exec"),g)
        if a.lane=="native":native(repo,out,old,g)
        else:
            need(all((a.consumer_log,a.consumer_exit,a.archive,a.report)),"canonical consumer actual inputs")
            web(repo,a.source,out,old,g,a.consumer_log.resolve(),a.consumer_exit.resolve(),a.archive.resolve(),a.report.resolve())
        dump(out/"summary.json",{"classification":"no_gap_observed","lane":a.lane})
        rc=0
    except Exception as e:
        dump(out/"summary.json",{"classification":"inconclusive","lane":a.lane,"type":type(e).__name__,"error":str(e)})
    finally:manifest(out)
    print(load((out/"summary.json").read_bytes())["classification"])
    sys.exit(rc)

if __name__=="__main__":main()
