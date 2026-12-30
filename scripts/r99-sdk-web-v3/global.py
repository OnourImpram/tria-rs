#!/usr/bin/env python3
"""Pure global R99 V3 scoped join; all full original V2 failures remain distinct."""
import argparse,re,runpy,sys
from pathlib import Path
from proof import *
def lessons(r,s,packed,rep,prior):
    npm=(s/"tail.log").read_text();wanted=[v["scope"]for v in prior["lessons"]];a=[];decoder=json.JSONDecoder()
    for m in re.finditer(r'(?m)^\{\n  "scope": ',npm):
        x,_=decoder.raw_decode(npm[m.start():])
        if x.get("scope")in wanted:a.append(x)
    need([x["scope"]for x in a]==wanted and len(a)==9,"nine actual missing installed learning results from V3 tail")
    inv=H(C([[n,v["sha256"]]for n,v in sorted(packed.items())]));pold=rd(r/ROOTDIR/"old-prior-r98-main-pins.json")["packageFiles"]
    oldinv=H(C([[n,v["sha256"]]for n,v in sorted(pold.items())]))
    for x,v in zip(a,prior["lessons"],strict=True):
        need(x["archiveSha256"]==rep["archiveSha256"] and x["inventoryBefore"]==x["inventoryAfter"]==inv and x["packageMembers"]==70 and x["scope"]==v["scope"],"one exact unchanged current package inventory in every new actual lesson")
        norm=load(C(x));norm["archiveSha256"]=prior["canonicalArchive"]["sha256"];norm["inventoryBefore"]=norm["inventoryAfter"]=oldinv
        if "wasmSha256"in x.get("witness",{}):
            names=[n for n in ("wasm/tria_wasm_bg.wasm","wasm/tria_wasm_gpu_bg.wasm")if packed[n]["sha256"]==x["witness"]["wasmSha256"]];need(len(names)==1,"exact current adopted module")
            norm["witness"]["wasmSha256"]=pold[names[0]]["sha256"]
        need(H(C(norm))==v["actualCanonicalSha256"],"prior exact lesson semantic result after only package/module identity")
    return inv,dict(count=9,digests=[H(C(x))for x in a],rawLog=M((s/"tail.log").read_bytes()))
