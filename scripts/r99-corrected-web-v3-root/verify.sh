#!/usr/bin/env bash
set -euo pipefail
export GIT_NO_LAZY_FETCH=1 GIT_OPTIONAL_LOCKS=0 PYTHONDONTWRITEBYTECODE=1
cd "$(git rev-parse --show-toplevel)"
python3 -B - <<'PY'
import hashlib,json,os,re,subprocess
from pathlib import Path,PurePosixPath
V2="d6205a077d1d6d554e95f022eb1c94cebb3f0fea";V2T="2d46839422a85daba25809d6090639ae76651d60";V2H="d4a67d238f805ecf53dea6cd06c16dea9b014da774fdc89aa1959646de3b18db"
E="7d5ea823dae4e9b13504e534f7d733b9bc513a86";ET="9a46840a755479ec376ce44d00d0ef32a0ea6b10";N="916587ac3300eec4c49d3545fce81a18abf43c7e";NT="60ae356d5767b4daca8448a2b410e373cda1d6ad"
O="scripts/r99-corrected-web-v3-root";P=O+"/helper-pins.sha256";A="scripts/r99-fresh-web-v3-host/prior-v2-pins.json";L=O+"/v2-actual-ledger.json"
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(b,m):
    if not b:raise ValueError(m)
def safe(n):
    q=PurePosixPath(n);need(q.as_posix()==n and not q.is_absolute()and all(s not in ("",".","..")for s in n.split("/"))and chr(92)not in n,"safe path "+n);return n
def file(n):
    p=Path(safe(n));need(p.is_file()and not p.is_symlink(),"exact regular file "+n);return p.read_bytes()
def load(b):
    def unique(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def git(*a):return subprocess.check_output(["git",*a])
def direct(c,n):return git("show",c+":"+safe(n))
def identity(c,t,parents,h=None):
    b=git("cat-file","commit",c);r=b.split(b"\n\n",1)[0].splitlines()
    need(hashlib.sha1(b"commit "+str(len(b)).encode()+b"\0"+b).hexdigest()==c and r[0]==("tree "+t).encode() and [v[7:].decode()for v in r if v.startswith(b"parent ")]==parents,"exact commit identity "+c)
    if h is not None:need(H(b)==h,"exact raw commit SHA "+c)
def rows(b):
    out={}
    for line in b.decode().splitlines():
        h,n=line.split("  ",1);safe(n);need(re.fullmatch("[0-9a-f]{64}",h)and n not in out,"unique manifest row");out[n]=h
    need(len(out)==len({x.casefold()for x in out}),"casefold unique");return out
def diff(b,a):
    f=git("diff","--name-status","--no-renames","-z",b,a).decode().split("\0")
    need(f[-1]==""and len(f)%2==1,"literal change records")
    d={n:s for s,n in zip(f[:-1:2],f[1:-1:2])};need(len(d)==(len(f)-1)//2,"unique delta");return d
head,tree=git("rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
need(head==os.environ["GITHUB_SHA"],"exact actual provider checkout")
identity(head,tree,[V2]);identity(V2,V2T,[E],V2H);identity(E,ET,[N],"d55ce106a049f5a6a8eddda5596304e368862b46675dcb02e3b6fb77dde7980b")
need(git("rev-parse",N+"^{tree}").decode().strip()==NT and diff(N,E)=={"packages/tria-web/src/engine.ts":"M","packages/tria-web/test/r99-hierarchy-translation-consistency.test.mjs":"A"},"exact reviewed product-only change")
oldmanifest="scripts/r99-corrected-web-v2-root/helper-pins.sha256";old=direct(V2,oldmanifest)
need(M(old)==dict(bytes=4411,sha256="65d0f8d080ee75ca27a1c76faa37e52e26a76fed17d120989ae0e8d2300020d5") and len(rows(old))==39 and file(oldmanifest)==old,"V2 literal original helper manifest")
for n,h in rows(old).items():need(file(n)==direct(head,n)==direct(V2,n) and H(file(n))==h,"unchanged original V2 helper "+n)
need(M(direct(V2,".github/workflows/ci.yml"))==dict(bytes=12413,sha256="4a4a575303605557399ce285088f7d9c97491388feb1dc2524e3d7fd035c86e5"),"exact original failed V2 CI")
raw=file(A);need(M(raw)==dict(bytes=15675,sha256="00cb400c1b6980f32612be70cbc38a62d3bdeef5047daf888b81977620e6f0f7"),"exact root actual original V2 raw map")
q=load(raw);l=load(file(L))
need(l["schema"]=="tria-r99-web-v2-actual-partial-admission-v1"and l["original"]==dict(run=52737205249,job=163221177479,artifact=q["artifact"],log=q["providerLog"],helper=V2,tree=V2T,conclusion="failure"),"original failed actual identity retained")
need(l["source"]==dict(tests=983,passed=983)and l["installed"]==dict(tapBlocks=81,tests=615,passed=615,overallConsumerExit=1)and l["transport"]==dict(reversible=True,firstLine=5232,secondLine=5233,sourceLine=1784),"exact real tests and reversible failed observer split")
need(l["canonicalArchive"]==q["canonicalArchive"] and l["originalReportPresent"]is False and l["missingTailActualCommands"]==14 and l["missingFocusedSourceTypeCommands"]==4 and l["rawMap"]==M(raw),"original missing report and exact missing actual scopes")
need(set(l["independent"])=={"asset","sdk","render","physics","gpu"} and all(type(x["bytes"])is int and x["bytes"]>0 and re.fullmatch("[0-9a-f]{64}",x["sha256"])for x in l["independent"].values()),"all independent original actual receipts")
manifest=file(P);need(H(manifest)==os.environ["TRIA_R99_CORRECTED_WEB_V3_HELPER_MAP_SHA"],"exact root V3 helper manifest")
m=rows(manifest);d=diff(V2,head);need(P not in m and ".github/workflows/ci.yml"not in m and d=={**{n:"A"for n in m},P:"A",".github/workflows/ci.yml":"M"}and all(n.startswith("scripts/r99-")for n in m),"V3 additions and isolated CI only")
need(set([O+"/verify.sh",A,L])<=set(m),"mandatory V3 root evidence present")
need(all(file(n)==direct(head,n)and H(file(n))==h for n,h in m.items())and file(P)==direct(head,P),"every new helper exact")
need(not git("status","--porcelain","--untracked-files=all"),"pristine source before setup")
print("R99_WEB_V3_ROOT_SOURCE_PASS",len(d),len(m),39,983,615,81,14,4)
PY
