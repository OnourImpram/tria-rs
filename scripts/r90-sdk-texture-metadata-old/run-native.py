#!/usr/bin/env python3
"""One actual native old compile + one healthy projection in four exact profiles."""
import argparse
from common import *
P="crates/tria-wasm/src/textures.rs"
REG=b"#[cfg(test)]\nmod r90_texture_metadata_tests;\n"
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","out"):a.add_argument("--"+n,type=Path,required=True)
    v=a.parse_args();r=v.repo.resolve();o=v.out.resolve();isolated(r,o);rc=1;original=None;results={}
    try:
        pin=source(r);dump(o/"source-pin.json",pin);g=guard(r);check_tools(r,o,"native")
        original=(r/P).read_bytes();need(original.endswith(REG) and original.count(REG)==1,"only desired test-only cfg registration")
        projected=original[:-len(REG)];need(projected+REG==original and b"mod r90_texture_metadata_controls;"in projected and direct(r,pin["canonical"],P)==original,"exact inverse; productive source and healthy module retained")
        dump(o/"native-projection.json",dict(path=P,canonical=M(original),projected=M(projected),literalRemoved=REG.decode(),inverseExact=True))
        profiles=[(f,q)for f in ("base","assets")for q in ("debug","release")]
        def argv(f,q):return ["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if f=="assets"else [])+(["--release"]if q=="release"else [])
        for f,q in profiles:
            n=f+"-"+q+"-compile";b,e,c=capture(o,n,argv(f,q)+["--no-run","--message-format=json"],r)
            rec=g["native_compile"](b,e,c);rec["exitSha256"]=H((o/(n+".exit")).read_bytes());dump(o/(n+".receipt.json"),rec);results[n]=rec
            need(not git(r,"status","--porcelain","--untracked-files=all"),"exact old source unchanged after real missing-method build")
        (r/P).write_bytes(projected)
        need(git(r,"status","--porcelain","--untracked-files=all").decode().splitlines()==[" M "+P],"projection exclusively own desired test registration")
        (o/"healthy-projection-status.txt").write_bytes(git(r,"status","--porcelain","--untracked-files=all"))
        for f,q in profiles:
            n=f+"-"+q+"-healthy";b,e,c=capture(o,n,argv(f,q)+["textures::r90_texture_metadata_controls::r90_texture_metadata_native_existing_controls","--","--show-output","--test-threads=1"],r)
            rec=g["native_host"](b,e,c,"red");rec["exitSha256"]=H((o/(n+".exit")).read_bytes());dump(o/(n+".receipt.json"),rec);results[n]=rec
            need((r/P).read_bytes()==projected and git(r,"status","--porcelain","--untracked-files=all").decode().splitlines()==[" M "+P],"no source mutation beyond exact desired test-only projection")
        (r/P).write_bytes(original);need(not git(r,"status","--porcelain","--untracked-files=all")and (r/P).read_bytes()==direct(r,pin["canonical"],P),"complete canonical source restore")
        original=None
        need(len(results)==8 and all(x["controls"]==g["native_controls"]()for n,x in results.items()if n.endswith("-healthy")),"all four genuine healthy packets exact")
        dump(o/"native-join.json",dict(allExact=True,sourceRestored=True,actualCompileFailures=4,actualHealthy=4,allFourProfiles=True,soleExpectedMissingMethod=True,results=results))
        mark(o,"native","confirmed_guarded_red");rc=0
    except Exception as ex:mark(o,"native","inconclusive",ex)
    finally:
        if original is not None:(r/P).write_bytes(original)
        status=git(r,"status","--porcelain","--untracked-files=all");(o/"final-status.txt").write_bytes(status)
        if status and rc==0:mark(o,"native","inconclusive",ValueError("final canonical restoration"));rc=1
        finalize(o,"native")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
