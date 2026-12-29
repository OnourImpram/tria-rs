#!/usr/bin/env python3
"""R94 explicit bounded PLY edge export: old actual observation and pure hard replay."""
import argparse,hashlib,io,json,os,re,runpy,subprocess,sys,tarfile,traceback
from pathlib import Path,PurePosixPath
HERE=Path("scripts/r94-ply-edge-export-old")
SHARED=Path("scripts/r94-sdk-texture-material-uses-old/verify_prior_fresh.py")
F=Path("packages/tria-web/test/r94-ply-edge-export.test.mjs")
T=Path("packages/tria-web/test/r94-ply-edge-export.types.ts")
G=Path("scripts/verify-r94-ply-edge-export.py")
CORE="crates/tria-geometry/tests/r94_ply_edge_export.rs"
RAW="crates/tria-wasm/src/geometry/r94_ply_edge_export_tests.rs"
GEO="crates/tria-wasm/src/geometry.rs"
TEX="crates/tria-wasm/src/textures.rs"
REG={
 GEO:(b"#[cfg(test)]\nmod r94_ply_edge_export_tests;\n",b"mod r94_ply_edge_export_controls;"),
 TEX:(b"#[cfg(test)]\nmod r94_texture_material_uses_tests;\n",b"mod r94_texture_material_uses_controls;")}
FIXTURES={CORE,RAW,str(F),str(T),str(G),
 "crates/tria-geometry/tests/r94_ply_edge_export_controls.rs",
 "crates/tria-geometry/tests/r94_ply_edge_export_support/mod.rs",
 "crates/tria-wasm/src/geometry/r94_ply_edge_export_controls.rs",
 "scripts/r94-ply-edge-export-expected.json","scripts/r94-ply-edge-export-oracle.py","scripts/r94-ply-edge-export-official.mjs"}
