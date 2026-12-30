#!/usr/bin/env python3
"""Reuse one current source suite and canonical installed suite; no repeated Node runtime or pack."""
from common import *
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","old-node","old-setup","suite","compiler","out","work"):a.add_argument("--"+n,type=Path,required=True)
    a=a.parse_args();r=a.repo.resolve();o=a.out.resolve();s=a.suite.resolve();work=a.work.resolve();pkg=a.compiler.resolve()
    need(not o.exists()and o.is_relative_to(s)and not work.exists()and not work.is_relative_to(r),"new isolated owner output");o.mkdir(parents=True);rc=1
    try:
        p,src=source(r);dump(o/"source-pin.json",src);g=guard(r)
        prior,h,old,origin=old_node(r,p,g,a.old_node,a.old_setup);dump(o/"old-node-origin.json",origin)
        (o/"prior-old-source.stdout").write_bytes(old["source.stdout"]);(o/"prior-old-source.exit").write_bytes(old["source.exit"])
        dump(o/"old-official-reference.json",official_old(r,p,g,h))
        for n in ("sdk","sdk-tee","npm-consumer","npm-consumer-tee","tsc","tsc-tee"):need((s/(n+".exit")).read_bytes()==b"0\n","one actual shared producer succeeded "+n)
        sdk=(s/"sdk.log").read_bytes();npm=(s/"npm-consumer.log").read_bytes();archive=(s/"npm/tria-rs-web-1.0.0.tgz").read_bytes();report=(s/"npm/web-package-report.json").read_bytes();emission=(s/"sdk-emission.json").read_bytes();rep=load(report)
        sl=sdk.decode().splitlines();want=[e+": R97 "+t for e in g["ENTRIES"]for t in g["TITLES"]]
        names=[m[1]for line in sl if (m:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",line))]
        need(len(names)==947 and [n for n in names if n in want]==want and len(set(want))==8,"exact eight named actual multipart replacement source tests within full947")
        for k,v in (("tests",947),("suites",0),("pass",947),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
            prefix="ℹ "+k+" ";need([x for x in sl if x.startswith(prefix)]==[prefix+str(v)],"complete actual source totals "+k)
        texts=[line.removeprefix("R97_PART_BATCH_WEB ")for line in sl if line.startswith("R97_PART_BATCH_WEB ")]
        rows=[g["L"](x)for x in texts];need(len(rows)==8 and all(json.dumps(x,separators=(",",":"),ensure_ascii=False)==s0 for x,s0 in zip(rows,texts,strict=True))and g["rows_validate"](rows,"green",prior)==prior["controls"]and H(C(rows))=="ab0adccd29769e9ac05e3258561c774f6fb1665cd83af8483bbd55fa9cf150e4","complete actual spec rows, old literal controls and independent exact desired rows")
        source_receipt=g["node_spec"](sdk,0,prior);need(source_receipt["witnesses"]==rows and source_receipt["controls"]==prior["controls"],"frozen actual source spec receipt");dump(o/"source.receipt.json",source_receipt)
        blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm.decode());bb=[x.encode()for x in blocks if "# R97_PART_BATCH_WEB "in x];need(len(blocks)==76 and len(bb)==1,"one actual canonical R97 SDK installed TAP block")
        b=bb[0];(o/"installed-canonical.stdout").write_bytes(b);installed=g["node"](b,0,"green",prior);dump(o/"installed.receipt.json",installed)
        logical=[x.removeprefix("# R97_PART_BATCH_WEB ")for x in b.decode().splitlines()if x.startswith("# R97_PART_BATCH_WEB ")]
        witness=rep["partBatchWitness"];need(logical==texts and rows==installed["witnesses"]==witness["markers"],"all8 actual source/installed raw marker bytes literal")
        need(witness["sourceFixtureSha256"]==H((r/"packages/tria-web/test/r97-part-batch.test.mjs").read_bytes())=="f5f470560b7b1970ec69181b267bd8df0b34216e1785408dc721a53bfbd013c6"and witness["installedFixtureSha256"]=="dfcf18838d57d1c11028247c0c6661f3a92a374412f2c5ba32e29b43ece06798"and witness["tests"]==8 and witness["literalReplacements"]==6 and witness["inverseExact"]and witness["wholeNodeAndPacketCap"]==4096 and witness["maxTransportWords"]==16384 and all(witness[k]for k in ("allEightExact","retainedOldReferenceExact","bothCpuCapableEntries","trueMultipartAssetCpuOnly","singleNodeAtomicSubset","uniqueUnsortedOrdinals","allCurrentAndReplacementRegisteredHandles","finalPairUvAndStaticValidation","noMutationOnFailureOrNoOp","noRenderOrResourceOwnershipTransfer","oneRawCallPerBatch","all97NoncoerciveTransportDenials"))and witness["markerRowsSha256"]==H(C(rows))and witness["rawMarkerSha256"]==H("\n".join(texts).encode()),"exact new canonical package witness")
        fixture=r/"packages/tria-web/test"/T;need(witness["types"]==dict(fixtureSha256=H(fixture.read_bytes()),resolutions=["Bundler","NodeNext"]),"actual canonical installed strict both modes")
        dump(o/"installed-origin.json",dict(consumerLog=M(npm),actualTapBlock=M(b),canonicalArchive=M(archive),canonicalReport=M(report),actualInstalledStrictBothModes=True,additionalPackedRuntimeExecuted=False,separateStderrClaim=False))
        need(pkg==r/"packages/tria-web","same locked source compiler");compiler=pkg/"node_modules/typescript/bin/tsc";work.mkdir(parents=True)
        for n,argv,w0 in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",compiler,"--version"],b"Version 6.0.2\n")):
            b,e,c=capture(o,n,argv,r);need(c==0 and not e and b==w0,"exact same pinned compiler "+n)
        strict={}
        for mode,module in (("Bundler","ESNext"),("NodeNext","NodeNext")):
            n="source-type-"+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[],paths={"@tria-rs/web":[str(pkg/"src/index.ts")],"@tria-rs/web/gpu":[str(pkg/"src/gpu.ts")]}),files=[str(fixture)])
            dump(work/(n+".json"),cfg);dump(o/(n+".json"),cfg);b,e,c=capture(o,n,["node",compiler,"--project",work/(n+".json"),"--pretty","false"],work);need(not e,"current strict source stderr")
            v=g["types"](b,c,"green");dump(o/(n+".receipt.json"),v);strict[mode]=v
        dump(o/"part-batch-join.json",dict(allExact=True,allEightCases=True,priorExactControls=True,oldOfficialReferenceRetained=True,oldScopedNodeSuccess=True,oldSharedSetupExact=True,originalSharedNodeWholeFailureRetained=True,allFourOldStrictModes=True,bothCpuAndAssetEntries=True,singleNodeAtomicSubset=True,wholeNodeAndPacketCap=4096,maxTransportWords=16384,oneRawCallPerBatch=True,repeatFocusedSourceRuntime=False,oneFreshProducer=True,currentCanonicalWitness=witness,source=source_receipt,installed=installed,strictModes=["Bundler","NodeNext"],strictSource=strict,sdkLog=M(sdk),consumerLog=M(npm),archive=M(archive),report=M(report),emission=M(emission)))
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="web",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="web",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"web")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
