#!/usr/bin/env python3
"""Six selected current native profiles with the admitted old per-profile controls."""
from common import *
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","old-native","old-official","current-official","out"):a.add_argument("--"+n,type=Path,required=True)
    a=a.parse_args();r=a.repo.resolve();o=a.out.resolve();need(not o.exists()and not o.is_relative_to(r),"new isolated native output");o.mkdir(parents=True);rc=1
    try:
        pins,sp=source(r,True);dump(o/"source-pin.json",sp);h=historical(r);g=guard(r)
        f=admitted(r,a.old_native,h,"native");prior=old_native(r,f,h,g);dump(o/"old-native-origin.json",dict(original=h["compact"]["originalArtifacts"]["native"],independent=h["independent"],all78Exact=True,all12OldReceiptsExact=True,oldControls=prior,originalFailuresRetained=True))
        f=admitted(r,a.old_official,h,"official");v=g["official"](f["oracle.stdout"],int(f["oracle.exit"]));need(not f["oracle.stderr"]and v==h["official"]==load(f["oracle.receipt.json"])and g["verify_tar"](a.current_official.read_bytes())==h["officialTar"],"exact genuine old official three positive controls and current one shared identical tar, no new official runtime")
        dump(o/"old-official-reference.json",dict(original=h["compact"]["originalArtifacts"]["official"],receipt=v,currentSharedTar=h["officialTar"],newOfficialRuntime=False))
        for name,args,prefix in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
            b,e,c=capture(o,name,args,r);need(c==0 and not e and b.startswith(prefix),"actual pinned tool "+name)
        results={}
        for lane,q in PROFILES:
            name=lane+"-"+q;kind="core"if lane=="core"else"raw";b,e,c=capture(o,name,native_argv(lane,q),r)
            v=g["native_host"](b,e,c,kind,"green",prior[name]);need(v["passed"]==(4 if kind=="core"else 3),"exact current selected tests")
            dump(o/(name+".receipt.json"),v);results[name]=v;need(source(r,True)[1]==sp,"literal current source unchanged")
        core=[v for n,v in results.items()if n.startswith("core-")];raw=[v for n,v in results.items()if not n.startswith("core-")]
        for vs,count in ((core,2),(raw,4)):
            need(len(vs)==count and all((v["controls"],v["packets"],v["markers"])==(vs[0]["controls"],vs[0]["packets"],vs[0]["markers"])for v in vs),"exact family current native raw observations")
        dump(o/"native-join.json",dict(allExact=True,actualCoreTests=8,actualRawTests=12,actualTests=20,allSixProfiles=True,oldSixMissingAndSixHealthyRetained=True,allOldControlsLiteral=True,currentFamilyRawExact=True,oldOfficialThreePositiveRetained=True,newOfficialRuntime=False,noRuntimeRepeat=True,results=results));summary(o,"native");rc=0
    except Exception as e:summary(o,"native",e)
    finally:finalize(o,"native")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
