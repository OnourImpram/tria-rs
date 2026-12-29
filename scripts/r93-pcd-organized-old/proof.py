#!/usr/bin/env python3
"""R93 test-only organized PCD old actual; pure hard replay over immutable captured originals."""
import argparse,hashlib,io,json,os,re,runpy,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
HERE=Path("scripts/r93-pcd-organized-old")
SHARED=Path("scripts/r93-sdk-color-range-old/verify_prior_fresh.py")
F=Path("packages/tria-web/test/r93-pcd-organized.test.mjs")
G=Path("scripts/verify-r93-pcd-organized.py")
PG=Path("scripts/verify-r89-pcd-export.py")
ROUTES=[(b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),(b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm/tria_wasm.js"'),(b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),(b'"../wasm/tria_wasm_bg.wasm"',b'"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"'),(b'"../wasm/tria_wasm_gpu_bg.wasm"',b'"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"')]
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda v:json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def need(v,m):
    if not v:raise ValueError(m)
def load(b):
    def unique(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def rd(p):return load(p.read_bytes())
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
def direct(r,c,n):return git(r,"show",c+":"+str(n))
def clean(r):return not git(r,"status","--porcelain","--untracked-files=all")
def safe(n):
    p=PurePosixPath(n);need(p.as_posix()==n and not p.is_absolute()and "\\"not in n and all(x not in ("",".","..")for x in n.split("/")),"unsafe member "+n)
def files(p):
    d={}
    for x in sorted(p.rglob("*")):
        need(not x.is_symlink()and x.resolve()==x,"unsafe evidence path")
        if x.is_file():
            n=x.relative_to(p).as_posix();safe(n);d[n]=x.read_bytes()
        else:need(x.is_dir(),"regular evidence only")
    need(len(d)==len({n.casefold()for n in d}),"distinct evidence paths");return d
def mm(d):return {n:M(b)for n,b in d.items()}
def source(r):
    p=rd(r/HERE/"source-pins.json");base,can=(p[k]for k in ("acceptedMain","canonical"))
    need(p["status"]=="BOUND"and all(re.fullmatch("[0-9a-f]{40}",v[k])for v in (base,can)for k in ("commit","tree")),"exact bound accepted main and canonical")
    h,t=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(git(r,"show","-s","--format=%P",h).decode().strip()==can["commit"]and git(r,"show","-s","--format=%P",can["commit"]).decode().strip()==base["commit"]and clean(r),"clean helper sole canonical, canonical sole accepted main")
    for v in (base,can):need(git(r,"rev-parse",v["commit"]+"^{tree}").decode().strip()==v["tree"],"immutable actual trees")
    need(base["qualityRun"]==52494851257 and base["qualityJob"]==162401851863 and base["independentDistribution"]==dict(bytes=1984672,sha256="e52e2de3ec324733de6fd1111bb9c9529e7d1b74d4a02cce7855872ba54a7f8a") and base["independentSdk"]==dict(bytes=34752,sha256="1bbeb3a0c341b1bbf3ae3376028ada8b3d71ea5bc24ad8e67de6d4022f1572c3"),"exact independently accepted R92 native/SDK actual")
    need(len(p["fixtures"])==7 and len(p["retainedInputs"])==p["retainedInputCount"] and p["retainedInputCount"]>=100,"complete owner inputs")
    old_paths=set(git(r,"ls-tree","-r","--name-only",base["commit"]).decode().splitlines())
    for n,v in p["fixtures"].items():
        b=(r/n).read_bytes();need(n not in old_paths and M(b)==v and b==direct(r,can["commit"],n)==direct(r,h,n),"literal frozen seven owner additions "+n)
    for n,v in p["retainedInputs"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,base["commit"],n)==direct(r,can["commit"],n)==direct(r,h,n),"literal retained source "+n)
    need(H((r/SHARED).read_bytes())==p["priorSharedVerifierSha256"],"exact single SDK shared prior verifier")
    return dict(head=h,tree=t,**p)
def guard(r):return runpy.run_path(str(r/G),run_name="frozen_r93_pcd_organized_pure")
def dict_record(o,rows,n,v):
    if rows is None:dump(o/n,v)
    else:need(C(load(rows[n]))==C(v),"exact archived raw join "+n)
def native_retained(b,e,c,row,g89):
    s=b.decode();err=e.decode();need(c==0 and not re.search(r"(?m)^error",err),"actual retained old test success "+row["target"])
    names=re.findall(r"(?m)^test (r(?:78|80|89)_pcd_[a-z0-9_]+) \.\.\. ok$",s)
    need(len(names)==row["expectedPassed"]and set(names)==set(row["exactNames"])and re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured;",s)==[str(row["expectedPassed"])],"exact retained test names/outcomes "+row["target"])
    if row["target"].startswith("r89"):
        lane="core-healthy"if row["target"].endswith("controls")else"core-desired"
        q=g89["native"](s,err,c,lane,"corrected");return dict(names=sorted(names),markers=q["rows"],currentR89Guard=q)
    prefix="R78_PCD_"if row["target"].startswith("r78")else"R80_PCD_LZF_"
    raw=sorted(x for x in s.splitlines()if x.startswith(prefix));need(raw and len(raw)==len(set(raw))and not any("LZF_RED" in x for x in raw),"actual raw retained markers "+row["target"])
    # Every genuine native assertion in the frozen retained files has passed; own independent cross-profile exact raw.
    return dict(names=sorted(names),markers=raw,stdout=M(b),stderr=M(e))
def native_result(r,o,w,p,rows):
    keys=check_tools(r,o,rows,"native");g=guard(r);g89=runpy.run_path(str(r/PG),run_name="frozen_r89_pcd_export_pure")
    rec={};exact={};wanted={}
    for profile in ("debug","release"):
        retained={};plan=p["nativeCommands"][profile];need(len(plan)==6,"exact five retained and one current target")
        for j,row in enumerate(plan):
            target=row["target"];n=profile+"-"+target;argv=row["argv"].copy();argv[3:3]=["--target-dir",w/"target"]
            b,e,c=execute_or_replay(r,o,rows,n,argv)
            q=native_retained(b,e,c,row,g89)if j<5 else g["native"](b.decode(),e.decode(),c,"old")
            rec[n]=record_or_check(o,rows,n,q);keys.update(n+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
            if j<5:retained[target]=dict(names=q["names"],markers=q["markers"])
            else:wanted[profile]=dict(names=q["names"],passed=q["passed"],failed=q["failed"],markers=q["markers"])
            need(clean(r),"actual source unchanged after every native command")
        exact[profile]=retained
    need(exact["debug"]==exact["release"]and wanted["debug"]==wanted["release"],"all actual retained and current cross-profile raw exact")
    join=dict(allExact=True,retainedPassedEach=15,ownPassedEach=2,ownGuardedRedEach=5,retainedExact=exact,currentExact=wanted,actualResults=rec,sourceRestored=True,noCfgProjection=True)
    dict_record(o,rows,"native-join.json",join);keys.add("native-join.json")
    return dict(allExact=True,retainedPassedEach=15,ownPassedEach=2,ownGuardedRedEach=5,allRawAcrossProfilesExact=True,noCfgProjection=True),keys
def capture(r,o,n,argv,cwd=None):
    if cwd is None:cwd=r
    a=list(map(str,argv));env={**os.environ,"CARGO_TERM_COLOR":"never","CARGO_INCREMENTAL":"0","PYTHONDONTWRITEBYTECODE":"1"}
    x=subprocess.run(a,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    for s,b in ((".stdout",x.stdout),(".stderr",x.stderr),(".exit",(str(x.returncode)+"\n").encode())):(o/(n+s)).write_bytes(b)
    dump(o/(n+".command.json"),dict(argv=a,cwd=str(cwd),exit=x.returncode))
    return x.stdout,x.stderr,x.returncode
def observe(rows,n,argv,cwd):
    x,e,v=(rows[n+s]for s in (".stdout",".stderr",".exit"));need(re.fullmatch(rb"(0|1|2|101)\n",v),"exact recorded actual exit "+n);rc=int(v)
    need(load(rows[n+".command.json"])==dict(argv=list(map(str,argv)),cwd=str(cwd),exit=rc),"exact actual command "+n)
    return x,e,rc
def execute_or_replay(r,o,rows,n,argv,cwd=None):
    cwd=r if cwd is None else cwd
    return capture(r,o,n,argv,cwd)if rows is None else observe(rows,n,argv,cwd)
def record_or_check(o,rows,n,v):
    p=n+".receipt.json"
    if rows is None:dump(o/p,v)
    else:need(C(load(rows[p]))==C(v),"exact actual raw proof receipt "+n)
    return M((o/p).read_bytes())
def manifest(o,lane):
    dump(o/"manifest.json",dict(lane=lane,files=mm({n:b for n,b in files(o).items()if n!="manifest.json"})))
def replay_manifest(o,lane):
    rows=files(o);need(load(rows["manifest.json"])==dict(lane=lane,files=mm({n:b for n,b in rows.items()if n!="manifest.json"}))and not rows["final-status.txt"],"complete exact raw manifest/source")
    return rows
def check_tools(r,o,rows,lane):
    checks=(("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 "))if lane=="native"else(("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"))if lane=="node"else(("node-version",["node","--version"],b"v24.22.3\n"),)
    ks=set()
    for n,a,w in checks:
        x,e,c=execute_or_replay(r,o,rows,n,a);need(c==0 and not e and (x.startswith(w)if lane=="native"else x==w),"exact actual pinned tool "+n);ks.update(n+s for s in (".stdout",".stderr",".exit",".command.json"))
    return ks
def shared(r,p,prior,setup):
    # Explicit stdlib-only namespace-safe shared verifier; no new setup, build or pack.
    raw=(r/SHARED).read_bytes();need(H(raw)==p["priorSharedVerifierSha256"],"exact shared prior source")
    g=runpy.run_path(str(r/SHARED),run_name="r93_pcd_shared_prior_readonly")
    q=g["verify"](r,prior)
    need(q["allExact"] and q["acceptedMainCanonicalIdentityExact"] and q["priorPackageMembers"]==70 and len(q["priorPackageFiles"])==70 and not q["newWebBuild"] and not q["newPack"] and all(q[k]==v for k,v in p["priorWebJoinPins"].items()),"exact prior accepted R92 canonical actual")
    sf=files(setup);need(load(sf["summary.json"])==dict(classification="no_gap_observed",lane="setup",failedGuards=[])and load(sf["manifest.json"])["files"]==mm({n:b for n,b in sf.items()if n!="manifest.json"}) and load(sf["prior-fresh-verified.json"])==q and load(sf["setup-join.json"])==dict(allExact=True,prior=q,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False),"one shared exact previous setup")
    return q,dict(source=M(raw),allSharedSetupExact=True,setupMembers=mm(sf),prior=q)
def package_archive(prior,p,q):
    ar=prior/p["priorArchivePath"];b=ar.read_bytes();need(M(b)==q["priorCanonicalArchive"],"exact canonical previous package archive")
    with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz")as t:
        m={}
        for x in t:
            safe(x.name);need(x.isfile()and x.name.startswith("package/"),"regular previous archive member")
            n=x.name.removeprefix("package/");safe(n);need(n.casefold()not in {k.casefold()for k in m},"distinct canonical TAR members");d=t.extractfile(x).read();need(len(d)==x.size,"exact tar member extent");m[n]=M(d)
        need(m==q["priorPackageFiles"]and len(m)==70,"complete previous installed package map")
    return ar
def adapt(r):
    a=(r/F).read_bytes();b=a
    for x,y in ROUTES:need(b.count(x)==1,"exact one source route");b=b.replace(x,y,1)
    z=b
    for x,y in reversed(ROUTES):need(z.count(y)==1,"exact one installed route");z=z.replace(y,x,1)
    need(z==a,"literal six-route inverse")
    return b,dict(source=M(a),installed=M(b),literalReplacements=6,inverseExact=True)
def node_result(r,o,w,p,prior,setup,rows):
    q,sj=shared(r,p,prior,setup);ar=package_archive(prior,p,q);g=guard(r);keys=check_tools(r,o,rows,"node")
    installed,adaptation=adapt(r);consumer=w/"consumer";ip=consumer/"node_modules/@tria-rs/web";f=consumer/F.name
    pkg=b'{"name":"r93-pcd-organized-old-consumer","version":"1.0.0","private":true,"type":"module"}\n'
    if rows is None:
        need(not w.exists(),"fresh isolated consumer");consumer.mkdir(parents=True);(consumer/"package.json").write_bytes(pkg)
    a=["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--package-lock=false","--no-save",ar]
    x,e,c=execute_or_replay(r,o,rows,"install",a,consumer);need(c==0,"one isolated offline prior package install, no new pack/build")
    keys.update("install"+s for s in (".stdout",".stderr",".exit",".command.json"))
    before=mm(files(ip));need(before==q["priorPackageFiles"],"complete canonical actual prior seventy package members")
    if rows is None:f.write_bytes(installed)
    need(f.read_bytes()==installed and (consumer/"package.json").read_bytes()==pkg,"exact installed adapter")
    joins={"prior-package.json":q,"shared-setup-join.json":sj,"installed-before.json":before,"fixture-adaptation.json":adaptation}
    results={}
    for n,cwd,path in (("source",r,r/F),("installed",consumer,F.name)):
        x,e,c=execute_or_replay(r,o,rows,n,["node","--test","--test-concurrency=1","--test-reporter=tap",path],cwd)
        v=g["web"](x.decode(),e.decode(),c,"old","tap");record_or_check(o,rows,n,v);results[n]=v;keys.update(n+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
    need(results["source"]["markers"]==results["installed"]["markers"]and results["source"]["names"]==results["installed"]["names"]and len(results["source"]["markers"])==8,"complete old source/installed eight actual markers literal")
    after=mm(files(ip));need(before==after and clean(r),"prior installed package and source unchanged")
    joins["installed-after.json"]=after
    joins["node-join.json"]=dict(allExact=True,sourceAndInstalledHealthy=4,sourceAndInstalledIntentionalRed=4,actualRawMarkers=8,installedBeforeAfterExact=True,sharedPriorVerified=True,newWebBuild=False,newPack=False,newTypeScriptSurface=False,results=results)
    for n,v in joins.items():dict_record(o,rows,n,v);keys.add(n)
    return dict(allExact=True,actualSourceAndInstalledEach=dict(passed=4,failed=4,all8RawExact=True),allPriorCanonicalPackage70Exact=True,newWebBuild=False,newPack=False,newTypeScriptSurface=False),keys
def official_result(r,o,w,tar,rows):
    g=guard(r);b=tar.read_bytes();pin=dict(tar=M(b),members=g["OFFICIAL_FILES"]);need(pin["tar"]==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"immutable shared pinned r188 tar");keys=check_tools(r,o,rows,"official")
    if rows is None:need(not w.exists(),"new official work");w.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz")as t:
        names=t.getnames();need(len(names)==len(set(names)),"unique official tar")
        for n,v in pin["members"].items():
            safe(n);x=t.getmember(n);need(x.isfile(),"official exact regular member");bb=t.extractfile(x).read();need(M(bb)==v,"exact immutable official member");dest=w/n
            if rows is None:dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(bb)
            need(dest.read_bytes()==bb,"exact previously selected official files")
    a=["node",r/"scripts/r93-pcd-organized-official.mjs",w/"package"]
    x,e,c=execute_or_replay(r,o,rows,"oracle",a);z=g["official"](x.decode(),e.decode(),c,b);record_or_check(o,rows,"oracle",z);keys.update("oracle"+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
    dict_record(o,rows,"official-source.json",pin);keys.add("official-source.json")
    return dict(actualPositive=6,source=pin,noGridMetadataRejectionPolicyExporterOrRendererParity=True,sharedSource=True,newDownload=False),keys
def result(r,o,w,p,lane,rows,prior,setup,tar):
    if lane=="native":return native_result(r,o,w,p,rows)
    if lane=="node":return node_result(r,o,w,p,prior,setup,rows)
    return official_result(r,o,w,tar,rows)
def run(r,o,w,lane,prior,setup,tar):
    rc=1
    try:
        p=source(r);dump(o/"source-pin.json",p);v,_=result(r,o,w,p,lane,None,prior,setup,tar);need(clean(r),"clean actual observed owner scope")
        dump(o/"summary.json",dict(lane=lane,classification="official_positive_reference"if lane=="official"else"confirmed_guarded_red",failedGuards=[],**v));rc=0
    except Exception as ex:dump(o/"summary.json",dict(lane=lane,classification="inconclusive",type=type(ex).__name__,error=str(ex)))
    finally:(o/"final-status.txt").write_bytes(git(r,"status","--porcelain","--untracked-files=all"));manifest(o,lane)
    print((o/"summary.json").read_text(),end="");return rc
def verify(r,o,w,lane,prior,setup,tar):
    rows=replay_manifest(o,lane);p=source(r);need(load(rows["source-pin.json"])==p,"exact current source join")
    v,keys=result(r,o,w,p,lane,rows,prior,setup,tar);keys.update(("source-pin.json","summary.json","manifest.json","final-status.txt"))
    need(set(rows)==keys and C(load(rows["summary.json"]))==C(dict(lane=lane,classification="official_positive_reference"if lane=="official"else"confirmed_guarded_red",failedGuards=[],**v)),"complete archive hard exact replay")
    print("R93 organized PCD actual mandatory old",lane,"PASS",len(rows),"members",flush=True)
def main():
    a=argparse.ArgumentParser();a.add_argument("mode",choices=("source","run-native","verify-native","run-node","verify-node","run-official","verify-official"))
    a.add_argument("--repo",type=Path,required=True)
    for n in ("out","work","prior","setup","tar"):a.add_argument("--"+n,type=Path)
    x=a.parse_args();r=x.repo.resolve()
    if x.mode=="source":print(json.dumps(source(r),sort_keys=True));return
    act,lane=x.mode.split("-");need(x.out and x.work,"explicit evidence and isolated work")
    o=x.out.resolve();w=x.work.resolve()
    need(not o.is_relative_to(r)and not w.is_relative_to(r)and o!=w and not o.is_relative_to(w)and not w.is_relative_to(o),"strict isolated scratch only")
    prior=x.prior.resolve()if x.prior else None;setup=x.setup.resolve()if x.setup else None;tar=x.tar.resolve()if x.tar else None
    if lane=="node":need(prior and setup,"single exact shared prior/setup")
    if lane=="official":need(tar,"exact shared official tar")
    if act=="run":
        need(not o.exists()and not w.exists(),"fresh isolated original evidence");o.mkdir(parents=True);sys.exit(run(r,o,w,lane,prior,setup,tar))
    verify(r,o,w,lane,prior,setup,tar)
if __name__=="__main__":main()
