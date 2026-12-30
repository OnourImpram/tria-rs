#!/usr/bin/env python3
"""Only during the authorized hosted OLD helper: exact temporary R96 two-file append and inverse."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
BASE=Path(__file__).resolve().parent
SCOPE={"bytes":36019,"sha256":"41fe0ffdd7066566f266317090f40663d9ebd29e251133829876aef9452167c2"}
def need(v,m):
    if not v:raise AssertionError(m)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def git(*a):
    return subprocess.check_output(["git",*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    need(not p.exists() and not p.is_symlink(),"fresh evidence path "+str(p));p.write_bytes(b)
def main():
    need(len(sys.argv)==3 and sys.argv[1]in("prepare","restore"),"prepare|restore evidence-dir")
    op=sys.argv[1];out=Path(sys.argv[2]).resolve();root=Path.cwd().resolve()
    need(out.is_dir()and (root/"dist")in out.parents,"isolated ignored proof output")
    p=(BASE/"retained-scope.json").read_bytes();need(rec(p)==SCOPE,"exact retained scope")
    d=json.loads(p)["source"];names=sorted(d);need(len(names)==2 and set(names)=={"crates/tria-wgpu/tests/r96_gpu_view_depth_fog_desired.rs","crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs"},"exact two fixture paths")
    states={}
    for n,v in d.items():
        f=root/n;need(f.is_file()and not f.is_symlink()and f.resolve()==f,"regular direct source "+n)
        original=git("show","HEAD:"+n);suf=v["suffix"].encode();temp=original+suf;now=f.read_bytes()
        need(rec(original)==v["original"]and rec(suf)==v["append"]and rec(temp)==v["temporary"]and temp[:-len(suf)]==original,"exact direct pin plus inverse "+n)
        states[n]=(f,original,temp,now)
    if op=="prepare":
        status=git("status","--porcelain","--untracked-files=all")
        need(status==b""and all(a==o for _,o,_,a in states.values()),"exact clean direct before append")
        write(out/"source-before.status",status)
        # Archive every actual original before either tracked file is changed.
        for n,(_,o,_,a)in states.items():write(out/"source-original"/n,a);need(a==o,"literal original")
        for n,(f,o,t,a)in states.items():
            need(f.read_bytes()==o,"no concurrent tracked source edit "+n)
            f.write_bytes(t);actual=f.read_bytes();need(actual==t,"exact temporary source")
            write(out/"source-temporary"/n,actual)
        paths=git("diff","--name-only")
        need(paths=="".join(n+"\n"for n in names).encode(),"exact only two temporary paths")
        expected="".join(" M "+n+"\n"for n in names).encode()
        need(git("status","--porcelain","--untracked-files=all")==expected,"nothing else changed at temporary runtime start")
        write(out/"source-temporary.paths",paths)
        print("R97_R96_TEMPORARY_SOURCE_PASS exact_two_append=true")
    else:
        # Best-effort exact inverse only. Never overwrite unexplained bytes.
        # If prepare failed before a source was appended, that unchanged
        # source is already the exact inverse; remaining failure stays failed.
        for n,(f,o,t,a)in states.items():
            need(a==o or a==t,"unexpected concurrent source; refuse restore overwrite "+n)
        for n,(f,o,t,a)in states.items():
            if a==t:f.write_bytes(o)
            actual=f.read_bytes();need(actual==o,"exact inverse restored source "+n)
            dest=out/"source-restored"/n
            if dest.exists():need(dest.read_bytes()==actual,"prior exact idempotent restore snapshot")
            else:write(dest,actual)
        status=git("status","--porcelain","--untracked-files=all");need(status==b"","exact clean restored tracked source")
        dest=out/"source-after.status"
        if dest.exists():need(dest.read_bytes()==status,"prior exact idempotent status")
        else:write(dest,status)
        print("R97_R96_TEMPORARY_SOURCE_RESTORED exact_inverse=true clean=true")
if __name__=="__main__":main()
