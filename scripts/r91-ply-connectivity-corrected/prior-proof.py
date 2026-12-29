#!/usr/bin/env python3
"""R91 genuine old bounded PLY connectivity observations; all hard joins reparse raw."""
import argparse,hashlib,io,json,os,re,runpy,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
HERE=Path("scripts/r91-ply-connectivity-old")
SHARED=Path("scripts/r91-sdk-part-bindings-old/verify_prior_fresh.py")
F=Path("packages/tria-web/test/r91-ply-connectivity.test.mjs")
G=Path("scripts/verify-r91-ply-connectivity.py")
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
    for v in (base,can):need(git(r,"rev-parse",v["commit"]+"^{tree}").decode().strip()==v["tree"],"exact immutable tree")
    need(type(base["qualityRun"])is int and base["qualityRun"]>0 and re.fullmatch("[0-9a-f]{64}",base["independentReceipt"]["sha256"])and base["independentReceipt"]["bytes"]>0,"accepted real main quality receipt pin")
    need(len(p["fixtures"])==4 and set(p["fixtures"])=={"crates/tria-geometry/tests/r91_ply_connectivity.rs",str(F),str(G),"scripts/r91-ply-connectivity-official.mjs"},"exact four owner additions")
    for n,v in p["fixtures"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,can["commit"],n)==direct(r,h,n),"literal frozen test-only "+n)
        need(n not in git(r,"ls-tree","-r","--name-only",base["commit"]).decode().splitlines(),"test-only source absent previously")
    for n,v in p["retainedInputs"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,base["commit"],n)==direct(r,can["commit"],n)==direct(r,h,n),"literal retained old source "+n)
    need(len(p["retainedInputs"])==p["retainedInputCount"] and re.fullmatch("[0-9a-f]{64}",p["priorSharedVerifierSha256"]) and H((r/SHARED).read_bytes())==p["priorSharedVerifierSha256"] and {"priorActualOrigin","priorCanonicalArchive","priorRawMembers","priorPackageMembers","priorIndependentMainReceipt"}<=set(p["priorWebJoinPins"]),"complete retained owner closure, exact common prior verifier and prior actual pins")
    return dict(head=h,tree=t,**p)