def branch(r,s,old,a,rep,p):
    sdk=(old/"sdk.log").read_bytes();npm=(old/"npm-consumer.log").read_text()
    blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm);need(len(blocks)==81 and len([b for b in blocks if "# R99_BRANCH_WEB "in b])==1 and "# R99_BRANCH_WEB "in blocks[-1],"exact original V2 actual final branch block")
    t=runpy.run_path(str(r/"scripts/r99-static-branch-glb-web-v3/transport.py"),run_name="pure_current_branch_transport")
    projected,transport=t["project"](blocks[-1].encode(),sdk)
    need(transport["inverseExact"] and transport["exactOneIncompletePhysicalRow"] and transport["originalBlock"]==p["originalParserFailure"]["rawBlock"] and transport["sourcePhysicalPayload"]==p["transportProjection"]["payload"] and transport["installedGlobalLines"]==p["transportProjection"]["lines"],"exact approved original V2 two-fragment inverse only")
    ns=runpy.run_path(str(r/"scripts/npm_consumer.py"),run_name="pure_current_branch_guard")
    try:ns["static_branch_glb_observation"](blocks[-1],"tap")
    except json.JSONDecodeError as e:need(str(e)==p["originalParserFailure"]["message"],"same original frozen failure explicitly retained")
    else:raise ValueError("original V2 frozen branch parsing must refuse fragmented raw")
    x=ns["static_branch_glb_observation"](sdk.decode(),"spec");y=ns["static_branch_glb_observation"](projected.decode(),"tap")
    w=a["witnesses"]["staticBranchGlbWitness"];need(x==y and all(w[k]==v for k,v in x.items()) and w==rep["staticBranchGlbWitness"]and x["rawMarkerSha256"]==p["branchRawSha256"]and x["rawPhysicalMarkerSha256"]==p["branchPhysicalSha256"]and x["physicalMarkerRows"]==25 and len(x["markers"])==len(x["rawGroups"])==8,"literal current V2 archived actual eight logical and25 physical from approved transport inverse")
    o=s/"static-branch-glb";f=files(o);j=load(f["static-branch-glb-join.json"])
    need(len(f)==24 and load(f["summary.json"])==dict(classification="no_gap_observed",lane="web",failedGuards=[]) and load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"},"literal current asset owner raw manifest")
    need(j["allExact"]and [j[k]for k in ("sourceTests","installedTests","packageMembers")]==[8,8,70]and j["source"]==j["installed"]==x and j["currentCanonicalWitness"]==j["currentSupplementalReportWitness"]==w and j["transportProjection"]==transport and f["installed-canonical.original.stdout"]==blocks[-1].encode() and f["installed-canonical.projected.stdout"]==projected and load(f["transport-receipt.json"])==transport and j["installedStrict"]==w["types"]==a["strictTypes"]["r99-static-branch-glb.types.ts"],"one actual original source and installed witness scopes, no V3 test repeat")
    flags=("sourceAndInstalledAllEightExact","allFourCurrentStrictPassed","originalWebV1WholeFailureRetained","originalWebV2WholeFailureRetained","originalWebV2ReportAbsentRetained","originalV1SourceAndV2SourceInstalledAllEight25Exact","exactTwoLineTransportInverse","oldScopedActualSuccess","allFourOldStrictMissingOnly","oldPriorOriginal70Retained","historicalOldRawNotReread","noNewSourceRuntime","noNewInstalledRuntime","noNewPack","noNewWasmBuild","noNewOwnerCompilerInstall","priorOldDigestCarryOnly","sourceActualRunV2","installedActualRunV2","originalV2InstalledBothStrictModesCarriedExact","noNewInstalledStrictRuntime","noNewFocusedSourceRuntime")
    need(all(j[k]is True for k in flags),"asset unchanged old and both original V1/V2 failures retained, no redundant runtime")
    source_type=(r/"packages/tria-web/test/r99-static-branch-glb.types.ts").read_bytes()
    need(H(source_type)==w["types"]["fixtureSha256"]==w["sourceTypeFixtureSha256"]==w["installedTypeFixtureSha256"]=="8fa587a47bf160848fe05d0afed760caffc6e93094d0148377097e1b70ed20df" and w["typeLiteralReplacements"]==0 and w["typeInverseExact"] and w["types"]["resolutions"]==["Bundler","NodeNext"],"exact installed archived actual both modes and same source fixture")
    for mode in ("Bundler","NodeNext"):
        n="source-type-"+mode;v=load(f[n+".command.json"]);cfg=load(f[n+".json"])
        pkg=r/"packages/tria-web";compiler=pkg/"node_modules/typescript/bin/tsc"
        need(v["argv"]==["node",str(compiler),"--project",v["cwd"]+"/"+n+".json","--pretty","false"]and v["exit"]==0 and f[n+".exit"]==b"0\n"and not f[n+".stdout"]and not f[n+".stderr"],"actual missing asset current source strict command and no diagnostics")
        need(cfg==dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module="ESNext"if mode=="Bundler"else"NodeNext",moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[],paths={"@tria-rs/web":[str(pkg/"src/index.ts")],"@tria-rs/web/gpu":[str(pkg/"src/gpu.ts")]}),files=[str(pkg/"test/r99-static-branch-glb.types.ts")]),"exact asset source strict full config")
        need(j["sourceStrictModes"][mode]==load(f[n+".receipt.json"])==dict(actualExit=0,diagnostics=[]),"current source strict actual mode")
    producer={"originalSourceSdkLog":old/"sdk.log","originalSourceSdkExit":old/"sdk.exit","originalInstalledNpmLog":old/"npm-consumer.log","originalInstalledNpmExit":old/"npm-consumer.exit","canonicalArchive":old/"npm/tria-rs-web-1.0.0.tgz","sdkEmission":old/"sdk-emission.json","supplementalReport":s/"supplemental-package-report.json","archivedWitnessReceipt":s/"archived-witnesses.json","commonJoin":s/"common-join.json","sharedAdoption":s/"adoption.json"}
    need(all(j[k]==M(v.read_bytes())for k,v in producer.items()),"one exact shared original raw and current actual tail producer joined to asset")
    return dict(owner=M(f["static-branch-glb-join.json"]),manifest=M(f["manifest.json"]),rawMarkerSha256=x["rawMarkerSha256"],rawPhysicalMarkerSha256=x["rawPhysicalMarkerSha256"],transport=transport)
