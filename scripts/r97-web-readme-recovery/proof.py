#!/usr/bin/env python3
"""R97 targeted README-only continuation, archive and pack proof; no fresh WASM, TS emission or broad source/installed rerun."""
import argparse,hashlib,io,json,os,re,runpy,subprocess,sys,tarfile
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest();M=lambda b:dict(bytes=len(b),sha256=H(b));C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
O="e572a186d3a8c88f6d804f8b448c4b9e2800e6d5";OT="35eb85b094e30f932aa916135ee92622cb93c264"
N="f447f072e4205781967159376e2f8c1a2da1924d";NT="1a5bed471fcd28d43770f49044103bb993b0f2b7"
V="e4760976fdd1ffe126d759d6f55fd2e0c08f6777";VT="a818436f37d4db42755967e772f1793c11203c9d"
P="scripts/r97-web-readme-recovery/";E0="dist/r97-combined-fresh-web/";README="packages/tria-web/README.md";BEFORE=dict(bytes=123643,sha256="3f2726b34700cd8124d3718384e5b7f505acb23f5ecb39bf2fbe91056d8e28c5");AFTER=dict(bytes=123915,sha256="eea82a68bee9cea754e0ac8cb1218660118c1c29e7a4d5f1d3738ed0f6cb7f03")
PRIOR=dict(bytes=222908,sha256="8248406aab1262ac4daedecb879c283457d1a5725dcd351e85c0ca85b1dc71a1")
TARGET="every TypeScript block of the README compiles"
def need(x,m):
    if not x:raise ValueError(m)
def L(b):
    def u(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=u,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*x):return subprocess.check_output(["git","-C",str(r),*x])
def show(r,c,n):return git(r,"show",c+":"+n)
def parents(r,c):return [x[7:].decode()for x in git(r,"cat-file","commit",c).split(b"\n\n",1)[0].splitlines()if x.startswith(b"parent ")]
def read(p):need(p.is_file()and not p.is_symlink() and p.resolve()==p,"safe exact file "+str(p));return p.read_bytes()
def contents(p):
    out={}
    for f in sorted(p.rglob("*")):
        need(not f.is_symlink(),"regular member "+str(f))
        if f.is_file():out[f.relative_to(p).as_posix()]=read(f)
    need(len(out)==len({n.casefold()for n in out}),"unique members");return out
def membermap(p):return {n:M(b)for n,b in contents(p).items()}
def tar(b):
    out={}
    with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz")as t:
        for f in t:
            n=f.name.removeprefix("package/")
            need(f.isfile()and f.name.startswith("package/")and all(x not in ("",".","..")for x in n.split("/"))and "\\"not in n and n not in out and n.casefold()not in {k.casefold()for k in out},"safe regular canonical member")
            q=t.extractfile(f).read();need(len(q)==f.size,"complete canonical member");out[n]=q
    return out
def capture(e,n,argv,cwd):
    x=list(map(str,argv));q=subprocess.run(x,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    for s,b in ((".stdout",q.stdout),(".stderr",q.stderr),(".exit",(str(q.returncode)+"\n").encode())):(e/(n+s)).write_bytes(b)
    dump(e/(n+".command.json"),dict(argv=x,cwd=str(cwd),exit=q.returncode))
    return q.stdout,q.stderr,q.returncode
def raw(e,n,argv,cwd):
    q=L(read(e/(n+".command.json")));b=read(e/(n+".stdout"));s=read(e/(n+".stderr"));rc=int(read(e/(n+".exit")))
    need(q==dict(argv=list(map(str,argv)),cwd=str(cwd),exit=rc),"literal actual command "+n);return b,s,rc
def current(r,pre):
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(parents(r,head)==[O,V]and parents(r,O)==parents(r,V)==[N]and git(r,"rev-parse",O+"^{tree}",V+"^{tree}",N+"^{tree}").decode().splitlines()==[OT,VT,NT],"exact two-parent recovery lineage")
    need(M(show(r,N,README))==BEFORE and M(read(r/README))==AFTER and read(r/README)==show(r,V,README)==show(r,head,README)and git(r,"diff","--name-only",N,V).decode().splitlines()==[README],"exact README-only effective delta")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"clean before exact hydrate")
    return dict(helper=head,tree=tree,effective=V,effectiveTree=VT)
