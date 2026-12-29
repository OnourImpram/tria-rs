#!/usr/bin/env python3
"""Four genuine old missing builds, preserving the exact counterpart healthy and all prior modules."""
import argparse
from common import *
T="crates/tria-wasm/src/textures.rs"
G="crates/tria-wasm/src/geometry.rs"
REG={T:b"#[cfg(test)]\nmod r94_texture_material_uses_tests;\n",G:b"#[cfg(test)]\nmod r94_ply_edge_export_tests;\n"}
def expected_status(names):return "".join(" M "+n+"\n" for n in sorted(names)).encode()
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","out"):a.add_argument("--"+n,type=Path,required=True)
    v=a.parse_args();r=v.repo.resolve();o=v.out.resolve();isolated(r,o);rc=1;original={};results={}
    try:
        pin=source(r);dump(o/"source-pin.json",pin);g=guard(r);check_tools(r,o,"native")
        original={n:(r/n).read_bytes() for n in REG}
        projected={n:b[:-len(REG[n])] for n,b in original.items()}
        need(set(pin["nativeProjection"])==set(REG),"exact two reciprocal test-only cfg paths")
        for n,b in original.items():
            x=pin["nativeProjection"][n]
            need(b.endswith(REG[n]) and b.count(REG[n])==1 and projected[n]+REG[n]==b and x["literalRemoved"].encode()==REG[n] and M(b)==x["canonical"] and M(projected[n])==x["projected"] and direct(r,pin["canonical"],n)==b,"exact inverse of test-only desired registration "+n)
        need(b"mod r94_texture_material_uses_controls;" in projected[T] and b"mod r94_ply_edge_export_controls;" in projected[G] and b"mod r93_color_range_tests;" in projected[G] and b"mod r90_texture_metadata_tests;" in projected[T],"both healthy R94 and previously admitted selected modules retained")
        dump(o/"native-projection.json",dict(paths=pin["nativeProjection"],compileModified=[G],healthyModified=sorted(REG),inverseExact=True,otherDesiredOnly=True))
        (r/G).write_bytes(projected[G]);need((r/T).read_bytes()==original[T] and git(r,"status","--porcelain","--untracked-files=all")==expected_status([G]),"only counterpart desired cfg removed; own real missing method remains")
        (o/"compile-projection-status.txt").write_bytes(expected_status([G]))
        profiles=[(f,q)for f in ("base","assets")for q in ("debug","release")]
        def argv(f,q):return ["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if f=="assets"else [])+(["--release"]if q=="release"else [])
        for f,q in profiles:
            n=f+"-"+q+"-compile";b,e,c=capture(o,n,argv(f,q)+["--no-run","--message-format=json"],r)
            rec=g["native_compile"](b,e,c);rec["exitSha256"]=H((o/(n+".exit")).read_bytes());dump(o/(n+".receipt.json"),rec);results[n]=rec
            need((r/T).read_bytes()==original[T] and (r/G).read_bytes()==projected[G] and git(r,"status","--porcelain","--untracked-files=all")==expected_status([G]),"exact counterpart cfg projection after real compiler red")
        (r/T).write_bytes(projected[T])
        need(git(r,"status","--porcelain","--untracked-files=all")==expected_status(REG),"healthy projection only two desired cfg registrations")
        (o/"healthy-projection-status.txt").write_bytes(expected_status(REG))
        for f,q in profiles:
            n=f+"-"+q+"-healthy";b,e,c=capture(o,n,argv(f,q)+["textures::r94_texture_material_uses_controls::r94_texture_material_uses_native_existing_lifetime_controls","--","--show-output","--test-threads=1"],r)
            rec=g["native_host"](b,e,c,"red");rec["exitSha256"]=H((o/(n+".exit")).read_bytes());dump(o/(n+".receipt.json"),rec);results[n]=rec
            need(all((r/k).read_bytes()==b for k,b in projected.items()) and git(r,"status","--porcelain","--untracked-files=all")==expected_status(REG),"no mutation beyond exact two desired cfg projections")
        for n,b in original.items():(r/n).write_bytes(b)
        need(not git(r,"status","--porcelain","--untracked-files=all") and all((r/n).read_bytes()==direct(r,pin["canonical"],n)for n in REG) and source(r)==pin,"complete exact canonical restoration and all source pins")
        original={}
        controls=[x["controls"]for n,x in results.items()if n.endswith("-healthy")]
        need(len(results)==8 and len(controls)==4 and all(x==controls[0]for x in controls),"all four genuine complete healthy old slots and RGBA exact")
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
