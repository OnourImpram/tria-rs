#!/usr/bin/env python3
"""R91 corrected SDK owner exact normalized source and actual historical joins."""
import argparse,base64,hashlib,json,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
P="scripts/r91-sdk-part-bindings-corrected/"
def need(v,m):
    if not v:raise ValueError(m)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*x):return subprocess.check_output(["git","-C",str(r),*x])
def direct(r,c,n):return git(r,"show",c+":"+n)
def files(root):
    d={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe raw member "+str(p))
        if p.is_file():d[p.relative_to(root).as_posix()]=p.read_bytes()
    need(len(d)==len({n.casefold()for n in d}),"distinct regular raw members")
    return d
def capture(out,n,argv,cwd):
    argv=list(map(str,argv));x=subprocess.run(argv,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    for s,v in ((".stdout",x.stdout),(".stderr",x.stderr),(".exit",(str(x.returncode)+"\n").encode())):(out/(n+s)).write_bytes(v)
    dump(out/(n+".command.json"),dict(argv=argv,cwd=str(cwd),exit=x.returncode))
    return x.stdout,x.stderr,x.returncode
def finalize(out,lane):
    dump(out/"manifest.json",dict(scope="R91 corrected actual part bindings "+lane+" complete or partial",files={n:M(b)for n,b in files(out).items()if n!="manifest.json"}))
def guard(r):
    p=r/"scripts/verify-r91-part-bindings.py";v=p.read_bytes()
    need(H(v)=="4afa0e936b5386b3d77e7deae60c5b0558fd8e4344a1b438a0fc627f959b18a6","exact frozen R91 guard")
    g={"__name__":"r91_corrected_guard"};exec(compile(v,str(p),"exec"),g);return g
def historical(r,pins):
    raw=(r/P/"old-actual.json").read_bytes()
    need(M(raw)==pins["historicalMap"]==dict(bytes=136493,sha256="d65e876a018e8f300a03978ae4cc68c161d526790a98000cbb88d6c0cfbc56ef"),"exact independently admitted old SDK actual receipt")
    v=load(raw)
    need(v["allExact"] and v["run"]==52452975914 and v["helper"]=="67bdbee1b16b13e76da2ea9a3a717171727bb6de"and v["helperTree"]=="fcc93d357c44ec9d3c31e7750c0f2530857bb063"and v["canonical"]==pins["chain"][-2][0]and v["scopedTerminalSuccess"]and v["wholeProviderSuccessNotClaimed"]and v["otherScopeFailuresNotAdmitted"],"original whole failure retained, exact scoped SDK actual admissions")
    need({k:x["crc"]for k,x in v["actual"].items()}==dict(native=55,node=58,setup=21,official=18,tar=1)and all(x["origin"]["conclusion"]=="success"for x in v["actual"].values()),"all original actual scope conclusions and raw counts")
    return v
def source(r,pre=False):
    p=load((r/P/"source-pins.json").read_bytes());chain=p["chain"]
    need(len(chain)==4 and chain[-2]==["dee476c85ab76c98053fdf0529093257949a8a63","e01d3a1850afb16f3da15b0e9f7fc6e1f38e4361"]and chain[-1]==["eee52470ff5aa435c6b93271e918ae0a86987125","81e16a1d91f1b251d0292625295209d85ab0b5db"],"normalized/preformat/canonical/accepted main chain")
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(git(r,"show","-s","--format=%P",head).decode().strip()==chain[0][0],"exact helper sole normalized parent")
    for i,(c,t) in enumerate(chain):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t,"exact direct source tree")
        if i+1<len(chain):need(git(r,"show","-s","--format=%P",c).decode().strip()==chain[i+1][0],"exact direct ancestors")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"exact clean normalized native helper")
    for n,v in p["files"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),"literal normalized owner source "+n)
    h=historical(r,p)
    for n,v in h["sourcePin"]["fixtures"].items():need(M(direct(r,chain[-2][0],n))==v,"literal immutable canonical old fixture "+n)
    for n,v in h["sourcePin"]["retained"].items():need(M(direct(r,chain[-2][0],n))==v,"literal immutable canonical old retained source "+n)
    return p,dict(head=head,tree=tree,chain=chain,files=p["files"],historicalMap=p["historicalMap"])
def admitted_old(r,oldpath,p,lane):
    h=historical(r,p);f=files(oldpath);a=h["actual"][lane]
    need(len(f)==a["crc"] and {n:M(b)for n,b in f.items()}==a["members"],"all exact admitted old raw members "+lane)
    want="no_gap_observed"if lane=="setup"else"confirmed_guarded_red"
    need(load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"}and load(f["summary.json"])==dict(classification=want,lane=lane,failedGuards=[])and load(f["source-pin.json"])==h["sourcePin"],"literal original source and classification "+lane)
    return f,h
def official_old(r,p,g,h):
    original=(r/P/"official-old-raw.json").read_bytes();need(M(original)==p["officialOldRaw"],"exact original old official complete raw")
    f={n:base64.b64decode(b,validate=True)for n,b in load(original)["membersBase64"].items()};a=h["actual"]["official"]
    need(len(f)==18 and {n:M(b)for n,b in f.items()}==a["members"]and load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"}and load(f["source-pin.json"])==h["sourcePin"] and load(f["summary.json"])==dict(classification="official_positive_reference",lane="official",failedGuards=[]),"all18 literal actual old official members")
    v=g["official"](f["oracle.stdout"],int(f["oracle.exit"]));need(not f["oracle.stderr"]and v==load(f["oracle.receipt.json"])==load(f["official-join.json"])["receipt"]==a["receipt"] and len(v["reference"]["rows"])==3,"literal original three actual official positives")
    t=load(f["official-tar.json"]);need(t==a["tar"]==load(f["official-join.json"])["tar"]and t["archive"]==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact prior shared official source")
    return dict(allExact=True,actualPriorOfficialScopedSuccess=True,priorWholeProviderFailureRetained=True,actualReference=v,actualTar=t,producer=a["origin"],sharedProducer=h["actual"]["tar"]["origin"],noNewOfficialRuntime=True)
