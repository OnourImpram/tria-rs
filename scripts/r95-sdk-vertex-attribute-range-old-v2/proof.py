#!/usr/bin/env python3
"""Targeted R95 old SDK continuation: only three previously unobserved strict modes.
Read original V1 Node archive, preserve its whole failure, no repeated Node tests.
"""
import argparse,runpy,shutil
from pathlib import Path
import sys
OWNER="scripts/r95-sdk-vertex-attribute-range-old"
NEW="scripts/r95-sdk-vertex-attribute-range-old-v2"
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"r95-sdk-vertex-attribute-range-old"))
from common import *
from verify_prior_fresh import verify
V1="13d5c0e9ad16fde2a9d873ceeb3236c366701212"
V1TREE="6079cd90dd5b9ccda58c9077bca73fd6e39859f9"
CANON="e0ac98b310f71cc1a9965a564c9c57d208a52043"
CT="fbc1d1b15370dd1ee43030f994654a14009f5b40"
V2_CANON="7d15aded588f780d98c9562ab13826fd7a444203"
V2_TREE="c26c92f4cf0bc4837676e65caf8d18ca364766fb"
F="r95-vertex-attribute-range.test.mjs"
T="r95-vertex-attribute-range.types.ts"
ROUTES=[('"../src/index.ts"','"@tria-rs/web"'),('"../src/gpu.ts"','"@tria-rs/web/gpu"'),('"../wasm/tria_wasm.js"','"@tria-rs/web/wasm/tria_wasm.js"'),('"../wasm/tria_wasm_gpu.js"','"@tria-rs/web/wasm/tria_wasm_gpu.js"'),('"../wasm/tria_wasm_bg.wasm"','"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"'),('"../wasm/tria_wasm_gpu_bg.wasm"','"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"')]
HOST=Path("/home/runner/work/tria-rs/tria-rs")
TEMP=Path("/home/runner/work/_temp")
def command_names(n):return {n+x for x in (".stdout",".stderr",".exit",".command.json")}
def command_raw(f,n,argv,cwd,expected=None):
    b,e,c=f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"])
    need(f[n+".exit"]==(str(c)+"\n").encode() and load(f[n+".command.json"])==dict(argv=list(map(str,argv)),cwd=str(cwd),exit=c)and(expected is None or c==expected),"literal actual command/configured exit "+n)
    return b,e,c
def manifest(f,scope):
    need(load(f["manifest.json"])==dict(scope=scope,files={n:M(b)for n,b in f.items()if n!="manifest.json"}),"exact complete raw manifest")