def prior(r,old,pre=False):
    p=read(r/P/"prior-v1-partial.json");need(M(p)==PRIOR and p==show(r,"HEAD",P+"prior-v1-partial.json"),"exact independent original V1 partial receipt")
    q=L(p);fs=contents(old);need(len(fs)==56 and {n:M(b)for n,b in fs.items()}==q["members"],"all56 original immutable failed V1 archive actual byte map")
    F=lambda n:fs[E0+n];need(q["allAvailableRawExact"]and q["wholeConclusion"]=="failure"and q["originalWholeFailureRetained"]and q["sourcePassed"]==946 and q["sourceFailedNames"]==[TARGET] and q["installedTests"]==579 and q["installedTapBlocks"]==76 and q["installedTypeFixtures"]==66 and q["sourceSdk8ActualPositive"] and q["sourceVox8ActualPositive"] and q["originalSdkObserverSkipped"]and q["originalVoxObserverPartial"]and q["originalGlobalStrictAbsent"]and q["currentFocusedSourceStrictMissingBothOwners"],"preserve original actual failure and literal successful scoped observations")
    need(F("sdk.exit")==b"1\n"and F("sdk-tee.exit")==b"0\n"and F("npm-consumer.exit")==F("npm-consumer-tee.exit")==b"0\n","literal historical source fail and full installed success")
    for n in ("gpu-clippy","standalone-fmt","standalone-clippy","dependency-fetch","dependency-cpu-tree","dependency-gpu-tree","build","verify","notices","tsc"):
        need(F(n+".exit")==F(n+"-tee.exit")==b"0\n","exact actual V1 prior successful producer "+n)
    b=L(fs["packages/tria-web/wasm/BUILD_BINDING.json"]);ins=b["inputs"]["files"];outs=b["outputs"]
    need(b["inputs"]==q["source"]["compilerInputs"] and outs==q["source"]["compilerOutputs"] and len(ins)==413 and len(outs)==11 and README not in ins and all(H(show(r,c,n))==x for n,x in ins.items()for c in (N,O,V,"HEAD")),"every exact current and original WASM input, README outside compiler closure")
    studio=L(read(r/"scripts/r97-fresh-host/source-pins.json"))["studio"];need(len(studio["files"])==309 and README not in studio["files"] and all(H(show(r,c,n))==x for n,x in studio["files"].items()for c in (N,V,"HEAD")),"all current Studio compiler inputs literal; no Studio rebuild")
    gen=q["source"]["generated"];need(len(gen)==10 and all(M(fs[n])==x for n,x in gen.items())and all(H(fs[n]if n in fs else show(r,V,n))==v for n,v in outs.items()),"exact original ten generated, all11 bound output digests")
    need(fs["packages/tria-web/wasm/SOURCES.sha256"]=="".join(f"{h}  {n}\n"for n,h in sorted({**ins,**outs}.items())).encode(),"exact original compiler stamp424")
    pack=tar(F("npm/tria-rs-web-1.0.0.tgz"));need(len(pack)==70 and {n:M(b)for n,b in pack.items()}==q["packageMembers"] and M(F("npm/tria-rs-web-1.0.0.tgz"))==q["canonicalPackage"]and M(F("npm/web-package-report.json"))==q["canonicalReport"],"exact original actual canonical70 and report")
    em=L(F("sdk-emission.json"));need(M(F("sdk-emission.json"))==q["canonicalEmission"]and len(em["sourceHashes"])==10 and len(em["outputHashes"])==30 and all(H(pack[n])==x for n,x in {**em["sourceHashes"],**em["outputHashes"]}.items())and all(H(show(r,V,"packages/tria-web/"+n))==x for n,x in em["sourceHashes"].items()),"all prior actual 30 emitted and 10 TS source exact; no repeat")
    return q,fs,pack,current(r,pre)
def hydrated(r,q,fs):
    gen=q["source"]["generated"];need(set(git(r,"diff","--name-only","HEAD").decode().splitlines())==set(gen) and not git(r,"ls-files","--others","--exclude-standard") and all(read(r/n)==fs[n]and M(fs[n])==x for n,x in gen.items()),"only exact original ten generated now hydrated")
    em=L(fs[E0+"sdk-emission.json"]);dist=r/"packages/tria-web/dist";expected={n.removeprefix("dist/"):h for n,h in em["outputHashes"].items()}
    need(len(expected)==30 and {n:H(v)for n,v in contents(dist).items()}==expected,"all30 exact original emitted TS hydrated to ignored source dist, no compile")
