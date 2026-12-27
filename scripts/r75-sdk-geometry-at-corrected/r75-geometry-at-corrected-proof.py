#!/usr/bin/env python3
"""R75 supplemental corrected static geometry attachment proof.

Native runs four actual base/assets x debug/release profiles. Web reuses
the one existing fresh both-WASM build, source suite and canonical installed
package. No second Web build, compiler install or pack.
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

OLD = {'head': '6ff978a81385a4e1d5adfa65f900946e9cbe7d38', 'tree': '822d4bde8c142dfef8fbe57bbd483e0ac2d1296a', 'test': '828ec12e9111a02294f862fdd2b588690f340864', 'testTree': '720f9fafdea06aac35d14022f833a8549c42addb', 'base': 'a36f07a7518b4dc631627225895ff6f54f23f13c', 'baseTree': '7b8f113a5c4f366cd998b1acbb37eab0e4617496'}
OLD_MANIFESTS = {'native': (55, 8402, 'a72a8d55e77be2f26f8f57d8d1221c7a1bcfd30d2939bdcb1f331a0bdae196cc'), 'web': (58, 8247, 'b8cd87b8e38c62882261bdedb45cf890552af78f800fa28d17566928e142630e')}
OLD_SOURCE_PIN = (1344,"44ee18a554e66c0c2cda7d84c7f9de98d65780d00606f59d681154f9bdd96ea5")
OLD_RECEIPTS = {'native-assets-debug-compile': (657, '962b0f9a1adf6a5fb6eed06a81a123ca116e82396eb6809c2c86b84e190d2efe'), 'native-assets-debug-healthy': (664, '74054557d786956687111f2d985c2badf49ad8729cc77e0b5e29a031d76b2074'), 'native-assets-release-compile': (657, 'd451da1fa91bf541128714cbeedd216334e85b3bbe8ece27b6fe8a1db9d20c18'), 'native-assets-release-healthy': (664, '2c174ba0098260c87bbbcf1980ce14a3762ff15fc96a3b8601613f844124ae32'), 'native-base-debug-compile': (658, '12066c024ebc1d3610b4ad01a9fd2bb4e530f78f3ce9acf7ada2c7e38fce47d9'), 'native-base-debug-healthy': (664, '22b0e148a6b9b74ea023c65586ae79c26fd5996b4698b8e8eb736eafc3d4f5c0'), 'native-base-release-compile': (658, '3fef1bbb3df148623870fe175299d65f4333b322ee4d24099dfa9f25ee218b2b'), 'native-base-release-healthy': (664, '33118b3422f68e5d06524aa273362daa83674afbabdbf55634b35cb921e6dc73'), 'installed': (9387, '5999354ba0cc0fffc3b9277d9b08d9c219adba07e0bbb3ae1901d75e70925391'), 'source-type-Bundler': (586, 'be66b7eff0ef21033df2f9be32801cad1d903fdedbb894cdbf67afb5af010b4e'), 'source-type-NodeNext': (586, 'be66b7eff0ef21033df2f9be32801cad1d903fdedbb894cdbf67afb5af010b4e'), 'source': (9387, 'ae65ebabb74399ae2f871297be11a685f808e44ba2989cdc28a980e13082c0a2'), 'type-Bundler': (586, '89cac4517b4263e88e4cf6fe6b41609b91fd449d0842c3829b50b7038305f89a'), 'type-NodeNext': (586, '89cac4517b4263e88e4cf6fe6b41609b91fd449d0842c3829b50b7038305f89a')}
GUARD = "scripts/verify-r75-geometry-at.py"
FIXTURE = "packages/tria-web/test/r75-geometry-at.test.mjs"
TYPES = "packages/tria-web/test/r75-geometry-at.types.ts"
PINS = {'packages/tria-web/test/r75-geometry-at.test.mjs': (14669, '1cf192a6616d059376cc473e38f2832914172b37f7154745c536356cd6953b6e'), 'packages/tria-web/test/r75-geometry-at.types.ts': (655, 'b3e115ac536bb4775bc812589d64b5a0bec26b086bf8385d30a3173c96e57809'), 'scripts/verify-r75-geometry-at.py': (14519, '3040d9f2ea731a2f88fbb30eb0e16edd0fc9290ed20c2c930255a55b998b7e18')}
INSTALLED = (14706,"8d54cbae7ef5950f684bdbcf812994dbbf7d018b661abd4e519ea28512084ded")
# Root binds these exact current source pins after actual formatter and all owner patches.
NORMALIZED_PINS = {'crates/tria-wasm/src/graph.rs': (38361, 'f258a609e31a9efe46075e6c2dc5e65c422a19723f318ccef9b77e477d5a01fd'), 'crates/tria-wasm/src/graph/r75_geometry_at_controls.rs': (7724, '4a6df6e0d2a76923ef5566a24581be5622e4637598e8b70f53d65b11d666016a'), 'crates/tria-wasm/src/graph/r75_geometry_at_tests.rs': (8137, '416a78ffb6bd53c252bbfa9c76d44d0d5d30cbeaee68e985f8ba4e21cc128796'), 'docs/THREEJS_REFERENCE.md': (30281, '496a08e4361a06385357c5b6e8ee1ca09cf898e61c904617a2fce583075f291f'), 'packages/tria-web/README.md': (83525, 'b884e41dbdd5baee98fb916bf83fd7d4aae55ae90c930129437d23d7e1638dcd'), 'packages/tria-web/src/engine.ts': (113111, '7555bf258eaf20b3891f09e4abf31bb054ab607f982f9b247dde1f5e8137d1d5'), 'scripts/npm_consumer.py': (112854, '219bafcdc2f541dd9d31aa044432bf7075f7a9a29a73926d1592e8f88c3474d7')}
WEB_INPUT_COUNT = 285
WEB_INPUT_SHA = "55150209ac764fe63670a70dd04e060061041df2f2ddaa7d1683c9e9cbd64f85"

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
    need(len(NORMALIZED_PINS)==7,"exact normalized R75 product and native fixture source pins required")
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
    need(len(actual)==count and set(m)=={"scope","files"} and m["scope"]=="R75 SDK old actual complete or inconclusive native and Web proof" and actual==m["files"],"complete immutable old manifest")
    pin=(folder/"source-pin.json").read_bytes()
    need(exact(pin,OLD_SOURCE_PIN),"actual old source pin")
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
    need(name in OLD_RECEIPTS and exact(raw,OLD_RECEIPTS[name]),"exact admitted old guard receipt")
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
            healthy=prior_receipt(old,root,g,prefix+"-healthy","native-host","red")
            argv=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
            if feature=="assets":argv+=["--features","assets"]
            if profile=="release":argv+=["--release"]
            capture(root,prefix,argv+["r75_geometry_at","--","--show-output","--test-threads=1"],repo)
            try:
                d=guard_receipt(root,prefix,g,"native-host","green")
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
    need(len(chunks)==1,"one actual installed R75 TAP block")
    return chunks[0]
def package(repo,source,root,archive,report,emission):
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
    need(len(inputs)==WEB_INPUT_COUNT and b["inputs"]["sha256"]==WEB_INPUT_SHA and sha(json.dumps(inputs,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode())==WEB_INPUT_SHA,"exact normalized fresh Web input closure")
    need(all(sha(show(repo,source,p))==d and sha((repo/p).read_bytes())==d for p,d in inputs.items()),"all bound inputs exact direct product source")
    need(all(sha((repo/p).read_bytes())==d for p,d in outputs.items()),"all actual bound outputs")
    need(st=="".join(f"{d}  {p}\n" for p,d in sorted({**inputs,**outputs}.items())).encode(),"exact fresh input/output stamp")
    tracked={n:v for n,v in files.items() if not n.startswith("dist/")}
    need(len(tracked)==40 and len(files)-len(tracked)==30,"retained tracked/emitted package scope")
    e=load(emission.read_bytes());need(e["outputHashes"]=={n:sha(v) for n,v in files.items() if n.startswith("dist/")},"all30 actual current emitted files")
    need(all((repo/"packages/tria-web"/n).read_bytes()==v for n,v in tracked.items()),"actual current tracked package bytes")
    dump(root/"package-pin.json",{"archive":meta(ar),"report":meta(rp),"emission":meta(emission.read_bytes()),"members":70,"boundInputs":len(inputs),
                                  "boundOutputs":len(outputs),"stampRows":len(inputs)+len(outputs)})
    return r
def web(repo,source,root,old,g,sdk_log,sdk_exit,consumer_log,consumer_exit,archive,report,emission):
    r=package(repo,source,root,archive,report,emission)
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
    sr=sdk_log.read_bytes();sx=sdk_exit.read_bytes();need(sx==b"0\n","actual enclosing source SDK exit")
    marker=b"R75_GEOMETRY_AT ";actual=[load(l.removeprefix(marker)) for l in sr.splitlines() if l.startswith(marker)]
    need(actual==d["witnesses"] and len(actual)==9,"full actual SDK source marker rows equal focused raw proof")
    dump(root/"source-suite-origin.json",{"sdkLog":meta(sr),"sdkExit":meta(sx),"markers":len(actual)})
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
    w=r["staticGeometryAtWitness"]
    want={"sourceFixtureSha256":PINS[FIXTURE][1],"installedFixtureSha256":INSTALLED[1],
          "literalReplacements":6,"inverseExact":True,"tests":9,"cases":i["witnesses"],
          "staticTriangleAttachmentOnly":True,"otherAttachmentsMaterialsMasksRetained":True,
          "noRender":True,"callerOwnedSurvivesModel":True,"invalidJsRawCalls":0,"disposedRawCalls":0,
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
    with tempfile.TemporaryDirectory(prefix="r75-geometry-at-source-types-") as tmp:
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
    dump(root/"geometry-at-join.json",{"allExact":True,"source":d,"installed":i,"currentCanonicalWitness":w,
        "priorExactControls":True,"allNineCases":True,"strictModes":["Bundler","NodeNext"],
        "strictSource":source_types})

def manifest(root):
    files={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe evidence path")
        if p.is_dir():continue
        need(p.is_file() and p.name!="manifest.json","evidence member")
        files[p.relative_to(root).as_posix()]=meta(p.read_bytes())
    dump(root/"manifest.json",{"files":files,"scope":"R75 supplemental corrected proof; complete or partial actual"})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","old-proof","out"):p.add_argument("--"+n,required=True,type=Path)
    p.add_argument("--source",required=True);p.add_argument("--source-tree",required=True)
    p.add_argument("--lane",choices=("native","web"),required=True)
    p.add_argument("--sdk-log",type=Path);p.add_argument("--sdk-exit",type=Path)
    p.add_argument("--consumer-log",type=Path);p.add_argument("--consumer-exit",type=Path)
    p.add_argument("--archive",type=Path);p.add_argument("--report",type=Path);p.add_argument("--emission",type=Path)
    a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();old=a.old_proof.resolve()
    need(not out.exists() and (not out.is_relative_to(repo) or a.lane=="web" and out==repo/"dist/r75-combined-fresh-web/geometry-at"),"new exact evidence directory")
    out.mkdir(parents=True)
    rc=1
    try:
        lineage(repo,a.source,a.source_tree,out)
        old_proof(old,a.lane,out)
        g={"__name__":"r75_frozen_guard"};exec(compile((repo/GUARD).read_bytes(),GUARD,"exec"),g)
        if a.lane=="native":native(repo,out,old,g)
        else:
            need(all((a.sdk_log,a.sdk_exit,a.consumer_log,a.consumer_exit,a.archive,a.report,a.emission)),"canonical source and consumer actual inputs")
            web(repo,a.source,out,old,g,a.sdk_log.resolve(),a.sdk_exit.resolve(),a.consumer_log.resolve(),a.consumer_exit.resolve(),a.archive.resolve(),a.report.resolve(),a.emission.resolve())
        dump(out/"summary.json",{"classification":"no_gap_observed","lane":a.lane})
        rc=0
    except Exception as e:
        dump(out/"summary.json",{"classification":"inconclusive","lane":a.lane,"type":type(e).__name__,"error":str(e)})
    finally:manifest(out)
    print(load((out/"summary.json").read_bytes())["classification"])
    sys.exit(rc)

if __name__=="__main__":main()
