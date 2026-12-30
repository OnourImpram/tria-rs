#!/usr/bin/env python3
"""R99 V3 exact original V2 archive adoption and current common evidence joins."""
import argparse,hashlib,io,json,os,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
R=Path.cwd().resolve();HERE=R/"scripts/r99-fresh-web-v3-host"
E=R/"dist/r99-combined-fresh-web-v3";OLD=E/"original-v2-shared"
V2="d6205a077d1d6d554e95f022eb1c94cebb3f0fea";VT="2d46839422a85daba25809d6090639ae76651d60"
EFF="7d5ea823dae4e9b13504e534f7d733b9bc513a86";ET="9a46840a755479ec376ce44d00d0ef32a0ea6b10"
P="dist/r99-combined-fresh-web-v2/";W="packages/tria-web/wasm/"
MAP=dict(bytes=15675,sha256="00cb400c1b6980f32612be70cbc38a62d3bdeef5047daf888b81977620e6f0f7")
LEDGER=dict(bytes=1860,sha256="292d2a23663b32efff057fd34e2391988679de7e151de4247866d4ddfcad32d3")
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda v:json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
J=lambda v:(json.dumps(v,sort_keys=True,indent=2)+"\n").encode()
def need(ok,m):
    if not ok:raise ValueError(m)
