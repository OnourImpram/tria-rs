#!/usr/bin/env python3
"""Join actual current R85 draw-surface source focused and canonical installed package raw evidence."""
import argparse,base64,hashlib,io,json,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def unique(xs):
    d={}
    for k,v in xs:need(k not in d,"duplicate key "+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def dump(p,o):p.write_text(json.dumps(o,indent=2,sort_keys=True)+"\n")
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def direct(r,rev,n):return git(r,"show",rev+":"+n)
def files(root):
    d={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe actual evidence path")
        if p.is_file():d[p.relative_to(root).as_posix()]=p.read_bytes()
    need(len(d)==len({x.casefold() for x in d}),"distinct evidence")
    return d
def capture(out,n,args,cwd):
    args=list(map(str,args))
    try:p=subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False);rc,b,e=p.returncode,p.stdout,p.stderr
    except OSError as x:rc,b,e=127,b"",str(x).encode()
    (out/(n+".stdout")).write_bytes(b);(out/(n+".stderr")).write_bytes(e);(out/(n+".exit")).write_text(str(rc)+"\n")
    dump(out/(n+".command.json"),dict(argv=args,cwd=str(cwd),exit=rc))
    return rc,b,e
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","old","suite","compiler","out","work"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();out=a.out.resolve();suite=a.suite.resolve();work=a.work.resolve()
    need(not out.exists() and not work.exists() and not work.is_relative_to(r),"fresh scoped evidence and work")
    out.mkdir(parents=True);work.mkdir(parents=True);rc=1
    try:
        here=r/"scripts/r85-sdk-draw-surface-corrected";pins=load((here/"web-source-pins.json").read_bytes());chain=pins["chain"]
        need(len(chain)==4 and chain[-2]==["e00dd0023de51a1d83e3312cd6192a28834837be","417aad37655f39eddec0a234da9860e6936208c7"] and chain[-1]==["457442ffcc8a72b912d4af3f8e7e06dae65bce15","1655d5948d62fb8326de259f311009637efb0588"],"exact direct normalized/preformat/canonical/accepted lineage")
        head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
        need(git(r,"show","-s","--format=%P","HEAD").decode().strip()==chain[0][0],"helper sole normalized parent")
        for j,(commit,t) in enumerate(chain):
            need(git(r,"rev-parse",commit+"^{tree}").decode().strip()==t,"exact lineage tree")
            if j+1<len(chain):need(git(r,"show","-s","--format=%P",commit).decode().strip()==chain[j+1][0],"exact lineage parent")
        for n,v in pins["files"].items():
            b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),"exact current normalized source "+n)
        g={"__name__":"r85_corrected_guard"};gp=r/"scripts/verify-r85-draw-surface.py";exec(compile(gp.read_bytes(),str(gp),"exec"),g)
        expected=load((here/"old-web-actual.json").read_bytes());old=files(a.old)
        need(expected["origin"]["run"]==52265352413 and expected["origin"]["job"]==161628929147 and expected["origin"]["artifact"]==18038695807 and expected["origin"]["conclusion"]=="success" and expected["origin"]["wholeRunConclusion"]=="failure","exact successful R85 V1 Node producer in failed whole run")
        need(load(old["source-pin.json"])==expected["origin"]["source"]==pins["oldWebIdentity"],"exact old actual source pin")
        # V1 Node/official fixtures unchanged in V2; sole SDK sibling change
        # is the qualified call in the desired native test.
        for n,m in expected["origin"]["source"]["fixtures"].items():
            b=direct(r,chain[-2][0],n)
            if n.endswith("r85_draw_surface_tests.rs"):
                qualified=b"super::r85_draw_surface_controls::posed()";need(b.count(qualified)==1 and M(b)==dict(bytes=4476,sha256="5e3b8e0e9d53cd64242f742a1ad4817c958a10f591f855a48ce7f9c2b9f05ef2"),"exact V2 desired-only fixture qualifier");b=b.replace(qualified,b"posed()",1)
            need(M(b)==m,"exact frozen V1 fixture identity (sole V2 native qualifier inverted) "+n)
        need(expected["v1NativeFailure"]==dict(original=dict(bytes=16274,sha256="78ef3444bfac4ed62e9c72725b76a099ca593fff1a5b64c47366f88be739684b"),independentReceipt=dict(bytes=5802,sha256="eb4c2a6785869721da5e78202c175458c36177a48e03feb9830029fe787d6a71"),classification="inconclusive",conclusion="failure"),"never admit original failed V1 native lane")
        need({n:M(b) for n,b in old.items()}==expected["members"] and len(old)==60,"all60 exact admitted old Node original")
        need(load(old["manifest.json"])["files"]=={n:M(b) for n,b in old.items() if n!="manifest.json"} and load(old["summary.json"])==dict(classification="confirmed_guarded_red",lane="node",failedGuards=[]),"old actual manifest/summary")
        need(set(expected["actualSourceInstalled"])=={"source","installed"} and set(expected["actualStrictFour"])=={"source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext"},"all four actual old strict source/installed modes retained")
        for name,v in {**expected["actualSourceInstalled"],**expected["actualStrictFour"]}.items():
            b,e,c=old[name+".stdout"],old[name+".stderr"],int(old[name+".exit"]);need(not e,"actual old stderr empty")
            row=g["node"](b,c,"red") if name in ("source","installed") else g["types"](b,c,"red")
            row.update(exitSha256=H(old[name+".exit"]),stderrBytes=len(e),stderrSha256=H(e))
            need(row==v==load(old[name+".receipt.json"]),"old actual raw receipt "+name)
        retained=lambda raw:[x.decode() for x in raw.splitlines() if x.startswith(b"# R85_DRAW_SURFACE ") and load(x[len(b"# R85_DRAW_SURFACE "):])["case"]=="control"]
        need(len(expected["healthyLiteralRaw"])==2 and retained(old["source.stdout"])==retained(old["installed.stdout"])==expected["healthyLiteralRaw"],"both exact admitted old source and installed healthy literal markers")
        official=expected["official"];raw=base64.b64decode(official["rawStdoutBase64"],validate=True)
        need((official["run"],official["job"],official["artifact"],official["conclusion"])==(52265352413,161628928984,18037872867,"success") and official["wholeRunConclusion"]=="failure" and M(raw)==official["members"]["oracle.stdout"] and official["rawStderr"]==M(b"") and g["official"](raw,official["exit"])==official["receipt"],"genuine admitted r188 full/crop reference retained, all nine original ordered face/triplet/weight rows")
        dump(out/"official-old-reference.json",official)
        need(load(old["prior-package.json"])==expected["sameOldPackage"] and load(old["installed-before.json"])==load(old["installed-after.json"]),"admitted actual prior70 unchanged across old source/installed")
        dump(out/"old-node-origin.json",expected["origin"])
        dump(out/"source-pin.json",dict(head=head,tree=tree,chain=chain,files=pins["files"],oldSourceSame=pins["oldWebIdentity"]))
        # Reuse the one canonical producer compiler, never install another compiler.
        compiler=a.compiler.resolve()
        tsc=compiler/"node_modules/typescript/bin/tsc"
        for name,args,v in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",tsc,"--version"],b"Version 6.0.2\n")):
            c,b,e=capture(out,name,args,r);need(c==0 and b==v and not e,"pinned actual "+name)
        for n in ("sdk.exit","npm-consumer.exit"):need((suite/n).read_bytes()==b"0\n","successful complete canonical suite")
        sdk=(suite/"sdk.log").read_bytes();npm=(suite/"npm-consumer.log").read_bytes()
        sr=[load(x.removeprefix(b"R85_DRAW_SURFACE ")) for x in sdk.splitlines() if x.startswith(b"R85_DRAW_SURFACE ")]
        need(sr==g["cases"]("green"),"all8 actual full SDK source marker rows")
        fixture=r/"packages/tria-web/test/r85-draw-surface.test.mjs"
        c,b,e=capture(out,"source",["node","--test","--test-reporter=tap",fixture],r);need(not e,"focused source actual empty stderr")
        source=g["node"](b,c,"green",expected["actualSourceInstalled"]["source"])
        need(source["witnesses"]==sr,"focused actual source exactly full SDK marker rows")
        dump(out/"source.receipt.json",source)
        oldsrc=expected["actualSourceInstalled"]["source"];need(source["controls"]==oldsrc["controls"] and retained(b)==expected["healthyLiteralRaw"],"both actual retained old healthy source controls literal")
        dump(out/"source-suite-origin.json",dict(sdkLog=M(sdk),sdkExit=M((suite/"sdk.exit").read_bytes()),markers=sr,focusedStdout=M(b),actualFocusedCommand=True))
        # Canonical child TAP is preserved exactly as emitted by the one installed
        # package consumer, which merges its child stdout/stderr and has exit 0.
        # Do not invent a separate child stderr or second install/pack execution.
        blocks=re.findall(rb"^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm,re.M|re.S)
        matches=[x for x in blocks if b"# R85_DRAW_SURFACE " in x];need(len(matches)==1,"exact one canonical installed R85 TAP block")
        raw=matches[0];installed=g["node"](raw,0,"green",expected["actualSourceInstalled"]["installed"])
        need(installed["witnesses"]==sr and installed["controls"]==oldsrc["controls"] and retained(raw)==expected["healthyLiteralRaw"],"all8 canonical installed and both old literal retained markers")
        (out/"installed-canonical.stdout").write_bytes(raw);dump(out/"installed.receipt.json",installed)
        dump(out/"installed-origin.json",dict(kind="exact merged TAP stdout slice from successful canonical installed consumer",childExitDerivedFromCanonicalCheck=0,separateChildStderr=False,consumerExit=M((suite/"npm-consumer.exit").read_bytes()),consumerLog=M(npm),raw=M(raw)))
        report=load((suite/"npm/web-package-report.json").read_bytes());w=report["drawSurfaceWitness"]
        need(w["cases"]==sr and w["tests"]==8 and w["sourceFixtureSha256"]==H(fixture.read_bytes())=="b938de9899e1036a73eb653f41e127f4f0a87d965a2d789d730474883fecb29d" and w["installedFixtureSha256"]=="2ea3373550f9c841e5a063255211f45fc6d2c0020e13e0f321a77e933914781d" and w["literalReplacements"]==6 and w["inverseExact"] is True,"exact canonical current witness/adaptation")
        tf=r/"packages/tria-web/test/r85-draw-surface.types.ts"
        need(w["types"]==dict(fixtureSha256=H(tf.read_bytes()),resolutions=["Bundler","NodeNext"]),"actual canonical installed strict type fixture both modes")
        need(b"Packed strict declarations passed: Bundler" in npm and b"Packed strict declarations passed: NodeNext" in npm,"actual installed strict output")
        ar=(suite/"npm/tria-rs-web-1.0.0.tgz").read_bytes()
        need(report["archiveSha256"]==H(ar) and report["archiveBytes"]==len(ar),"canonical exact tar identity")
        members={}
        with tarfile.open(fileobj=io.BytesIO(ar),mode="r:gz") as tar:
            for m in tar:
                p=PurePosixPath(m.name);need(m.isfile() and m.name.startswith("package/") and not p.is_absolute() and all(x not in ("",".","..") for x in p.parts),"safe exact package member")
                n=m.name.removeprefix("package/");need(n not in members,"distinct package member");members[n]=tar.extractfile(m).read()
        need(len(members)==70 and report["files"]==[dict(path=n,**M(b)) for n,b in sorted(members.items())],"all70 canonical package")
        need(members["dist/engine.d.ts"].count(b"pickDrawSurfaceHits(ray: Readonly<WorldRay>, maxDraws: number): DrawSurfacePickResult[];")==1 and members["dist/engine.d.ts"].count(b"pickDrawHits(ray: Readonly<WorldRay>, maxDraws: number): DrawPickResult[];")==1 and members["dist/engine.d.ts"].count(b"getViewMatrices(region?: CameraViewRegion): CameraViewMatrices;")==1 and all(b"TriaEngine" in members[f"dist/{n}.d.ts"] and b"export type * from" in members[f"dist/{n}.d.ts"] for n in ("index","gpu")),"actual additive draw surface and both retained draw/camera methods through both entries")
        need(b"export interface DrawSurfacePickResult extends DrawPickResult" in members["dist/types.d.ts"] and b"export interface DrawPickResult" in members["dist/types.d.ts"],"actual published named additive result type and prior type")
        strict={}
        for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"],allowImportingTsExtensions=True,paths={"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")]}),files=[str(tf)])
            n="source-type-"+res;p=work/(n+".json");dump(p,cfg);(out/(n+".json")).write_bytes(p.read_bytes())
            c,b,e=capture(out,n,["node",tsc,"--project",p,"--pretty","false"],work);need(not e,"exact strict source empty stderr")
            strict[res]=g["types"](b,c,"green");dump(out/(n+".receipt.json"),strict[res])
        dump(out/"draw-surface-join.json",dict(allExact=True,allEightCases=True,source=source,installed=installed,priorExactControls=True,oldOfficialReferenceRetained=True,originalV1NativeFailureRetained=True,rawPacketWords=15,oldRaw9FirstWordsExact=True,currentCanonicalWitness=w,strictModes=["Bundler","NodeNext"],strictSource=strict,installedOrigin=load((out/"installed-origin.json").read_bytes()),sourceOrigin=load((out/"source-suite-origin.json").read_bytes())))
        dump(out/"summary.json",dict(classification="no_gap_observed",lane="web"));rc=0
    except Exception as e:
        dump(out/"summary.json",dict(classification="inconclusive",lane="web",type=type(e).__name__,error=str(e)))
    finally:
        dump(out/"manifest.json",dict(scope="R85 supplemental corrected Web draw-surface supplemental nearest indexed draw surface proof; complete or partial actual",files={n:M(b) for n,b in files(out).items()}))
    print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