def stage(r,e,old,work):
    q,fs,pack,src=prior(r,old,True);stage=work/"r97-web-recovery-stage";consumer=work/"r97-web-recovery-consumer"
    need(not e.exists() and not stage.exists() and not consumer.exists() and not stage.is_relative_to(r) and not consumer.is_relative_to(r),"new isolated recovery paths")
    e.mkdir(parents=True);stage.mkdir();consumer.mkdir();(e/"npm").mkdir()
    for n,b in pack.items():
        p=stage/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(read(r/README)if n=="README.md"else b)
    for n,x in q["source"]["generated"].items(): (r/n).write_bytes(fs[n])
    dist=r/"packages/tria-web/dist";need(not dist.exists(),"new isolated prior emission hydration")
    for n,x in pack.items():
        if n.startswith("dist/"):
            p=r/"packages/tria-web"/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(x)
    hydrated(r,q,fs)
    ckmap={n:M(b)for n,b in pack.items()};ckmap["README.md"]=AFTER;need(membermap(stage)==ckmap,"exact 69 identical former package members, one README")
    (consumer/"package.json").write_text('{"name":"tria-r97-readme-recovery","private":true,"type":"module"}')
    dump(e/"hydrate.json",dict(allExact=True,source=src,originalV1Partial=PRIOR,originalArchive=q["original"],originalWholeFailureRetained=True,originalRawMembers=56,originalSourceOutcome=q["originalSourceOutcome"],originalInstalledTests=579,originalInstalledTap=76,originalInstalledStrict=66,exactCurrentWebCompilerInputs=413,exactCurrentStudioCompilerInputs=309,originalGenerated=q["source"]["generated"],originalEmission=q["canonicalEmission"],sourceInputSha256=q["source"]["compilerInputs"]["sha256"],newWasmBuild=False,newTypeScriptEmission=False,stageBeforePack=ckmap))
def setup(r,e):
    root=r/"packages/tria-web";argvs=(("compiler-install",["npm","ci","--prefix",str(root),"--ignore-scripts","--no-audit","--no-fund"]),("node-version",["node","--version"]),("npm-version",["npm","--version"]),("tsc-version",["node",root/"node_modules/typescript/bin/tsc","--version"]))
    for n,argv in argvs:
        b,s,rc=capture(e,n,argv,r);need(rc==0,"actual one locked compiler setup "+n)
        if n!="compiler-install":need(not s and b==dict(node_version=b"v24.22.3\n",npm_version=b"11.19.1\n",tsc_version=b"Version 6.0.2\n")[n.replace("-","_")],"exact tool version")
def pkg(r,e,old,work,run):
    q,fs,pack,src=prior(r,old,False);hydrated(r,q,fs)
    stage=work/"r97-web-recovery-stage";consumer=work/"r97-web-recovery-consumer";pkgpath=consumer/"node_modules/@tria-rs/web";ar=e/"npm/tria-rs-web-1.0.0.tgz"
    expected=q["packageMembers"]|{"README.md":AFTER};need(membermap(stage)==expected,"69 original stage members literal and README only")
    av=["npm","pack","--ignore-scripts","--pack-destination",e/"npm","--silent"]
    iv=["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--no-save","--no-package-lock",ar]
    if run:
        need(not ar.exists()and not pkgpath.exists(),"one current pack/install only")
        b,s,rc=capture(e,"pack",av,stage)
    else:b,s,rc=raw(e,"pack",av,stage)
    need(rc==0 and b==b"tria-rs-web-1.0.0.tgz\n","actual single docs-only pack stdout")
    current_tar=read(ar);cur=tar(current_tar);need({n:M(x)for n,x in cur.items()}==expected and set(cur)==set(pack) and [n for n in sorted(cur)if cur[n]!=pack[n]]==["README.md"]and membermap(stage)==expected,"new actual 70 canonical members, exact69 original bytes")
    if run:b,s,rc=capture(e,"install",iv,consumer)
    else:b,s,rc=raw(e,"install",iv,consumer)
    need(rc==0 and membermap(pkgpath)==expected,"one actual offline consumer install with full literal inventory")
    receipt=dict(allExact=True,scope="R97 README-only exact repackage and isolated install",source=src,priorArchive=q["canonicalPackage"],priorReport=q["canonicalReport"],archive=M(current_tar),priorMembers=q["packageMembers"],currentMembers=expected,changedMembers=["README.md"],readmeBefore=BEFORE,readmeAfter=AFTER,installedBefore=expected,installedInventorySha256=H(C([[n,x["sha256"]]for n,x in sorted(expected.items())])),generated=q["source"]["generated"],emission=q["canonicalEmission"],noNewWasmBuild=True,noNewTypeScriptEmission=True,actualSinglePack=True,actualSingleOfflineInstall=True,preservedPriorInstalled579Actual=True)
    if run:dump(e/"package-recovery.json",receipt)
    else:need(L(read(e/"package-recovery.json"))==receipt,"literal current package receipt plus after installed inventory")
    return q,fs,receipt
