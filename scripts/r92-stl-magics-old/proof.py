#!/usr/bin/env python3
"""R92 exact old Magics STL observer plus raw hard replay. Never run unbound."""
import argparse,hashlib,io,json,os,re,runpy,stat,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
HERE=Path("scripts/r92-stl-magics-old")
SHARED=Path("scripts/r92-sdk-part-replacement-old/verify_prior_fresh.py")
F=Path("packages/tria-web/test/r92-stl-magics-export.test.mjs")
T=Path("packages/tria-web/test/r92-stl-magics-export.types.ts")
G=Path("scripts/verify-r92-stl-magics-export.py")
PG=Path("scripts/verify-r91-ply-connectivity.py")
GEO="crates/tria-wasm/src/geometry.rs"
GRAPH="crates/tria-wasm/src/graph.rs"
OWN=b"#[cfg(test)]\nmod r92_stl_magics_export_tests;\n"
OTHER=b"#[cfg(test)]\nmod r92_part_replacement_tests;\n"
OWN_HEALTHY=b"mod r92_stl_magics_export_controls;"
OTHER_HEALTHY=b"mod r92_part_replacement_controls;"
CORE="crates/tria-geometry/tests/r92_stl_magics_export.rs"
RAW="crates/tria-wasm/src/geometry/r92_stl_magics_export_tests.rs"
PLY_ORIGIN=dict(run=52457578184,job=162278576452,artifact=18118036715,conclusion="success",original=dict(bytes=60157,sha256="e4da6c0645404952adf066cc320f7930e3a30bb2c4d0c9db4254e8c3cb412e04"),independentReceipt=dict(bytes=263988,sha256="157c1de0213a152e0f58d741c8a39ef1af9985137841ee7c3c8e9bc6f666828d"))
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
    need(p["status"]=="BOUND"and all(re.fullmatch("[0-9a-f]{40}",v[k])for v in (base,can)for k in ("commit","tree")),"exact bound canonical/main required, never run unbound")
    h,t=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(git(r,"show","-s","--format=%P",h).decode().strip()==can["commit"]and git(r,"show","-s","--format=%P",can["commit"]).decode().strip()==base["commit"]and clean(r),"clean helper sole canonical, canonical sole accepted main")
    for v in (base,can):need(git(r,"rev-parse",v["commit"]+"^{tree}").decode().strip()==v["tree"],"immutable actual tree")
    v1=p["canonicalV1"];old=p["previousV1Helper"]
    need(git(r,"rev-parse",v1["commit"]+"^{tree}",old["commit"]+"^{tree}").decode().splitlines()==[v1["tree"],old["tree"]]and git(r,"show","-s","--format=%P",v1["commit"]).decode().strip()==base["commit"]and git(r,"show","-s","--format=%P",old["commit"]).decode().strip()==v1["commit"],"exact sibling V1 canonical and historical actual helper")
    changes={"crates/tria-geometry/tests/r92_stl_magics_export_controls.rs","crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_support/mod.rs","packages/tria-web/test/r92-stl-magics-export.test.mjs","scripts/verify-r92-stl-magics-export.py","scripts/r92-studio-hierarchy-disclosure/browser.cjs","scripts/r92-studio-hierarchy-disclosure/verify.py"}
    need(set(p["fixtureV1ToV2"])==changes and set(git(r,"diff","--name-status","--no-renames",v1["commit"],can["commit"]).decode().splitlines())=={"M\t"+n for n in changes},"exact only six frozen fixture amendments")
    for n,x in p["fixtureV1ToV2"].items():need(M(direct(r,v1["commit"],n))==x["before"]and M(direct(r,can["commit"],n))==x["after"]and (r/n).read_bytes()==direct(r,can["commit"],n),"exact V1/V2 fixture amendment "+n)
    need(M(direct(r,old["commit"],str(HERE/"source-pins.json")))==p["originalOwnerSourcePins"]and M((r/HERE/"prior-v1-actual.json").read_bytes())==p["previousV1Receipt"],"immutable prior V1 actual receipt and original helper pins")
    need(type(base["qualityRun"])is int and base["qualityRun"]>0 and re.fullmatch("[0-9a-f]{64}",base["independentReceipt"]["sha256"])and base["independentReceipt"]["bytes"]>0,"accepted actual main quality receipt")
    need(set(p["fixtures"])=={CORE,str(F),str(T),str(G),"crates/tria-geometry/tests/r92_stl_magics_export_controls.rs","crates/tria-geometry/tests/r92_stl_magics_export_support/mod.rs","crates/tria-wasm/src/geometry/r92_stl_magics_export_controls.rs",RAW,"scripts/r92-stl-magics-export-official.mjs"},"exact nine owner additions")
    old_paths=set(git(r,"ls-tree","-r","--name-only",base["commit"]).decode().splitlines())
    for n,v in p["fixtures"].items():
        b=(r/n).read_bytes();need(n not in old_paths and M(b)==v and b==direct(r,can["commit"],n)==direct(r,h,n),"frozen test-only "+n)
    need(set(p["registrations"])=={GEO,GRAPH},"literal two shared test-only registrations")
    for n,reg,healthy in ((GEO,OWN,OWN_HEALTHY),(GRAPH,OTHER,OTHER_HEALTHY)):
        z=p["registrations"][n];old=direct(r,base["commit"],n);b=(r/n).read_bytes()
        add=z["literalAdded"].encode();need(M(old)==z["base"]and M(b)==z["canonical"]and b==old+add==direct(r,can["commit"],n)==direct(r,h,n),"exact frozen cfg suffix inverse "+n)
        need(b.endswith(reg)and b.count(reg)==1 and healthy in add and M(b[:-len(reg)])==z["withoutDesired"],"exact only desired projection and healthy retained")
    for n,v in p["retainedInputs"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,base["commit"],n)==direct(r,can["commit"],n)==direct(r,h,n),"literal retained old source "+n)
    need(len(p["retainedInputs"])==p["retainedInputCount"]and p["retainedInputCount"]>=100 and H((r/SHARED).read_bytes())==p["priorSharedVerifierSha256"]and {"priorActualOrigin","priorCanonicalArchive","priorRawMembers","priorPackageMembers","priorIndependentMainReceipt"}<=set(p["priorWebJoinPins"]),"bound complete retained closure and prior Web actual")
    need(p["priorPlyOrigin"]==PLY_ORIGIN and H((r/HERE/"prior-ply-actual.json").read_bytes())==p["priorPlyMapSha256"],"prior corrected R91 PLY immutable actual scope")
    return dict(head=h,tree=t,**p)
