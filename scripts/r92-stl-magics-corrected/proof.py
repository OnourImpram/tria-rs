#!/usr/bin/env python3
"""R92 corrected Magics STL proof: actual native + one shared fresh Web/canonical pack."""
import argparse,hashlib,io,json,os,re,runpy,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
HERE=Path("scripts/r92-stl-magics-corrected")
G=Path("scripts/verify-r92-stl-magics-export.py")
PG=Path("scripts/verify-r91-ply-connectivity.py")
F=Path("packages/tria-web/test/r92-stl-magics-export.test.mjs")
T=Path("packages/tria-web/test/r92-stl-magics-export.types.ts")
ROOT_GUARD=Path("scripts/r92-corrected-root/verify.sh")
HOST="/home/runner/work/tria-rs/tria-rs"
TEMP="/home/runner/work/_temp"
OLD_WORK=TEMP+"/r92-stl-magics-old-native-work"
OLD_INSTALLED=TEMP+"/r92-stl-magics-old-installed"
OLD_COMPILER=TEMP+"/r92-old-ts/node_modules/typescript/bin/tsc"
CORE="crates/tria-geometry/tests/r92_stl_magics_export.rs"
RAW="crates/tria-wasm/src/geometry/r92_stl_magics_export_tests.rs"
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
    for v in (base,can,pre,norm,p["canonicalV1"],p["oldV2Helper"]):need(re.fullmatch("[0-9a-f]{40}",v["commit"])and git(r,"rev-parse",v["commit"]+"^{tree}").decode().strip()==v["tree"],"immutable exact source tree")
    for a,b in ((base["commit"],can["commit"]),(base["commit"],p["canonicalV1"]["commit"]),(can["commit"],pre["commit"]),(pre["commit"],norm["commit"]),(norm["commit"],h),(can["commit"],p["oldV2Helper"]["commit"])):
        need(git(r,"show","-s","--format=%P",b).decode().strip()==a,"exact sole source parent")
    f=p["formatter"];need(type(f["run"])is int and type(f["artifact"])is int and re.fullmatch("[0-9a-f]{64}",f["receiptSha256"])and H((r/f["rowsPath"]).read_bytes())==f["rowsSha256"],"admitted actual formatter receipt/rows")
    fmt={x["path"]:x for x in rd(r/f["rowsPath"])};need(len(fmt)==f["rowCount"],"exact root formatter complete path rows")
    need(set(p["canonicalFixtures"])==set(p["normalizedFixtures"])and len(p["canonicalFixtures"])==9,"all nine frozen owner additions")
    for n,v in p["canonicalFixtures"].items():
        a=direct(r,can["commit"],n);b=direct(r,norm["commit"],n)
        need(M(a)==v and a==direct(r,pre["commit"],n)and M(b)==p["normalizedFixtures"][n]and b==direct(r,h,n)==(r/n).read_bytes(),"frozen fixture and admitted normalized bytes "+n)
        if a!=b:
            x=fmt[n];need(n.endswith(".rs")and x["changed"]and (x["before_bytes"],x["before"],x["after_bytes"],x["after"])==(len(a),H(a),len(b),H(b)),"only exact actual formatter change "+n)
    for n,v in p["oldRetainedInputs"].items():need(M(direct(r,base["commit"],n))==v and direct(r,base["commit"],n)==direct(r,can["commit"],n),"exact prior retained source "+n)
    for n,v in p["oldRegistrations"].items():
        a=direct(r,base["commit"],n);b=direct(r,can["commit"],n)
        need(M(a)==v["base"]and M(b)==v["canonical"]and b==a+v["literalAdded"].encode()and direct(r,pre["commit"],n).endswith(v["literalAdded"].encode()),"exact old test-only registration suffix preserved before formatter "+n)
    need(set(p["currentInputs"])==set(p["oldRetainedInputs"])|set(p["canonicalFixtures"])|set(p["oldRegistrations"])|set(p["productPaths"]),"complete owner input closure")
    for n,v in p["currentInputs"].items():
        b=direct(r,norm["commit"],n);need(M(b)==v and b==direct(r,h,n),"exact normalized owned source "+n)
        if not web or n not in p["webGeneratedPaths"]:need((r/n).read_bytes()==b,"literal current normalized disk "+n)
    need(M((r/HERE/"old-v2-independent.json").read_bytes())==p["oldIndependentReceipt"] and M((r/HERE/"old-v1-independent.json").read_bytes())==p["oldV1IndependentReceipt"],"exact old V2 and V1 independent actual scope")
    return dict(head=h,tree=t,postWeb=web,checkoutStatus=checkout_status(r,web),**p)