def guard(r):return runpy.run_path(str(r/G),run_name="frozen_r91_ply_pure")
def capture(r,o,n,argv,cwd=None):
    if cwd is None:cwd=r
    a=list(map(str,argv));env={**os.environ,"CARGO_TERM_COLOR":"never","CARGO_INCREMENTAL":"0","PYTHONDONTWRITEBYTECODE":"1"}
    x=subprocess.run(a,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    for s,b in ((".stdout",x.stdout),(".stderr",x.stderr),(".exit",(str(x.returncode)+"\n").encode())):(o/(n+s)).write_bytes(b)
    dump(o/(n+".command.json"),dict(argv=a,cwd=str(cwd),exit=x.returncode))
    return x.stdout,x.stderr,x.returncode
def observe(rows,n,argv,cwd):
    x,e,v=(rows[n+s]for s in (".stdout",".stderr",".exit"));need(re.fullmatch(rb"(0|1|101)\n",v),"exact recorded actual exit "+n);rc=int(v)
    need(load(rows[n+".command.json"])==dict(argv=list(map(str,argv)),cwd=str(cwd),exit=rc),"exact actual command "+n)
    return x,e,rc
def execute_or_replay(r,o,rows,n,argv,cwd=None):
    cwd=r if cwd is None else cwd
    return capture(r,o,n,argv,cwd)if rows is None else observe(rows,n,argv,cwd)
def record_or_check(o,rows,n,v):
    p=n+".receipt.json"
    if rows is None:dump(o/p,v)
    else:need(rows[p]==(json.dumps(v,sort_keys=True,indent=2)+"\n").encode("utf-8"),"exact actual raw proof receipt "+n)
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
RET={
 "r57_ply_face_uv":("r57_prior_baked_vertex_uv_and_point_cloud","r57_prior_strip_concave_and_invalid_boundaries","r57_desired_triangle_corner_uvs_all_encodings_and_property_orders","r57_desired_polygon_corner_mapping_and_shared_no_seam","r57_desired_seam_split_preserves_source_normals_and_rgba","r57_desired_selected_corner_uv_malformed_records_reject","r57_desired_split_uv_survives_existing_vertex_ply_export"),
 "r66_ply_face_colors":("r66_prior_vertex_color_plain_points_and_strips","r66_prior_partial_and_unsupported_color_schema","r66_prior_uv_chart_smooth_normals","r66_desired_face_color_all_encodings_and_order","r66_desired_color_alias_and_unused_vertex","r66_desired_quad_color_and_native_ply_flattening","r66_desired_combined_uv_and_normal_color_seams","r66_desired_vertex_override_and_mixed_face_fallback","r66_desired_selected_domain_and_limits"),
 "r70_ply_edges":("r70_prior_plain_points_unknown_edges_and_zero_count","r70_prior_mixed_face_edge_strips_and_writers","r70_prior_truncated_binary_remains_exact_error","r70_desired_explicit_edge_occurrences_all_encodings","r70_desired_explicit_edge_typed_domains_and_schema","r70_desired_explicit_edge_aggregate_preflight"),
 "r73_ply_vertex_aliases":("r73_prior_canonical_legacy_and_optional_custom","r73_prior_position_rejection_and_bounds","r73_desired_position_aliases","r73_desired_optional_alias_groups","r73_desired_combined_alias_topologies","r73_desired_selected_alias_domains"),
 "r75_ply_bounded":("r75_ply_bounded_exact_tiny_profile_and_each_preflight","r75_ply_bounded_checks_both_seam_expansions","r75_ply_bounded_default_web_profile_pinned")}
SUITES=(*RET,"r91_ply_connectivity")
def retained(raw,err,rc,suite):
    s=raw.decode();e=err.decode();names=re.findall(r"(?m)^test (?:[A-Za-z0-9_]+::)*([A-Za-z0-9_]+) \.\.\. ok$",s)
    want=RET[suite];need(rc==0 and not re.search(r"(?m)^error(?:\[[^\]]+\])?:",e)and not re.search(r"(?m)^thread .* panicked at ",s+"\n"+e),"all retained actual successful")
    need(len(names)==len(set(names))==len(want)and sorted(names)==sorted(want)and re.findall(r"(?m)^running (\d+) tests?$",s)==[str(len(want))]and re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;",s)==[str(len(want))],"exact retained named profiles")
    tag={"r57_ply_face_uv":"R57 ","r66_ply_face_colors":"R66_PLY_","r70_ply_edges":"R70_PLY_","r73_ply_vertex_aliases":"R73_PLY_","r75_ply_bounded":"R75_PLY_"}[suite]
    rawlines=sorted(l for l in s.splitlines()if l.startswith(tag))
    # Count derived from exact pre-existing named fixture loops, not actual pre-admission.
    need(len(rawlines)=={"r57_ply_face_uv":20,"r66_ply_face_colors":32,"r70_ply_edges":29,"r73_ply_vertex_aliases":50,"r75_ply_bounded":3}[suite] and len(rawlines)==len(set(rawlines)),"all prior retained literal marker rows")
    return dict(passed=len(want),failed=0,names=sorted(names),rawMarkers=rawlines,stdout=M(raw),stderr=M(err))
def argv(profile,suite,w):
    return ["cargo","test","--locked","--target-dir",str(w/"target"),"-p","tria-geometry"]+(["--release"]if profile=="release"else[])+["--test",suite,"--","--test-threads=1","--nocapture"if suite=="r91_ply_connectivity"else"--show-output"]
def native_result(r,o,w,rows):
    ks=check_tools(r,o,rows,"native");g=guard(r);results={};recap={}
    for profile in ("debug","release"):
        folder=o/profile
        if rows is None:folder.mkdir()
        cr=None if rows is None else files(folder);result={};digests={}
        for suite in SUITES:
            x,e,c=execute_or_replay(r,folder,cr,suite,argv(profile,suite,w))
            z=g["native"](x.decode(),e.decode(),c,"old")if suite=="r91_ply_connectivity"else retained(x,e,c,suite)
            digests[suite]=record_or_check(folder,cr,suite,z);result[suite]=z;ks.update(profile+"/"+suite+k for k in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
        own=result["r91_ply_connectivity"];need(sum(result[n]["passed"]for n in RET)==31 and own["passed"]==1 and own["failed"]==2 and own["oldMissing"]==14,"actual31 retained +1 healthy2 exact intended old red")
        results[profile]=result;recap[profile]=digests
    for suite in RET:
        a,b=(results[p][suite]for p in ("debug","release"));need(a["names"]==b["names"]and a["rawMarkers"]==b["rawMarkers"],"all literal named retained raw across profiles "+suite)
    a,b=(results[p]["r91_ply_connectivity"]for p in ("debug","release"));need(a["markers"]==b["markers"]and a["names"]==b["names"],"all40 actual own native raw markers identical")
    return dict(actualOldPerProfile=dict(passed=32,failed=2,retainedPassed=31,ownPassed=1,ownIntentionalFailed=2,oldMalformedAccepted=14),profiles=recap,allRetainedNamesAndRawExact=True,allOwnOldRawExact=True,legacyRouteExplicitlyRetained=True),ks
def shared(r,p,prior,setup):
    # Explicit stdlib-only namespace-safe shared verifier; no new setup, build or pack.
    raw=(r/SHARED).read_bytes();need(H(raw)==p["priorSharedVerifierSha256"],"exact shared prior source")
    g=runpy.run_path(str(r/SHARED),run_name="r91_ply_shared_prior_readonly")
    q=g["verify"](r,prior)
    need(q["allExact"] and q["acceptedMainCanonicalIdentityExact"] and q["priorPackageMembers"]==70 and len(q["priorPackageFiles"])==70 and not q["newWebBuild"] and not q["newPack"] and all(q[k]==v for k,v in p["priorWebJoinPins"].items()),"exact prior accepted R90 canonical actual")
    sf=files(setup);need(load(sf["summary.json"])==dict(classification="no_gap_observed",lane="setup",failedGuards=[])and load(sf["manifest.json"])["files"]==mm({n:b for n,b in sf.items()if n!="manifest.json"}) and load(sf["prior-fresh-verified.json"])==q and load(sf["setup-join.json"])["allExact"],"one shared exact previous setup")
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
def node_result(r,o,p,prior,setup,work,rows):
    q,sj=shared(r,p,prior,setup);ar=package_archive(prior,p,q);g=guard(r);keys=check_tools(r,o,rows,"node")
    installed,adaptation=adapt(r);consumer=work/"consumer";ip=consumer/"node_modules/@tria-rs/web";f=consumer/F.name
    pkg=b'{"name":"r91-ply-old-consumer","version":"1.0.0","private":true,"type":"module"}\n'
    if rows is None:
        need(not work.exists(),"fresh isolated consumer");consumer.mkdir(parents=True);(consumer/"package.json").write_bytes(pkg)
    x,e,c=execute_or_replay(r,o,rows,"install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund","--package-lock=false","--no-save",ar],consumer);need(c==0,"actual one isolated offline prior package install")
    keys.update("install"+s for s in (".stdout",".stderr",".exit",".command.json"))
    before=mm(files(ip));need(before==q["priorPackageFiles"],"actual complete 70 previous canonical package before")
    if rows is None:f.write_bytes(installed)
    need(f.read_bytes()==installed and (consumer/"package.json").read_bytes()==pkg,"exact installed consumer fixture and package")
    joins={"prior-package.json":q,"shared-setup-join.json":sj,"installed-before.json":before,"fixture-adaptation.json":adaptation}
    result={}
    for n,cwd,path in (("source",r,r/F),("installed",consumer,F.name)):
        x,e,c=execute_or_replay(r,o,rows,n,["node","--test","--test-reporter=tap",path],cwd)
        z=g["web"](x.decode(),e.decode(),c,"old","tap");record_or_check(o,rows,n,z);result[n]=z;keys.update(n+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
    need(result["source"]["markers"]==result["installed"]["markers"]and result["source"]["names"]==result["installed"]["names"]and len(result["source"]["markers"])==84,"all84 source/installed actual raw before/after")
    after=mm(files(ip));need(before==after and clean(r),"prior package and source untouched")
    joins["installed-after.json"]=after
    joins["node-join.json"]=dict(allExact=True,sourceAndInstalledHealthy=2,sourceAndInstalledIntentionalRed=4,actualRawMarkers=84,oldMalformedAcceptedPerSourceOrInstalled=56,installedBeforeAfterExact=True,sharedPriorVerified=True,noNewAbi=True,noFocusedTypeFixture=True,newWebBuild=False,newPack=False,results=result)
    for n,v in joins.items():
        keys.add(n)
        if rows is None:dump(o/n,v)
        else:need(load(rows[n])==v,"exact actual node join "+n)
    return dict(actualSourceAndInstalledEach=dict(passed=2,failed=4,all84RawExact=True,oldMalformedAccepted=56),allPriorCanonicalPackage70Exact=True,noNewAbi=True,newWebBuild=False,newPack=False),keys
def official_result(r,o,w,tar,rows):
    g=guard(r);b=tar.read_bytes();pin=g["official_source"](b);keys=check_tools(r,o,rows,"official")
    if rows is None:need(not w.exists(),"new official work");w.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz")as t:
        for n,v in pin["members"].items():
            x=t.getmember(n);need(x.isfile(),"official source exact regular member");bb=t.extractfile(x).read();need(M(bb)==v,"exact immutable official member");dest=w/n
            if rows is None:dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(bb)
            need(dest.read_bytes()==bb,"exact previously extracted official files")
    a=["node",r/"scripts/r91-ply-connectivity-official.mjs",w/"package"]
    x,e,c=execute_or_replay(r,o,rows,"oracle",a);z=g["official"](x.decode(),e.decode(),c,b);record_or_check(o,rows,"oracle",z);keys.update("oracle"+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"))
    if rows is None:dump(o/"official-source.json",pin)
    else:need(load(rows["official-source.json"])==pin,"exact official source actual pin")
    keys.add("official-source.json")
    return dict(actualPositive=3,source=pin,noMalformedOrStripOrRendererParity=True),keys
def result(r,o,w,p,lane,rows,prior,setup,tar):
    if lane=="native":return native_result(r,o,w,rows)
    if lane=="node":return node_result(r,o,p,prior,setup,w,rows)
    return official_result(r,o,w,tar,rows)
def run(r,o,w,lane,prior,setup,tar):
    rc=1
    try:
        p=source(r);dump(o/"source-pin.json",p);v,_=result(r,o,w,p,lane,None,prior,setup,tar);need(clean(r),"clean actual scope after execution")
        dump(o/"summary.json",dict(lane=lane,classification="official_positive_reference"if lane=="official"else"confirmed_guarded_red",failedGuards=[],**v));rc=0
    except Exception as e:dump(o/"summary.json",dict(lane=lane,classification="inconclusive",type=type(e).__name__,error=str(e)))
    finally:(o/"final-status.txt").write_bytes(git(r,"status","--porcelain","--untracked-files=all"));manifest(o,lane)
    print((o/"summary.json").read_text(),end="");return rc
def verify(r,o,w,lane,prior,setup,tar):
    rows=replay_manifest(o,lane);p=source(r);need(load(rows["source-pin.json"])==p,"exact independent source join")
    v,keys=result(r,o,w,p,lane,rows,prior,setup,tar);keys.update(("source-pin.json","summary.json","manifest.json","final-status.txt"))
    need(set(rows)==keys and load(rows["summary.json"])==dict(lane=lane,classification="official_positive_reference"if lane=="official"else"confirmed_guarded_red",failedGuards=[],**v),"complete exact actual scope hard join")
    print("R91 PLY connectivity actual mandatory old",lane,"PASS",len(rows),"members",flush=True)
def main():
    a=argparse.ArgumentParser();a.add_argument("mode",choices=("source","run-native","verify-native","run-node","verify-node","run-official","verify-official"))
    for n in ("repo","out","work","prior","setup","tar"):a.add_argument("--"+n,type=Path,required=n=="repo")
    x=a.parse_args();r=x.repo.resolve()
    if x.mode=="source":print(json.dumps(source(r),sort_keys=True));return
    o,w=x.out.resolve(),x.work.resolve();need(not o.is_relative_to(r)and not w.is_relative_to(r)and o!=w,"isolated owner evidence and work")
    prior=None if x.prior is None else x.prior.resolve();setup=None if x.setup is None else x.setup.resolve();tar=None if x.tar is None else x.tar.resolve()
    m,lane=x.mode.split("-",1)
    if m=="run":need(not o.exists()and not w.exists(),"fresh evidence/work");o.mkdir(parents=True);sys.exit(run(r,o,w,lane,prior,setup,tar))
    verify(r,o,w,lane,prior,setup,tar)
if __name__=="__main__":main()