def guard(r):return runpy.run_path(str(r/G),run_name="frozen_r92_stl_magics_pure")
def prior_ply(r,prior):
    p=rd(r/HERE/"prior-ply-actual.json");need(p["origin"]==PLY_ORIGIN,"exact R91 actual prior corrected PLY origin")
    data=files(prior);need(mm(data)==p["members"]and len(data)==74,"all74 original actual expanded members")
    manifest=load(data["manifest.json"])
    need(manifest["files"]==mm({n:b for n,b in data.items()if n!="manifest.json"})and not data["final-status.txt"],"original complete literal73 manifest and source status")
    summary=load(data["summary.json"]);need(summary["classification"]=="no_gap_observed"and summary["allExact"]and summary["currentPerProfile"]==dict(currentMissing=0,currentPassed=3,failed=0,passed=34,retainedPassed=31),"original both34 successful PLY controls")
    g=runpy.run_path(str(r/PG),run_name="frozen_r91_ply_retained_pure");results={}
    for profile in ("debug","release"):
        n=profile+"/r91_ply_connectivity";x,e,rc=[data[n+s]for s in (".stdout",".stderr",".exit")]
        need(rc==b"0\n","actual retained PLY prior success")
        z=g["native"](x.decode(),e.decode(),int(rc),"corrected");need(C(z)==C(load(data[n+".receipt.json"])),"retained actual prior PLY archived receipt")
        need(z["passed"]==3 and z["oldMissing"]==0 and sum(map(len,z["markers"].values()))==40,"all40 raw prior selected PLY")
        results[profile]=z
    need(C(results["debug"]["markers"])==C(results["release"]["markers"]),"actual previous both profiles all40 literal")
    return dict(allExact=True,origin=PLY_ORIGIN,members=p["members"],raw=results,oldNativeOriginalFailureRetained=True)
def dict_record(o,rows,n,v):
    if rows is None:dump(o/n,v)
    else:need(C(load(rows[n]))==C(v),"all exact actual derived "+n)
