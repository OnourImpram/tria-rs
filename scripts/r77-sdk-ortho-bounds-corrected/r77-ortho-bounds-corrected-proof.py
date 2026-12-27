#!/usr/bin/env python3
"""R77 supplemental corrected fixed-eye asymmetric orthographic bounds proof.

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

OLD = {'native': {'base': 'e49421299acf045a49c0c4cb439e5ef04e20bbf7', 'baseTree': '6c0ead82cf1b24d18a8de014d54bfc0d5c090bf6', 'head': 'e33b3aaf6629009d1972cb625ea733d8fd686f14', 'test': '2e391e6c66dba52570a9d27afa7ab7ee95acef8a', 'testTree': 'b22202b6c3970cd533a9db6e6d639b03d819b934', 'tree': 'b7a0dd340f7bd67fb8fc0a8f5587007ff6bf9a5b'}, 'web': {'base': 'e49421299acf045a49c0c4cb439e5ef04e20bbf7', 'baseTree': '6c0ead82cf1b24d18a8de014d54bfc0d5c090bf6', 'head': '6735589834d16e4876e543812c4db7e12d4c2d1e', 'test': '2e391e6c66dba52570a9d27afa7ab7ee95acef8a', 'testTree': 'b22202b6c3970cd533a9db6e6d639b03d819b934', 'tree': '1a164d0032076f5e08148f431517e7485764b960'}}
OLD_MANIFESTS = {'native': (55, 8402, '46d625122c3d8108c2b9f36dfe66e0c87aa8ecaeae9468fc15d1d7167637a3af'), 'web': (58, 8251, 'f287998d5a00bb1bf08cf1958e6fb1dd8d443ae8f2553349393af1a322878177')}
OLD_SOURCE_PIN = {'native': (1380, '020f38da25f6830bbf836f2ae6281ec7985769203de40dbfcebdaca9b9f7b75d'), 'web': (1380, '36f57ffbbcabf405bc0aa16132af8772c9ffdcc4dfcc94bc6ebb99ad969aa26a')}
OLD_RECEIPTS = {'native-assets-debug-compile': (970, '83e09b6de0ba0b781d7484651fb46496cdf728e2d489273da2282f101c60318b'), 'native-assets-debug-healthy': (730, '97d131831f4716364b40a1a299897cdc9c3ea23b7b782b44df019e1a3248848c'), 'native-assets-release-compile': (970, '6aedc0bf750e7b55b6cdfa19c2b57e2cecbd0fd352061c0f0ea8e380cc555d7d'), 'native-assets-release-healthy': (730, 'a0fdb2f69de79830385a00e0944134a8542d04723a0e2966727c2ea94572391f'), 'native-base-debug-compile': (971, '55261c376648eb5d245ac704d7c786fbecfee156cc4d24b7cdebbe171e042475'), 'native-base-debug-healthy': (730, 'e937a86f034e07ff5a5bf6668aa3179a2fcb2353b53cd0bae92cf54c9e0cfcb2'), 'native-base-release-compile': (971, '75bd9e9ca47af49c88be373f7569fd9632af524199e03fd9bfa265f9bb20b3c1'), 'native-base-release-healthy': (730, 'a848f9fb153b88c65f2bd419785f8fe30ff4c8a1970b87c248f4da24f664a40f'), 'installed': (9882, 'e32f9bf41e46eb8ede1fe5e898b6fe99c2ed4ad6577ef1058a22e32e2574372f'), 'source-type-Bundler': (1006, '4fd586e727fe899235e93cc6cc450dd8a06e17f3ca7889aedf269ece0f20594a'), 'source-type-NodeNext': (1006, '4fd586e727fe899235e93cc6cc450dd8a06e17f3ca7889aedf269ece0f20594a'), 'source': (9882, '1c9915d59f78d0312ca680a4ec48f54a54c8b0ca502389743c395ddb266d5156'), 'type-Bundler': (1006, 'fdd7bf6ce2c9ea20f85a59dcd7bc43a114fafd0b6e402dd96a271fd7e628d158'), 'type-NodeNext': (1006, 'fdd7bf6ce2c9ea20f85a59dcd7bc43a114fafd0b6e402dd96a271fd7e628d158')}
OLD_PROVIDER = {'native': {'run': 52054842275, 'job': 160954125058, 'artifact': 17953657686, 'originalBytes': 61200, 'originalSha256': '24daf239116e32fddc1f0c825244ce598d62d92acbf2aaa055b659e4dd1c814b'}, 'web': {'run': 52055310151, 'job': 160955643189, 'artifact': 17954330732, 'originalBytes': 35391, 'originalSha256': '5770f91d579772d259feefd720b3ca4bbe55c63458964de9ab36f8c20c415d50'}}
GUARD = "scripts/verify-r77-orthographic-bounds.py"
FIXTURE = "packages/tria-web/test/r77-orthographic-bounds.test.mjs"
TYPES = "packages/tria-web/test/r77-orthographic-bounds.types.ts"
PINS = {'packages/tria-web/test/r77-orthographic-bounds.test.mjs': (14466, 'b3af38a216351ed7a10d161176e6ecbe5f7a9ce1f571c7c2ace2e84ea2097741'), 'packages/tria-web/test/r77-orthographic-bounds.types.ts': (1372, '38d07f916ca4e68199887fc9927874092b0977de44a6d31456b2d29f465acc74'), 'scripts/verify-r77-orthographic-bounds.py': (14269, '53b2173777dc87986654cc1b28ebc3efabdc5742c570cc76c0bb390438806bfa')}
INSTALLED = (14501, '6ffb2d0a9b5bfd2903bb2cd6e997490a196bda989a4b26e721cf2ba0af507432')
# Root binds these exact current source pins after actual formatter and all owner patches.
NORMALIZED_PINS = {'crates/tria-wasm/src/controls.rs': (15579, 'f6d35715b6edbe471be1c3f032e9ea6232e65c9a9ef6bf8940a987e01bc29ca0'), 'crates/tria-wasm/src/controls/r77_ortho_bounds_controls.rs': (6691, 'cc299a9a279a5e1bb7cc02cfac9805eef257b81a8973b281dd6d2253455645c0'), 'crates/tria-wasm/src/controls/r77_ortho_bounds_tests.rs': (7040, '95aa1b5ee5da2004d6168a393dc4244dcb9c78739d4f5e7b4e7b8a42b0ab1ac6'), 'docs/THREEJS_REFERENCE.md': (32600, '6e7c01787dfdc87660612350692064902fa5311ea3b12a638f6329dc3159bcb5'), 'packages/tria-web/README.md': (88550, '00a988fb51cf71ec64bd69980d450b5c78f858f6ec405dc93632cc554fddaf50'), 'packages/tria-web/src/engine.ts': (120062, '9342aed18ae348d23d598454dc8ab260beb3d27ad8d76b9820fd1906069732a0'), 'packages/tria-web/src/types.ts': (39513, '23415ae3f82f1fce582b600b83c98b87b1fe704ed2f6c2de51e3fb3efa78d82e'), 'scripts/npm_consumer.py': (124858, '7b416fe857ed6af738b8c3c961b6ade00165b285a2d761e4c78144b510ad92e3')}
NORMALIZED_LINEAGE = [['88a99205b50cc00d1e4b1e67aa6510b03574ce84', 'e6757a6cc2fa4f46369653482e0a66fbb64c17d2'], ['564c46d8a54854101d5ba71871e5a97ff385d162', '7946872c87bc23b49f4fd1ddeb8403facb224c57'], ['c38553d4f697e18642d35cbaf18cdf0d7092df4f', '15ddcadb9aaccaf1bfeaabe2f6616b7883bc52fc'], ['2e391e6c66dba52570a9d27afa7ab7ee95acef8a', 'b22202b6c3970cd533a9db6e6d639b03d819b934'], ['e49421299acf045a49c0c4cb439e5ef04e20bbf7', '6c0ead82cf1b24d18a8de014d54bfc0d5c090bf6']]
WEB_INPUT_COUNT = 297
WEB_INPUT_SHA = '07e671ee3ffa5b278c44a10c529727932212d5fbebd8fe229b6eb7956dfbb1e4'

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
    need(NORMALIZED_LINEAGE[0]==[source,tree] and NORMALIZED_LINEAGE[-2:]==[[OLD["native"]["test"],OLD["native"]["testTree"]],[OLD["native"]["base"],OLD["native"]["baseTree"]]],"exact canonical product ancestry endpoints")
    for i,(commit,commit_tree) in enumerate(NORMALIZED_LINEAGE):
        ref=source+"~"+str(i)
        need(git(repo,"rev-parse",ref,ref+"^{tree}").decode().splitlines()==[commit,commit_tree],"every exact normalized ancestry commit/tree")
    for path,pin in PINS.items():
        b=(repo/path).read_bytes()
        need(exact(b,pin) and b==show(repo,source,path)==show(repo,head,path),"frozen fixture/guard "+path)
    need(len(NORMALIZED_PINS)==8,"exact normalized R77 product and native fixture source pins required")
    for path,pin in NORMALIZED_PINS.items():
        b=(repo/path).read_bytes()
        need(exact(b,pin) and b==show(repo,source,path)==show(repo,head,path),"exact current normalized product/fixture "+path)
    dump(root/"source-pin.json",{"helper":head,"helperTree":ht,"source":source,"sourceTree":tree,"normalizedLineage":NORMALIZED_LINEAGE,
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
    need(len(actual)==count and set(m)=={"scope","files"} and m["scope"]=="R77 SDK old actual complete or inconclusive native and Web proof" and actual==m["files"],"complete immutable old manifest")
    pin=(folder/"source-pin.json").read_bytes()
    need(exact(pin,OLD_SOURCE_PIN[lane]),"actual old source pin")
    obj=load(pin)
    need(all(obj[k]==v for k,v in OLD[lane].items()),"actual old lineage")
    need((folder/"checkout-status-after.txt").read_bytes()==b"","old checkout restored")
    need(load((folder/"summary.json").read_bytes())=={"classification":"confirmed_guarded_red","failedGuards":[],"lane":"node" if lane=="web" else "native"},"admitted old scope")
    if lane=="native":
        need((folder/"native-projection-restored-status.txt").read_bytes()==(folder/"native-projection-final-status.txt").read_bytes()==b"","old native projection restored")
        restored=load((folder/"native-projection-restored.json").read_bytes())
        need(restored["exact"] is True and restored["source"]==OLD[lane]["base"] and restored["tree"]==OLD[lane]["baseTree"],"exact old native restoration")
    (root/"old-manifest.json").write_bytes(raw)
    (root/"old-source-pin.json").write_bytes(pin)
    dump(root/"old-provider.json",OLD_PROVIDER[lane])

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
H = sha

def old_types_ts2551(raw,rc,g):
 # Actual pinned TSC 6.0.2 suggests the existing symmetric methods. Preserve
 # the original TS2551 message and suggestion, never rewrite it as TS2339.
 need(rc==2,"actual ordinary TSC 6.0.2 missing-selector diagnostics")
 pattern=re.compile(r"(?:.*[/\\])?r77-orthographic-bounds\.types\.ts\((\d+),(\d+)\): error TS2551: Property '(setOrthographicBounds|getOrthographicBounds)' does not exist on type 'Camera'\. Did you mean '(setOrthographic|getOrthographic)'\?")
 matches=[pattern.fullmatch(line) for line in raw.decode().splitlines()]
 need(len(matches)==4 and all(matches),"only exact TS2551 missing public pair diagnostics and existing symmetric suggestions")
 rows=[(int(m.group(1)),int(m.group(2)),m.group(3),m.group(4)) for m in matches]
 need(rows==[(line,col,method,method.removesuffix("Bounds")) for line,col,method in g["TS_EXPECTED"]],"exact four old TS fixture spans, methods and matching symmetric suggestions")
 return {"classification":g["STATUS"]["red"],"rc":rc,"diagnostics":[{"line":line,"column":col,"method":method,"code":"TS2551","suggestedMethod":suggestion} for line,col,method,suggestion in rows],"rawBytes":len(raw),"rawSha256":H(raw)}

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
        d=g["node"](raw,rc,mode,prior) if kind=="node" else old_types_ts2551(raw,rc,g) if mode=="red" else g["types"](raw,rc,mode)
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
            capture(root,prefix,argv+["r77_ortho_bounds","--","--show-output","--test-threads=1"],repo)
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
    need(len(chunks)==1,"one actual installed R77 TAP block")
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
    marker=b"R77_ORTHO_BOUNDS ";actual=[load(l.removeprefix(marker)) for l in sr.splitlines() if l.startswith(marker)]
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
    w=r["asymmetricOrthographicBoundsWitness"]
    want={"sourceFixtureSha256":PINS[FIXTURE][1],"installedFixtureSha256":INSTALLED[1],
          "literalReplacements":6,"inverseExact":True,"tests":8,"cases":i["witnesses"],
          "fixedEyeAsymmetricBounds":True,"ownedFullSnapshot":True,"legacySymmetricRetained":True,
          "resizePreservesBounds":True,"noRender":True,"invalidJsRawCalls":0,"disposedRawCalls":0,"cameraTrueAsymmetricDenied":True,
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
    with tempfile.TemporaryDirectory(prefix="r77-ortho-bounds-source-types-") as tmp:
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
    dump(root/"ortho-bounds-join.json",{"allExact":True,"source":d,"installed":i,"currentCanonicalWitness":w,
        "priorExactControls":True,"allEightCases":True,"strictModes":["Bundler","NodeNext"],
        "strictSource":source_types,"strictInstalled":{"modes":["Bundler","NodeNext"],"origin":"canonical installed consumer actual strict declaration checks and report fixture hash"}})

def manifest(root):
    files={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe evidence path")
        if p.is_dir():continue
        need(p.is_file() and p.name!="manifest.json","evidence member")
        files[p.relative_to(root).as_posix()]=meta(p.read_bytes())
    dump(root/"manifest.json",{"files":files,"scope":"R77 supplemental corrected proof; complete or partial actual"})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","old-proof","out"):p.add_argument("--"+n,required=True,type=Path)
    p.add_argument("--source",required=True);p.add_argument("--source-tree",required=True)
    p.add_argument("--lane",choices=("native","web"),required=True)
    p.add_argument("--sdk-log",type=Path);p.add_argument("--sdk-exit",type=Path)
    p.add_argument("--consumer-log",type=Path);p.add_argument("--consumer-exit",type=Path)
    p.add_argument("--archive",type=Path);p.add_argument("--report",type=Path);p.add_argument("--emission",type=Path)
    a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();old=a.old_proof.resolve()
    need(not out.exists() and (not out.is_relative_to(repo) or a.lane=="web" and out==repo/"dist/r77-combined-fresh-web/ortho-bounds"),"new exact evidence directory")
    out.mkdir(parents=True)
    rc=1
    try:
        lineage(repo,a.source,a.source_tree,out)
        old_proof(old,a.lane,out)
        g={"__name__":"r77_frozen_guard"};exec(compile((repo/GUARD).read_bytes(),GUARD,"exec"),g)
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
