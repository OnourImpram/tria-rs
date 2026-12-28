#!/usr/bin/env python3
"""R87 exact corrected SDK owner source and historical raw evidence helpers."""
import argparse,base64,hashlib,json,subprocess,sys,re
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
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def direct(r,rev,n):return git(r,"show",rev+":"+n)
def files(root):
    d={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe raw member "+str(p))
        if p.is_file():d[p.relative_to(root).as_posix()]=p.read_bytes()
    need(len(d)==len({n.casefold()for n in d}),"unique casefold raw members")
    return d
def capture(out,n,args,cwd):
    args=list(map(str,args));p=subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    b,e,c=p.stdout,p.stderr,p.returncode
    (out/(n+".stdout")).write_bytes(b);(out/(n+".stderr")).write_bytes(e);(out/(n+".exit")).write_text(str(c)+"\n")
    dump(out/(n+".command.json"),dict(argv=args,cwd=str(cwd),exit=c))
    return b,e,c
def finalize(out,lane):
    dump(out/"manifest.json",dict(scope="R87 actual corrected "+lane+" complete or partial",files={n:M(b)for n,b in files(out).items()if n!="manifest.json"}))
def source(r,pre=False):
    here=r/"scripts/r87-sdk-model-actions-corrected";p=load((here/"source-pins.json").read_bytes());chain=p["chain"]
    need(len(chain)==4 and chain[-2:]==[
        ["29de6b10a490806515af308d08c1f45a199c6707","b8ec40f58e573b6f1b6355322b6727271290923e"],
        ["92d12cbbfe4c77533b3a1467ae7dcac908418f69","713be7e1139f384a3cbd9c2cfbd5a901301d721b"]],"exact current canonical and accepted R86 main")
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(git(r,"show","-s","--format=%P","HEAD").decode().strip()==chain[0][0],"helper sole exact normalized parent")
    for i,(c,t) in enumerate(chain):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t,"exact direct source tree")
        if i+1<len(chain):need(git(r,"show","-s","--format=%P",c).decode().strip()==chain[i+1][0],"exact direct ancestry")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"exact clean native source")
    for n,v in p["files"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),"current exact owner normalized source "+n)
    proof=dict(head=head,tree=tree,chain=chain,files=p["files"],oldNativeIdentity=p["oldNativeIdentity"],oldWebIdentity=p["oldWebIdentity"])
    return p,proof
def guard(r,path):
    g={"__name__":"r87_corrected_guard"};p=r/path;exec(compile(p.read_bytes(),str(p),"exec"),g);return g
def admitted_old(r,oldpath,pins,lane):
    here=r/"scripts/r87-sdk-model-actions-corrected";m=load((here/("old-"+lane+"-actual.json")).read_bytes());origin=m["origin"]
    need(origin["run"]==52329903512 and origin["helper"]=="758ad1982d4414b66e5e156eab6db813b94ee16b" and origin["helperTree"]=="0368508b17db6e0537765396910b6ae8c8bab54b" and origin["canonical"]==pins["chain"][-2][0] and origin["wholeConclusion"]=="success" and origin["provider"]["node" if lane=="web" else "native"]["conclusion"]=="success","exact independent actual old source and scoped provider success")
    need(m["independentReceipt"]==(dict(bytes=31206,sha256="8082c770a46b1ffc51744072de8f1af7bc36ebefd37c349371046ed8dba71c5e") if lane=="native" else dict(bytes=67809,sha256="533b2168f763bc9eb53d85e9ed6dd80e11b41dde33f891980b424edf38bcd382")),"exact independently admitted historical scope receipt")
    old=files(oldpath);expect=46 if lane=="native" else 58
    need(len(old)==expect and {n:M(b)for n,b in old.items()}==m["members"],"all exact admitted old ZIP members")
    need(load(old["manifest.json"])["files"]=={n:M(b)for n,b in old.items()if n!="manifest.json"} and load(old["summary.json"])==dict(classification="confirmed_guarded_red",lane=("node" if lane=="web" else lane),failedGuards=[]),"exact old raw manifest and confirmed scope")
    pin=load(old["source-pin.json"])
    need(pin==m["sourcePin"]==pins["oldNativeIdentity"if lane=="native"else"oldWebIdentity"],"literal old actual source projection")
    for n,v in pin["fixtures"].items():need(M(direct(r,pins["chain"][-2][0],n))==v,"frozen canonical fixture bytes "+n)
    return old,m
