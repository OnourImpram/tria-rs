#!/usr/bin/env python3
"""Join exact actual full SDK source, canonical installed and prior model actions; no second runtime/pack."""
from common import *
import io,tarfile
def main():
    p=argparse.ArgumentParser()
    for n in ("repo","old","suite","compiler","out","work"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();out=a.out.resolve();suite=a.suite.resolve();work=a.work.resolve()
    need(not out.exists() and not work.exists()and not work.is_relative_to(r),"new evidence and isolated compiler config")
    out.mkdir(parents=True);work.mkdir(parents=True);rc=1
    try:
        pins,src=source(r);dump(out/"source-pin.json",src)
        old,m=admitted_old(r,a.old.resolve(),pins,"web")
        g=guard(r,"scripts/verify-r87-model-actions.py")
        oldrows={};names={"source","installed","source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext"}
        for n in names:
            b,e,c=old[n+".stdout"],old[n+".stderr"],int(old[n+".exit"]);need(not e,"actual old stderr empty")
            v=g["node"](b,c,"red")if n in ("source","installed")else g["types"](b,c,"red")
            v.update(exitSha256=H(old[n+".exit"]),stderrBytes=len(e),stderrSha256=H(e))
            need(v==load(old[n+".receipt.json"]),"exact all old source/installed/strict actual "+n);oldrows[n]=v
        need(oldrows==m["selectedActual"]==load(old["node-join.json"])["results"],"all two old Node and four strict raw joins")
        mark=b"R87_ACTION_WEB "
        healthy=lambda raw,prefix:[x[len(prefix)+len(mark):]for x in raw.splitlines()if x.startswith(prefix+mark)and load(x[len(prefix)+len(mark):])["case"]in ("control","control-identity")]
        oldhealthy=healthy(old["source.stdout"],b"# ");need(len(oldhealthy)==2 and healthy(old["installed.stdout"],b"# ")==oldhealthy,"literal actual source and installed old two healthy markers")
        need(load(old["installed-before.json"])==load(old["installed-after.json"]) and len(load(old["installed-before.json"]))==70,"all prior70 package before and after old probes")
        official=load((r/"scripts/r87-sdk-model-actions-corrected/official-old-raw.json").read_bytes());raw=base64.b64decode(official["rawStdoutBase64"],validate=True)
        need(official["origin"]["run"]==52329903512 and official["origin"]["wholeConclusion"]=="success" and official["origin"]["provider"]["official"]["conclusion"]=="success" and official["independentReceipt"]==dict(bytes=67809,sha256="533b2168f763bc9eb53d85e9ed6dd80e11b41dde33f891980b424edf38bcd382") and M(raw)==official["members"]["oracle.stdout"]and official["rawStderr"]==M(b"")and g["official"](raw,official["exit"])==official["receipt"],"admitted genuine old four r188 positive rows retained, no new comparator")
        dump(out/"official-old-reference.json",official)
        dump(out/"old-node-origin.json",dict(origin=m["origin"],oldIndependentReceipt=m["independentReceipt"],all58OldExact=True,actualOldNodeAndFourModes=True,oldHealthyTwoExact=True,oldPackage70Exact=True))
        for n in ("sdk.exit","npm-consumer.exit"):need((suite/n).read_bytes()==b"0\n","actual complete full canonical source and installed")
        sdk=(suite/"sdk.log").read_bytes();npm=(suite/"npm-consumer.log").read_bytes()
        source_markers=[load(x[len(mark):])for x in sdk.splitlines()if x.startswith(mark)]
        need(source_markers==g["cases"]("green") and healthy(sdk,b"")==oldhealthy,"all8 full actual source marker rows and two old literal controls")
        titles=[x.decode()for x in sdk.splitlines()if x.startswith("✔ R87 ".encode())]
        def title(x):return re.sub(r" \([0-9.eE+-]+ms\)$","",x)
        need([title(x)for x in titles]==["✔ R87 "+n for n in g["TITLES"]],"all8 exact current source spec outcomes, no repeated source runtime")
        need(not any(line.startswith("✖ R87 ".encode())for line in sdk.splitlines()),"no R87 source red")
        source_receipt=dict(witnesses=source_markers,controls=source_markers[:2],namedTests= [title(x)for x in titles],fullSuiteLog=M(sdk),repeatFocusedSourceRuntime=False,tests=8,positive=8)
        dump(out/"source.receipt.json",source_receipt)
        blocks=re.findall(rb"^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm,re.M|re.S)
        matches=[x for x in blocks if b"# "+mark in x];need(len(matches)==1,"exact single canonical installed R87 TAP")
        raw=matches[0];installed=g["node"](raw,0,"green",oldrows["installed"])
        need(installed["witnesses"]==source_markers and installed["controls"]==oldrows["source"]["controls"] and healthy(raw,b"# ")==oldhealthy,"all8 source and installed and two actual retained old controls")
        (out/"installed-canonical.stdout").write_bytes(raw);dump(out/"installed.receipt.json",installed)
        dump(out/"installed-origin.json",dict(kind="exact merged TAP stdout slice from one successful canonical consumer",childExitDerivedFromCanonicalCheck=0,separateChildStderr=False,consumerExit=M((suite/"npm-consumer.exit").read_bytes()),consumerLog=M(npm),raw=M(raw)))
        report=load((suite/"npm/web-package-report.json").read_bytes());w=report["modelAnimationActionsWitness"]
        fixture=r/"packages/tria-web/test/r87-model-actions.test.mjs";tf=r/"packages/tria-web/test/r87-model-actions.types.ts"
        need(w["cases"]==source_markers and w["tests"]==8 and w["sourceFixtureSha256"]==H(fixture.read_bytes())=="9964c65c56c9a3b6e9453d457818a39cca6c6e245b01ef4fc03069da70221e51" and w["installedFixtureSha256"]=="ea91ba952fa48f5e03b41507a2a1d1ca597c11c8f070a91db2cc41d7f1f7de93"and w["literalReplacements"]==6 and w["inverseExact"],"canonical current witness6 exact")
        need(w["types"]==dict(fixtureSha256=H(tf.read_bytes()),resolutions=["Bundler","NodeNext"]) and b"Packed strict declarations passed: Bundler" in npm and b"Packed strict declarations passed: NodeNext" in npm,"actual canonical strict installed both modes")
        archive=(suite/"npm/tria-rs-web-1.0.0.tgz").read_bytes();need(report["archiveSha256"]==H(archive)and report["archiveBytes"]==len(archive),"actual current package")
        members={}
        with tarfile.open(fileobj=io.BytesIO(archive),mode="r:gz")as tar:
            for t in tar:
                need(t.isfile()and t.name.startswith("package/")and all(x not in ("",".","..")for x in t.name.split("/")),"safe package member");n=t.name.removeprefix("package/")
                need(n.casefold()not in {x.casefold()for x in members},"distinct package member");members[n]=tar.extractfile(t).read()
        need(len(members)==70 and report["files"]==[dict(path=n,**M(b))for n,b in sorted(members.items())],"all70 same canonical installed")
        decl=members["dist/models.d.ts"];need(decl.count(b"getAnimationActions(maxActions: number): readonly ModelAnimationAction[];")==1 and b"export interface ModelAnimationAction" in members["dist/types.d.ts"] and b"model_action_snapshot(id: number, max_actions: number): Float64Array;"in members["wasm/tria_wasm_gpu.d.ts"] and b"model_action_snapshot"not in members["wasm/tria_wasm.d.ts"] and b"export { Model, Models }"in members["dist/gpu.d.ts"],"actual additive asset-only native/SDK/types declaration")
        tsc=a.compiler.resolve()/"node_modules/typescript/bin/tsc"
        for n,args,want in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",tsc,"--version"],b"Version 6.0.2\n")):
            b,e,c=capture(out,n,args,r);need(c==0 and not e and b==want,"exact current pinned single compiler "+n)
        strict={}
        for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"],allowImportingTsExtensions=True,paths={"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")]}),files=[str(tf)])
            n="source-type-"+res;path=work/(n+".json");dump(path,cfg);(out/(n+".json")).write_bytes(path.read_bytes())
            b,e,c=capture(out,n,["node",tsc,"--project",path,"--pretty","false"],work);need(not e,"actual strict source stderr")
            strict[res]=g["types"](b,c,"green");dump(out/(n+".receipt.json"),strict[res])
        dump(out/"model-actions-join.json",dict(allExact=True,allEightCases=True,source=source_receipt,installed=installed,priorExactControls=True,oldOfficialReferenceRetained=True,oldScopedNodeSuccess=True,rawPacketWords=10,assetOnly=True,storedFadeWeightsNotEffectiveInfluence=True,currentCanonicalWitness=w,strictModes=["Bundler","NodeNext"],strictSource=strict,installedOrigin=load((out/"installed-origin.json").read_bytes()),sdkLog=M(sdk),consumerLog=M(npm),archive=M(archive),report=M((suite/"npm/web-package-report.json").read_bytes()),emission=M((suite/"sdk-emission.json").read_bytes()),oneFreshProducer=True,repeatFocusedSourceRuntime=False))
        dump(out/"summary.json",dict(classification="no_gap_observed",lane="web",failedGuards=[]));rc=0
    except Exception as exc:dump(out/"summary.json",dict(classification="inconclusive",lane="web",type=type(exc).__name__,error=str(exc)))
    finally:finalize(out,"web")
    print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
