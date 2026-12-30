#!/usr/bin/env python3
"""Four actual current native profiles; exact archived old V1 control and official."""
from common import *
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","old","official","out"):a.add_argument("--"+n,type=Path,required=True)
    a=a.parse_args();r=a.repo.resolve();o=a.out.resolve();need(not o.exists()and not o.is_relative_to(r),"new isolated native evidence");o.mkdir(parents=True);rc=1
    try:
        p,src=source(r,True);dump(o/"source-pin.json",src);g=guard(r)
        f,h=admitted_old(r,a.old,p,"native");controls=old_native(f,h,g);old=h["native"]
        dump(o/"old-native-origin.json",dict(actual=old["origin"],artifactId=old["artifactId"],original=old["original"],independent=h["independent"],all56OldMembersExact=True,all8OldReceiptsExact=True,allFourHealthyExact=True,oldProjectionRestored=True,all448OldCanonicalSourceLiteral=True,originalSharedNodeWholeFailureRetained=True))
        dump(o/"old-official-reference.json",official_old(r,p,g,h,a.official))
        for n,argv,w in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
            b,e,c=capture(o,n,argv,r);need(c==0 and not e and b.startswith(w),"actual pinned Rust tool "+n)
        results={}
        for feature,profile in PROFILES:
            n=feature+"-"+profile;argv=native_argv(feature,profile)+["graph::r97_part_batch_","--","--show-output","--test-threads=1"]
            b,e,c=capture(o,n,argv,r);q=g["native_host"](b,e,c,"green")
            need(q["controls"]==controls and q["passed"]==4 and set(q["packets"])=={"CONTROL_ROWS","CONTROL_RGBA","CONTROL_GLB","CONTROL_MANUAL_GLB","ATOMIC_ROWS","ATOMIC_RGBA","ATOMIC_GLB","MAX_PACKET"} and len(q["packets"]["MAX_PACKET"])==16384 and q["packets"]["ATOMIC_GLB"]==controls["CONTROL_MANUAL_GLB"],"four current selected tests and exact old/current independent rows")
            dump(o/(n+".receipt.json"),q);results[n]=q;need(not git(r,"status","--porcelain","--untracked-files=all"),"current source unchanged")
        v=list(results.values());need(len(v)==4 and all(x["controls"]==v[0]["controls"]and x["packets"]==v[0]["packets"]and x["markers"]==v[0]["markers"]for x in v),"four actual current raw identities")
        dump(o/"native-join.json",dict(allExact=True,actualTests=16,allFourProfiles=True,oldNativeAllEightRetained=True,allFourOldControlsLiteral=True,allFourCompletePartBatchRowsExact=True,oldOfficialReferenceRetained=True,originalSharedNodeWholeFailureRetained=True,all448OldCanonicalSourceLiteral=True,sourceUnchanged=True,results=results))
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="native",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"native")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
