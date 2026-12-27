#!/usr/bin/env python3
"""R76 supplemental corrected static geometry position-range proof.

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

OLD = {'base': 'bc8082719da9b2deb2783336d0fc2f43494197af', 'baseTree': 'da3490daade4c8552a3a8308cceedd94adedd483', 'head': '3d56a8a6468bc6d9681819bbf889a9d0a95905a2', 'test': 'a5a865a1052fef64a7c505fbda098dedaf4d0653', 'testTree': '14c53ff74ad55ea33d7cc46d821b01d5c5a4634a', 'tree': 'df5f2ac5403d6e89e6592736192d4fc47aa765fa'}
OLD_MANIFESTS = {'native': (55, 8402, 'c0ccce1ee7b1aea4060cf5e82f74b1d625d00bd8212cec65d96230f44c81f9bf'), 'web': (58, 8249, 'ce58297288e1877ab22db9713191573932c4e940e6518f483abd026cd1af5f40')}
OLD_SOURCE_PIN = (1368, 'b6b2a2f189dbc237461ad9fb787f16e71213ba6a553746f1e1104b13fbc8263f')
OLD_RECEIPTS = {'native-assets-debug-compile': (685, '4a0bc811b72145d27ca35f997cbe1601ced1f8a8f268fd1a5d5edddeba004ba9'), 'native-assets-debug-healthy': (665, '79cc898f672efefd219fbe921c51abbed52124154127f6d41eb017e4344e13b0'), 'native-assets-release-compile': (685, 'f56b95465db641862e963f6599614d123908de70034d680c737e426282466ceb'), 'native-assets-release-healthy': (665, '6312abea4be766f0dbb02eb75f14146d953142fde48be09e17889d107cf596ab'), 'native-base-debug-compile': (686, '29ca409d746bd731fe923f16a179694f1f15e9e2f144d780d586638503edb0a6'), 'native-base-debug-healthy': (665, '95d51f6943c50fc19aeca0d5906bbf45916a556cdc9899896d46c631351418ca'), 'native-base-release-compile': (686, '428d411e6af766a020eaeea962c656cfe78f67691745779df2b9ba072f4701ff'), 'native-base-release-healthy': (665, '6b7f3f9466e68b0b95be73104bf5d42302e44482bf5979506b22bfdb045de24b'), 'installed': (10426, 'a43af9896298e03b251cb42d36a730ceb381e9c35fa47331552ec7ab64ebddf9'), 'source-type-Bundler': (600, '68e42b6240e21a23fc75bb7275ece4412cba66ca244e1ff5d19bb5623cf97ab2'), 'source-type-NodeNext': (600, '68e42b6240e21a23fc75bb7275ece4412cba66ca244e1ff5d19bb5623cf97ab2'), 'source': (10426, '379d72bbcbf9e432621f58491828bf32e9c051a8e87879aec4ebab0a6dec5349'), 'type-Bundler': (600, '384d306499df2b63f7bdbaec8e1f6718b70564b1b7470fdfd043d53296a6d038'), 'type-NodeNext': (600, '384d306499df2b63f7bdbaec8e1f6718b70564b1b7470fdfd043d53296a6d038')}
GUARD = "scripts/verify-r76-position-range.py"
FIXTURE = "packages/tria-web/test/r76-position-range.test.mjs"
TYPES = "packages/tria-web/test/r76-position-range.types.ts"
PINS = {'packages/tria-web/test/r76-position-range.test.mjs': (11593, 'c2e6a01d0211d8c5bbddca64c00bb775d3fcb9b30fd0a6aef38d9089610f0d07'), 'packages/tria-web/test/r76-position-range.types.ts': (747, '52538f7be9c8642bdd8631c6e1fbb501c20b9b46123f045b9adeb4831b7c41ce'), 'scripts/verify-r76-position-range.py': (13747, 'a4220d361a0a357320961d6ea545829602864e5e5b6dbb89ee6f7caedd21e3fb')}
INSTALLED = (11630, '3ac08811e32f22812d60bb01daafaeb983944d2242e45f40adebcd836f5d5928')
# Root binds these exact current source pins after actual formatter and all owner patches.
NORMALIZED_PINS = {'crates/tria-wasm/src/geometry.rs': (38474, '8106009004a798f15d081f1cfd5b38febbf2c9ce3bf6d6c658b39cf7f86da1c3'), 'crates/tria-wasm/src/geometry/r76_position_range_controls.rs': (6841, '476e3471344eb7a6326591645e04070b742cc8d8685232eb284bb6189795d0c6'), 'crates/tria-wasm/src/geometry/r76_position_range_tests.rs': (7119, 'e9a247761aa1bd4161ae457a10c5c730665ab49580cebbc5453f8e7705e46ae7'), 'docs/THREEJS_REFERENCE.md': (31036, '008623fa7b6cb1e4981521fbd04f9dd029b42ab20d0dd461c4c056d9bd293d73'), 'packages/tria-web/README.md': (85853, 'e91c08a772dd8f4cb73bf35719d38dd36bae7d1d7107bd44bb868240525fe069'), 'packages/tria-web/src/engine.ts': (116514, '64789b2010f755a9a95a9951a67f00bcd4ceced89419695006313ef71d98a283'), 'scripts/npm_consumer.py': (119289, '1746b8b1aafd58f76bf5ce13798f014a5626c26e9fa7a64fc3f61501568e4d01')}
WEB_INPUT_COUNT = 290
WEB_INPUT_SHA = "de2d90e5326d695413e9a051f3058ea31a3f32be670458ac942c8fbc264a810a"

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
    need(len(NORMALIZED_PINS)==7,"exact normalized R76 product and native fixture source pins required")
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
    need(len(actual)==count and set(m)=={"scope","files"} and m["scope"]=="R76 SDK old actual complete or inconclusive native and Web proof" and actual==m["files"],"complete immutable old manifest")
    pin=(folder/"source-pin.json").read_bytes()
    need(exact(pin,OLD_SOURCE_PIN),"actual old source pin")
    obj=load(pin)
    need(all(obj[k]==v for k,v in OLD.items()),"actual old lineage")
    need((folder/"checkout-status-after.txt").read_bytes()==b"","old checkout restored")
    need(load((folder/"summary.json").read_bytes())=={"classification":"confirmed_guarded_red","failedGuards":[],"lane":"node" if lane=="web" else "native"},"admitted old scope")
    if lane=="native":
        need((folder/"native-projection-restored-status.txt").read_bytes()==(folder/"native-projection-final-status.txt").read_bytes()==b"","old native projection restored")
        restored=load((folder/"native-projection-restored.json").read_bytes())
        need(restored["exact"] is True and restored["source"]==OLD["base"] and restored["tree"]==OLD["baseTree"],"exact old native restoration")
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
            capture(root,prefix,argv+["r76_position_range","--","--show-output","--test-threads=1"],repo)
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
    need(len(chunks)==1,"one actual installed R76 TAP block")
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
    marker=b"R76_POSITION_RANGE ";actual=[load(l.removeprefix(marker)) for l in sr.splitlines() if l.startswith(marker)]
    need(actual==d["witnesses"] and len(actual)==8,"full actual SDK source marker rows equal focused raw proof")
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
    w=r["positionRangeWitness"]
    want={"sourceFixtureSha256":PINS[FIXTURE][1],"installedFixtureSha256":INSTALLED[1],
          "literalReplacements":6,"inverseExact":True,"tests":8,"cases":i["witnesses"],
          "staticSameId":True,"existingNormalUpdatePolicy":True,"wholePayloadLimit":67108864,
          "ownsRangeSnapshot":True,"noRender":True,"exactNoopRetained":True,"invalidJsRawCalls":0,"disposedRawCalls":0,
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
    with tempfile.TemporaryDirectory(prefix="r76-position-range-source-types-") as tmp:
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
    dump(root/"position-range-join.json",{"allExact":True,"source":d,"installed":i,"currentCanonicalWitness":w,
        "priorExactControls":True,"allEightCases":True,"strictModes":["Bundler","NodeNext"],
        "strictSource":source_types})

def manifest(root):
    files={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe evidence path")
        if p.is_dir():continue
        need(p.is_file() and p.name!="manifest.json","evidence member")
        files[p.relative_to(root).as_posix()]=meta(p.read_bytes())
    dump(root/"manifest.json",{"files":files,"scope":"R76 supplemental corrected proof; complete or partial actual"})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","old-proof","out"):p.add_argument("--"+n,required=True,type=Path)
    p.add_argument("--source",required=True);p.add_argument("--source-tree",required=True)
    p.add_argument("--lane",choices=("native","web"),required=True)
    p.add_argument("--sdk-log",type=Path);p.add_argument("--sdk-exit",type=Path)
    p.add_argument("--consumer-log",type=Path);p.add_argument("--consumer-exit",type=Path)
    p.add_argument("--archive",type=Path);p.add_argument("--report",type=Path);p.add_argument("--emission",type=Path)
    a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();old=a.old_proof.resolve()
    need(not out.exists() and (not out.is_relative_to(repo) or a.lane=="web" and out==repo/"dist/r76-combined-fresh-web/position-range"),"new exact evidence directory")
    out.mkdir(parents=True)
    rc=1
    try:
        lineage(repo,a.source,a.source_tree,out)
        old_proof(old,a.lane,out)
        g={"__name__":"r76_frozen_guard"};exec(compile((repo/GUARD).read_bytes(),GUARD,"exec"),g)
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
