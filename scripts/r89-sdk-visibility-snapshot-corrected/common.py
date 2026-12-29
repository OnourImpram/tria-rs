#!/usr/bin/env python3
"""R89 corrected owner: exact normalized source and immutable old actual evidence."""
import argparse,base64,hashlib,json,re,subprocess,sys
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
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*x):return subprocess.check_output(["git","-C",str(r),*x])
def direct(r,c,n):return git(r,"show",c+":"+n)
def files(root):
    d={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe raw member "+str(p))
        if p.is_file():d[p.relative_to(root).as_posix()]=p.read_bytes()
    need(len(d)==len({n.casefold()for n in d}),"casefold distinct raw members")
    return d
def capture(out,n,argv,cwd):
    argv=list(map(str,argv));x=subprocess.run(argv,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    b,e,c=x.stdout,x.stderr,x.returncode
    for s,v in ((".stdout",b),(".stderr",e),(".exit",(str(c)+"\n").encode())):(out/(n+s)).write_bytes(v)
    dump(out/(n+".command.json"),dict(argv=argv,cwd=str(cwd),exit=c))
    return b,e,c
def finalize(out,lane):
    dump(out/"manifest.json",dict(scope="R89 corrected actual visibility "+lane+" complete or partial",files={n:M(b)for n,b in files(out).items()if n!="manifest.json"}))
def source(r,pre=False):
    here=r/"scripts/r89-sdk-visibility-snapshot-corrected";p=load((here/"source-pins.json").read_bytes());chain=p["chain"]
    need(len(chain)==6 and chain[-2]==["d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8","a138bd11f7e29c1367d6334f38cf85deaedae2f7"] and chain[-1]==["6ed7ff8397fcfb49ac061867947e83d28545a8fa","44542958b40ee8b7e568b28ce1d5b079bb2ef201"],"exact normalized/preformat/canonical/accepted main")
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(git(r,"show","-s","--format=%P",head).decode().strip()==chain[0][0],"helper sole normalized parent")
    for i,(c,t)in enumerate(chain):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t,"exact direct source tree")
        if i+1<len(chain):need(git(r,"show","-s","--format=%P",c).decode().strip()==chain[i+1][0],"exact direct ancestry")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"exact clean native source")
    for n,v in p["files"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),"exact current owner normalized source "+n)
    need(chain[2]==[p["correctedV1"]["normalizedV1"],p["correctedV1"]["normalizedV1Tree"]] and chain[1]==[p["correctedV2"]["normalizedV2"],p["correctedV2"]["normalizedV2Tree"]] and all(M(direct(r,chain[2][0],n))==v==M(direct(r,chain[1][0],n))for n,v in p["files"].items()),"all33 exact owner normalized V1/V2/V3 bytes unchanged")
    old=historical(r,p)
    for n,v in old["source"]["fixtures"].items():need(M(direct(r,chain[-2][0],n))==v,"old immutable fixture "+n)
    for n,v in old["source"]["retainedInputs"].items():need(M(direct(r,chain[-2][0],n))==v,"old retained source "+n)
    return p,dict(head=head,tree=tree,chain=chain,files=p["files"],oldProof=p["oldProof"])
def guard(r,path):
    p=r/path;g={"__name__":"r89_corrected_guard"};exec(compile(p.read_bytes(),str(p),"exec"),g);return g
def historical(r,p):
    here=r/"scripts/r89-sdk-visibility-snapshot-corrected";raw=(here/"old-actual.json").read_bytes()
    need(M(raw)==p["oldProof"]["historicalMap"],"immutable old actual complete source and member maps")
    m=load(raw)
    need(m["run"]==52404577821 and m["helper"]=="a861301a0fb3d143109fa5d3ec4f92cbc939e6a4"and m["tree"]=="05f0d329b3b661a0cd688f1262d217ed5490f5a7"and m["source"]["canonical"]==p["chain"][-2][0]and m["wholeProviderConclusion"]=="failure"and m["scopedConclusions"]=={n:"success"for n in ("native","node","setup","official","tar")},"truthful original whole failure, independently admitted SDK scopes")
    need(m["independentReceipts"]==dict(native=dict(bytes=64557,sha256="17167b1febb5dfd318d751100171b9f1b91a23ddb89d0642561be29557c3f389"),nodeSetup=dict(bytes=174197,sha256="6839445fcf3e170694a7f85185a4465785450cd7155197cf3c0a685f16df5376"),official=dict(bytes=24720,sha256="bf9f6c14f448c1462df5d1ce06f1f8c8dac5f611d8ea39424a5058dd2ed560f2")),"exact independent old actual receipts")
    need(m["memberCounts"]==dict(native=58,node=58,setup=21,official=14,tar=1),"exact independently admitted old inventories")
    return m
def admitted_old(r,oldpath,p,lane):
    m=historical(r,p);old=files(oldpath)
    need(len(old)==m["memberCounts"][lane] and {n:M(b)for n,b in old.items()}==m["members"][lane],"all exact independently admitted old raw members "+lane)
    need(load(old["manifest.json"])["files"]=={n:M(b)for n,b in old.items()if n!="manifest.json"} and load(old["summary.json"])==dict(classification="confirmed_guarded_red",lane=lane,failedGuards=[]),"literal old raw manifest and summary")
    need(load(old["source-pin.json"])==m["source"],"literal old actual source")
    return old,m
def official_old(r,p,g,m):
    here=r/"scripts/r89-sdk-visibility-snapshot-corrected";d=load((here/"official-old-raw.json").read_bytes())
    old={n:base64.b64decode(b,validate=True)for n,b in d["membersBase64"].items()}
    need(len(old)==14 and {n:M(b)for n,b in old.items()}==m["members"]["official"],"all exact14 actual old official members")
    need(load(old["manifest.json"])["files"]=={n:M(b)for n,b in old.items()if n!="manifest.json"}and load(old["source-pin.json"])==m["source"]and load(old["summary.json"])==dict(classification="official_positive_reference",lane="official",failedGuards=[]),"exact historical official raw")
    rec=g["official"](old["oracle.stdout"],int(old["oracle.exit"]))
    need(not old["oracle.stderr"]and rec==load(old["oracle.receipt.json"])==load(old["official-join.json"])["receipt"] and rec["reference"]["rows"]==m["nativeOldControls"] and len(rec["reference"]["rows"])==11,"all11 actual old positive official and native rows")
    tar=load(old["official-tar.json"]);need(tar==load(old["official-join.json"])["tar"] and tar["archive"]==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"actual shared official source")
    return dict(allExact=True,actualPriorOfficialScopedSuccess=True,priorWholeProviderFailureRetained=True,actualReference=rec,actualTar=tar,producer=m["actualPins"]["official"],sharedProducer=m["actualPins"]["tar"],noNewOfficialRuntime=True)
