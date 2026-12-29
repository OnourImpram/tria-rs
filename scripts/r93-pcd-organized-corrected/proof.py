#!/usr/bin/env python3
"""R93 corrected organized PCD: actual native, one shared fresh Web/canonical pack; immutable prior raw only."""
import argparse,hashlib,io,json,os,re,runpy,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
HERE=Path("scripts/r93-pcd-organized-corrected")
G=Path("scripts/verify-r93-pcd-organized.py")
PG=Path("scripts/verify-r89-pcd-export.py")
F=Path("packages/tria-web/test/r93-pcd-organized.test.mjs")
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
def checkout_status(r,web):
    p=rd(r/HERE/"source-pins.json");s=git(r,"status","--porcelain","--untracked-files=all").decode().splitlines()
    need(all(x.startswith(" M ")and x[3:]in p["webGeneratedPaths"]for x in s)if web else not s,"only exact generated Web paths may differ after shared build")
    return s
def source(r,web=False):
    p=rd(r/HERE/"source-pins.json");need(p["status"]=="BOUND","unbound helper cannot execute")
    base,can,pre,norm=[p[k]for k in ("acceptedMain","canonical","preformat","normalized")];h,t=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    for v in (base,can,pre,norm,p["oldHelper"]):need(re.fullmatch("[0-9a-f]{40}",v["commit"])and git(r,"rev-parse",v["commit"]+"^{tree}").decode().strip()==v["tree"],"immutable exact source tree")
    for a,b in ((base["commit"],can["commit"]),(can["commit"],pre["commit"]),(pre["commit"],norm["commit"]),(norm["commit"],h),(can["commit"],p["oldHelper"]["commit"])):
        need(git(r,"show","-s","--format=%P",b).decode().strip()==a,"exact sole source parent")
    f=p["formatter"];need(type(f["run"])is int and type(f["artifact"])is int and re.fullmatch("[0-9a-f]{64}",f["receiptSha256"])and H((r/f["rowsPath"]).read_bytes())==f["rowsSha256"],"admitted actual formatter receipt/rows")
    fmt={x["path"]:x for x in rd(r/f["rowsPath"])};need(len(fmt)==f["rowCount"],"exact root formatter complete path rows")
    need(set(p["canonicalFixtures"])==set(p["normalizedFixtures"])and len(p["canonicalFixtures"])==7,"all seven frozen owner additions")
    for n,v in p["canonicalFixtures"].items():
        a=direct(r,can["commit"],n);b=direct(r,norm["commit"],n)
        need(M(a)==v and a==direct(r,pre["commit"],n)and M(b)==p["normalizedFixtures"][n]and b==direct(r,h,n)==(r/n).read_bytes(),"frozen fixture and admitted normalized bytes "+n)
        if a!=b:
            x=fmt[n];need(n.endswith(".rs")and x["changed"]and (x["before_bytes"],x["before"],x["after_bytes"],x["after"])==(len(a),H(a),len(b),H(b)),"only exact actual formatter change "+n)
    for n,v in p["oldRetainedInputs"].items():need(M(direct(r,base["commit"],n))==v and direct(r,base["commit"],n)==direct(r,can["commit"],n),"exact prior retained source "+n)
    need(set(p["currentInputs"])==set(p["oldRetainedInputs"])|set(p["canonicalFixtures"])|set(p["productPaths"]),"complete owner input closure")
    for n,v in p["currentInputs"].items():
        b=direct(r,norm["commit"],n);need(M(b)==v and b==direct(r,h,n),"exact normalized owned source "+n)
        if not web or n not in p["webGeneratedPaths"]:need((r/n).read_bytes()==b,"literal current normalized disk "+n)
    need(M((r/HERE/"prior-old-actual.json").read_bytes())==p["priorOldActualMap"],"exact all three original actual prior independent scopes")
    return dict(head=h,tree=t,postWeb=web,checkoutStatus=checkout_status(r,web),**p)
def guard(r):return runpy.run_path(str(r/G),run_name="frozen_r93_pcd_organized_corrected")
def record(o,rows,n,v):
    if rows is None:dump(o/n,v)
    else:need(C(load(rows[n]))==C(v),"literal replay receipt "+n)
    return M((o/n).read_bytes())
