#!/usr/bin/env python3
"""R95 immutable old proof helpers; only real raw commands classify outcomes."""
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
    dump(o/"manifest.json",dict(scope="R95 old actual bounded authored stored vertex attribute range "+lane+" complete or partial",files={n:M(b)for n,b in files(o).items()if n!="manifest.json"}))
def isolated(r,o):
    need(not o.exists()and not o.is_relative_to(r),"new isolated output directory");o.mkdir(parents=True)
def source(r,pre=True):
    here=r/"scripts/r95-sdk-vertex-attribute-range-old";p=read(here/"source-pins.json")
    c,t,base,bt=(p[k] for k in ("canonical","canonicalTree","acceptedMain","acceptedMainTree"))
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(git(r,"show","-s","--format=%P",head).decode().strip()==c and git(r,"show","-s","--format=%P",c).decode().strip()==base,"helper sole canonical; canonical sole accepted main")
    for rev,t0 in ((c,t),(base,bt)):need(git(r,"rev-parse",rev+"^{tree}").decode().strip()==t0,"exact source tree")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"clean canonical helper checkout")
    for n,v in p["fixtures"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,c,n)==direct(r,head,n),"exact canonical owner fixture "+n)
    for n,v in p["retained"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,base,n)==direct(r,c,n)==direct(r,head,n),"retained exact old source "+n)
    need(p["bound"] is True and p["priorFresh"]=={'artifact': {'bytes': 6858898, 'sha256': '1e4658f52636685be798da91b3fe62da668bc3039f87409ff7b982cf9ea351a5'}, 'artifactId': 18155294526, 'attempt': 1, 'conclusion': 'success', 'helper': 'a36d56fc0d3b0528568466151aa1d4c3f919e119', 'helperTree': '5966ee96e1903b33fadac620b6d0377f601c10fb', 'job': 162587805235, 'log': {'bytes': 4140509, 'sha256': 'edbc32376763f25a4c81810cd0fcbbaf625f62148cf32b5b954653d6385e372c'}, 'run': 52549495373} and p["priorFreshIndependentReceipt"]=={'bytes': 920407, 'sha256': 'd0839de5d09aa1af3a98d049a69a30888218a98facde97a5c03e804568bcf85b'},"exact independently admitted previous actual Web producer")
    n="crates/tria-wasm/src/geometry.rs";x=p["nativeProjection"];b=(r/n).read_bytes();previous=direct(r,base,n);ours=x["ownDesired"].encode();other=x["otherDesired"].encode();append=x["literalAppended"].encode()
    need(M(b)==x["canonical"] and M(previous)==x["base"] and b==direct(r,c,n)==direct(r,head,n)==previous+append and b.count(ours)==b.count(other)==1,"exact canonical combined registration")
    compile=b.replace(other,b"",1);at=b.index(other)
    need(compile[:at]+other+compile[at:]==b and M(compile)==x["compileProjected"],"exact other desired-only compile projection and inverse")
    healthy=compile.replace(ours,b"",1);at2=compile.index(ours)
    need(healthy[:at2]+ours+healthy[at2:]==compile and M(healthy)==x["healthyProjected"],"exact both desired-only healthy projection and inverse")
    need(all(m in healthy for m in (b"mod r95_vertex_attribute_range_controls;",b"mod r95_xyz_import_controls;",b"mod r94_ply_edge_export_tests;",b"mod r93_color_range_tests;")),"both healthy and all older literal modules retained")
    return dict(head=head,tree=tree,**p)
def guard(r):
    q=r/"scripts/verify-r95-vertex-attribute-range.py";g={"__name__":"r95_vertex_attribute_range_guard"};exec(compile(q.read_bytes(),str(q),"exec"),g);return g
def check_tools(r,o,lane):
    checks=(("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")) if lane=="native" else (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"))
    for n,argv,w in checks:
        b,e,c=capture(o,n,argv,r);need(c==0 and not e and (b.startswith(w)if lane=="native"else b==w),"exact pinned actual tool "+n)
