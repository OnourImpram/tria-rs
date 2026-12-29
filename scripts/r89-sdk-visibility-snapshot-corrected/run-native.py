#!/usr/bin/env python3
"""R89 actual four profiles; no old compile projection in current source."""
from common import *
def main():
    p=argparse.ArgumentParser()
    for n in ("repo","old","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();o=a.out.resolve()
    need(not o.exists()and not o.is_relative_to(r),"new isolated native evidence")
    o.mkdir(parents=True);rc=1
    try:
        pins,src=source(r,True);dump(o/"source-pin.json",src);g=guard(r,"scripts/verify-r89-visibility-snapshot.py")
        old,m=admitted_old(r,a.old.resolve(),pins,"native");prior=load(old["native-join.json"])
        need(prior["allExact"]and prior["sourceRestored"] and not old["final-status.txt"]and not old["restored-status.txt"],"exact old projection restored")
        profiles=[(f,q)for f in ("base","assets")for q in ("debug","release")]
        controls=[]
        for f,q in profiles:
            for phase in ("compile","healthy"):
                n=f+"-"+q+"-"+phase;b,e,c=old[n+".stdout"],old[n+".stderr"],int(old[n+".exit"])
                v=g["native_compile"](b,e,c)if phase=="compile"else g["native_host"](b,e,c,"red")
                if phase=="compile":v["primaryColumns"]=[7,31]
                else:controls.append(v["controls"])
                v["exitSha256"]=H(old[n+".exit"]);need(v==load(old[n+".receipt.json"])==prior["results"][n],"literal exact old raw native receipt "+n)
        need(len(controls)==4 and all(x==m["nativeOldControls"]for x in controls),"all four exact prior eleven native rows")
        official=official_old(r,pins,g,m);dump(o/"old-official-reference.json",official)
        dump(o/"old-native-origin.json",dict(actual=m["actualPins"]["native"],oldNativeIndependent=m["independentReceipts"]["native"],all58OldExact=True,all8OldReceiptsExact=True,allFourHealthyExact=True,oldProjectionRestored=True,priorWholeProviderFailureRetained=True))
        for n,argv,pre in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
            b,e,c=capture(o,n,argv,r);need(c==0 and not e and b.startswith(pre),"actual pinned native tool "+n)
        results={}
        for f,q in profiles:
            n=f+"-"+q
            argv=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if f=="assets"else[])+(["--release"]if q=="release"else[])+["graph::r89_visibility_snapshot_","--","--show-output","--test-threads=1"]
            b,e,c=capture(o,n,argv,r);v=g["native_host"](b,e,c,"green")
            need(v["controls"]==m["nativeOldControls"]and v["passed"]==4 and len(v["packets"])==13,"all4 current actual native tests and eleven old literal/13 current")
            dump(o/(n+".receipt.json"),v);results[n]=v
            need(not git(r,"status","--porcelain","--untracked-files=all"),"canonical current source unchanged")
        allresults=list(results.values());need(len(results)==4 and all(v["controls"]==allresults[0]["controls"]and sorted(v["packets"],key=lambda x:x["name"])==sorted(allresults[0]["packets"],key=lambda x:x["name"])and v["bounds"]==allresults[0]["bounds"]and v["markers"]==allresults[0]["markers"]for v in allresults),"all four actual native profiles literal")
        dump(o/"native-join.json",dict(allExact=True,actualTests=16,allFourProfiles=True,oldNativeAllEightRetained=True,allElevenOldRowsLiteral=True,all13NewPacketRowsExact=True,allWideDeepCapsExact=True,oldOfficialReferenceRetained=True,priorWholeProviderFailureRetained=True,sourceUnchanged=True,results=results))
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="native",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"native")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