def prior_archive(r,kind,folder):
    i=rd(r/HERE/"prior-old-actual.json");x=i["lanes"][kind];d=files(folder)
    need(mm(d)==x["members"]and len(d)==x["memberCount"]and x["allCRC"]and x["allManifestLiteral"],"complete literal old original raw "+kind)
    need(load(d["manifest.json"])["files"]==mm({n:b for n,b in d.items()if n!="manifest.json"})and load(d["summary.json"])==x["summary"],"literal historical complete actual manifest/summary")
    if kind!="setup":
        p=rd(r/HERE/"source-pins.json");h=p["oldHelper"]
        old=dict(head=h["commit"],tree=h["tree"],**load(direct(r,h["commit"],"scripts/r93-pcd-organized-old/source-pins.json")))
        need(load(d["source-pin.json"])==old and not d["final-status.txt"]and x["actualProviderHardJoin"],"literal actual old source and terminal hosted join")
    return d,x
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
def prior_native(r,folder,official,tar):
    p=rd(r/HERE/"source-pins.json");g=guard(r);pg=runpy.run_path(str(r/PG),run_name="frozen_r89_current_prior")
    d,i=prior_archive(r,"native",folder);ref,x=prior_archive(r,"official",official)
    b=tar.read_bytes();need(M(b)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"same exact shared actual r188 source")
    official_actual=g["official"](ref["oracle.stdout"].decode(),ref["oracle.stderr"].decode(),int(ref["oracle.exit"]),b)
    need(official_actual==load(ref["oracle.receipt.json"])and official_actual["source"]==load(ref["official-source.json"])and len(official_actual["actual"]["results"])==6,"prior genuine six official parser positives only")
    retained={};current={};digests={}
    for profile in ("debug","release"):
        ret={};plan=p["nativeCommands"][profile]
        for j,row in enumerate(plan):
            n=profile+"-"+row["target"];a,e,c=(d[n+k]for k in (".stdout",".stderr",".exit"))
            v=native_retained(a,e,int(c),row,pg)if j<5 else g["native"](a.decode(),e.decode(),int(c),"old")
            need(C(v)==C(load(d[n+".receipt.json"])),"actual old frozen full raw replay "+n)
            digests[n]=M(d[n+".receipt.json"])
            if j<5:ret[row["target"]]=dict(names=v["names"],markers=v["markers"])
            else:current[profile]=dict(names=v["names"],passed=v["passed"],failed=v["failed"],markers=v["markers"])
        retained[profile]=ret
    need(retained["debug"]==retained["release"]and current["debug"]==current["release"],"actual complete old raw cross-profile")
    join=dict(allExact=True,retainedPassedEach=15,ownPassedEach=2,ownGuardedRedEach=5,retainedExact=retained,currentExact=current,actualResults=digests,sourceRestored=True,noCfgProjection=True)
    need(C(join)==C(load(d["native-join.json"])),"complete old actual native raw join")
    return retained,current,official_actual,dict(allExact=True,oldNative=i["origin"],oldNativeIndependentReceipt=i["independentReceipt"],oldOfficial=x["origin"],oldOfficialIndependentReceipt=x["independentReceipt"],oldNativeJoin=M(d["native-join.json"]),priorOfficialActual=official_actual,newOfficialRuntime=False,newOldRuntime=False)
