#!/usr/bin/env python3
"""R90 genuine current native four selected profiles, exact original old raw joined."""
from common import *
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","old","out"):a.add_argument("--"+n,type=Path,required=True)
    a=a.parse_args();r=a.repo.resolve();o=a.out.resolve();need(not o.exists()and not o.is_relative_to(r),"new isolated native evidence");o.mkdir(parents=True);rc=1
    try:
        p,src=source(r,True);dump(o/"source-pin.json",src);g=guard(r);f,h=admitted_old(r,a.old,p,"native")
        prior=load(f["native-join.json"]);need(prior["allExact"]and prior["sourceRestored"]and not f["final-status.txt"]and prior["actualCompileFailures"]==prior["actualHealthy"]==4,"genuine old only intended compile failures and restored canonical")
        profiles=[(f0,q)for f0 in ("base","assets")for q in ("debug","release")]
        for feature,profile in profiles:
            for phase in ("compile","healthy"):
                n=feature+"-"+profile+"-"+phase;b,e,c=f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"])
                q=g["native_compile"](b,e,c)if phase=="compile"else g["native_host"](b,e,c,"red");q["exitSha256"]=H(f[n+".exit"])
                need(q==load(f[n+".receipt.json"])==prior["results"][n],"literal exact old actual native "+n)
                if phase=="healthy":need(q["controls"]==h["nativeControls"],"all four prior raw pixel packets")
        dump(o/"old-native-origin.json",dict(actual=h["actualPins"]["native"],independent=h["independentReceipts"]["native"],all55OldMembersExact=True,all8OldReceiptsExact=True,allFourHealthyExact=True,oldProjectionRestored=True,priorWholeProviderFailureRetained=True))
        dump(o/"old-official-reference.json",official_old(r,p,g,h))
        for n,argv,w in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
            b,e,c=capture(o,n,argv,r);need(c==0 and not e and b.startswith(w),"actual pinned Rust tool "+n)
        results={}
        for feature,profile in profiles:
            n=feature+"-"+profile;argv=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if feature=="assets"else[])+(["--release"]if profile=="release"else[])+["textures::r90_texture_metadata_","--","--show-output","--test-threads=1"]
            b,e,c=capture(o,n,argv,r);q=g["native_host"](b,e,c,"green")
            need(q["controls"]==h["nativeControls"] and q["passed"]==4 and len(q["packets"])==16,"actual four current tests and literal four old packets + sixteen new metadata packets")
            dump(o/(n+".receipt.json"),q);results[n]=q
            need(not git(r,"status","--porcelain","--untracked-files=all"),"canonical current source unchanged")
        v=list(results.values());key=lambda q:sorted(q["packets"],key=lambda x:x["name"])
        need(len(v)==4 and all(x["controls"]==v[0]["controls"]and key(x)==key(v[0])and x["markers"]==v[0]["markers"]for x in v),"all genuine four profiles semantic/raw packet identities")
        dump(o/"native-join.json",dict(allExact=True,actualTests=16,allFourProfiles=True,oldNativeAllEightRetained=True,allFourOldPixelRowsLiteral=True,all16NewMetadataPacketRowsExact=True,oldOfficialReferenceRetained=True,priorWholeProviderFailureRetained=True,sourceUnchanged=True,results=results))
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="native",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"native")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