FROZEN={'crates/tria-geometry/tests/r94_ply_edge_export.rs': {'bytes': 5135, 'sha256': '0cbcfc4b394be5fe01f3a45e1e99c6ace76b05353cc73ba50702ed3acd5382d9'}, 'crates/tria-geometry/tests/r94_ply_edge_export_controls.rs': {'bytes': 1941, 'sha256': 'e61bb0b50530c614534d351dd8828e8d50bba9e601d985fa00d196bb258bb7b2'}, 'crates/tria-geometry/tests/r94_ply_edge_export_support/mod.rs': {'bytes': 3731, 'sha256': '50326798003bfd400f27c5affbb773216594ad240b031637e0df3f67319f3e5d'}, 'crates/tria-wasm/src/geometry/r94_ply_edge_export_controls.rs': {'bytes': 5038, 'sha256': 'd2020014a255e527d4b1cca3de643b83c6830404dbe01208a876d67c5ff7af7e'}, 'crates/tria-wasm/src/geometry/r94_ply_edge_export_tests.rs': {'bytes': 3957, 'sha256': 'b193ccefaed3883fd52024d0f8378cfedd1732ea2730760b45060b8db6eb1644'}, 'packages/tria-web/test/r94-ply-edge-export.test.mjs': {'bytes': 12204, 'sha256': '99304a648547033188ea1edd6e100e3b2860c6b6672d356cc208d49c1dd2b556'}, 'packages/tria-web/test/r94-ply-edge-export.types.ts': {'bytes': 712, 'sha256': '8c98bcca7cb10aa907a844f0d0302af61a099b20d8942344073fa3aed3e30033'}, 'scripts/r94-ply-edge-export-expected.json': {'bytes': 7143, 'sha256': '9d83d134856effe2a62e37eb54b4d5870b6eff355af2a611f1fbac444a3687fc'}, 'scripts/r94-ply-edge-export-official.mjs': {'bytes': 2121, 'sha256': '1a489baaf6c42807cf5be9a3766a9e179869715eeb37c608c0fcc6ec0ea1b83c'}, 'scripts/r94-ply-edge-export-oracle.py': {'bytes': 2698, 'sha256': '7ccb081cc4b46b56477d58b017641be448355b76e5012a15e8d302cc64206fa9'}, 'scripts/verify-r94-ply-edge-export.py': {'bytes': 16466, 'sha256': '7c342c379adb1c6d612258cc218c1755e072ea2fe82eebf38b21ed846011d547'}}
SHARED_SHA="545f233a4872155be10121077885151616c9a82a0f16c4e718885f3ed7ec0212"
BASE={"commit":"3b525c95b7b272b73f0997abf4ec4d05ad6b2012","tree":"cf855da086c16c0bd4e1155e61cb7d9a460918e1","qualityRun":52522379645,"qualityJob":162494802952,"distributionReceipt":{"bytes":2003420,"sha256":"67d2e438c9f4b6d772a9e4dda8d7cf781344e2e95860a844e907f0c77b0f0484"},"sdkReceipt":{"bytes":36475,"sha256":"438996649311c02989bab427761e08753aa4886659cd885282b93ff6f86d828d"}}
PRIOR={"artifact":{"bytes":6695776,"sha256":"e27bf44b34204de08596e3ddca0073912a5fb9a1f73a51a5e12a150087e8953f"},"artifactId":18138124708,"attempt":1,"conclusion":"success","helper":"0aa3a94d5da6ee08b0080fe04f8872b22152246b","helperTree":"aacf8c2cea5d39516aaab2123ce5f357cf4bda41","job":162444887390,"log":{"bytes":3815615,"sha256":"45fb549d45186547687037a6810b9e803eaf4904d5b1254b10302ec3a3c153e1"},"run":52507580669}
PRIOR_NATIVE={"run":52507580669,"job":162445144631,"artifact":18138607828,"conclusion":"success","original":{"bytes":118356,"sha256":"44b87f8664966b23bbfc0a61ac44ed2fa39c00e63728a2739a32da1589c5d6ae"},"independentReceipt":{"bytes":279182,"sha256":"b9ef4ae7bbbff2d042713e2a86fc6973f8102be3fca4e7a54a33a5c7c646aefd"},"scope":"Historical admitted R93 organized PCD, source retained, no native rerun by this owner."}
ARCHIVE="dist/r93-combined-fresh-web/npm/tria-rs-web-1.0.0.tgz"
PRIOR_JOIN={"priorActualOrigin":PRIOR,"priorRawMembers":102,"priorPackageMembers":70,"priorIndependentMainReceipt":BASE["sdkReceipt"],"priorCanonicalArchive":{"bytes":3284234,"sha256":"c41db02ecc569d07b25dedfc6697a24f70464bc6a7d22689574d468336e13b07"},"priorCanonicalReport":{"bytes":1541200,"sha256":"2395fd73e47de27aacca482d0e317ea689e99ccc9e12bab2ab588483d381cec5"},"priorActualEmission":{"bytes":3846,"sha256":"af99b27d6f54882f832eb3cf537df3f555b1eb8db188815fd9d7abb9e2386a36"},"priorActualStrict":{"bytes":6362,"sha256":"fd05ff6415620e65d8743a7345be0cfc25ab02dbc065563a9da10f7270c84237"},"priorMarkerGroups":56,"priorWitnesses":70,"priorLessons":9,"priorInputCount":383,"priorOutputCount":11}
PRIOR_JOIN.update({'priorInventorySha256': 'd8baacde9ec110f33ea5739655513ad3b569da1ee39575c564fd714db0e8d77a', 'priorInventoryMapSha256': '78fd51d37f5b9b2f8833b222727102dc9e04218fda39b96d23405f7bb2440c4b', 'priorR91V2PureSupplementRetained': True, 'priorR92FreshProducerSuccess': True, 'priorR92OldV1FailureRetained': True, 'priorR92OldV2CarryforwardRetained': True, 'priorR92OrdinaryV1FailureRetained': True, 'priorR93OldWholeSuccess': True})
PRIOR_RECEIPT={"bytes":1148690,"sha256":"5cc72d87e797bd5a1fb1122f25c0623f4056e6612b580c43fad306a3eae04b64"}
ROUTES=[(b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),(b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm/tria_wasm.js"'),(b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),(b'"../wasm/tria_wasm_bg.wasm"',b'"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"'),(b'"../wasm/tria_wasm_gpu_bg.wasm"',b'"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"')]
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda v:json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
ENV={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0","PYTHONDONTWRITEBYTECODE":"1"}
def need(x,m):
    if not x:raise ValueError(m)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def rd(p):return load(p.read_bytes())
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*x):return subprocess.check_output(["git","-C",str(r),*x],env=ENV)
def direct(r,c,n):return git(r,"show",c+":"+str(n))
def status(r):return git(r,"status","--porcelain","--untracked-files=all")
def safe(n):
    p=PurePosixPath(n);need(p.as_posix()==n and not p.is_absolute()and "\\"not in n and all(x not in ("",".","..")for x in n.split("/")),"unsafe raw member "+n)
def files(p):
    need(p.is_dir()and not p.is_symlink(),"existing isolated regular evidence folder")
    d={}
    for x in sorted(p.rglob("*")):
        need(not x.is_symlink()and x.resolve()==x,"unsafe evidence "+str(x))
        if x.is_file():
            n=x.relative_to(p).as_posix();safe(n);d[n]=x.read_bytes()
        else:need(x.is_dir(),"regular evidence only")
    need(len(d)==len({n.casefold()for n in d}),"distinct raw paths")
    return d
def mm(d):return {n:M(b)for n,b in d.items()}
def retained_names(r,base):
    all_names=git(r,"ls-tree","-r","--name-only",base).decode().splitlines()
    prefixes=("crates/tria-geometry/src/","crates/tria-geometry/tests/","crates/tria-wasm/src/","crates/tria-assets/src/","packages/tria-web/src/","packages/tria-web/wasm/","packages/tria-web/test/r70-","packages/tria-web/test/r77-","packages/tria-web/test/r91-","packages/tria-web/test/r92-","packages/tria-web/test/r93-","scripts/verify-r70-","scripts/verify-r77-","scripts/verify-r91-","scripts/verify-r92-","scripts/verify-r93-")
    named={"Cargo.toml","Cargo.lock","crates/tria/src/lib.rs","crates/tria-geometry/Cargo.toml","crates/tria-wasm/Cargo.toml","crates/tria-wasm/Cargo.lock","crates/tria-assets/Cargo.toml","packages/tria-web/package.json","packages/tria-web/package-lock.json","packages/tria-web/tsconfig.json","scripts/npm_consumer.py"}
    return {n for n in all_names if n not in REG and (n in named or n.startswith(prefixes))}
def source(r):
    p=rd(r/HERE/"source-pins.json");base=p["acceptedMain"];can=p["canonical"]
    need(p["status"]=="BOUND"and base==BASE and re.fullmatch("[0-9a-f]{40}",can["commit"])and re.fullmatch("[0-9a-f]{40}",can["tree"]),"exact accepted main and bound canonical")
    h,t=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(git(r,"show","-s","--format=%P",h).decode().strip()==can["commit"]and git(r,"show","-s","--format=%P",can["commit"]).decode().strip()==base["commit"]and not status(r),"clean helper sole canonical and canonical sole main")
    for x in (can,base):need(git(r,"rev-parse",x["commit"]+"^{tree}").decode().strip()==x["tree"],"exact direct immutable tree")
    old=set(git(r,"ls-tree","-r","--name-only",base["commit"]).decode().splitlines())
    need(p["fixtures"]==FROZEN and set(p["fixtures"])==FIXTURES and not FIXTURES&old and set(p["registrations"])==set(REG),"exact eleven added owner fixtures and two cfg registrations")
    for n,v in p["fixtures"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,can["commit"],n)==direct(r,h,n),"literal frozen owner fixture "+n)
    for n,(reg,healthy)in REG.items():
        z=p["registrations"][n];old_b=direct(r,base["commit"],n);b=(r/n).read_bytes();add=z["literalAppended"].encode()
        need(M(old_b)==z["base"]and M(b)==z["canonical"]and b==old_b+add==direct(r,can["commit"],n)==direct(r,h,n),"exact canonical-only appended test cfg "+n)
        need(b.endswith(reg)and b.count(reg)==1 and healthy in add and z["literalRemoved"].encode()==reg and M(b[:-len(reg)])==z["projected"]and b[:-len(reg)]+reg==b,"literal desired-only projection and healthy retained "+n)
    need(set(p["retained"])==retained_names(r,base["commit"])and len(p["retained"])==p["retainedInputCount"]and len(p["retained"])>=200,"exact deterministic retained native+Web source closure")
    for n,v in p["retained"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,base["commit"],n)==direct(r,can["commit"],n)==direct(r,h,n),"exact retained old source "+n)
    need(p["priorNativeHistorical"]==PRIOR_NATIVE and p["priorFreshIndependentReceipt"]==PRIOR_RECEIPT and p["priorWebJoinPins"]==PRIOR_JOIN and p["priorArchivePath"]==ARCHIVE and H((r/SHARED).read_bytes())==p["priorSharedVerifierSha256"]==SHARED_SHA,"exact historical native/fresh actual provenance and shared verifier")
    return dict(head=h,tree=t,**p)