def frozen_source(r):
    n=r/NEW/"prior-v1-pins.json";b=n.read_bytes()
    need(M(b)==dict(bytes=15827,sha256="66a8b56b03b4185af626b1976d5e2b97ac9b43992589eafe52591668249eabe7"),"exact independent original partial pins")
    p=load(b);v=p["originalV1"];head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(head!=V1 and v["helper"]==V1 and v["helperTree"]==V1TREE and v["canonical"]==CANON and v["canonicalTree"]==CT and v["wholeNodeConclusion"]=="failure" and v["run"]==52577234163 and v["job"]==162684529656 and v["artifactId"]==18166434703,"exact original whole failure and distinct current helper")
    need(git(r,"rev-parse",V1+"^{tree}").decode().strip()==V1TREE and git(r,"show","-s","--format=%P",V1).decode().strip()==CANON and git(r,"rev-parse",CANON+"^{tree}").decode().strip()==CT and git(r,"rev-parse",V2_CANON+"^{tree}").decode().strip()==V2_TREE and git(r,"show","-s","--format=%P",V2_CANON).decode().strip()==CANON and git(r,"show","-s","--format=%P",head).decode().strip()==V2_CANON,"exact old helper and fixture-only V2 canonical child lineage, current sole effective canonical")
    need(set(git(r,"diff","--name-only",CANON,V2_CANON).decode().splitlines())=={"scripts/r95-studio-imported-transform/browser.cjs","scripts/r95-studio-imported-transform/verify-imported-transform.py"},"only two approved Studio fixture paths, no SDK or product changes")
    need(not git(r,"status","--porcelain","--untracked-files=all"),"exact clean current helper source")
    needed={OWNER+"/"+n for n in ("common.py","verify_prior_fresh.py","source-pins.json","prior-r94-scoped-pins.json","prior-r94-main-sdk-independent.json")}
    for n,q in p["originalHelperFiles"].items():
        raw=direct(r,V1,n);need(M(raw)==q,"literal direct immutable original V1 SDK helper "+n)
        if n in needed:need((r/n).read_bytes()==raw==direct(r,head,n),"literal single necessary copied SDK helper "+n)
        else:need(not (r/n).exists(),"unused original helper not copied "+n)
    need(set(n for n in git(r,"ls-tree","-r","--name-only",head,OWNER).decode().splitlines())==needed,"exact five necessary copied original helper files only")
    need(len(p["originalHelperFiles"])==10 and v["nativeAllExact"] and v["officialAllExact"] and v["setupAllExact"] and v["xyzIndependentNotRepeated"],"all prior separately admitted actual non-repeated scopes")
    old=read(r/OWNER/"source-pins.json")
    need(old["bound"] is True and old["canonical"]==CANON and old["canonicalTree"]==CT and old["acceptedMain"]==v["admittedMain"] and git(r,"show","-s","--format=%P",CANON).decode().strip()==old["acceptedMain"] and git(r,"rev-parse",old["acceptedMain"]+"^{tree}").decode().strip()==old["acceptedMainTree"],"literal admitted original canonical pin and accepted main")
    for n,q in old["fixtures"].items():
        raw=(r/n).read_bytes();need(M(raw)==q and raw==direct(r,CANON,n)==direct(r,V2_CANON,n)==direct(r,head,n),"all9 own and reciprocal fixture literal V1/V2 "+n)
    for n,q in old["retained"].items():
        raw=(r/n).read_bytes();need(M(raw)==q and raw==direct(r,old["acceptedMain"],n)==direct(r,CANON,n)==direct(r,V2_CANON,n)==direct(r,head,n),"all423 retained actual source literal "+n)
    need(len(old["fixtures"])==9 and len(old["retained"])==423,"complete own retained source closure")
    g="crates/tria-wasm/src/geometry.rs";raw=(r/g).read_bytes();pr=old["nativeProjection"];own=pr["ownDesired"].encode();other=pr["otherDesired"].encode();cp=raw.replace(other,b"",1);hp=cp.replace(own,b"",1)
    need(raw.count(own)==raw.count(other)==1 and M(raw)==pr["canonical"] and M(cp)==pr["compileProjected"] and M(hp)==pr["healthyProjected"] and cp[:raw.index(other)]+other+cp[raw.index(other):]==raw and hp[:cp.index(own)]+own+hp[cp.index(own):]==cp,"exact original native projection closure retained; no native rerun")
    pin=dict(head=head,tree=tree,canonical=V2_CANON,canonicalTree=V2_TREE,originalCanonical=CANON,originalCanonicalTree=CT,originalSdkSourcePins=old,all432SelectedSourceLiteral=True,originalNativeProjectionLiteral=True,onlyStudioFixtureDelta=True)
    return pin,p
def adapted(r):
    b=(r/"packages/tria-web/test"/F).read_bytes();s=b.decode();a=s
    for x,y in ROUTES:need(a.count(x)==1,"exact one source route");a=a.replace(x,y,1)
    rev=a
    for x,y in reversed(ROUTES):need(rev.count(y)==1,"exact one inverse route");rev=rev.replace(y,x,1)
    need(rev.encode()==b,"exact six-route inverse")
    return dict(source=M(b),installed=M(a.encode()),literalReplacements=6,inverseExact=True)
def strict_cfg(mode,module,fixture,source,pkg):
    c=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[]),files=[str(fixture)])
    if source:c["compilerOptions"]["paths"]={"@tria-rs/web":[str(pkg/"src/index.ts")],"@tria-rs/web/gpu":[str(pkg/"src/gpu.ts")]}
    return c
