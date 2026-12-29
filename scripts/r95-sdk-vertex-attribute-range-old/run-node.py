#!/usr/bin/env python3
"""Genuine frozen old source/installed TAP and all four strict TS modes."""
import argparse,shutil
from common import *
from verify_prior_fresh import verify
F="r95-vertex-attribute-range.test.mjs"
T="r95-vertex-attribute-range.types.ts"
ROUTES=[('"../src/index.ts"','"@tria-rs/web"'),('"../src/gpu.ts"','"@tria-rs/web/gpu"'),('"../wasm/tria_wasm.js"','"@tria-rs/web/wasm/tria_wasm.js"'),('"../wasm/tria_wasm_gpu.js"','"@tria-rs/web/wasm/tria_wasm_gpu.js"'),('"../wasm/tria_wasm_bg.wasm"','"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"'),('"../wasm/tria_wasm_gpu_bg.wasm"','"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"')]
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","out","prior","setup","compiler-dir","install-dir"):a.add_argument("--"+n,type=Path,required=True)
    v=a.parse_args();r=v.repo.resolve();o=v.out.resolve();stage=v.install_dir.resolve();isolated(r,o);rc=1
    try:
        pin=source(r);dump(o/"source-pin.json",pin);g=guard(r);q=verify(r,v.prior);dump(o/"prior-package.json",q)
        sf=files(v.setup);need(load(sf["summary.json"])==dict(classification="no_gap_observed",lane="setup",failedGuards=[])and load(sf["manifest.json"])["files"]=={n:M(b)for n,b in sf.items()if n!="manifest.json"}and load(sf["prior-fresh-verified.json"])==q and load(sf["setup-join.json"])["allExact"],"one prior actual setup complete and same package")
        check_tools(r,o,"node");compiler=v.compiler_dir.resolve()/"node_modules/typescript/bin/tsc";b,e,c=capture(o,"typescript-version",["node",compiler,"--version"],r);need(c==0 and not e and b==b"Version 6.0.2\n","one already installed locked TypeScript")
        pkg=r/"packages/tria-web";source_fixture=(pkg/"test"/F).read_bytes();src=source_fixture.decode();installed=src
        for a,b in ROUTES:need(installed.count(a)==1,"one literal source route "+a);installed=installed.replace(a,b)
        inverse=installed
        for a,b in reversed(ROUTES):need(inverse.count(b)==1,"one installed route "+b);inverse=inverse.replace(b,a)
        need(inverse.encode()==source_fixture,"exact literal six-route inverse")
        need(not stage.exists()and not stage.is_relative_to(r),"new isolated install consumer directory");stage.mkdir(parents=True);consumer=stage/"consumer";consumer.mkdir()
        (consumer/"package.json").write_text('{"name":"r95-vertex-attribute-range-old-consumer","version":"1.0.0","private":true,"type":"module"}\n')
        archive=v.prior.resolve()/"dist/r94-combined-fresh-web/npm/tria-rs-web-1.0.0.tgz"
        b,e,c=capture(o,"install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--package-lock=false",archive],consumer);need(c==0,"actual isolated install exact prior canonical tar")
        ip=consumer/"node_modules/@tria-rs/web";before=raw_map(ip);need(before==q["priorPackageFiles"],"all70 exact installed package before")
        dump(o/"installed-before.json",before);(consumer/F).write_text(installed);shutil.copyfile(pkg/"test"/T,consumer/T)
        dump(o/"fixture-adaptation.json",dict(source=M(source_fixture),installed=M(installed.encode()),literalReplacements=6,inverseExact=True))
        results={}
        for n,cwd,path in (("source",r,pkg/"test"/F),("installed",consumer,F)):
            b,e,c=capture(o,n,["node","--test","--test-reporter=tap",path],cwd);need(not e,"exact old Node stderr");x=g["node"](b,c,"red");dump(o/(n+".receipt.json"),x);results[n]=x
        need(results["source"]["witnesses"]==results["installed"]["witnesses"] and results["source"]["controls"]==results["installed"]["controls"],"all8 source/installed actual marker rows exact")
        for mode,module in (("Bundler","ESNext"),("NodeNext","NodeNext")):
            for lane,cwd,fixture in (("source-type",stage,pkg/"test"/T),("type",consumer,consumer/T)):
                n=lane+"-"+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[]),files=[str(fixture)])
                if lane=="source-type":cfg["compilerOptions"]["paths"]={"@tria-rs/web":[str(pkg/"src/index.ts")],"@tria-rs/web/gpu":[str(pkg/"src/gpu.ts")]}
                dump(cwd/(n+".json"),cfg);dump(o/(n+".json"),cfg)
                b,e,c=capture(o,n,["node",compiler,"--project",cwd/(n+".json"),"--pretty","false"],cwd);need(not e,"exact old TS stderr");x=g["types"](b,c,"red");dump(o/(n+".receipt.json"),x);results[n]=x
        after=raw_map(ip);dump(o/"installed-after.json",after);need(before==after and len(results)==6 and not git(r,"status","--porcelain","--untracked-files=all"),"no package or source mutation across all prior actual modes")
        dump(o/"node-join.json",dict(allExact=True,sourceAndInstalledHealthy=2,sourceAndInstalledIntentionalRed=6,strictModes=["Bundler","NodeNext"],allFourStrictMissingOnly=True,installedBeforeAfterExact=True,actualNamedCases=8,results=results,newWebBuild=False,newPack=False))
        mark(o,"node","confirmed_guarded_red");rc=0
    except Exception as ex:mark(o,"node","inconclusive",ex)
    finally:finalize(o,"node")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
