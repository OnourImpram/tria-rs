#!/usr/bin/env python3
"""Exact R88 old SDK proof common source/accountability helpers."""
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
    here=r/"scripts/r88-sdk-tangent-regeneration-old";p=load((here/"source-pins.json").read_bytes())
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines();canonical=p["canonical"];base=p["acceptedMain"]
    need(canonical=="aa6745582393a57601a5a215efc0b27f58df373a" and p["canonicalTree"]=="81a3644cbd13ceb0e0b00961fcdef7059f8646f3" and base=="e5ab42d05b891e39f356ba754d6b190f7b034cad" and p["acceptedMainTree"]=="692c4c20b5714f2a889e74ec76c55338cfce6603","exact bound test-only canonical and accepted R87 V2 main")
    need(git(r,"show","-s","--format=%P","HEAD").decode().strip()==canonical and git(r,"show","-s","--format=%P",canonical).decode().strip()==base and git(r,"rev-parse",canonical+"^{tree}").decode().strip()==p["canonicalTree"] and git(r,"rev-parse",base+"^{tree}").decode().strip()==p["acceptedMainTree"],"exact sole helper/canonical/base ancestry")
    need(p["acceptedMainQuality"]==dict(run="52353874944",conclusion="success",linuxAttempt=1,independentSdkReceipt=dict(bytes=35109,sha256="fd1b493b61d2bebce569d12b7d41beea1e32dcc8a4e0a06f9bc9496a8b737326"),initialMacAttemptFailureRetained=True),"exact bound root-admitted main independent SDK receipt and later quality success, initial Mac failure retained")
    if clean:need(not status(r),"clean immutable checkout before old projection")
    need(len(p["fixtures"])==7 and all(M((r/n).read_bytes())==v and (r/n).read_bytes()==direct(r,canonical,n)==direct(r,head,n)for n,v in p["fixtures"].items()),"exact all7 test-only owner paths")
    m="crates/tria-wasm/src/geometry.rs";old=direct(r,base,m);new=direct(r,canonical,m)
    added=b"\n#[cfg(test)]\nmod r88_tangent_regeneration_controls;\n\n#[cfg(test)]\nmod r88_tangent_regeneration_tests;\n"
    need(new.count(added)==1 and new.replace(added,b"",1)==old and M(old)==p["priorGeometry"],"sole test registration module delta, no product edit")
    need(all(M(direct(r,base,n))==v and (r/n).read_bytes()==direct(r,base,n)for n,v in p["retainedInputs"].items()),"exact prior product and direct tangent math, R78 and prior public owner bytes")
    proof=dict(head=head,tree=tree,canonical=canonical,canonicalTree=p["canonicalTree"],acceptedMain=base,acceptedMainTree=p["acceptedMainTree"],fixtures=p["fixtures"],priorGeometry=p["priorGeometry"],retainedInputs=p["retainedInputs"],acceptedMainQuality=p["acceptedMainQuality"])
    return p,proof
def guard(r,path):
    g={"__name__":"r88_frozen_old_guard"};p=r/path
    exec(compile(p.read_bytes(),str(p),"exec"),g)
    return g
