"""Independent exact current static-branch-glb source, packed, physical and owner join."""
import re,runpy
from pathlib import Path
from common_v2 import *
def verify_branch_owner(r,o,sdk,npm,w,names):
    n=runpy.run_path(str(r/"scripts/npm_consumer.py"),run_name="pure_current_branch_join")
    a=n["static_branch_glb_observation"](sdk,"spec")
    blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm)
    selected=[b for b in blocks if "# R99_BRANCH_WEB "in b];need(len(blocks)==81 and len(selected)==1,"one actual branch packed suite")
    b=n["static_branch_glb_observation"](selected[0],"tap")
    need(a==b and all(w[k]==v for k,v in a.items())and len(a["markers"])==len(a["rawGroups"])==8 and a["physicalMarkerRows"]==25 and a["oldMarkerRowsSha256"]=="3bbdc8fba486c30fb3c2121c26110b913a951627ba5acea6d639b5470741af1f" and a["oldPhysicalMarkerSha256"]=="617be3f7c56cbe480acc745a6f309f0054ecc428a7b154339446ff3b964370cb","all exact source/packed logical and physical, plus original actual reference")
    for tag,count in (("R99_BRANCH_WEB",8),("R99_BRANCH_WEB_BYTES",25)):
        s=[l.removeprefix(tag+" ")for l in sdk.splitlines()if l.startswith(tag+" ")]
        t=[l.removeprefix("# "+tag+" ")for l in selected[0].splitlines()if l.startswith("# "+tag+" ")]
        need(s==t and len(s)==count,"literal current physical/logical reporter payloads "+tag)
    source_type=(r/"packages/tria-web/test/r99-static-branch-glb.types.ts").read_bytes()
    need(H(source_type)==w["sourceTypeFixtureSha256"]==w["installedTypeFixtureSha256"]=="8fa587a47bf160848fe05d0afed760caffc6e93094d0148377097e1b70ed20df" and w["typeLiteralReplacements"]==0 and w["typeInverseExact"]and w["types"]==dict(fixtureSha256=H(source_type),resolutions=["Bundler","NodeNext"]),"literal installed type fixture and both modes")
    j=rd(o/"static-branch-glb/static-branch-glb-join.json")
    need(j["allExact"]and [j[k]for k in ("sourceTests","installedTests","packageMembers")]==[8,8,70]and j["source"]==j["installed"]==a and j["currentCanonicalWitness"]==w and j["installedStrict"]==w["types"] and j["sourceStrictModes"]=={m:dict(actualExit=0,diagnostics=[])for m in ("Bundler","NodeNext")},"same current actual branch owner witness and four strict modes")
    flags=("sourceAndInstalledAllEightExact","oldScopedActualSuccess","allFourOldStrictMissingOnly","allFourCurrentStrictPassed","oldPriorOriginal70Retained","oldNoBuildOrPack","noNewOwnerWebBuild","noNewOwnerPack","noNewOwnerCompilerInstall","noNewFocusedSourceRuntime")
    need(all(j[k]is True for k in flags),"exact scoped current and old branch provenance without duplicate producer")
    need(all(j[k]==M((o/n0).read_bytes())for k,n0 in names.items()),"same shared source/installed/package/emission producer as SDK")
    need(all(j[k] is True for k in ("originalWebV1WholeFailureRetained","originalWebV1AssetInstalledAbsent","originalWebV1AssetFocusedSourceStrictAbsent","originalV1SourceAndCurrentAllEight25Exact","generatedTenCarriedExact","noNewWasmBuild")) and j["sharedAdoption"]==M((o/"adoption.json").read_bytes()),"exact actual branch V2 prior carry and all8/25 current")
    return M((o/"static-branch-glb/static-branch-glb-join.json").read_bytes())