def guard(r):return runpy.run_path(str(r/G),run_name="frozen_r92_stl_magics_corrected")
def record(o,rows,n,v):
    if rows is None:dump(o/n,v)
    else:need(C(load(rows[n]))==C(v),"literal replay receipt "+n)
    return M((o/n).read_bytes())
def prior_archive(r,kind,folder):
    p=rd(r/HERE/"source-pins.json");i=rd(r/HERE/"old-v2-independent.json");x=i["lanes"][kind];m=files(folder)
    need(mm(m)==x["members"]and len(m)==x["memberCount"]and x["allCRC"]and x["allManifestLiteral"],"all previously admitted actual V2 original raw "+kind)
    need(load(m["manifest.json"])["files"]==mm({n:b for n,b in m.items()if n!="manifest.json"}),"exact old full member manifest")
    if kind!="setup":
        h=p["oldV2Helper"];old=dict(head=h["commit"],tree=h["tree"],**load(direct(r,h["commit"],"scripts/r92-stl-magics-old/source-pins.json")))
        need(load(m["source-pin.json"])==old and not m["final-status.txt"],"literal original V2 historical source and clean status")
    return m,x
def prior_native(r,folder,official,tar):
    g=guard(r);pg=runpy.run_path(str(r/PG),run_name="pure_r91_ply_retained");d,i=prior_archive(r,"native",folder);p=rd(r/HERE/"source-pins.json");v1=rd(r/HERE/"old-v1-independent.json")
    z=load(d["prior-v1-native-official-join.json"]);need(z["originalV1FailureRetained"]and z["originalV1MissingProofNotAdmitted"]and z["priorOfficialPureReplay"]and not z["newOfficialRuntime"]and z["originalNative"]==v1["observations"]["native"]and z["originalOfficial"]==v1["observations"]["official"],"immutable earlier actual V1 failure and real official positive")
    ref=files(official);q=v1["observations"]["official"];need(mm(ref)==q["members"]and len(ref)==14 and load(ref["manifest.json"])["files"]==mm({n:b for n,b in ref.items()if n!="manifest.json"})and not ref["final-status.txt"],"all14 genuine original official proof members")
    b=tar.read_bytes();need(M(b)==q["inner"],"same exact shared r188 source")
    official_actual=g["official"](ref["oracle.stdout"].decode(),ref["oracle.stderr"].decode(),int(ref["oracle.exit"]),b);need(official_actual==q["actualTwoPositiveReference"]==load(ref["oracle.receipt.json"])and q["actualProviderHardJoin"]and len(official_actual["actual"]["results"])==2,"actual prior two reference parser results, no new runtime")
    old={};raw={};ret={}
    for name in i["commands"]:
        a,e,c=(d[name+k]for k in (".stdout",".stderr",".exit"));rc=int(c)
        if name.endswith("-compile"):
            lane="core"if "-core-"in name else "raw";x=g["missing"](a.decode(),e.decode(),rc,lane)
            sp,=[s for s in x["diagnostic"]["spans"]if s["is_primary"]];src=direct(r,p["canonical"]["commit"],CORE if lane=="core"else RAW);ls=src.splitlines(keepends=True)
            start=sum(map(len,ls[:sp["line_start"]-1]))+sp["column_start"]-1;end=sum(map(len,ls[:sp["line_end"]-1]))+sp["column_end"]-1
            need((sp["byte_start"],sp["byte_end"])==(start,end)and src[start:end]==(b"tria_geometry::to_stl_magics_bounded"if lane=="core"else b"export_geometry_stl_magics"),"actual old sole primary exact original preformat bytes")
        elif name.endswith("-ply-retained"):
            x=pg["native"](a.decode(),e.decode(),rc,"corrected");ret[name]=x
        else:
            lane="core-healthy"if "-core-"in name else "raw-old";x=g["native"](a.decode(),e.decode(),rc,lane);raw[name]=x["rows"]
        need(C(x)==C(load(d[name+".receipt.json"])),"actual old V2 raw result literal "+name);old[name]=x
    need(len(old)==14 and len(raw)==6 and len(ret)==2 and all(sum(map(len,x["markers"].values()))==40 for x in ret.values()),"exact old V2 six compile red, six healthy and prior PLY6")
    j=load(d["native-join.json"]);need(j==i["scope"]and j["actualCoreMissing"]==2 and j["actualRawMissing"]==4 and j["actualCoreHealthy"]==2 and j["actualRawHealthy"]==4 and j["actualPriorPlyHealthy"]==6 and j["allHealthyRawExact"]and j["sourceRestored"],"actual native prior scope")
    return raw,ret,official_actual,dict(allExact=True,oldV2Native=i["original"],oldV1FailureRetained=True,oldV1Official=q["archive"],priorOfficialActual=official_actual,oldV2Independent=p["oldIndependentReceipt"],newOfficialRuntime=False,newOldRuntime=False)
