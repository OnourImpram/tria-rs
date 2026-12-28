#!/usr/bin/env python3
"""R89 genuine missing SDK API and healthy retained controls in all four profiles.
Only the other owner's desired test registration is projected out before the
missing-method observation; both desired test registrations are out for healthy.
No product or other source bytes are edited; both canonical originals restored.
"""
import argparse,sys
from pathlib import Path
from common import *
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--repo",required=True,type=Path);ap.add_argument("--out",required=True,type=Path)
    a=ap.parse_args();r=a.repo.resolve();o=a.out.resolve()
    need(not o.exists()and not o.is_relative_to(r),"new isolated output")
    o.mkdir(parents=True);rc=1;originals={};modified=False
    try:
        p,src=source(r);dump(o/"source-pin.json",src)
        g=guard(r,"scripts/verify-r89-visibility-snapshot.py")
        for n,argv,pre in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
            b,e,c=capture(o,n,argv,r);need(c==0 and b.startswith(pre)and not e,"actual pinned tool "+n)
        def cargo(asset,release):
            return ["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if asset else [])+(["--release"]if release else [])
        profiles=[(flavor,profile)for flavor in ("base","assets")for profile in ("debug","release")]
        projected={};records={}
        for who in ("sdk","pcd"):
            pin=p["registrations"][who];file=r/pin["path"];old=file.read_bytes();remove=pin["desiredSuffix"].encode();new=old.removesuffix(remove)
            need(M(old)==pin["after"]and old.endswith(remove)and old.count(remove)==1 and M(new)==pin["projected"]and new+remove==old,"literal exact owner desired-only inverse")
            originals[file]=old;projected[who]=(file,new);records[who]=dict(path=pin["path"],original=M(old),projected=M(new),removed=remove.decode(),inverseExact=True,onlyDesiredRegistration=True)
        dump(o/"native-projection.json",dict(owners=records,compileProjection=["pcd"],healthyProjection=["pcd","sdk"],compileRetainsSdkDesired=True,allHealthyRegistrationsRetained=True,onlyDesiredModules=True,inverseExact=True))
        # The asset lane independently proves PCD's own desired method. Keep its
        # healthy controls and every ordinary canonical source path; only its new
        # test module would cause an unrelated E0599 in this dedicated SDK lane.
        modified=True;file,new=projected["pcd"];file.write_bytes(new)
        need(status(r).decode()==" M crates/tria-wasm/src/geometry.rs\n"and (r/p["registrations"]["sdk"]["path"]).read_bytes()==originals[r/p["registrations"]["sdk"]["path"]],"exact compile scope other-only desired module projection")
        dump(o/"compile-projection-status.json",dict(status=status(r).decode(),sdkOriginal=M(originals[r/p["registrations"]["sdk"]["path"]]),pcdProjected=M(new),onlyOtherDesired=True))
        results={}
        for flavor,profile in profiles:
            n=flavor+"-"+profile+"-compile";argv=cargo(flavor=="assets",profile=="release")+["--no-run","--message-format=json"]
            b,e,c=capture(o,n,argv,r);v=g["native_compile"](b,e,c)
            v.update(exitSha256=H((o/(n+".exit")).read_bytes()),primaryColumns=[7,31]);dump(o/(n+".receipt.json"),v);results[n]=v
            need(status(r).decode()==" M crates/tria-wasm/src/geometry.rs\n","only other desired registration still projected")
        file,new=projected["sdk"];file.write_bytes(new)
        expect=" M crates/tria-wasm/src/geometry.rs\n M crates/tria-wasm/src/graph.rs\n"
        need(status(r).decode()==expect and all(f.read_bytes()==b for f,b in projected.values()),"only both exact desired registrations projected for healthy")
        dump(o/"healthy-projection-status.json",dict(status=status(r).decode(),sdkProjected=M(new),pcdProjected=M(projected["pcd"][1]),bothDesiredOnly=True))
        for flavor,profile in profiles:
            n=flavor+"-"+profile+"-healthy";argv=cargo(flavor=="assets",profile=="release")+["graph::r89_visibility_snapshot_controls::r89_visibility_native_existing_controls","--","--exact","--show-output","--test-threads=1"]
            b,e,c=capture(o,n,argv,r);v=g["native_host"](b,e,c,"red")
            v.update(exitSha256=H((o/(n+".exit")).read_bytes()));dump(o/(n+".receipt.json"),v);results[n]=v
            need(status(r).decode()==expect,"only exact desired module projections remain")
        controls=[results[f+"-"+q+"-healthy"]["controls"]for f,q in profiles]
        marks=[results[f+"-"+q+"-healthy"]["markers"]for f,q in profiles]
        need(all(c==controls[0]for c in controls)and all(x==marks[0]for x in marks),"all four exact eleven old authored control rows and markers")
        for file,old in originals.items():file.write_bytes(old)
        need(all(file.read_bytes()==old for file,old in originals.items())and not status(r),"both canonical originals restored")
        modified=False
        (o/"restored-status.txt").write_bytes(status(r));dump(o/"native-projection-restored.json",dict(exact=True,restored={str(f.relative_to(r)):M(f.read_bytes())for f in originals},original={str(f.relative_to(r)):M(b)for f,b in originals.items()},clean=True))
        need(len(results)==8,"all eight actual profile receipts")
        dump(o/"native-join.json",dict(allExact=True,canonical=src["canonical"],compileMissingAllFour=True,healthyAllFour=True,allElevenNativeControlRowsLiteral=True,baseAndAssetsBoth=True,sourceRestored=True,compileOnlyOtherDesiredProjection=True,healthyBothDesiredOnlyProjection=True,allHealthyRegistrationsRetained=True,results=results))
        dump(o/"summary.json",dict(classification="confirmed_guarded_red",lane="native",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(exc).__name__,error=str(exc)))
    finally:
        if modified:
            for file,old in originals.items():file.write_bytes(old)
            dump(o/"native-projection-restored.json",dict(exact=all(f.read_bytes()==b for f,b in originals.items()),restored={str(f.relative_to(r)):M(f.read_bytes())for f in originals},original={str(f.relative_to(r)):M(b)for f,b in originals.items()},clean=not status(r)))
        (o/"final-status.txt").write_bytes(status(r));finalize(o,"native")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
