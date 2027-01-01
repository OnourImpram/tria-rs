#!/usr/bin/env python3
"""R106 native OLD helper: exact standalone legacy controls in debug and release; no new ABI."""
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
BASE="827fcf19ead697b1dbd6f53f69fdf1b98658bb22"
BASE_TREE="63e7d0e4fb8154e955d89b589541c2beff28cde1"
PIN={"crates/tria-wasm/tests/r106_transform_batch_legacy.rs":"fc1cf16b79f50ed9b26e09660090929bcd7fa6f1568bd3338a7b61c62b1c2f8a",
     "scripts/verify-r106-transform-batch.py":"5970a7da8db1af18ed022aeb0348bc82978de6f029c19f1b58b5ca9031d2dbcd"}

WEB_ONLY={
    "packages/tria-web/test/r106-transform-batch.test.mjs":"85ce18f92db1d5656f35f4cf6cfc6319f3b14aea40492d430694fe13be5a8777",
    "packages/tria-web/test/r106-transform-batch.types.ts":"e39b5e3b8037703ddb4a1e7869361276a705ab889c5a90e5d6d4a0758b3ec48d",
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
    guard=runpy.run_path(str(lane/"scripts/verify-r106-transform-batch.py"),run_name="r106_native_old_guard")
    fixture=lane/"crates/tria-wasm/tests/r106_transform_batch_legacy.rs"
    (out/"native-source.rs").write_bytes(read(fixture))
    results={}
    for profile,flags in (("debug",[]),("release",["--release"])):
        args=["cargo","+1.101.0","test","--locked","--manifest-path",lane/"crates/tria-wasm/Cargo.toml",
              "-p","tria-wasm","--test","r106_transform_batch_legacy",*flags,"--","--nocapture","--test-threads=1"]
        results[profile]=capture(out,profile,args,lane)
    receipts={}
    for profile,r in results.items():
        q=guard["validate_native"](r.stdout.decode(),r.stderr.decode(),r.returncode,"old")
        assert q["tests"]==q["passed"]==2 and q["nativeSourceSha256"]==PIN[str(fixture.relative_to(lane))]
        dump(out/(profile+".receipt.json"),q);receipts[profile]=q
    assert receipts["debug"]==receipts["release"] and origin(lane,a.tree)==o
    joined={"schema":"tria-r106-sdk-native-old-v1","origin":o,"actualProfiles":receipts,
            "testsPerProfile":2,"oldMissingAbiInvoked":False,"testInvocations":2,"noProductEdits":True}
    dump(out/"joined.json",joined)
    paths=sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    (out/"SHA256SUMS").write_text("".join(f"{sha(read(out/n))}  {n}\n" for n in paths))
    print(json.dumps({"schema":joined["schema"],"status":"PASS","head":o["head"],"tree":a.tree,
                      "profiles":["debug","release"],"testsPerProfile":2,"markerSha256":receipts["debug"]["markerSha256"],
                      "manifestRows":len(paths)},sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