def missing_exact(r,g,b,e,c,lane):
    z=g["missing"](b.decode(),e.decode(),c,lane);s,=[s for s in z["diagnostic"]["spans"]if s["is_primary"]]
    f=(r/(CORE if lane=="core"else RAW)).read_bytes();lines=f.splitlines(keepends=True)
    start=sum(map(len,lines[:s["line_start"]-1]))+s["column_start"]-1
    end=sum(map(len,lines[:s["line_end"]-1]))+s["column_end"]-1
    need((s["byte_start"],s["byte_end"])==(start,end)and f[start:end]==(b"tria_geometry::to_stl_magics_bounded"if lane=="core"else b"export_geometry_stl_magics"),"actual single primary full literal byte offsets")
    return z
def historical_v1(r,p,lane,original,official=None,official_tar=None):
    # Archived V1 actual only. Never reinterpret its failed native/Node runtime
    # as a desired API failure, and never rerun its successful official parser.
    hist=rd(r/HERE/"prior-v1-actual.json");old=p["previousV1Helper"];g=guard(r)
    need(hist["source"]["archivedRemoteHead"]==old["commit"]and hist["source"]["tree"]==old["tree"]and hist["source"]["directRemoteGitObjectExact"]and hist["source"]["canonical"]==p["canonicalV1"]and hist["priorNativeAndNodeWholeFailuresRetained"]and hist["actualOldSTLMissingFeatureNotYetAdmitted"],"actual V1 historical partial scope only")
    prior_source=dict(head=old["commit"],tree=old["tree"],**load(direct(r,old["commit"],str(HERE/"source-pins.json"))))
    wanted=hist["observations"]
    def verified(which,where,count,conclusion):
        m=files(where);x=wanted[which]
        need(x["run"]==old["run"]and x["conclusion"]==conclusion and x["memberCount"]==count and len(m)==count and mm(m)==x["members"]and x["allCRC"]and x["allManifestExact"],"exact original V1 all raw "+which)
        need(load(m["manifest.json"])["files"]==mm({n:b for n,b in m.items()if n!="manifest.json"})and load(m["source-pin.json"])==prior_source and not m["final-status.txt"]and load(m["summary.json"])==x["summary"],"exact prior source and manifest "+which)
        return m,x
    if lane=="native":
        m,x=verified("native",original,18,"failure");fx=x["actualHealthyFailure"];stdout=m["debug-core-healthy.stdout"].decode();stderr=m["debug-core-healthy.stderr"].decode()
        need(m["debug-core-healthy.exit"]==b"101\n"and stdout.count("panicked at crates/tria-geometry/tests/r92_stl_magics_export_controls.rs:17:9:")==1 and "0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out"in stdout,"genuine prior failed healthy before missing API/retained current commands")
        a,b=(bytes(__import__("ast").literal_eval(re.search(r"^ *"+k+r": (\[.+\])$",stdout,re.M)[1]))for k in ("left","right"))
        need(a.hex()==fx["actualHex"]and b.hex()==fx["expectedHex"]and a==g["legacy_wire"](g["F"])and [(i,u,v)for i,(u,v)in enumerate(zip(a,b))if u!=v]==[(141,128,0)],"exact observed one signed-zero legacy byte, no prior success transfer")
        try:g["native"](stdout,stderr,101,"core-healthy")
        except ValueError as ex:need(str(ex)=="actual all successful native records","same prior failed outcome preserved")
        else:raise ValueError("prior native failure may not be reclassified")
        m,y=verified("official",official,14,"success");tb=official_tar.read_bytes();need(M(tb)==y["inner"] and m["oracle.exit"]==b"0\n"and not m["oracle.stderr"],"actual original successful official immutable source")
        z=g["official"](m["oracle.stdout"].decode(),m["oracle.stderr"].decode(),0,tb)
        need(z==load(m["oracle.receipt.json"])==y["actualTwoPositiveReference"]and y["actualProviderHardJoin"]and y["V1V2OfficialGuardExact"]and direct(r,p["canonicalV1"]["commit"],"scripts/r92-stl-magics-export-official.mjs")==direct(r,p["canonical"]["commit"],"scripts/r92-stl-magics-export-official.mjs"),"unchanged original official two actual pure replay only")
        return dict(originalV1FailureRetained=True,originalV1MissingProofNotAdmitted=True,originalNative=x,originalOfficial=y,priorOfficialPureReplay=True,newOfficialRuntime=False)
    m,x=verified("node",original,20,"failure");stdout=m["source.stdout"].decode();stderr=m["source.stderr"].decode();fx=x["actualSourceAll8Failures"]
    matches=re.findall(r"(?m)^not ok (\d+) - (.+)$",stdout)
    need(m["install.exit"]==b"0\n" and m["source.exit"]==b"1\n" and not stderr and [(int(i),n)for i,n in matches]==list(enumerate(fx["names"],1))and stdout.count("attrs (file:///home/runner/work/tria-rs/tria-rs/packages/tria-web/test/r92-stl-magics-export.test.mjs:39:134)")==8 and stdout.count("+   -0,")==stdout.count("-   0,")==8 and "R92_STL_MAGICS_REQUIRED "not in stdout and "R92_STL_MAGICS_WEB "not in stdout and "# pass 0\n# fail 8\n"in stdout,"literal prior eight wrong healthy assertion failures before missing feature")
    try:g["web"](stdout,stderr,1,"old","tap")
    except ValueError as ex:need(str(ex)=="exact8 focused named TAP","same V1 failed Node outcome preserved")
    else:raise ValueError("prior Node failure may not be reclassified")
    return dict(originalV1FailureRetained=True,originalV1MissingProofNotAdmitted=True,originalNode=x,priorInstalledFocusedNotRun=True,priorFourStrictNotRun=True,newPriorNodeRuntime=False)
