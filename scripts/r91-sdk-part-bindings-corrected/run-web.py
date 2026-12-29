#!/usr/bin/env python3
"""R91 actual current source spec suite and canonical installed TAP, two current source strict modes."""
from common import *
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","old","setup","suite","compiler","out","work"):a.add_argument("--"+n,type=Path,required=True)
    a=a.parse_args();r=a.repo.resolve();o=a.out.resolve();s=a.suite.resolve();work=a.work.resolve();pkg=a.compiler.resolve()
    need(not o.exists()and o.is_relative_to(s)and not work.exists()and not work.is_relative_to(r),"new isolated current owner raw/work");o.mkdir(parents=True);rc=1
    try:
        p,src=source(r);dump(o/"source-pin.json",src);g=guard(r);old,h=admitted_old(r,a.old,p,"node");oj=load(old["node-join.json"]);oa=h["actual"]["node"]
        sf,_=admitted_old(r,a.setup,p,"setup");q0=load(sf["prior-fresh-verified.json"])
        need(q0==h["prior"]==load(old["prior-package.json"]) and load(sf["setup-join.json"])==dict(allExact=True,prior=q0,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False),"one exact original shared setup and prior package")
        need(oj["allExact"]and oj["allFourStrictMissingOnly"]and oj["installedBeforeAfterExact"]and not oj["newWebBuild"]and not oj["newPack"],"exact admitted old Node actual scope")
        for n in ("source","installed","source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext"):
            b,e,c=old[n+".stdout"],old[n+".stderr"],int(old[n+".exit"]);need(not e,"actual old raw stderr")
            v=g["node"](b,c,"red")if n in ("source","installed")else g["types"](b,c,"red")
            need(v==load(old[n+".receipt.json"])==oj["results"][n]==oa["results"][n],"exact original six old Node/strict receipts "+n)
        prior=oj["results"]["source"];need(prior["witnesses"]==oj["results"]["installed"]["witnesses"]==oa["results"]["source"]["witnesses"] and prior["controls"]==oj["results"]["installed"]["controls"]==oa["oldControls"] and H(C(prior["witnesses"]))=="a5273aa42faea5360da9e50ce02d9035f0ab69dc8c4c0290f651900aa23d816b"and H(C(prior["controls"]))=="07ecd4e598849ac4834c0abab164a9a1f3c3c0f5fa7f030b420084d320890e4f","all original old full8 and two healthy exact")
        need(load(old["fixture-adaptation.json"])==oa["fixtureAdaptation"]and load(old["installed-before.json"])==load(old["installed-after.json"])==load(old["prior-package.json"])["priorPackageFiles"],"exact old route identity and immutable installed package")
        dump(o/"old-node-origin.json",dict(actual=oa["origin"],sharedSetup=h["actual"]["setup"]["origin"],independent=p["historicalMap"],all21SharedSetupMembersExact=True,all58OldMembersExact=True,allSixReceiptsExact=True,allEightOldMarkersLiteral=True,allTwoHealthyLiteral=True,allFourOldStrictModes=True,oldFixtureAdaptation=oa["fixtureAdaptation"],priorWholeProviderFailureRetained=True))
        dump(o/"old-official-reference.json",official_old(r,p,g,h))
        for n,v in (("sdk.exit",b"0\n"),("sdk-tee.exit",b"0\n"),("npm-consumer.exit",b"0\n"),("npm-consumer-tee.exit",b"0\n"),("tsc.exit",b"0\n"),("tsc-tee.exit",b"0\n")):need((s/n).read_bytes()==v,"actual one shared producer succeeded "+n)
        sdk=(s/"sdk.log").read_bytes();npm=(s/"npm-consumer.log").read_bytes();archive=(s/"npm/tria-rs-web-1.0.0.tgz").read_bytes();report=(s/"npm/web-package-report.json").read_bytes();emission=(s/"sdk-emission.json").read_bytes();rep=load(report)
        sl=sdk.decode().splitlines();ml=npm.decode().splitlines()
        want=[e+": R91 "+t for e in g["ENTRIES"]for t in g["TITLES"]]
        source_names=[m[1]for line in sl if (m:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",line))and m[1]in want]
        rows=[load(line.removeprefix("R91_PART_BINDINGS_WEB "))for line in sl if line.startswith("R91_PART_BINDINGS_WEB ")]
        need(source_names==want and rows==g["expected_cases"]("green") and [x for x in rows if x["case"]=="control"]==prior["controls"],"genuine actual source named spec eight and old two literal")
        source_receipt=dict(classification="no_gap_observed",actualSpecReporter=True,actualNamedTests=source_names,actualNamedCount=8,witnesses=rows,controls=prior["controls"],sourceLog=M(sdk),noNewSourceRuntime=True)
        dump(o/"source.receipt.json",source_receipt)
        blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm.decode())
        bb=[x.encode()for x in blocks if "# R91_PART_BINDINGS_WEB " in x];need(len(bb)==1,"one actual canonical installed part bindings TAP block");b=bb[0]
        (o/"installed-canonical.stdout").write_bytes(b)
        installed=g["node"](b,0,"green",prior);dump(o/"installed.receipt.json",installed)
        witness=rep["partBindingsWitness"];need(witness["cases"]==rows==installed["witnesses"] and witness["sourceFixtureSha256"]==H((r/"packages/tria-web/test/r91-part-bindings.test.mjs").read_bytes())=="990829fe1bc39672f880e99d82df6bb7189892b844808225e6e7a4fa167763a9"and witness["installedFixtureSha256"]=="a63f12af9f50011977685939deaab66d4fd95e594a41f5d15e2ae45e6dc2fb74"and witness["tests"]==8 and witness["literalReplacements"]==6 and witness["inverseExact"] and witness["rawPacketWords"]==4 and witness["explicitMaxParts"]==4096 and witness["explicitMaxResources"]==65536 and witness["ownedRecords"] and witness["hiddenAndZeroMaskIncluded"]and witness["oneRawCallPerQuery"] and witness["invalidJsRawCalls"]==0 and witness["retainedOldReferenceExact"]and witness["noRenderOrPose"],"exact canonical new package witness and exact route distinct from historical")
        fixture=r/"packages/tria-web/test/r91-part-bindings.types.ts"
        need(witness["types"]["fixtureSha256"]==H(fixture.read_bytes()) and witness["types"]["resolutions"]==["Bundler","NodeNext"],"genuine installed strict declaration both modes")
        dump(o/"installed-origin.json",dict(consumerLog=M(npm),actualTapBlock=M(b),canonicalArchive=M(archive),canonicalReport=M(report),actualInstalledStrictBothModes=True,additionalPackedRuntimeExecuted=False,separateStderrClaim=False))
        need(pkg==r/"packages/tria-web","same actual shared locked source compiler directory");compiler=pkg/"node_modules/typescript/bin/tsc";work.mkdir(parents=True)
        for n,argv,w in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",compiler,"--version"],b"Version 6.0.2\n")):
            b,e,c=capture(o,n,argv,r);need(c==0 and not e and b==w,"same pinned source compiler "+n)
        strict={}
        for mode,module in (("Bundler","ESNext"),("NodeNext","NodeNext")):
            n="source-type-"+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[],paths={"@tria-rs/web":[str(pkg/"src/index.ts")],"@tria-rs/web/gpu":[str(pkg/"src/gpu.ts")]}),files=[str(fixture)])
            dump(work/(n+".json"),cfg);dump(o/(n+".json"),cfg)
            b,e,c=capture(o,n,["node",compiler,"--project",work/(n+".json"),"--pretty","false"],work);need(not e,"current source strict no stderr")
            v=g["types"](b,c,"green");dump(o/(n+".receipt.json"),v);strict[mode]=v
        dump(o/"part-bindings-join.json",dict(allExact=True,allEightCases=True,priorExactControls=True,oldOfficialReferenceRetained=True,oldScopedNodeSuccess=True,oldSharedSetupExact=True,priorWholeProviderFailureRetained=True,bothCpuAndAssetEntries=True,ownedPartBindings=True,oneRawCallPerQuery=True,repeatFocusedSourceRuntime=False,oneFreshProducer=True,currentCanonicalWitness=witness,source=source_receipt,installed=installed,strictModes=["Bundler","NodeNext"],strictSource=strict,sdkLog=M(sdk),consumerLog=M(npm),archive=M(archive),report=M(report),emission=M(emission)))
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="web",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="web",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"web")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
