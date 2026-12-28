#!/usr/bin/env python3
"""R88 genuine missing native API and healthy direct tangent math, all four profiles."""
import argparse,sys
from pathlib import Path
from common import *
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--repo",required=True,type=Path);ap.add_argument("--out",required=True,type=Path)
    a=ap.parse_args();r=a.repo.resolve();o=a.out.resolve();need(not o.exists()and not o.is_relative_to(r),"new isolated output")
    o.mkdir(parents=True);rc=1;registration=None;original=None;projected=False
    try:
        p,src=source(r);dump(o/"source-pin.json",src)
        g=guard(r,"scripts/verify-r88-tangent-regeneration.py")
        for n,argv,pre in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
            b,e,c=capture(o,n,argv,r);need(c==0 and b.startswith(pre) and not e,"actual pinned tool "+n)
        def cargo(asset,release):
            return ["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if asset else [])+(["--release"]if release else [])
        profiles=[(flavor,profile) for flavor in ("base","assets")for profile in ("debug","release")]
        results={}
        # Actual compile-red on the entire immutable test-only canonical, before projection.
        for flavor,profile in profiles:
            n=flavor+"-"+profile+"-compile";argv=cargo(flavor=="assets",profile=="release")+["--no-run","--message-format=json"]
            b,e,c=capture(o,n,argv,r);v=g["native_compile"](b,e,c)
            v.update(exitSha256=H((o/(n+".exit")).read_bytes()),primaryColumns=[7,34]);dump(o/(n+".receipt.json"),v);results[n]=v
        need(not status(r),"canonical still clean before narrow projection")
        registration=r/"crates/tria-wasm/src/geometry.rs";original=registration.read_bytes()
        remove=b"#[cfg(test)]\nmod r88_tangent_regeneration_tests;\n"
        need(original.count(remove)==1 and original.endswith(remove),"sole final desired module registration")
        projected_bytes=original.removesuffix(remove)
        need(projected_bytes+remove==original,"literal exact inverse")
        dump(o/"native-projection.json",dict(path=registration.relative_to(r).as_posix(),original=M(original),projected=M(projected_bytes),removed=remove.decode(),inverseExact=True,onlyDesiredModule=True,canonicalCompileRedAllFour=True))
        projected=True;registration.write_bytes(projected_bytes)
        need(status(r).decode()==" M crates/tria-wasm/src/geometry.rs\n","only exact test projection")
        # Same retained analytic maths/GLB/RGBA source in both base and assets profiles.
        for flavor,profile in profiles:
            n=flavor+"-"+profile+"-healthy";argv=cargo(flavor=="assets",profile=="release")+["geometry::r88_tangent_regeneration_controls::r88_tangent_native_existing_controls","--","--exact","--show-output","--test-threads=1"]
            b,e,c=capture(o,n,argv,r);v=g["native_host"](b,e,c,"red")
            v.update(exitSha256=H((o/(n+".exit")).read_bytes()));dump(o/(n+".receipt.json"),v);results[n]=v
        controls=[results[flavor+"-"+profile+"-healthy"]["controls"]for flavor,profile in profiles]
        markers=[results[flavor+"-"+profile+"-healthy"]["markers"]for flavor,profile in profiles]
        need(all(x==controls[0]for x in controls)and all(x==markers[0]for x in markers),"all four exact retained eight chart control rows and terminal raw marker")
        registration.write_bytes(original);projected=False
        need(registration.read_bytes()==original and not status(r),"canonical fully restored after actual projection")
        (o/"restored-status.txt").write_bytes(status(r));dump(o/"native-projection-restored.json",dict(exact=True,restored=M(original),original=M(original),clean=True))
        need(len(results)==8,"all eight exact actual compile/healthy profiles")
        dump(o/"native-join.json",dict(allExact=True,canonical=src["canonical"],compileMissingAllFour=True,healthyAllFour=True,allEightNativeMathRowsLiteral=True,baseAndAssetsBoth=True,sourceRestored=True,results=results))
        dump(o/"summary.json",dict(classification="confirmed_guarded_red",lane="native",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(exc).__name__,error=str(exc)))
    finally:
        if projected:
            registration.write_bytes(original)
            dump(o/"native-projection-restored.json",dict(exact=registration.read_bytes()==original,restored=M(registration.read_bytes()),original=M(original),clean=not status(r)))
        (o/"final-status.txt").write_bytes(status(r))
        finalize(o,"native")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
