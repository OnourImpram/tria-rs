#!/usr/bin/env python3
"""R95 corrected SDK current owner, retain all actual original native and official, V1 refusal and V2 strict continuation."""
import argparse,base64,hashlib,json,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
P="scripts/r95-sdk-vertex-attribute-range-corrected/"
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
def finalize(o,lane):dump(o/"manifest.json",dict(scope="R95 corrected actual vertex attribute range "+lane+" complete or partial",files={n:M(b)for n,b in files(o).items()if n!="manifest.json"}))
def guard(r):
    p=r/"scripts/verify-r95-vertex-attribute-range.py";b=p.read_bytes();need(H(b)=="fb23bafd998fc3a00dd2d1a5bd397c872b9a966376b0024d401e96e41aef821c","exact frozen R95 guard")
    g={"__name__":"r95_corrected_guard"};exec(compile(b,str(p),"exec"),g);return g

BASE=["0731e1a952ef822f22d5fb06f9b22034133d00d1","fba0c244d55cec7f75e333a726ad1a1f27dfd27b"]
V1=["e0ac98b310f71cc1a9965a564c9c57d208a52043","fbc1d1b15370dd1ee43030f994654a14009f5b40"]
V2=["7d15aded588f780d98c9562ab13826fd7a444203","c26c92f4cf0bc4837676e65caf8d18ca364766fb"]
V3=["d1d0e15deef285e73ecb1634e075e166db0b77f2","b51b12e7bb92079ed8352d8c01a7ec896a3c7f57"]
T="r95-vertex-attribute-range.types.ts"
def historical(r,p):
    b=(r/P/"old-actual.json").read_bytes();need(M(b)==p["historicalMap"]==dict(bytes=33520,sha256="8b0a86d1a7705279761378e3e55371aff415be4081bca6f183c4c45197c4a61e"),"exact all admitted old scope map")
    h=load(b)
    need(all(h[k]for k in ("allExact","oldV1WholeFailureRetained","oldV2ActualWholeSuccess","oldV1SdkNativeOfficialScopedSuccess","oldV1SdkSourceInstalledTwoSixActual","oldV1FirstBundlerActualRefusalRetained","oldV2ThreeMissingStrictActual")) and h["oldV1Independent"]==dict(bytes=7331252,sha256="26598e2e509b2d67e8186f5085f6d51e371ab747897b0e3428c41e9bb187d039") and h["oldV2Independent"]==dict(bytes=56812,sha256="16886919d2311dcd3f701a0defcd33567ef8b01c58037d73c6884744e69f6293"),"exact independent actual native/official/source/installed and continuation")
    keys=("oldV1Native","oldV1Node","oldV1Setup","oldV1Official","oldV2Node","oldV2Setup")
    need([h[k]["memberCount"]for k in keys]==[56,37,21,18,43,21]and [h[k]["providerConclusion"]for k in keys]==["success","failure","failure","success","success","success"]and [h[k]["run"]for k in keys]==[52577234163]*4+[52580461044]*2,"actual originals, preserve whole shared failure")
    return h
