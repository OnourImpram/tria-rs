#!/usr/bin/env python3
"""Four genuine old missing builds, preserving the exact counterpart healthy and all prior modules."""
import argparse
from common import *
G="crates/tria-wasm/src/geometry.rs"
OWN=b"#[cfg(test)]\nmod r95_vertex_attribute_range_tests;\n"
OTHER=b"#[cfg(test)]\nmod r95_xyz_import_tests;\n"
STATUS=(" M "+G+"\n").encode()
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","out"):a.add_argument("--"+n,type=Path,required=True)
    v=a.parse_args();r=v.repo.resolve();o=v.out.resolve();isolated(r,o);rc=1;original={};results={}
    try:
        pin=source(r);dump(o/"source-pin.json",pin);g=guard(r);check_tools(r,o,"native")
        original={G:(r/G).read_bytes()};b=original[G];x=pin["nativeProjection"];need(b.count(OWN)==b.count(OTHER)==1 and x["ownDesired"].encode()==OWN and x["otherDesired"].encode()==OTHER and M(b)==x["canonical"] and direct(r,pin["canonical"],G)==b,"exact canonical both desired registrations")
        compile=b.replace(OTHER,b"",1);at=b.index(OTHER)
        need(M(compile)==x["compileProjected"] and compile[:at]+OTHER+compile[at:]==b,"literal counterpart-only inverse")
        healthy=compile.replace(OWN,b"",1);at2=compile.index(OWN)
        need(M(healthy)==x["healthyProjected"] and healthy[:at2]+OWN+healthy[at2:]==compile and all(v in healthy for v in (b"mod r95_vertex_attribute_range_controls;",b"mod r95_xyz_import_controls;",b"mod r93_color_range_tests;",b"mod r94_ply_edge_export_tests;")),"literal own-only inverse, all healthy and earlier desired retained")
        dump(o/"native-projection.json",dict(paths=pin["nativeProjection"],compileModified=[G],healthyModified=[G],inverseExact=True,otherDesiredOnly=True))
        (r/G).write_bytes(compile);need(git(r,"status","--porcelain","--untracked-files=all")==STATUS,"only counterpart desired cfg removed")
        (o/"compile-projection-status.txt").write_bytes(STATUS)
        profiles=[(f,q)for f in ("base","assets")for q in ("debug","release")]
        def argv(f,q):return ["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if f=="assets"else [])+(["--release"]if q=="release"else [])
        for f,q in profiles:
            n=f+"-"+q+"-compile";b,e,c=capture(o,n,argv(f,q)+["--no-run","--message-format=json"],r)
            rec=g["native_compile"](b,e,c);rec["exitSha256"]=H((o/(n+".exit")).read_bytes());dump(o/(n+".receipt.json"),rec);results[n]=rec
            need((r/G).read_bytes()==compile and git(r,"status","--porcelain","--untracked-files=all")==STATUS,"exact counterpart cfg projection after real compiler red")
        (r/G).write_bytes(healthy)
        need(git(r,"status","--porcelain","--untracked-files=all")==STATUS,"both desired registration-only healthy projection")
        (o/"healthy-projection-status.txt").write_bytes(STATUS)
        for f,q in profiles:
            n=f+"-"+q+"-healthy";b,e,c=capture(o,n,argv(f,q)+["geometry::r95_vertex_attribute_range_controls::r95_vertex_attribute_range_native_existing_whole_read","--","--show-output","--test-threads=1"],r)
            rec=g["native_host"](b,e,c,"red");rec["exitSha256"]=H((o/(n+".exit")).read_bytes());dump(o/(n+".receipt.json"),rec);results[n]=rec
            need((r/G).read_bytes()==healthy and git(r,"status","--porcelain","--untracked-files=all")==STATUS,"no mutation beyond exact two desired cfg projections")
        for n,b in original.items():(r/n).write_bytes(b)
        need(not git(r,"status","--porcelain","--untracked-files=all") and all((r/n).read_bytes()==direct(r,pin["canonical"],n)for n in original) and source(r)==pin,"complete exact canonical restoration and all source pins")
        original={}
        controls=[x["controls"]for n,x in results.items()if n.endswith("-healthy")]
        need(len(results)==8 and len(controls)==4 and all(x==controls[0]for x in controls),"all four genuine complete healthy old whole reads and RGBA exact")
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
