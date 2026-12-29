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
        p=pin["nativeProjection"];geom="crates/tria-wasm/src/geometry.rs";tex="crates/tria-wasm/src/textures.rs"
        want=dict(paths=p,compileModified=[geom],healthyModified=sorted([geom,tex]),inverseExact=True,otherDesiredOnly=True)
        need(set(p)=={geom,tex} and load(f["native-projection.json"])==want and f["compile-projection-status.txt"]==(" M "+geom+"\n").encode() and f["healthy-projection-status.txt"]==(" M "+geom+"\n M "+tex+"\n").encode(),"literal reciprocal desired-only projections and recorded restoration")
        for f0 in ("base","assets"):
            for q in ("debug","release"):
                for phase in ("compile","healthy"):
                    n=f0+"-"+q+"-"+phase;b,e,c=raw(n);d=g["native_compile"](b,e,c)if phase=="compile"else g["native_host"](b,e,c,"red");d["exitSha256"]=H(f[n+".exit"])
                    need(d==load(f[n+".receipt.json"])==j["results"][n],"exact native raw receipt "+n)
    elif lane=="node":
        j=load(f["node-join.json"]);need(j["allExact"] and j["installedBeforeAfterExact"]and not j["newWebBuild"]and not j["newPack"],"actual prior packed test proof")
        for n in ("source","installed","source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext"):
            b,e,c=raw(n);need(not e,"exact no stderr")
            q=g["node"](b,c,"red")if n in ("source","installed")else g["types"](b,c,"red")
            need(q==load(f[n+".receipt.json"])==j["results"][n],"exact old actual raw "+n)
        need(j["results"]["source"]["witnesses"]==j["results"]["installed"]["witnesses"] and load(f["installed-before.json"])==load(f["installed-after.json"])==load(f["prior-package.json"])["priorPackageFiles"],"all source/installed rows and canonical package unchanged")
    elif lane=="official":
        b,e,c=raw("oracle");q=g["official"](b,c);j=load(f["official-join.json"]);need(not e and j["allExact"]and j["receipt"]==q==load(f["oracle.receipt.json"])and j["tar"]==load(f["official-tar.json"])and len(q["reference"]["rows"])==5,"all five actual narrow official positive rows")
    else:
        j=load(f["setup-join.json"]);v=load(f["prior-fresh-verified.json"]);need(j["allExact"] and j["prior"]==v and j["oneLockedInstall"]and not j["newWebBuild"]and not j["newPack"] and v["priorRawMembers"]==102 and len(v["priorPackageFiles"])==70 and v["acceptedMainCanonicalIdentityExact"],"one exact prior actual setup")
    return dict(allExact=True,lane=lane,rawMembers=len(f),manifest=M(f["manifest.json"]),summary=M(f["summary.json"]))
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--repo",required=True,type=Path);p.add_argument("--out",required=True,type=Path);p.add_argument("--lane",choices=("native","setup","node","official"),required=True)
    a=p.parse_args();print(json.dumps(check(a.repo.resolve(),a.out.resolve(),a.lane),sort_keys=True))
if __name__=="__main__":main()