def source(r,pre=False):
    p=load((r/P/"source-pins.json").read_bytes());chain=p["chain"]
    need(len(chain)==6 and chain[-4:]==[V3,V2,V1,BASE],"exact normalized/preformat/V3/V2/V1/accepted main chain")
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(parents(git(r,"cat-file","commit",head))==[chain[0][0]],"sole helper normalized parent")
    for i,(c,t) in enumerate(chain):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t,"exact direct ancestor tree")
        if i+1<len(chain):need(parents(git(r,"cat-file","commit",c))==[chain[i+1][0]],"exact direct ancestry")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"exact clean normalized native")
    for n,v in p["files"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),"exact normalized SDK source "+n)
    h=historical(r,p)
    b=(r/P/"old-v1-source-pins.json").read_bytes();need(M(b)==p["oldSourceMap"]==dict(bytes=72073,sha256="62d64199ec8789b9cda79cb00ced47ffc02f5f6305f0eedc9c8c2f42b504a117"),"exact original V1 exported source pin bytes")
    old=load(b);need(old["canonical"]==V1[0]and old["canonicalTree"]==V1[1]and len(old["retained"])==423 and len(old["fixtures"])==9 and not(set(old["retained"])&set(old["fixtures"])),"old complete 432 scoped originals")
    for n,v in {**old["retained"],**old["fixtures"]}.items():
        need(all(M(direct(r,c,n))==v for c in (V1[0],V2[0],V3[0])),"original SDK exact 432 source carry to V3 "+n)
    for n,v in old["fixtures"].items():need(M(direct(r,V3[0],n))==v,"canonical frozen fixture "+n)
    return p,dict(head=head,tree=tree,chain=chain,files=p["files"],canonicalFixtures=old["fixtures"],historicalMap=p["historicalMap"],oldSourceMap=p["oldSourceMap"],all432V1V2V3SourceLiteral=True,formatter=p["formatter"])
def admitted_old(r,oldpath,p,lane):
    h=historical(r,p);a=h[lane];f=files(oldpath)
    need(len(f)==a["memberCount"] and {n:M(b)for n,b in f.items()}==a["members"],"exact all admitted original expanded members "+lane)
    need(load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"} and load(f["summary.json"])==a["summary"],"exact archive raw manifest/summary "+lane)
    return f,h
def official_old(r,p,g,h,current_tar=None):
    b=(r/P/"official-old-raw.json").read_bytes();need(M(b)==p["officialOldRaw"]==dict(bytes=116690,sha256="ac524bde413cfbe08a32f1656edaaef4e3a70d0822e85031763c3b2152b6b652"),"exact archived official raw map")
    f={n:base64.b64decode(x,validate=True)for n,x in load(b)["membersBase64"].items()};a=h["oldV1Official"]
    need(len(f)==18 and {n:M(b)for n,b in f.items()}==a["members"] and load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"}and load(f["summary.json"])==a["summary"],"all18 exact original prior reference")
    q=g["official"](f["oracle.stdout"],int(f["oracle.exit"]));t=load(f["official-tar.json"])
    need(not f["oracle.stderr"]and q==load(f["oracle.receipt.json"])==load(f["official-join.json"])["receipt"]and len(q["reference"]["rows"])==6 and t["archive"]==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"six genuine old official positives")
    if current_tar is not None:need(g["verify_tar"](current_tar.read_bytes())==t,"same current shared prior r188 immutable source, no rerun")
    return dict(allExact=True,priorOfficialScopedSuccess=True,actualReference=q,actualTar=t,priorOrigin={k:a[k]for k in ("run","job","artifactId","original","log","providerConclusion")},currentSharedSourceExact=current_tar is not None,noNewOfficialRuntime=True)

def absent_types(r,b,e,c,display):
    # Deliberately scoped helper-only recognition, not frozen test or guard edits.
    # The actual first Bundler source mode emitted TS2551 with this sole suggestion.
    need(c==2 and not e,"actual strict missing method exit and no unrelated stderr")
    want=[f"{display}({line},{col}): error TS2551: Property 'readAttributeRange' does not exist on type 'Geometries'. Did you mean 'readAttributes'?"for line,col in ((4,38),(5,40))]
    need(b==("\n".join(want)+"\n").encode(),"exact sole two missing-method TS2551 suggestions")
    src=(r/"packages/tria-web/test"/T).read_text().splitlines()
    need(all(src[line-1].count("readAttributeRange")==1 and src[line-1].index("readAttributeRange")+1==col for line,col in ((4,38),(5,40))),"literal frozen positive method spans")
    return dict(classification="confirmed_guarded_red",rc=2,diagnostics=[dict(line=line,column=col,code="TS2551",method="readAttributeRange",suggestion="readAttributes")for line,col in ((4,38),(5,40))],literalDiagnostics=want,stdout=M(b),stderr=M(e))