def guard(r):return runpy.run_path(str(r/G),run_name="frozen_r94_ply_edge_export_pure")
def command(o,rows,n,argv,cwd):
    av=list(map(str,argv));base=n
    if rows is None:
        v=subprocess.run(av,cwd=cwd,env=ENV,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
        b,e,c=v.stdout,v.stderr,v.returncode
        for s,w in ((".stdout",b),(".stderr",e),(".exit",(str(c)+"\n").encode())):(o/(base+s)).write_bytes(w)
        dump(o/(base+".command.json"),dict(argv=av,cwd=str(cwd),exit=c))
    else:
        b,e,c=[rows[base+s]for s in (".stdout",".stderr",".exit")];c=int(c)
        need(rows[base+".exit"]==(str(c)+"\n").encode()and load(rows[base+".command.json"])==dict(argv=av,cwd=str(cwd),exit=c),"exact actual raw command/status "+n)
    return b,e,c
def record(o,rows,n,v):
    if rows is None:dump(o/n,v)
    else:need(C(load(rows[n]))==C(v),"exact derived raw receipt "+n)
def rawrecord(r,o,rows,n,argv,cwd,checker,keys):
    b,e,c=command(o,rows,n,argv,cwd);v=checker(b,e,c);record(o,rows,n+".receipt.json",v);keys.update(n+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"));return v
def tools(r,o,rows,lane):
    keys=set()
    checks=(("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")) if lane=="native" else (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"))
    for n,av,w in checks:
        b,e,c=command(o,rows,n,av,r);need(c==0 and not e and (b.startswith(w)if lane=="native"else b==w),"exact actual pinned tool "+n);keys.update(n+s for s in (".stdout",".stderr",".exit",".command.json"))
    return keys
def missing_exact(r,g,b,e,c,lane):
    z=g["missing"](b.decode(),e.decode(),c,lane);s,=[x for x in z["diagnostic"]["spans"]if x["is_primary"]]
    f=(r/(CORE if lane=="core"else RAW)).read_bytes();lines=f.splitlines(keepends=True)
    start=sum(map(len,lines[:s["line_start"]-1]))+s["column_start"]-1;end=sum(map(len,lines[:s["line_end"]-1]))+s["column_end"]-1
    need((s["byte_start"],s["byte_end"])==(start,end)and f[start:end]==(b"tria_geometry::to_ply_edges_bounded"if lane=="core"else b"export_geometry_ply_edges"),"exact actual primary literal byte offsets")
    return z
def native_result(r,o,w,p,rows):
    keys=tools(r,o,rows,"native");g=guard(r);rec={};core=[];healthy=[]
    if rows is None:need(not w.exists(),"fresh isolated native target directory");w.mkdir(parents=True)
    def argv_core(q,n):return ["cargo","test","--locked","--target-dir",w/"core-target","-p","tria-geometry"]+(["--release"]if q=="release"else[])+["--test",n]
    def argv_raw(f,q):return ["cargo","test","--locked","--target-dir",w/"wasm-target","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if f=="assets"else[])+(["--release"]if q=="release"else[])
    original={n:(r/n).read_bytes()for n in REG};projected={n:b[:-len(REG[n][0])]for n,b in original.items()}
    for n,b in original.items():
        a=p["registrations"][n];need(b==projected[n]+REG[n][0] and REG[n][1] in projected[n]and M(b)==a["canonical"]and M(projected[n])==a["projected"],"exact reciprocal literal inverse "+n)
    proj={n:dict(canonical=M(b),projected=M(projected[n]),literalRemoved=REG[n][0].decode(),inverseExact=True)for n,b in original.items()};record(o,rows,"projections.json",proj);keys.add("projections.json")
    def st(n,modified):
        want="".join(" M "+x+"\n"for x in sorted(modified)).encode()
        if rows is None:
            need(status(r)==want and all((r/x).read_bytes()==(projected[x]if x in modified else original[x])for x in original),"exclusive expected actual cfg projection "+n)
            (o/n).write_bytes(want)
        else:need(rows[n]==want,"literal archived projection status "+n)
        keys.add(n)
    def step(n,argv,fn):
        v=rawrecord(r,o,rows,n,argv,r,fn,keys);rec[n]=v;return v
    try:
        for q in ("debug","release"):
            core.append(step(q+"-core-healthy",argv_core(q,"r94_ply_edge_export_controls")+["--","--show-output","--test-threads=1"],lambda b,e,c:g["native"](b.decode(),e.decode(),c,"core-healthy")))
            step(q+"-core-compile",argv_core(q,"r94_ply_edge_export")+["--no-run","--message-format=json"],lambda b,e,c:missing_exact(r,g,b,e,c,"core"))
            st(q+"-core-status.txt",[])
        if rows is None:(r/TEX).write_bytes(projected[TEX])
        st("other-desired-projection-status.txt",[TEX])
        for f in ("base","assets"):
            for q in ("debug","release"):
                step(f+"-"+q+"-raw-compile",argv_raw(f,q)+["--no-run","--message-format=json"],lambda b,e,c:missing_exact(r,g,b,e,c,"raw"))
                st(f+"-"+q+"-compile-status.txt",[TEX])
        if rows is None:(r/GEO).write_bytes(projected[GEO])
        st("both-desired-projection-status.txt",[GEO,TEX])
        for f in ("base","assets"):
            for q in ("debug","release"):
                healthy.append(step(f+"-"+q+"-raw-healthy",argv_raw(f,q)+["geometry::r94_ply_edge_export_controls::r94_ply_edges_raw_existing_import_and_legacy","--","--show-output","--test-threads=1"],lambda b,e,c:g["native"](b.decode(),e.decode(),c,"raw-old")))
                st(f+"-"+q+"-healthy-status.txt",[GEO,TEX])
    finally:
        if rows is None:
            for n,b in original.items():
                if (r/n).read_bytes()!=b:(r/n).write_bytes(b)
    need(not status(r)and all((r/n).read_bytes()==b==direct(r,p["canonical"]["commit"],n)for n,b in original.items()),"complete original canonical restored")
    need(len(rec)==12 and len(core)==2 and len(healthy)==4 and all(x["rows"]==core[0]["rows"]and x["names"]==core[0]["names"]for x in core)and all(x["rows"]==healthy[0]["rows"]and x["names"]==healthy[0]["names"]for x in healthy),"both core and all four raw healthy exact, six sole compile reds")
    v=dict(allExact=True,actualCoreHealthy=2,actualCoreMissing=2,actualRawHealthy=4,actualRawMissing=4,allHealthyRawExact=True,oldLegacyPlyAndStlDenialsRetained=True,onlyDesiredTestCfgProjected=True,sourceRestored=True,retainedPriorPcd=p["priorNativeHistorical"],newPriorNativeRuntime=False,results=rec)
    record(o,rows,"native-join.json",v);keys.add("native-join.json");return keys
def previous_web(r,p,prior,setup):
    raw=(r/SHARED).read_bytes();need(H(raw)==p["priorSharedVerifierSha256"],"exact shared prior verifier")
    q=runpy.run_path(str(r/SHARED),run_name="r94_ply_shared_prior_readonly")["verify"](r,prior)
    need(q["allExact"]and q["acceptedMainCanonicalIdentityExact"] and not q["newWebBuild"]and not q["newPack"]and len(q["priorPackageFiles"])==70 and all(q[k]==v for k,v in p["priorWebJoinPins"].items()),"exact accepted main previous actual package and strict prior producer")
    sf=files(setup);need(load(sf["summary.json"])==dict(classification="no_gap_observed",lane="setup",failedGuards=[])and load(sf["manifest.json"])["files"]==mm({n:b for n,b in sf.items()if n!="manifest.json"})and load(sf["prior-fresh-verified.json"])==q and load(sf["setup-join.json"])==dict(allExact=True,prior=q,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False),"one exact shared prior actual setup")
    return q,dict(source=M(raw),allSharedSetupExact=True,setupMembers=mm(sf),prior=q)
def package_archive(prior,p,q):
    ar=prior/p["priorArchivePath"];b=ar.read_bytes();need(M(b)==q["priorCanonicalArchive"],"exact prior canonical archive")
    with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz")as t:
        m={}
        for x in t:
            safe(x.name);need(x.isfile()and x.name.startswith("package/"),"regular prior tar member")
            n=x.name.removeprefix("package/");safe(n);need(n.casefold()not in {k.casefold()for k in m},"distinct canonical tar members");d=t.extractfile(x).read();need(len(d)==x.size,"exact extent");m[n]=M(d)
        need(m==q["priorPackageFiles"]and len(m)==70,"all70 prior exact canonical members")
    return ar
def adapt(r):
    a=(r/F).read_bytes();b=a
    for x,y in ROUTES:need(b.count(x)==1,"exact source route "+x.decode());b=b.replace(x,y,1)
    z=b
    for x,y in reversed(ROUTES):need(z.count(y)==1,"exact installed route "+y.decode());z=z.replace(y,x,1)
    need(z==a,"literal six-route inverse")
    return b,dict(source=M(a),installed=M(b),literalReplacements=6,inverseExact=True)
def node_result(r,o,w,p,rows,prior,setup,compiler_dir):
    q,sj=previous_web(r,p,prior,setup);ar=package_archive(prior,p,q);g=guard(r);keys=tools(r,o,rows,"node")
    installed,adaptation=adapt(r);consumer=w/"consumer";ip=consumer/"node_modules/@tria-rs/web";f=consumer/F.name
    pkg=b'{"name":"r94-ply-edge-export-old-consumer","version":"1.0.0","private":true,"type":"module"}\n'
    if rows is None:need(not w.exists(),"fresh isolated consumer directory");consumer.mkdir(parents=True);(consumer/"package.json").write_bytes(pkg)
    b,e,c=command(o,rows,"install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--package-lock=false","--no-save",ar],consumer);need(c==0,"actual isolated offline exact canonical install");keys.update("install"+s for s in (".stdout",".stderr",".exit",".command.json"))
    before=mm(files(ip));need(before==q["priorPackageFiles"],"actual all70 previous canonical installed package")
    if rows is None:f.write_bytes(installed);(consumer/T.name).write_bytes((r/T).read_bytes())
    need(f.read_bytes()==installed and (consumer/T.name).read_bytes()==(r/T).read_bytes()and (consumer/"package.json").read_bytes()==pkg,"exact installed isolated fixture/package")
    joins={"prior-package.json":q,"shared-setup-join.json":sj,"installed-before.json":before,"fixture-adaptation.json":adaptation}
    result={}
    for n,cwd,path in (("source",r,r/F),("installed",consumer,F.name)):
        result[n]=rawrecord(r,o,rows,n,["node","--test","--test-reporter=tap",path],cwd,lambda b,e,c:g["web"](b.decode(),e.decode(),c,"old","tap"),keys)
    need(result["source"]["markers"]==result["installed"]["markers"]and result["source"]["names"]==result["installed"]["names"]and len(result["source"]["markers"])==8,"all8 exact actual source/installed raw marker rows")
    compiler=compiler_dir/"node_modules/typescript/bin/tsc"
    b,e,c=command(o,rows,"typescript-version",["node",compiler,"--version"],r);need(b==b"Version 6.0.2\n"and not e and c==0,"one locked shared TypeScript compiler");keys.update("typescript-version"+s for s in (".stdout",".stderr",".exit",".command.json"))
    for mode,module in (("Bundler","ESNext"),("NodeNext","NodeNext")):
        for lane,cwd,fixture in (("source-type",w,r/T),("type",consumer,consumer/T.name)):
            n=lane+"-"+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[]),files=[str(fixture)])
            if lane=="source-type":cfg["compilerOptions"]["paths"]={"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")]}
            if rows is None:dump(cwd/(n+".json"),cfg)
            need(rd(cwd/(n+".json"))==cfg,"exact compiler config "+n);record(o,rows,n+".json",cfg);keys.add(n+".json")
            result[n]=rawrecord(r,o,rows,n,["node",compiler,"--project",cwd/(n+".json"),"--pretty","false"],cwd,lambda b,e,c:g["types"](b.decode(),e.decode(),c,"old"),keys)
    after=mm(files(ip));need(before==after and not status(r),"complete prior actual package and checkout unchanged")
    joins["installed-after.json"]=after
    joins["node-join.json"]=dict(allExact=True,sourceAndInstalledHealthy=2,sourceAndInstalledIntentionalRed=6,actualRawMarkers=8,allFourStrictMissingOnly=True,installedBeforeAfterExact=True,sharedPriorVerified=True,newWebBuild=False,newPack=False,results=result)
    for n,v in joins.items():record(o,rows,n,v);keys.add(n)
    return keys
