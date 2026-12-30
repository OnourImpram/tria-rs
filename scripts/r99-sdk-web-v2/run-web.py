#!/usr/bin/env python3
"""One existing current source suite and canonical packed runtime; only two focused source TS modes added."""
from common_v2 import *
F="r99-hierarchy-snapshot.test.mjs";T="r99-hierarchy-snapshot.types.ts"
def current_rows(r,s,g,prior):
    for n in ("sdk","sdk-tee","npm-consumer","npm-consumer-tee","tsc","tsc-tee"):need((s/(n+".exit")).read_bytes()==b"0\n","one actual shared current producer succeeded "+n)
    sdk=(s/"sdk.log").read_bytes();npm=(s/"npm-consumer.log").read_bytes();rep=rd(s/"npm/web-package-report.json");source=g["node_spec"](sdk,0,prior)
    lines=sdk.decode().splitlines()
    for k,v in (("tests",983),("suites",0),("pass",983),("fail",0),("cancelled",0),("skipped",0),("todo",0)):need([l for l in lines if l.startswith("ℹ "+k+" ")]==["ℹ "+k+" "+str(v)],"exact current full source "+k)
    texts=[l.removeprefix(g["MARK"])for l in lines if l.startswith(g["MARK"])]
    blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm.decode());bs=[x.encode()for x in blocks if "# "+g["MARK"]in x]
    need(len(blocks)==81 and len(bs)==1,"one actual canonical own TAP block in81");b=bs[0];installed=g["node"](b,0,"green",prior)
    it=[l.removeprefix("# "+g["MARK"])for l in b.decode().splitlines()if l.startswith("# "+g["MARK"])]
    w=rep["hierarchySnapshotWitness"];rows=source["witnesses"];need(it==texts and rows==installed["witnesses"]==w["markers"] and H(C(rows))==w["markerRowsSha256"]=="88176c312b7b5797b43684d95385fe6bb660a1bd90da3fb2e9a718a6cb0b6b22" and H("\n".join(texts).encode())==w["rawMarkerSha256"],"all eight actual current source and canonical installed raw literal")
    need(w["sourceFixtureSha256"]==H((r/"packages/tria-web/test"/F).read_bytes())=="174c8af72cc4a23fff12aaee2ef86fd9325306b40e0dde5840b4c90472e1646a"and w["installedFixtureSha256"]=="34b3f86d07ac642981852f677e8c87fe4c0fb80bdb26c75632b944ebf396addf"and w["tests"]==8 and w["literalReplacements"]==6 and w["inverseExact"]and w["maxVisited"]==16384 and w["maxBytes"]==16777216 and w["oldMarkerRowsSha256"]=="be8ccff86d613989be3ff94a758a31ac96ece7a76cbafd7d63380d8e25739ccb" and w["oldControlsSha256"]=="7e3d9a686ad9d6c58769959cc543d14d24945b939dcfd0ea53849f02bb90aeca" and all(w[k]for k in ("allEightExact","retainedOldReferenceExact","bothCpuCapableEntries","importedAssetCpuOnly","exactOwnedTHS1","authoredPreorder","visitedOutsideAncestors","parentZeroAndUtf8Exact","noImplicitRender","oneRawCallPerSnapshot","all49NoncoerciveDenials","all42MalformedPacketsDenied")),"exact current canonical witness")
    need(w["types"]==dict(fixtureSha256=H((r/"packages/tria-web/test"/T).read_bytes()),resolutions=["Bundler","NodeNext"]) and w["sourceTypeFixtureSha256"]==w["installedTypeFixtureSha256"]==w["types"]["fixtureSha256"] and w["typeLiteralReplacements"]==0 and w["typeInverseExact"],"current two actual canonical installed strict modes and exact type fixture")
    return source,installed,b,w
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","old-node","old-setup","suite","out","work"):a.add_argument("--"+n,type=Path,required=True)
    a=a.parse_args();r=a.repo.resolve();o=a.out.resolve();s=a.suite.resolve();work=a.work.resolve();need(not o.exists()and o.is_relative_to(s)and not work.exists()and not work.is_relative_to(r),"new isolated owner output");o.mkdir(parents=True);rc=1
    try:
        p,sp=source(r);dump(o/"source-pin.json",sp);h=historical(r);g=guard(r);prior,f,q=old_node(r,a.old_node,a.old_setup,h,g)
        dump(o/"old-node-origin.json",dict(original=h["compact"]["originalArtifacts"]["node"],setup=h["compact"]["originalArtifacts"]["setup"],independent=h["independent"],all58And21Exact=True,oldSharedNodeWholeSuccess=True,oldOwnScopedSuccess=True,allFourStrictMissingOnly=True,all70BeforeAfterExact=True))
        (o/"prior-old-source.stdout").write_bytes(f["source.stdout"]);(o/"prior-old-source.exit").write_bytes(f["source.exit"])
        source_receipt,installed,b,w=current_rows(r,s,g,prior);dump(o/"source.receipt.json",source_receipt);dump(o/"installed.receipt.json",installed);(o/"installed-canonical.stdout").write_bytes(b)
        carry=partial_sdk(r,s,(s/"sdk.log").read_text(),b.decode());dump(o/"original-v1-six-join.json",carry)
        ss,si,sb,sw=supplemental(r,s);dump(o/"supplemental-source.receipt.json",ss);dump(o/"supplemental-installed.receipt.json",si);(o/"supplemental-installed.stdout").write_bytes(sb)
        pkg=r/"packages/tria-web";fixture=pkg/"test"/T;compiler=pkg/"node_modules/typescript/bin/tsc";work.mkdir(parents=True)
        for name,args,v in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",compiler,"--version"],b"Version 6.0.2\n")):
            b0,e,c=capture(o,name,args,r);need(c==0 and not e and b0==v,"exact pinned already installed tools")
        modes={}
        for mode,module in (("Bundler","ESNext"),("NodeNext","NodeNext")):
            name="source-type-"+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[],paths={"@tria-rs/web":[str(pkg/"src/index.ts")],"@tria-rs/web/gpu":[str(pkg/"src/gpu.ts")]}),files=[str(fixture)])
            dump(work/(name+".json"),cfg);dump(o/(name+".json"),cfg);b0,e,c=capture(o,name,["node",compiler,"--project",work/(name+".json"),"--pretty","false"],work)
            need(not e,"strict source stderr empty");v=g["types"](b0,c,"green");dump(o/(name+".receipt.json"),v);modes[mode]=v
        names={"sourceSdkLog":"sdk.log","sourceSdkExit":"sdk.exit","installedNpmLog":"npm-consumer.log","installedNpmExit":"npm-consumer.exit","canonicalArchive":"npm/tria-rs-web-1.0.0.tgz","canonicalReport":"npm/web-package-report.json","sdkEmission":"sdk-emission.json"}
        rec={k:M((s/n).read_bytes())for k,n in names.items()}
        dump(o/"hierarchy-snapshot-join.json",dict(allExact=True,sourceTests=8,installedTests=8,packageMembers=70,sourceAndInstalledAllEightExact=True,oldScopedActualSuccess=True,oldSharedNodeWholeSuccess=True,allFourOldStrictMissingOnly=True,allFourCurrentStrictPassed=True,oldPriorOriginal70Retained=True,source=source_receipt,installed=installed,currentCanonicalWitness=w,sourceStrictModes=modes,installedStrict=w["types"],oldNoBuildOrPack=True,noNewOwnerWebBuild=True,noNewOwnerPack=True,noNewOwnerCompilerInstall=True,noNewFocusedSourceRuntime=True,originalWebV1WholeFailureRetained=True,priorActualFreshWebBuildCarried=True,originalV1SixRows=carry,supplementalSource=ss,supplementalInstalled=si,supplementalCanonicalWitness=sw,supplementalSourceTests=4,supplementalInstalledTests=4,allFourSupplementalExact=True,sharedAdoption=M((s/"adoption.json").read_bytes()),**rec));summary(o,"web");rc=0
    except Exception as e:summary(o,"web",e)
    finally:finalize(o,"web")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
