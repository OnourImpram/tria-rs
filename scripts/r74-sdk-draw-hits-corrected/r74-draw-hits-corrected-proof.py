#!/usr/bin/env python3
"""R74 supplemental corrected proof: never builds or repacks WASM/SDK in the Web lane.

Use alongside (not instead of) the exact existing full fresh Web gate. The
native lane runs four profiles, three tests for both base and assets; all prior platform gates remain.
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

OLD = {'base': '5e122ade9efb7abe5ef9bd2a938e724250654223', 'baseTree': '8d645586dd5270f3a0ac2424be136fc445060fb7', 'head': 'f2ffb3f7de4f346a55b5d91455f78d2bad6cf678', 'test': 'e07e609f5d0769758332790dd75338ede0c32d44', 'testTree': '32a0ee4ea8d6f250cf54d039f27f6b65032ab0e5', 'tree': '45aaf7c5314275c6b9e7a7dc5109c22971c4fb29'}
OLD_MANIFESTS = {'web': (58, 8245, 'da45b7a870f2d033b635dbc8556022a3dda93ff63464e8b03805e8344749de07'), 'native': (54, 8250, '93222e0498c2b0fe3db33994c1a31f979437acdf705f0f1508221854d81ec1b5')}
GUARD = "scripts/verify-r74-draw-hits.py"
FIXTURE = "packages/tria-web/test/r74-draw-hits.test.mjs"
TYPES = "packages/tria-web/test/r74-draw-hits.types.ts"
PINS = {'packages/tria-web/test/r74-draw-hits.test.mjs': (11707, '07bdfab084b9f983a04e7f5e3c8de35e4ae23a7e6335ef3e6988f0b58feeb3b9'), 'packages/tria-web/test/r74-draw-hits.types.ts': (939, '86090c112ede61437c20d66d76a9ede44d13dd9cf6c2a11aa04206085c405837'), 'scripts/verify-r74-draw-hits.py': (13992, '053824623d94fa27661c03eee991c44f8d811dce0c1c55d9edeafddb4fbf440b')}
OLD_INSTALLED = (11807, 'e6f9af17a26d42213536975ed0f1daaab02f0516961775e89f6ba724394b77f4')
INSTALLED = (11744, '6bbd2aaa9e4f5279134a1facabbd9a09e94af2c48fc96ee007726d51bdc0044f')
OLD_RECEIPTS = {'installed': (7031, 'd52d902e41943d279eafa0988e8804069c55e2f1025e99c738bb90fe87e583b5'), 'source-type-Bundler': (584, 'e683633d915adc2753ee139d4e269a87f183ccef76d670b9fe7d05cb6c3e7763'), 'source-type-NodeNext': (584, 'e683633d915adc2753ee139d4e269a87f183ccef76d670b9fe7d05cb6c3e7763'), 'source': (7031, '8391b75d6015bbcf1256493183797f34d332ac6c2a435ebe916403bd6809528c'), 'type-Bundler': (584, 'd3c9a4e622d4954ad93dd45cd5f22a9b21a529e4df53d4e7043c5271520fb906'), 'type-NodeNext': (584, 'd3c9a4e622d4954ad93dd45cd5f22a9b21a529e4df53d4e7043c5271520fb906')}

NORMALIZED_PINS = {'crates/tria-wasm/src/graph.rs': (35278, 'f4c31f5e57c3d9d99fa55735ed25cade53dfb4656bde4c459312cfcd0cee76d5'), 'crates/tria-wasm/src/graph/r74_draw_hits_controls.rs': (9487, '3e59d053dfa78ba3214b84278a9074a3c9f4e3f2c911af80e36ba9e73aa65a10'), 'crates/tria-wasm/src/graph/r74_draw_hits_tests.rs': (4639, '0feae9610d9fc211dd045fdbdde471498e3fa1a6d10f535b91735c91a1dcaa9d'), 'docs/THREEJS_REFERENCE.md': (28818, '02061cc60ffddcc283742db2bc55197024ee3435674559570e45a64ef6fa8353'), 'packages/tria-web/README.md': (81435, '64c33a7c6e0ec7c1e48da24176a7f682f4966e085c972547ba8014419280a951'), 'packages/tria-web/src/engine.ts': (111661, '8619633777557ff08680bb2cb11ffe665bd05efb9bb772d15c7f68277f8eccda'), 'packages/tria-web/src/models.ts': (21541, '45fc1be9271b17f135ab4ce61d922d7ce1c951a517edb01f830ebfe7ab322ac4'), 'packages/tria-web/src/types.ts': (38122, 'fb0852626873c0e40d6e953070798567a90f2bd1fc67c11b2ac57d08f5a4d383'), 'scripts/npm_consumer.py': (105752, 'f74b96b7683179f7d2d8de97195f948aab85976588ffab53fdd7c3c997bc4c73')}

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
    need(head==__import__("os").environ.get("GITHUB_SHA"),"actual provider helper checkout")
    need(git(repo,"show","-s","--format=%H %T %P",source+"^").decode().strip()=="6f15e4dea7ad8d608b6935cd8d6244b173b7b95a f6c869cf549e49465d91a753e2f86c92b12b9f1f "+OLD["test"] and git(repo,"rev-parse",OLD["test"]+"^{tree}").decode().strip()==OLD["testTree"] and git(repo,"rev-parse",OLD["test"]+"^").decode().strip()==OLD["base"],"exact admitted old canonical test ancestry")
    for path,pin in PINS.items():
        b=(repo/path).read_bytes()
        need(exact(b,pin) and b==show(repo,source,path)==show(repo,head,path),"frozen fixture/guard "+path)
    need(len(NORMALIZED_PINS)==9,"exact normalized draw hits product source/fixture pins required")
    for path,pin in NORMALIZED_PINS.items():
        b=(repo/path).read_bytes()
        need(exact(b,pin) and b==show(repo,source,path)==show(repo,head,path),"exact current normalized product/fixture "+path)
    dump(root/"source-pin.json",{"helper":head,"helperTree":ht,"source":source,"sourceTree":tree,
                                "fixtures":{p:meta((repo/p).read_bytes()) for p in {**PINS,**NORMALIZED_PINS}}})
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
    need(exact(pin,(1334, 'f7fe3b236e4554f09bf122e2e23a57bb05813734633c75ba39fb3975c41d4f30')),"actual old source pin")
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
        d=g["native_compile"](raw,err,rc)
    elif kind=="native-host":
        d=g["native_host"](raw,err,rc,mode)
    else:
        need(not err,"unexpected stderr "+name)
        d=g["node"](raw,rc,mode,prior) if kind=="node" else g["types"](raw,rc,mode)
    d.update(exitSha256=sha(ex),stderrBytes=len(err),stderrSha256=sha(err))
    return d
def prior_receipt(old,root,g,name,kind,mode="red"):
    d=guard_receipt(old,name,g,kind,mode)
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
            mode="green"
            healthy=prior_receipt(old,root,g,prefix+"-healthy","native-host","red")
            argv=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
            if feature=="assets":argv+=["--features","assets"]
            if profile=="release":argv+=["--release"]
            capture(root,prefix,argv+["r74_draw_hits","--","--show-output","--test-threads=1"],repo)
            try:
                d=guard_receipt(root,prefix,g,"native-host",mode)
                need(d["passed"]==3 and all(m in d["markers"] for m in healthy["markers"]),"corrected exact old positive marker")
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
    need(len(chunks)==1,"one actual installed R74 TAP block")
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
    for resolution in ("Bundler","NodeNext"):
        prior_receipt(old,root,g,"type-"+resolution,"types")
        prior_receipt(old,root,g,"source-type-"+resolution,"types")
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
    i=g["node"](raw,0,"green",prior_i)
    dump(root/"installed.receipt.json",i)
    need(d["controls"]==i["controls"] and d["witnesses"]==i["witnesses"],"exact current source and installed cases")
    original=(repo/FIXTURE).read_bytes()
    replacements=((b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
      (b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
      (b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
      (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),(b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'))
    # Canonical export route is intentionally distinct from the old relative route.
    adapted=original
    for src,dst in replacements:
        need(adapted.count(src)==1 and adapted.count(dst)==0,"exact canonical literal route")
        adapted=adapted.replace(src,dst)
    inverse=adapted
    for src,dst in reversed(replacements):
        need(inverse.count(dst)==1,"unique inverse")
        inverse=inverse.replace(dst,src)
    need(inverse==original and exact(adapted,INSTALLED),"exact frozen canonical export-specifier route")
    w=r["orderedDrawHitsWitness"]
    want={"sourceFixtureSha256":PINS[FIXTURE][1],"installedFixtureSha256":INSTALLED[1],
          "literalReplacements":6,"inverseExact":True,"tests":6,"cases":i["witnesses"],
          "nearestPerRetainedDraw":True,"orderedDistanceThenDraw":True,"explicitRetainedDrawLimit":True,
          "ownedSnapshot":True,"noRenderQuery":True,"invalidJsRawCalls":0,"disposedRawCalls":0,
          "types":{"fixtureSha256":PINS[TYPES][1],"resolutions":["Bundler","NodeNext"]}}
    need(canonical(w)==canonical(want),"exact corrected canonical installed witness and both strict resolution receipts")
    for resolution in ("Bundler","NodeNext"):
        need(whole.splitlines().count(("Packed strict declarations passed: "+resolution).encode())==1,"actual strict type mode")
    need(any(line.startswith(b"Verified packed consumer: ") for line in whole.splitlines()),"actual successful canonical package summary")
    import tempfile
    compiler=repo/"packages/tria-web/node_modules/typescript/bin/tsc"
    cr,cv,ce=capture(root,"typescript-version",["node",compiler,"--version"],repo)
    need(cr==0 and cv==b"Version 6.0.2\n" and not ce,"actual source TS compiler")
    source_types={}
    with tempfile.TemporaryDirectory(prefix="r74-draw-hits-source-types-") as tmp:
        for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            cfg={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":res,
                "strict":True,"skipLibCheck":False,"noEmit":True,"types":[],"lib":["ES2022","DOM"],
                "allowImportingTsExtensions":True,"paths":{"@tria-rs/web":[str(repo/"packages/tria-web/src/index.ts")],
                "@tria-rs/web/gpu":[str(repo/"packages/tria-web/src/gpu.ts")]}},
                "files":[str(repo/TYPES)]}
            p=Path(tmp)/(res+".json")
            dump(p,cfg);(root/("source-types-"+res+".json")).write_bytes(p.read_bytes())
            name="source-types-"+res
            capture(root,name,["node",compiler,"--project",p,"--pretty","false"],repo)
            source_types[res]=guard_receipt(root,name,g,"types","green")
            dump(root/(name+".receipt.json"),source_types[res])
    dump(root/"draw-hits-join.json",{"source":d,"installed":i,"currentCanonicalWitness":w,
        "priorExactControls":True,"allSixCases":True,"strictModes":["Bundler","NodeNext"],
        "strictSource":source_types})

def manifest(root):
    files={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe evidence path")
        if p.is_dir():continue
        need(p.is_file() and p.name!="manifest.json","evidence member")
        files[p.relative_to(root).as_posix()]=meta(p.read_bytes())
    dump(root/"manifest.json",{"files":files,"scope":"R74 supplemental corrected proof; complete or partial actual"})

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
