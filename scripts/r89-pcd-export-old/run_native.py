#!/usr/bin/env python3
"""Genuine R89 native public and raw missing API and healthy actual controls."""
import argparse
from common import *
def main():
    ap=argparse.ArgumentParser()
    for n in ("repo","out","work"):ap.add_argument("--"+n,type=Path,required=True)
    a=ap.parse_args();r=a.repo.resolve();o=a.out.resolve();w=a.work.resolve()
    need(not o.exists()and not o.is_relative_to(r)and not w.exists()and not w.is_relative_to(r),"isolated fresh owner work/evidence")
    o.mkdir(parents=True);w.mkdir(parents=True);rc=1;original={};projected=False
    try:
        p,src=source(r);dump(o/"source-pin.json",src);g=guard(r)
        for n,argv,want in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
            b,e,c=capture(o,n,argv,r);need(c==0 and b.startswith(want)and not e,"exact actual pinned native tool "+n)
        results={};guard_failures={}
        def observe(n,argv,lane,missing=False):
            b,e,c=capture(o,n,argv,r)
            try:
                if missing:
                    diag,rendered=missing_observation(b,e,c,lane);dump(o/(n+".diagnostics.json"),diag);(o/(n+".rendered.stderr")).write_bytes(rendered)
                    v=g["native_missing"]("",rendered.decode(),c,lane)
                else:v=g["native"](b.decode(),e.decode(),c,lane,"old")
                dump(o/(n+".receipt.json"),v);results[n]=v
            except ValueError as exc:
                guard_failures[n]=str(exc);dump(o/(n+".guard-failure.json"),dict(error=str(exc),rawStdout=M(b),rawStderr=M(e),exit=c))
        for profile in ("debug","release"):
            argv=["cargo","test","--locked","--target-dir",w/"core-target","-p","tria-geometry"]+(["--release"]if profile=="release"else [])
            observe("core-"+profile+"-healthy",argv+["--test","r89_pcd_export_controls","--","--test-threads=1","--show-output"],"core-healthy")
            observe("core-"+profile+"-missing",argv+["--test","r89_pcd_export","--no-run","--message-format=json"],"core",True)
        need(not status(r),"unused native target directories and clean core checkout")
        original={n:(r/n).read_bytes()for n in (GEOM,GRAPH)}
        base_geom=direct(r,BASE,GEOM);base_graph=direct(r,BASE,GRAPH)
        need(original[GEOM]==base_geom+CONTROL+DESIRED and original[GRAPH]==base_graph+GRAPH_ADDED and original[GRAPH].endswith(GRAPH_DESIRED),"exact test-only registration projections inverse")
        projected_graph=original[GRAPH].removesuffix(GRAPH_DESIRED)
        need(projected_graph+GRAPH_DESIRED==original[GRAPH],"only independent desired registration excluded, healthy controls retained")
        projected=True
        (r/GRAPH).write_bytes(projected_graph)
        def cargo(flavor,profile):
            return ["cargo","test","--locked","--target-dir",w/"raw-target","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if flavor=="assets"else [])+(["--release"]if profile=="release"else [])
        need(status(r).decode()==" M "+GRAPH+"\n","only independent SDK test registration projected for raw compile red")
        for flavor in ("base","assets"):
            for profile in ("debug","release"):
                observe("raw-"+flavor+"-"+profile+"-missing",cargo(flavor,profile)+["--no-run","--message-format=json"],"raw",True)
        healthy_geom=base_geom+CONTROL;(r/GEOM).write_bytes(healthy_geom)
        need(status(r).decode()==" M "+GEOM+"\n M "+GRAPH+"\n","only two exact test registration projections")
        dump(o/"projection.json",dict(paths={GEOM:dict(original=M(original[GEOM]),healthy=M(healthy_geom),compile=M(original[GEOM]),removedDesired=DESIRED.decode()),GRAPH:dict(original=M(original[GRAPH]),compileAndHealthy=M(projected_graph),removedIndependentDesired=GRAPH_DESIRED.decode())},inverseExact=True,onlyCfgTestRegistrations=True))
        for flavor in ("base","assets"):
            for profile in ("debug","release"):
                observe("raw-"+flavor+"-"+profile+"-healthy",cargo(flavor,profile)+["geometry::r89_pcd_export_controls::r89_pcd_export_raw_existing_import_and_scene","--","--exact","--test-threads=1","--show-output"],"raw-old")
        for n,b in original.items():(r/n).write_bytes(b)
        projected=False;need(not status(r)and all((r/n).read_bytes()==b for n,b in original.items()),"full exact source restored")
        need(not guard_failures,"complete all12 actual observed, frozen guard failures: "+json.dumps(guard_failures,sort_keys=True))
        core=[results["core-"+p+"-healthy"]["rows"]for p in ("debug","release")]
        raw=[results[f"raw-{f}-{p}-healthy"]["rows"]for f in ("base","assets")for p in ("debug","release")]
        need(core[0]==core[1]and all(x==raw[0]for x in raw),"literal all native old healthy files, raw, RGBA/depth/GLB cross-profile")
        need(len(results)==12,"actual exact twelve native command receipts")
        dump(o/"native-join.json",dict(allExact=True,coreTwoHealthyAndSoleMissingBoth=True,rawOneHealthyAndSoleMissingAllFour=True,allRetainedCoreAndRawLiteral=True,sourceRestored=True,results=results))
        dump(o/"summary.json",dict(classification="confirmed_guarded_red",lane="native",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(exc).__name__,error=str(exc)))
    finally:
        if projected:
            for n,b in original.items():(r/n).write_bytes(b)
        if original:dump(o/"restoration.json",dict(exact=all((r/n).read_bytes()==b for n,b in original.items()),original={n:M(b)for n,b in original.items()},restored={n:M((r/n).read_bytes())for n in original},clean=not status(r)))
        (o/"final-status.txt").write_bytes(status(r));finalize(o,"native")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
