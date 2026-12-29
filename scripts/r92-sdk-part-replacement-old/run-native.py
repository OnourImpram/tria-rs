#!/usr/bin/env python3
"""Four genuine scoped old missing builds, exact reciprocal healthy projection, no product edits."""
import argparse
from common import *
P="crates/tria-wasm/src/graph.rs"
Q="crates/tria-wasm/src/geometry.rs"
REG={P:b"#[cfg(test)]\nmod r92_part_replacement_tests;\n",Q:b"#[cfg(test)]\nmod r92_stl_magics_export_tests;\n"}
def expected_status(names):return "".join(" M "+n+"\n"for n in sorted(names)).encode()
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","out"):a.add_argument("--"+n,type=Path,required=True)
    v=a.parse_args();r=v.repo.resolve();o=v.out.resolve();isolated(r,o);rc=1;original={};results={}
    try:
        pin=source(r);dump(o/"source-pin.json",pin);g=guard(r);check_tools(r,o,"native")
        original={n:(r/n).read_bytes()for n in REG}
        projected={n:b[:-len(REG[n])]for n,b in original.items()}
        for n,b in original.items():
            x=pin["nativeProjection"][n]
            need(b.endswith(REG[n])and b.count(REG[n])==1 and projected[n]+REG[n]==b and x["literalRemoved"].encode()==REG[n] and M(b)==x["canonical"] and M(projected[n])==x["projected"] and direct(r,pin["canonical"],n)==b,"exact inverse of test-only desired registration "+n)
        need(b"mod r92_part_replacement_controls;"in projected[P] and b"mod r92_stl_magics_export_controls;"in projected[Q],"both healthy control modules retained")
        dump(o/"native-projection.json",dict(paths=pin["nativeProjection"],compileModified=[Q],healthyModified=sorted(REG),inverseExact=True,otherDesiredOnly=True))
        (r/Q).write_bytes(projected[Q])
        need(git(r,"status","--porcelain","--untracked-files=all")==expected_status([Q]),"compile projection only other owner desired test registration")
        (o/"compile-projection-status.txt").write_bytes(expected_status([Q]))
        profiles=[(f,q)for f in ("base","assets")for q in ("debug","release")]
        def argv(f,q):return ["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if f=="assets"else [])+(["--release"]if q=="release"else [])
        for f,q in profiles:
            n=f+"-"+q+"-compile";b,e,c=capture(o,n,argv(f,q)+["--no-run","--message-format=json"],r)
            rec=g["native_compile"](b,e,c);rec["exitSha256"]=H((o/(n+".exit")).read_bytes());dump(o/(n+".receipt.json"),rec);results[n]=rec
            need((r/P).read_bytes()==original[P]and (r/Q).read_bytes()==projected[Q]and git(r,"status","--porcelain","--untracked-files=all")==expected_status([Q]),"exact old source, only reciprocal test projection after actual missing build")
        (r/P).write_bytes(projected[P])
        need(git(r,"status","--porcelain","--untracked-files=all")==expected_status(REG),"healthy projection only both desired test-only registrations")
        (o/"healthy-projection-status.txt").write_bytes(expected_status(REG))
        for f,q in profiles:
            n=f+"-"+q+"-healthy";b,e,c=capture(o,n,argv(f,q)+["graph::r92_part_replacement_controls::r92_part_replacement_native_existing_controls","--","--show-output","--test-threads=1"],r)
            rec=g["native_host"](b,e,c,"red");rec["exitSha256"]=H((o/(n+".exit")).read_bytes());dump(o/(n+".receipt.json"),rec);results[n]=rec
            need(all((r/k).read_bytes()==b for k,b in projected.items())and git(r,"status","--porcelain","--untracked-files=all")==expected_status(REG),"no source mutation beyond exact both desired test-only projections")
        for n,b in original.items():(r/n).write_bytes(b)
        need(not git(r,"status","--porcelain","--untracked-files=all")and all((r/n).read_bytes()==direct(r,pin["canonical"],n)for n in REG),"complete both canonical source restore")
        original={}
        need(len(results)==8 and all(x["controls"]==[g["PANEL"],g["PARTIAL"],g["COLLAPSED"],g["PEER"]]for n,x in results.items()if n.endswith("-healthy")),"all four genuine healthy old full packets exact")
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
