#!/usr/bin/env python3
"""R69 supplemental corrected proof: never builds or repacks WASM/SDK in the Web lane.

Use alongside (not instead of) the exact existing full fresh Web gate. The
native lane runs four profiles, three original tests plus the separate splat control in each; all prior platform gates remain.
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

OLD = {'head': 'a87a1270af7c6ff58bcf5552d38e9f8cbf612d61', 'tree': 'b058fcb8d7baa419b424526e77bc59067abb54be', 'test': '3b08a9041c998178bad8d8633e04759ef608f528', 'testTree': '0b40fb522e72da00263019ef2bcb95ffa3047911', 'base': '2e1ed9d94cb332fd13cd716834d83d666f5c91c7', 'baseTree': 'ddafa1d9310260f87e5eea7fc68a7759bba71a6e'}
OLD_MANIFESTS = {'native': (88, 13607, '4d771aff39c82b48b5ea3adcf36101551c281da3a54761d3821857cd0a49a678'), 'web': (70, 9909, 'ddf2585a0615c2ceb81a028b8c0225f0f1226a7d363e6dfb1998254db24397e8')}
GUARD = "scripts/verify-r69-orthographic-camera.py"
FIXTURE = "packages/tria-web/test/r69-orthographic-camera.test.mjs"
TYPES = "packages/tria-web/test/r69-orthographic-camera.types.ts"
PINS = {'packages/tria-web/test/r69-orthographic-camera.test.mjs': (13748, '8c174f62145ee79b5565f9851506d0bcda4c17a466279f95577c32515f604a48'), 'packages/tria-web/test/r69-orthographic-camera.types.ts': (1254, 'f676c20ee60860931077f4b364c3212453f9385397ca6ae3da2de314c24532f0'), 'scripts/verify-r69-orthographic-camera.py': (16216, 'bb57d0fef1a1377e127188076f3038e92f53f37e6fe5a62379a160ebe2101d4c')}
INSTALLED = (13783, 'a6419527ff480e8f1378efb99bc8f2c1349cc7429ab758b33a8a3ea533f05722')
OLD_RECEIPTS = {'source': (9581, '2bde051cc5090e5b2339f55c9c4cc03e5763fed7837550fa6d43eea83c7cb1d8'), 'installed': (9581, 'e092cb5ea0a704416b38aa2c656abb27ffa088a3e1d1c1a6b5861bba01a71802'), 'type-Bundler': (806, '09565389d684c7ae71b030959fa926981398837f801460e3536410fa7ec4b472'), 'type-NodeNext': (806, '09565389d684c7ae71b030959fa926981398837f801460e3536410fa7ec4b472')}

NORMALIZED_PINS = {'crates/tria-wasm/src/controls.rs': (12228, 'b14c80b4cabf95e410edde2e1d40ab8e35bd026492d4edc7a0cc23f0a38155d3'), 'crates/tria-wasm/src/graph.rs': (25656, '1b68629e16c841bf0c8aecaa0f4c8291aad9f9e5197170585b480f264d0eba2e'), 'crates/tria-wasm/src/lib.rs': (46116, '1e4c725521244543196dcc099d5ca33ff681d8ab4e12ea4a7f2688fd0cc269b8'), 'crates/tria-wasm/src/controls/r69_orthographic_tests.rs': (5592, '304b136e2fad5cf4d277bc1af23d17fa31c0570460fe5484e83d6aeb863110cc'), 'crates/tria-wasm/src/controls/r69_orthographic_controls.rs': (6708, '0d5a8f47a30cf46eb281649ff17ef37744b6fd058f0e890d8ec78a759c519906'), 'crates/tria-wasm/src/controls/r69_splat_camera_boundary.rs': (2168, '655b33e6370e88b8c168c60d23ad3bba2875540caeb6c93a62298be6585cc613'), 'packages/tria-web/src/engine.ts': (100961, '408b01b20388d7cb07d43dc7da1ff0f986a1f189fb8be2e87e63fbb18d7f6813'), 'packages/tria-web/src/types.ts': (35068, 'e76a971a8d139cc5a0b7bfd1e573d7ac71de61469e36c8f11868e87d34adc1d9'), 'scripts/npm_consumer.py': (91156, '83f78e17f9c5d18002b3647ff0e281ff782580be763278e38e40a22a710356cf')}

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
    need(exact(pin,(1460, '4723c9c9be00e387034a9cb90e516921d052f107a4180c4169ff8918d5cbd4dd')),"actual old source pin")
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
            capture(root,prefix,argv+["r69_orthographic","--","--show-output","--test-threads=1"],repo)
            try:
                d=guard_receipt(root,prefix,g,"native-host","green")
                need(d["passed"]==3 and all(m in d["markers"] for m in healthy["markers"]),"corrected exact old positive marker")
                dump(root/(prefix+".receipt.json"),d)
                name=prefix+"-splat"
                rc,raw,err=capture(root,name,argv+[
                    "controls::r69_splat_camera_boundary::r69_splat_projection_boundary_is_atomic",
                    "--","--exact","--show-output","--test-threads=1"],repo)
                t=raw.decode()
                marker="R69_RAW_SPLAT_CAMERA_BOUNDARY projected_adoption_denied=true loaded_ortho_projection_denied=true empty_control=true atomic=true perspective_restored=true"
                need(rc==0 and re.findall(r"^running (\d+) test(?:s)?$",t,re.M)==["1"] and
                     re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",t,re.M)==["1"] and
                     t.splitlines().count("test controls::r69_splat_camera_boundary::r69_splat_projection_boundary_is_atomic ... ok")==1 and
                     re.findall(r"^R69_RAW_SPLAT_CAMERA_BOUNDARY[^\n]+$",t,re.M)==[marker] and
                     not re.search(r"^error",err.decode(),re.M),"actual exact supplemental splat boundary")
                dump(root/(name+".receipt.json"),{"rc":rc,"passed":1,"marker":marker,"stdout":meta(raw),"stderr":meta(err)})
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
    need(len(chunks)==1,"one actual installed R69 TAP block")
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
    i=g["node"](raw,0,"green",prior_i)
    dump(root/"installed.receipt.json",i)
    need(d["controls"]==i["controls"] and d["witnesses"]==i["witnesses"],"exact current source and installed cases")
    w=r["orthographicCameraWitness"]
    want={"sourceFixtureSha256":PINS[FIXTURE][1],"installedFixtureSha256":INSTALLED[1],
          "literalReplacements":6,"inverseExact":True,"tests":6,"cases":i["witnesses"],
          "activeSymmetricOrthographic":True,"legacyPerspectiveRetained":True,
          "unsupportedProjectionAtomic":True,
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
    with tempfile.TemporaryDirectory(prefix="r69-camera-source-types-") as tmp:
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
    dump(root/"orthographic-join.json",{"source":d,"installed":i,"currentCanonicalWitness":w,
        "priorExactControls":True,"allSixCases":True,"strictModes":["Bundler","NodeNext"],
        "strictSource":source_types})

def manifest(root):
    files={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe evidence path")
        if p.is_dir():continue
        need(p.is_file() and p.name!="manifest.json","evidence member")
        files[p.relative_to(root).as_posix()]=meta(p.read_bytes())
    dump(root/"manifest.json",{"files":files,"scope":"R69 supplemental corrected proof; complete or partial actual"})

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
