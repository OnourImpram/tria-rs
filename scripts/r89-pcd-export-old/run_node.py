#!/usr/bin/env python3
"""R89 genuine old native-owned PCD absence, both entry points, source and actual installed."""
import argparse
from common import *
from tap_transport import replay_web
REPLACE=(
    (b'"../src/index.ts"',b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
    (b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
    (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),
    (b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
)
def main():
    ap=argparse.ArgumentParser()
    for n in ("repo","prior","compiler","setup","out","work"):ap.add_argument("--"+n,type=Path,required=True)
    a=ap.parse_args();r=a.repo.resolve();o=a.out.resolve();w=a.work.resolve()
    need(not o.exists()and not o.is_relative_to(r)and not w.exists()and not w.is_relative_to(r),"isolated fresh consumer/evidence")
    o.mkdir(parents=True);w.mkdir(parents=True);rc=1
    try:
        pins,src=source(r);dump(o/"source-pin.json",src);g=guard(r)
        prior=shared_prior(r,a.prior.resolve());setup=a.setup.resolve()
        need(load((setup/"prior-fresh-verified.json").read_bytes())==prior and load((setup/"summary.json").read_bytes())==dict(classification="no_gap_observed",lane="setup",failedGuards=[]) and load((setup/"manifest.json").read_bytes())["files"]=={n:M(b)for n,b in files(setup).items()if n!="manifest.json"},"literal shared prior pure replay and actual setup raw manifest")
        dump(o/"prior-package.json",prior);dump(o/"prior-shared-setup-binding.json",dict(manifest=M((setup/"manifest.json").read_bytes()),summary=M((setup/"summary.json").read_bytes()),verified=M((setup/"prior-fresh-verified.json").read_bytes()),verifier=SHARED_VERIFIER,verifierSha256=SHARED_VERIFIER_SHA))
        tsc=a.compiler.resolve()/"node_modules/typescript/bin/tsc";need(tsc.is_file()and not tsc.resolve().is_relative_to(r),"same one shared compiler")
        for n,args,want in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",tsc,"--version"],b"Version 6.0.2\n")):
            b,e,c=capture(o,n,args,r);need(c==0 and not e and b==want,"actual pinned tool "+n)
        sf=r/"packages/tria-web/test/r89-pcd-export.test.mjs";tf=r/"packages/tria-web/test/r89-pcd-export.types.ts"
        old=sf.read_bytes();installed=old
        for x,y in REPLACE:
            need(installed.count(x)==1 and installed.count(y)==0,"sole fixture route "+x.decode());installed=installed.replace(x,y,1)
        inv=installed
        for x,y in reversed(REPLACE):
            need(inv.count(y)==1 and inv.count(x)==0,"sole inverse route");inv=inv.replace(y,x,1)
        need(inv==old and M(installed)==pins["installedFixture"],"all six literal installed substitutions, inverse exact")
        dump(o/"fixture-adaptation.json",dict(source=M(old),installed=M(installed),literalReplacements=6,inverseExact=True))
        consumer=w/"consumer";consumer.mkdir();dump(consumer/"package.json",dict(name="r89-pcd-export-old-consumer",private=True,type="module"))
        archive=a.prior.resolve()/PRIOR_PREFIX/"npm/tria-rs-web-1.0.0.tgz"
        need(M(archive.read_bytes())==dict(bytes=3211163,sha256="cc3b1aad63608d7cf6b0bc7c1a4b993c14e65c35ee56de61fb862b6e557b6127"),"exact prior admitted canonical installed tar")
        b,e,c=capture(o,"install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--package-lock=false",archive],consumer);need(c==0,"actual offline install of admitted same canonical archive")
        pkg=consumer/"node_modules/@tria-rs/web";before={n:M(b)for n,b in files(pkg).items()}
        need(before==prior["priorPackageFiles"]and len(before)==70,"all exact installed70 prior canonical bytes")
        dump(o/"installed-before.json",before);(consumer/sf.name).write_bytes(installed);(consumer/tf.name).write_bytes(tf.read_bytes());results={}
        for n,args,cwd in (("source",["node","--test","--test-reporter=tap",sf],r),("installed",["node","--test","--test-reporter=tap",sf.name],consumer)):
            b,e,c=capture(o,n,args,cwd);v=replay_web(g,b,e,c,"old");dump(o/(n+".receipt.json"),v);results[n]=v
        need(results["source"]["markers"]==results["installed"]["markers"],"every source and installed old raw marker literal incl complete healthy files and RGBA")
        for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            for kind in ("source","installed"):
                n=kind+"-type-"+res
                cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"],allowImportingTsExtensions=True),files=[str(tf if kind=="source"else consumer/tf.name)])
                if kind=="source":cfg["compilerOptions"]["paths"]={"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")]}
                conf=(w if kind=="source"else consumer)/(n+".json");dump(conf,cfg);(o/(n+".json")).write_bytes(conf.read_bytes())
                b,e,c=capture(o,n,["node",tsc,"--project",conf,"--pretty","false"],w if kind=="source"else consumer)
                v=g["types"](b.decode(),e.decode(),c,"old");dump(o/(n+".receipt.json"),v);results[n]=v
        after={n:M(b)for n,b in files(pkg).items()};need(after==before and not status(r),"literal all70 installed unchanged and source clean");dump(o/"installed-after.json",after)
        need(len(results)==6,"two genuine Node and four genuine strict TypeScript results")
        dump(o/"node-join.json",dict(allExact=True,sourceAndInstalledTwoHealthySixRed=True,allFourStrictOnlyMissingApi=True,priorPackageAll70Exact=True,allEightRawMarkerRowsLiteral=True,sourceUnchanged=True,bothCpuAndAssetEntries=True,oldPublicAndRawMissing=True,results=results))
        dump(o/"summary.json",dict(classification="confirmed_guarded_red",lane="node",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="node",type=type(exc).__name__,error=str(exc)))
    finally:
        (o/"final-status.txt").write_bytes(status(r));finalize(o,"node")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
