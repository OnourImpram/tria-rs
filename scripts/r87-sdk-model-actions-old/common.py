#!/usr/bin/env python3
"""Exact R87 old SDK proof common source/accountability helpers."""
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
    dump(out/"manifest.json",dict(scope="R87 exact old "+lane+" actual complete or partial",files={n:M(b)for n,b in files(out).items()if n!="manifest.json"}))
def source(r,clean=True):
    here=r/"scripts/r87-sdk-model-actions-old";p=load((here/"source-pins.json").read_bytes())
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines();canonical=p["canonical"];base=p["acceptedMain"]
    need(canonical=="29de6b10a490806515af308d08c1f45a199c6707" and p["canonicalTree"]=="b8ec40f58e573b6f1b6355322b6727271290923e" and base=="92d12cbbfe4c77533b3a1467ae7dcac908418f69" and p["acceptedMainTree"]=="713be7e1139f384a3cbd9c2cfbd5a901301d721b","exact bound test-only canonical and accepted R86 main")
    need(git(r,"show","-s","--format=%P","HEAD").decode().strip()==canonical and git(r,"show","-s","--format=%P",canonical).decode().strip()==base and git(r,"rev-parse",canonical+"^{tree}").decode().strip()==p["canonicalTree"] and git(r,"rev-parse",base+"^{tree}").decode().strip()==p["acceptedMainTree"],"exact sole helper/canonical/base ancestry")
    need(p["acceptedMainQuality"]==dict(run="52320920363",independentSdkReceipt=dict(bytes="32453",sha256="e3cf3173533bd737e673485402686e382b4499cc1ab2c32a05843eb5bdc52778"),conclusion="success"),"exact bound root-admitted main independent SDK receipt and quality run")
    if clean:need(not status(r),"clean immutable checkout before old projection")
    need(len(p["fixtures"])==7 and all(M((r/n).read_bytes())==v and (r/n).read_bytes()==direct(r,canonical,n)==direct(r,head,n)for n,v in p["fixtures"].items()),"exact all7 test-only owner paths")
    m="crates/tria-wasm/src/models.rs";old=direct(r,base,m);new=direct(r,canonical,m)
    added=b"\n#[cfg(test)]\nmod r87_model_actions_controls;\n#[cfg(test)]\nmod r87_model_actions_tests;\n"
    need(new.count(added)==1 and new.replace(added,b"",1)==old and M(old)==p["priorModels"],"sole test registration module delta, no product edit")
    need(all(M(direct(r,base,n))==v and (r/n).read_bytes()==direct(r,base,n)for n,v in p["retainedInputs"].items()),"exact prior product and existing base healthy guard bytes")
    proof=dict(head=head,tree=tree,canonical=canonical,canonicalTree=p["canonicalTree"],acceptedMain=base,acceptedMainTree=p["acceptedMainTree"],fixtures=p["fixtures"],priorModels=p["priorModels"],retainedInputs=p["retainedInputs"],acceptedMainQuality=p["acceptedMainQuality"])
    return p,proof
def guard(r,path):
    g={"__name__":"r87_frozen_old_guard"};p=r/path
    exec(compile(p.read_bytes(),str(p),"exec"),g)
    return g
