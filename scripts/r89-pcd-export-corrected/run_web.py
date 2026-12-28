#!/usr/bin/env python3
"""R89 current same-producer source/packed PCD observed proof, no extra pack/runtime."""
import argparse,ast,re
from common import *
from tap_transport import decode
def observe_web(r,e):
    g=guard(r)
    log=(e/"sdk.log").read_bytes();npm=(e/"npm-consumer.log").read_bytes()
    need((e/"sdk.exit").read_text().strip()==(e/"npm-consumer.exit").read_text().strip()=="0","actual same-host whole SDK and npm producer success")
    source_lines=log.decode().splitlines();npm_text=npm.decode()
    names=[entry+": R89 "+title for entry in g["ENTRIES"]for title in g["TITLES"]]
    actual=[]
    for l in source_lines:
        m=re.fullmatch(r"[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)",l)
        if m and m[1]in names:actual.append(m[1])
    need(actual==names,"all eight actual current named PCD source spec success rows")
    p=r/"scripts/npm_consumer.py";tree=ast.parse(p.read_bytes())
    fs=[x for x in tree.body if isinstance(x,ast.FunctionDef)and x.name=="pcd_export_marker_rows"]
    need(len(fs)==1,"one exact PCD-only product witness transport function")
    ns={"re":re,"json":json};exec(compile(ast.Module(body=fs,type_ignores=[]),str(p),"exec"),ns)
    text_source,source_markers=ns["pcd_export_marker_rows"](source_lines,tap=False)
    blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm_text)
    chosen=[b for b in blocks if "R89_PCD_EXPORT_WEB "in b]
    need(len(chosen)==1,"exact one actual installed PCD TAP block from canonical pack log")
    raw=chosen[0].encode();decoded,transport=decode(raw)
    # This is the actual installed TAP block from the canonical producer's merged
    # log. Separate subprocess stderr was not retained by npm_consumer and is
    # not asserted; derive the TAP-only marker validation from this exact block.
    installed=g["web"](decoded.decode(),"",0,"corrected");need(installed["stdout"]==transport["decoded"],"exact extracted literal TAP-only validation")
    text_installed,installed_markers=ns["pcd_export_marker_rows"](chosen[0].splitlines(),tap=True)
    need(installed_markers==installed["markers"]==source_markers and text_installed==text_source and len(source_markers)==8,"every complete source and installed actual current marker literal")
    archive=(e/"npm/tria-rs-web-1.0.0.tgz").read_bytes();report=(e/"npm/web-package-report.json").read_bytes();emission=(e/"sdk-emission.json").read_bytes()
    rep=load(report);witness=rep["pcdExportWitness"];marker_sha=H("\n".join(text_source).encode());row_sha=H(json.dumps(source_markers,sort_keys=True,separators=(",",":")).encode())
    need(witness["tests"]==8 and witness["literalReplacements"]==6 and witness["inverseExact"]is True and witness["markers"]==source_markers and witness["rawMarkerSha256"]==marker_sha and witness["markerRowsSha256"]==row_sha and witness["gold"]==g["GOLD"],"exact canonical current packed PCD witness and independent authored wire gold")
    need(witness["sourceFixtureSha256"]==H((r/"packages/tria-web/test/r89-pcd-export.test.mjs").read_bytes()) and witness["installedFixtureSha256"]=="185483461fd5c8e9ff6021742490ab6715d923829ac02e2ab0bc505aedaa2006","literal source and mechanically adapted actual installed fixture")
    ty=witness["types"];need(ty==dict(fixtureSha256=H((r/"packages/tria-web/test/r89-pcd-export.types.ts").read_bytes()),resolutions=["Bundler","NodeNext"])and npm_text.count("Packed strict declarations passed: Bundler")==npm_text.count("Packed strict declarations passed: NodeNext")==1,"actual canonical installed strict both modes and exact fixture")
    need(rep["archiveBytes"]==len(archive)and rep["archiveSha256"]==H(archive),"actual canonical packed archive binding")
    return dict(sourceNames=actual,sourceMarkers=source_markers,installedMarkers=installed_markers,sourceMarkerSha256=marker_sha,installedMarkerSha256=H("\n".join(text_installed).encode()),markerRowsSha256=row_sha,canonicalWitness=witness,sdkLog=M(log),npmLog=M(npm),archive=M(archive),report=M(report),emission=M(emission),installedTap=dict(rawBlock=M(raw),decodedBlock=M(decoded),transport=transport,mergedCanonicalLog=True,separateStderrClaim=False))
