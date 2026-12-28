#!/usr/bin/env python3
"""Join current full SDK source, canonical installed and old tangent controls; no repeated runtime/pack."""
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
        old,m=admitted_old(r,a.old.resolve(),pins,"node");g=guard(r,"scripts/verify-r88-tangent-regeneration.py")
        oldrows={};names=("source","installed","source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext")
        for n in names:
            b,e,c=old[n+".stdout"],old[n+".stderr"],int(old[n+".exit"]);need(not e,"actual old stderr empty")
            v=g["node"](b,c,"red")if n in ("source","installed")else g["types"](b,c,"red")
            v.update(exitSha256=H(old[n+".exit"]),stderrBytes=len(e),stderrSha256=H(e))
            need(v==load(old[n+".receipt.json"]),"exact old source/installed/four strict raw "+n);oldrows[n]=v
        need(oldrows==load(old["node-join.json"])["results"]==m["results"]["node"]["join"]["results"],"all six actual old focused Node and strict receipts")
        mark=b"R88_TANGENT_WEB "
        healthy=lambda raw,prefix:[x[len(prefix)+len(mark):]for x in raw.splitlines()if x.startswith(prefix+mark)and load(x[len(prefix)+len(mark):])["case"]=="control"]
        oldhealthy=healthy(old["source.stdout"],b"# ");need(len(oldhealthy)==2 and healthy(old["installed.stdout"],b"# ")==oldhealthy,"literal actual source and installed old two healthy raw markers")
        need(load(old["installed-before.json"])==load(old["installed-after.json"])==m["prior"]["priorPackageFiles"] and len(load(old["installed-before.json"]))==70,"all old70 canonical package exact before and after")
        official=official_old(r,pins,g,m)
        dump(out/"official-old-reference.json",official)
        dump(out/"old-node-origin.json",dict(origin=m["actualPins"]["node"],oldIndependentReceipt=pins["oldProof"]["independentReceipt"],priorWholeProviderConclusion="failure",oldNodeScopedSuccess=True,all58OldExact=True,actualOldNodeAndFourModes=True,oldHealthyTwoExact=True,oldPackage70Exact=True,oldSetup21ActualExact=m["allCRC"]["setup"]==21,oldSetupScopedSuccess=m["actualPins"]["setup"]["conclusion"]=="success"))
        for n in ("sdk.exit","sdk-tee.exit","npm-consumer.exit","npm-consumer-tee.exit"):
            need((suite/n).read_bytes()==b"0\n","actual complete one source suite and installed canonical "+n)
        sdk=(suite/"sdk.log").read_bytes();npm=(suite/"npm-consumer.log").read_bytes()
        source_markers=[load(x[len(mark):])for x in sdk.splitlines()if x.startswith(mark)]
        need(source_markers==g["cases"]("green") and healthy(sdk,b"")==oldhealthy,"all8 actual source marker rows and two old literal healthy")
        expected_titles=["✔ "+entry+": R88 "+title for entry in g["ENTRIES"]for title in g["TITLES"]]
        titles=[x.decode()for x in sdk.splitlines()if re.match(rb"^(?:\s*)\xe2\x9c\x94 (?:CPU|GPU-capable CPU): R88 ",x)]
        def title(x):return re.sub(r" \([0-9.eE+-]+ms\)$","",x.strip())
        need([title(x)for x in titles]==expected_titles,"all8 named actual source outcomes from complete source suite")
        need(not any(re.match(rb"^(?:\s*)\xe2\x9c\x96 (?:CPU|GPU-capable CPU): R88 ",x)for x in sdk.splitlines()),"no R88 source red")
        source_receipt=dict(witnesses=source_markers,controls=[x for x in source_markers if x["case"]=="control"],namedTests=[title(x)for x in titles],fullSuiteLog=M(sdk),repeatFocusedSourceRuntime=False,tests=8,positive=8)
        dump(out/"source.receipt.json",source_receipt)
        blocks=re.findall(rb"^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm,re.M|re.S)
        matches=[x for x in blocks if b"# "+mark in x];need(len(matches)==1,"exact single canonical installed R88 TAP")
        raw=matches[0];installed=g["node"](raw,0,"green",oldrows["installed"])
        need(installed["witnesses"]==source_markers and installed["controls"]==oldrows["source"]["controls"] and healthy(raw,b"# ")==oldhealthy,"all current source and installed raw and exact two prior healthy")
        (out/"installed-canonical.stdout").write_bytes(raw);dump(out/"installed.receipt.json",installed)
        dump(out/"installed-origin.json",dict(kind="exact merged TAP stdout slice from one successful canonical consumer",childExitDerivedFromCanonicalCheck=0,separateChildStderr=False,consumerExit=M((suite/"npm-consumer.exit").read_bytes()),consumerLog=M(npm),raw=M(raw)))
        report=load((suite/"npm/web-package-report.json").read_bytes());w=report["tangentRegenerationWitness"]
        fixture=r/"packages/tria-web/test/r88-tangent-regeneration.test.mjs";tf=r/"packages/tria-web/test/r88-tangent-regeneration.types.ts"
        need(w["cases"]==source_markers and w["tests"]==8 and w["sourceFixtureSha256"]==H(fixture.read_bytes())=="599b28a279e36d3584f62eaf0cb3be81ac8e180c1ccce7bbb4a8d5d0fa3883c7" and w["installedFixtureSha256"]=="594e452d57e2bf09ab329d21c6e0948f23bb4dcb7e680339e8ee00888edcceb6"and w["literalReplacements"]==6 and w["inverseExact"],"exact canonical current installed witness")
        need(all(w[k]for k in ("sameGeometryId","storedStaticTangentsOnly","preservesOtherStreamsAndNormalPolicy","exactNoOpAllocation","independentOwnedSnapshots","retainedOldReferenceExact","noRenderOrPose"))and (w["completeDestinationPayloadCap"],w["storedVertexCap"],w["indexOccurrenceCap"],w["invalidJsRawCalls"])==(67108864,250000,750000,0),"stored tangent bounded contract actually observed")
        need(w["types"]==dict(fixtureSha256=H(tf.read_bytes()),resolutions=["Bundler","NodeNext"]) and npm.count(b"Packed strict declarations passed: Bundler")==npm.count(b"Packed strict declarations passed: NodeNext")==1,"actual installed canonical strict both modes")
        archive=(suite/"npm/tria-rs-web-1.0.0.tgz").read_bytes();need(report["archiveSha256"]==H(archive)and report["archiveBytes"]==len(archive),"actual current package")
        members={}
        with tarfile.open(fileobj=io.BytesIO(archive),mode="r:gz")as tar:
            for t in tar:
                need(t.isfile()and t.name.startswith("package/")and "\\"not in t.name and all(x not in ("",".","..")for x in t.name.split("/")),"safe package member");n=t.name.removeprefix("package/")
                need(n.casefold()not in {x.casefold()for x in members},"distinct package member");members[n]=tar.extractfile(t).read()
        need(len(members)==70 and report["files"]==[dict(path=n,**M(b))for n,b in sorted(members.items())],"all70 current canonical installed inventory")
        decl=members["dist/engine.d.ts"];need(decl.count(b"recomputeTangents(id: GeometryId, maxBytes: number): this;")==1,"actual required-cap public declaration")
        for stem in ("tria_wasm","tria_wasm_gpu"):
            need(members["wasm/"+stem+".d.ts"].count(b"recompute_geometry_tangents(id: number, max_bytes: number): void;")==1 and b"recompute_geometry_tangents" in members["wasm/"+stem+".js"] and b"triaengine_recompute_geometry_tangents" in members["wasm/"+stem+"_bg.wasm.d.ts"],"both actual raw native bridge declarations and glue")
        tsc=a.compiler.resolve()/"node_modules/typescript/bin/tsc"
        for n,args,want in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",tsc,"--version"],b"Version 6.0.2\n")):
            b,e,c=capture(out,n,args,r);need(c==0 and not e and b==want,"same one actual pinned compiler "+n)
        strict={}
        for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"],allowImportingTsExtensions=True,paths={"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")]}),files=[str(tf)])
            n="source-type-"+res;path=work/(n+".json");dump(path,cfg);(out/(n+".json")).write_bytes(path.read_bytes())
            b,e,c=capture(out,n,["node",tsc,"--project",path,"--pretty","false"],work);need(not e,"actual strict source stderr")
            strict[res]=g["types"](b,c,"green");dump(out/(n+".receipt.json"),strict[res])
        dump(out/"tangent-regeneration-join.json",dict(allExact=True,allEightCases=True,source=source_receipt,installed=installed,priorExactControls=True,oldOfficialReferenceRetained=True,oldScopedNodeSuccess=True,priorWholeProviderFailureRetained=True,bothCpuAndAssetEntries=True,sameGeometryId=True,storedStaticTangentsOnly=True,currentCanonicalWitness=w,strictModes=["Bundler","NodeNext"],strictSource=strict,installedOrigin=load((out/"installed-origin.json").read_bytes()),sdkLog=M(sdk),consumerLog=M(npm),archive=M(archive),report=M((suite/"npm/web-package-report.json").read_bytes()),emission=M((suite/"sdk-emission.json").read_bytes()),oneFreshProducer=True,repeatFocusedSourceRuntime=False))
        dump(out/"summary.json",dict(classification="no_gap_observed",lane="web",failedGuards=[]));rc=0
    except Exception as exc:dump(out/"summary.json",dict(classification="inconclusive",lane="web",type=type(exc).__name__,error=str(exc)))
    finally:finalize(out,"web")
    print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