def readme(r,e,run):
    argv=["node","--test","--test-reporter=tap","--test-name-pattern=^"+TARGET+"$","packages/tria-web/test/readme.test.mjs"]
    if run:b,s,rc=capture(e,"readme",argv,r)
    else:b,s,rc=raw(e,"readme",argv,r)
    need(rc==0 and not s,"actual targeted README test exit0");text=b.decode();ls=text.splitlines()
    testsrc=read(r/"packages/tria-web/test/readme.test.mjs");need(testsrc==show(r,O,"packages/tria-web/test/readme.test.mjs")==show(r,V,"packages/tria-web/test/readme.test.mjs") and b'assert.equal(errors, "");'in testsrc and b'assert.match(typecheck(compiler(), sources), /wrong\\.ts.*metalness/);'in testsrc,"literal unchanged README assertion and independent intentional wrong.ts rejection")
    names=re.findall(r'^test\("([^"]+)"',testsrc.decode(),re.M);other=[x for x in names if x!=TARGET];need(len(names)==10,"exact retained frozen README fixture ten names")
    oks=re.findall(r"(?m)^ok (\d+) - (.+)$",text);need(not re.search(r"(?m)^not ok ",text)and ls.count("TAP version 13")==1,"actual only targeted TAP no failures")
    got=[];skips=[]
    for i,(_,n)in enumerate(oks,1):
        need(oks[i-1][0]==str(i),"exact actual TAP order")
        if n==TARGET:got.append(n)
        else:
            ck=re.fullmatch(r"(.+) # SKIP test name does not match pattern",n);need(ck is not None and ck[1]in other,"only literal selector-skipped unrelated test");skips.append(ck[1])
    need(got==[TARGET] and (skips==[]and len(oks)==1 or skips==other and len(oks)==10),"one exact selected actual pass, other original names only filtered/skipped")
    for k,v in (("tests",len(oks)),("suites",0),("pass",1),("fail",0),("cancelled",0),("skipped",len(skips)),("todo",0)):
        need([x for x in ls if x.startswith("# "+k+" ")]==["# "+k+" "+str(v)],"exact targeted README actual totals "+k)
    need(ls.count("1.."+str(len(oks)))==1,"exact targeted TAP plan")
    v=dict(allExact=True,selected=TARGET,actualPass=1,selectedSkipped=False,otherFrozenNames=other,actualSelectorSkipped=skips,actualSelectorFiltered=[x for x in other if x not in skips],originalInternalWrongTsNegativeRetained=True,exactOriginalTestSource=M(testsrc),raw=M(b),stderr=M(s),exit=rc,fullSourceSuiteRerun=False)
    if run:dump(e/"readme-join.json",v)
    else:need(L(read(e/"readme-join.json"))==v,"exact actual targeted README receipt")
    return v
