#!/usr/bin/env bash
set -euo pipefail
export GIT_NO_LAZY_FETCH=1 GIT_OPTIONAL_LOCKS=0 PYTHONDONTWRITEBYTECODE=1
python3 -B - <<'PY'
import hashlib,json,os,re,subprocess,sys
from pathlib import Path,PurePosixPath
R=Path.cwd().resolve()
O="scripts/r99-corrected-web-v2-root"
P=O+"/helper-pins.sha256"
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda v:json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def need(v,m):
    if not v:raise ValueError(m)
def safe(n):
    q=PurePosixPath(n);need(q.as_posix()==n and not q.is_absolute()and all(x not in ("",".","..")for x in n.split("/"))and chr(92)not in n,"unsafe source path")
    return n
def file(n):
    p=R/safe(n);need(p.is_file()and not p.is_symlink()and p.resolve()==p,"regular source "+n);return p.read_bytes()
def load(b):
    def uniq(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=uniq,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def git(*a):return subprocess.check_output(["git","-C",str(R),*a])
def direct(c,n):return git("show",c+":"+safe(n))
def diff(b,a):
    f=git("diff","--name-status","--no-renames","-z",b,a).decode().split("\0")
    need(f[-1]=="" and len(f)%2==1,"complete literal diff status")
    out={n:s for s,n in zip(f[:-1:2],f[1:-1:2])}
    need(len(out)==(len(f)-1)//2,"unique diff paths");return out
def identity(c,t,parents=None,rawhash=None):
    raw=git("cat-file","commit",c);head=raw.split(b"\n\n",1)[0].splitlines()
    need(hashlib.sha1(b"commit "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==c and head[0]==("tree "+t).encode(),"exact raw commit/tree "+c)
    if parents is not None:need([x[7:].decode()for x in head if x.startswith(b"parent ")]==parents,"exact ordered parents "+c)
    if rawhash is not None:need(H(raw)==rawhash,"exact raw commit SHA256 "+c)
def rows(raw):
    s=raw.decode().splitlines();out={}
    for line in s:
        a,n=line.split("  ",1);safe(n);need(re.fullmatch(r"[0-9a-f]{64}",a) and n not in out,"exact manifest row");out[n]=a
    need(len(out)==len({n.casefold()for n in out}),"unique case-safe manifest")
    return out
def scope(d,keys,h):
    out={}
    for n in keys:
        b=direct(nrm,n)
        need(b==direct(eff,n)==direct(head,n)==file(n),"exact source-only carry "+n)
        out[n]=M(b)
    need(dict(count=len(out),sha256=H(C(out)))==h,"complete conservative source carry")
pins=load(file(O+"/source-pins.json"));need(pins["schema"]=="r99-corrected-web-v2-root-source-pins-v1"and pins["bound"]is True,"final bound root source only")
head,tree=git("rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
need(head==os.environ["GITHUB_SHA"],"provider supplied exact checkout")
e=pins["effective"];eff=e["commit"];n=pins["normalized"];nrm=n["commit"];pre=pins["preformat"];can=pins["canonical"];base=pins["acceptedMain"];old=pins["originalOld"];original=pins["originalCorrected"];v1=original["commit"]
identity(head,tree,[eff]);identity(eff,e["tree"],[nrm],e["rawCommitSha256"]);identity(nrm,n["tree"],[pre["commit"]]);identity(pre["commit"],pre["tree"],[can["commit"]]);identity(can["commit"],can["tree"],[base["commit"]]);identity(base["commit"],base["tree"]);identity(old["commit"],old["tree"],[can["commit"]]);identity(v1,original["tree"],[nrm])
ds=pins["delta"];need(diff(nrm,eff)=={n:v["status"]for n,v in ds.items()}=={"packages/tria-web/src/engine.ts":"M","packages/tria-web/test/r99-hierarchy-translation-consistency.test.mjs":"A"},"exact two effective Web-only paths")
for n,v in ds.items():
    b=direct(eff,n)
    need(M(b)==v["after"]and b==direct(head,n)==file(n)and git("rev-parse",eff+":"+n).decode().strip()==v["afterBlob"],"exact reviewed current delta "+n)
    if v["status"]=="M":need(M(direct(nrm,n))==v["before"]and git("rev-parse",nrm+":"+n).decode().strip()==v["beforeBlob"],"exact reviewed old engine")
# Original helper and old-scope admission remain immutable history, never a current whole pass.
original_manifest=direct(v1,"scripts/r99-corrected-root/helper-pins.sha256")
need(M(original_manifest)==original["helperManifest"]and len(rows(original_manifest))==72 and M(direct(v1,".github/workflows/ci.yml"))==original["workflow"] and M(direct(v1,"scripts/r99-corrected-root/old-independent-ledger.json"))==original["oldAdmission"],"literal original corrected helper proof history")
need(all(H(direct(v1,n))==h for n,h in rows(original_manifest).items()),"all72 original direct helper file pins")
a=direct(v1,"scripts/r99-corrected-root/old-independent-ledger.json")
need(load(a)["accepted"] is True and load(a)["allJobsSuccess"] is True,"original old baseline actually admitted")
ledger=file(O+"/original-successful-scopes.json")
need(M(ledger)==pins["successfulScopes"],"exact separately root-admitted original six plus targeted native asset actual ledger")
l=load(ledger);need(l["schema"]=="tria-r99-corrected-successful-scopes-v1"and l["effective"]==dict(commit=eff,tree=e["tree"],parent=nrm)and l["original"]==dict(run=52731904390,commit=v1,tree=original["tree"],conclusion="failure",successJobs=6,failedJobs=2),"exact original overall failure and distinct current effective source")
def pin(v):return type(v["bytes"])is int and v["bytes"]>0 and re.fullmatch(r"[0-9a-f]{64}",v["sha256"])
def actual(v):return type(v["job"])is int and v["job"]>0 and type(v["artifact"]["id"])is int and v["artifact"]["id"]>0 and pin(v["artifact"])and pin(v["log"])and pin(v["independent"])
av=l["nativeAssetV2"];need(av["conclusion"]=="success"and type(av["run"])is int and av["run"]==52734023597 and actual(av)and pin(av["peer"]),"targeted native asset actual independent and peer admission")
identity(av["commit"],av["tree"],[v1]);need(av["projection"]==pins["closureProjections"]["assetNativeNonWeb"],"exact original and targeted native asset non-Web source carry")
sc=l["scopes"];need(set(sc)=={"cpu","gpu","physics","sdkNative","studio","officialSource"}and all(actual(v)for v in sc.values())and len({v["job"]for v in sc.values()})==6 and len({v["artifact"]["id"]for v in sc.values()})==6,"six distinct original successful actual scoped receipts")
for k,pk in (("cpu","cpu"),("gpu","gpu"),("physics","physics"),("sdkNative","sdkNativeNonWeb"),("studio","studioCompilerAndOwner")):
    need(sc[k]["projection"]==pins["closureProjections"][pk],"exact original native or Studio scoped carry ledger "+k)
need(M(file("scripts/r99-fresh-web-v2-host/original-v1.json"))==pins["originalWebMap"],"exact original failed shared Web archive evidence")
# Root helper manifest independently binds every new regular file and CI only.
manifest=file(P);want=os.environ["TRIA_R99_CORRECTED_WEB_V2_HELPER_MAP_SHA"]
need(re.fullmatch(r"[0-9a-f]{64}",want)and H(manifest)==want,"exact root helper manifest pin")
m=rows(manifest)
changes=diff(eff,head)
need(P not in m and ".github/workflows/ci.yml"not in m and changes=={**{n:"A"for n in m},P:"A",".github/workflows/ci.yml":"M"} and all(n.startswith("scripts/r99-")for n in m),"only new scoped helper files, manifest and one isolated CI change")
need(all(H(file(n))==h and direct(head,n)==file(n)for n,h in m.items()) and file(P)==direct(head,P),"all helper tracked bytes exact")
historic=set(git("ls-tree","-r","--name-only","-z",v1).decode().split("\0"))-{""}
need(all(file(n)==direct(v1,n)for n in set(m)&historic),"all copied original V1 helper paths literal; new adapters separate")
need(not git("status","--porcelain","--untracked-files=all"),"complete clean source before setup")
# Direct original native scopes; explicitly exclude changed authored Web rows only in mixed owner maps.
def q(n):return load(direct(v1,n))
cpu={n for n in rows(direct(v1,"scripts/r99-local-light-list-corrected/normalized-source.sha256"))}
physics={v["path"]for v in q("scripts/r99-closest-surface-pruning-corrected/source-pins.json")["normalizedRows"]}
gpu=set(q("scripts/r99-gpu-vertex-displacement-corrected/source-pins.json"))
sdk=q("scripts/r99-sdk-hierarchy-corrected/source-pins.json")["retainedCurrent"];asset=q("scripts/r99-static-branch-glb-corrected/source-pins.json")["current"]
studio=q("scripts/r99-studio-textured-gltf-trio-corrected-host/source-pins.json")
need(len(sdk)==713 and len(asset)==1197 and "packages/tria-web/src/engine.ts"in sdk and "packages/tria-web/src/engine.ts"in asset,"mixed native/Web maps not claimed fully unchanged")
s={"cpu":cpu,"physics":physics,"gpu":gpu,"sdkNativeNonWeb":{n for n in sdk if not n.startswith("packages/tria-web/")},"assetNativeNonWeb":{n for n in asset if not n.startswith("packages/tria-web/")},"studioCompilerAndOwner":set(studio["studioInputs"]["files"])|set(studio["ownerFiles"])}
need(set(s)==set(pins["closureProjections"]),"all native/Studio projections")
for k,keys in s.items():scope(k,keys,pins["closureProjections"][k])
sys.path.insert(0,str(R/"scripts"))
from artifact_inputs import input_snapshot
from package import project
names={n for n,_ in project(R,rebuilding_web=True)}
web=input_snapshot(R,names,"web");st=input_snapshot(R,names,"studio")
for label,x,q0,h in (("Web",web,q("scripts/r99-fresh-host/source-pins.json")["web"],pins["webCompiler"]),("Studio",st,studio["studioInputs"],pins["studioCompiler"])):
    need(x==q0 and dict(count=len(x["files"]),sha256=x["sha256"])==h and all(H(direct(nrm,n))==h0==H(direct(eff,n)) for n,h0 in x["files"].items()),"exact unchanged current direct original "+label+" compiler closure")
print("R99_WEB_V2_ROOT_SOURCE_PASS",len(changes),len(m),438,328,419,117,1160,477,1179,332)
PY
