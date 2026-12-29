#!/usr/bin/env python3
"""R92 immutable old proof helpers; only real raw commands classify outcomes."""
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
    dump(o/"manifest.json",dict(scope="R92 old actual atomic selected static part replacement "+lane+" complete or partial",files={n:M(b)for n,b in files(o).items()if n!="manifest.json"}))
def isolated(r,o):
    need(not o.exists()and not o.is_relative_to(r),"new isolated output directory");o.mkdir(parents=True)
def source(r,pre=True):
    here=r/"scripts/r92-sdk-part-replacement-old";p=read(here/"source-pins.json")
    c,t,base,bt=(p[k] for k in ("canonical","canonicalTree","acceptedMain","acceptedMainTree"))
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(git(r,"show","-s","--format=%P",head).decode().strip()==c and git(r,"show","-s","--format=%P",c).decode().strip()==base,"helper sole canonical; canonical sole accepted main")
    for rev,t0 in ((c,t),(base,bt)):need(git(r,"rev-parse",rev+"^{tree}").decode().strip()==t0,"exact source tree")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"clean canonical helper checkout")
    for n,v in p["fixtures"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,c,n)==direct(r,head,n),"exact canonical owner fixture "+n)
    for n,v in p["retained"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,base,n)==direct(r,c,n)==direct(r,head,n),"retained exact old source "+n)
    need(p["bound"] is True and p["priorV2"]=={'archive': {'bytes': 6559703, 'sha256': '55bc9912fd92e8ccb0f6953d69e8cd002685a939267d5fb441377401ca79073f'}, 'artifact': 18118777212, 'artifactName': 'r91-combined-fresh-web-v2-supplemental', 'attempt': 1, 'conclusion': 'success', 'helper': 'b469b7ef63e306474fcf7a04d537d65bf91fb212', 'helperTree': 'e8a4be218d69f922dc7e8f5335c56468c85527ee', 'job': 162286323321, 'log': {'bytes': 124121, 'sha256': '7093f4b8ae47232a3b3ddcfa670a2f6ddd89edbae0ddc2c9a37975d70055b859'}, 'run': 52459996179},"exact independently admitted actual R91 V2 supplemental origin; V1 actual Web and package retained")
    need(p["priorV2IndependentReceipt"]=={'bytes': 288328, 'sha256': 'd65335f8641c2d5f2f62fc63c8a67ee50b5213cf8f816f808489723fcc7e639c'},"exact prior full independent receipt")
    for n,x in p["nativeProjection"].items():
        b=(r/n).read_bytes();previous=direct(r,base,n);desired=x["literalRemoved"].encode();append=x["literalAppended"].encode()
        need(M(b)==x["canonical"] and M(previous)==x["base"] and b==direct(r,c,n)==direct(r,head,n)==previous+append and b.endswith(desired) and b.count(desired)==1,"exact canonical registration suffix "+n)
        need(M(b[:-len(desired)])==x["projected"] and b[:-len(desired)]+desired==b,"exact invertible desired-only registration "+n)
    return dict(head=head,tree=tree,**p)
def guard(r):
    q=r/"scripts/verify-r92-part-replacement.py";g={"__name__":"r92_part_replacement_guard"};exec(compile(q.read_bytes(),str(q),"exec"),g);return g
def check_tools(r,o,lane):
    checks=(("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")) if lane=="native" else (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"))
    for n,argv,w in checks:
        b,e,c=capture(o,n,argv,r);need(c==0 and not e and (b.startswith(w)if lane=="native"else b==w),"exact pinned actual tool "+n)
