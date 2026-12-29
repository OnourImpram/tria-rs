#!/usr/bin/env python3
"""R92 corrected SDK owner exact normalized source and actual historical joins."""
import argparse,base64,hashlib,json,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
P="scripts/r92-sdk-part-replacement-corrected/"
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
    dump(out/"manifest.json",dict(scope="R92 corrected actual part replacement "+lane+" complete or partial",files={n:M(b)for n,b in files(out).items()if n!="manifest.json"}))
def guard(r):
    p=r/"scripts/verify-r92-part-replacement.py";v=p.read_bytes()
    need(H(v)=="393dd99ebc8d246bc62bf6892650338f037ba8649841b3d6636866c8b5dff27c","exact frozen R92 guard")
    g={"__name__":"r92_corrected_guard"};exec(compile(v,str(p),"exec"),g);return g
def historical(r,pins):
    raw=(r/P/"old-actual.json").read_bytes();vraw=(r/P/"old-v2-carryforward-actual.json").read_bytes();cr=(r/P/"sdk-v1-carryforward.json").read_bytes()
    need(M(raw)==pins["historicalMap"]==dict(bytes=97323,sha256="98c1dbf5cd89cc5dfc46314526a0ff6e04519e63768c164ffd5b21cc44ad604c")and M(vraw)==pins["historicalV2"]==dict(bytes=281027,sha256="6d915d61450c1985228114ffd9ee9cd646b7ea722ae5620403b6d9f1f8025bfd"),"exact independently admitted original V1 and V2 carryforward actual")
    h=load(raw);v=load(vraw);n=h["priorNodeOfficial"]
    need(h["allExact"]and h["run"]==52476437054 and h["canonical"]=="6fa18a528349902be0112bae40bcda8cfa517d0a"and h["wholeSharedNodeFailureRetained"]and h["allFourNativeOldMissingAndHealthyExact"]and h["allFourNodeTypesMissingExact"]and h["allSourceInstalledTwoHealthySixAbsentExact"]and h["actualOfficialThreePositiveOnly"],"exact admitted scoped V1 SDK original despite shared failure")
    need(v["allExact"]and v["run"]==52478970109 and v["currentCanonical"]==pins["chain"][-2][0]=="d6c2759fecc70320cc7bdc379a10a1a08e05f797"and v["priorSDKActual"]==M(raw)and v["carryforwardCompatibility"]==M(cr)==pins["carryforward"] and v["allV1SDKScopedNativeNodeStrictOfficialCarriedWithoutRuntime"]and v["actualV1WholeSharedFailureRetained"]and not any(v[k]for k in ("newSDKNative","newSDKNode","newSDKOfficial","newSDKPack","newSDKStrict","newSDKWebBuild")),"actual V2 old source-only carryforward and no repeated SDK runtime")
    cf=load(cr);need(cf["allExact"]and len(n["source"]["fixtures"])==7 and len(n["source"]["retained"])==34,"exact seven owner fixture and 34 retained source pins")
    need(h["nativeActualHosted"]["ownScopedSuccess"] and n["actualHostedNode"]["ownScopedSuccess"]and n["actualHostedNode"]["wholeConclusion"]=="failure"and n["actualHostedOfficial"]["wholeConclusion"]=="success","original scoped actual terminal provenance")
    actual={
      "native":dict(crc=56,members=h["nativeRawMembers"],origin=h["nativeOrigin"],results=h["nativeResults"]),
      "node":dict(crc=58,members=n["allOriginalMembers"]["node"],origin=n["origin"]["node"],results=n["actualNodeResults"],fixtureAdaptation=n["fixtureAdaptation"],oldControls=n["actualNodeResults"]["source"]["controls"]),
      "setup":dict(crc=21,members=n["allOriginalMembers"]["setup"],origin=n["origin"]["setup"]),
      "official":dict(crc=18,members=n["allOriginalMembers"]["official"],origin=n["origin"]["official"],receipt=n["official"],tar=n["officialTar"]),
      "tar":dict(crc=1,members=n["allOriginalMembers"]["source"],origin=n["origin"]["source"])}
    need(all(len(x["members"])==x["crc"]for x in actual.values()),"exact all original raw inventory")
    return dict(actual=actual,sourcePin=n["source"],prior=n["priorActual"],carryforward=v["carryforward"])
def source(r,pre=False):
    p=load((r/P/"source-pins.json").read_bytes());chain=p["chain"]
    need(len(chain)==4 and chain[-2]==["d6c2759fecc70320cc7bdc379a10a1a08e05f797","0b739c16001e50cd5afcc187ed6bfce886ecacb8"]and chain[-1]==["c7e8fea3f25f7da723e5d6bace0705e51477e938","c183a6b1cc7fc305577f00715cd0dd7b9eea922c"],"normalized/preformat/canonical/accepted main chain")
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(git(r,"show","-s","--format=%P",head).decode().strip()==chain[0][0],"exact helper sole normalized parent")
    for i,(c,t) in enumerate(chain):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t,"exact direct source tree")
        if i+1<len(chain):need(git(r,"show","-s","--format=%P",c).decode().strip()==chain[i+1][0],"exact direct ancestors")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"exact clean normalized native helper")
    for n,v in p["files"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),"literal normalized owner source "+n)
    h=historical(r,p);cf=load((r/P/"sdk-v1-carryforward.json").read_bytes());oldc="6fa18a528349902be0112bae40bcda8cfa517d0a";canon=chain[-2][0]
    need(git(r,"rev-parse",oldc+"^{tree}").decode().strip()=="5efb9162115d33554ab0dbb077ab8cc842a6c008"and git(r,"show","-s","--format=%P",oldc).decode().strip()==chain[-1][0],"exact original V1 sibling and accepted main")
    need(cf["allSDK7FixtureAnd34RetainedExact"]and cf["reciprocalProjectionExact"]and cf["webInputsLiteralV1V2"]and cf["webInputsCount"]==len(cf["webInputs"]["files"])==375 and cf["webInputs"]["sha256"]=="8a5a700d212318e2ae5b89d23a6b5466126eb93201ad7856bc79ed22e8318a2f"and all(H(direct(r,oldc,n))==H(direct(r,canon,n))==v for n,v in cf["webInputs"]["files"].items()),"literal all375 original V1/V2 compiler input closure and reciprocal projection")
    need(cf["ownFixtures"]==h["sourcePin"]["fixtures"]and cf["retainedSources"]==h["sourcePin"]["retained"] and all(M(direct(r,oldc,n))==v for n,v in {**cf["ownFixtures"],**cf["retainedSources"]}.items()),"direct original V1 owner fixture and retained pins")
    for n,v in h["sourcePin"]["fixtures"].items():need(M(direct(r,chain[-2][0],n))==v,"literal immutable canonical old fixture "+n)
    for n,v in h["sourcePin"]["retained"].items():need(M(direct(r,chain[-2][0],n))==v,"literal immutable canonical old retained source "+n)
    return p,dict(head=head,tree=tree,chain=chain,files=p["files"],historicalMap=p["historicalMap"],historicalV2=p["historicalV2"],carryforward=p["carryforward"])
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
