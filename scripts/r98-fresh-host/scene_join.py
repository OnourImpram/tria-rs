"""Independent exact current scene-selection source, packed, physical and owner join."""
import re,runpy
from pathlib import Path
from common import *
def verify_scene_owner(r,o,sdk,npm,w,names):
    n=runpy.run_path(str(r/"scripts/npm_consumer.py"),run_name="pure_current_scene_join")
    a=n["scene_selection_observation"](sdk,"spec")
    blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm)
    selected=[b for b in blocks if "# R98_SCENE_WEB "in b];need(len(blocks)==78 and len(selected)==1,"one actual scene packed suite")
    b=n["scene_selection_observation"](selected[0],"tap")
    need(a==b and all(w[k]==v for k,v in a.items())and len(a["markers"])==len(a["rawGroups"])==8 and a["physicalMarkerRows"]==13 and a["oldMarkerRowsSha256"]=="1e26ed96b850145d1029a4fffe0d8879ca98526f35d8b4241c64ee04349257f2","all exact source/packed logical and physical, plus original actual reference")
    for tag,count in (("R98_SCENE_WEB",8),("R98_SCENE_BYTES",13)):
        s=[l.removeprefix(tag+" ")for l in sdk.splitlines()if l.startswith(tag+" ")]
        t=[l.removeprefix("# "+tag+" ")for l in selected[0].splitlines()if l.startswith("# "+tag+" ")]
        need(s==t and len(s)==count,"literal current physical/logical reporter payloads "+tag)
    source_type=(r/"packages/tria-web/test/r98-scene-selection.types.ts").read_bytes()
    installed=source_type.replace(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"',1)
    need(H(source_type)==w["sourceTypeFixtureSha256"]=="660f990586b585b38f29afd40bac16f8915e6472195b74e597f5a9b0ae1c4ca7"and H(installed)==w["installedTypeFixtureSha256"]=="4edb85964d12d12ac2ccbc0c81a44a904d1321e08baaceca8aebad15a4bb191f"and installed.count(b'"@tria-rs/web/gpu"')==1 and installed.replace(b'"@tria-rs/web/gpu"',b'"../src/gpu.ts"',1)==source_type and w["typeLiteralReplacements"]==1 and w["typeInverseExact"]and w["types"]==dict(fixtureSha256=H(installed),resolutions=["Bundler","NodeNext"]),"exact sole installed type adaptation and both modes")
    j=rd(o/"scene-selection/scene-selection-join.json")
    need(j["allExact"]and [j[k]for k in ("sourceTests","installedTests","packageMembers")]==[8,8,70]and j["source"]==j["installed"]==a and j["currentCanonicalWitness"]==w and j["installedStrict"]==w["types"] and set(j["sourceStrictModes"])=={"Bundler","NodeNext"},"same current actual scene owner witness and four strict modes")
    flags=("sourceAndInstalledAllEightExact","oldScopedActualSuccess","oldV3WholeFailureRetained","oldV4WholeFailureRetained","oldPureTupleListSupplementAdmitted","allFourOldStrictMissingOnly","allFourCurrentStrictPassed","oldPriorOriginal70Retained","oldNoBuildOrPack","noNewOwnerWebBuild","noNewOwnerPack","noNewOwnerCompilerInstall","noNewFocusedSourceRuntime")
    need(all(j[k]is True for k in flags),"exact scoped current and old targeted scene provenance without duplicate producer")
    need(all(j[k]==M((o/n0).read_bytes())for k,n0 in names.items()),"same shared source/installed/package/emission producer as SDK")
    return M((o/"scene-selection/scene-selection-join.json").read_bytes())