def absent_types(r,b,e,c,display):
    # Deliberately scoped helper-only recognition, not frozen test or guard edits.
    # The actual first Bundler source mode emitted TS2551 with this sole suggestion.
    need(c==2 and not e,"actual strict missing method exit and no unrelated stderr")
    want=[f"{display}({line},{col}): error TS2551: Property 'readAttributeRange' does not exist on type 'Geometries'. Did you mean 'readAttributes'?"for line,col in ((4,38),(5,40))]
    need(b==("\n".join(want)+"\n").encode(),"exact sole two missing-method TS2551 suggestions")
    src=(r/"packages/tria-web/test"/T).read_text().splitlines()
    need(all(src[line-1].count("readAttributeRange")==1 and src[line-1].index("readAttributeRange")+1==col for line,col in ((4,38),(5,40))),"literal frozen positive method spans")
    return dict(classification="confirmed_guarded_red",rc=2,diagnostics=[dict(line=line,column=col,code="TS2551",method="readAttributeRange",suggestion="readAttributes")for line,col in ((4,38),(5,40))],literalDiagnostics=want,stdout=M(b),stderr=M(e))
def compare_setup(r,prior_dir,setup_dir,current):
    q=verify(r,prior_dir);s=files(setup_dir)
    manifest(s,"R95 old SDK targeted V2 shared prior setup; one locked compiler install, no Web build or pack")
    need(load(s["source-pin.json"])==current and load(s["summary.json"])==dict(classification="no_gap_observed",lane="setup",failedGuards=[])and load(s["prior-fresh-verified.json"])==q and load(s["setup-join.json"])==dict(allExact=True,prior=q,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False),"one actual current shared setup exact")
    need(len(s)==21 and q["priorRawMembers"]==109 and q["priorPackageMembers"]==70 and len(q["priorPackageFiles"])==70 and q["acceptedMainCanonicalIdentityExact"],"exact prior109 and canonical70")
    return q
def replay_v1(r,v1dir,pin,p,q):
    f=files(v1dir);v=p["originalV1"];need(len(f)==37 and v["nodeMembers"]=={n:M(b)for n,b in sorted(f.items())},"all37 original V1 raw partial members exact")
    manifest(f,"R95 old actual bounded authored stored vertex attribute range node complete or partial")
    need(load(f["summary.json"])==dict(classification="inconclusive",failedGuards=["exact sole two absent-method positives"],lane="node",type="ValueError"),"original whole failure and exact original diagnostic refusal")
    oldpin=dict(head=V1,tree=V1TREE,**pin["originalSdkSourcePins"]);need(load(f["source-pin.json"])==oldpin,"literal original V1 source pin same canonical and retained closure")
    need(load(f["prior-package.json"])==q and load(f["installed-before.json"])==q["priorPackageFiles"] and load(f["fixture-adaptation.json"])==adapted(r),"original same accepted prior package and six literal routes")
    compiler=TEMP/"r95-old-ts/node_modules/typescript/bin/tsc";stage=TEMP/"r95-vertex-attribute-range-installed";consumer=stage/"consumer";pkg=HOST/"packages/tria-web"
    for n,a,b in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",compiler,"--version"],b"Version 6.0.2\n")):
        x,y,c=command_raw(f,n,a,HOST,0);need(x==b and not y,"original actual tool "+n)
    command_raw(f,"install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--package-lock=false",TEMP/"r95-prior-web-original/dist/r94-combined-fresh-web/npm/tria-rs-web-1.0.0.tgz"],consumer,0)
    g=guard(r);rows={}
    for n,cwd,fixture,key in (("source",HOST,pkg/"test"/F,"actualSource"),("installed",consumer,F,"actualInstalled")):
        b,e,c=command_raw(f,n,["node","--test","--test-reporter=tap",fixture],cwd,1);need(not e,"original actual no unexpected Node stderr")
        x=g["node"](b,c,"red");a=p[key];need(x==load(f[n+".receipt.json"]) and M(f[n+".receipt.json"])==a["receipt"]and M(b)==a["stdout"] and x["positive"]==a["healthy"]==2 and x["guardedRed"]==a["missing"]==6 and H(C(x["witnesses"]))==a["witnessDigest"] and H(C(x["controls"]))==a["controlsDigest"],"original actual old Node positive/missing and full raw exact "+n)
        rows[n]=x
    need(rows["source"]["witnesses"]==rows["installed"]["witnesses"] and rows["source"]["controls"]==rows["installed"]["controls"],"original both Node routes all eight literal, never reobserved")
    fixture=pkg/"test"/T;n="source-type-Bundler";cfg=strict_cfg("Bundler","ESNext",fixture,True,pkg)
    need(cfg==load(f[n+".json"])==p["actualStrictBundler"]["config"],"original exact actual strict Bundler config")
    b,e,c=command_raw(f,n,["node",compiler,"--project",stage/(n+".json"),"--pretty","false"],stage,2)
    original=p["actualStrictBundler"];need(M(b)==original["raw"]and load(f[n+".command.json"])==original["command"]and original["literalDiagnostics"]==b.decode().splitlines(),"all original raw Bundler evidence exact")
    refused=False
    try:g["types"](b,c,"red")
    except ValueError as ex:need(str(ex)==original["originalGuardRefusal"],"literal original frozen guard refusal");refused=True
    need(refused,"original V1 failed helper not rewritten or forgiven")
    a=absent_types(r,b,e,c,"../../tria-rs/tria-rs/packages/tria-web/test/"+T)
    need(a["literalDiagnostics"]==original["literalDiagnostics"]and original["code"]=="TS2551"and not any(n in f for n in ("source-type-NodeNext.stdout","type-Bundler.stdout","type-NodeNext.stdout","installed-after.json","node-join.json")),"exact first mode alone and three unobserved modes plus absent V1 after")
    return dict(all37OriginalExact=True,original=v,actualSourceReceipt=p["actualSource"],actualInstalledReceipt=p["actualInstalled"],originalBundler=a,originalGuardRefusal=original["originalGuardRefusal"],bothNodeRoutesAllEightLiteral=True,oldNodeWholeFailurePreserved=True,newSourceNodeRuntime=False,newInstalledNodeRuntime=False,originalInstalledAfterNotObserved=True)
