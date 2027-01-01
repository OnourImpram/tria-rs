#!/usr/bin/env python3
"""R107 native OLD helper: exact standalone legacy controls in debug and release; no new ABI."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

sys.dont_write_bytecode=True
BASE="0e579d037f6efdcce8376e1d4838f16261943333"
BASE_TREE="10c59554dfed2a94ade304525ba84038a31d1d37"
PIN={"crates/tria-wasm/tests/r107_batch_transport_legacy.rs":"5005ba128d6a8734a1ce1c572d873e2f4a835f951eee2181d49d910efbb15de7",
     "scripts/verify-r107-batch-transport.py":"19a7ca7d08a3b6bbde505494e3e1680d4e2c3df60dca161e5f8c18ce421b4bf1"}

WEB_ONLY={
    "packages/tria-web/test/r107-batch-transport.test.mjs":"02df87685d31efdc1f6316ecf3b865730fc625cadca9d58c3f53dc846c11cc8c",
    "packages/tria-web/test/r107-batch-transport.types.ts":"e4f84d58909000c67c0ab8fc0e05d8d383afa2758a584e3b43e8ccf299171244",
}

def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
    return p.read_bytes()
def dump(p,q):p.write_bytes((json.dumps(q,indent=2,sort_keys=True)+"\n").encode())
def git(lane,*args):
    return subprocess.check_output(["git","-C",str(lane),*args],
                                   env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"})
def gt(lane,*args):return git(lane,*args).decode().strip()
def origin(lane,tree):
    assert re.fullmatch("[0-9a-f]{40}",tree)
    assert gt(lane,"rev-parse","HEAD^{tree}")==tree and gt(lane,"rev-parse","HEAD^^{tree}")==BASE_TREE
    assert [l[7:] for l in gt(lane,"cat-file","-p","HEAD").splitlines() if l.startswith("parent ")]==[BASE]
    assert gt(lane,"status","--porcelain")==""
    diff=gt(lane,"diff","--name-status",BASE,"HEAD").splitlines()
    accepted=PIN if diff==["A\t"+n for n in sorted(PIN)] else {**PIN,**WEB_ONLY}
    assert diff==["A\t"+n for n in sorted(accepted)],diff
    for n,h in accepted.items():assert sha(read(lane/n))==h==sha(git(lane,"show","HEAD:"+n))
    return {"head":gt(lane,"rev-parse","HEAD"),"tree":tree,"parent":BASE,"parentTree":BASE_TREE,"diff":diff,"pins":accepted}
def capture(out,label,args,cwd):
    command=[str(v) for v in args]
    dump(out/(label+".argv.json"),{"argv":command,"cwd":str(cwd)})
    r=subprocess.run(command,cwd=cwd,check=False,capture_output=True,env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"})
    (out/(label+".stdout")).write_bytes(r.stdout)
    (out/(label+".stderr")).write_bytes(r.stderr)
    (out/(label+".exit")).write_text(str(r.returncode)+"\n")
    return r
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lane",required=True,type=Path);p.add_argument("--tree",required=True);p.add_argument("--out",required=True,type=Path)
    a=p.parse_args();lane,out=a.lane.resolve(),a.out.resolve()
    assert not out.exists() and out!=lane and lane not in out.parents
    out.mkdir(parents=True)
    o=origin(lane,a.tree);dump(out/"origin.json",o)
    for k,args,prefix in [("rustc",["rustc","+1.101.0","--version"],b"rustc 1.101.0 "),("cargo",["cargo","+1.101.0","--version"],b"cargo 1.101.0 ")]:
        r=capture(out,k+"-version",args,lane)
        assert r.returncode==0 and r.stdout.startswith(prefix) and not r.stderr,k
    guard=runpy.run_path(str(lane/"scripts/verify-r107-batch-transport.py"),run_name="r107_native_old_guard")
    fixture=lane/"crates/tria-wasm/tests/r107_batch_transport_legacy.rs"
    (out/"native-source.rs").write_bytes(read(fixture))
    results={}
    for profile,flags in (("debug",[]),("release",["--release"])):
        args=["cargo","+1.101.0","test","--locked","--manifest-path",lane/"crates/tria-wasm/Cargo.toml",
              "-p","tria-wasm","--test","r107_batch_transport_legacy",*flags,"--","--nocapture","--test-threads=1"]
        results[profile]=capture(out,profile,args,lane)
    receipts={}
    for profile,r in results.items():
        q=guard["validate_native"](r.stdout.decode(),r.stderr.decode(),r.returncode,"old")
        assert q["tests"]==q["passed"]==2 and q["nativeSourceSha256"]==PIN[str(fixture.relative_to(lane))] and q["markerSha256"]=="1b3651c6741553cd9c3106affc5e204ed3f0767f297183a753f7231bd7b6af47"
        dump(out/(profile+".receipt.json"),q);receipts[profile]=q
    assert receipts["debug"]==receipts["release"] and origin(lane,a.tree)==o
    joined={"schema":"tria-r107-sdk-native-old-v1","origin":o,"actualProfiles":receipts,
            "testsPerProfile":2,"existingNativeAbiOnly":True,"testInvocations":2,"noProductEdits":True}
    dump(out/"joined.json",joined)
    paths=sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    (out/"SHA256SUMS").write_text("".join(f"{sha(read(out/n))}  {n}\n" for n in paths))
    print(json.dumps({"schema":joined["schema"],"status":"PASS","head":o["head"],"tree":a.tree,
                      "profiles":["debug","release"],"testsPerProfile":2,"markerSha256":receipts["debug"]["markerSha256"],
                      "manifestRows":len(paths)},sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