def prior_node(r,node,setup):
    g=guard(r);n,i=prior_archive(r,"node",node);s,si=prior_archive(r,"setup",setup)
    q=load(s["prior-fresh-verified.json"]);need(q==load(n["prior-package.json"])and load(s["setup-join.json"])==dict(allExact=True,prior=q,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False),"actual old single setup")
    need(q["allExact"]and q["priorRawMembers"]==112 and q["priorPackageMembers"]==70 and q["priorPackageFiles"]==load(n["installed-before.json"])==load(n["installed-after.json"]),"actual old prior canonical full seventy members")
    res={}
    for lane in ("source","installed"):
        a,b,c=(n[lane+k]for k in (".stdout",".stderr",".exit"));v=g["web"](a.decode(),b.decode(),int(c),"old","tap")
        need(v==load(n[lane+".receipt.json"]),"exact archived old real "+lane);res[lane]=v
    a,b=res["source"],res["installed"];need(a["markers"]==b["markers"]and a["names"]==b["names"]and len(a["markers"])==8,"literal actual old source installed all8")
    j=load(n["node-join.json"]);need(j==dict(allExact=True,sourceAndInstalledHealthy=4,sourceAndInstalledIntentionalRed=4,actualRawMarkers=8,installedBeforeAfterExact=True,sharedPriorVerified=True,newWebBuild=False,newPack=False,newTypeScriptSurface=False,results=res),"complete old actual node join")
    return a["markers"],dict(allExact=True,oldNode=i["origin"],oldNodeIndependentReceipt=i["independentReceipt"],oldSetup=si["origin"],oldJoin=M(n["node-join.json"]),sharedSetupJoin=M(s["setup-join.json"]),oldRowsSha256=H(C(a["markers"])),newOldRuntime=False,newOldPack=False)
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
def current_native(r,o,w,native,official,tar,rows):
    p=rd(r/HERE/"source-pins.json");g=guard(r);pg=runpy.run_path(str(r/PG),run_name="frozen_r89_pcd_retained_current")
    old_ret,old,ref,pr=prior_native(r,native,official,tar);record(o,rows,"prior-native-official-join.json",pr);keys={"prior-native-official-join.json"}|check_tools(r,o,rows,"native")
    actual={};retained={};rec={}
    for profile in ("debug","release"):
        ret={};plan=p["nativeCommands"][profile];need(len(plan)==6,"five retained and one current exact target")
        for j,row in enumerate(plan):
            n=profile+"-"+row["target"];argv=row["argv"].copy();argv[3:3]=["--target-dir",w/"target"]
            a,b,c=execute_or_replay(r,o,rows,n,argv)
            v=native_retained(a,b,c,row,pg)if j<5 else g["native"](a.decode(),b.decode(),c,"corrected")
            rec[n]=record_or_check(o,rows,n,v);keys.update(n+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
            if j<5:ret[row["target"]]=dict(names=v["names"],markers=v["markers"])
            else:actual[profile]=dict(names=v["names"],passed=v["passed"],failed=v["failed"],markers=v["markers"])
            need(not checkout_status(r,False),"clean actual current native scope after each command")
        retained[profile]=ret
    need(retained==old_ret and actual["debug"]==actual["release"],"every previous R78/R80/R89 retained raw exact and current whole profile raw")
    a=actual["debug"]["markers"];b=old["debug"]["markers"]
    need(a["flat"]==b["flat"]and a["dimensions"]==b["dimensions"],"whole old healthy flat and 19 native dimension denials exact")
    wires={}
    for mode,k in zip(("ascii","binary","binary_compressed"),("ascii","binary","compressed"),strict=True):
        for shape,field in (("3x2","wide"),("2x3","tall")):
            v=a[k][field];need(v==b["old_"+k][field],"literal old actual wire no change");wires[mode+"-"+shape]=v
    need(wires=={x["case"]:x["wire"]for x in ref["actual"]["results"]},"all six current wire layouts exactly prior genuine official positive parser inputs")
    def raw_body(marker):return [x.split(":",2)[:2] for x in marker["rows"].split("|")]
    need(raw_body(a["body"])==raw_body(b["old_body"]),"all 15 old organized body wires exact; current typed errors frozen gate")
    need(all(a["boundary"][k]==b["old_boundary"][k]for k in ("points","width","height","input_bytes","input_fnv")),"exact old max250k original input preserved")
    comp=dict(allExact=True,oldRetained15Each=True,oldOwn2Healthy5GuardedRedEach=True,currentRetained15Each=True,currentOwn7PassedEach=True,currentFailedEach=0,allCurrentRawProfilesExact=True,oldHealthyAndAll19DimensionDenialsExact=True,oldSixWireFormsExact=True,old15BodyWiresExact=True,oldMaxInputExact=True,currentSixWiresEqualPriorOfficialActual=True,newOfficialRuntime=False,newOldRuntime=False,actual=actual,retained=retained,results=rec)
    record(o,rows,"native-comparison.json",comp);keys.add("native-comparison.json");return comp,keys
def current_web(r,e,node,setup,o,rows):
    g=guard(r);old,pr=prior_node(r,node,setup)
    sdk=(e/"sdk.log").read_bytes();se=(e/"sdk.exit").read_bytes();npm=(e/"npm-consumer.log").read_bytes();ne=(e/"npm-consumer.exit").read_bytes()
    need(se==ne==b"0\n","one actual source SDK and canonical NPM producer successful")
    spec=sdk.decode();installed=npm.decode()
    names=[x[1]for line in spec.splitlines()if (x:=re.fullmatch(r"[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)",line))]
    need(len(names)==883 and len(set(names))==883,"full actual source SDK 883 named observations")
    sr=g["web"](spec,"",0,"corrected","spec")
    blocks=[m.group(0)for m in re.finditer(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",installed)]
    need(len(blocks)==68 and sum(len(re.findall(r"(?m)^ok \d+ - [^\n]+$",x))for x in blocks)==515 and all(not re.search(r"(?m)^not ok ",x)for x in blocks),"full actual installed 68 blocks/515 pass")
    match=[x for x in blocks if "CPU: R93 retained ordinary flat PCD all encodings"in x];need(len(match)==1,"one canonical installed PCD TAP8 block")
    pk=g["web"](match[0],"",0,"corrected","tap");a,b=sr["markers"],pk["markers"]
    need(a==b and sr["names"]==pk["names"]and len(a)==8 and sr["passed"]==pk["passed"]==8,"literal current source and installed all8")
    retained=lambda v:[x for x in v if x["case"]in ("flat","dimensions")]
    controls=lambda v:[{k:x[k]for k in ("entry","control")}for x in v]
    wires=lambda v:[dict(entry=x["entry"],rows=[{k:z[k]for k in ("name","wire")}for z in x["rows"]])for x in v if x["case"]in ("forms","body","old-forms","old-body")]
    need(retained(a)==retained(old)and H(C(retained(a)))=="8c2476f887c05aaa4045f53da4096fd17d117340139852ffd46ac81558574e24"and controls(a)==controls(old)and H(C(controls(a)))=="709c0d0a99b2ce8e7dae6545301f3ca9ffcf713608ec5d311ede823a2d6096e3"and wires(a)==wires(old)and H(C(wires(a)))=="2fdc99ba144b99248a8018acd17c92d1e88c971b96d0375f229333b64035e408","literal old entire healthy controls, existing fingerprints and each authored/hostile input wire")
    ar=(e/"npm/tria-rs-web-1.0.0.tgz").read_bytes();report=(e/"npm/web-package-report.json").read_bytes();rp=load(report);em=(e/"sdk-emission.json").read_bytes();emj=load(em);members={}
    with tarfile.open(fileobj=io.BytesIO(ar),mode="r:gz")as t:
        for x in t:
            safe(x.name);need(x.isfile()and x.name.startswith("package/"),"canonical regular package")
            n=x.name[8:];safe(n);need(n.casefold()not in {k.casefold()for k in members},"distinct canonical package members");v=t.extractfile(x).read();need(len(v)==x.size,"whole member extent");members[n]=M(v)
    need(len(members)==70 and rp["archiveBytes"]==len(ar)and rp["archiveSha256"]==H(ar)and {x["path"]:dict(bytes=x["bytes"],sha256=x["sha256"])for x in rp["files"]}==members and emj["compiler"]=="Version 6.0.2"and rp["toolchain"]["typescript"]=="Version 6.0.2","one exact actual canonical70 report/one compiler")
    texts=[line.removeprefix("# R93_PCD_ORGANIZED_WEB ")for line in match[0].splitlines()if line.startswith("# R93_PCD_ORGANIZED_WEB ")]
    witness=dict(sourceFixtureSha256="3988da18f0dcfa3d2ed3ba11557112993d344d614f435f3325b9244a95fd3138",installedFixtureSha256="d9feb0c37b0308a31c7e392666e339a06aa6d574b1beee0db67ae7444b1d21c7",literalReplacements=6,inverseExact=True,tests=8,markers=a,markerRowsSha256=H(C(a)),rawMarkerSha256=H("\n".join(texts).encode()),allEightExact=True,retainedOldReferenceExact=True,bothCpuCapableEntries=True,allSixWireForms=True,all18DimensionDenials=True,all15TypedBodyDenials=True,flattenedInRecordOrder=True,noGridMetadata=True,noNewAbiOrTypes=True)
    need(len(texts)==8 and rp["pcdOrganizedWitness"]==witness,"actual one canonical installed PCD witness literal")
    result=dict(allExact=True,sourceTests=8,installedTests=8,currentRawRows=8,sourceAndInstalledAll8Exact=True,oldHealthyRawExact=True,allOldControlFieldsExact=True,allOldDesiredWiresExact=True,priorNode=pr,ownerFixture=M((r/F).read_bytes()),sourceSdkLog=M(sdk),sourceSdkExit=M(se),installedNpmLog=M(npm),installedNpmExit=M(ne),installedTap=M(match[0].encode()),canonicalArchive=M(ar),canonicalReport=M(report),sdkEmission=M(em),packageMembers=70,rawRows=a,rawRowsSha256=H(C(a)),rawMarkerSha256=witness["rawMarkerSha256"],newWebRuntimeByOwner=False,newPackByOwner=False,newTypeScriptSurface=False)
    return result,set()
def run_native(r,o,w,native,official,tar,verify):
    if verify:
        rows=replay_manifest(o,"native");p=source(r);need(load(rows["source-pin.json"])==p,"literal current source")
        v,keys=current_native(r,o,w,native,official,tar,rows);keys.update(("source-pin.json","summary.json","manifest.json","final-status.txt"));need(set(rows)==keys and load(rows["summary.json"])==dict(classification="no_gap_observed",lane="native",failedGuards=[],**v),"all current actual native hard join")
        print("R93 organized PCD corrected native PASS",len(rows));return 0
    need(not o.exists()and not w.exists()and not o.is_relative_to(r)and not w.is_relative_to(r),"fresh isolated native evidence/work");o.mkdir(parents=True);rc=1
    try:
        p=source(r);dump(o/"source-pin.json",p);v,_=current_native(r,o,w,native,official,tar,None);need(not checkout_status(r,False),"clean after actual")
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="native",failedGuards=[],**v));rc=0
    except Exception as ex:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(ex).__name__,error=str(ex)))
    finally:(o/"final-status.txt").write_bytes(git(r,"status","--porcelain","--untracked-files=all"));manifest(o,"native")
    print((o/"summary.json").read_text(),end="");return rc
