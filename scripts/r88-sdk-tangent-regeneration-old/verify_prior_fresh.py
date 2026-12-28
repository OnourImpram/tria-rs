#!/usr/bin/env python3
"""Exact admitted R87 V2 canonical prior package and distinct main proof, never a new producer."""
import argparse,io,tarfile,sys,re
from pathlib import Path
from common import *
PREFIX="dist/r87-combined-fresh-web/"
def verify(r,prior):
    pin,src=source(r)
    here=r/"scripts/r88-sdk-tangent-regeneration-old";proofraw=(here/"prior-fresh-receipt.json").read_bytes();mainraw=(here/"prior-main-sdk-receipt.json").read_bytes()
    need(M(proofraw)==pin["priorFreshReceipt"]==dict(bytes=58712,sha256="352151768a0c6dcd00224ec575f96e552186045438506feb748f960f045c8d4a"),"exact admitted R87 V2 scoped independent actual receipt")
    need(M(mainraw)==pin["priorMainSdkReceipt"]==dict(bytes=35109,sha256="fd1b493b61d2bebce569d12b7d41beea1e32dcc8a4e0a06f9bc9496a8b737326"),"exact distinct admitted R87 main independent SDK actual")
    fp=load(proofraw);main=load(mainraw);base=src["acceptedMain"];origin=main["currentScopedProviderConclusion"]
    need(main["allExact"]and main["source"]==base and main["tree"]==src["acceptedMainTree"]and (main["run"],main["job"],main["artifact"],main["distributionArtifact"])==(52353874944,161928199255,18077936942,18076618283)and main["actualFreshIndependentReceipt"]==M(proofraw)and main["originalR87V1SharedFailureRetained"]and main["originalR87OrdinaryV1PagesFailureRetained"]and main["ordinaryOriginalActualNotTransferred"]and main["all70Exact"]and main["all60WitnessesExact"]and main["pr55V2Comparison"]["distinctMainActual"],"distinct accepted main actual and exact admitted prior scoped package")
    need(origin["conclusion"]==fp["providerConclusion"]=="success"and (fp["run"],fp["job"],fp["artifact"])==(origin["run"],origin["job"],origin["artifact"])==(52340636450,161882776951,18069177142)and pin["priorFreshIdentity"]==dict(run=52340636450,job=161882776951,artifact=18069177142,name="r87-combined-fresh-web-v2")and fp["original"]==origin["original"]==pin["priorFreshOriginal"]==dict(bytes=6370810,sha256="fffa833fade0aa85f77adc486809b7a0c34762db57c22965331512ffa2898884"),"exact prior successful V2 recovery identity")
    need(fp["allExact"]and fp["all70PackageMembersExact"]and fp["all30EmissionExact"]and fp["all10GeneratedExact"]and fp["priorV1Producer"]["providerConclusion"]=="failure"and fp["priorV1Producer"]["all61OriginalBytesExact"]and fp["priorV1Producer"]["allCurrentPriorActualTestsExact"]and fp["newRuntimeOnlyTwoFocusedNoEmitChecks"]and origin["priorV1ProducerScopeActualSuccess"]and origin["priorV1WholeProviderFailureRetained"]and not origin["newFreshWebCompile"]and not origin["newCanonicalPack"]and not origin["newSdkRuntime"]and not origin["newStudioCompile"]and not origin["newStudioObservation"]and origin["newFocusedSourceStrictChecks"]==2,"truthful prior V2 reuse of original V1 producer, historic failed whole job retained")
    need(not prior.resolve().is_relative_to(r),"isolated previous original download")
    rows=files(prior);need(len(rows)==98 and {n:M(b)for n,b in rows.items()}==fp["allMembers"],"every98 exact actual V2 original raw member, no new producer")
    b=rows[PREFIX+"npm/tria-rs-web-1.0.0.tgz"];report=rows[PREFIX+"npm/web-package-report.json"];em=rows[PREFIX+"sdk-emission.json"];strict=rows[PREFIX+"strict-receipt.json"]
    need(M(b)==fp["archive"]==main["canonicalArchive"]==dict(bytes=3196081,sha256="5df0aa488f8f71815c874111dfe42154cf64e1189377ae1f9e95ff1afab26570")and M(report)==fp["report"]==main["canonicalReport"]==dict(bytes=655810,sha256="7d2357e17e6827acb5ca4e793955c00c0cef24646ab93f9691aee513c87d2804")and M(em)==fp["emission"]==main["canonicalEmission"]==dict(bytes=3846,sha256="038aae792e93f7077ba3a84e4f43b1060b9d337d9016679aecdfc608bfabc16f")and M(strict)==fp["strictReceipt"]==dict(bytes=8239,sha256="70f289cec28a3a0aacbd4cd7a02014d8c194e4dc6d36c130a200043bb6a985da"),"same admitted prior canonical package/report/emission/strict actual bytes")
    s=load(strict);need(s==fp["globalStrict"]and all(s[k]for k in ("allExact","all60Witnesses","allNinePriorLessonSemanticsExact","reusedPriorR87FreshWebV1","priorR87FreshWebV1FailureRetained","priorR87FreshWebV1ProducerScopeSuccess"))and all(s[k]is False for k in ("newFreshWebCompile","newCanonicalPackExecuted","newSdkRuntimeExecuted","newStudioCompileExecuted","newStudioObservationExecuted","newNativeTestExecuted","newTypeScriptEmissionExecuted"))and s["newFocusedSourceStrictChecks"]==2 and [s[k]for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","retainedWitnesses","retainedRawMarkerGroups","packageMembers","inputCount","outputCount")]==[805,437,58,50,59,45,70,353,11],"actual prior full retained counter and truthful producer reuse")
    need([main[k]for k in ("sdkTests","installedTests","installedTapBlocks","strictTypeFixtures","boundInputs","boundOutputs","stampRows")]==[805,437,58,50,353,11,364]and main["lessons"]==s["lessons"]and len(main["lessons"])==9 and len(main["markerGroups"])==46,"separate actual main SDK exact counts and nine semantic rows")
    sdk=rows[PREFIX+"sdk.log"].decode().splitlines();npm=rows[PREFIX+"npm-consumer.log"].decode().splitlines()
    for k,v in (("tests",805),("pass",805),("fail",0),("skipped",0),("cancelled",0),("todo",0)):
        need([x for x in sdk if x.startswith("ℹ "+k+" ")]==[f"ℹ {k} {v}"],"exact prior actual SDK "+k)
    need(npm.count("TAP version 13")==58 and sum(int(x[8:])for x in npm if re.fullmatch(r"# tests \d+",x))==437 and sum(int(x[7:])for x in npm if re.fullmatch(r"# pass \d+",x))==437 and [x for x in npm if re.fullmatch(r"# fail \d+",x)]==["# fail 0"]*58,"exact prior actual installed TAP")
    for tag,meta in main["markerGroups"].items():
        source_rows=[x[len(tag)+1:]for x in sdk if x.startswith(tag+" ")];installed_rows=[x[len(tag)+3:]for x in npm if x.startswith("# "+tag+" ")]
        need(source_rows and source_rows==installed_rows and dict(M("\n".join(source_rows).encode()),count=len(source_rows))==meta,"all46 old actual raw source and installed rows "+tag)
    rep=load(report);need(rep["archiveSha256"]==H(b)and rep["archiveBytes"]==len(b)and len([k for k in rep if k.endswith("Witness")])==60 and len([k for k,v in rep.items()if k.endswith("Witness")and "types"in v])==50,"exact prior archive report and witnesses")
    package={}
    with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz")as t:
        for member in t:
            n=member.name
            need(member.isfile()and n.startswith("package/")and not n.startswith("/")and "\\"not in n and all(x not in ("",".","..")for x in n.split("/")),"safe package member")
            n=n.removeprefix("package/");need(n.casefold()not in {x.casefold()for x in package},"distinct member")
            package[n]=t.extractfile(member).read()
    inventory={n:M(v)for n,v in package.items()}
    # Prior R87 producer hashes the sorted [path,sha256] rows, not the complete metadata map.
    inventory_sha=H(json.dumps([[n,H(b)]for n,b in sorted(package.items())],sort_keys=True,separators=(",",":"),ensure_ascii=True).encode())
    need(len(package)==70 and inventory==fp["packageMemberMap"]and rep["files"]==[{"path":n,**M(v)}for n,v in sorted(package.items())]and rep["unpackedBytes"]==sum(map(len,package.values()))==9859636 and inventory_sha==s["installedInventorySha256"]=="eada7d61280af5072b2dd91a4d92d977e3e4435aef559091f6c4f7212bd98288","all70 exact prior canonical inventory")
    e=load(em);need(len(e["sourceHashes"])==10 and len(e["outputHashes"])==30 and all(H(package[n])==h for n,h in (e["sourceHashes"]|e["outputHashes"]).items())and len([n for n in package if not n.startswith("dist/")])==40,"all prior 10 input and 30 actual emitted package files")
    for n,v in package.items():
        if not n.startswith("dist/"):need(v==direct(r,base,"packages/tria-web/"+n)==(r/"packages/tria-web"/n).read_bytes(),"direct accepted old package "+n)
    generated={n:v for n,v in rows.items()if n.startswith("packages/tria-web/wasm/")}
    need(len(generated)==10 and {n:M(v)for n,v in generated.items()}==main["generated"]and all(v==direct(r,base,n)==(r/n).read_bytes()for n,v in generated.items()),"all10 exact accepted prior generated Web outputs")
    binding=load(generated["packages/tria-web/wasm/BUILD_BINDING.json"])
    need(len(binding["inputs"]["files"])==353 and len(binding["outputs"])==11 and binding["inputs"]["sha256"]=="3c20fbd1e49424948f8f423592a83c2f55d70eac0082174b53dce1aeb667e2ca"and all(H(direct(r,base,n))==h for n,h in (binding["inputs"]["files"]|binding["outputs"]).items()),"all353+11 exact direct accepted prior source and output binding")
    need(generated["packages/tria-web/wasm/SOURCES.sha256"]=="".join(f"{h}  {n}\n"for n,h in sorted((binding["inputs"]["files"]|binding["outputs"]).items())).encode(),"all364 exact old tracked stamp")
    need(all("recompute_geometry_tangents"not in generated["packages/tria-web/wasm/"+n].decode()for n in ("tria_wasm.d.ts","tria_wasm_gpu.d.ts","tria_wasm.js","tria_wasm_gpu.js")),"both existing old raw declaration/wrapper absence, actual runtime still mandatory")
    need("recomputeTangents"not in package["dist/engine.d.ts"].decode()and "recomputeTangents"not in package["src/engine.ts"].decode(),"exact old both public entry property absence, actual source+installed still mandatory")
    return dict(allExact=True,acceptedMainCanonicalIdentityExact=True,source=src,priorRawMembers=98,priorOriginal=fp["original"],priorActualOrigin=origin,priorIndependentReceipt=M(proofraw),priorMainSdkReceipt=M(mainraw),priorCanonicalArchive=M(b),priorCanonicalReport=M(report),priorActualEmission=M(em),priorActualStrict=M(strict),priorInputCount=353,priorOutputCount=11,priorPackageMembers=70,priorPackageFiles=inventory,priorInventorySha256=inventory_sha,priorRawMarkerGroups=46,priorWitnesses=60,priorTypeFixtures=50,priorLessons=9,historicalV1FailureRetained=True,priorWholeProviderConclusion="success",priorV1WholeProviderConclusion="failure",priorV1ProducerScopeSuccess=True,newWebBuild=False,newPack=False)
def main():
    p=argparse.ArgumentParser();p.add_argument("--repo",type=Path,required=True);p.add_argument("--prior",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();o=a.out.resolve();need(not o.exists()and not o.is_relative_to(r),"new isolated shared setup output")
    o.mkdir(parents=True);rc=1
    try:
        result=verify(r,a.prior.resolve());dump(o/"prior-fresh-verified.json",result);dump(o/"summary.json",dict(classification="no_gap_observed",lane="setup",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="setup",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"setup")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
