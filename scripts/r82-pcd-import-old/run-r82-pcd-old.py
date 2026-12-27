#!/usr/bin/env python3
"""Owner isolated R82 PCD old tests. Uses shared exact prior Web/compiler, no provider calls."""
import argparse,hashlib,json,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath

HERE=Path(__file__).resolve().parent
FIXTURE="packages/tria-web/test/r82-pcd-geometry.test.mjs"
TYPES="packages/tria-web/test/r82-pcd-geometry.types.ts"
GUARD="scripts/verify-r82-pcd-geometry.py"
NATIVE=["crates/tria-wasm/src/geometry.rs","crates/tria-wasm/src/geometry/r82_pcd_import_controls.rs","crates/tria-wasm/src/geometry/r82_pcd_import_tests.rs"]
SUFFIX=b"\n#[cfg(test)]\nmod r82_pcd_import_controls;\n#[cfg(test)]\nmod r82_pcd_import_tests;\n"
DECL=b"\n#[cfg(test)]\nmod r82_pcd_import_tests;"
PRIOR_PREFIX="dist/r81-combined-fresh-web"
PRIOR={
 "npm/tria-rs-web-1.0.0.tgz":(3051481,"78696f5d0b20af02171d9b2daa0772a10e45964623de4240d3a630c996eebc1c"),
 "npm/web-package-report.json":(419638,"fb4d86019562bdbbf9b833903a2229fab97fca382d5becb978d62a4d7ea08196"),
 "sdk-emission.json":(3846,"6c0aef18ead323c9b689b83a0ba0b116164b0075a80952b40b34a8fb32c651a1"),
 "strict-receipt.json":(6167,"e548f78486ecde35ee3031e06d8089e3932a40ae0e8c840b8443cd6a3399894f")}
COMPILER={"package.json":(1455,"ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840"),"package-lock.json":(745,"c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037")}
REPLACE={'"../src/index.ts"':'"@tria-rs/web"','"../src/gpu.ts"':'"@tria-rs/web/gpu"','"../wasm/tria_wasm.js"':'"@tria-rs/web/wasm"','"../wasm/tria_wasm_gpu.js"':'"@tria-rs/web/wasm/tria_wasm_gpu.js"','new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)':'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))','new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)':'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'}
WEB_SHA="09fe4839a206bb9637c049da0f3f82a6728d77ab1d5c89575de350760d29b7fc"
INVENTORY_SHA="b11c2cb9a9e43affa1d07782afe01aa47af299b6e3bfc003f838533bf7ee7710"


def need(v,msg):
    if not v:raise ValueError(msg)