def run_web(r,e,node,setup,verify):
    o=e/"pcd-organized"
    if verify:
        rows=files(o);need(load(rows["manifest.json"])==dict(lane="web",files=mm({n:b for n,b in rows.items()if n!="manifest.json"})),"complete current Web owner raw manifest")
        p=source(r,True);need(load(rows["source-pin.json"])==p,"exact current generated/source status")
        v,keys=current_web(r,e,node,setup,o,rows);keys.update(("source-pin.json","pcd-organized-join.json","manifest.json"))
        need(set(rows)==keys and C(load(rows["pcd-organized-join.json"]))==C(v),"all exact current fresh Web owner hard join")
        print("R93 organized PCD corrected shared Web PASS",len(rows));return 0
    need(not o.exists(),"fresh owner Web evidence");o.mkdir(parents=True);rc=1
    try:
        p=source(r,True);dump(o/"source-pin.json",p);v,_=current_web(r,e,node,setup,o,None);dump(o/"pcd-organized-join.json",v);rc=0
    except Exception as ex:dump(o/"failure.json",dict(classification="inconclusive",type=type(ex).__name__,error=str(ex)))
    finally:manifest(o,"web")
    print("R93 organized PCD shared Web observer",("PASS"if rc==0 else"INCONCLUSIVE"));return rc
def main():
    a=argparse.ArgumentParser();a.add_argument("mode",choices=("source","run-native","verify-native","run-web","verify-web"))
    for n in ("repo","out","work","old-native","old-official","tar","old-node","old-setup","evidence"):a.add_argument("--"+n,type=Path,required=n=="repo")
    x=a.parse_args();r=x.repo.resolve()
    if x.mode=="source":print(json.dumps(source(r),sort_keys=True));return
    if x.mode.endswith("native"):sys.exit(run_native(r,x.out.resolve(),x.work.resolve(),x.old_native.resolve(),x.old_official.resolve(),x.tar.resolve(),x.mode.startswith("verify")))
    sys.exit(run_web(r,x.evidence.resolve(),x.old_node.resolve(),x.old_setup.resolve(),x.mode.startswith("verify")))
if __name__=="__main__":main()
