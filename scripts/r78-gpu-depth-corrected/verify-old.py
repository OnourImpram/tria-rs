#!/usr/bin/env python3
"""Verify already authorized actual old original members materialized by same-repo Actions."""
import argparse, hashlib, subprocess, json, sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("repo");p.add_argument("old");p.add_argument("receipt");a=p.parse_args()
repo,old,out=map(Path,(a.repo,a.old,a.receipt))
H=lambda b:hashlib.sha256(b).hexdigest()
m=lambda b:dict(bytes=len(b),sha256=H(b))
assert old.is_dir()and not old.is_symlink() and all(not x.is_symlink() for x in old.rglob("*"))
files={x.relative_to(old).as_posix():m(x.read_bytes())for x in old.rglob("*")if x.is_file()}
assert len(files)==346 and files["SHA256SUMS"]==dict(bytes=36138,sha256="2b764061f57042ffb7e09b70dd885d551c9c83c42cf891e0554cb5395b4a2a8b")
manifest={l.split("  ./")[1]:l.split("  ./")[0]for l in (old/"SHA256SUMS").read_text().splitlines()}
assert len(manifest)==345 and manifest=={n:v["sha256"]for n,v in files.items()if n!="SHA256SUMS"}
assert files["receipt.json"]==dict(bytes=59557,sha256="a055c692c9e9c8ff19a931924ad5d52e366f8bf5af5f23574a3e75f3ec614e44")
assert (old/"terminal.txt").read_bytes()==b"pure=0\nactual=101\ncompile=101\nguard=0\n"
assert files["source-and-helper.sha256"]["sha256"]=="17623cfcf9f940b564510abdf9f2589c44d5306324661f565030efd648fa98cd"
git=lambda *x:subprocess.check_output(["git","-C",str(repo),*x])
h="852510dd2fe567d0c9301e93a5dcdfc63bafdf33";c="a7a4923eb165f427b27b9c55055a26b60f91ec64";b="860977d59977eb43b973dde5b2b6e5995aa0b95c"
for oid,t,par in ((h,"ee6ca9b2df41a226f304a5490faf7f735e453f6d",c),(c,"2afcc2ff2b523959bb059eafebf3351a3fc7ac91",b),(b,"fd949c44a2362553485cae86de718d832626a163","e49421299acf045a49c0c4cb439e5ef04e20bbf7")):
 assert git("cat-file","-p",oid).decode().splitlines()[:2]==["tree "+t,"parent "+par]
for line in (old/"source-and-helper.sha256").read_text().splitlines():
 digest,name=line.split("  ");assert H(git("show",h+":"+name))==digest
guard=repo/"scripts/r78-gpu-depth-corrected/verify.py"
assert guard.read_bytes()==git("show",h+":scripts/r78-gpu-depth-old/verify.py")
r=subprocess.run([sys.executable,"-B",str(guard),"--phase","legacy","--log",str(old/"actual.log"),"--raw",str(old/"raw"),"--exit","101","--compile-log",str(old/"compile.log"),"--compile-exit","101","--out",str(out)],capture_output=True,check=True)
assert out.read_bytes()==(old/"receipt.json").read_bytes() and r.stdout==(old/"guard.log").read_bytes()and not r.stderr
print(json.dumps(dict(verified=True,priorRun=52066671758,priorArtifact=17958188347,priorOriginalBytes=194057,priorOriginalSHA="7523fbfacc2372605b1fd45591b4772ad6bfb1789c01c22dfb405bbf34319ea9",priorReceipt=files["receipt.json"],files=len(files),raw=333,oldExit=101,oldCompile=101,guard=0),sort_keys=True))
