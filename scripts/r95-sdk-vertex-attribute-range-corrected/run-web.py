#!/usr/bin/env python3
"""One real current source and canonical installed suite; archive-only prior V1/V2 replay."""
from common import *
def old_node(r,p,g,oldv1,oldv2,setupv1,setupv2):
    f,h=admitted_old(r,oldv1,p,"oldV1Node");w,_=admitted_old(r,oldv2,p,"oldV2Node")
    s,_=admitted_old(r,setupv1,p,"oldV1Setup");s2,_=admitted_old(r,setupv2,p,"oldV2Setup")
    q0=load(s["prior-fresh-verified.json"]);j=load(w["continuation-join.json"]);replay=load(w["prior-v1-replay.json"])
    need(s["prior-fresh-verified.json"]==s2["prior-fresh-verified.json"]==f["prior-package.json"]==w["prior-package.json"] and s["setup-join.json"]==s2["setup-join.json"] and load(s["setup-join.json"])==dict(allExact=True,prior=q0,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False),"two exact actual setup originals, same admitted prior package")
    need(all(j[k]for k in ("allExact","actualV1SourceBundlerExact","actualV1SourceInstalledRowsExact","allFourStrictMissingOnly","currentInstalledBeforeAfterExact","noNativeOfficialOrXyzRepeat","oneCurrentCanonicalInstall","oneCurrentLockedCompiler","originalInstalledAfterNotObserved","originalV1NodeWholeFailureRetained","threeNewStrictOnly")) and not any(j[k]for k in ("newInstalledNodeRuntime","newSourceNodeRuntime","newPack","newWebBuild")) and j["sourceAndInstalledHealthy"]==2 and j["sourceAndInstalledIntentionalRed"]==6,"complete genuine V2 three missing strict continuation, no repeated Node/runtime")
    need(replay["original"]["nodeMembers"]==h["oldV1Node"]["members"] and replay["original"]["origin"]==h["oldV1Node"]["original"] and replay["original"]["wholeNodeConclusion"]=="failure"and replay["all37OriginalExact"]and replay["oldNodeWholeFailurePreserved"]and replay["bothNodeRoutesAllEightLiteral"],"original V1 archived whole failure and 37 raw")
    need(load(f["summary.json"])==dict(classification="inconclusive",lane="node",failedGuards=["exact sole two absent-method positives"],type="ValueError"),"original helper-only TS2551 refusal retained")
    need(not any(n in f for n in ("source-type-NodeNext.stdout","type-Bundler.stdout","type-NodeNext.stdout","installed-after.json","node-join.json")) and "source-type-Bundler.receipt.json" not in f and not any(n in w for n in ("source.stdout","installed.stdout","source-type-Bundler.stdout")),"exact unobserved V1 three modes and no V2 repeats")
    prior=None
    for n,k in (("source","actualSourceReceipt"),("installed","actualInstalledReceipt")):
        b,e,c=f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"]);need(not e,"actual old stderr")
        v=g["node"](b,c,"red");need(v==load(f[n+".receipt.json"])and H(C(v))==h["oldV1Node"][n+"ReceiptSha256"]and M(f[n+".receipt.json"])==replay[k]["receipt"],"literal old raw reparse and V2 replay "+n)
        if prior is None:prior=v
        else:need(v["controls"]==prior["controls"] and v["witnesses"]==prior["witnesses"],"old exact source and installed all eight")
    need(H(C(prior["controls"]))=="466b911afb4a3c234d4aeb4145439f1f99c7b9758f3102f2c714cc053c143700" and H(C(prior["witnesses"]))=="b6bf77043c20dc07ee39d8a314a29a737ceb19a100846809d9f35316d707cd8f","literal admitted old reference")
    display="../../tria-rs/tria-rs/packages/tria-web/test/"+T
    n="source-type-Bundler";a=absent_types(r,f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"]),display)
    need(a==replay["originalBundler"],"actual original first Bundler TS2551 exact literal")
    for n in ("source-type-NodeNext","type-Bundler","type-NodeNext"):
        v=absent_types(r,w[n+".stdout"],w[n+".stderr"],int(w[n+".exit"]),display if n.startswith("source-")else T)
        need(v==load(w[n+".receipt.json"])==j["actualNewStrictModes"][n],"three missing genuine old V2 strict "+n)
    need(load(w["installed-before.json"])==load(w["installed-after.json"])==load(f["installed-before.json"])==q0["priorPackageFiles"]and len(q0["priorPackageFiles"])==70,"all prior installed before/current V2 after literal, original V1 after not observed")
    return prior,h,f,w,dict(allExact=True,all37V1MembersExact=True,all43V2MembersExact=True,both21SetupMembersExact=True,allEightOldMarkersLiteral=True,allTwoHealthyLiteral=True,allFourOldStrictModes=True,oldV1FailureRetained=True,oldSourceAndInstalledArchivedNotRerun=True,oldV1InstalledAfterUnobserved=True,oldV2ProviderSuccess=True,oldV1Independent=h["oldV1Independent"],oldV2Independent=h["oldV2Independent"],priorSourceOrigin=replay["original"],originalBundler=a)
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","old-v1","old-v2","setup-v1","setup-v2","suite","compiler","out","work"):a.add_argument("--"+n,type=Path,required=True)
    a=a.parse_args();r=a.repo.resolve();o=a.out.resolve();s=a.suite.resolve();work=a.work.resolve();pkg=a.compiler.resolve()
    need(not o.exists()and o.is_relative_to(s)and not work.exists()and not work.is_relative_to(r),"new isolated owner output");o.mkdir(parents=True);rc=1
    try:
        p,src=source(r);dump(o/"source-pin.json",src);g=guard(r)
        prior,h,old,w,origin=old_node(r,p,g,a.old_v1,a.old_v2,a.setup_v1,a.setup_v2);dump(o/"old-node-origin.json",origin)
        (o/"prior-old-source.stdout").write_bytes(old["source.stdout"]);(o/"prior-old-source.exit").write_bytes(old["source.exit"])
        dump(o/"old-official-reference.json",official_old(r,p,g,h))
        for n in ("sdk","sdk-tee","npm-consumer","npm-consumer-tee","tsc","tsc-tee"):need((s/(n+".exit")).read_bytes()==b"0\n","one actual shared producer succeeded "+n)
        sdk=(s/"sdk.log").read_bytes();npm=(s/"npm-consumer.log").read_bytes();archive=(s/"npm/tria-rs-web-1.0.0.tgz").read_bytes();report=(s/"npm/web-package-report.json").read_bytes();emission=(s/"sdk-emission.json").read_bytes();rep=load(report)
        sl=sdk.decode().splitlines();ml=npm.decode().splitlines();want=[e+": R95 "+t for e in g["ENTRIES"]for t in g["TITLES"]]
        names=[m[1]for line in sl if (m:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",line))]
        need(len(names)==915 and [n for n in names if n in want]==want and len(set(want))==8,"exact eight named actual current source within full915")
        texts=[line.removeprefix("R95_VERTEX_RANGE_WEB ")for line in sl if line.startswith("R95_VERTEX_RANGE_WEB ")]
        rows=[g["L"](x)for x in texts];need(len(rows)==8 and all(json.dumps(x,separators=(",",":"),ensure_ascii=False)==s for x,s in zip(rows,texts,strict=True))and g["rows_validate"](rows,"green",prior)==prior["controls"]and H(C(rows))=="5e64e57428ad12c518f136dc4d5c02d0eed72f29756268c00a9bf98b8ae60cf2","complete actual literal spec rows, exact old controls and desired values")
        source_receipt=dict(classification="no_gap_observed",actualSpecReporter=True,actualNamedTests=want,actualNamedCount=8,witnesses=rows,controls=prior["controls"],sourceLog=M(sdk),noNewSourceRuntime=True);dump(o/"source.receipt.json",source_receipt)
        blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm.decode());bb=[x.encode()for x in blocks if "# R95_VERTEX_RANGE_WEB "in x];need(len(blocks)==72 and len(bb)==1,"one actual canonical R95 installed TAP block")
        b=bb[0];(o/"installed-canonical.stdout").write_bytes(b);installed=g["node"](b,0,"green",prior);dump(o/"installed.receipt.json",installed)
        logical=[x.removeprefix("# R95_VERTEX_RANGE_WEB ")for x in b.decode().splitlines()if x.startswith("# R95_VERTEX_RANGE_WEB ")]
        witness=rep["vertexAttributeRangeWitness"]
        need(logical==texts and rows==installed["witnesses"]==witness["markers"],"all8 actual source/installed raw marker bytes exact")
        need(witness["sourceFixtureSha256"]==H((r/"packages/tria-web/test/r95-vertex-attribute-range.test.mjs").read_bytes())=="9a9d15f2da23c66580e83a6dc549a1079782cd62a4459fbde4f1920ddb887eec"and witness["installedFixtureSha256"]=="52adeb51286abfaf4f0777000e8de0afa56aba478845cacdffd3d96f2411af6e"and witness["tests"]==8 and witness["literalReplacements"]==6 and witness["inverseExact"]and witness["explicitPayloadCap"]==67108864 and all(witness[k]for k in ("allEightExact","retainedOldReferenceExact","bothCpuCapableEntries","selectedStoredAttributeOnly","ownedFloat32Bits","optionalAbsentDeniedIncludingEmpty","noWholeMeshCopyOrRendering","noCoercionOrIdConsumption","oneRawCallPerQuery")) and witness["markerRowsSha256"]==H(C(rows))and witness["rawMarkerSha256"]==H("\n".join(texts).encode()),"exact new canonical package witness")
        fixture=r/"packages/tria-web/test/r95-vertex-attribute-range.types.ts";need(witness["types"]["fixtureSha256"]==H(fixture.read_bytes()) and witness["types"]["resolutions"]==["Bundler","NodeNext"],"actual canonical installed strict both modes")
        dump(o/"installed-origin.json",dict(consumerLog=M(npm),actualTapBlock=M(b),canonicalArchive=M(archive),canonicalReport=M(report),actualInstalledStrictBothModes=True,additionalPackedRuntimeExecuted=False,separateStderrClaim=False))
        need(pkg==r/"packages/tria-web","same locked source compiler");compiler=pkg/"node_modules/typescript/bin/tsc";work.mkdir(parents=True)
        for n,argv,w0 in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",compiler,"--version"],b"Version 6.0.2\n")):
            b,e,c=capture(o,n,argv,r);need(c==0 and not e and b==w0,"exact same pinned compiler "+n)
        strict={}
        for mode,module in (("Bundler","ESNext"),("NodeNext","NodeNext")):
            n="source-type-"+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[],paths={"@tria-rs/web":[str(pkg/"src/index.ts")],"@tria-rs/web/gpu":[str(pkg/"src/gpu.ts")]}),files=[str(fixture)])
            dump(work/(n+".json"),cfg);dump(o/(n+".json"),cfg);b,e,c=capture(o,n,["node",compiler,"--project",work/(n+".json"),"--pretty","false"],work);need(not e,"current strict source stderr")
            v=g["types"](b,c,"green");dump(o/(n+".receipt.json"),v);strict[mode]=v
        dump(o/"vertex-attribute-range-join.json",dict(allExact=True,allEightCases=True,priorExactControls=True,oldOfficialReferenceRetained=True,oldScopedNodeSuccess=True,oldSharedSetupExact=True,oldV1FailureRetained=True,oldV2ProviderSuccess=True,bothCpuAndAssetEntries=True,explicitPayloadCap=67108864,selectedStoredAttributeOnly=True,ownedFloat32Bits=True,oneRawCallPerQuery=True,repeatFocusedSourceRuntime=False,oneFreshProducer=True,currentCanonicalWitness=witness,source=source_receipt,installed=installed,strictModes=["Bundler","NodeNext"],strictSource=strict,sdkLog=M(sdk),consumerLog=M(npm),archive=M(archive),report=M(report),emission=M(emission)))
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="web",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="web",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"web")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
