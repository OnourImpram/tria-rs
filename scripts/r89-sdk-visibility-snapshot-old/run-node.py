#!/usr/bin/env python3
"""R89 exact both-entry old public/raw, real source + installed and strict both modes."""
import argparse,sys
from pathlib import Path
from common import *
pv=prior_verifier();verify=pv['verify'];PREFIX=pv['PREFIX']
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
    a=ap.parse_args();r=a.repo.resolve();o=a.out.resolve();w=a.work.resolve();need(not o.exists()and not o.is_relative_to(r)and not w.exists()and not w.is_relative_to(r),"isolated new owner dirs")
    o.mkdir(parents=True);w.mkdir(parents=True);rc=1
    try:
        pins,src=source(r);dump(o/"source-pin.json",src)
        g=guard(r,"scripts/verify-r89-visibility-snapshot.py")
        prior=verify(r,a.prior.resolve());shared=load((a.setup/"prior-fresh-verified.json").read_bytes());need(shared==prior and load((a.setup/"summary.json").read_bytes())==dict(classification="no_gap_observed",lane="setup",failedGuards=[]) and load((a.setup/"manifest.json").read_bytes())["files"]=={n:M(b)for n,b in files(a.setup).items()if n!="manifest.json"},"literal shared prior setup replay and actual setup manifest exact")
        dump(o/"prior-package.json",prior)
        tsc=a.compiler.resolve()/"node_modules/typescript/bin/tsc";need(tsc.is_file()and not tsc.resolve().is_relative_to(r),"same single shared isolated TS compiler")
        for n,args,want in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",tsc,"--version"],b"Version 6.0.2\n")):
            b,e,c=capture(o,n,args,r);need(c==0 and b==want and not e,"actual pinned tool "+n)
        sf=r/"packages/tria-web/test/r89-visibility-snapshot.test.mjs";tf=r/"packages/tria-web/test/r89-visibility-snapshot.types.ts"
        # Source old fixture uses actual accepted generated artifacts, not a mock.
        prior_source=sf.read_bytes();installed=prior_source
        for x,y in REPLACE:need(installed.count(x)==1 and installed.count(y)==0,"one exact route");installed=installed.replace(x,y,1)
        inverse=installed
        for x,y in reversed(REPLACE):need(inverse.count(y)==1 and inverse.count(x)==0,"one exact inverse route");inverse=inverse.replace(y,x,1)
        need(inverse==prior_source and M(installed)==pins["installedFixture"],"all six literal packed route substitutions and exact inverse")
        dump(o/"fixture-adaptation.json",dict(source=M(prior_source),installed=M(installed),literalReplacements=6,inverseExact=True))
        consumer=w/"consumer";consumer.mkdir();dump(consumer/"package.json",dict(name="r89-visibility-snapshot-old-consumer",private=True,type="module"))
        archive=a.prior.resolve()/PREFIX/"npm/tria-rs-web-1.0.0.tgz"
        b,e,c=capture(o,"install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--package-lock=false",str(archive)],consumer);need(c==0,"actual isolated offline npm install of admitted same canonical archive")
        pkg=consumer/"node_modules/@tria-rs/web";before={n:M(v)for n,v in files(pkg).items()};need(before==prior["priorPackageFiles"],"all installed70 exact before old runtime")
        dump(o/"installed-before.json",before)
        (consumer/"r89-visibility-snapshot.test.mjs").write_bytes(installed);(consumer/tf.name).write_bytes(tf.read_bytes())
        results={}
        for name,args,cwd in (("source",["node","--test","--test-reporter=tap",sf],r),("installed",["node","--test","--test-reporter=tap","r89-visibility-snapshot.test.mjs"],consumer)):
            b,e,c=capture(o,name,args,cwd);need(not e,"actual old Node stderr empty");v=g["node"](b,c,"red");v.update(exitSha256=H((o/(name+".exit")).read_bytes()),stderrBytes=len(e),stderrSha256=H(e));dump(o/(name+".receipt.json"),v);results[name]=v
        need(results["source"]["witnesses"]==results["installed"]["witnesses"] and results["source"]["controls"]==results["installed"]["controls"],"both complete same old raw marker rows and two healthy")
        for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            for kind in ("source","installed"):
                n=("source-"if kind=="source"else "")+"type-"+res
                cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"],allowImportingTsExtensions=True),files=[str(tf if kind=="source"else consumer/tf.name)])
                if kind=="source":cfg["compilerOptions"]["paths"]={"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")]}
                conf=(w if kind=="source"else consumer)/(n+".json");dump(conf,cfg);(o/(n+".json")).write_bytes(conf.read_bytes())
                b,e,c=capture(o,n,["node",tsc,"--project",conf,"--pretty","false"],w if kind=="source"else consumer)
                need(not e,"actual exact strict stderr");v=g["types"](b,c,"red");v.update(exitSha256=H((o/(n+".exit")).read_bytes()),stderrBytes=len(e),stderrSha256=H(e));dump(o/(n+".receipt.json"),v);results[n]=v
        after={n:M(v)for n,v in files(pkg).items()};need(after==before and not status(r),"all70 installed unchanged after runtime and exact clean source")
        dump(o/"installed-after.json",after)
        need(len(results)==6,"two actual Node and four actual TypeScript lanes")
        dump(o/"node-join.json",dict(allExact=True,sourceAndInstalledTwoHealthySixRed=True,allFourStrictOnlyMissingApi=True,priorPackageAll70Exact=True,sourceUnchanged=True,bothCpuAndAssetEntries=True,oldPublicAndRawMissing=True,results=results))
        dump(o/"summary.json",dict(classification="confirmed_guarded_red",lane="node",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="node",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"node")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
