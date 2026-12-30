#!/usr/bin/env python3
"""Current normalized source and exact archived actual R99 SDK old evidence."""
import argparse, hashlib, json, os, re, subprocess, sys
from pathlib import Path
ROOTDIR="scripts/r99-sdk-hierarchy-corrected"
OLD="a232e404c98605c06f14fa53a438f551a423cea3"
CANON="5134efd9b883f93dea8a60bb6629c37dfccf39ee"
BASE="e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6"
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
def rd(p):return load(p.read_bytes())
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def direct(r,c,n):return git(r,"show",c+":"+n)
def parents(r,c):return [l[7:].decode()for l in git(r,"cat-file","commit",c).split(b"\n\n",1)[0].splitlines()if l.startswith(b"parent ")]
def files(o):
    d={}
    for p in sorted(o.rglob("*")):
        need(not p.is_symlink(),"unsafe evidence member")
        if p.is_file():d[p.relative_to(o).as_posix()]=p.read_bytes()
    need(len(d)==len({n.casefold()for n in d}),"distinct raw paths")
    return d
def capture(o,n,argv,cwd):
    argv=list(map(str,argv));v=subprocess.run(argv,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    for s,b in ((".stdout",v.stdout),(".stderr",v.stderr),(".exit",(str(v.returncode)+"\n").encode())):(o/(n+s)).write_bytes(b)
    dump(o/(n+".command.json"),dict(argv=argv,cwd=str(cwd),exit=v.returncode))
    return v.stdout,v.stderr,v.returncode
def summary(o,lane,error=None):
    dump(o/"summary.json",dict(classification="no_gap_observed"if error is None else"inconclusive",lane=lane,failedGuards=[]if error is None else[str(error)]))
def finalize(o,lane):
    dump(o/"manifest.json",dict(scope="R99 actual current authored hierarchy "+lane+" complete or partial",files={n:M(b)for n,b in files(o).items()if n!="manifest.json"}))
def source(r,pre=False):
    h=r/ROOTDIR;p=rd(h/"source-pins.json");head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(p["bound"]and p["chain"][-2:]==[[CANON,"3c7f7c348218fc70bccb0d522f438f1f5fbedce0"],[BASE,"acf18318eb029c753c62fce635bb7348dee7d4f6"]]and parents(r,head)==[p["chain"][0][0]],"exact sole normalized helper parent")
    for i,(c,t)in enumerate(p["chain"]):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t,"exact source tree")
        if i+1<len(p["chain"]):need(parents(r,c)==[p["chain"][i+1][0]],"exact source ancestry")
    need(parents(r,OLD)==[CANON]and git(r,"rev-parse",OLD+"^{tree}").decode().strip()=="d4c227a924414aba084e4178be423a6706bee7ad","exact original old helper separate sibling")
    normalized=p["chain"][0][0]
    for n,v in p["retainedCurrent"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,normalized,n)==direct(r,head,n),"exact normalized direct source "+n)
    for n,v in p["rootEvidence"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,head,n),"exact root admission/formatter evidence "+n)
    for n,v in p["historicalFiles"].items():
        b=(h/n).read_bytes();need(M(b)==v and b==direct(r,head,ROOTDIR+"/"+n),"exact public original evidence projection "+n)
    for n in ("source-pins.json","prior-r98-main-pins.json"):
        need((h/("old-"+n)).read_bytes()==direct(r,OLD,"scripts/r99-sdk-hierarchy-old/"+n),"literal original historical source or prior pins")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"clean normalized source before actual production")
    else:need(set(git(r,"diff","--name-only","HEAD").decode().splitlines())<=set(p["generated"])and not git(r,"ls-files","--others","--exclude-standard"),"only expected generated tracked mutations")
    return p,dict(head=head,tree=tree,normalized=normalized,normalizedTree=p["chain"][0][1],sourcePins=M((h/"source-pins.json").read_bytes()),rootEvidence=p["rootEvidence"],retainedCurrent=p["retainedCurrent"])
def guard(r):
    b=(r/"scripts/verify-r99-hierarchy-snapshot.py").read_bytes();need(M(b)==dict(bytes=21177,sha256="b0543899055770610295e716bddaf65f4685dc32c4f0c55d0e059aeaced0704b"),"frozen guard exact")
    g={"__name__":"r98_current_guard"};exec(compile(b,"verify-r99-hierarchy-snapshot.py","exec"),g);return g
def receipt_bytes(v):
    return (json.dumps(v,sort_keys=True,indent=2)+"\n").encode()
