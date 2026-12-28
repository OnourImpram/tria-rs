#!/usr/bin/env python3
"""Mandatory post-upload pure exact raw and source join; no native runtime."""
import argparse
import importlib.util
from pathlib import Path

ROOT=Path.cwd().resolve()
OWN=ROOT/"scripts/r87-bmp24-corrected"
spec=importlib.util.spec_from_file_location("old_runner",OWN/"run-corrected.py")
runner=importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
need=runner.need
L=runner.L
M=runner.M

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("native","official-source"))
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--artifact",required=True)
    p.add_argument("--official-tar",type=Path)
    a=p.parse_args()
    need(a.artifact.isascii() and a.artifact.isdecimal() and int(a.artifact)>0,"actual positive upload artifact ID")
    root=a.out.resolve()
    need(root.is_relative_to(ROOT/"dist") and root.is_dir(),"isolated proof output")
    entries=list(root.rglob("*"))
    need(all(not x.is_symlink() for x in entries),"regular proof evidence")
    paths={x.relative_to(root).as_posix():M(x.read_bytes()) for x in entries if x.is_file()}
    manifest=L((root/"manifest.json").read_bytes())
    need(paths=={**manifest,"manifest.json":M((root/"manifest.json").read_bytes())},"complete manifest exact")
    source,previous,old=runner.verify_source()
    actual=L((root/"summary.json").read_bytes())
    need(actual["source"]==source==L((root/"source.json").read_bytes()),"same exact helper/source actual identity")
    guard=runner.load(ROOT/"scripts/verify-r87-bmp24.py","r87_join_guard")
    if a.mode=="native":
        need(actual["status"]=="confirmed_corrected_native" and all(actual[k] is True for k in (
             "allFourActualTestsExact","priorGenuineOldRawReplayed","allPriorOldHealthyAndInputWiresExact","allPreviouslyAdmittedR86RawExact","allPriorR72R79RawExact","bothProfilesExact","optionalCorpusNotRun")),"all native mandatory gates")
        tga=runner.load(ROOT/"scripts/verify-r86-tga-gray-alpha.py","r87_join_prior_tga")
        kept=runner.load(OWN/"verify-retained.py","r87_join_retained")
        expected={"source.json","summary.json","manifest.json"}
        for name in ("rust","cargo"):
            expected|={name+s for s in (".stdout",".stderr",".exit",".argv.json")}
            r=(root/(name+".stdout")).read_bytes()
            need(M(r)==actual["versions"][name] and b"1.101.0" in r and (root/(name+".exit")).read_bytes()==b"0\n" and not (root/(name+".stderr")).read_bytes(),"actual pinned tool version")
        for profile in ("debug","release"):
            d=root/profile
            def raw(label):
                return ((d/(label+".stdout")).read_bytes(),(d/(label+".stderr")).read_bytes(),int((d/(label+".exit")).read_text()))
            def files(label,receipt=True):
                expected.update(profile+"/"+label+s for s in (".argv.json",".stdout",".stderr",".exit"))
                if receipt:
                    expected.add(profile+"/"+label+"-receipt.json")
            for label in ("r87","r86","r72","r79"):
                files(label)
            for label,pkg,target in (("r87","tria","r87_bmp24"),("r86","tria","r86_tga_gray_alpha"),("r72","tria-assets","r72_indexed_tga"),("r79","tria","r79_dds_bc3")):
                flags=["--release"] if profile=="release" else []
                expected_argv=["cargo","+1.101.0","test","--locked","-p",pkg,*flags,"--test",target,"--","--test-threads=1","--nocapture"]
                need(L((d/(label+".argv.json")).read_bytes())==expected_argv,"exact actual selected command "+label)
            r,e,rc=raw("r87")
            own=guard.native(r.decode(),e.decode(),rc,"corrected")
            runner.compare_old_current(old["profiles"][profile]["receipt"],own)
            r,e,rc=raw("r86")
            prior_tga=tga.native(r.decode(),e.decode(),rc,"corrected")
            r72=kept.prior_r72(*raw("r72"))
            r79=kept.prior_r79(ROOT,*raw("r79"),d/"r79-raw")
            for label,rec in (("r87",own),("r86",prior_tga),("r72",r72),("r79",r79)):
                need(rec==L((d/(label+"-receipt.json")).read_bytes()),"all raw receipt replays exact "+profile+"/"+label)
            prev=previous["profiles"][profile]
            need(all(prior_tga[k]==prev["r86"][k] for k in ("rows","namedResult","healthyFacade")) and r72["rows"]==prev["r72"]["rows"] and r79["rows"]==prev["r79"]["rows"] and r79["rawFiles"]==prev["r79"]["rawFiles"],"all actual earlier R86/R72/R79 raw evidence exact")
            expected.update(profile+"/r79-raw/"+n for n in r79["rawFiles"])
            extensions={}
            for name in kept.EXT_NAMES:
                files(name,False)
                expected_argv=["cargo","+1.101.0","test","--locked","-p","tria-assets",*flags,"--test","v1_extensions"]
                if name.startswith("ktx2_"):
                    expected_argv+=["--features","ktx2"]
                expected_argv+=[name,"--","--test-threads=1","--nocapture","--exact"]
                need(L((d/(name+".argv.json")).read_bytes())==expected_argv,"exact selected extension command")
                extensions[name]=kept.extension(*raw(name),name)
                need(all(extensions[name][k]==prev["extensions"][name][k] for k in ("names","passed","exit")),"exact earlier extension result")
            expected.add(profile+"/extensions-receipt.json")
            need(extensions==L((d/"extensions-receipt.json").read_bytes()),"all actual extension receipts exact")
            row=actual["profiles"][profile]
            need(row=={"ownPass":4,"ownFail":0,"valid":10,"denials":38,"correctedFacade":2,"oldMissing":0,
                       "priorR86Pass":5,"priorR86Fail":0,"retainedR72Pass":6,"retainedR72Rows":47,
                       "retainedR79Pass":4,"retainedR79Rows":40,"retainedR79Raw":47,
                       "retainedNamedExtensions":sorted(kept.EXT_NAMES)},"exact scoped native status and counts")
        need(len(paths)==171 and set(paths)==expected,"complete exact 171 member inventory")
        for label,keys in (("r87",("rows",)),("r86",("rows",)),("r72",("rows",)),("r79",("rows","rawFiles"))):
            x,y=(L((root/p/(label+"-receipt.json")).read_bytes()) for p in ("debug","release"))
            need(all(x[k]==y[k] for k in keys),"exact both-profile complete native evidence "+label)
        print("R87 BMP24 mandatory corrected native actual original joined",a.artifact,len(manifest),"manifested members")
    else:
        need(a.official_tar is not None,"single shared independently pinned tar required")
        exp=guard.official_source(a.official_tar.read_bytes())
        need(actual["status"]=="official_source_only" and actual["nativeCodecOrPixelParityClaim"] is False and exp==old["official"]["officialSourceExact"]==actual["reference"]==L((root/"official-source.json").read_bytes()),"same official source-only scope, exact tar bytes and members")
        need(set(paths)=={"source.json","summary.json","official-source.json","manifest.json"},"complete four-member official source proof")
        print("R87 BMP24 mandatory official source-only original joined",a.artifact,len(manifest),"manifested members")

if __name__=="__main__":
    main()