def official_result(r,o,w,tar,rows):
    g=guard(r);raw=tar.read_bytes();pin=dict(tar=M(raw),members=g["OFFICIAL_FILES"]);need(pin["tar"]==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9")and len(pin["members"])==5,"exact pinned shared r188 source")
    keys=tools(r,o,rows,"official")
    if rows is None:need(not w.exists(),"new exact official extraction directory");w.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as t:
        names=t.getnames();need(len(names)==len(set(names)),"unique official tar")
        for n,v in pin["members"].items():
            safe(n);x=t.getmember(n);need(x.isfile(),"regular official member");b=t.extractfile(x).read();need(M(b)==v,"literal exact reference source "+n);f=w/n
            if rows is None:f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b)
            need(f.read_bytes()==b,"exact selected reference extraction")
    z=rawrecord(r,o,rows,"oracle",["node",r/"scripts/r94-ply-edge-export-official.mjs",w/"package"],r,lambda b,e,c:g["official"](b.decode(),e.decode(),c,raw),keys)
    need(len(z["actual"]["results"])==3 and all(x["index"] is None for x in z["actual"]["results"]),"three genuine vertex-stream positives, no edge export or renderer parity")
    record(o,rows,"official-source.json",pin);record(o,rows,"official-join.json",dict(allExact=True,actualPositive=3,source=pin,receipt=z,sharedSource=True,newDownload=False,noEdgeRetentionExporterAlphaOrRendererParity=True));keys.update(("official-source.json","official-join.json"));return keys
