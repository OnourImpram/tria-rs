#!/usr/bin/env python3
"""Actual R87 old compile-red and healthy asset/noasset debug/release controls."""
import argparse,sys
from pathlib import Path
from common import *
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--repo",required=True,type=Path);ap.add_argument("--out",required=True,type=Path)
    a=ap.parse_args();r=a.repo.resolve();o=a.out.resolve();need(not o.exists()and not o.is_relative_to(r),"new isolated output")
    o.mkdir(parents=True);rc=1;model=None;original=None;projected=False
    try:
        p,src=source(r);dump(o/"source-pin.json",src)
        g=guard(r,"scripts/verify-r87-model-actions.py");baseguard=guard(r,"scripts/verify-r86-closest-surface.py")
        for n,argv,prefix in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
            b,e,c=capture(o,n,argv,r);need(c==0 and b.startswith(prefix) and not e,"actual pinned tool "+n)
        def cargo(asset,release):
            return ["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if asset else [])+(["--release"]if release else [])
        results={}
        # Complete actual old canonical compile expectations first.
        for profile in ("debug","release"):
            n="assets-"+profile+"-compile"
            argv=cargo(True,profile=="release")+["--no-run","--message-format=json"]
            b,e,c=capture(o,n,argv,r);v=g["native_compile"](b,e,c)
            v.update(exitSha256=H((o/(n+".exit")).read_bytes()),primaryColumns=[7,28]);dump(o/(n+".receipt.json"),v);results[n]=v
        # Ordinary base profiles compile and execute on the full unchanged
        # canonical (the asset-only module must not enter these targets).
        for profile in ("debug","release"):
            n="base-"+profile+"-healthy"
            argv=cargo(False,profile=="release")+["geometry::r86_closest_surface_controls::r86_closest_surface_native_existing_controls","--","--exact","--show-output","--test-threads=1"]
            b,e,c=capture(o,n,argv,r);v=baseguard["native_host"](b,e,c,"red")
            need(v["markers"]==[baseguard["CONTROL"]],"exact previously admitted base healthy marker")
            v.update(exitSha256=H((o/(n+".exit")).read_bytes()));dump(o/(n+".receipt.json"),v);results[n]=v
        need(not status(r),"canonical still clean before narrow projection")
        model=r/"crates/tria-wasm/src/models.rs";original=model.read_bytes()
        remove=b"#[cfg(test)]\nmod r87_model_actions_tests;\n"
        need(original.count(remove)==1,"sole desired registration")
        projected_bytes=original.replace(remove,b"",1);idx=original.index(remove)
        need(projected_bytes[:idx]+remove+projected_bytes[idx:]==original,"literal inverse")
        dump(o/"native-projection.json",dict(path=model.relative_to(r).as_posix(),original=M(original),projected=M(projected_bytes),removed=remove.decode(),inverseExact=True,onlyDesiredModule=True,canonicalCompileRedBoth=True))
        projected=True;model.write_bytes(projected_bytes)
        need(status(r).decode()==" M crates/tria-wasm/src/models.rs\n","only exact test projection")
        for profile in ("debug","release"):
            n="assets-"+profile+"-healthy"
            argv=cargo(True,profile=="release")+["models::r87_model_actions_controls::r87_model_actions_native_existing_controls","--","--exact","--show-output","--test-threads=1"]
            b,e,c=capture(o,n,argv,r);v=g["native_host"](b,e,c,"red")
            v.update(exitSha256=H((o/(n+".exit")).read_bytes()));dump(o/(n+".receipt.json"),v);results[n]=v
        model.write_bytes(original);projected=False
        need(model.read_bytes()==original and not status(r),"exact canonical source restored after actual projection")
        (o/"restored-status.txt").write_bytes(status(r));dump(o/"native-projection-restored.json",dict(exact=True,restored=M(original),original=M(original),clean=True))
        need(len(results)==6,"all six exact actual controls")
        dump(o/"native-join.json",dict(allExact=True,canonical=src["canonical"],assetsCompileMissingBoth=True,assetHealthyBoth=True,noassetHealthyBoth=True,assetOnlyNativeModule=True,sourceRestored=True,results=results))
        dump(o/"summary.json",dict(classification="confirmed_guarded_red",lane="native",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(exc).__name__,error=str(exc)))
    finally:
        if projected:
            model.write_bytes(original)
            dump(o/"native-projection-restored.json",dict(exact=model.read_bytes()==original,restored=M(model.read_bytes()),original=M(original),clean=not status(r)))
        (o/"final-status.txt").write_bytes(status(r))
        finalize(o,"native")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