def current_tools(r,o,f=None):
    for n,a,b in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n")):
        x,y,c=capture(o,n,a,r)if f is None else command_raw(f,n,a,r,0);need(c==0 and x==b and not y,"actual current pinned tool "+n)
def current(r,o,pin,p,q,archive,setup,compiler_dir,stage,past,f=None):
    compiler=compiler_dir/"node_modules/typescript/bin/tsc";consumer=stage/"consumer";pkg=r/"packages/tria-web";expected={"source-pin.json","prior-v1-replay.json","prior-package.json","fixture-adaptation.json","installed-before.json","installed-after.json","continuation-join.json","summary.json","manifest.json"}
    expected|=command_names("node-version")|command_names("npm-version")
    def cap(n,argv,cwd,w):
        expected.update(command_names(n));return capture(o,n,argv,cwd)if f is None else command_raw(f,n,argv,cwd,w)
    b,e,c=cap("typescript-version",["node",compiler,"--version"],r,0);need(c==0 and not e and b==b"Version 6.0.2\n","one exact current shared compiler")
    adapt=adapted(r)
    if f is None:
        dump(o/"prior-v1-replay.json",past);dump(o/"prior-package.json",q);dump(o/"fixture-adaptation.json",adapt)
        need(not stage.exists()and not stage.is_relative_to(r),"new isolated install consumer");stage.mkdir(parents=True);consumer.mkdir();(consumer/"package.json").write_text('{"name":"r95-vertex-attribute-range-old-v2-consumer","version":"1.0.0","private":true,"type":"module"}\n')
    else:need(load(f["prior-v1-replay.json"])==past and load(f["prior-package.json"])==q and load(f["fixture-adaptation.json"])==adapt,"archived prior actual replay unchanged")
    b,e,c=cap("install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--package-lock=false",archive],consumer,0);need(c==0,"one actual exact prior canonical package installation")
    ip=consumer/"node_modules/@tria-rs/web";before=raw_map(ip)if f is None else load(f["installed-before.json"]);need(before==q["priorPackageFiles"]and len(before)==70,"all70 exact current package before")
    if f is None:dump(o/"installed-before.json",before);shutil.copyfile(pkg/"test"/T,consumer/T)
    results={}
    for n,cwd,fixture,mode,module,src,display in (
        ("source-type-NodeNext",stage,pkg/"test"/T,"NodeNext","NodeNext",True,"../../tria-rs/tria-rs/packages/tria-web/test/"+T),
        ("type-Bundler",consumer,consumer/T,"Bundler","ESNext",False,T),
        ("type-NodeNext",consumer,consumer/T,"NodeNext","NodeNext",False,T)):
        cfg=strict_cfg(mode,module,fixture,src,pkg);expected|={n+".json",n+".receipt.json"}
        if f is None:dump(cwd/(n+".json"),cfg);dump(o/(n+".json"),cfg)
        else:need(load(f[n+".json"])==cfg,"exact current missing strict config "+n)
        b,e,c=cap(n,["node",compiler,"--project",cwd/(n+".json"),"--pretty","false"],cwd,2);x=absent_types(r,b,e,c,display)
        if f is None:dump(o/(n+".receipt.json"),x)
        else:need(load(f[n+".receipt.json"])==x,"literal current missing strict receipt "+n)
        results[n]=x
    after=raw_map(ip)if f is None else load(f["installed-after.json"])
    need(before==after==q["priorPackageFiles"]and len(results)==3 and frozen_source(r)[0]==pin,"literal all70 current before/after and exact canonical source restored")
    # All four strict modes genuinely observed across two separate actual runs;
    # no claim that original V1 had after inventory or whole Node success.
    join=dict(allExact=True,originalV1NodeWholeFailureRetained=True,actualV1SourceInstalledRowsExact=True,actualV1SourceBundlerExact=True,actualNewStrictModes=results,allFourStrictMissingOnly=True,sourceAndInstalledHealthy=2,sourceAndInstalledIntentionalRed=6,threeNewStrictOnly=True,currentInstalledBeforeAfterExact=True,originalInstalledAfterNotObserved=True,oneCurrentLockedCompiler=True,oneCurrentCanonicalInstall=True,newSourceNodeRuntime=False,newInstalledNodeRuntime=False,newWebBuild=False,newPack=False,noNativeOfficialOrXyzRepeat=True)
    if f is None:dump(o/"installed-after.json",after);dump(o/"continuation-join.json",join)
    else:need(load(f["continuation-join.json"])==join and set(f)==expected,"exact complete current V2 continuation inventory")
    return join
