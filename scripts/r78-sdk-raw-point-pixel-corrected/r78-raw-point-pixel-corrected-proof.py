#!/usr/bin/env python3
"""R78 supplemental corrected raw point pixel proof.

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

OLD = {'native': {'base': '860977d59977eb43b973dde5b2b6e5995aa0b95c', 'baseTree': 'fd949c44a2362553485cae86de718d832626a163', 'head': '852510dd2fe567d0c9301e93a5dcdfc63bafdf33', 'test': 'a7a4923eb165f427b27b9c55055a26b60f91ec64', 'testTree': '2afcc2ff2b523959bb059eafebf3351a3fc7ac91', 'tree': 'ee6ca9b2df41a226f304a5490faf7f735e453f6d'}, 'web': {'base': '860977d59977eb43b973dde5b2b6e5995aa0b95c', 'baseTree': 'fd949c44a2362553485cae86de718d832626a163', 'head': '852510dd2fe567d0c9301e93a5dcdfc63bafdf33', 'test': 'a7a4923eb165f427b27b9c55055a26b60f91ec64', 'testTree': '2afcc2ff2b523959bb059eafebf3351a3fc7ac91', 'tree': 'ee6ca9b2df41a226f304a5490faf7f735e453f6d'}}
OLD_MANIFESTS = {'native': (55, 8402, '428e8aaa8ebbc32668b9c522ca0be6fdfa0c4506a0db66644c613443ce70cd3d'), 'web': (58, 8249, '299c2ed258474c167ccb499b3612e723d9a9e01386c33026c953a51b12a3567b')}
OLD_SOURCE_PIN = {'native': (1364, 'be7987e54a12bb0a615b78e45987db39a5fcd6593c412dc01564d645e3a8a31b'), 'web': (1364, 'be7987e54a12bb0a615b78e45987db39a5fcd6593c412dc01564d645e3a8a31b')}
OLD_RECEIPTS = {'native-assets-debug-compile': (661, '55ba613b0aae27dd0ff8ce0da239837af54cd141be41e6ef172631e664fcdaeb'), 'native-assets-debug-healthy': (710, 'f6d68cdbc342bb591b27ec0fd81dde4ebdde17bd3fc16a172856251e13212247'), 'native-assets-release-compile': (661, 'a99435c2e114b274ee4867af08b2d8d47390edf3d98bd3575445140c3c4c353b'), 'native-assets-release-healthy': (710, '46580d210bd833ebab1b5a4e6a7608425ce27bc01f0f6ce9a34018e439f9cee5'), 'native-base-debug-compile': (662, '2a65efa0b03368dfc1b92d0720a2e86311ac27bf3d3a13d53e78f4e061a9ebd5'), 'native-base-debug-healthy': (710, 'dcce1f7794e4d4aff3b1e4159c5ce3c553e00074e9853a2443c2efb909f7466f'), 'native-base-release-compile': (662, 'b172af0cb44e35ab82411bae475fb4cfab99e7f556501f6a868ae25425f4b6e8'), 'native-base-release-healthy': (710, 'ab33413538670bef454beef2f9d1c7d5bd8af27dfafd9691f92d3dbe08df4e85'), 'installed': (10900, 'd74e8292c73f989f01307a5abe09a91259db12d8a582c98be49a8e729f6815c4'), 'source-type-Bundler': (594, 'e876172e10e61b5713f916bafd507763cfa1afc5805a1c5e26fb0cee42da9d6f'), 'source-type-NodeNext': (594, 'e876172e10e61b5713f916bafd507763cfa1afc5805a1c5e26fb0cee42da9d6f'), 'source': (10900, 'c6080e5dadfb8e3c892ec64d43952994004bd8d727643c005e629a31ebacabb3'), 'type-Bundler': (594, '6944855225186e5c404a78d03f2cb412c84964cde4f1d4b8f627bda5142f6cbd'), 'type-NodeNext': (594, '6944855225186e5c404a78d03f2cb412c84964cde4f1d4b8f627bda5142f6cbd')}
OLD_PROVIDER = {'native': {'run': 52066671758, 'job': 160991765169, 'artifact': 17958554228, 'originalBytes': 59140, 'originalSha256': '7ae2bb1d2d0af304052d2e28c674405fcfd944e6d31d24f0f32e9498ad8a7d83'}, 'web': {'run': 52066671758, 'job': 160991765136, 'artifact': 17959245090, 'originalBytes': 34617, 'originalSha256': '7205c9a783859b4aea17ba549b4e684cbfb734bc9e2e64cb1969c86ebc02f083'}}
GUARD = "scripts/verify-r78-raw-point-pixel.py"
FIXTURE = "packages/tria-web/test/r78-raw-point-pixel.test.mjs"
TYPES = "packages/tria-web/test/r78-raw-point-pixel.types.ts"
PINS = {'packages/tria-web/test/r78-raw-point-pixel.test.mjs': (11269, 'dc2e7d30835b5898b89e48b2a668ef38e1407b20ad7797084eb4df6cf6699d48'), 'packages/tria-web/test/r78-raw-point-pixel.types.ts': (842, '217fb15a962c96b5672c35776294da1a9c41a8b287db8d6ccfc2ed5c9b8e0784'), 'scripts/verify-r78-raw-point-pixel.py': (14100, '03d388c868f967cb6def185691f722b01816b8b1ce4187bd08573d255801c871')}
INSTALLED = (11306, '8bea424d1cd2a5af9ec6a79ddc09459bcb36f87b01c25ce218dec2a56ae580d9')
# Original admitted V1 Web proof is immutable historical, distinct from corrected old V3.
OLD_WEB_V1_HISTORICAL = {'OLD': {'base': '860977d59977eb43b973dde5b2b6e5995aa0b95c', 'baseTree': 'fd949c44a2362553485cae86de718d832626a163', 'head': '852510dd2fe567d0c9301e93a5dcdfc63bafdf33', 'test': 'a7a4923eb165f427b27b9c55055a26b60f91ec64', 'testTree': '2afcc2ff2b523959bb059eafebf3351a3fc7ac91', 'tree': 'ee6ca9b2df41a226f304a5490faf7f735e453f6d'}, 'OLD_MANIFESTS': (58, 8249, '299c2ed258474c167ccb499b3612e723d9a9e01386c33026c953a51b12a3567b'), 'OLD_SOURCE_PIN': (1364, 'be7987e54a12bb0a615b78e45987db39a5fcd6593c412dc01564d645e3a8a31b'), 'OLD_RECEIPTS': {'installed': (10900, 'd74e8292c73f989f01307a5abe09a91259db12d8a582c98be49a8e729f6815c4'), 'source-type-Bundler': (594, 'e876172e10e61b5713f916bafd507763cfa1afc5805a1c5e26fb0cee42da9d6f'), 'source-type-NodeNext': (594, 'e876172e10e61b5713f916bafd507763cfa1afc5805a1c5e26fb0cee42da9d6f'), 'source': (10900, 'c6080e5dadfb8e3c892ec64d43952994004bd8d727643c005e629a31ebacabb3'), 'type-Bundler': (594, '6944855225186e5c404a78d03f2cb412c84964cde4f1d4b8f627bda5142f6cbd'), 'type-NodeNext': (594, '6944855225186e5c404a78d03f2cb412c84964cde4f1d4b8f627bda5142f6cbd')}, 'OLD_PROVIDER': {'run': 52066671758, 'job': 160991765136, 'artifact': 17959245090, 'originalBytes': 34617, 'originalSha256': '7205c9a783859b4aea17ba549b4e684cbfb734bc9e2e64cb1969c86ebc02f083'}}
# Root binds these exact current source pins after actual formatter and all owner patches.
NORMALIZED_PINS = {'crates/tria-wasm/src/graph.rs': (40614, 'b9b60154872f060d275fde3ebacb432076c97edd6de6bfe06782ac072a781c16'), 'crates/tria-wasm/src/graph/r78_raw_point_pixel_controls.rs': (10035, '8fd4d4324c1b2b823a578f4346f8243ed17c9aeb3e6f2089f3ee74b31dab54dd'), 'crates/tria-wasm/src/graph/r78_raw_point_pixel_tests.rs': (4814, '323960193be60b2bbc969c8e79515b1b04713e87528ec3a5f6f6699ddc7f417a'), 'docs/RAW_POINT_PICKING.md': (4311, '5ff41fedbb589f9a89812adaf2ac2f1fa1401d9772a4f20f9fdeae672bf2c123'), 'docs/THREEJS_REFERENCE.md': (33255, 'debaad29012a5ebb2372c8efda77cef66f7afc011b90d9e0cb6e16d4c203d6ca'), 'packages/tria-web/README.md': (90071, '42fdda085a039cdf90b5b9a8f1fa4f0f6fe8ee3b3bb21dd49bb3b7887df462dc'), 'packages/tria-web/src/engine.ts': (121783, 'b4a943315203a8c52ea9a6ff13125fb1b68624fad386e444733df2e8693001c6'), 'packages/tria-web/src/types.ts': (40236, 'f1d170715121fb47ca5637fd55aeb400f1ad5e757fd7412a09052deb4c3ddb5d'), 'packages/tria-web/src/views.ts': (2585, '9c89bd490e897d4ebe651fb0ca86b5bb907eb492a7aa834e5568e3dae0555cb2'), 'scripts/npm_consumer.py': (127760, '0b11e6e4657cf2347147e42cdc5cba762d93b9e6e00ebde3c3d54abe216e4a4e')}
NORMALIZED_LINEAGE = [['35034aeed9ebe88c396dc40a7f95110522b4b03b', '9a4acaa8221c3abd5204d3f3c2e78b62ca0c62c3'], ['ca01ede01161b7949b21c2042e667687a916ae67', '9a8198cc405fcd0783657d3a115e530511329fdd'], ['e403ee71bb84074e0be9cdc7a53a1937520e26aa', '174b9c3d692a9625befd116214b84792417cc4e0'], ['23be97ba7bf73a95b1c237712fbca968f81b9129', '3fcac4697ad0be97afe9bbaa6ceca51f7786c8fa'], ['860977d59977eb43b973dde5b2b6e5995aa0b95c', 'fd949c44a2362553485cae86de718d832626a163']]
WEB_INPUT_COUNT = 302
WEB_INPUT_SHA = '4b84e19a46aeab4cd04269c95411e00978516b84895c31d61d1e884b92384900'


# R78 old V3 actual source/installed receipts are bound after separate hosted run.
OLD["web"] = {'base': '860977d59977eb43b973dde5b2b6e5995aa0b95c', 'baseTree': 'fd949c44a2362553485cae86de718d832626a163', 'head': '4c8735b1f4d6bbe8fab9b76df6f1c56d980338a3', 'tree': 'cdfbb6ab814a679901126f03c3adecadd489f461', 'test': 'b7d348a21d9c8b365ecb098ec521f386bc06b5ae', 'testTree': '1d7eb61c87d0ab39e5d31f7469d35c19473c648b'}
OLD_MANIFESTS["web"] = (58, 8249, '18943add72bb9a47cc11fe135ca8d37a8a39b5a4ab09a22f9243c9eda057461b')
OLD_SOURCE_PIN["web"] = (1364, '32f95731104a63bbe7777a2cc438668545effed1004703911f526789654f6ca8')
OLD_PROVIDER["web"] = {'run': 52073154368, 'job': 161012380491, 'artifact': 17961251743, 'originalBytes': 34638, 'originalSha256': 'dc7803e41507c13c33021ccc8be681e516543fc0ad3b1c557a208c2d3667723a'}
OLD_RECEIPTS.update({'source': (10900, 'bbe9defb48e647e477648caf6f1dd5408dce5d40d6acd59dceb2337faafb10c1'), 'installed': (10900, '1da7ca1c946be372e7950e4351d41990aa12553f97a448bfb3590fb0e80f379e'), 'source-type-Bundler': (594, 'e876172e10e61b5713f916bafd507763cfa1afc5805a1c5e26fb0cee42da9d6f'), 'source-type-NodeNext': (594, 'e876172e10e61b5713f916bafd507763cfa1afc5805a1c5e26fb0cee42da9d6f'), 'type-Bundler': (594, '6944855225186e5c404a78d03f2cb412c84964cde4f1d4b8f627bda5142f6cbd'), 'type-NodeNext': (594, '6944855225186e5c404a78d03f2cb412c84964cde4f1d4b8f627bda5142f6cbd')})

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
    need(NORMALIZED_LINEAGE[0]==[source,tree] and NORMALIZED_LINEAGE[-2:]==[["23be97ba7bf73a95b1c237712fbca968f81b9129","3fcac4697ad0be97afe9bbaa6ceca51f7786c8fa"],[OLD["native"]["base"],OLD["native"]["baseTree"]]],"exact canonical product ancestry endpoints")
    for i,(commit,commit_tree) in enumerate(NORMALIZED_LINEAGE):
        ref=source+"~"+str(i)
        need(git(repo,"rev-parse",ref,ref+"^{tree}").decode().splitlines()==[commit,commit_tree],"every exact normalized ancestry commit/tree")
    for path,pin in PINS.items():
        b=(repo/path).read_bytes()
        need(exact(b,pin) and b==show(repo,source,path)==show(repo,head,path),"frozen fixture/guard "+path)
    need(len(NORMALIZED_PINS)==10,"exact normalized R78 product and native fixture source pins required")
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
    need(len(actual)==count and set(m)=={"scope","files"} and m["scope"]=="R78 SDK old actual complete or inconclusive native and Web proof" and actual==m["files"],"complete immutable old manifest")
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
    else:
        before=load((folder/"installed-before.json").read_bytes())
        after=load((folder/"installed-after.json").read_bytes())
        prior=load((folder/"prior-package.json").read_bytes())
        need(len(before)==70 and before==after and prior["directAcceptedSource"]==OLD[lane]["base"] and
             prior["directAcceptedTree"]==OLD[lane]["baseTree"] and prior["inventorySha256"]=="23b52d47710f515c66affa3ab1f9c73788e2aefbca3afff619418c5216051d32",
             "actual immutable source/installed old canonical prior proof")
        need(exact((folder/"installed-fixture.mjs").read_bytes(),INSTALLED) and
             load((folder/"fixture-adaptation.json").read_bytes())["inverseExact"] is True,
             "exact six installed old route substitutions")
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
            capture(root,prefix,argv+["r78_raw_point_pixel_native_","--","--show-output","--test-threads=1"],repo)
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
    need(len(chunks)==1,"one actual installed R78 TAP block")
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
    marker=b"R78_RAW_POINT_PIXEL ";actual=[load(l.removeprefix(marker)) for l in sr.splitlines() if l.startswith(marker)]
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
    w=r["rawPointPixelWitness"]
    want={"sourceFixtureSha256":PINS[FIXTURE][1],"installedFixtureSha256":INSTALLED[1],
          "literalReplacements":6,"inverseExact":True,"tests":8,"cases":i["witnesses"],
          "physicalPixelOnly":True,"originalOccurrenceAndVertex":True,"nearestDepthDrawOccurrenceTie":True,
          "ownedPointAndUv":True,"retainedOldReferenceExact":True,"invalidJsRawCalls":0,"disposedRawCalls":0,"noRender":True,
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
    with tempfile.TemporaryDirectory(prefix="r78-raw-point-pixel-source-types-") as tmp:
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
    dump(root/"raw-point-pixel-join.json",{"allExact":True,"source":d,"installed":i,"currentCanonicalWitness":w,
        "priorExactControls":True,"allEightCases":True,"strictModes":["Bundler","NodeNext"],
        "strictSource":source_types,"strictInstalled":{"modes":["Bundler","NodeNext"],"origin":"canonical installed consumer actual strict declaration checks and report fixture hash"}})

def manifest(root):
    files={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe evidence path")
        if p.is_dir():continue
        need(p.is_file() and p.name!="manifest.json","evidence member")
        files[p.relative_to(root).as_posix()]=meta(p.read_bytes())
    dump(root/"manifest.json",{"files":files,"scope":"R78 supplemental corrected proof; complete or partial actual"})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","old-proof","out"):p.add_argument("--"+n,required=True,type=Path)
    p.add_argument("--source",required=True);p.add_argument("--source-tree",required=True)
    p.add_argument("--lane",choices=("native","web"),required=True)
    p.add_argument("--sdk-log",type=Path);p.add_argument("--sdk-exit",type=Path)
    p.add_argument("--consumer-log",type=Path);p.add_argument("--consumer-exit",type=Path)
    p.add_argument("--archive",type=Path);p.add_argument("--report",type=Path);p.add_argument("--emission",type=Path)
    a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();old=a.old_proof.resolve()
    need(not out.exists() and (not out.is_relative_to(repo) or a.lane=="web" and out==repo/"dist/r78-combined-fresh-web/raw-point-pixel"),"new exact evidence directory")
    out.mkdir(parents=True)
    rc=1
    try:
        lineage(repo,a.source,a.source_tree,out)
        old_proof(old,a.lane,out)
        g={"__name__":"r78_frozen_guard"};exec(compile((repo/GUARD).read_bytes(),GUARD,"exec"),g)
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
