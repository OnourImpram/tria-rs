#!/usr/bin/env python3
"""R94 corrected SDK current owner, exact V1 failure and V2 old scope."""
import argparse,base64,hashlib,json,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
P="scripts/r94-sdk-texture-material-uses-corrected/"
def need(v,m):
    if not v:raise ValueError(m)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*args):return subprocess.check_output(["git","-C",str(r),*args])
def direct(r,c,n):return git(r,"show",c+":"+n)
def parents(b):return [x[7:].decode()for x in b.split(b"\n\n",1)[0].splitlines()if x.startswith(b"parent ")]
def files(root):
    d={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe raw member "+str(p))
        if p.is_file():d[p.relative_to(root).as_posix()]=p.read_bytes()
    need(len(d)==len({n.casefold()for n in d}),"distinct raw records")
    return d
def capture(o,n,argv,cwd):
    argv=list(map(str,argv));q=subprocess.run(argv,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    for x,b in ((".stdout",q.stdout),(".stderr",q.stderr),(".exit",(str(q.returncode)+"\n").encode())):(o/(n+x)).write_bytes(b)
    dump(o/(n+".command.json"),dict(argv=argv,cwd=str(cwd),exit=q.returncode));return q.stdout,q.stderr,q.returncode
def finalize(o,lane):dump(o/"manifest.json",dict(scope="R94 corrected actual texture material-use "+lane+" complete or partial",files={n:M(b)for n,b in files(o).items()if n!="manifest.json"}))
def guard(r):
    p=r/"scripts/verify-r94-texture-material-uses.py";b=p.read_bytes();need(H(b)=="47affe8e382ca5aedef8741907ce979b16b71ead2727c83989b7c1d8c33aa309","exact frozen R94 guard")
    g={"__name__":"r94_corrected_guard"};exec(compile(b,str(p),"exec"),g);return g
def historical(r,p):
    b=(r/P/"old-actual.json").read_bytes();need(M(b)==p["historicalMap"]==dict(bytes=87671,sha256="1b8fdff34225fa76aa7de786b0b65c069da14879ff5954a3caaad914aa6c7b60"),"exact admitted old V1/V2 historical map")
    h=load(b)
    need(h["allExact"] and h["oldV1WholeFailureRetained"] and h["oldV1NativeNodeFailureRetained"] and h["oldV2ActualWholeSuccess"] and h["oldV1Run"]==52535583091 and h["oldV2Run"]==52538755939 and h["oldNativeIndependent"]==dict(bytes=364321,sha256="05103075831f440e2a271873d8ef55711b90b05ff2fd8df0010bcdbe7c61a055")and h["oldNodeIndependent"]==dict(bytes=400637,sha256="da55a3a81af7109a72e3d6192b8dded9b2971ed8c214d7bcd0e2d0b8643e8875"),"exact separately admitted original failed V1 and completed V2")
    need([h[k]["memberCount"]for k in ("oldV1Node","oldV2Node","oldV2Setup","oldV2Native","oldV1Official")]==[26,59,21,56,18]and h["oldV2Native"]["providerLog"]["conclusion"]==h["oldV2NodeLog"]["conclusion"]==h["priorOfficialLog"]["conclusion"]=="success","actual exact old own scope terminal identities")
    return h
def source(r,pre=False):
    p=load((r/P/"source-pins.json").read_bytes());chain=p["chain"]
    need(len(chain)==7 and chain[-5:]==[["e00163c1a66841b53da345f77080dd4bcaa7f4b2","11523de2f607d22a468859e495087d206b6a9c2e"],["0552894606e4dd8cc866a47a5c5e21cd0e2738ab","59cc6a500eb202373ddf4483c1d78708afc41c65"],["47822bead80a53b0fcc87c689fd6da8e2aef0507","007f6346ba5d4c6b2ab2ddf7257ea3159bd61ff2"],["d3a90af81661d5ac10ca9b97020cd17813b21905","2d1863b594547b0ccc7e087f597107ce52704a9c"],["3b525c95b7b272b73f0997abf4ec4d05ad6b2012","cf855da086c16c0bd4e1155e61cb7d9a460918e1"]],"exact normalized/preformat/V2/V1/accepted main")
    need(chain[:2]==[["aa3764b2e4edfe97101aaeddc032ad12443b7c0e","4ededecd8fa3e056465ec9056ee8e883754f4792"],["9fb36aa71b0a03410a38946e3b7bee393108e24b","dfed21349c95e31ea68528a1f3d76462adb663b0"]],"exact final comment child of raw PLY fixture-only child")
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(parents(git(r,"cat-file","commit",head))==[chain[0][0]],"sole helper normalized parent")
    for i,(c,t)in enumerate(chain):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t,"exact direct ancestor tree")
        if i+1<len(chain):need(parents(git(r,"cat-file","commit",c))==[chain[i+1][0]],"exact direct ancestry")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"exact clean normalized native")
    for n,v in p["files"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),"exact normalized current SDK source "+n)
    h=historical(r,p)
    for n,v in p["canonicalFixtures"].items():need(M(direct(r,chain[-3][0],n))==v,"exact V2 frozen fixture "+n)
    for n,v in p["canonicalV2OnlyChanges"].items():need(M(direct(r,chain[-3][0],n))==v["after"] and M(direct(r,chain[-2][0],n))==v["before"],"exact V1 and V2 repair pin "+n)
    return p,dict(head=head,tree=tree,chain=chain,files=p["files"],canonicalFixtures=p["canonicalFixtures"],historicalMap=p["historicalMap"],formatter=p["formatter"],v2Repairs=p["v2Repairs"])
def admitted_old(r,oldpath,p,lane):
    h=historical(r,p);a=h[lane];f=files(oldpath)
    need(len(f)==a["memberCount"]and {n:M(b)for n,b in f.items()}==a["members"],"exact all admitted original expanded members "+lane)
    need(load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"}and M(f["manifest.json"])==a["manifest"]and M(f["source-pin.json"])==a["sourcePin"]and load(f["summary.json"])==a["summary"],"exact archived actual source/manifest/classification "+lane)
    return f,h
def official_old(r,p,g,h,current_tar=None):
    b=(r/P/"official-old-raw.json").read_bytes();need(M(b)==p["officialOldRaw"]==dict(bytes=112254,sha256="e3d1e498696202af12ecfb4d8336ceee48a61d190e973f52d5a7847cf1ffe8e3"),"exact prior official raw map")
    f={n:base64.b64decode(x,validate=True)for n,x in load(b)["membersBase64"].items()};a=h["oldV1Official"]
    need(len(f)==18 and {n:M(b)for n,b in f.items()}==a["members"]and load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"}and M(f["source-pin.json"])==a["sourcePin"]and load(f["summary.json"])==a["summary"],"all18 exact positive-only original official raw")
    q=g["official"](f["oracle.stdout"],int(f["oracle.exit"]));t=load(f["official-tar.json"])
    need(not f["oracle.stderr"]and q==load(f["oracle.receipt.json"])==a["officialReceipt"]==load(f["official-join.json"])["receipt"]and len(q["reference"]["rows"])==5 and t["archive"]==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"actual prior five reference-only positives")
    if current_tar is not None:need(g["verify_tar"](current_tar.read_bytes())==t,"same genuine current shared r188 source; no rerun reference")
    return dict(allExact=True,actualPriorOfficialScopedSuccess=True,oldV1WholeFailureRetained=True,actualReference=q,actualTar=t,priorProducer=h["priorOfficialLog"],currentSharedSourceExact=current_tar is not None,noNewOfficialRuntime=True)