def main():
    a=argparse.ArgumentParser();a.add_argument("action",choices=("run","verify"))
    for n in ("repo","out","prior","setup","compiler-dir","stage","original-v1"):a.add_argument("--"+n,type=Path,required=True)
    v=a.parse_args();r=v.repo.resolve();o=v.out.resolve()
    scope="R95 old actual SDK V2 missing strict-only continuation with original failed V1 raw replay"
    def refs():
        pin,p=frozen_source(r);q=compare_setup(r,v.prior.resolve(),v.setup.resolve(),pin);past=replay_v1(r,v.original_v1.resolve(),pin,p,q);archive=v.prior.resolve()/"dist/r94-combined-fresh-web/npm/tria-rs-web-1.0.0.tgz"
        return pin,p,q,past,archive
    if v.action=="verify":
        pin,p,q,past,archive=refs();f=files(o);manifest(f,scope)
        need(load(f["source-pin.json"])==pin and load(f["summary.json"])==dict(classification="confirmed_guarded_red",lane="node-v2",failedGuards=[]),"actual current V2 continuation success")
        current_tools(r,o,f);current(r,o,pin,p,q,archive,v.setup.resolve(),v.compiler_dir.resolve(),v.stage.resolve(),past,f)
        print(json.dumps(dict(allExact=True,lane="node-v2",rawMembers=len(f),manifest=M(f["manifest.json"]),summary=M(f["summary.json"])),sort_keys=True));return
    isolated(r,o);rc=1
    try:
        pin,p,q,past,archive=refs();dump(o/"source-pin.json",pin);current_tools(r,o);current(r,o,pin,p,q,archive,v.setup.resolve(),v.compiler_dir.resolve(),v.stage.resolve(),past);mark(o,"node-v2","confirmed_guarded_red");rc=0
    except Exception as ex:mark(o,"node-v2","inconclusive",ex)
    finally:dump(o/"manifest.json",dict(scope=scope,files={n:M(b)for n,b in files(o).items()if n!="manifest.json"}))
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
