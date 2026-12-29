#!/usr/bin/env python3
"""Four actual current native profiles; V1 failure and all old V2 controls preserved."""
from common import *
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","old","official","out"):a.add_argument("--"+n,type=Path,required=True)
    a=a.parse_args();r=a.repo.resolve();o=a.out.resolve();need(not o.exists()and not o.is_relative_to(r),"new isolated native evidence");o.mkdir(parents=True);rc=1
    try:
        p,src=source(r,True);dump(o/"source-pin.json",src);g=guard(r);f,h=admitted_old(r,a.old,p,"oldV2Native");old=h["oldV2Native"];prior=load(f["native-join.json"])
        need(prior["allExact"]and prior["sourceRestored"]and not f["final-status.txt"]and prior["actualCompileFailures"]==prior["actualHealthy"]==4,"exact genuine old V2 four missing and healthy cases restored")
        profiles=[(f0,q)for f0 in ("base","assets")for q in ("debug","release")]
        controls=prior["results"]["base-debug-healthy"]["controls"];need(H(C(controls))==old["healthyControlsSha256"],"literal prior native healthy packet")
        for feature,profile in profiles:
            for phase in ("compile","healthy"):
                n=feature+"-"+profile+"-"+phase;b,e,c=f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"])
                q=g["native_compile"](b,e,c)if phase=="compile"else g["native_host"](b,e,c,"red");q["exitSha256"]=H(f[n+".exit"])
                need(q==load(f[n+".receipt.json"])==prior["results"][n] and M(f[n+".receipt.json"])==old["profiles"][n]["receipt"],"exact archived actual V2 native "+n)
                if phase=="healthy":need(q["controls"]==controls,"all four old literal healthy controls")
        dump(o/"old-native-origin.json",dict(actual=dict(run=old["run"],job=old["job"],artifactId=old["artifactId"],original=old["original"]),independent=h["oldNativeIndependent"],all56OldMembersExact=True,all8OldReceiptsExact=True,allFourHealthyExact=True,oldProjectionRestored=True,oldV1FailureRetained=True,oldV1Native=h["oldV1Native"],oldV2ProviderSuccess=True))
        dump(o/"old-official-reference.json",official_old(r,p,g,h,a.official))
        for n,argv,w in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
            b,e,c=capture(o,n,argv,r);need(c==0 and not e and b.startswith(w),"actual pinned Rust tool "+n)
        results={}
        for feature,profile in profiles:
            n=feature+"-"+profile;argv=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if feature=="assets"else[])+(["--release"]if profile=="release"else[])+["textures::r94_texture_material_uses_","--","--show-output","--test-threads=1"]
            b,e,c=capture(o,n,argv,r);q=g["native_host"](b,e,c,"green")
            need(q["controls"]==controls and q["passed"]==4 and set(q["packets"])=={"CONTROL_SLOTS","CONTROL_RGBA","INITIAL_PACKET","EDIT_PACKET","LIMIT_PACKET"}and len(q["packets"]["INITIAL_PACKET"])==4 and len(q["packets"]["EDIT_PACKET"])==8 and len(q["packets"]["LIMIT_PACKET"])==2,"four current selected tests and exact old/current packets")
            dump(o/(n+".receipt.json"),q);results[n]=q;need(not git(r,"status","--porcelain","--untracked-files=all"),"current source unchanged")
        v=list(results.values());need(len(v)==4 and all(x["controls"]==v[0]["controls"]and x["packets"]==v[0]["packets"]and x["markers"]==v[0]["markers"]for x in v),"four current literal raw identities")
        dump(o/"native-join.json",dict(allExact=True,actualTests=16,allFourProfiles=True,oldNativeAllEightRetained=True,allFourOldControlsLiteral=True,allFourCompleteTexturePacketsExact=True,oldOfficialReferenceRetained=True,oldV1FailureRetained=True,oldV2ProviderSuccess=True,sourceUnchanged=True,results=results))
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="native",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"native")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
