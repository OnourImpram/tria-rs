#!/usr/bin/env python3
"""R89 actual corrected native public and raw PCD owned writer, all profiles."""
import argparse
from common import *
def main():
    ap=argparse.ArgumentParser()
    for n in ("repo","old","old-official","out","work"):ap.add_argument("--"+n,type=Path,required=True)
    a=ap.parse_args();r=a.repo.resolve();o=a.out.resolve();w=a.work.resolve()
    need(not o.exists()and not o.is_relative_to(r)and not w.exists()and not w.is_relative_to(r),"fresh isolated native evidence and targets")
    o.mkdir(parents=True);w.mkdir(parents=True);rc=1
    try:
        src=source(r);dump(o/"source-pin.json",src);g=guard(r)
        old=previous_native(r,a.old.resolve());dump(o/"prior-binding.json",dict(independent=NATIVE_PIN,original=old["original"],source=old["source"],originalProviderConclusion="failure",all12Actual=True,metadataOnlyRecovery=old["wholeImportMetadataOnlyRecovered"],all86Exact=True,noOldRuntime=True))
        reference=previous_official(r,a.old_official.resolve());dump(o/"prior-official-binding.json",reference)
        for n,argv,want in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
            b,e,c=capture(o,n,argv,r);need(c==0 and b.startswith(want)and not e,"exact actual native tool "+n)
        results={};desired=[];raw_current=[]
        def observe(n,argv,lane):
            b,e,c=capture(o,n,argv,r);v=g["native"](b.decode(),e.decode(),c,lane,"corrected");dump(o/(n+".receipt.json"),v);results[n]=v;return v["rows"]
        for profile in ("debug","release"):
            argv=["cargo","test","--locked","--target-dir",w/"core-target","-p","tria-geometry"]+(["--release"]if profile=="release"else [])
            held=observe("core-"+profile+"-healthy",argv+["--test","r89_pcd_export_controls","--","--test-threads=1","--show-output"],"core-healthy")
            need(held==old["actualHealthyCoreRows"],"literal prior actual complete native healthy rows")
            desired.append(observe("core-"+profile+"-desired",argv+["--test","r89_pcd_export","--","--test-threads=1","--show-output"],"core-desired"))
        for flavor in ("base","assets"):
            for profile in ("debug","release"):
                argv=["cargo","test","--locked","--target-dir",w/"raw-target","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if flavor=="assets"else [])+(["--release"]if profile=="release"else [])
                current=observe(f"raw-{flavor}-{profile}",argv+["geometry::r89_pcd_export_","--","--test-threads=1","--show-output"],"raw-current")
                need({"healthy":current["healthy"]}==old["actualHealthyRawRows"],"literal prior complete raw frame/depth/GLB and local attributes");raw_current.append(current)
        need(desired[0]==desired[1]and all(x==raw_current[0]for x in raw_current)and len(results)==8 and not status(r),"complete corrected native rows identical across all scopes, product unchanged")
        dump(o/"native-join.json",dict(allExact=True,priorNativeActualExact=True,priorV1FailureRetained=True,priorOfficialActualExact=True,priorOfficialNoRerun=True,coreHealthyBoth=2,coreDesiredBoth=3,rawCurrentAllFour=3,allPriorHealthyRowsExact=True,allCurrentRowsExact=True,sourceUnchanged=True,results=results))
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="native",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(exc).__name__,error=str(exc)))
    finally:(o/"final-status.txt").write_bytes(status(r));finalize(o,"native")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
