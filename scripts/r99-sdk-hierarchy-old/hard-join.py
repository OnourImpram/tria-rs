#!/usr/bin/env python3
"""Mandatory raw replay after upload, no actual runtime rerun."""
import argparse,runpy
from common import *
from verify_prior_fresh import verify
def check(r,o,lane,prior=None):
    f=files(o);g=guard(r);pin=source(r)
    need(load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"} and load(f["source-pin.json"])==pin,"exact complete raw manifest/current source")
    expected={"native":"confirmed_guarded_red","setup":"no_gap_observed","node":"confirmed_guarded_red","official":"official_positive_reference"}[lane]
    need(load(f["summary.json"])==dict(classification=expected,lane=lane,failedGuards=[]),"actual mandatory scope "+lane)
    def raw(n):
        b,e,c=f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"])
        need(f[n+".exit"]==(str(c)+"\n").encode()and load(f[n+".command.json"])["exit"]==c,"exact raw command exit")
        return b,e,c
    def command(n,argv,cwd,exit):
        need(load(f[n+".command.json"])==dict(argv=list(map(str,argv)),cwd=str(cwd),exit=exit),"exact raw command "+n)
    if lane=="native":
        a=runpy.run_path(str(r/"scripts/r99-sdk-hierarchy-old/run-native.py"));ph=a["PHASES"];j=load(f["native-join.json"])
        need(len(f)==78 and j["allExact"] and j["sourceRestored"] and j["soleExpectedMissingMethodPerLane"] and [j[k]for k in ("actualCoreCompileFailures","actualCoreHealthy","actualRawCompileFailures","actualRawHealthy")]==[2,2,4,4] and not f["final-status.txt"],"actual two core/four raw compile red and controls, exact restoration")
        need(load(f["native-projection.json"])==dict(paths=pin["nativeProjection"],modified=ph,inverseExact=True,otherDesiredOnly=True),"exact reciprocal source projection")
        for key,paths in ph.items():need(f[key+"-projection-status.txt"]==a["status"](paths),"literal projection status "+key)
        results={}
        for p,q in a["PROFILES"]:
            kind="core"if p=="core"else"raw"
            for phase in ("compile","healthy"):
                n=p+"-"+q+"-"+phase;b,e,c=raw(n);d=g["native_compile"](b,e,c,kind)if phase=="compile"else g["native_host"](b,e,c,kind,"red");d["exitSha256"]=H(f[n+".exit"])
                command(n,a["argv"](p,q,phase),r,c);need(d==load(f[n+".receipt.json"]),"raw native receipt "+n);results[n]=d
        controls=[results[p+"-"+q+"-healthy"]["controls"]for p,q in a["PROFILES"]if p!="core"]
        need(j["results"]==results and len(controls)==4 and all(x==controls[0]for x in controls),"all exact selected raw healthy cross profile")
        for n,args,prefix in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
            b,e,c=raw(n);command(n,args,r,c);need(c==0 and not e and b.startswith(prefix),"pinned observed tool "+n)
    elif lane in ("node","setup"):
        q=verify(r,prior)
        for n,args,v in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n")):
            b,e,c=raw(n);command(n,args,r,c);need(c==0 and not e and b==v,"actual pinned tool "+n)
        b,e,c=raw("typescript-version");t=load(f["typescript-version.command.json"])["argv"]
        need(len(t)==3 and t[0]=="node"and t[1].endswith("/r99-old-ts/node_modules/typescript/bin/tsc")and t[-1]=="--version"and c==0 and not e and b==b"Version 6.0.2\n","one actual locked compiler")
        command("typescript-version",t,r,c)
        if lane=="setup":
            j=load(f["setup-join.json"]);b,e,c=raw("compiler-install");cmd=load(f["compiler-install.command.json"])
            command("compiler-install",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],Path(t[1]).parents[3],c)
            need(c==0 and len(f)==21 and j==dict(allExact=True,prior=q,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False)and load(f["prior-fresh-verified.json"])==q,"one prior canonical package and one actual setup")
        else:
            j=load(f["node-join.json"]);need(len(f)==58 and j["allExact"] and j["installedBeforeAfterExact"] and j["allFourStrictMissingOnly"] and j["sourceAndInstalledHealthy"]==2 and j["sourceAndInstalledIntentionalRed"]==6 and not j["newWebBuild"] and not j["newPack"] and load(f["prior-package.json"])==q,"actual scoped prior package tests and strict only")
            res={}
            for n in ("source","installed","source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext"):
                b,e,c=raw(n);need(not e,"exact empty stderr "+n);d=g["node"](b,c,"red")if n in ("source","installed")else g["types"](b,c,"red");cmd=load(f[n+".command.json"])
                if n in ("source","installed"):
                    need(cmd["argv"][:3]==["node","--test","--test-reporter=tap"] and len(cmd["argv"])==4 and cmd["argv"][-1].endswith("r99-hierarchy-snapshot.test.mjs"),"literal frozen actual Node route")
                else:
                    need(len(cmd["argv"])==6 and cmd["argv"][1]==t[1] and cmd["argv"][2]=="--project" and cmd["argv"][-2:]==["--pretty","false"]and cmd["argv"][3].endswith("/"+n+".json"),"literal actual strict command")
                    cfg=load(f[n+".json"]);co=cfg["compilerOptions"];md=n.split("-")[-1]
                    need(co["strict"] and co["noEmit"] and not co["skipLibCheck"]and co["moduleResolution"]==md and cfg["files"][0].endswith("r99-hierarchy-snapshot.types.ts"),"exact named strict resolution")
                need(d==load(f[n+".receipt.json"]),"exact raw owner receipt "+n);res[n]=d
            need(j["results"]==res and res["source"]["witnesses"]==res["installed"]["witnesses"] and load(f["installed-before.json"])==load(f["installed-after.json"])==q["priorPackageFiles"],"all8 literal source and installed, no canonical member mutation")
            b,e,c=raw("install");cmd=load(f["install.command.json"])
            command("install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--package-lock=false",Path(prior).resolve()/q["priorPackageArchivePath"]],cmd["cwd"],c);need(c==0,"actual offline install exact prior canonical tar")
    else:
        b,e,c=raw("oracle");q=g["official"](b,c);j=load(f["official-join.json"])
        need(not e and len(f)==18 and j["allExact"] and j["genuinePositiveOnly"] and j["receipt"]==q==load(f["oracle.receipt.json"]) and j["tar"]==load(f["official-tar.json"]) and len(q["reference"]["all"])==6 and len(q["reference"]["selected"])==2,"all exact six independently scoped genuine official positives and selected two")
    return dict(allExact=True,lane=lane,rawMembers=len(f),manifest=M(f["manifest.json"]),summary=M(f["summary.json"]))
def main():
    p=argparse.ArgumentParser()
    for n in ("repo","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--lane",choices=("native","setup","node","official"),required=True);p.add_argument("--prior",type=Path)
    v=p.parse_args();print(json.dumps(check(v.repo.resolve(),v.out.resolve(),v.lane,v.prior),sort_keys=True))
if __name__=="__main__":main()
