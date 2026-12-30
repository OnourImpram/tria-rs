#!/usr/bin/env python3
"""Actual two core and four raw old compile errors plus healthy controls; literal projection restore."""
import argparse
from common import *
CORE="crates/tria-scene/src/scene.rs"
GRAPH="crates/tria-wasm/src/graph.rs"
MODELS="crates/tria-wasm/src/models.rs"
P=dict(core=CORE,graph=GRAPH,models=MODELS)
PHASES=dict(core_compile=[],core_healthy=[CORE],raw_compile=[MODELS],raw_healthy=[GRAPH,MODELS])
PROFILES=[("core",q)for q in ("debug","release")]+[(f,q)for f in ("base","assets")for q in ("debug","release")]
def status(paths):return "".join(" M "+n+"\n"for n in sorted(paths)).encode()
def argv(f,q,phase):
    kind="core"if f=="core"else"raw"
    a=["cargo","test","--locked","--manifest-path","crates/tria-scene/Cargo.toml"if kind=="core"else"crates/tria-wasm/Cargo.toml","--lib"]
    if kind=="raw":a+=["--no-default-features"]+(["--features","assets"]if f=="assets"else[])
    if q=="release":a+=["--release"]
    return a+(["--no-run","--message-format=json"]if phase=="compile"else[("scene::r98_world_matrix_controls::r98_world_matrix_core_existing_local_control"if kind=="core"else"graph::r98_world_matrix_controls::r98_world_matrix_native_existing_local_control"),"--","--show-output","--test-threads=1"])
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","out"):a.add_argument("--"+n,type=Path,required=True)
    v=a.parse_args();r=v.repo.resolve();o=v.out.resolve();isolated(r,o);rc=1;original={};results={}
    try:
        pin=source(r);dump(o/"source-pin.json",pin);g=guard(r);check_tools(r,o,"native")
        original={n:(r/n).read_bytes()for n in P.values()};x=pin["nativeProjection"];projects={}
        for key,n in P.items():
            b=original[n];a=x[key];d=a["desired"].encode();project=b.replace(d,b"",1);at=b.index(d)
            need(b.count(d)==1 and M(b)==a["canonical"] and M(project)==a["desiredRemoved"] and project[:at]+d+project[at:]==b and a["healthy"].encode()in project,"reciprocal exact desired projection "+key);projects[n]=project
        dump(o/"native-projection.json",dict(paths=x,modified=PHASES,inverseExact=True,otherDesiredOnly=True))
        for kind in ("core","raw"):
            for phase in ("compile","healthy"):
                key=kind+"_"+phase;paths=PHASES[key];wanted=status(paths)
                for n,b in original.items():(r/n).write_bytes(projects[n]if n in paths else b)
                def projection():
                    need(git(r,"status","--porcelain","--untracked-files=all")==wanted and all((r/n).read_bytes()==(projects[n]if n in paths else b)for n,b in original.items()),"exact current projected registration bytes "+key)
                projection();(o/(key+"-projection-status.txt")).write_bytes(wanted)
                for f,q in PROFILES:
                    if (f=="core")!=(kind=="core"):continue
                    n=f+"-"+q+"-"+phase;b,e,c=capture(o,n,argv(f,q,phase),r)
                    rec=g["native_compile"](b,e,c,kind)if phase=="compile"else g["native_host"](b,e,c,kind,"red")
                    rec["exitSha256"]=H((o/(n+".exit")).read_bytes());dump(o/(n+".receipt.json"),rec);results[n]=rec;projection()
        for n,b in original.items():(r/n).write_bytes(b)
        need(source(r)==pin and all((r/n).read_bytes()==direct(r,pin["canonical"],n)for n in original),"exact full source restoration");original={}
        controls=[results[f+"-"+q+"-healthy"]["controls"]for f,q in PROFILES if f!="core"]
        need(len(results)==12 and len(controls)==4 and all(x==controls[0]for x in controls),"all four literal raw healthy reference controls")
        dump(o/"native-join.json",dict(allExact=True,sourceRestored=True,actualCoreCompileFailures=2,actualCoreHealthy=2,actualRawCompileFailures=4,actualRawHealthy=4,soleExpectedMissingMethodPerLane=True,results=results));mark(o,"native","confirmed_guarded_red");rc=0
    except Exception as ex:mark(o,"native","inconclusive",ex)
    finally:
        for n,b in original.items():(r/n).write_bytes(b)
        stat=git(r,"status","--porcelain","--untracked-files=all");(o/"final-status.txt").write_bytes(stat)
        if stat and rc==0:mark(o,"native","inconclusive",ValueError("final canonical restoration"));rc=1
        finalize(o,"native")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
