#!/usr/bin/env python3
"""R94 immutable old proof helpers; only real raw commands classify outcomes."""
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
    dump(o/"manifest.json",dict(scope="R94 V2 old actual bounded authored material texture-use snapshot "+lane+" complete or partial",files={n:M(b)for n,b in files(o).items()if n!="manifest.json"}))
def isolated(r,o):
    need(not o.exists()and not o.is_relative_to(r),"new isolated output directory");o.mkdir(parents=True)
def source(r,pre=True):
    here=r/"scripts/r94-sdk-texture-material-uses-old-v2";p=read(here/"source-pins.json")
    c,t,base,bt,v1,v1t=(p[k]for k in ("canonical","canonicalTree","acceptedMain","acceptedMainTree","canonicalV1","canonicalV1Tree"))
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    def parents(rev):return [x[7:].decode()for x in git(r,"cat-file","commit",rev).split(b"\n\n",1)[0].splitlines()if x.startswith(b"parent ")]
    need(parents(head)==[c]and parents(c)==[v1]and parents(v1)==[base],"helper sole V2 canonical, V2 sole V1 canonical, V1 sole accepted main")
    for rev,t0 in ((c,t),(v1,v1t),(base,bt)):need(git(r,"rev-parse",rev+"^{tree}").decode().strip()==t0,"exact source tree")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"clean V2 canonical helper checkout")
    changes=p["canonicalV2OnlyChanges"];need(set(git(r,"diff","--name-only",v1,c).decode().splitlines())==set(changes)and len(changes)==2,"only two V2 fixture repairs")
    for n,x in changes.items():
        b0=direct(r,v1,n);b1=direct(r,c,n)
        need(M(b0)==x["before"]and M(b1)==x["after"]and b1==direct(r,head,n)==(r/n).read_bytes(),"exact approved fixture-only delta "+n)
    n="crates/tria-wasm/src/textures/r94_texture_material_uses_tests.rs";a=direct(r,v1,n);b=direct(r,c,n);old=b"image(&mut f,";new=b"super::r94_texture_material_uses_controls::image(&mut f,"
    need(a.count(old)==3 and a.count(new)==0 and b==a.replace(old,new)and b.replace(new,old)==a and a.splitlines()[6]==b.splitlines()[6]==b"    e.texture_material_uses(id, max)","exact three qualified old fixture calls, unchanged intended E0599 span")
    for n,x in p["fixtures"].items():
        b=(r/n).read_bytes();need(M(b)==x and b==direct(r,c,n)==direct(r,head,n) and (n in changes or b==direct(r,v1,n)),"exact V2 owner fixture "+n)
    for n,x in p["retained"].items():
        b=(r/n).read_bytes();need(M(b)==x and b==direct(r,base,n)==direct(r,v1,n)==direct(r,c,n)==direct(r,head,n),"retained exact old source "+n)
    need(p["bound"]is True and p["priorV1PartialIndependent"]==M((here/"prior-v1-partial-independent.json").read_bytes()),"exact archived V1 partial observation evidence")
    for n,x in p["nativeProjection"].items():
        b=(r/n).read_bytes();previous=direct(r,base,n);desired=x["literalRemoved"].encode();append=x["literalAppended"].encode()
        need(M(b)==x["canonical"] and M(previous)==x["base"] and b==direct(r,v1,n)==direct(r,c,n)==direct(r,head,n)==previous+append and b.endswith(desired)and b.count(desired)==1,"exact original reciprocal registration suffix "+n)
        need(M(b[:-len(desired)])==x["projected"]and b[:-len(desired)]+desired==b,"exact invertible desired-only registration "+n)
    return dict(head=head,tree=tree,**p)
def guard(r):
    q=r/"scripts/verify-r94-texture-material-uses.py";g={"__name__":"r94_texture_material_uses_guard"};exec(compile(q.read_bytes(),str(q),"exec"),g);return g
def check_tools(r,o,lane):
    checks=(("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")) if lane=="native" else (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"))
    for n,argv,w in checks:
        b,e,c=capture(o,n,argv,r);need(c==0 and not e and (b.startswith(w)if lane=="native"else b==w),"exact pinned actual tool "+n)