def prior_node(r,node,setup):
    g=guard(r);n,i=prior_archive(r,"node",node);s,si=prior_archive(r,"setup",setup);p=rd(r/HERE/"source-pins.json");old=rd(r/HERE/"old-v1-independent.json")
    h=load(n["prior-v1-node-join.json"]);need(h["originalV1FailureRetained"]and h["originalV1MissingProofNotAdmitted"]and h["originalNode"]==old["observations"]["node"]and h["priorFourStrictNotRun"],"exact first V1 failure retained")
    q=load(s["prior-fresh-verified.json"]);need(load(s["setup-join.json"])==dict(allExact=True,prior=q,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False)and q["priorRawMembers"]==106 and q["priorPackageMembers"]==70 and load(n["prior-package.json"])==q and load(n["installed-before.json"])==load(n["installed-after.json"])==q["priorPackageFiles"],"exact prior real 106/70 and old installed package immutability")
    results={}
    for k in ("source","installed"):
        x=g["web"](n[k+".stdout"].decode(),n[k+".stderr"].decode(),int(n[k+".exit"]),"old","tap");need(C(x)==C(load(n[k+".receipt.json"])),"old actual full eight scoped markers "+k);results[k]=x
    for k in ("source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext"):
        x=g["types"](n[k+".stdout"].decode(),n[k+".stderr"].decode(),int(n[k+".exit"]),"old");need(x==load(n[k+".receipt.json"])and x["exit"]==2,"old four precise strict diagnostics")
    rows=results["source"]["markers"];need(rows==results["installed"]["markers"]and len(rows)==8 and results["source"]["passed"]==2 and results["source"]["failed"]==6 and M(C(rows))==i["sourceMarkersCanonical"],"all exact actual V2 old source and installed rows")
    return rows,dict(allExact=True,oldV2Node=i["original"],oldV2Setup=si["original"],oldV1FailureRetained=True,oldV2Independent=p["oldIndependentReceipt"],oldPriorMembers=106,oldPackageMembers=70,oldSourceHealthy=2,oldSourceMissing=6,oldInstalledHealthy=2,oldInstalledMissing=6,oldFourStrictMissingOnly=True,oldRawRowsSha256=H(C(rows)),newOldRuntime=False)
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
    g=guard(r);pg=runpy.run_path(str(r/PG),run_name="r92_current_prior_ply");old,ret,ref,pr=prior_native(r,native,official,tar)
    record(o,rows,"prior-join.json",pr);keys=check_tools(r,o,rows,"native");keys.add("prior-join.json");digests={};core=[];desired=[];raw=[];ply=[]
    def step(n,argv,checker):
        a,b,c=execute_or_replay(r,o,rows,n,argv);x=checker(a.decode(),b.decode(),c);digests[n]=record(o,rows,n+".receipt.json",x);keys.update(n+k for k in (".stdout",".stderr",".exit",".command.json",".receipt.json"));return x
    def core_args(q,n):return ["cargo","test","--locked","--target-dir",str(w/"core-target"),"-p","tria-geometry"]+(["--release"]if q=="release"else[])+["--test",n]
    def raw_args(f,q):return ["cargo","test","--locked","--target-dir",str(w/"wasm-target"),"--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if f=="assets"else[])+(["--release"]if q=="release"else[])
    for q in ("debug","release"):
        n=q+"-core-healthy";x=step(n,core_args(q,"r92_stl_magics_export_controls")+["--","--show-output","--test-threads=1"],lambda a,b,c:g["native"](a,b,c,"core-healthy"))
        need(x["rows"]==old[n],"literal old V2 healthy core legacy signed-zero wire "+q);core.append(x["rows"])
        x=step(q+"-core-desired",core_args(q,"r92_stl_magics_export")+["--","--show-output","--test-threads=1"],lambda a,b,c:g["native"](a,b,c,"core-desired"));need(x["passed"]==3,"all three genuine current native desired tests");desired.append(x["rows"])
        n=q+"-ply-retained";x=step(n,core_args(q,"r91_ply_connectivity")+["--","--test-threads=1","--nocapture"],lambda a,b,c:pg["native"](a,b,c,"corrected"))
        need(C(x["markers"])==C(ret[n]["markers"])and C(x["names"])==C(ret[n]["names"])and x["passed"]==3,"all40 actual prior PLY unchanged");ply.append(x["markers"])
        need(not checkout_status(r,False),"clean native source after core lane")
    for f in ("base","assets"):
        for q in ("debug","release"):
            n=f+"-"+q+"-raw-current";x=step(n,raw_args(f,q)+["geometry::r92_stl_magics_export","--","--show-output","--test-threads=1"],lambda a,b,c:g["native"](a,b,c,"raw-current"))
            need(x["passed"]==3 and x["rows"]["healthy"]==old[f+"-"+q+"-raw-healthy"]["healthy"],"whole literal old V2 raw healthy packet/frame/depth/GLB/PLY "+n);raw.append(x["rows"])
            need(not checkout_status(r,False),"no test projection or mutation")
    need(len(digests)==10 and len(raw)==4 and all(x==raw[0]for x in raw)and core[0]==core[1]and desired[0]==desired[1]and C(ply[0])==C(ply[1]),"all four current raw and both core/Ply profiles literal")
    actual_reference={x["case"]:x["wire"]for x in ref["actual"]["results"]}
    need(actual_reference=={k:desired[0]["owned"][k]for k in ("colored","transparent")}=={k:raw[0]["owned"][k]for k in ("colored","transparent")},"actual current owned native/raw bytes equal exact authored positive prior official parser wires")
    comp=dict(allExact=True,oldCoreHealthy=2,oldCoreMissing=2,oldRawHealthy=4,oldRawMissing=4,currentCoreHealthy=2,currentCoreDesired=6,currentRawHealthy=4,currentRawDesired=8,currentRetainedPly=6,all40PlyRawEach=True,allNativeRawProfilesExact=True,oldHealthyRawExact=True,currentGoldEqualsPriorOfficialActualWires=True,priorV1NativeNodeFailureRetained=True,newOfficialRuntime=False,newOldRuntime=False,noProjection=True,results=digests)
    record(o,rows,"native-comparison.json",comp);keys.add("native-comparison.json");return comp,keys
def current_web(r,e,node,setup,o,rows):
    g=guard(r);old,pr=prior_node(r,node,setup)
    sdk=(e/"sdk.log").read_bytes();se=(e/"sdk.exit").read_bytes();npm=(e/"npm-consumer.log").read_bytes();ne=(e/"npm-consumer.exit").read_bytes()
    need(se==ne==b"0\n","one real source SDK and canonical NPM consumer success")
    spec=sdk.decode();installed=npm.decode()
    names=[x[1]for line in spec.splitlines()if (x:=re.fullmatch(r"[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)",line))]
    need(len(names)==867,"exact complete source SDK total")
    sr=g["web"](spec,"",0,"corrected","spec")
    blocks=[m.group(0)for m in re.finditer(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",installed)]
    need(len(blocks)==66 and sum(len(re.findall(r"(?m)^ok \d+ - [^\n]+$",x))for x in blocks)==499 and all(not re.search(r"(?m)^not ok ",x)for x in blocks),"exact complete installed TAP66/499")
    match=[x for x in blocks if "CPU: R92 existing STL Magics colored import and legacy export"in x];need(len(match)==1,"exact one canonical installed STL8 TAP block")
    pk=g["web"](match[0],"",0,"corrected","tap");a,b=sr["markers"],pk["markers"]
    need(a==b and sr["names"]==pk["names"]and len(a)==8 and sr["passed"]==pk["passed"]==8,"literal current source and installed all eight")
    oldhealthy=[x for x in old if x["case"]=="healthy"];healthy=[x for x in a if x["case"]=="healthy"]
    fields=lambda v:[{k:x[k]for k in ("entry","gold","control")}for x in v]
    need(healthy==oldhealthy and fields(a)==fields(old)and H(C(healthy))=="d3ed7b80ab06243a89892b0bef509e1b7bd00b3f5cb3538c953b600bc40cd052"and H(C(fields(a)))=="ca8393181f61d8c9371051bd1b1119a66611f7fcf03018aa7755370e6aac0de6","exact previously admitted healthy raw and all eight pre-existing control fields")
    ar=(e/"npm/tria-rs-web-1.0.0.tgz").read_bytes();report=(e/"npm/web-package-report.json").read_bytes();rp=load(report);em=(e/"sdk-emission.json").read_bytes();emj=load(em);members={}
    with tarfile.open(fileobj=io.BytesIO(ar),mode="r:gz")as t:
        for x in t:
            safe(x.name);need(x.isfile()and x.name.startswith("package/"),"canonical regular package member")
            n=x.name[8:];safe(n);need(n.casefold()not in {k.casefold()for k in members},"distinct canonical package paths");v=t.extractfile(x).read();need(len(v)==x.size,"whole tar member extent");members[n]=M(v)
    need(len(members)==70 and rp["archiveBytes"]==len(ar)and rp["archiveSha256"]==H(ar)and {x["path"]:dict(bytes=x["bytes"],sha256=x["sha256"])for x in rp["files"]}==members and emj["compiler"]=="Version 6.0.2"and rp["toolchain"]["typescript"]=="Version 6.0.2","actual canonical70/report/one emitted compiler")
    texts=[line.removeprefix("# R92_STL_MAGICS_WEB ")for line in match[0].splitlines()if line.startswith("# R92_STL_MAGICS_WEB ")]
    types=dict(fixtureSha256=H((r/T).read_bytes()),resolutions=["Bundler","NodeNext"])
    witness=dict(sourceFixtureSha256="a3dfc1d075ebeee9f3f55be82b57e381277de8308fed91433c3336ba52b31c75",installedFixtureSha256="cc9421074f517eaedd8202d2b5a4f67f2859717c56bc670c0bff72b1354ff79d",literalReplacements=6,inverseExact=True,tests=8,gold=a[0]["gold"],control=a[0]["control"],markers=a,markerRowsSha256=H(C(a)),rawMarkerSha256=H("\n".join(texts).encode()),retainedOldReferenceExact=True,bothCpuCapableEntries=True,ownedLocalMagicsBinaryStl=True,noCoercionOrIdConsumption=True,explicitFileByteBudget=8388608,storedVertexLimit=250000,noOtherColorConventionOrRendererParity=True,types=types)
    need(len(texts)==8 and rp["stlMagicsExportWitness"]==witness,"literal one installed witness and both actual packed strict resolutions")
    # Use only the already installed canonical fresh SDK compiler. The two
    # focused source noEmit commands run once; the hard gate merely reparses.
    compiler=r/"packages/tria-web/node_modules/typescript/bin/tsc";strict={};keys=set()
    for mode,module in (("Bundler","ESNext"),("NodeNext","NodeNext")):
        n="source-type-"+mode;cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=mode,lib=["ES2022","DOM"],strict=True,skipLibCheck=False,noEmit=True,types=[],allowImportingTsExtensions=True,paths={"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")]}),files=[str(r/T)])
        record(o,rows,n+".json",cfg);keys.add(n+".json")
        x,y,c=execute_or_replay(r,o,rows,n,["node",compiler,"--project",o/(n+".json"),"--pretty","false"],r)
        z=g["types"](x.decode(),y.decode(),c,"corrected");record(o,rows,n+".receipt.json",z);keys.update(n+k for k in (".stdout",".stderr",".exit",".command.json",".receipt.json"));strict[mode]=dict(config=M((o/(n+".json")).read_bytes()),receipt=z)
    need(len(strict)==2 and all(x["receipt"]["exit"]==0 for x in strict.values()),"both actual focused source strict resolutions")
    result=dict(allExact=True,sourceTests=8,installedTests=8,currentRawRows=8,sourceAndInstalledAll8Exact=True,oldHealthyRawExact=True,allOldControlFieldsExact=True,sourceStrictModes=["Bundler","NodeNext"],installedStrictModes=["Bundler","NodeNext"],sourceStrict=strict,priorNode=pr,ownerFixture=M((r/F).read_bytes()),ownerTypeFixture=M((r/T).read_bytes()),sourceSdkLog=M(sdk),sourceSdkExit=M(se),installedNpmLog=M(npm),installedNpmExit=M(ne),installedTap=M(match[0].encode()),canonicalArchive=M(ar),canonicalReport=M(report),sdkEmission=M(em),packageMembers=70,rawRows=a,rawRowsSha256=H(C(a)),rawMarkerSha256=witness["rawMarkerSha256"],priorV1FailureRetained=True,newWebRuntimeByOwner=False,newPackByOwner=False,oneCurrentCompiler=True)
    return result,keys
