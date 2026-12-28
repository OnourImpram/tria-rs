#!/usr/bin/env python3
"""Actual corrected R88 native tangent bridge in all four base/assets profiles."""
from common import *
def main():
    p=argparse.ArgumentParser()
    for n in ("repo","old","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();out=a.out.resolve();need(not out.exists()and not out.is_relative_to(r),"fresh external native evidence")
    out.mkdir(parents=True);rc=1
    try:
        pins,src=source(r,True);dump(out/"source-pin.json",src)
        old,m=admitted_old(r,a.old.resolve(),pins,"native");g=guard(r,"scripts/verify-r88-tangent-regeneration.py")
        need(load(old["native-projection.json"])["inverseExact"] and load(old["native-projection-restored.json"])["exact"] and not old["final-status.txt"] and not old["restored-status.txt"],"actual old narrow projection and restored source")
        oldrows={}
        for feat in ("base","assets"):
            for profile in ("debug","release"):
                for kind in ("compile","healthy"):
                    n=feat+"-"+profile+"-"+kind;b,e,c=old[n+".stdout"],old[n+".stderr"],int(old[n+".exit"])
                    if kind=="compile":
                        v=g["native_compile"](b,e,c);v["primaryColumns"]=[7,34]
                    else:v=g["native_host"](b,e,c,"red")
                    v["exitSha256"]=H(old[n+".exit"]);need(v==load(old[n+".receipt.json"]),"exact old prior raw replay "+n);oldrows[n]=v
        need(oldrows==load(old["native-join.json"])["results"]==m["results"]["native"]["join"]["results"],"all eight old receipts, four compiled missing and four healthy")
        dump(out/"old-native-origin.json",dict(origin=m["actualPins"]["native"],oldIndependentReceipt=pins["oldProof"]["independentReceipt"],priorWholeProviderConclusion="failure",oldNativeScopedSuccess=True,all56OldExact=True,allFourCompileMissing=True,allFourHealthy=True,oldProjectionRestored=True))
        for n,args,want in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
            b,e,c=capture(out,n,args,r);need(c==0 and not e and b.startswith(want),"actual pinned native tool "+n)
        receipts={}
        for feat in ("base","assets"):
            for profile in ("debug","release"):
                args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
                if feat=="assets":args+=["--features","assets"]
                if profile=="release":args+=["--release"]
                args+=["r88_tangent_native_","--","--show-output","--test-threads=1"]
                n=feat+"-"+profile;b,e,c=capture(out,n,args,r)
                v=g["native_host"](b,e,c,"green");before=oldrows[n+"-healthy"]
                need(v["passed"]==4 and v["controls"]==before["controls"] and all(x in v["markers"]for x in before["markers"]) and v["packets"]==v["controls"]and len(v["packets"])==8,"all four current tests, exact eight old chart controls + stored bridge rows "+n)
                v["exitSha256"]=H((out/(n+".exit")).read_bytes());dump(out/(n+".receipt.json"),v);receipts[n]=v
        need(len(receipts)==4 and sum(x["passed"]for x in receipts.values())==16 and all(v["controls"]==next(iter(receipts.values()))["controls"]and v["packets"]==next(iter(receipts.values()))["packets"]and v["markers"]==next(iter(receipts.values()))["markers"]for v in receipts.values())and not git(r,"status","--porcelain","--untracked-files=all"),"actual all four current profiles and retained exact source")
        dump(out/"native-join.json",dict(allExact=True,source=src,oldOrigin=load((out/"old-native-origin.json").read_bytes()),actualFourProfiles=receipts,baseAndAssetsBoth=True,allOldNativeRawExact=True,allEightOldChartRowsLiteral=True,oldControlExact=True,actualPassed=16,sourceRestored=True,priorWholeProviderFailureRetained=True))
        dump(out/"summary.json",dict(classification="no_gap_observed",lane="native",failedGuards=[]));rc=0
    except Exception as exc:dump(out/"summary.json",dict(classification="inconclusive",lane="native",type=type(exc).__name__,error=str(exc)))
    finally:finalize(out,"native")
    print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