def historical(r):
    h=rd(r/ROOTDIR/"old-actual.json");c=h["compact"]
    need(h["independent"]==dict(bytes=62193,sha256="28cbc94a047e2a135447d29a88a28b2b35383f87075fd2fef7ca3c4f34c50a2c")and c["allExact"] and c["run"]==52723094718 and c["helper"]==OLD and c["canonical"]==CANON and c["allOldJobsSucceeded"] and c["sharedNodeWholeSuccess"],"exact admitted old SDK native, shared Node and official whole successes")
    raw=(r/"scripts/r99-corrected-root/old-independent-ledger.json").read_bytes();l=load(raw)
    need(M(raw)==dict(bytes=6464,sha256="9d5400b3150f58bdee75b6943714030838641aa1c0d1b8d09bbe3a386f46d43d")and l["accepted"] is True and l["allJobsSuccess"] is True and l["run"]==c["run"]and l["oldHelper"]==dict(commit=OLD,tree=c["helperTree"])and l["canonical"]==dict(commit=CANON,tree=c["canonicalTree"])and l["scopes"]["sdk"]["independent"]==h["independent"]and l["scopes"]["sdk"]["accepted"],"exact root all-old independent ledger")
    p=rd(r/ROOTDIR/"old-source-pins.json")
    need(p["canonical"]==CANON and p["acceptedMain"]==BASE and p["bound"] and len(p["fixtures"])==25 and len(p["retained"])==660 and len(p["currentWebInputs"]["files"])==435,"all old direct fixture/retained scope")
    for n,v in p["fixtures"].items():need(M(direct(r,CANON,n))==v==M(direct(r,OLD,n)),"literal old frozen fixture "+n)
    for n,v in p["retained"].items():need(M(direct(r,BASE,n))==v==M(direct(r,CANON,n))==M(direct(r,OLD,n)),"literal old retained scope "+n)
    return h
def admitted(r,path,h,lane):
    f=files(path);x=h["compact"]["originalArtifacts"][lane]
    need(len(f)==x["members"]and {n:M(b)for n,b in f.items()}==h["members"][lane],"exact every expanded original old member "+lane)
    need(M(f["manifest.json"])==x["manifest"]and load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"}and M(f["summary.json"])==x["summary"],"exact original old manifest and terminal summary "+lane)
    if "source-pin.json"in f:need(M(f["source-pin.json"])==h["compact"]["actualSourcePin"],"literal original actual source pin "+lane)
    return f
PROFILES=[("core",q)for q in ("debug","release")]+[(x,q)for x in ("base","assets")for q in ("debug","release")]
def native_argv(f,q):
    a=["cargo","test","--locked","--manifest-path","crates/tria-scene/Cargo.toml"if f=="core"else"crates/tria-wasm/Cargo.toml","--lib"]
    if f!="core":a+=["--no-default-features"]+(["--features","assets"]if f=="assets"else[])
    if q=="release":a+=["--release"]
    return a+[("scene::r99_hierarchy_"if f=="core"else"graph::r99_hierarchy_"),"--","--show-output","--test-threads=1"]
def old_native(r,f,h,g):
    j=load(f["native-join.json"]);out={};need(j["allExact"]and j["sourceRestored"]and j["actualCoreCompileFailures"]==j["actualCoreHealthy"]==2 and j["actualRawCompileFailures"]==j["actualRawHealthy"]==4 and not f["final-status.txt"],"original old native complete scoped terminal and restoration")
    for lane,q in PROFILES:
        kind="core"if lane=="core"else"raw"
        for phase in ("compile","healthy"):
            n=lane+"-"+q+"-"+phase;b,e,c=f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"])
            v=g["native_compile"](b,e,c,kind)if phase=="compile"else g["native_host"](b,e,c,kind,"red")
            v["exitSha256"]=H(f[n+".exit"]);need(v==load(f[n+".receipt.json"])==j["results"][n]and M(receipt_bytes(v))==h["members"]["native"][n+".receipt.json"],"reparse exact old actual "+n)
            if phase=="healthy":out[lane+"-"+q]=v
    return out
def old_node(r,old,setup,h,g):
    f=admitted(r,old,h,"node");s=admitted(r,setup,h,"setup");q=load(s["prior-fresh-verified.json"]);n=load(f["node-join.json"])
    need(q==h["priorActualPackage"]==load(f["prior-package.json"])and load(s["setup-join.json"])["allExact"]and n["allExact"]and n["installedBeforeAfterExact"]and load(f["installed-before.json"])==load(f["installed-after.json"])==q["priorPackageFiles"],"one actual archived shared compiler setup, exact adopted70, old shared Node whole and owner actual success")
    for name in ("source","installed","source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext"):
        b,e,c=f[name+".stdout"],f[name+".stderr"],int(f[name+".exit"]);need(not e,"literal old stderr")
        v=g["node"](b,c,"red")if name in ("source","installed")else g["types"](b,c,"red")
        need(v==load(f[name+".receipt.json"])==n["results"][name]and M(receipt_bytes(v))==h["members"]["node"][name+".receipt.json"],"exact archived old actual "+name)
    a=load(f["source.receipt.json"]);b=load(f["installed.receipt.json"])
    need(a["witnesses"]==b["witnesses"] and a["controls"]==b["controls"] and H(C(a["witnesses"]))==h["compact"]["actualOldWebEightMarkerRowsSha256"]and H(C(a["controls"]))==h["compact"]["actualOldWebTwoControlsSha256"],"all old raw eight source/installed literal reference")
    return a,f,s
