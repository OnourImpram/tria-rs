#!/usr/bin/env python3
"""Verify one actual current complete source suite, installed archive and strictly typed source."""
from common import *
from tap_transport import receipt as tap_receipt,project as tap_project
def old_node(r,p,g,oldv1,oldv2,setup):
    f,h=admitted_old(r,oldv1,p,"oldV1Node");w,_=admitted_old(r,oldv2,p,"oldV2Node");s,_=admitted_old(r,setup,p,"oldV2Setup")
    q0=load(s["prior-fresh-verified.json"]);j=load(w["node-join.json"])
    need(q0==h["oldV2Setup"]["priorActualJoin"]==load(w["prior-package.json"])==load(f["prior-package.json"])and load(s["setup-join.json"])==dict(allExact=True,prior=q0,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False),"one exact archived V2 setup and prior package")
    need(j["allExact"]and j["priorV1FailureRetained"]and j["priorSourceActualReused"]and not j["newSourceRuntime"]and j["newInstalledRuntime"]and j["newStrictChecks"]==4 and not j["newWebBuild"]and not j["newPack"]and j["allFourStrictMissingOnly"]and j["installedBeforeAfterExact"],"complete actual old V2 continuation")
    need(all(w["prior-source."+x]==f["source."+x]for x in ("stdout","stderr","exit","command.json")) and load(w["prior-v1-source-origin.json"])==j["priorSourceOrigin"]==h["oldV2Node"]["priorSourceOrigin"]and "source.stdout"not in w,"literal old V1 actual source archive, no rerun")
    prior=None
    for n in ("prior-source","installed","source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext"):
        b,e,c=w[n+".stdout"],w[n+".stderr"],int(w[n+".exit"]);need(not e,"actual old stderr")
        v=tap_receipt(g,b,c,"red")if n in ("prior-source","installed")else g["types"](b,c,"red")
        need(v==load(w[n+".receipt.json"])==j["results"][n]and H(C(v))==h["oldV2Node"]["receiptHashes"][n],"all six exact archived old actual receipts "+n)
        if n=="prior-source":prior=v
    need(prior is not None and H(C(prior))==h["oldV1Node"]["sourceScopedGuardSha256"] and prior["witnesses"]==j["results"]["installed"]["witnesses"]and prior["controls"]==j["results"]["installed"]["controls"]and H(C(prior["controls"]))==h["oldV2Node"]["controlsSha256"]=="ae28202d9a7106b58e647032b8738b3278c3268dad8bd40cf7a551f1d124cf9b"and H(C(prior["witnesses"]))==h["oldV2Node"]["witnessesSha256"]=="6b7fbb6b42d2a614318cd257a173d6dfc4f28e3cddf914a094da75dcc8566f5d","full actual old2 healthy/6 missing and source ordering")
    need(load(w["installed-before.json"])==load(w["installed-after.json"])==load(f["installed-before.json"])==q0["priorPackageFiles"]and len(q0["priorPackageFiles"])==70,"literal complete prior package before/after")
    return prior,h,f,w,dict(allExact=True,all26V1MembersExact=True,all59V2MembersExact=True,all21V2SetupMembersExact=True,allSixReceiptsExact=True,allEightOldMarkersLiteral=True,allTwoHealthyLiteral=True,allFourOldStrictModes=True,oldV1FailureRetained=True,oldSourceArchivedNotRerun=True,oldV2ProviderSuccess=True,oldNodeIndependent=h["oldNodeIndependent"],priorSourceOrigin=j["priorSourceOrigin"])
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","old-v1","old-v2","setup","suite","compiler","out","work"):a.add_argument("--"+n,type=Path,required=True)
    a=a.parse_args();r=a.repo.resolve();o=a.out.resolve();s=a.suite.resolve();work=a.work.resolve();pkg=a.compiler.resolve()
    need(not o.exists()and o.is_relative_to(s)and not work.exists()and not work.is_relative_to(r),"new isolated owner output");o.mkdir(parents=True);rc=1
    try:
        p,src=source(r);dump(o/"source-pin.json",src);g=guard(r)
        prior,h,old,w,origin=old_node(r,p,g,a.old_v1,a.old_v2,a.setup);dump(o/"old-node-origin.json",origin)
        (o/"prior-old-source.stdout").write_bytes(old["source.stdout"]);(o/"prior-old-source.exit").write_bytes(old["source.exit"])
        dump(o/"old-official-reference.json",official_old(r,p,g,h))
        for n in ("sdk","sdk-tee","npm-consumer","npm-consumer-tee","tsc","tsc-tee"):need((s/(n+".exit")).read_bytes()==b"0\n","one actual shared producer succeeded "+n)
        sdk=(s/"sdk.log").read_bytes();npm=(s/"npm-consumer.log").read_bytes();archive=(s/"npm/tria-rs-web-1.0.0.tgz").read_bytes();report=(s/"npm/web-package-report.json").read_bytes();emission=(s/"sdk-emission.json").read_bytes();rep=load(report)
        sl=sdk.decode().splitlines();ml=npm.decode().splitlines();want=[e+": R94 "+t for e in g["ENTRIES"]for t in g["TITLES"]]
        names=[m[1]for line in sl if (m:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",line))]
        need(len(names)==899 and [n for n in names if n in want]==want and len(set(want))==8,"exact eight named actual current source within full899")
        texts=[line.removeprefix("R94_TEXTURE_USES_WEB ")for line in sl if line.startswith("R94_TEXTURE_USES_WEB ")]
        rows=[g["L"](x)for x in texts];need(len(rows)==8 and all(json.dumps(x,separators=(",",":"),ensure_ascii=False)==s for x,s in zip(rows,texts,strict=True))and g["rows_validate"](rows,"green",prior)==prior["controls"]and H(C(rows))=="613d4211912040368297d095adb3026b2009c2bd35560b97615afcb5c4d75342","complete actual literal spec rows, exact old controls and desired values")
        source_receipt=dict(classification="no_gap_observed",actualSpecReporter=True,actualNamedTests=want,actualNamedCount=8,witnesses=rows,controls=prior["controls"],sourceLog=M(sdk),noNewSourceRuntime=True);dump(o/"source.receipt.json",source_receipt)
        blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm.decode());bb=[x.encode()for x in blocks if "# R94_TEXTURE_USES_WEB "in x];need(len(blocks)==70 and len(bb)==1,"one actual canonical R94 installed TAP block")
        b=bb[0];(o/"installed-canonical.stdout").write_bytes(b);installed=tap_receipt(g,b,0,"green",prior);dump(o/"installed.receipt.json",installed)
        normalized,proof=tap_project(b);logical=[x.removeprefix("# R94_TEXTURE_USES_WEB ")for x in normalized.decode().splitlines()if x.startswith("# R94_TEXTURE_USES_WEB ")]
        raw=[x.removeprefix("# R94_TEXTURE_USES_WEB ")for x in b.decode().splitlines()if x.startswith("# R94_TEXTURE_USES_WEB ")]
        witness=rep["textureMaterialUsesWitness"];transport=witness["tapTransport"]
        need(logical==texts and rows==installed["witnesses"]==witness["markers"] and transport==dict(tap=True,allOtherLinesLiteral=True,inverseExact=True,markerCount=8,edits=[dict(entry=e,rawBackslashes=480,logicalBackslashes=240,inverseExact=True)for e in g["ENTRIES"]],rawMarkerSha256=H("\n".join(raw).encode()),logicalMarkerSha256=H("\n".join(texts).encode()))and proof["inverseExact"],"exact current TAP scoped two embedded scene-JSON reporter corrections, full logical source equality")
        need(witness["sourceFixtureSha256"]==H((r/"packages/tria-web/test/r94-texture-material-uses.test.mjs").read_bytes())=="1a43f0e59a7d33bc1cc7eb11a7fd6d439afe4bd259e94a2ba1afaca9500fb0f4"and witness["installedFixtureSha256"]=="f953225eeb26a7cc7bb440e2754541cfe6f0dac943f98150237d18fa29a5600d"and witness["tests"]==8 and witness["literalReplacements"]==6 and witness["inverseExact"]and witness["wholeLiveMaterialCap"]==65536 and all(witness[k]for k in ("allEightExact","retainedOldReferenceExact","bothCpuCapableEntries","orderedOwnedMaterialHandles","outerTextureViewIdentity","noPixelCopyOrRendering","noCoercionOrIdConsumption","oneRawCallPerQuery"))and witness["markerRowsSha256"]==H(C(rows))and witness["rawMarkerSha256"]==H("\n".join(texts).encode()),"exact new canonical package witness")
        fixture=r/"packages/tria-web/test/r94-texture-material-uses.types.ts";need(witness["types"]["fixtureSha256"]==H(fixture.read_bytes()) and witness["types"]["resolutions"]==["Bundler","NodeNext"],"actual canonical installed strict both modes")
        dump(o/"installed-origin.json",dict(consumerLog=M(npm),actualTapBlock=M(b),canonicalArchive=M(archive),canonicalReport=M(report),actualInstalledStrictBothModes=True,additionalPackedRuntimeExecuted=False,separateStderrClaim=False))
        need(pkg==r/"packages/tria-web","same locked source compiler");compiler=pkg/"node_modules/typescript/bin/tsc";work.mkdir(parents=True)
        for n,argv,w0 in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",compiler,"--version"],b"Version 6.0.2\n")):
            b,e,c=capture(o,n,argv,r);need(c==0 and not e and b==w0,"exact same pinned compiler "+n)
        strict={}
        for mode,module in (("Bundler","ESNext"),("NodeNext","NodeNext")):
            n="source-type-"+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[],paths={"@tria-rs/web":[str(pkg/"src/index.ts")],"@tria-rs/web/gpu":[str(pkg/"src/gpu.ts")]}),files=[str(fixture)])
            dump(work/(n+".json"),cfg);dump(o/(n+".json"),cfg);b,e,c=capture(o,n,["node",compiler,"--project",work/(n+".json"),"--pretty","false"],work);need(not e,"current strict source stderr")
            v=g["types"](b,c,"green");dump(o/(n+".receipt.json"),v);strict[mode]=v
        dump(o/"texture-material-uses-join.json",dict(allExact=True,allEightCases=True,priorExactControls=True,oldOfficialReferenceRetained=True,oldScopedNodeSuccess=True,oldSharedSetupExact=True,oldV1FailureRetained=True,oldV2ProviderSuccess=True,bothCpuAndAssetEntries=True,wholeLiveMaterialCap=65536,orderedOwnedHandles=True,oneRawCallPerQuery=True,repeatFocusedSourceRuntime=False,oneFreshProducer=True,currentCanonicalWitness=witness,source=source_receipt,installed=installed,strictModes=["Bundler","NodeNext"],strictSource=strict,sdkLog=M(sdk),consumerLog=M(npm),archive=M(archive),report=M(report),emission=M(emission)))
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="web",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="web",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"web")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
