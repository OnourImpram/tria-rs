#!/usr/bin/env python3
"""R90 corrected SDK owner exact normalized source and actual historical joins."""
import argparse,base64,hashlib,json,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
P="scripts/r90-sdk-texture-metadata-corrected/"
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
    dump(out/"manifest.json",dict(scope="R90 corrected actual texture metadata "+lane+" complete or partial",files={n:M(b)for n,b in files(out).items()if n!="manifest.json"}))
def guard(r):
    p=r/"scripts/verify-r90-texture-metadata.py";v=p.read_bytes()
    need(H(v)=="80b1b1efcbcf54363c99619c32184d8977c0a16ef9b63b3ca5a26403f45485b1","exact frozen R90 guard")
    g={"__name__":"r90_corrected_guard"};exec(compile(v,str(p),"exec"),g);return g
def historical(r,pins):
    raw=(r/P/"old-actual.json").read_bytes();need(M(raw)==pins["historicalMap"],"exact independent old actual history map")
    v=load(raw)
    need(v["run"]==52430028003 and v["helper"]=="95bb09de5fedb899f2e64a73682ed707231e07da"and v["tree"]=="a759c33368818ab43eb30d79571332b5d26b06a1"and v["wholeProviderConclusion"]=="failure"and v["scopeConclusions"]=={k:"success"for k in ("native","node","setup","official","tar")}and v["source"]["canonical"]==pins["chain"][-2][0]and v["memberCounts"]==dict(native=55,node=58,setup=21,official=18,tar=1),"exact original whole failure and admitted SDK scopes")
    need(v["independentReceipts"]==dict(native=dict(bytes=46584,sha256="31f49ad61d17d3c2fa716530e1e650381b2c71228572b8593c3627bebff3f61c"),node=dict(bytes=69506,sha256="728d5dab82087921273a028b62d6f71fb814aa7d1a4858425c86a7b52248937d"),official=dict(bytes=21536,sha256="16c45582a45655a01fca9edbbfa0ffe119d8e86e0abb4e0b12a9dae1f91a3cef")),"exact independent old actual source receipts")
    return v
def source(r,pre=False):
    p=load((r/P/"source-pins.json").read_bytes());chain=p["chain"]
    need(len(chain)==5 and chain[1]==["76c710779c18ab2c6422e6368e3d9e380597da2f","01f1acd021a6e6d751300c27456b980d553e7eff"] and chain[-2]==["5337bb2ba821b8ea66cd0ee1fd8272f80459ac28","73d5fac380054c2809fd7327fca0712e61f3ec82"] and chain[-1]==["3701e887bccf1c54a2c3b54ec864ef1f61241652","9ee55b6c62f4e7297ba75f91ece551bf264d0e8d"],"doc V2/normalized V1/preformat/canonical/accepted main chain")
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(git(r,"show","-s","--format=%P",head).decode().strip()==chain[0][0],"exact helper sole normalized parent")
    for i,(c,t)in enumerate(chain):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t,"exact current direct source tree")
        if i+1<len(chain):need(git(r,"show","-s","--format=%P",c).decode().strip()==chain[i+1][0],"exact direct ancestors")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"exact clean normalized native helper")
    for n,v in p["files"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),"literal normalized owner input "+n)
    h=historical(r,p)
    for n,v in h["source"]["fixtures"].items():need(M(direct(r,chain[-2][0],n))==v,"literal immutable canonical old fixture "+n)
    for n,v in h["source"]["retained"].items():need(M(direct(r,chain[-2][0],n))==v,"literal immutable canonical old retained source "+n)
    return p,dict(head=head,tree=tree,chain=chain,files=p["files"],historicalMap=p["historicalMap"])
def admitted_old(r,oldpath,p,lane):
    h=historical(r,p);f=files(oldpath)
    need(len(f)==h["memberCounts"][lane]and {n:M(b)for n,b in f.items()}==h["members"][lane],"all complete exact admitted old raw members "+lane)
    need(load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"}and load(f["summary.json"])==dict(classification="confirmed_guarded_red",lane=lane,failedGuards=[])and load(f["source-pin.json"])==h["source"],"literal original old source and classification "+lane)
    return f,h
def official_old(r,p,g,h):
    original=(r/P/"official-old-raw.json").read_bytes();need(M(original)==p["officialOldRaw"],"exact old official embedded complete raw")
    f={n:base64.b64decode(b,validate=True)for n,b in load(original)["membersBase64"].items()}
    need(len(f)==18 and {n:M(b)for n,b in f.items()}==h["members"]["official"]and load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"}and load(f["source-pin.json"])==h["source"] and load(f["summary.json"])==dict(classification="official_positive_reference",lane="official",failedGuards=[]),"all exact18 actual official original")
    v=g["official"](f["oracle.stdout"],int(f["oracle.exit"]));need(not f["oracle.stderr"]and v==load(f["oracle.receipt.json"])==load(f["official-join.json"])["receipt"] and len(v["reference"]["rows"])==6,"literal original six official positives")
    t=load(f["official-tar.json"]);need(t==load(f["official-join.json"])["tar"]and t["archive"]==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact prior shared official source")
    return dict(allExact=True,actualPriorOfficialScopedSuccess=True,priorWholeProviderFailureRetained=True,actualReference=v,actualTar=t,producer=h["actualPins"]["official"],sharedProducer=h["actualPins"]["tar"],noNewOfficialRuntime=True)
