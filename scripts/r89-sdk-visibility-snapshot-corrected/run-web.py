#!/usr/bin/env python3
"""Join current full SDK source, canonical installed and old visibility controls; no repeated runtime/pack."""
from common import *
import io,tarfile
def main():
    p=argparse.ArgumentParser()
    for n in ("repo","old","suite","compiler","out","work"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();out=a.out.resolve();suite=a.suite.resolve();work=a.work.resolve()
    need(not out.exists() and not work.exists()and not work.is_relative_to(r),"new evidence and isolated focused strict config")
    out.mkdir(parents=True);work.mkdir(parents=True);rc=1
    try:
        pins,src=source(r);dump(out/"source-pin.json",src)
        old,m=admitted_old(r,a.old.resolve(),pins,"node");g=guard(r,"scripts/verify-r89-visibility-snapshot.py")
        oldrows={};names=("source","installed","source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext")
        for n in names:
            b,e,c=old[n+".stdout"],old[n+".stderr"],int(old[n+".exit"]);need(not e,"actual old stderr empty")
            v=g["node"](b,c,"red")if n in ("source","installed")else g["types"](b,c,"red")
            v.update(exitSha256=H(old[n+".exit"]),stderrBytes=len(e),stderrSha256=H(e))
            need(v==load(old[n+".receipt.json"]),"exact old source/installed/four strict raw "+n);oldrows[n]=v
        need(oldrows==load(old["node-join.json"])["results"]==m["nodeOldResults"],"all six actual old focused Node and strict receipts")
        mark=b"R89_VISIBILITY_WEB "
        healthy=lambda raw,prefix:[x[len(prefix)+len(mark):]for x in raw.splitlines()if x.startswith(prefix+mark)and load(x[len(prefix)+len(mark):])["case"]=="control"]
        oldhealthy=healthy(old["source.stdout"],b"# ");need(len(oldhealthy)==2 and healthy(old["installed.stdout"],b"# ")==oldhealthy,"literal actual source and installed old two healthy raw markers")
        need(load(old["installed-before.json"])==load(old["installed-after.json"])==m["priorPackageFiles"] and len(load(old["installed-before.json"]))==70,"all old70 canonical package exact before and after")
        official=official_old(r,pins,g,m)
        dump(out/"official-old-reference.json",official)
        dump(out/"old-node-origin.json",dict(origin=m["actualPins"]["node"],oldIndependentReceipt=m["independentReceipts"]["nodeSetup"],priorWholeProviderConclusion="failure",oldNodeScopedSuccess=True,all58OldExact=True,actualOldNodeAndFourModes=True,oldHealthyTwoExact=True,oldPackage70Exact=True,oldSetup21ActualExact=m["memberCounts"]["setup"]==21,oldSetupScopedSuccess=m["scopedConclusions"]["setup"]=="success"))
        for n in ("sdk.exit","sdk-tee.exit","npm-consumer.exit","npm-consumer-tee.exit"):
            need((suite/n).read_bytes()==b"0\n","actual complete one source suite and installed canonical "+n)
        sdk=(suite/"sdk.log").read_bytes();npm=(suite/"npm-consumer.log").read_bytes()
        source_markers=[load(x[len(mark):])for x in sdk.splitlines()if x.startswith(mark)]
        need(source_markers==g["cases"]("green") and healthy(sdk,b"")==oldhealthy,"all8 actual source marker rows and two old literal healthy")
        expected_titles=["✔ "+entry+": R89 "+title for entry in g["ENTRIES"]for title in g["TITLES"]]
        def title(x):return re.sub(r" \([0-9.eE+-]+ms\)$","",x.strip())
        titles=[x.decode()for x in sdk.splitlines()if re.match(rb"^(?:\s*)\xe2\x9c\x94 (?:CPU|GPU-capable CPU): R89 ",x) and title(x.decode())in expected_titles]
        need([title(x)for x in titles]==expected_titles,"all8 named actual source outcomes from complete source suite")
        need(not any(re.match(rb"^(?:\s*)\xe2\x9c\x96 (?:CPU|GPU-capable CPU): R89 ",x)for x in sdk.splitlines()),"no R89 source red")
        source_receipt=dict(witnesses=source_markers,controls=[x for x in source_markers if x["case"]=="control"],namedTests=[title(x)for x in titles],fullSuiteLog=M(sdk),repeatFocusedSourceRuntime=False,tests=8,positive=8)
        dump(out/"source.receipt.json",source_receipt)
        blocks=re.findall(rb"^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm,re.M|re.S)
        matches=[x for x in blocks if b"# "+mark in x];need(len(matches)==1,"exact single canonical installed R89 TAP")
        raw=matches[0];installed=g["node"](raw,0,"green",oldrows["installed"])
        need(installed["witnesses"]==source_markers and installed["controls"]==oldrows["source"]["controls"] and healthy(raw,b"# ")==oldhealthy,"all current source and installed raw and exact two prior healthy")
        (out/"installed-canonical.stdout").write_bytes(raw);dump(out/"installed.receipt.json",installed)
        dump(out/"installed-origin.json",dict(kind="exact merged TAP stdout slice from one successful canonical consumer",childExitDerivedFromCanonicalCheck=0,separateChildStderr=False,consumerExit=M((suite/"npm-consumer.exit").read_bytes()),consumerLog=M(npm),raw=M(raw)))
        report=load((suite/"npm/web-package-report.json").read_bytes());w=report["visibilitySnapshotWitness"]
        fixture=r/"packages/tria-web/test/r89-visibility-snapshot.test.mjs";tf=r/"packages/tria-web/test/r89-visibility-snapshot.types.ts"
        need(w["cases"]==source_markers and w["tests"]==8 and w["sourceFixtureSha256"]==H(fixture.read_bytes())=="3accb419498130d0cbc05d2ba1a9a3f26144e3663ac8a1b1f877280e5c87534f" and w["installedFixtureSha256"]=="ef17bea85f7e34ef38efedb11edd6b0ce02474e8c526526f21bfce528b477b7a"and w["literalReplacements"]==6 and w["inverseExact"],"exact canonical current installed witness")
        need(all(w[k]for k in ("externalAncestorsCounted","authoredPreorder","hiddenDescendantsIncluded","noMatrixOrRenderEvaluation","ownedRecords","fullUint32Ids","retainedOldReferenceExact"))and (w["rawPacketWords"],w["explicitMaxVisited"],w["invalidJsRawCalls"])==(5,16384,0),"actual bounded authored visibility contract")
        need(w["types"]==dict(fixtureSha256=H(tf.read_bytes()),resolutions=["Bundler","NodeNext"]) and npm.count(b"Packed strict declarations passed: Bundler")==npm.count(b"Packed strict declarations passed: NodeNext")==1,"actual installed canonical strict both modes")
        archive=(suite/"npm/tria-rs-web-1.0.0.tgz").read_bytes();need(report["archiveSha256"]==H(archive)and report["archiveBytes"]==len(archive),"actual current package")
        members={}
        with tarfile.open(fileobj=io.BytesIO(archive),mode="r:gz")as tar:
            for t in tar:
                need(t.isfile()and t.name.startswith("package/")and "\\"not in t.name and all(x not in ("",".","..")for x in t.name.split("/")),"safe package member");n=t.name.removeprefix("package/")
                need(n.casefold()not in {x.casefold()for x in members},"distinct package member");members[n]=tar.extractfile(t).read()
        need(len(members)==70 and report["files"]==[dict(path=n,**M(b))for n,b in sorted(members.items())],"all70 current canonical installed inventory")
        decl=members["dist/engine.d.ts"];need(decl.count(b"visibilitySnapshot(maxVisited: number, under?: NodeId): NodeVisibility[];")==1,"actual required-cap typed authored visibility declaration")
        for stem in ("tria_wasm","tria_wasm_gpu"):
            need(members["wasm/"+stem+".d.ts"].count(b"node_visibility_snapshot(max_visited: number, under?: number | null): Uint32Array;")==1 and b"node_visibility_snapshot" in members["wasm/"+stem+".js"] and b"triaengine_node_visibility_snapshot" in members["wasm/"+stem+"_bg.wasm.d.ts"],"both actual raw native bridge declarations and glue")
        tsc=a.compiler.resolve()/"node_modules/typescript/bin/tsc"
        for n,args,want in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",tsc,"--version"],b"Version 6.0.2\n")):
            b,e,c=capture(out,n,args,r);need(c==0 and not e and b==want,"same one actual pinned compiler "+n)
        strict={}
        for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"],allowImportingTsExtensions=True,paths={"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")]}),files=[str(tf)])
            n="source-type-"+res;path=work/(n+".json");dump(path,cfg);(out/(n+".json")).write_bytes(path.read_bytes())
            b,e,c=capture(out,n,["node",tsc,"--project",path,"--pretty","false"],work);need(not e,"actual strict source stderr")
            strict[res]=g["types"](b,c,"green");dump(out/(n+".receipt.json"),strict[res])
        dump(out/"visibility-snapshot-join.json",dict(allExact=True,allEightCases=True,source=source_receipt,installed=installed,priorExactControls=True,oldOfficialReferenceRetained=True,oldScopedNodeSuccess=True,priorWholeProviderFailureRetained=True,bothCpuAndAssetEntries=True,authoredPreorder=True,externalAncestorsCounted=True,currentCanonicalWitness=w,strictModes=["Bundler","NodeNext"],strictSource=strict,installedOrigin=load((out/"installed-origin.json").read_bytes()),sdkLog=M(sdk),consumerLog=M(npm),archive=M(archive),report=M((suite/"npm/web-package-report.json").read_bytes()),emission=M((suite/"sdk-emission.json").read_bytes()),oneFreshProducer=True,repeatFocusedSourceRuntime=False))
        dump(out/"summary.json",dict(classification="no_gap_observed",lane="web",failedGuards=[]));rc=0
    except Exception as exc:dump(out/"summary.json",dict(classification="inconclusive",lane="web",type=type(exc).__name__,error=str(exc)))
    finally:finalize(out,"web")
    print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