def fixture(r,consumer,name,expected):
    original=read(r/"packages/tria-web/test"/name)
    replacements=(
        (b'"../src/index.ts"',b'"@tria-rs/web"'),
        (b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
        (b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
        (b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
        (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),
        (b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'))
    b=original
    for x,y in replacements:need(b.count(x)==1 and y not in b,"exact one literal packed route");b=b.replace(x,y)
    rev=b
    for x,y in reversed(replacements):need(rev.count(y)==1,"exact inverse route");rev=rev.replace(y,x)
    need(rev==original and H(b)==expected,"literal six route inverse and frozen canonical adaptation")
    return b
def sdk(r,e,old,work,run):
    q,fs,pr=pkg(r,e,old,work,False);consumer=work/"r97-web-recovery-consumer";o=e/"part-batch";name="r97-part-batch.test.mjs";T="r97-part-batch.types.ts";compiler=r/"packages/tria-web/node_modules/typescript/bin/tsc";g=runpy.run_path(str(r/"scripts/verify-r97-part-batch.py"),run_name="r97_recovery_sdk")
    need(H(read(r/"scripts/verify-r97-part-batch.py"))=="41ee131c494360fc8aa74c07bb19eb5b77625b6678287717cbeed074a6ecf5d4","exact original frozen SDK guard")
    sl=fs[E0+"sdk.log"].decode().splitlines();oldrep=L(fs[E0+"npm/web-package-report.json"]);w=oldrep["partBatchWitness"];texts=[x.removeprefix("R97_PART_BATCH_WEB ")for x in sl if x.startswith("R97_PART_BATCH_WEB ")];rows=[g["L"](x)for x in texts]
    controls=[x for x in rows if x["case"]=="control"];oldrows=[]
    for x in controls:
        oldrows.append(x)
        for case in ("atomic","denials","transport"):oldrows.append(dict(entry=x["entry"],goldDigest=g["gd"](x["gold"]),case=case+"-absent",types=["undefined","undefined"],unchanged=True,errorClass="TypeError",rawErrorClass="TypeError"))
    need(H(C(controls))=="09b07be808a4f4f7a17bd8b41eed5e0f41e6cf79f81743cf8b0db53132892da1" and H(C(oldrows))=="8febb1119e6f5f359d2042ff3065ba7d5778504f7a9e485dfd618191a3209255","exact original old SDK actual controls from admitted immutable witness")
    prior=dict(classification="confirmed_guarded_red",tests=8,positive=2,guardedRed=6,controls=controls,witnesses=oldrows)
    want=[en+": R97 "+t for en in g["ENTRIES"]for t in g["TITLES"]];named=[m[1]for l in sl if(m:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",l))and m[1]in want]
    need(named==want and len(rows)==8 and g["rows_validate"](rows,"green",prior)==controls and rows==w["markers"] and H(C(rows))==w["markerRowsSha256"] and H("\n".join(texts).encode())==w["rawMarkerSha256"],"actual historical V1 eight current source positives, original whole rc1 preserved")
    bb=[x for x in re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",fs[E0+"npm-consumer.log"].decode())if "# R97_PART_BATCH_WEB "in x]
    need(len(bb)==1 and g["node"](bb[0].encode(),0,"green",prior)["witnesses"]==rows,"original actual installed SDK eight literal")
    inst=fixture(r,consumer,name,w["installedFixtureSha256"]);argv=["node","--test","--test-reporter=tap",name]
    if run:
        need(not o.exists()and not (consumer/name).exists(),"new isolated focused SDK observation");o.mkdir();(consumer/name).write_bytes(inst)
        b,s,rc=capture(o,"installed",argv,consumer)
    else:
        need(read(consumer/name)==inst,"literal installed adapter");b,s,rc=raw(o,"installed",argv,consumer)
    need(rc==0 and not s,"actual new targeted installed SDK eight");observed=g["node"](b,rc,"green",prior)
    logical=[x.removeprefix("# R97_PART_BATCH_WEB ")for x in b.decode().splitlines()if x.startswith("# R97_PART_BATCH_WEB ")]
    need(logical==texts and observed["witnesses"]==rows,"literal complete new installed raw SDK matches V1 source")
    source_strict={};fixturepath=r/"packages/tria-web/test"/T;strictdir=work/"r97-sdk-readme-source-types"
    if run:strictdir.mkdir()
    for mode,module in (("Bundler","ESNext"),("NodeNext","NodeNext")):
        n="source-type-"+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[],paths={"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")]}),files=[str(fixturepath)])
        av=["node",compiler,"--project",strictdir/(n+".json"),"--pretty","false"]
        if run:
            dump(o/(n+".json"),cfg);dump(strictdir/(n+".json"),cfg);b0,s0,c0=capture(o,n,av,strictdir)
        else:
            need(L(read(o/(n+".json")))==cfg==L(read(strictdir/(n+".json"))),"literal source strict config");b0,s0,c0=raw(o,n,av,strictdir)
        need(c0==0 and not s0,"actual new focused SDK strict "+mode);v0=g["types"](b0,c0,"green");source_strict[mode]=v0
        if run:dump(o/(n+".receipt.json"),v0)
        else:need(L(read(o/(n+".receipt.json")))==v0,"actual focused strict receipt literal "+mode)
    j=dict(allExact=True,sourceTests=8,installedTests=8,sourceActualRunV1=True,originalWholeWebV1FailureRetained=True,sourceActualWholePassed=946,sourceActualWholeFailed=1,sourceActualWholeExit=1,noNewOwnerSourceRuntime=True,sourceOriginal=M(fs[E0+"sdk.log"]),originalInstalledTap=M(bb[0].encode()),newInstalled=M(b),newInstalledReceipt=observed,allEightRawSourceAndNewInstalledExact=True,originalOldControlsExact=True,originalSharedNodeWholeFailureRetained=True,canonicalWitnessPrior=w,sourceStrict=source_strict,sourceStrictModes=["Bundler","NodeNext"],priorInstalledStrict=w["types"],priorInstalledStrictCarriedBy69IdenticalPackageMembers=True,newInstalledStrictRuntimeExecuted=False,sourceFixture=M(read(r/"packages/tria-web/test"/name)),installedFixture=M(inst),typeFixture=M(read(fixturepath)),packageRecovery=M(read(e/"package-recovery.json")),archive=pr["archive"],noNewOwnerBuild=True,noNewOwnerPack=True,noNewOwnerCompilerInstall=True)
    if run:dump(o/"part-batch-join.json",j);dump(o/"manifest.json",{n:M(v)for n,v in contents(o).items()})
    else:need(j==L(read(o/"part-batch-join.json"))and L(read(o/"manifest.json"))=={n:M(v)for n,v in contents(o).items()if n!="manifest.json"},"literal current SDK owner full raw manifest")
    return j
def finish(r,e,old,work,run):
    q,fs,pr=pkg(r,e,old,work,False);rd=readme(r,e,False);sj=sdk(r,e,old,work,False)
    vfile=e/"vox-import/vox-import-join.json";vj=L(read(vfile))
    # Exact VOX adapter own hard replays its raw separately. Global final joins
    # only literal original source, current focused installed, two missing strict modes.
    need(vj["allExact"]and vj["sourceTests"]==vj["installedTests"]==8 and vj["sourceActualRunV1"]and vj["originalWholeWebV1FailureRetained"]and vj["sourceActualWholePassed"]==946 and vj["sourceActualWholeFailed"]==1 and vj["sourceActualWholeExit"]==1 and vj["noNewOwnerSourceRuntime"]and vj["currentReadmeRecovery"],"mandatory distinct VOX current targeted owner never broad V1 replay")
    oldrep=L(fs[E0+"npm/web-package-report.json"]);vw=oldrep["voxImportWitness"]
    need(vj["markers"]==vw["markers"]and vj["markerRowsSha256"]==vw["markerRowsSha256"]and vj["physicalMarkerRows"]==52 and vj["sourceRawMarkerSha256"]==vj["installedRawMarkerSha256"]==vw["rawMarkerSha256"] and vj["sourceProjection"]==q["voxSourceProjection"] and vj["packageRecovery"]==M(read(e/"package-recovery.json")) and vj["archive"]==pr["archive"] and vj["originalArchive"]==q["canonicalPackage"] and vj["originalReport"]==q["canonicalReport"]and vj["sdkEmission"]==q["canonicalEmission"]and vj["sdkLog"]==M(fs[E0+"sdk.log"])and vj["sdkExit"]==M(fs[E0+"sdk.exit"])and vj["installedLog"]==M(read(e/"vox-import/installed.stdout"))and vj["installedExit"]==M(read(e/"vox-import/installed.exit")), "exact current VOX original source and new targeted installed/package joins")
    need(vj["installedStrict"]==vw["types"]and vj["sourceStrictModes"]==["Bundler","NodeNext"]and set(vj["sourceStrict"])=={"Bundler","NodeNext"} and all(vj[k] is True for k in ("allFourStrictPassed","originalV1FailureRetained","targetedV2ActualSuccess","noNewOwnerWebBuild","noNewOwnerPack","noNewOwnerCompilerInstall","originalInstalledStrictCarriedExact","noNewInstalledStrictRuntime","actualCurrentInstalled8","originalCanonical579Retained")),"exact VOX focused source both modes and historical installed strict carry, no repeat")
    need(vj["sourceFixture"]==M(read(r/"packages/tria-web/test/r97-vox-import.test.mjs"))and vj["typeFixture"]==M(read(r/"packages/tria-web/test/r97-vox-import.types.ts")),"exact frozen VOX source/type fixture")
    root=r/"packages/tria-web";tools=(("compiler-install",["npm","ci","--prefix",str(root),"--ignore-scripts","--no-audit","--no-fund"],None),("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("tsc-version",["node",root/"node_modules/typescript/bin/tsc","--version"],b"Version 6.0.2\n"))
    for n,av,want in tools:
        bb,ss,rc=raw(e,n,av,r);need(rc==0 and (want is None or bb==want and not ss),"actual one current locked compiler setup "+n)
    need(sj["allExact"]and rd["allExact"],"SDK and README true actual joins")
    receipt=dict(schema="tria-r97-web-readme-targeted-recovery",allExact=True,source=pr["source"],originalV1IndependentPartial=PRIOR,originalV1Archive=q["original"],originalV1WholeFailureRetained=True,originalV1SourceTests=947,originalV1SourcePassed=946,originalV1SourceFailed=1,targetedCurrentReadmeActualPass=1,retainedSourcePositiveCoverage=946,all947ContractCasesAdmittedAcrossDistinctRuns=True,noNewFullSourceSuite=True,newWhole947Executed=False,originalV1InstalledTests=579,originalV1InstalledTapBlocks=76,originalV1InstalledStrictFixtures=66,targetedCurrentInstalledSdk=8,targetedCurrentInstalledVox=8,allOriginal69OtherPackageMembersLiteral=True,newWholeInstalled579Executed=False,originalActualGpuStrictCarried=True,originalActualStandaloneStrictCarried=True,originalActualWebCompileCarried=True,originalActualTypeScriptEmission30Carried=True,newWasmBuild=False,newTypeScriptEmission=False,newCanonicalDocsOnlyPack=True,newOneOfflineInstall=True,priorOriginal109AdmittedByV1=True,priorR97OldSdkAndVoxActualRetained=True,currentGenerated=pr["generated"],originalCanonicalEmission=pr["emission"],priorCanonicalReport=pr["priorReport"],currentPackageRecovery=M(read(e/"package-recovery.json")),currentPackageArchive=pr["archive"],currentReadmeJoin=M(read(e/"readme-join.json")),currentSdkOwner=M(read(e/"part-batch/part-batch-join.json")),currentVoxOwner=M(read(vfile)),installedInventoryAfter=membermap(work/"r97-web-recovery-consumer/node_modules/@tria-rs/web"))
    need(receipt["installedInventoryAfter"]==pr["currentMembers"],"full after current package70 original literal69 plus README")
    if run:dump(e/"recovery-join.json",receipt);dump(e/"manifest.json",{n:M(v)for n,v in contents(e).items()})
    else:need(L(read(e/"recovery-join.json"))==receipt and L(read(e/"manifest.json"))=={n:M(v)for n,v in contents(e).items()if n!="manifest.json"},"final exact current recovery manifest and scoped join")
    print(json.dumps(receipt,sort_keys=True))
def main():
    p=argparse.ArgumentParser();p.add_argument("mode",choices=("stage","setup","pack","readme","sdk","join","hard"))
    for n in ("repo","evidence","prior","work"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();e=a.evidence.resolve();old=a.prior.resolve();work=a.work.resolve()
    if a.mode=="stage":stage(r,e,old,work)
    elif a.mode=="setup":setup(r,e)
    elif a.mode=="pack":pkg(r,e,old,work,True)
    elif a.mode=="readme":readme(r,e,True)
    elif a.mode=="sdk":sdk(r,e,old,work,True)
    elif a.mode=="join":finish(r,e,old,work,True)
    elif a.mode=="hard":finish(r,e,old,work,False)
if __name__=="__main__":main()