def calculate(r,s,w):
    p,h,source_pin=source(r);old,packed,a,rep,co=bins(r,s,p)
    hs=hard(r,s,s/"hierarchy-snapshot",w);branch_join=branch(r,s,old,a,rep,p)
    prior=rd(r/"scripts/r99-fresh-host/prior-r98-main-scope.json");q=rd(r/ROOTDIR/"old-prior-r98-main-pins.json")
    need(a["retainedRawGroups"]==prior["markerGroups"] and len(a["retainedRawGroups"])==67 and a["installedTap"][:78]==prior["installedTap"] and len(a["installedTap"])==81 and sum(v["tests"]for v in a["installedTap"])==615,"literal all old67 raw groups, all81 actual original TAP")
    w0={k:v for k,v in rep.items()if k.endswith("Witness")};new={"hierarchySnapshotWitness","hierarchyTranslationConsistencyWitness","staticBranchGlbWitness"}
    need(len(w0)==83 and {k:H(C(v))for k,v in w0.items()if k not in new}==q["witnesses"],"all prior80 semantic witnesses (including two actual new V3 missing-tail) and current3 archived exact")
    types0={k:v["types"]for k,v in w0.items()if "types"in v};need(len(types0)==70 and {k:v for k,v in types0.items()if k not in new}==q["strictTypes"]and all(v["resolutions"]==["Bundler","NodeNext"]for v in types0.values()),"all70 original actual installed strict fixtures carried; four actual focused source current via owners")
    need(rep["toolchain"]==dict(node="v24.22.3",npm="11.19.1",typescript="Version 6.0.2") and co["tailCommands"]==M((s/"tail/commands.json").read_bytes()),"same current actual missing-tail command receipt")
    inv,ler=lessons(r,s,packed,rep,prior)
    binding=rd(r/"packages/tria-web/wasm/BUILD_BINDING.json")
    need(len(binding["inputs"]["files"])==438 and binding["inputs"]["sha256"]==p["compilerInputSha256"] and len(binding["outputs"])==11 and M((r/"packages/tria-web/wasm/BUILD_BINDING.json").read_bytes())==p["binding"],"exact carried original actual V1 generated binding and current Web compiler map")
    need(all(H((r/n).read_bytes())==h0==H(direct(r,E,n))for n,h0 in binding["inputs"]["files"].items()),"exact all current compiler inputs, no build")
    sys.path.insert(0,str(r/"scripts/r99-fresh-host"));from prior_parser import binary_exports
    ps=rd(r/"scripts/r99-sdk-web-v2/web-source-pins.json");abi={}
    for stem,oldrows in prior["rawAbi"].items():
        cur=binary_exports((r/"packages/tria-web/wasm"/(stem+"_bg.wasm")).read_bytes());adds=ps["rawAbiAdds"][stem];need(cur==sorted(oldrows+[[n,"function"]for n in adds]),"exact carried additive ABI");abi[stem]=dict(count=len(cur),sha256=H(C(cur)),added=adds,exports=cur)
    need(H(C(abi))==p["maps"]["rawAbi"]["sha256"],"exact independent V2 actual raw ABI")
    return dict(allExact=True,scope="R99 shared V3 partial continuation, original V1/V2 whole failures immutable",source=E,tree=ET,helper=source_pin["head"],helperTree=source_pin["tree"],inputCount=438,outputCount=11,generated=p["generated"],rawAbi=abi,originalV1WholeFailureRetained=True,originalV2WholeFailureRetained=True,originalV2StandardReportAbsent=True,sourceTests=983,installedTests=615,installedTapBlocks=81,installedTypeFixtures=70,canonicalMembers=70,archivedActualWitnesses=81,newActualTailWitnesses=2,all83Witnesses=True,oldRawMarkerGroups=67,newOwnerRawGroups=4,all67PriorRawGroups=True,all70InstalledStrictOriginalActual=True,allFourFocusedSourceCurrentActual=True,allNineLearningLessons=True,actualTailCommands=14,noNewSourceRuntime=True,noNewInstalledRuntime=True,noNewPack=True,noNewWasmBuild=True,noNewTypeScriptEmission=True,noNewGpuStrictRun=True,noNewStandaloneStrictRun=True,priorActualR99WebBuildCarried=True,canonicalArchive=p["canonicalArchive"],packageFiles=packed,packageMapSha256=H(C(packed)),originalV2SourceLog=p["source"],originalV2ConsumerLog=p["npm"],originalV2ConsumerExit=1,sdkEmission=p["sdkEmission"],sourceNamedSha256=a["sourceNamedSha256"],installedTap=a["installedTap"],installedInventorySha256=inv,learning=ler,archivedWitnessReceipt=M((s/"archived-witnesses.json").read_bytes()),supplementalReport=M((s/"supplemental-package-report.json").read_bytes()),commonJoin=M((s/"common-join.json").read_bytes()),hierarchyOwner=hs,branchOwner=branch_join,originalV2Prior=PIN)
def main():
    a=argparse.ArgumentParser();a.add_argument("mode",choices=("post","hard"));a.add_argument("--repo",type=Path,required=True);a.add_argument("--suite",type=Path,required=True);a.add_argument("--sdk-work",type=Path,required=True);a=a.parse_args()
    r=a.repo.resolve();s=a.suite.resolve();x=calculate(r,s,a.sdk_work.resolve());dest=s/"strict-receipt.json"
    if a.mode=="post":need(not dest.exists(),"new independent V3 pure global receipt");dump(dest,x)
    else:need(rd(dest)==x,"exact pure global V3 receipt hard")
    print(json.dumps(dict(allExact=True,sourceTests=983,installedTests=615,canonicalMembers=70,archivedActualWitnesses=81,newActualTailWitnesses=2,actualTailCommands=14,currentFocusedSourceModes=4,receipt=M(dest.read_bytes())),sort_keys=True))
if __name__=="__main__":main()