def result(r,o,w,p,lane,rows,prior,setup,compiler,tar):
    if lane=="native":return native_result(r,o,w,p,rows)
    if lane=="node":return node_result(r,o,w,p,rows,prior,setup,compiler)
    return official_result(r,o,w,tar,rows)
def summary(lane):return dict(classification="official_positive_reference"if lane=="official"else"confirmed_guarded_red",lane=lane,failedGuards=[])
def manifest(o,lane):return dict(scope="R94 old actual bounded PLY edge export "+lane+" complete or partial",files=mm({n:b for n,b in files(o).items()if n!="manifest.json"}))
def run(r,o,w,lane,prior,setup,compiler,tar):
    need(not o.exists()and not o.is_relative_to(r)and not w.exists()and not w.is_relative_to(r)and o!=w,"fresh isolated owner evidence/work")
    o.mkdir(parents=True);rc=1
    try:
        p=source(r);dump(o/"source-pin.json",p);keys=result(r,o,w,p,lane,None,prior,setup,compiler,tar)
        dump(o/"summary.json",summary(lane));rc=0
    except Exception as ex:
        dump(o/"summary.json",dict(classification="inconclusive",lane=lane,failedGuards=[str(ex)],type=type(ex).__name__));(o/"failure-traceback.txt").write_text(traceback.format_exc())
    finally:
        current=status(r);(o/"final-status.txt").write_bytes(current)
        if current and rc==0:dump(o/"summary.json",dict(classification="inconclusive",lane=lane,failedGuards=["final canonical restoration"]));rc=1
        dump(o/"manifest.json",manifest(o,lane))
    print((o/"summary.json").read_text(),end="");return rc
