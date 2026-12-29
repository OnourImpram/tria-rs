#!/usr/bin/env python3
"""Actual four old missing builds, exact separate desired-only module projections and restoration."""
import argparse
from common import *
GRAPH="crates/tria-wasm/src/graph.rs"
GEO="crates/tria-wasm/src/geometry.rs"
COMPILE=(" M "+GEO+"\n").encode()
HEALTHY=(" M "+GEO+"\n M "+GRAPH+"\n").encode()
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","out"):a.add_argument("--"+n,type=Path,required=True)
    v=a.parse_args();r=v.repo.resolve();o=v.out.resolve();isolated(r,o);rc=1;original={};results={}
    try:
        pin=source(r);dump(o/"source-pin.json",pin);g=guard(r);check_tools(r,o,"native")
        original={n:(r/n).read_bytes()for n in (GRAPH,GEO)};x=pin["nativeProjection"];projects={}
        for key,n in (("graph",GRAPH),("geometry",GEO)):
            b=original[n];x0=x[key];desired=x0["desired"].encode()
            need(b.count(desired)==1 and M(b)==x0["canonical"]==M(direct(r,pin["canonical"],n)),"exact canonical bytes "+key)
            projected=b.replace(desired,b"",1);at=b.index(desired)
            need(M(projected)==x0["desiredRemoved"] and projected[:at]+desired+projected[at:]==b and x0["healthy"].encode()in projected,"literal desired-only inverse "+key)
            projects[n]=projected
        dump(o/"native-projection.json",dict(paths=x,compileModified=[GEO],healthyModified=[GEO,GRAPH],inverseExact=True,otherDesiredOnly=True))
        (r/GEO).write_bytes(projects[GEO]);need(git(r,"status","--porcelain","--untracked-files=all")==COMPILE and (r/GRAPH).read_bytes()==original[GRAPH],"only VTK desired cfg removed")
        (o/"compile-projection-status.txt").write_bytes(COMPILE)
        profiles=[(f,q)for f in ("base","assets")for q in ("debug","release")]
        def argv(f,q):return ["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if f=="assets"else [])+(["--release"]if q=="release"else [])
        for f,q in profiles:
            n=f+"-"+q+"-compile";b,e,c=capture(o,n,argv(f,q)+["--no-run","--message-format=json"],r)
            rec=g["native_compile"](b,e,c);rec["exitSha256"]=H((o/(n+".exit")).read_bytes());dump(o/(n+".receipt.json"),rec);results[n]=rec
            need((r/GEO).read_bytes()==projects[GEO] and (r/GRAPH).read_bytes()==original[GRAPH] and git(r,"status","--porcelain","--untracked-files=all")==COMPILE,"only VTK desired cfg projection after actual compiler red")
        (r/GRAPH).write_bytes(projects[GRAPH]);need(git(r,"status","--porcelain","--untracked-files=all")==HEALTHY,"both desired-only cfg projections")
        (o/"healthy-projection-status.txt").write_bytes(HEALTHY)
        for f,q in profiles:
            n=f+"-"+q+"-healthy";b,e,c=capture(o,n,argv(f,q)+["graph::r96_resource_uses_controls::r96_resource_uses_native_existing_reference","--","--show-output","--test-threads=1"],r)
            rec=g["native_host"](b,e,c,"red");rec["exitSha256"]=H((o/(n+".exit")).read_bytes());dump(o/(n+".receipt.json"),rec);results[n]=rec
            need(all((r/n).read_bytes()==v for n,v in projects.items())and git(r,"status","--porcelain","--untracked-files=all")==HEALTHY,"only both desired cfg projections")
        for n,b in original.items():(r/n).write_bytes(b)
        need(not git(r,"status","--porcelain","--untracked-files=all") and all((r/n).read_bytes()==direct(r,pin["canonical"],n) for n in original) and source(r)==pin,"full exact canonical restoration")
        original={};controls=[x["controls"]for n,x in results.items()if n.endswith("-healthy")]
        need(len(results)==8 and len(controls)==4 and all(x==controls[0]for x in controls),"all four complete genuine old healthy full raw reference controls literal")
        dump(o/"native-join.json",dict(allExact=True,sourceRestored=True,actualCompileFailures=4,actualHealthy=4,allFourProfiles=True,soleExpectedMissingMethod=True,results=results))
        mark(o,"native","confirmed_guarded_red");rc=0
    except Exception as ex:mark(o,"native","inconclusive",ex)
    finally:
        for n,b in original.items():(r/n).write_bytes(b)
        status=git(r,"status","--porcelain","--untracked-files=all");(o/"final-status.txt").write_bytes(status)
        if status and rc==0:mark(o,"native","inconclusive",ValueError("final canonical restoration"));rc=1
        finalize(o,"native")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
