#!/usr/bin/env python3
"""Actual corrected asset-only model actions and retained base controls, both native profiles."""
from common import *
def main():
    p=argparse.ArgumentParser()
    for n in ("repo","old","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();out=a.out.resolve();need(not out.exists()and not out.is_relative_to(r),"fresh external native evidence")
    out.mkdir(parents=True);rc=1
    try:
        pins,src=source(r,True);dump(out/"source-pin.json",src)
        old,m=admitted_old(r,a.old.resolve(),pins,"native")
        g=guard(r,"scripts/verify-r87-model-actions.py");baseguard=guard(r,"scripts/verify-r86-closest-surface.py")
        need(load(old["native-projection.json"])["inverseExact"] and load(old["native-projection-restored.json"])["exact"] and not old["final-status.txt"] and not old["restored-status.txt"],"actual old isolated projection and complete restored source")
        oldrows={}
        for profile in ("debug","release"):
            for feat,kind in (("assets","compile"),("base","healthy"),("assets","healthy")):
                n=feat+"-"+profile+"-"+kind;b,e,c=old[n+".stdout"],old[n+".stderr"],int(old[n+".exit"])
                if kind=="compile":
                    v=g["native_compile"](b,e,c);v["primaryColumns"]=[7,28]
                else:v=(g if feat=="assets"else baseguard)["native_host"](b,e,c,"red")
                v["exitSha256"]=H(old[n+".exit"]);need(v==load(old[n+".receipt.json"]),"exact independent replay of admitted old "+n);oldrows[n]=v
        need(oldrows==load(old["native-join.json"])["results"]==m["selectedActual"],"all6 exact old receipts, two compile missing and four healthy")
        dump(out/"old-native-origin.json",dict(origin=m["origin"],oldIndependentReceipt=m["independentReceipt"],all46OldExact=True,assetMissingBoth=True,baseHealthyBoth=True,assetHealthyBoth=True,oldProjectionRestored=True))
        for n,args,want in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
            b,e,c=capture(out,n,args,r);need(c==0 and not e and b.startswith(want),"actual pinned native tool "+n)
        receipts={}
        for feat in ("base","assets"):
            for profile in ("debug","release"):
                args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
                if feat=="assets":args+=["--features","assets"]
                if profile=="release":args+=["--release"]
                if feat=="assets":args+=["r87_model_actions_native_","--","--show-output","--test-threads=1"]
                else:args+=["geometry::r86_closest_surface_controls::r86_closest_surface_native_existing_controls","--","--exact","--show-output","--test-threads=1"]
                n=feat+"-"+profile;b,e,c=capture(out,n,args,r)
                v=g["native_host"](b,e,c,"green") if feat=="assets"else baseguard["native_host"](b,e,c,"red")
                before=oldrows[n+"-healthy"]
                if feat=="assets":
                    need(v["passed"]==3 and v["controls"]==before["controls"] and all(x in v["markers"] for x in before["markers"]) and len(v["packets"])==21,"all actual 3 native asset tests and exact21 retained old stored rows")
                else:need(v["passed"]==1 and v["markers"]==before["markers"]==[baseguard["CONTROL"]],"exact current nonasset old healthy control")
                v["exitSha256"]=H((out/(n+".exit")).read_bytes());dump(out/(n+".receipt.json"),v);receipts[n]=v
        need(len(receipts)==4 and sum(x["passed"]for x in receipts.values())==8 and not git(r,"status","--porcelain","--untracked-files=all"),"actual 2x3 assets + 2x1 base; clean unchanged source")
        dump(out/"native-join.json",dict(allExact=True,source=src,oldOrigin=load((out/"old-native-origin.json").read_bytes()),actualFourProfiles=receipts,assetActualBoth=True,baseRetainedBoth=True,allOldNativeRawExact=True,oldControlExact=True,actualPassed=8,sourceRestored=True,assetOnly=True))
        dump(out/"summary.json",dict(classification="no_gap_observed",lane="native",failedGuards=[]));rc=0
    except Exception as exc:dump(out/"summary.json",dict(classification="inconclusive",lane="native",type=type(exc).__name__,error=str(exc)))
    finally:finalize(out,"native")
    print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