def main():
    ap=argparse.ArgumentParser()
    for n in ("repo","evidence","v1","v2","setup","compiler","work"):ap.add_argument("--"+n,type=Path,required=True)
    a=ap.parse_args();r=a.repo.resolve();e=a.evidence.resolve();o=e/"pcd-export";w=a.work.resolve()
    need(not o.exists()and not w.exists()and not w.is_relative_to(r),"new owner proof dir and isolated strict configs")
    o.mkdir(parents=True);w.mkdir(parents=True);rc=1
    try:
        src=source(r,web=True);dump(o/"source-pin.json",src)
        old,hist=previous_web(r,a.v1.resolve(),a.v2.resolve(),a.setup.resolve())
        nv=receipt(r,"prior-native-independent.json",NATIVE_PIN)
        need(nv["all12Actual"] and nv["originalProviderConclusion"]=="failure"and not nv["nativeRerun"],"exact independently admitted previous native actual scope, original failure retained")
        dump(o/"prior-binding.json",dict(v1Independent=HIST_PIN,v2Independent=NODE_PIN,v1ProviderConclusion="failure",v2ProviderConclusion="success",exactV1ActualSource=True,exactV2ActualBothEntriesAndStrict=True,allOldMarkersExact=True,priorOfficialActualExact=True,priorOfficialNoRerun=True,priorNativeIndependent=NATIVE_PIN))
        observed=observe_web(r,e);held=[x for x in old["actualMarkers"]if x["case"]=="healthy"]
        need(held==[x for x in observed["sourceMarkers"]if x["case"]=="healthy"] and observed["canonicalWitness"]["control"]==held[0]["control"],"literal complete old native/Web healthy packed wire and frame controls")
        tsc=a.compiler.resolve();need(tsc.is_file()and tsc.name=="tsc","single existing shared fresh compiler")
        b,err,c=capture(o,"typescript-version",["node",tsc,"--version"],r);need(c==0 and b==b"Version 6.0.2\n"and not err,"actual same compiler tool")
        g=guard(r);types={}
        tf=r/"packages/tria-web/test/r89-pcd-export.types.ts"
        for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            n="source-type-"+res;cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"],allowImportingTsExtensions=True,paths={"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")]}),files=[str(tf)])
            conf=w/(n+".json");dump(conf,cfg);(o/(n+".json")).write_bytes(conf.read_bytes())
            b,err,c=capture(o,n,["node",tsc,"--project",conf,"--pretty","false"],w);v=g["types"](b.decode(),err.decode(),c,"corrected");dump(o/(n+".receipt.json"),v);types[res]=v
        joined=dict(allExact=True,sourceMarkers=observed["sourceMarkers"],installedMarkers=observed["installedMarkers"],sourceNames=observed["sourceNames"],sourceMarkerSha256=observed["sourceMarkerSha256"],installedMarkerSha256=observed["installedMarkerSha256"],markerRowsSha256=observed["markerRowsSha256"],canonicalWitness=observed["canonicalWitness"],sdkLog=observed["sdkLog"],npmLog=observed["npmLog"],archive=observed["archive"],report=observed["report"],emission=observed["emission"],installedTap=observed["installedTap"],strictModes=["Bundler","NodeNext"],strictSource=types,priorV1FailureRetained=True,priorNativeActualExact=True,priorV2ActualExact=True,retainedHealthyExact=True,oneCanonicalProducer=True,additionalPackedRuntimeExecuted=False)
        dump(o/"pcd-export-join.json",joined);dump(o/"summary.json",dict(classification="no_gap_observed",lane="web",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="web",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"web")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
