#!/usr/bin/env python3
"""Exact R89 old SDK proof common source/accountability helpers."""
import hashlib,json,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique)
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*x):return subprocess.check_output(["git","-C",str(r),*x])
def direct(r,rev,n):return git(r,"show",rev+":"+n)
def status(r):return git(r,"status","--porcelain","--untracked-files=all")
def files(root):
    result={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe file "+str(p))
        if p.is_file():result[p.relative_to(root).as_posix()]=p.read_bytes()
    need(len(result)==len({n.casefold()for n in result}),"casefold distinct raw members")
    return result
def capture(out,n,argv,cwd):
    argv=list(map(str,argv));x=subprocess.run(argv,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    b,e,c=x.stdout,x.stderr,x.returncode
    (out/(n+".stdout")).write_bytes(b);(out/(n+".stderr")).write_bytes(e);(out/(n+".exit")).write_text(str(c)+"\n")
    dump(out/(n+".command.json"),dict(argv=argv,cwd=str(cwd),exit=c))
    return b,e,c
def finalize(out,lane):
    dump(out/"manifest.json",dict(scope="R88 exact old "+lane+" actual complete or partial",files={n:M(b)for n,b in files(out).items()if n!="manifest.json"}))
def source(r,clean=True):
    here=r/"scripts/r89-sdk-visibility-snapshot-old";p=load((here/"source-pins.json").read_bytes())
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines();canonical=p["canonical"];base=p["acceptedMain"]
    need(canonical=="d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8"and p["canonicalTree"]=="a138bd11f7e29c1367d6334f38cf85deaedae2f7"and base=="6ed7ff8397fcfb49ac061867947e83d28545a8fa"and p["acceptedMainTree"]=="44542958b40ee8b7e568b28ce1d5b079bb2ef201","exact bound R89 test-only canonical and accepted R88 main")
    need(git(r,"show","-s","--format=%P","HEAD").decode().strip()==canonical and git(r,"show","-s","--format=%P",canonical).decode().strip()==base and git(r,"rev-parse",canonical+"^{tree}").decode().strip()==p["canonicalTree"]and git(r,"rev-parse",base+"^{tree}").decode().strip()==p["acceptedMainTree"],"exact sole helper/canonical/base ancestry")
    need(p["acceptedMainQuality"]==dict(run="52392274954",job="162059560062",conclusion="success",linuxAttempt=1,independentSdkReceipt=dict(bytes=38326,sha256="989338c613ded341e31172cf9238565c134f6667777c2b11d308fb6b0d863fa3")),"exact root-admitted main quality and independent SDK actual")
    if clean:need(not status(r),"clean immutable source before owner projection")
    need(len(p["fixtures"])==7 and all(M((r/n).read_bytes())==v and (r/n).read_bytes()==direct(r,canonical,n)==direct(r,head,n)for n,v in p["fixtures"].items()),"exact all7 frozen SDK test-only paths")
    for owner in ("sdk","pcd"):
        q=p["registrations"][owner];m=q["path"];old=direct(r,base,m);new=direct(r,canonical,m)
        added=q["added"].encode();remove=q["desiredSuffix"].encode()
        need(M(old)==q["before"]and M(new)==q["after"]and new==old+added and new.endswith(remove)and new.count(remove)==1 and (r/m).read_bytes()==new==direct(r,head,m),"only exact two test registrations for "+owner)
        need(M(new.removesuffix(remove))==q["projected"]and new.removesuffix(remove)+remove==new,"exact desired-only test projection inverse "+owner)
    need(all(M(direct(r,base,n))==v and (r/n).read_bytes()==direct(r,base,n)==direct(r,canonical,n)for n,v in p["retainedInputs"].items()),"exact retained old public/scene/visibility/source and pinned compiler inputs")
    proof=dict(head=head,tree=tree,canonical=canonical,canonicalTree=p["canonicalTree"],acceptedMain=base,acceptedMainTree=p["acceptedMainTree"],fixtures=p["fixtures"],registrations=p["registrations"],retainedInputs=p["retainedInputs"],acceptedMainQuality=p["acceptedMainQuality"])
    return p,proof
def prior_verifier():
    p=Path(__file__).with_name("verify-prior-fresh.py")
    ns={"__name__":"r89_shared_prior_verifier"};exec(compile(p.read_bytes(),str(p),"exec"),ns);return ns
def guard(r,path):
    g={"__name__":"r89_frozen_old_guard"};p=r/path
    exec(compile(p.read_bytes(),str(p),"exec"),g)
    return g