def H(b):return hashlib.sha256(b).hexdigest()
def pair(b):return {"bytes":len(b),"sha256":H(b)}
def exact(b,p):return (len(b),H(b))==tuple(p)
def canonical(o):return json.dumps(o,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def unique(row):
    d={}
    for k,v in row:
        need(k not in d,"duplicate JSON key "+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def dump(p,v):
    need(not p.exists(),"never overwrite evidence "+str(p))
    p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def direct(r,rev,n):return git(r,"show",rev+":"+n)
def capture(e,n,cmd,cwd):
    cmd=[str(v) for v in cmd]
    try:
        p=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False);rc,b,s=p.returncode,p.stdout,p.stderr
    except OSError as x:rc,b,s=127,b"",str(x).encode()
    for ext,raw in (("stdout",b),("stderr",s),("exit",(str(rc)+"\n").encode())):
        (e/(n+"."+ext)).write_bytes(raw)
    dump(e/(n+".command.json"),dict(argv=cmd,cwd=str(cwd),exit=rc))
    return rc,b,s
def lineage(a,e):
    p=load((HERE/"fixture-pins.json").read_bytes());r=a.repo
    need((p["base"],p["baseTree"],p["test"],p["testTree"])==(a.base,a.base_tree,a.test,a.test_tree),"bound owner ancestry args")
    need(p["base"]=="a837d11f73cedea0d6efe2c257f95d4c05bf04f6" and p["baseTree"]=="94c52e26b9260dcc0d850b0f1d0b11f0f404cee7" and re.fullmatch(r"\d+",str(p["acceptedMainQualityRun"])),"exact accepted main and actual quality pin")
    head,ht,parent,pt,base,bt=git(r,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD~2","HEAD~2^{tree}").decode().splitlines()
    need((parent,pt,base,bt)==(a.test,a.test_tree,a.base,a.base_tree) and git(r,"show","-s","--format=%P","HEAD").decode().split()==[a.test] and git(r,"show","-s","--format=%P",a.test).decode().split()==[a.base],"exact direct lineage")
    need(not git(r,"status","--porcelain","--untracked-files=all"),"helper checkout must be clean")
    need(set(p["files"])==set(NATIVE+[FIXTURE,TYPES,GUARD]),"six exact owner test-only paths")
    for n,v in p["files"].items():
        b=(r/n).read_bytes()
        need(pair(b)=={k:v[k] for k in ("bytes","sha256")} and git(r,"rev-parse",a.test+":"+n).decode().strip()==v["git_blob"] and b==direct(r,a.test,n)==direct(r,head,n),"exact canonical owner fixture "+n)
    old=direct(r,a.base,NATIVE[0]);need(pair(old)==p["files"][NATIVE[0]]["parent"] and old+SUFFIX==(r/NATIVE[0]).read_bytes(),"exact appended registration only")
    need(pair((HERE/"expected.json").read_bytes())==p["expected"],"exact independent literal wire oracle")
    dump(e/"source-pin.json",dict(head=head,tree=ht,base=base,baseTree=bt,test=parent,testTree=pt,fixturePins=pair((HERE/"fixture-pins.json").read_bytes()),files=p["files"],acceptedMainQualityRun=p["acceptedMainQualityRun"]))
    return p
def classify(e,n,fn,result,*args):
    rc,b,s=result
    row=fn(b,s,rc,*args)
    row["exitFile"]=pair((e/(n+".exit")).read_bytes())
    dump(e/(n+".receipt.json"),row)
    return row
def native(a,e,g,pins):
    for n,cmd,v in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
        rc,b,s=capture(e,n,cmd,a.repo);need(rc==0 and not s and b.startswith(v),"actual pinned Rust tools")
    w=a.work;need(not w.exists(),"new isolated native projection")
    subprocess.run(["git","-C",str(a.repo),"worktree","add","--detach",str(w),a.base],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        need(git(w,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[a.base,a.base_tree] and not git(w,"status","--porcelain","--untracked-files=all"),"clean exact accepted native projection")
        original=direct(a.repo,a.test,NATIVE[0]);base=direct(a.repo,a.base,NATIVE[0])
        need(original==base+SUFFIX and original.count(DECL)==1,"exact desired registration")
        i=original.index(DECL);healthy=original[:i]+original[i+len(DECL):];need(healthy[:i]+DECL+healthy[i:]==original,"exact inverse")
        for n in NATIVE:
            q=w/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(direct(a.repo,a.test,n))
            need(q.read_bytes()==direct(a.repo,a.test,n),"only own3 exact projection")
        need(set(git(w,"status","--porcelain","--untracked-files=all").decode().splitlines())=={" M "+NATIVE[0],"?? "+NATIVE[1],"?? "+NATIVE[2]},"no other missing bridge compiled")
        dump(e/"native-projection.json",dict(base=a.base,baseTree=a.base_tree,files={n:pair((w/n).read_bytes()) for n in NATIVE},healthy=pair(healthy),removed=pair(DECL),inverseExact=True))
        previous={}
        for feature in ("base","assets"):
            for profile in ("debug","release"):
                rootname="native-"+feature+"-"+profile
                cmd=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
                if feature=="assets":cmd+=["--features","assets"]
                if profile=="release":cmd+=["--release"]
                (w/NATIVE[0]).write_bytes(original)
                n=rootname+"-missing";z=capture(e,n,cmd+["--no-run"],w)
                row=classify(e,n,g["native_host"],z,"old-missing","r82")
                (w/NATIVE[0]).write_bytes(healthy)
                target="r82";n=rootname+"-r82"
                row=classify(e,n,g["native_host"],capture(e,n,cmd+["r82_pcd_native_","--","--show-output","--test-threads=1"],w),"old-healthy",target)
                sem={k:row[k] for k in ("passed","namedTests","markers")}
                if target in previous:need(sem==previous[target],"retained native exact across actual four profiles")
                else:previous[target]=sem
                if feature=="assets":
                    for target,which in (("r78-legacy","r78_pcd_legacy"),("r78-desired","r78_pcd_desired"),("r80","r80_pcd_lzf")):
                        n="facade-"+profile+"-"+target
                        cmd2=["cargo","test","--locked","-p","tria","--all-features","--test",which]
                        if profile=="release":cmd2+=["--release"]
                        row=classify(e,n,g["native_host"],capture(e,n,cmd2+["--","--show-output","--test-threads=1"],w),"old-healthy",target)
                        sem={k:row[k] for k in ("passed","namedTests","markers")}
                        if target in previous:need(sem==previous[target],"retained direct native parser exact across actual profiles "+target)
                        else:previous[target]=sem
        (w/NATIVE[0]).write_bytes(base)
        for n in NATIVE[1:]:(w/n).unlink()
        status=git(w,"status","--porcelain","--untracked-files=all");need(not status and (w/NATIVE[0]).read_bytes()==base,"exact inverse to accepted source")
        dump(e/"native-projection-restored.json",dict(allExact=True,base=a.base,baseTree=a.base_tree,controls=pair(base),clean=True,removedPaths=NATIVE[1:]))
        dump(e/"native-retained.json",dict(allExact=True,profiles=4,oldMissingSymbols=1,healthyNewPerProfile=2,facadeProfiles=2,priorR78PerProfile=3,priorR80PerProfile=7,semantics=previous))
    finally:
        if w.exists():
            (e/"native-final-status.txt").write_bytes(git(w,"status","--porcelain","--untracked-files=all"))
            subprocess.run(["git","-C",str(a.repo),"worktree","remove","--force",str(w)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
def prior(a,e,pins):
    r=a.prior_dir/PRIOR_PREFIX
    need(all(exact((r/n).read_bytes(),v) for n,v in PRIOR.items()),"exact R81 original prior canonical archive/report/emission/scoped strict")
    archive=r/"npm/tria-rs-web-1.0.0.tgz";report=load((r/"npm/web-package-report.json").read_bytes());em=load((r/"sdk-emission.json").read_bytes());strict=load((r/"strict-receipt.json").read_bytes())
    need(strict["allExact"] is True and strict["all50Witnesses"] is True and strict["checkout"]=="1325fe5434097309dd5d214e5c2cf7c6b26ca5f8" and strict["archiveSha256"]==PRIOR["npm/tria-rs-web-1.0.0.tgz"][1] and strict["reportSha256"]==PRIOR["npm/web-package-report.json"][1],"actual admitted scoped Web receipt")
    need(all(strict[k]==v for k,v in {"inputCount":317,"outputCount":11,"sdkTests":729,"installedTests":361,"installedTapBlocks":48,"installedTypeFixtures":41,"packageMembers":70,"retainedWitnesses":48,"retainedRawMarkerGroups":33}.items()),"exact prior scope counts")
    need(report["archiveSha256"]==H(archive.read_bytes()) and report["archiveBytes"]==archive.stat().st_size,"prior archive/report concordance")
    need(len([k for k in report if k.endswith("Witness")])==50 and len([k for k,v in report.items() if k.endswith("Witness") and "types" in v])==41,"prior 50 witnesses and 41 strict declarations")
    files={}
    with tarfile.open(archive,"r:gz") as z:
        for m in z:
            n=m.name.removeprefix("package/")
            need(m.isfile() and m.name.startswith("package/") and not PurePosixPath(n).is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe exact package member")
            b=z.extractfile(m).read();need(len(b)==m.size,"complete member");files[n]=b
    need(len(files)==len({n.casefold() for n in files})==70 and report["files"]==[{"path":n,**pair(b)} for n,b in sorted(files.items())],"all70 prior actual member bytes")
    need(report["unpackedBytes"]==sum(map(len,files.values()))==9396534 and H(canonical([[n,H(b)] for n,b in sorted(files.items())]))==INVENTORY_SHA,"exact actual prior complete inventory")
    ordinary={n:b for n,b in files.items() if not n.startswith("dist/")};emitted={n:b for n,b in files.items() if n.startswith("dist/")}
    need(len(ordinary)==40 and len(emitted)==30 and set(emitted)==set(em["outputHashes"]),"prior 40 tracked and 30 actual emitted")
    for n,b in ordinary.items():need(b==direct(a.repo,a.base,"packages/tria-web/"+n)==(a.repo/"packages/tria-web"/n).read_bytes(),"direct prior tracked package "+n)
    for n,b in emitted.items():need(H(b)==em["outputHashes"][n],"actual prior compiler emission "+n)
    bind=load(files["wasm/BUILD_BINDING.json"]);ins,outs=bind["inputs"]["files"],bind["outputs"]
    need(bind["mode"]=="fresh_build" and len(ins)==317 and len(outs)==11 and bind["inputs"]["sha256"]==H(canonical(ins))==WEB_SHA,"exact prior source/outputs")
    need(all(H(direct(a.repo,a.base,n))==h for n,h in {**ins,**outs}.items()),"all317+11 accepted direct source/output bytes")
    need(files["wasm/SOURCES.sha256"]=="".join(f"{h}  {n}\n" for n,h in sorted({**ins,**outs}.items())).encode(),"exact source/output stamp")
    dump(e/"prior-package.json",dict(origin={"run":52132763265,"job":161203248289,"artifact":17986146267,"artifactName":"r81-combined-fresh-web","originalBytes":6070332,"originalSha256":"d68feb5e79e0029eda67cde823cd93a435dc06bb37dae6123a1253098dbd2d91","wholeHostedConclusion":"success: exact admitted full shared Web actual","acceptedMainQualityRun":pins["acceptedMainQualityRun"]},prior={n:pair((r/n).read_bytes()) for n in PRIOR},packageMembers=report["files"],inventorySha256=INVENTORY_SHA,webInputs=317,webOutputs=11,webSha=WEB_SHA,directAcceptedSource=a.base,directAcceptedTree=a.base_tree))
    return archive.resolve(),files
def node(a,e,g,pins):
    need(a.prior_dir and a.compiler_dir and not a.work.exists(),"shared prior/compiler and new installed work")
    archive,files=prior(a,e,pins)
    for n,v in COMPILER.items():need(exact((a.compiler_dir/n).read_bytes(),v) and (a.compiler_dir/n).read_bytes()==direct(a.repo,a.base,"packages/tria-web/"+n),"shared locked compiler pin")
    tsc=a.compiler_dir/"node_modules/typescript/bin/tsc"
    for n,cmd,expected in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",tsc,"--version"],b"Version 6.0.2\n")):
        rc,b,s=capture(e,n,cmd,a.repo);need(rc==0 and b==expected and not s,"exact actual tool "+n)
    a.work.mkdir();(a.work/"package.json").write_text('{"private":true,"type":"module"}\n')
    rc,_,_=capture(e,"install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",archive],a.work);need(rc==0,"one local offline owner package installation")
    installed=a.work/"node_modules/@tria-rs/web"
    def inventory():
        observed={}
        for p in sorted(installed.rglob("*")):
            need(not p.is_symlink(),"installed symlink")
            if p.is_file():observed[p.relative_to(installed).as_posix()]=p.read_bytes()
        need(observed==files,"all70 exact installed canonical bytes")
        return {n:pair(b) for n,b in observed.items()}
    before=inventory();dump(e/"installed-before.json",before)
    original=(a.repo/FIXTURE).read_text();adapted=original
    for x,y in REPLACE.items():
        need(adapted.count(x)==1 and adapted.count(y)==0,"exact installed route literal");adapted=adapted.replace(x,y)
    inv=adapted
    for x,y in reversed(list(REPLACE.items())):
        need(inv.count(y)==1,"exact installed inverse literal");inv=inv.replace(y,x)
    need(inv==original,"six literal route adaptations only")
    need(pair(adapted.encode())==load((HERE/"installed-pin.json").read_bytes()),"exact frozen installed route")
    q=a.work/Path(FIXTURE).name;q.write_text(adapted);(e/"installed-fixture.mjs").write_text(adapted)
    dump(e/"fixture-adaptation.json",dict(original=pair(original.encode()),installed=pair(adapted.encode()),replacements=REPLACE,inverseExact=True))
    records={}
    for n,p,cwd in (("source",a.repo/FIXTURE,a.repo),("installed",q,a.work)):
        records[n]=classify(e,n,g["node_host"],capture(e,n,["node","--test","--test-reporter=tap",p],cwd),"old")
    need(all(row["control"]==load((HERE/"expected.json").read_bytes())["control"] for scope in records.values() for row in scope["markers"]),"exact locally corroborated retained raw-frame and GLB control")
    need(records["source"]["markers"]==records["installed"]["markers"] and all(x["tests"]==8 and x["passed"]==2 and x["failed"]==6 for x in records.values()),"actual independent identical source/installed absence and healthy controls")
    tf=a.work/Path(TYPES).name;tf.write_bytes((a.repo/TYPES).read_bytes())
    for scope in ("source","installed"):
        for mode,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            cfg={"compilerOptions":{"target":"ES2022","module":mode,"moduleResolution":res,"strict":True,"skipLibCheck":False,"noEmit":True,"types":[],"lib":["ES2022","DOM"]},"files":[str(a.repo/TYPES if scope=="source" else tf)]}
            if scope=="source":cfg["compilerOptions"].update(allowImportingTsExtensions=True,paths={"@tria-rs/web/gpu":[str(a.repo/"packages/tria-web/src/gpu.ts")],"@tria-rs/web":[str(a.repo/"packages/tria-web/src/index.ts")]})
            n=scope+"-type-"+res;f=a.work/(n+".json");dump(f,cfg);(e/(n+".json")).write_bytes(f.read_bytes())
            v=capture(e,n,["node",tsc,"--project",f,"--pretty","false"],a.work)
            need(v[0]==2,"exact old noEmit compiler exit 2")
            row=classify(e,n,g["types_host"],v,"old")
            need({tuple(map(int,re.search(r"\((5|6),(\d+)\): error",s).groups())) for s in row["diagnostics"]}=={(5,36),(6,37)},"exact positive missing method column spans")
    need(inventory()==before,"all70 installed immutable after native/Web tests")
    dump(e/"installed-after.json",inventory())
    dump(e/"node-join.json",dict(allExact=True,actualSourceInstalledEightEach=True,healthyEach=2,intendedAbsenceEach=6,allActualPriorCanonical70=True,strictOldFourModes=True,markers=records["source"]["markers"]))
def manifest(e):
    files={}
    for p in sorted(e.rglob("*")):
        need(not p.is_symlink(),"unsafe actual evidence symlink")
        if p.is_file():files[p.relative_to(e).as_posix()]=pair(p.read_bytes())
    dump(e/"manifest.json",dict(scope="R82 isolated native or Web old actual",files=files))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","out","work","prior-dir","compiler-dir"):p.add_argument("--"+n,type=Path,required=n in ("repo","out","work"))
    for n in ("base","base-tree","test","test-tree"):p.add_argument("--"+n,required=True)
    p.add_argument("--lane",choices=("native","node"),required=True);a=p.parse_args()
    for n in ("repo","out","work","prior_dir","compiler_dir"):
        v=getattr(a,n)
        if v is not None:setattr(a,n,v.resolve())
    need(not a.out.exists() and not a.work.exists() and not a.out.is_relative_to(a.repo) and not a.work.is_relative_to(a.repo),"new external owner evidence/work")
    a.out.mkdir(parents=True);rc=1
    try:
        pins=lineage(a,a.out)
        g={"__name__":"r82_pcd_owner_guard"};exec(compile((a.repo/GUARD).read_bytes(),GUARD,"exec"),g)
        if a.lane=="native":native(a,a.out,g,pins)
        else:node(a,a.out,g,pins)
        status=git(a.repo,"status","--porcelain","--untracked-files=all");(a.out/"checkout-status-after.txt").write_bytes(status);need(not status,"helper source never modified")
        dump(a.out/"summary.json",dict(classification="confirmed_guarded_red",lane=a.lane,failedGuards=[]));rc=0
    except Exception as x:
        dump(a.out/"summary.json",dict(classification="inconclusive",lane=a.lane,errorType=type(x).__name__,error=str(x)))
    finally:manifest(a.out)
    print((a.out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