def native_result(r,o,w,p,rows,prior_p,v1_native,v1_official,v1_tar):
    keys=check_tools(r,o,rows,"native");hist=historical_v1(r,p,"native",v1_native,v1_official,v1_tar);dict_record(o,rows,"prior-v1-native-official-join.json",hist);keys.add("prior-v1-native-official-join.json");g=guard(r);pg=runpy.run_path(str(r/PG),run_name="frozen_r91_ply_current_pure")
    prior=prior_ply(r,prior_p);dict_record(o,rows,"prior-ply-join.json",prior);keys.add("prior-ply-join.json")
    def argv_core(q,n):return ["cargo","test","--locked","--target-dir",w/"core-target","-p","tria-geometry"]+(["--release"]if q=="release"else[])+["--test",n]
    def argv_raw(f,q):return ["cargo","test","--locked","--target-dir",w/"wasm-target","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if f=="assets"else[])+(["--release"]if q=="release"else[])
    rec={};healthy=[];core=[];ret=[];orig={n:(r/n).read_bytes()for n in (GEO,GRAPH)}
    proj={GEO:orig[GEO][:-len(OWN)],GRAPH:orig[GRAPH][:-len(OTHER)]}
    need(orig[GEO]==proj[GEO]+OWN and orig[GRAPH]==proj[GRAPH]+OTHER and OWN_HEALTHY in proj[GEO]and OTHER_HEALTHY in proj[GRAPH],"exact two literal projection inverses")
    projection={n:dict(canonical=M(orig[n]),projected=M(proj[n]),literalRemoved=(OWN if n==GEO else OTHER).decode(),inverseExact=True)for n in orig}
    dict_record(o,rows,"projections.json",projection);keys.add("projections.json")
    def status(expected):
        if rows is None:
            need(git(r,"status","--porcelain","--untracked-files=all").decode().splitlines()==expected,"exclusive exact test-only projection scope")
            need(all((r/n).read_bytes()==(proj[n]if " M "+n in expected else orig[n])for n in orig),"exact projected/unprojected bytes after actual command")
        return ("".join(x+"\n"for x in expected)).encode()
    def record_status(n,expected):
        bb=status(expected);keys.add(n)
        if rows is None:(o/n).write_bytes(bb)
        else:need(rows[n]==bb,"exact actual projection status "+n)
    def step(n,args,checker):
        b,e,c=execute_or_replay(r,o,rows,n,args);z=checker(b,e,c);rec[n]=record_or_check(o,rows,n,z);keys.update(n+k for k in (".stdout",".stderr",".exit",".command.json",".receipt.json"));return z
    try:
        for q in ("debug","release"):
            core.append(step(q+"-core-healthy",argv_core(q,"r92_stl_magics_export_controls")+["--","--show-output","--test-threads=1"],lambda b,e,c:g["native"](b.decode(),e.decode(),c,"core-healthy")))
            step(q+"-core-compile",argv_core(q,"r92_stl_magics_export")+["--no-run","--message-format=json"],lambda b,e,c:missing_exact(r,g,b,e,c,"core"))
            a=step(q+"-ply-retained",argv_core(q,"r91_ply_connectivity")+["--","--test-threads=1","--nocapture"],lambda b,e,c:pg["native"](b.decode(),e.decode(),c,"corrected"))
            need(C(a["markers"])==C(prior["raw"][q]["markers"])and C(a["names"])==C(prior["raw"][q]["names"]),"all40 prior literal actual PLY retained "+q);ret.append(a)
            record_status(q+"-core-status.txt",[])
        # Exact reciprocal projection: only SDK desired test cfg removed to isolate
        # actual missing Magics method. SDK healthy module remains compiled.
        if rows is None:(r/GRAPH).write_bytes(proj[GRAPH])
        record_status("other-desired-projection-status.txt",[" M "+GRAPH])
        for f in ("base","assets"):
            for q in ("debug","release"):
                step(f+"-"+q+"-raw-compile",argv_raw(f,q)+["--no-run","--message-format=json"],lambda b,e,c:missing_exact(r,g,b,e,c,"raw"))
                record_status(f+"-"+q+"-compile-status.txt",[" M "+GRAPH])
        # Remove own desired cfg too, keeping both healthy modules and all product.
        if rows is None:(r/GEO).write_bytes(proj[GEO])
        record_status("both-desired-projection-status.txt",[" M "+GEO," M "+GRAPH])
        for f in ("base","assets"):
            for q in ("debug","release"):
                z=step(f+"-"+q+"-raw-healthy",argv_raw(f,q)+["geometry::r92_stl_magics_export_controls::r92_stl_magics_raw_existing_import_and_legacy","--","--show-output","--test-threads=1"],lambda b,e,c:g["native"](b.decode(),e.decode(),c,"raw-old"));healthy.append(z)
                record_status(f+"-"+q+"-healthy-status.txt",[" M "+GEO," M "+GRAPH])
    finally:
        if rows is None:
            for n,b in orig.items():
                if (r/n).read_bytes()!=b:(r/n).write_bytes(b)
    need(clean(r)and all((r/n).read_bytes()==b==direct(r,p["canonical"]["commit"],n)for n,b in orig.items()),"complete original canonical restored")
    need(len(rec)==14 and len(core)==len(ret)==2 and len(healthy)==4 and all(x["rows"]==core[0]["rows"]for x in core)and all(x["rows"]==healthy[0]["rows"]for x in healthy),"both core and all four raw healthy actual exact; six sole compile reds")
    need(C(ret[0]["markers"])==C(ret[1]["markers"]),"retained both profiles exact")
    join=dict(allExact=True,actualCoreHealthy=2,actualCoreMissing=2,actualRawHealthy=4,actualRawMissing=4,actualPriorPlyHealthy=6,all40PlyRawEach=True,allPrior73ManifestExact=True,allHealthyRawExact=True,onlyDesiredTestCfgProjected=True,sourceRestored=True,results=rec)
    dict_record(o,rows,"native-join.json",join);keys.add("native-join.json");return join,keys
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
    g=runpy.run_path(str(r/SHARED),run_name="r92_stl_shared_prior_readonly")
    q=g["verify"](r,prior)
    need(q["allExact"] and q["acceptedMainCanonicalIdentityExact"] and q["priorPackageMembers"]==70 and len(q["priorPackageFiles"])==70 and not q["newWebBuild"] and not q["newPack"] and all(q[k]==v for k,v in p["priorWebJoinPins"].items()),"exact prior accepted R91 canonical actual")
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
def node_result(r,o,p,prior,setup,work,rows,compiler_dir,v1_node):
    q,sj=shared(r,p,prior,setup);ar=package_archive(prior,p,q);g=guard(r);keys=check_tools(r,o,rows,"node");hist=historical_v1(r,p,"node",v1_node);dict_record(o,rows,"prior-v1-node-join.json",hist);keys.add("prior-v1-node-join.json")
    installed,adaptation=adapt(r);consumer=work/"consumer";ip=consumer/"node_modules/@tria-rs/web";f=consumer/F.name
    pkg=b'{"name":"r92-stl-magics-old-consumer","version":"1.0.0","private":true,"type":"module"}\n'
    if rows is None:
        need(not work.exists(),"fresh isolated consumer");consumer.mkdir(parents=True);(consumer/"package.json").write_bytes(pkg)
    x,e,c=execute_or_replay(r,o,rows,"install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--package-lock=false","--no-save",ar],consumer);need(c==0,"actual one isolated offline prior package install")
    keys.update("install"+s for s in (".stdout",".stderr",".exit",".command.json"))
    before=mm(files(ip));need(before==q["priorPackageFiles"],"actual complete 70 previous canonical package before")
    if rows is None:
        f.write_bytes(installed);(consumer/T.name).write_bytes((r/T).read_bytes())
    need(f.read_bytes()==installed and (consumer/T.name).read_bytes()==(r/T).read_bytes() and (consumer/"package.json").read_bytes()==pkg,"exact installed consumer fixture and package")
    joins={"prior-package.json":q,"shared-setup-join.json":sj,"installed-before.json":before,"fixture-adaptation.json":adaptation}
    result={}
    for n,cwd,path in (("source",r,r/F),("installed",consumer,F.name)):
        x,e,c=execute_or_replay(r,o,rows,n,["node","--test","--test-reporter=tap",path],cwd)
        z=g["web"](x.decode(),e.decode(),c,"old","tap");record_or_check(o,rows,n,z);result[n]=z;keys.update(n+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
    need(result["source"]["markers"]==result["installed"]["markers"]and result["source"]["names"]==result["installed"]["names"]and len(result["source"]["markers"])==8,"all8 source/installed actual raw before/after")
    compiler=compiler_dir/"node_modules/typescript/bin/tsc"
    x,e,c=execute_or_replay(r,o,rows,"typescript-version",["node",compiler,"--version"])
    need(x==b"Version 6.0.2\n"and not e and c==0,"one exact locked shared TypeScript")
    keys.update("typescript-version"+k for k in (".stdout",".stderr",".exit",".command.json"))
    for mode,module in (("Bundler","ESNext"),("NodeNext","NodeNext")):
        for lane,cwd,fixture in (("source-type",work,r/T),("type",consumer,consumer/T.name)):
            n=lane+"-"+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[]),files=[str(fixture)])
            if lane=="source-type":
                cfg["compilerOptions"]["paths"]={"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")]}
            if rows is None:dump(cwd/(n+".json"),cfg)
            need(rd(cwd/(n+".json"))==cfg,"exact actual isolated strict fixture config")
            dict_record(o,rows,n+".json",cfg);keys.add(n+".json")
            x,e,c=execute_or_replay(r,o,rows,n,["node",compiler,"--project",cwd/(n+".json"),"--pretty","false"],cwd)
            z=g["types"](x.decode(),e.decode(),c,"old");record_or_check(o,rows,n,z);result[n]=z;keys.update(n+k for k in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
    after=mm(files(ip));need(before==after and clean(r),"prior package and source untouched")
    joins["installed-after.json"]=after
    joins["node-join.json"]=dict(allExact=True,sourceAndInstalledHealthy=2,sourceAndInstalledIntentionalRed=6,actualRawMarkers=8,allFourStrictMissingOnly=True,installedBeforeAfterExact=True,sharedPriorVerified=True,newWebBuild=False,newPack=False,results=result)
    for n,v in joins.items():
        keys.add(n)
        dict_record(o,rows,n,v)
    return dict(actualSourceAndInstalledEach=dict(passed=2,failed=6,all8RawExact=True),allPriorCanonicalPackage70Exact=True,allFourStrictMissingOnly=True,newWebBuild=False,newPack=False),keys
def official_result(r,o,w,tar,rows):
    g=guard(r);b=tar.read_bytes();pin=dict(tar=M(b),members=g["OFFICIAL_FILES"]);need(pin["tar"]==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"immutable shared pinned r188 tar");keys=check_tools(r,o,rows,"official")
    if rows is None:need(not w.exists(),"new official work");w.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz")as t:
        names=t.getnames();need(len(names)==len(set(names)),"unique official tar")
        for n,v in pin["members"].items():
            safe(n);x=t.getmember(n);need(x.isfile(),"official exact regular member");bb=t.extractfile(x).read();need(M(bb)==v,"exact immutable official member");dest=w/n
            if rows is None:dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(bb)
            need(dest.read_bytes()==bb,"exact previously selected official files")
    a=["node",r/"scripts/r92-stl-magics-export-official.mjs",w/"package"]
    x,e,c=execute_or_replay(r,o,rows,"oracle",a);z=g["official"](x.decode(),e.decode(),c,b);record_or_check(o,rows,"oracle",z);keys.update("oracle"+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
    dict_record(o,rows,"official-source.json",pin);keys.add("official-source.json")
    return dict(actualPositive=2,source=pin,noExporterOtherConventionOrRendererParity=True,sharedSource=True,newDownload=False),keys
def result(r,o,w,p,lane,rows,prior,setup,tar,compiler,priorply,v1_native,v1_official,v1_tar,v1_node):
    if lane=="native":return native_result(r,o,w,p,rows,priorply,v1_native,v1_official,v1_tar)
    if lane=="node":return node_result(r,o,p,prior,setup,w,rows,compiler,v1_node)
    raise ValueError("targeted V2 does not rerun the admitted official parser")
def run(r,o,w,lane,prior,setup,tar,compiler,priorply,v1_native,v1_official,v1_tar,v1_node):
    rc=1
    try:
        p=source(r);dump(o/"source-pin.json",p);v,_=result(r,o,w,p,lane,None,prior,setup,tar,compiler,priorply,v1_native,v1_official,v1_tar,v1_node);need(clean(r),"clean actual owner scope after execution")
        dump(o/"summary.json",dict(lane=lane,classification="official_positive_reference"if lane=="official"else"confirmed_guarded_red",failedGuards=[],**v));rc=0
    except Exception as ex:dump(o/"summary.json",dict(lane=lane,classification="inconclusive",type=type(ex).__name__,error=str(ex)))
    finally:(o/"final-status.txt").write_bytes(git(r,"status","--porcelain","--untracked-files=all"));manifest(o,lane)
    print((o/"summary.json").read_text(),end="");return rc
def verify(r,o,w,lane,prior,setup,tar,compiler,priorply,v1_native,v1_official,v1_tar,v1_node):
    rows=replay_manifest(o,lane);p=source(r);need(load(rows["source-pin.json"])==p,"exact independent source join")
    v,keys=result(r,o,w,p,lane,rows,prior,setup,tar,compiler,priorply,v1_native,v1_official,v1_tar,v1_node);keys.update(("source-pin.json","summary.json","manifest.json","final-status.txt"))
    need(set(rows)==keys and C(load(rows["summary.json"]))==C(dict(lane=lane,classification="official_positive_reference"if lane=="official"else"confirmed_guarded_red",failedGuards=[],**v)),"complete exact actual scope hard join")
    print("R92 Magics STL actual mandatory old",lane,"PASS",len(rows),"members",flush=True)
def main():
    a=argparse.ArgumentParser();a.add_argument("mode",choices=("source","run-native","verify-native","run-node","verify-node"))
    for n in ("repo","out","work","prior","setup","tar","compiler","priorply","v1-native","v1-official","v1-tar","v1-node"):a.add_argument("--"+n,type=Path,required=n=="repo")
    x=a.parse_args();r=x.repo.resolve()
    if x.mode=="source":print(json.dumps(source(r),sort_keys=True));return
    o,w=x.out.resolve(),x.work.resolve();need(not o.is_relative_to(r)and not w.is_relative_to(r)and o!=w,"isolated owner evidence/work")
    prior,setup,tar,compiler,priorply,v1_native,v1_official,v1_tar,v1_node=[None if v is None else v.resolve()for v in (x.prior,x.setup,x.tar,x.compiler,x.priorply,x.v1_native,x.v1_official,x.v1_tar,x.v1_node)]
    m,lane=x.mode.split("-",1)
    if m=="run":need(not o.exists()and not w.exists(),"fresh evidence/work");o.mkdir(parents=True);sys.exit(run(r,o,w,lane,prior,setup,tar,compiler,priorply,v1_native,v1_official,v1_tar,v1_node))
    verify(r,o,w,lane,prior,setup,tar,compiler,priorply,v1_native,v1_official,v1_tar,v1_node)
if __name__=="__main__":main()
