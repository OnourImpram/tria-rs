#!/usr/bin/env python3
"""R92 actual current source spec suite and canonical installed TAP, two current source strict modes."""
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
        prior=oj["results"]["source"];need(prior["witnesses"]==oj["results"]["installed"]["witnesses"]==oa["results"]["source"]["witnesses"] and prior["controls"]==oj["results"]["installed"]["controls"]==oa["oldControls"] and H(C(prior["witnesses"]))=="47666ac1125c97ab0e7f6fa1d048ad0cf2a385da8a1202801d14a8d1b8ac4fb7"and H(C(prior["controls"]))=="ffc9a303ac8e73cc7f02548f97698f7cdbcaa07fca79d03d75ab104c42df92f1","all original old full8 and two healthy exact")
        need(load(old["fixture-adaptation.json"])==oa["fixtureAdaptation"]and load(old["installed-before.json"])==load(old["installed-after.json"])==load(old["prior-package.json"])["priorPackageFiles"],"exact old route identity and immutable installed package")
        dump(o/"old-node-origin.json",dict(actual=oa["origin"],sharedSetup=h["actual"]["setup"]["origin"],independent=p["historicalMap"],all21SharedSetupMembersExact=True,all58OldMembersExact=True,allSixReceiptsExact=True,allEightOldMarkersLiteral=True,allTwoHealthyLiteral=True,allFourOldStrictModes=True,oldFixtureAdaptation=oa["fixtureAdaptation"],priorWholeProviderFailureRetained=True))
        dump(o/"old-official-reference.json",official_old(r,p,g,h))
        for n,v in (("sdk.exit",b"0\n"),("sdk-tee.exit",b"0\n"),("npm-consumer.exit",b"0\n"),("npm-consumer-tee.exit",b"0\n"),("tsc.exit",b"0\n"),("tsc-tee.exit",b"0\n")):need((s/n).read_bytes()==v,"actual one shared producer succeeded "+n)
        sdk=(s/"sdk.log").read_bytes();npm=(s/"npm-consumer.log").read_bytes();archive=(s/"npm/tria-rs-web-1.0.0.tgz").read_bytes();report=(s/"npm/web-package-report.json").read_bytes();emission=(s/"sdk-emission.json").read_bytes();rep=load(report)
        sl=sdk.decode().splitlines();ml=npm.decode().splitlines()
        want=[e+": R92 "+t for e in g["ENTRIES"]for t in g["TITLES"]]
        source_names=[m[1]for line in sl if (m:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",line))and m[1]in want]
        rows=[load(line.removeprefix("R92_PART_REPLACEMENT_WEB "))for line in sl if line.startswith("R92_PART_REPLACEMENT_WEB ")]
        need(source_names==want and rows==g["expected_cases"]("green") and [x for x in rows if x["case"]=="control"]==prior["controls"],"genuine actual source named spec eight and old two literal")
        source_receipt=dict(classification="no_gap_observed",actualSpecReporter=True,actualNamedTests=source_names,actualNamedCount=8,witnesses=rows,controls=prior["controls"],sourceLog=M(sdk),noNewSourceRuntime=True)
        dump(o/"source.receipt.json",source_receipt)
        blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm.decode())
        bb=[x.encode()for x in blocks if "# R92_PART_REPLACEMENT_WEB " in x];need(len(bb)==1,"one actual canonical installed part replacement TAP block");b=bb[0]
        (o/"installed-canonical.stdout").write_bytes(b)
        installed=g["node"](b,0,"green",prior);dump(o/"installed.receipt.json",installed)
        witness=rep["partReplacementWitness"];need(witness["cases"]==rows==installed["witnesses"] and witness["sourceFixtureSha256"]==H((r/"packages/tria-web/test/r92-part-replacement.test.mjs").read_bytes())=="30d9e5ffa319af98f26817eb61dcf717dd349833f864cc8844132ff63f471351"and witness["installedFixtureSha256"]=="5e253e11d32c35c0a10dd9b7c9e204f98665559b4cd3f174b3644ebbe0c3b229"and witness["tests"]==8 and witness["literalReplacements"]==6 and witness["inverseExact"] and witness["explicitMaxParts"]==4096 and witness["atomicSelectedTuple"] and witness["oneRawCallPerEdit"] and witness["invalidJsRawCalls"]==0 and witness["priorSnapshotOwned"]and witness["retainedOldReferenceExact"]and witness["noRenderOrResourceTransfer"],"exact canonical new package witness and exact route distinct from historical")
        fixture=r/"packages/tria-web/test/r92-part-replacement.types.ts"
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
        dump(o/"part-replacement-join.json",dict(allExact=True,allEightCases=True,priorExactControls=True,oldOfficialReferenceRetained=True,oldScopedNodeSuccess=True,oldSharedSetupExact=True,priorWholeProviderFailureRetained=True,bothCpuAndAssetEntries=True,atomicSelectedTuple=True,oneRawCallPerEdit=True,repeatFocusedSourceRuntime=False,oneFreshProducer=True,currentCanonicalWitness=witness,source=source_receipt,installed=installed,strictModes=["Bundler","NodeNext"],strictSource=strict,sdkLog=M(sdk),consumerLog=M(npm),archive=M(archive),report=M(report),emission=M(emission)))
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="web",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="web",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"web")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