def run_native(r,o,w,native,official,tar,verify):
    if verify:
        rows=replay_manifest(o,"native");p=source(r);need(load(rows["source-pin.json"])==p,"literal current source")
        v,keys=current_native(r,o,w,native,official,tar,rows);keys.update(("source-pin.json","summary.json","manifest.json","final-status.txt"));need(set(rows)==keys and load(rows["summary.json"])==dict(classification="no_gap_observed",lane="native",failedGuards=[],**v),"all current actual native hard join")
        print("R92 Magics STL corrected native PASS",len(rows));return 0
    need(not o.exists()and not w.exists()and not o.is_relative_to(r)and not w.is_relative_to(r),"fresh isolated native evidence/work");o.mkdir(parents=True);rc=1
    try:
        p=source(r);dump(o/"source-pin.json",p);v,_=current_native(r,o,w,native,official,tar,None);need(not checkout_status(r,False),"clean after actual")
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="native",failedGuards=[],**v));rc=0
    except Exception as ex:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(ex).__name__,error=str(ex)))
    finally:(o/"final-status.txt").write_bytes(git(r,"status","--porcelain","--untracked-files=all"));manifest(o,"native")
    print((o/"summary.json").read_text(),end="");return rc
def run_web(r,e,node,setup,verify):
    o=e/"stl-magics-export"
    if verify:
        rows=files(o);need(load(rows["manifest.json"])==dict(lane="web",files=mm({n:b for n,b in rows.items()if n!="manifest.json"})),"complete current Web owner raw manifest")
        p=source(r,True);need(load(rows["source-pin.json"])==p,"exact current generated/source status")
        v,keys=current_web(r,e,node,setup,o,rows);keys.update(("source-pin.json","stl-magics-export-join.json","manifest.json"))
        need(set(rows)==keys and C(load(rows["stl-magics-export-join.json"]))==C(v),"all exact current fresh Web owner hard join")
        print("R92 Magics STL corrected shared Web PASS",len(rows));return 0
    need(not o.exists(),"fresh owner Web evidence");o.mkdir(parents=True);rc=1
    try:
        p=source(r,True);dump(o/"source-pin.json",p);v,_=current_web(r,e,node,setup,o,None);dump(o/"stl-magics-export-join.json",v);rc=0
    except Exception as ex:dump(o/"failure.json",dict(classification="inconclusive",type=type(ex).__name__,error=str(ex)))
    finally:manifest(o,"web")
    print("R92 Magics STL shared Web observer",("PASS"if rc==0 else"INCONCLUSIVE"));return rc
def main():
    a=argparse.ArgumentParser();a.add_argument("mode",choices=("source","run-native","verify-native","run-web","verify-web"))
    for n in ("repo","out","work","old-native","old-official","tar","old-node","old-setup","evidence"):a.add_argument("--"+n,type=Path,required=n=="repo")
    x=a.parse_args();r=x.repo.resolve()
    if x.mode=="source":print(json.dumps(source(r),sort_keys=True));return
    if x.mode.endswith("native"):sys.exit(run_native(r,x.out.resolve(),x.work.resolve(),x.old_native.resolve(),x.old_official.resolve(),x.tar.resolve(),x.mode.startswith("verify")))
    sys.exit(run_web(r,x.evidence.resolve(),x.old_node.resolve(),x.old_setup.resolve(),x.mode.startswith("verify")))
if __name__=="__main__":main()