def verify(r,o,w,lane,prior,setup,compiler,tar):
    p=source(r);rows=files(o)
    need(load(rows["manifest.json"])==manifest(o,lane)and load(rows["summary.json"])==summary(lane)and load(rows["source-pin.json"])==p and not rows["final-status.txt"],"exact successful actual manifest/source and final restored source")
    keys=result(r,o,w,p,lane,rows,prior,setup,compiler,tar)|{"manifest.json","summary.json","source-pin.json","final-status.txt"}
    need(set(rows)==keys,"exact complete raw output inventory, no missing/unexpected")
    return dict(allExact=True,lane=lane,rawMembers=len(rows),manifest=M(rows["manifest.json"]),summary=M(rows["summary.json"]),pureReplay=True)
def main():
    a=argparse.ArgumentParser();a.add_argument("mode",choices=("source","run-native","verify-native","run-node","verify-node","run-official","verify-official"))
    for n in ("repo","out","work","prior","setup","compiler","tar"):a.add_argument("--"+n,type=Path,required=n=="repo")
    v=a.parse_args();r=v.repo.resolve()
    if v.mode=="source":print(json.dumps(source(r),sort_keys=True));return
    mode,lane=v.mode.split("-");need(v.out is not None and v.work is not None,"explicit out/work");o,w=v.out.resolve(),v.work.resolve()
    need((lane!="node"or all((v.prior,v.setup,v.compiler)))and(lane!="official"or v.tar is not None),"explicit prior setup compiler or official tar")
    extra=[x.resolve()if x is not None else None for x in (v.prior,v.setup,v.compiler,v.tar)]
    if mode=="run":sys.exit(run(r,o,w,lane,*extra))
    print(json.dumps(verify(r,o,w,lane,*extra),sort_keys=True))
if __name__=="__main__":main()
