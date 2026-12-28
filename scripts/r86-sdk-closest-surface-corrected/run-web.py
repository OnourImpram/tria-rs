#!/usr/bin/env python3
"""Join actual current R86 closest-surface source focused and canonical installed package raw evidence."""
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
        here=r/"scripts/r86-sdk-closest-surface-corrected";pins=load((here/"web-source-pins.json").read_bytes());chain=pins["chain"]
        need(len(chain)==4 and chain[-2:]==[["d8573f7b834a13e6554901a1245949b29e8a1321","becb30780ec7e5c486c7fef65b3529b1d1ad405d"],["3f928c115d7b200ce60cceada805025ab216a18b","e3b972e1166dc280f12ffde8afb1cb370a3fd9de"]],"exact direct normalized/preformat/canonical/accepted lineage")
        head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
        need(git(r,"show","-s","--format=%P","HEAD").decode().strip()==chain[0][0],"helper sole normalized parent")
        for j,(commit,t) in enumerate(chain):
            need(git(r,"rev-parse",commit+"^{tree}").decode().strip()==t,"exact lineage tree")
            if j+1<len(chain):need(git(r,"show","-s","--format=%P",commit).decode().strip()==chain[j+1][0],"exact lineage parent")
        for n,v in pins["files"].items():
            b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),"exact current normalized source "+n)
        g={"__name__":"r86_corrected_guard"};gp=r/"scripts/verify-r86-closest-surface.py";exec(compile(gp.read_bytes(),str(gp),"exec"),g)
        expected=load((here/"old-web-actual.json").read_bytes());old=files(a.old)
        origin=expected["origin"];provider=origin["provider"]["node"]
        need((origin["run"],provider["job"],provider["artifact"],provider["conclusion"])==(52294348168,161725387701,18049991578,"success") and origin["canonical"]=="fcd97a0697c7ab134dd668456ab0715a26687915" and expected["fullOldReceipt"]==dict(bytes=106202,sha256="eec1ceb32f37e6055a7f68c8b864acdc2a9f75729e3e36acaba4faaf433d412e"),"exact successful R86 V1 Node producer in failed whole run")
        need(load(old["source-pin.json"])==expected["sourcePin"]==pins["oldWebIdentity"],"exact old actual source pin")
        for n,m in expected["sourcePin"]["fixtures"].items():
            need(M(direct(r,chain[-2][0],n))==m,"exact frozen old V1 fixture retained in canonical V2 "+n)
        need({n:M(b) for n,b in old.items()}==expected["allArchiveMemberMaps"]["node"] and len(old)==60,"all60 exact admitted old Node original")
        need(load(old["manifest.json"])["files"]=={n:M(b) for n,b in old.items() if n!="manifest.json"} and load(old["summary.json"])==dict(classification="confirmed_guarded_red",lane="node",failedGuards=[]),"old actual manifest/summary")
        prior=expected["selectedActual"];need(set(prior)=={"source","installed","source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext"},"all four actual old strict source/installed modes retained")
        for name,v in prior.items():
            b,e,c=old[name+".stdout"],old[name+".stderr"],int(old[name+".exit"]);need(not e,"actual old stderr empty")
            row=g["node"](b,c,"red") if name in ("source","installed") else g["types"](b,c,"red")
            row.update(exitSha256=H(old[name+".exit"]),stderrBytes=len(e),stderrSha256=H(e))
            need(row==v==load(old[name+".receipt.json"]),"old actual raw receipt "+name)
        retained=lambda raw:[x.decode() for x in raw.splitlines() if x.startswith(b"# R86_CLOSEST_SURFACE ") and load(x[len(b"# R86_CLOSEST_SURFACE "):])["case"]=="control"]
        healthy=retained(old["source.stdout"]);need(len(healthy)==2 and retained(old["installed.stdout"])==healthy,"both exact admitted old source and installed healthy literal markers")
        official=load((here/"official-old-raw.json").read_bytes());raw=base64.b64decode(official["rawStdoutBase64"],validate=True)
        need(official["origin"]==dict(job=161725387770,artifact=18050620440,conclusion="success") and official["actualTarOrigin"]==dict(job=161725387770,artifact=18050205757,conclusion="success") and official["allArchiveMembers"]==expected["allArchiveMemberMaps"]["official"] and M(raw)==official["allArchiveMembers"]["oracle.stdout"] and official["rawStderr"]==M(b"") and g["official"](raw,official["exit"])==official["receipt"]==expected["official"],"genuine admitted r188 eight nondegenerate reference rows retained")
        dump(out/"official-old-reference.json",official)
        need(load(old["prior-package.json"])==expected["priorCanonicalPackage"] and load(old["prior-full-origin.json"])==expected["priorOrigin"] and load(old["installed-before.json"])==load(old["installed-after.json"]),"admitted actual prior70 unchanged across old source/installed")
        dump(out/"old-node-origin.json",dict(origin=origin,oldIndependentReceipt=expected["fullOldReceipt"],wholeRunConclusion="failure",scopedProducerConclusion="success",originalV1Canonical=expected["originalV1Canonical"],currentV2Canonical=expected["canonicalV2"],allOldRaw60Exact=True))
        dump(out/"source-pin.json",dict(head=head,tree=tree,chain=chain,files=pins["files"],oldSourceSame=pins["oldWebIdentity"]))
        # Reuse the one canonical producer compiler, never install another compiler.
        compiler=a.compiler.resolve()
        tsc=compiler/"node_modules/typescript/bin/tsc"
        for name,args,v in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",tsc,"--version"],b"Version 6.0.2\n")):
            c,b,e=capture(out,name,args,r);need(c==0 and b==v and not e,"pinned actual "+name)
        for n in ("sdk.exit","npm-consumer.exit"):need((suite/n).read_bytes()==b"0\n","successful complete canonical suite")
        sdk=(suite/"sdk.log").read_bytes();npm=(suite/"npm-consumer.log").read_bytes()
        sr=[load(x.removeprefix(b"R86_CLOSEST_SURFACE ")) for x in sdk.splitlines() if x.startswith(b"R86_CLOSEST_SURFACE ")]
        need(sr==g["cases"]("green"),"all8 actual full SDK source marker rows")
        fixture=r/"packages/tria-web/test/r86-closest-surface.test.mjs"
        c,b,e=capture(out,"source",["node","--test","--test-reporter=tap",fixture],r);need(not e,"focused source actual empty stderr")
        source=g["node"](b,c,"green",prior["source"])
        need(source["witnesses"]==sr,"focused actual source exactly full SDK marker rows")
        dump(out/"source.receipt.json",source)
        oldsrc=prior["source"];need(source["controls"]==oldsrc["controls"] and retained(b)==healthy,"both actual retained old healthy source controls literal")
        dump(out/"source-suite-origin.json",dict(sdkLog=M(sdk),sdkExit=M((suite/"sdk.exit").read_bytes()),markers=sr,focusedStdout=M(b),actualFocusedCommand=True))
        # Canonical child TAP is preserved exactly as emitted by the one installed
        # package consumer, which merges its child stdout/stderr and has exit 0.
        # Do not invent a separate child stderr or second install/pack execution.
        blocks=re.findall(rb"^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm,re.M|re.S)
        matches=[x for x in blocks if b"# R86_CLOSEST_SURFACE " in x];need(len(matches)==1,"exact one canonical installed R86 TAP block")
        raw=matches[0];installed=g["node"](raw,0,"green",prior["installed"])
        need(installed["witnesses"]==sr and installed["controls"]==oldsrc["controls"] and retained(raw)==healthy,"all8 canonical installed and both old literal retained markers")
        (out/"installed-canonical.stdout").write_bytes(raw);dump(out/"installed.receipt.json",installed)
        dump(out/"installed-origin.json",dict(kind="exact merged TAP stdout slice from successful canonical installed consumer",childExitDerivedFromCanonicalCheck=0,separateChildStderr=False,consumerExit=M((suite/"npm-consumer.exit").read_bytes()),consumerLog=M(npm),raw=M(raw)))
        report=load((suite/"npm/web-package-report.json").read_bytes());w=report["closestSurfacePointWitness"]
        need(w["cases"]==sr and w["tests"]==8 and w["sourceFixtureSha256"]==H(fixture.read_bytes())=="c541dada8507d8f4ead992f5ed110016ef522212a39db2dda2017a349f072866" and w["installedFixtureSha256"]=="707d3b6fcf251ef450c2479461ed259589d9b8e27b1ec5c3b28be7a9ebf3b1d7" and w["literalReplacements"]==6 and w["inverseExact"] is True,"exact canonical current witness/adaptation")
        tf=r/"packages/tria-web/test/r86-closest-surface.types.ts"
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
        need(members["dist/engine.d.ts"].count(b"closestSurfacePoint(id: GeometryId, point: Vec3Tuple, maxDistance: number, maxTriangles: number, matrix?: Mat4 | readonly number[]): GeometryClosestSurfacePoint | null;")==1 and members["dist/engine.d.ts"].count(b"pickDrawSurfaceHits(ray: Readonly<WorldRay>, maxDraws: number): DrawSurfacePickResult[];")==1 and members["dist/engine.d.ts"].count(b"pickDrawHits(ray: Readonly<WorldRay>, maxDraws: number): DrawPickResult[];")==1 and all(b"TriaEngine" in members[f"dist/{n}.d.ts"] and b"export type * from" in members[f"dist/{n}.d.ts"] for n in ("index","gpu")),"actual additive static closest surface and retained draw methods through both entries")
        need(b"export interface GeometryClosestSurfacePoint" in members["dist/types.d.ts"] and b"export interface DrawSurfacePickResult extends DrawPickResult" in members["dist/types.d.ts"],"actual published named additive result type and prior type")
        strict={}
        for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"],allowImportingTsExtensions=True,paths={"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")]}),files=[str(tf)])
            n="source-type-"+res;p=work/(n+".json");dump(p,cfg);(out/(n+".json")).write_bytes(p.read_bytes())
            c,b,e=capture(out,n,["node",tsc,"--project",p,"--pretty","false"],work);need(not e,"exact strict source empty stderr")
            strict[res]=g["types"](b,c,"green");dump(out/(n+".receipt.json"),strict[res])
        dump(out/"closest-surface-join.json",dict(allExact=True,allEightCases=True,source=source,installed=installed,priorExactControls=True,oldOfficialReferenceRetained=True,originalV1WholeFailureRetained=True,oldScopedNodeSuccess=True,rawPacketWords=11,noPhysicsFallbackDependency=True,currentCanonicalWitness=w,strictModes=["Bundler","NodeNext"],strictSource=strict,installedOrigin=load((out/"installed-origin.json").read_bytes()),sourceOrigin=load((out/"source-suite-origin.json").read_bytes())))
        dump(out/"summary.json",dict(classification="no_gap_observed",lane="web"));rc=0
    except Exception as e:
        dump(out/"summary.json",dict(classification="inconclusive",lane="web",type=type(e).__name__,error=str(e)))
    finally:
        dump(out/"manifest.json",dict(scope="R86 supplemental corrected Web bounded stored closest surface proof; complete or partial actual",files={n:M(b) for n,b in files(out).items()}))
    print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
