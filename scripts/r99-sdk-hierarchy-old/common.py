#!/usr/bin/env python3
"""R99 immutable old proof helpers; only real raw commands classify outcomes."""
import hashlib,json,os,subprocess,sys,re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda v:json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def need(x,m):
    if not x:raise ValueError(m)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def read(p):return load(p.read_bytes())
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*x):return subprocess.check_output(["git","-C",str(r),*x])
def direct(r,c,p):return git(r,"show",c+":"+p)
def files(o):
    d={}
    for p in sorted(o.rglob("*")):
        need(not p.is_symlink(),"unsafe raw member "+str(p))
        if p.is_file():d[p.relative_to(o).as_posix()]=p.read_bytes()
    need(len(d)==len({n.casefold() for n in d}),"distinct raw paths")
    return d
def raw_map(o):return {n:M(b) for n,b in files(o).items()}
def capture(o,n,argv,cwd):
    argv=list(map(str,argv));v=subprocess.run(argv,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    b,e,c=v.stdout,v.stderr,v.returncode
    for s,w in ((".stdout",b),(".stderr",e),(".exit",(str(c)+"\n").encode())):(o/(n+s)).write_bytes(w)
    dump(o/(n+".command.json"),dict(argv=argv,cwd=str(cwd),exit=c))
    return b,e,c
def mark(o,lane,cls,exc=None):
    d=dict(classification=cls,lane=lane,failedGuards=[] if exc is None else [str(exc)])
    if exc is not None:d["type"]=type(exc).__name__
    dump(o/"summary.json",d)
def finalize(o,lane):
    dump(o/"manifest.json",dict(scope="R99 old actual bounded authored authored hierarchy snapshot "+lane+" complete or partial",files={n:M(b)for n,b in files(o).items()if n!="manifest.json"}))
def isolated(r,o):
    need(not o.exists()and not o.is_relative_to(r),"new isolated output directory");o.mkdir(parents=True)
def source(r,pre=True):
    here=r/"scripts/r99-sdk-hierarchy-old";p=read(here/"source-pins.json")
    c,t,base,bt=(p[k]for k in ("canonical","canonicalTree","acceptedMain","acceptedMainTree"))
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    for rev,expected,parent in ((head,tree,c),(c,t,base)):
        need(git(r,"rev-parse",rev+"^{tree}").decode().strip()==expected and git(r,"show","-s","--format=%P",rev).decode().strip()==parent,"exact sole source ancestry")
    need(git(r,"rev-parse",base+"^{tree}").decode().strip()==bt and p["bound"] is True,"accepted main exact")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"clean canonical helper checkout")
    for n,v in p["fixtures"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,c,n)==direct(r,head,n),"canonical owner fixture "+n)
    for n,v in p["retained"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,base,n)==direct(r,c,n)==direct(r,head,n),"retained exact accepted source "+n)
    need(M((here/"prior-r98-main-pins.json").read_bytes())==p["priorPins"],"exact admitted prior pins")
    x=p["nativeProjection"];need(set(x)=={"core","graph","lib"},"three exact disjoint registrations")
    for key,n in (("core","crates/tria-scene/src/scene.rs"),("graph","crates/tria-wasm/src/graph.rs"),("lib","crates/tria-wasm/src/lib.rs")):
        a=x[key];b=(r/n).read_bytes();previous=direct(r,base,n);append=a["literalAppended"].encode();desired=a["desired"].encode()
        need(M(b)==a["canonical"] and M(previous)==a["base"] and b==direct(r,c,n)==direct(r,head,n)==previous+append and b.count(desired)==1,"exact canonical cfg suffix "+key)
        projected=b.replace(desired,b"",1);at=b.index(desired)
        need(projected[:at]+desired+projected[at:]==b and M(projected)==a["desiredRemoved"] and a["healthy"].encode()in projected,"exact desired-only projection and inverse "+key)
    sys.path.insert(0,str(r/"scripts"))
    from artifact_inputs import input_snapshot
    tracked=set(git(r,"ls-files","-z").decode().rstrip("\0").split("\0"))
    need(input_snapshot(r,tracked,"web")==p["currentWebInputs"],"exact current canonical tracked compiler closure")
    need(all(H(direct(r,c,n))==h==H((r/n).read_bytes())for n,h in p["currentWebInputs"]["files"].items()),"all current compiler input bytes")
    return dict(head=head,tree=tree,**p)
def guard(r):
    q=r/"scripts/verify-r99-hierarchy-snapshot.py";g={"__name__":"r99_hierarchy_guard"};exec(compile(q.read_bytes(),str(q),"exec"),g);return g
def check_tools(r,o,lane):
    checks=(("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")) if lane=="native" else (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"))
    for n,argv,w in checks:
        b,e,c=capture(o,n,argv,r);need(c==0 and not e and (b.startswith(w)if lane=="native"else b==w),"exact pinned actual tool "+n)
