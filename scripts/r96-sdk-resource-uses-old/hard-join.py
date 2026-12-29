#!/usr/bin/env python3
"""Independent mandatory after-upload exact raw replay, no new execution."""
import argparse
from common import *
def check(r,o,lane):
    f=files(o);g=guard(r);pin=source(r)
    need(load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"} and load(f["source-pin.json"])==pin,"exact complete actual raw manifest and current canonical")
    expected={"native":"confirmed_guarded_red","setup":"no_gap_observed","node":"confirmed_guarded_red","official":"official_positive_reference"}[lane]
    need(load(f["summary.json"])==dict(classification=expected,lane=lane,failedGuards=[]),"actual mandatory success scope "+lane)
    def raw(n):return f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"])
    if lane=="native":
        j=load(f["native-join.json"]);need(j["allExact"]and j["sourceRestored"]and j["actualCompileFailures"]==j["actualHealthy"]==4 and not f["final-status.txt"],"actual four missing builds, four healthy, exact restored source")
        p=pin["nativeProjection"];geom="crates/tria-wasm/src/geometry.rs";graph="crates/tria-wasm/src/graph.rs"
        want=dict(paths=p,compileModified=[geom],healthyModified=[geom,graph],inverseExact=True,otherDesiredOnly=True)
        need(load(f["native-projection.json"])==want and f["compile-projection-status.txt"]==(" M "+geom+"\n").encode() and f["healthy-projection-status.txt"]==(" M "+geom+"\n M "+graph+"\n").encode(),"literal reciprocal desired-only projections and restoration")
        need(len(f)==56,"complete exact native raw inventory")
        for f0 in ("base","assets"):
            for q in ("debug","release"):
                for phase in ("compile","healthy"):
                    n=f0+"-"+q+"-"+phase;b,e,c=raw(n);d=g["native_compile"](b,e,c)if phase=="compile"else g["native_host"](b,e,c,"red");d["exitSha256"]=H(f[n+".exit"])
                    argv=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if f0=="assets"else [])+(["--release"]if q=="release"else [])
                    argv+=(["--no-run","--message-format=json"]if phase=="compile"else ["graph::r96_resource_uses_controls::r96_resource_uses_native_existing_reference","--","--show-output","--test-threads=1"])
                    need(load(f[n+".command.json"])==dict(argv=argv,cwd=str(r),exit=c),"exact observed native command metadata "+n)
                    need(d==load(f[n+".receipt.json"])==j["results"][n],"exact native raw receipt "+n)
    elif lane=="node":
        j=load(f["node-join.json"]);need(j["allExact"] and j["installedBeforeAfterExact"]and not j["newWebBuild"]and not j["newPack"] and len(f)==58,"actual exact prior packed test proof")
        for n in ("source","installed","source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext"):
            b,e,c=raw(n);need(not e,"exact no stderr")
            q=g["node"](b,c,"red")if n in ("source","installed")else g["types"](b,c,"red")
            cmd=load(f[n+".command.json"]);need(cmd["exit"]==c and cmd["argv"][:1]==["node"],"exact actual Node command exit "+n)
            if n in ("source","installed"):
                need(cmd["argv"][:3]==["node","--test","--test-reporter=tap"] and len(cmd["argv"])==4 and cmd["argv"][-1].endswith("r96-resource-uses.test.mjs"),"literal intended actual fixture")
            else:
                need(len(cmd["argv"])==6 and cmd["argv"][1].endswith("/r96-old-ts/node_modules/typescript/bin/tsc") and cmd["argv"][2:3]==["--project"] and cmd["argv"][-2:]==["--pretty","false"] and cmd["argv"][3].endswith("/"+n+".json"),"literal actual frozen strict command")
                cfg=load(f[n+".json"]);need(cfg["compilerOptions"]["strict"] and cfg["compilerOptions"]["noEmit"] and not cfg["compilerOptions"]["skipLibCheck"] and cfg["compilerOptions"]["moduleResolution"]==n.split("-")[-1],"literal strict configuration")
            need(q==load(f[n+".receipt.json"])==j["results"][n],"exact old actual raw "+n)
        need(j["results"]["source"]["witnesses"]==j["results"]["installed"]["witnesses"] and load(f["installed-before.json"])==load(f["installed-after.json"])==load(f["prior-package.json"])["priorPackageFiles"],"all source/installed rows and canonical package unchanged")
    elif lane=="official":
        b,e,c=raw("oracle");q=g["official"](b,c);j=load(f["official-join.json"]);need(not e and j["allExact"]and j["receipt"]==q==load(f["oracle.receipt.json"])and j["tar"]==load(f["official-tar.json"])and len(q["reference"]["before"])==6 and len(q["reference"]["visible"])==2 and len(q["reference"]["after"])==5 and len(f)==18,"all actual narrow official attachment rows and exact inventory")
    else:
        j=load(f["setup-join.json"]);v=load(f["prior-fresh-verified.json"]);need(j["allExact"] and j["prior"]==v and j["oneLockedInstall"]and not j["newWebBuild"]and not j["newPack"] and v["priorRawMembers"]==108 and len(v["priorPackageFiles"])==70 and v["acceptedMainCanonicalIdentityExact"] and len(f)==21,"one exact prior actual setup")
    return dict(allExact=True,lane=lane,rawMembers=len(f),manifest=M(f["manifest.json"]),summary=M(f["summary.json"]))
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--repo",required=True,type=Path);p.add_argument("--out",required=True,type=Path);p.add_argument("--lane",choices=("native","setup","node","official"),required=True)
    a=p.parse_args();print(json.dumps(check(a.repo.resolve(),a.out.resolve(),a.lane),sort_keys=True))
if __name__=="__main__":main()