def load(b):
    def uq(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=uq,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def safe(n):
    p=PurePosixPath(n);need(p.as_posix()==n and not p.is_absolute()and all(x not in ("",".","..")for x in n.split("/"))and chr(92)not in n,"safe regular path");return n
def read(p):
    need(p.is_file()and not p.is_symlink()and p.resolve()==p,"regular exact file "+str(p));return p.read_bytes()
def rd(p):return load(read(p))
def put(p,b):
    need(not p.exists()and not p.is_symlink()and p.parent.resolve()==p.parent,"new exact output "+str(p));p.write_bytes(b)
def dump(p,x):put(p,J(x))
def walk(root):
    need(root.is_dir()and not root.is_symlink()and root.resolve()==root,"safe evidence root")
    d={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink()and p.resolve()==p,"no evidence symlink")
        if p.is_file():d[safe(p.relative_to(root).as_posix())]=read(p)
        else:need(p.is_dir(),"regular evidence member")
    need(len(d)==len({n.casefold()for n in d}),"distinct regular evidence paths");return d
def git(*args):return subprocess.check_output(["git","-C",str(R),*args],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
def direct(c,n):return git("show",c+":"+safe(n))
def parents(c):return [x[7:].decode()for x in git("cat-file","commit",c).split(b"\n\n",1)[0].splitlines()if x.startswith(b"parent ")]
def origin():
    b=read(HERE/"prior-v2-pins.json");need(M(b)==MAP,"immutable root exact V2 raw map");q=load(b)
    need(q["schema"]=="tria-r99-web-v2-original-failure-actual-root-raw-v1"and q["run"]==52737205249 and q["job"]==163221177479 and q["artifact"]==dict(id=18235716898,bytes=10867956,sha256="cf1998c9db73e0264e26531ea88b53c2e4458c42a136486f7e87549270c01942")and q["providerLog"]==dict(bytes=7066025,sha256="0a5de930038026c616fe10c3b0eb78c1c07d3e9bf3799c48b89fc3e07c5bea64")and q["helper"]==V2 and q["tree"]==VT and q["conclusion"]=="failure"and q["originalReportPresent"]is False,"original failed V2 actual and absent report")
    need(q["source"]==dict(tests=983,passed=983,failed=0)and q["installed"]["tests"]==q["installed"]["passed"]==615 and q["installed"]["tapBlocks"]==81 and q["installed"]["failed"]==0 and q["installed"]["overallConsumerExit"]==1 and len(q["archiveMembers"])==73,"actual prior partial executed scope")
    lb=read(R/"scripts/r99-corrected-web-v3-root/v2-actual-ledger.json");need(M(lb)==LEDGER,"exact independent partial root admission");l=load(lb)
    need(l["schema"]=="tria-r99-web-v2-actual-partial-admission-v1"and l["rawMap"]==MAP and l["source"]==dict(tests=983,passed=983)and l["installed"]==dict(tapBlocks=81,tests=615,passed=615,overallConsumerExit=1)and l["canonicalArchive"]==q["canonicalArchive"]and l["originalReportPresent"]is False and l["missingTailActualCommands"]==14 and l["missingFocusedSourceTypeCommands"]==4,"exact admitted original and only missing tail")
    return q,M(lb)
def source(adopted,q):
    head,tree=git("rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(head==os.environ["GITHUB_SHA"]and parents(head)==[V2]and git("rev-parse",V2+"^{tree}").decode().strip()==VT and parents(V2)==[EFF]and git("rev-parse",EFF+"^{tree}").decode().strip()==ET,"new V3 sole V2, original effective source")
    original=rd(R/"scripts/r99-fresh-web-v2-host/original-v1.json")
    need(len(original["originalGenerated"])==10,"literal generated inventory")
    diff=set(git("diff","--name-only","HEAD","-z").decode().split("\0"))-{""}
    need(diff==(set(original["originalGenerated"])if adopted else set())and not git("ls-files","--others","--exclude-standard","-z"),"exact tracked status only original actual adoption")
    sys.path.insert(0,str(R/"scripts"))
    from artifact_inputs import input_snapshot
    from package import project
    names={n for n,_ in project(R,rebuilding_web=True)}
    web=input_snapshot(R,names,"web");st=input_snapshot(R,names,"studio")
    for label,x,pin in (("web",web,original["freshWebCompiler"]),("studio",st,original["studioCompiler"])):
        need(dict(count=len(x["files"]),sha256=x["sha256"])==pin and all(H(direct(EFF,n))==h==H(direct(V2,n))==H(direct(head,n))for n,h in x["files"].items()),"complete original/current direct "+label+" compiler closure")
    return dict(source=EFF,tree=ET,helper=head,helperTree=tree),original,web,st,names
def check_original(q,f,original,web):
    need({n:M(b)for n,b in f.items()}==q["archiveMembers"],"all73 exact original expanded V2 files")
    m=load(f[P+"artifact-manifest.json"])
    need(M(f[P+"artifact-manifest.json"])==q["archiveManifest"]and m["helper"]==V2 and m["tree"]==VT and m["files"]=={n:M(b)for n,b in f.items()if n!=P+"artifact-manifest.json"}and len(m["files"])==72 and m["originalActualGeneratedAllExact"]is True,"original exact72 manifest")
    a=load(f[P+"adoption.json"])
    need(M(f[P+"adoption.json"])==q["adoption"]and a["source"]==EFF and a["tree"]==ET and a["helper"]==V2 and a["helperTree"]==VT and a["originalWholeFailureRetained"]and not a["newWebBuildExecuted"]and a["originalGenerated"]==original["originalGenerated"]and a["originalCompilerOutputs"]==original["originalCompilerOutputs"]and a["originalMembers"]==original["originalMembers"],"original literal V1 adoption inside V2")
    hist={n.removeprefix(P+"original-v1-shared/"):M(b)for n,b in f.items()if n.startswith(P+"original-v1-shared/")}
    need(hist=={n.removeprefix("dist/r99-combined-fresh-web/"):v for n,v in original["originalMembers"].items()if n.startswith("dist/r99-combined-fresh-web/")}and len(hist)==41,"literal V1 raw41 in V2")
    for n in ("verify-only","tsc","sdk","npm-consumer"):
        need(f[P+n+".exit"]==(b"1\n"if n=="npm-consumer"else b"0\n")and f[P+n+"-tee.exit"]==b"0\n","original actual V2 process/tee "+n)
    need(P+"npm/web-package-report.json"not in f and P+"strict-receipt.json"not in f and P+"common-receipt.json"not in f,"original complete report and hard proofs absent")
    o=load(f[P+"npm-overlay/overlay-receipt.json"])
    need(o["actualCompleted"]is False and o["consumerReturnCode"]==1 and o["inverseExact"]and o["originalTrackedUnchanged"]and o["oneCanonicalConsumerInvocation"]and o["overlay"]==M(f[P+"npm-overlay/consumer.overlay.py"]),"original failed overlay, actual observed exact source")
    need(M(f[P+"sdk-emission.json"])==q["emission"]and M(f[P+"npm/tria-rs-web-1.0.0.tgz"])==q["canonicalArchive"],"actual V2 emission and archive")
    from artifact_inputs import WEB_CONTRACT
    b=load(f[W+"BUILD_BINDING.json"])
    need(b["mode"]=="fresh_build"and b["inputs"]==web and b["options"]["contract"]==WEB_CONTRACT and b["outputs"]=={n:v["sha256"]for n,v in original["originalCompilerOutputs"].items()}and len(b["outputs"])==11,"genuine original V1 binding")
    need({n:M(f[n])for n in original["originalGenerated"]}==original["originalGenerated"],"all10 literal original generated V2")
    for n,v in original["originalCompilerOutputs"].items():need(M(f[n]if n in f else direct(EFF,n))==v,"all11 outputs "+n)
    need(f[W+"SOURCES.sha256"]=="".join(f"{v}  {n}\n"for n,v in sorted({**web["files"],**b["outputs"]}.items())).encode(),"exact 438+11 stamp")
def package(q,f,original,names):
    a=f[P+"npm/tria-rs-web-1.0.0.tgz"];em=load(f[P+"sdk-emission.json"]);d={}
    from npm_package_inventory import expected_members,safe_relative
    pre="packages/tria-web/"
    expected=expected_members({n.removeprefix(pre)for n in names if n.startswith(pre)},load(direct(EFF,pre+"package.json")))
    with tarfile.open(fileobj=io.BytesIO(a),mode="r:gz")as z:
        for v in z:
            need(v.isfile()and v.name.startswith("package/"),"canonical regular tar member")
            n=safe(v.name.removeprefix("package/"));safe_relative(n);need(n.casefold()not in {x.casefold()for x in d},"distinct canonical member")
            b=z.extractfile(v).read();need(len(b)==v.size,"complete canonical member")
            if n.startswith("dist/"):need(H(b)==em["outputHashes"][n],"actual V2 emitted bytes "+n)
            elif n.startswith("wasm/"):need(b==f[pre+n],"literal generated "+n)
            else:need(b==direct(EFF,pre+n),"direct authenticated package source "+n)
            d[n]=b
    need(set(d)==expected and len(d)==70 and len(em["sourceHashes"])==10 and len(em["outputHashes"])==30 and all(H(d[n])==v for n,v in {**em["sourceHashes"],**em["outputHashes"]}.items()),"canonical70 and actual emitted10/30")
    need({n for n,b in d.items()if M(b)!=original["originalPartialCanonicalMembers"][n]}=={"src/engine.ts","dist/engine.js","dist/engine.js.map"},"exact V2 three canonical changes")
    meta=load(d["package.json"]);inv=dict(archive="tria-rs-web-1.0.0.tgz",archiveBytes=len(a),archiveSha256=H(a),unpackedBytes=sum(len(b)for b in d.values()),files=[dict(path=n,**M(b))for n,b in sorted(d.items())],name=meta["name"],version=meta["version"])
    need(M(a)==q["canonicalArchive"]and inv["name"]=="@tria-rs/web"and inv["version"]=="1.0.0","literal original actual canonical package")
    return d,inv
def record(q,ledger,ids,original,web,st,inv):
    return dict(allExact=True,**ids,priorV2Artifact=q["artifact"],priorV2Run=q["run"],priorV2Job=q["job"],priorV2ProviderLog=q["providerLog"],priorV2RawMap=MAP,priorV2IndependentLedger=ledger,priorV2Manifest=q["archiveManifest"],priorV2AllMembers=73,priorV2ManifestRows=72,priorV2HistoricalRawCopied=63,priorV2OuterZipNotReadOnHost=True,originalV2WholeFailureRetained=True,originalV2StandardReportAbsent=True,originalV2SourceTests=983,originalV2InstalledTests=615,originalV2InstalledTapBlocks=81,originalV2ConsumerExit=1,canonicalArchive=q["canonicalArchive"],packageInventory=inv,originalV1Generated=original["originalGenerated"],compilerInputCount=438,compilerInputSha256=web["sha256"],studioCompilerInputCount=328,studioCompilerInputSha256=st["sha256"],originalActualV2Emission=q["emission"],newWasmBuild=False,newTypeScriptEmission=False,newSourceRuntime=False,newCanonicalPack=False,newInstalledRuntime=False)
def adopted():
    q,ledger=origin();ids,original,web,st,names=source(True,q)
    f={n:read(R/n)for n in original["originalGenerated"]};f.update({P+n:b for n,b in walk(OLD).items()})
    check_original(q,f,original,web);d,inv=package(q,f,original,names)
    need(read(E/"task-package-inventory.json")==J(inv)and read(E/"adoption.json")==J(record(q,ledger,ids,original,web,st,M(J(inv)))),"exact current adoption and tar inventory")
    from web_sources import verify_current
    need(verify_current(R,names,require_tracked=True)==load(f[W+"BUILD_BINDING.json"]),"pure current original binding, no compiler")
    return q,ids,d,inv
def adopt(prior):
    q,ledger=origin();ids,original,web,st,names=source(False,q)
    need(prior.is_absolute()and prior.resolve()==prior and not prior.is_relative_to(R),"distinct original expanded V2 download")
    f=walk(prior);check_original(q,f,original,web);_,inv=package(q,f,original,names)
    need(not E.exists()and not E.is_symlink(),"new V3 evidence");E.mkdir(parents=True)
    for n,b in f.items():
        if n.startswith(P):
            o=OLD/safe(n.removeprefix(P));o.parent.mkdir(parents=True,exist_ok=True);put(o,b)
    need(len(walk(OLD))==63,"original V2 63 non-WASM members copied once")
    for n in sorted(original["originalGenerated"]):
        need(read(R/n)==direct(EFF,n)and read(R/n)!=f[n],"inherited baseline "+n);(R/n).write_bytes(f[n])
    dump(E/"task-package-inventory.json",inv);dump(E/"adoption.json",record(q,ledger,ids,original,web,st,M(J(inv))))
    adopted();print("R99_WEB_V3_ADOPTION_PASS 73 72 63 10 438 11 30 70")
def manifest():
    q,_=origin();f=walk(E);f.pop("archive-manifest.json",None)
    actual={E.relative_to(R).as_posix()+"/"+n:M(b)for n,b in f.items()}
    a=rd(R/"scripts/r99-fresh-web-v2-host/original-v1.json");g={n:M(read(R/n))for n in a["originalGenerated"]};actual.update(g)
    return dict(scope="R99 current V3 complete or partial actual and original V2 immutable evidence",helper=git("rev-parse","HEAD").decode().strip(),tree=git("rev-parse","HEAD^{tree}").decode().strip(),files=actual,originalGeneratedExact=g==a["originalGenerated"])
def post():
    q,ids,d,inv=adopted();a=rd(E/"archived-witnesses.json");b=rd(E/"supplemental-package-report.json")
    from tail import verify_tail
    t=verify_tail(q,ids,d,inv,a,b)
    need(a["allExact"]and a["originalV2WholeFailureRetained"]and a["originalStandardReportAbsent"]and len(a["witnesses"])==81 and len(a["strictTypes"])==70 and len(a["installedTap"])==81 and a["packageFiles"]=={n:M(v)for n,v in d.items()},"exact archived original81 witness projection")
    return dict(allExact=True,**ids,originalV2WholeFailureRetained=True,originalV2StandardReportAbsent=True,sourceTests=983,installedTests=615,installedTapBlocks=81,installedTypeFixtures=70,archivedWitnesses=81,supplementalWitnesses=83,canonicalMembers=70,originalArchive=q["artifact"],canonicalArchive=q["canonicalArchive"],packageInventory=M(read(E/"task-package-inventory.json")),archivedWitnessReceipt=M(read(E/"archived-witnesses.json")),supplementalReport=M(read(E/"supplemental-package-report.json")),tailCommands=M(read(E/"tail"/"commands.json")),actualTailCommands=14,oneOfflineCanonicalInstall=True,newPack=False,newSourceRuntime=False,newTypeScriptEmission=False,newWasmBuild=False,newInstalledRuntime=False,adoption=M(read(E/"adoption.json")),tailJoin=t)
def main():
    p=argparse.ArgumentParser();p.add_argument("mode",choices=("adopt","replay","tail","post","seal","hard"));p.add_argument("--original",type=Path);p.add_argument("--work",type=Path);a=p.parse_args()
    if a.mode=="adopt":need(a.original is not None and a.work is None,"one original only");adopt(a.original)
    elif a.mode=="replay":
        need(a.work is None and a.original is None,"pure original archive replay")
        from replay import replay
        replay(*adopted())
    elif a.mode=="tail":
        need(a.work is not None and a.original is None,"one new tail work root only")
        from tail import run_tail
        run_tail(*adopted(),a.work)
    else:
        need(a.work is None and a.original is None,"no new work")
        if a.mode=="post":dump(E/"common-join.json",post());print("R99_WEB_V3_COMMON_JOIN_PASS 983 615 81 70 83 14")
        elif a.mode=="seal":dump(E/"archive-manifest.json",manifest());print("R99_WEB_V3_MANIFEST",len(manifest()["files"]))
        else:
            m=manifest();need(m["originalGeneratedExact"]and read(E/"archive-manifest.json")==J(m)and read(E/"common-join.json")==J(post()),"exact common hard and full raw manifest");print("R99_WEB_V3_COMMON_HARD_PASS",len(m["files"]))
if __name__=="__main__":main()
