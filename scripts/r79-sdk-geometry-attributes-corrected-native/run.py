#!/usr/bin/env python3
"""Corrected R79 actual native SDK, exact historical old artifact and all profiles."""
import argparse,hashlib,json,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def unique(xs):
    d={}
    for k,v in xs:need(k not in d,"duplicate key "+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def dump(p,o):p.write_text(json.dumps(o,indent=2,sort_keys=True)+"\n")
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def direct(r,rev,n):return git(r,"show",rev+":"+n)
def files(root):
    d={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe actual evidence path")
        if p.is_file():d[p.relative_to(root).as_posix()]=p.read_bytes()
    need(len(d)==len({x.casefold() for x in d}),"distinct evidence")
    return d
def capture(out,n,args,cwd):
    try:p=subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False);rc,b,e=p.returncode,p.stdout,p.stderr
    except OSError as x:rc,b,e=127,b"",str(x).encode()
    (out/(n+".stdout")).write_bytes(b);(out/(n+".stderr")).write_bytes(e);(out/(n+".exit")).write_text(str(rc)+"\n")
    dump(out/(n+".command.json"),dict(argv=args,cwd=str(cwd),exit=rc))
    return rc,b,e
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","old","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();out=a.out.resolve();need(not out.exists() and not out.is_relative_to(r),"new external evidence")
    out.mkdir(parents=True);rc=1
    try:
        here=r/"scripts/r79-sdk-geometry-attributes-corrected-native"
        pins=load((here/"source-pins.json").read_bytes());chain=pins["chain"]
        need(len(chain)==4 and chain[-2]==["6bbf90e7daf049aaf6722d65b7e3dce1604c5016","358bb8515c16cc569a09e4571076655c2748f73f"] and chain[-1]==["8fd6b8092151333c07eede2b0e9185e54edaaa2d","af237bc0b3216c99d833d899db7d77f8b7fc6920"],"bound exact normalized/preformat/canonical/accepted lineage")
        need(not git(r,"status","--porcelain","--untracked-files=all"),"clean helper")
        head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
        need(git(r,"show","-s","--format=%P","HEAD").decode().strip()==chain[0][0],"helper sole normalized parent")
        for j,(commit,t) in enumerate(chain):
            need(git(r,"rev-parse",commit+"^{tree}").decode().strip()==t,"exact lineage tree")
            if j+1<len(chain):need(git(r,"show","-s","--format=%P",commit).decode().strip()==chain[j+1][0],"exact lineage parent")
        for n,v in pins["files"].items():
            b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),"exact current normalized source "+n)
        g={"__name__":"r79_corrected_guard"};guard=r/"scripts/verify-r79-geometry-attributes.py";exec(compile(guard.read_bytes(),str(guard),"exec"),g)
        expected=load((here/"old-actual.json").read_bytes());old=files(a.old)
        need({n:M(b) for n,b in old.items()}==expected["members"] and len(old)==56,"all56 exact immutable admitted old actual")
        need(load(old["manifest.json"])["files"]=={n:M(b) for n,b in old.items() if n!="manifest.json"} and load(old["summary.json"])==dict(classification="confirmed_guarded_red",lane="native",failedGuards=[]),"old actual manifest/summary")
        for name,v in expected["actualProfiles"].items():
            b,e,rc0=old[name+".stdout"],old[name+".stderr"],int(old[name+".exit"])
            row=g["native_compile"](b,e,rc0) if name.endswith("-compile") else g["native_host"](b,e,rc0,"red")
            row.update(exitSha256=H(old[name+".exit"]),stderrBytes=len(e),stderrSha256=H(e))
            need(row==v==load(old[name+".receipt.json"]),"actual old profile raw replay "+name)
        dump(out/"old-native-origin.json",expected["origin"])
        dump(out/"source-pin.json",dict(head=head,tree=tree,chain=chain,files=pins["files"],oldSourceSame=pins["oldFixtureIdentity"]))
        for name,args in (("rustc",["rustc","-vV"]),("cargo",["cargo","--version"])):
            x,b,e=capture(out,name,args,r);need(x==0 and not e and b.startswith((name+" 1.101.0 ").encode()),"exact Rust1.101 host")
        records={}
        for f in ("base","assets"):
            for profile in ("debug","release"):
                args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
                if f=="assets":args.extend(["--features","assets"])
                if profile=="release":args.append("--release")
                n=f"native-{f}-{profile}-corrected"
                code,b,e=capture(out,n,args+["r79_geometry_attributes_native_","--","--show-output","--test-threads=1"],r)
                row=g["native_host"](b,e,code,"green")
                prior=expected["actualProfiles"][f"native-{f}-{profile}-healthy"]
                need(prior["passed"]==1 and all(x in row["markers"] for x in prior["markers"]) and len(row["markers"])==4,"exact old healthy marker retained")
                row.update(exitSha256=H((out/(n+".exit")).read_bytes()),stderrBytes=len(e),stderrSha256=H(e))
                dump(out/(n+".receipt.json"),row);records[n]=row
        need(len(records)==4 and all(x["passed"]==4 for x in records.values()),"all 16 actual native tests")
        status=git(r,"status","--porcelain","--untracked-files=all");(out/"checkout-status-after.txt").write_bytes(status);need(not status,"helper unchanged")
        dump(out/"summary.json",dict(classification="no_gap_observed",lane="native",profiles=4,tests=16,retainedOldControls=4,allExact=True));rc=0
    except Exception as e:
        dump(out/"summary.json",dict(classification="inconclusive",lane="native",type=type(e).__name__,error=str(e)))
    finally:
        dump(out/"manifest.json",dict(scope="R79 complete or partial actual corrected native SDK evidence",files={n:M(b) for n,b in files(out).items()}))
    print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
