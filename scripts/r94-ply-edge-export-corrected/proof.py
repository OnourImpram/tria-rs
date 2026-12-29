#!/usr/bin/env python3
"""R94 corrected explicit PLY edges: actual native and once-produced shared Web; old original replay only."""
import argparse,hashlib,io,json,os,re,runpy,subprocess,sys,tarfile,traceback
from pathlib import Path,PurePosixPath
HERE=Path("scripts/r94-ply-edge-export-corrected")
G=Path("scripts/verify-r94-ply-edge-export.py")
F=Path("packages/tria-web/test/r94-ply-edge-export.test.mjs")
T=Path("packages/tria-web/test/r94-ply-edge-export.types.ts")
CORE="crates/tria-geometry/tests/r94_ply_edge_export.rs"
RAW="crates/tria-wasm/src/geometry/r94_ply_edge_export_tests.rs"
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
def raw_parents(r,c):
    b=git(r,"cat-file","commit",c);need(hashlib.sha1(b"commit "+str(len(b)).encode()+b"\0"+b).hexdigest()==c,"exact commit object identity")
    return [x.decode()[7:]for x in b.split(b"\n\n",1)[0].splitlines()if x.startswith(b"parent ")]
def safe(n):
    p=PurePosixPath(n);need(p.as_posix()==n and not p.is_absolute()and "\\"not in n and all(x not in ("",".","..")for x in n.split("/")),"unsafe member "+n)
def files(p):
    need(p.is_dir()and not p.is_symlink(),"exact existing evidence directory")
    d={}
    for x in sorted(p.rglob("*")):
        need(not x.is_symlink()and x.resolve()==x,"unsafe evidence path "+str(x))
        if x.is_file():
            n=x.relative_to(p).as_posix();safe(n);d[n]=x.read_bytes()
        else:need(x.is_dir(),"regular evidence only")
    need(len(d)==len({n.casefold()for n in d}),"distinct evidence paths");return d
def mm(d):return {n:M(b)for n,b in d.items()}
def checkout_status(r,web):
    p=rd(r/HERE/"source-pins.json");s=git(r,"status","--porcelain","--untracked-files=all").decode().splitlines()
    need(all(x.startswith(" M ")and x[3:]in p["webGeneratedPaths"]for x in s)if web else not s,"only exact generated Web paths may differ")
    return s
def source(r,web=False):
    p=rd(r/HERE/"source-pins.json");need(p["status"]=="BOUND","unbound proof cannot execute")
    base,v1,can,pre,norm,fixture,eff=[p[k]for k in ("acceptedMain","canonicalV1","canonical","preformat","normalized","fixtureCanonical","effectiveNormalized")]
    h,t=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    for v in (base,v1,can,pre,norm,fixture,eff,p["oldHelper"],p["oldV2Helper"]):
        need(re.fullmatch("[0-9a-f]{40}",v["commit"])and git(r,"rev-parse",v["commit"]+"^{tree}").decode().strip()==v["tree"],"immutable exact source tree")
    for a,b in ((base["commit"],v1["commit"]),(v1["commit"],can["commit"]),(can["commit"],pre["commit"]),(pre["commit"],norm["commit"]),(norm["commit"],fixture["commit"]),(fixture["commit"],eff["commit"]),(eff["commit"],h),(v1["commit"],p["oldHelper"]["commit"]),(can["commit"],p["oldV2Helper"]["commit"])):
        need(raw_parents(r,b)==[a],"exact sole source parent")
    old=rd(r/HERE/"prior-old-actual.json");need(M((r/HERE/"prior-old-actual.json").read_bytes())==p["priorOldActualMap"]and old["canonical"]==v1 and old["canonicalV2"]==can and old["oldV2Helper"]==p["oldV2Helper"]and old["helper"]==p["oldHelper"],"literal independently admitted original scopes and V2 carryforward")
    oldp=load(direct(r,p["oldHelper"]["commit"],"scripts/r94-ply-edge-export-old/source-pins.json"))
    need(oldp["fixtures"]==p["canonicalFixtures"]and oldp["retained"]==p["oldRetainedInputs"]and oldp["registrations"]==p["registrations"]and oldp["priorNativeHistorical"]==p["priorNativeHistorical"]and oldp["priorWebJoinPins"]==p["priorWebJoinPins"],"original actual owner source pin closure")
    d=git(r,"diff-tree","--no-commit-id","--name-only","-r",v1["commit"],can["commit"]).decode().splitlines()
    need(set(d)==set(p["v2FixtureOnlyDelta"])and len(d)==2,"exact two unrelated V2 fixture-only repairs")
    for n,z in p["v2FixtureOnlyDelta"].items():
        a,b=direct(r,v1["commit"],n),direct(r,can["commit"],n)
        need(M(a)==z["before"]and M(b)==z["after"],"literal unrelated V2 fixture correction "+n)
    repair=p["fixtureRepair"];rn=repair["path"];ra,rb=direct(r,norm["commit"],rn),direct(r,fixture["commit"],rn);i=repair["offset"];a0=repair["oldLines"].encode();b0=repair["newLines"].encode()
    need(git(r,"diff-tree","--no-commit-id","--name-only","-r",norm["commit"],fixture["commit"]).decode().splitlines()==[rn]and M(ra)=={k:repair["before"][k]for k in ("bytes","sha256")}and M(rb)=={k:repair["after"][k]for k in ("bytes","sha256")}and ra[:i]+b0+ra[i+len(a0):]==rb and rb[:i]+a0+rb[i+len(b0):]==ra,"exact adjacent test-only statement swap; no product change")
    doc=p["comments"];dn=doc["path"];da,db=direct(r,fixture["commit"],dn),direct(r,eff["commit"],dn)
    need(git(r,"diff-tree","--no-commit-id","--name-only","-r",fixture["commit"],eff["commit"]).decode().splitlines()==[dn]and M(da)==doc["before"]and M(db)==doc["after"],"sole new SDK comment child")
    inv=db
    for comment in doc["insertedComments"]:
        q=comment.encode();need(inv.count(q)==1,"literal exact new SDK documentation line");inv=inv.replace(q,b"",1)
    need(inv==da,"exact comments-only inverse")
    need(M((r/HERE/"prior-web-v1-partial-pins.json").read_bytes())==p["priorWebV1PartialMap"],"exact failed original current Web partial receipt")
    f=p["formatter"];need(type(f["run"])is int and f["run"]>0 and type(f["job"])is int and f["job"]>0 and f["artifact"]>0 and re.fullmatch("[0-9a-f]{64}",f["receiptSha256"])and H((r/f["rowsPath"]).read_bytes())==f["rowsSha256"],"admitted formatter actual source rows/receipt")
    fmt={x["path"]:x for x in rd(r/f["rowsPath"])};need(len(fmt)==f["rowCount"],"exact full formatter path rows")
    need(set(p["canonicalFixtures"])==set(p["normalizedFixtures"])and len(p["canonicalFixtures"])==11,"all eleven frozen owner fixtures")
    for n,v in p["canonicalFixtures"].items():
        a,b=direct(r,can["commit"],n),direct(r,norm["commit"],n)
        e=direct(r,eff["commit"],n);need(M(a)==v and a==direct(r,v1["commit"],n)==direct(r,pre["commit"],n)and M(b)==p["normalizedFixtures"][n]and e==direct(r,h,n)==(r/n).read_bytes()and (b!=e)==(n==rn),"frozen fixture and admitted formatter, exact V2 fixture-only inverse "+n)
        if a!=b:
            x=fmt[n];need(n.endswith(".rs")and x["changed"]and (x["before_bytes"],x["before"],x["after_bytes"],x["after"])==(len(a),H(a),len(b),H(b)),"only exact actual formatter change "+n)
    for n,v in p["oldRetainedInputs"].items():need(M(direct(r,base["commit"],n))==v and direct(r,base["commit"],n)==direct(r,v1["commit"],n)==direct(r,can["commit"],n),"literal old source closure "+n)
    for n,v in p["registrations"].items():
        a=direct(r,base["commit"],n);b=direct(r,v1["commit"],n);remove=v["literalRemoved"].encode()
        need(M(a)==v["base"]and M(b)==v["canonical"]and b==a+v["literalAppended"].encode()==direct(r,can["commit"],n)and b.endswith(remove)and M(b[:-len(remove)])==v["projected"],"old desired-only projection exact, V2 identical "+n)
        need((r/n).read_bytes().endswith(v["literalAppended"].encode()),"both current desired+healthy registrations retained "+n)
    need(set(p["currentInputs"])==set(p["v1CurrentInputs"])==set(p["oldRetainedInputs"])|set(p["canonicalFixtures"])|set(p["registrations"])|set(p["productPaths"]),"complete prior and effective owner input closure")
    for n,v in p["currentInputs"].items():
        b=direct(r,eff["commit"],n);a=direct(r,norm["commit"],n);need(M(a)==p["v1CurrentInputs"][n]and (a!=b)==(n in (rn,dn))and M(b)==v and b==direct(r,h,n),"exact effective normalized source closure "+n)
        if not web or n not in p["webGeneratedPaths"]:need((r/n).read_bytes()==b,"literal current normalized disk "+n)
    return dict(head=h,tree=t,postWeb=web,checkoutStatus=checkout_status(r,web),**p)
def guard(r):return runpy.run_path(str(r/G),run_name="frozen_r94_ply_edge_export_corrected")
def record(o,rows,n,v):
    if rows is None:dump(o/n,v)
    else:need(C(load(rows[n]))==C(v),"exact pure replay receipt "+n)
def prior_archive(r,kind,folder):
    old=rd(r/HERE/"prior-old-actual.json");x=old["lanes"][kind];d=files(folder)
    need(mm(d)==x["members"]and len(d)==x["memberCount"]and x["allCRC"]and x["allManifestLiteral"]and x["origin"]["ownHardJoinSuccess"],"complete exact admitted original raw "+kind)
    need(load(d["manifest.json"])["files"]==mm({n:b for n,b in d.items()if n!="manifest.json"})and load(d["summary.json"])==x["summary"],"literal historical original manifest and classification")
    if kind!="setup":
        h=old["helper"];pin=dict(head=h["commit"],tree=h["tree"],**load(direct(r,h["commit"],"scripts/r94-ply-edge-export-old/source-pins.json")))
        need(load(d["source-pin.json"])==pin and not d["final-status.txt"],"historical actual source and clean final state")
    return d,x
def prior_missing(r,d,n,lane,old):
    b,e,c=(d[n+k]for k in (".stdout",".stderr",".exit"))
    need(c==b"101\n","actual old compiler failure")
    q=[load(x)for x in b.splitlines()if x];err=[x["message"]for x in q if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"]
    token="tria_geometry::to_ply_edges_bounded"if lane=="core"else"export_geometry_ply_edges"
    code="E0432"if lane=="core"else"E0599"
    msg=("unresolved import `"+token+"`")if lane=="core"else("no method named `"+token+"` found for reference `&TriaEngine` in the current scope")
    path=CORE if lane=="core"else RAW;raw=direct(r,old["canonical"]["commit"],path);lines=raw.splitlines(keepends=True)
    matches=[(i,l)for i,l in enumerate(lines,1)if token.encode()in l];need(len(matches)==1,"exact old frozen missing API source")
    line,s=matches[0];col=s.index(token.encode())+1;start=sum(map(len,lines[:line-1]))+col-1
    need(len(err)==1 and err[0]["code"]["code"]==code and err[0]["message"]==msg,"sole actual old missing diagnostic")
    sp,=[x for x in err[0]["spans"]if x["is_primary"]]
    need((sp["file_name"].endswith(path)or lane=="raw"and sp["file_name"].endswith(path.removeprefix("crates/tria-wasm/")))and (sp["line_start"],sp["line_end"],sp["column_start"],sp["column_end"],sp["byte_start"],sp["byte_end"])==(line,line,col,col+len(token),start,start+len(token))and len(sp["text"])==1 and sp["text"][0]["text"]==s.decode().rstrip("\n"),"exact prior whole source/span and literal offsets")
    need([x.get("success")for x in q if x.get("reason")=="build-finished"]==[False]and not any(x.startswith("error:")and"could not compile"not in x for x in e.decode().splitlines()),"sole old failed build")
    v=dict(lane=lane,phase="old-missing",diagnostic=err[0],stdout=M(b),stderr=M(e));need(v==load(d[n+".receipt.json"]),"exact old compile raw receipt");return v
def prior_native(r,native,official,tar):
    g=guard(r);d,x=prior_archive(r,"native",native);ref,ri=prior_archive(r,"official",official)
    old=rd(r/HERE/"prior-old-actual.json");b=tar.read_bytes();need(M(b)==old["officialSource"]["inner"],"same genuine carried original r188 tar")
    rv=g["official"](ref["oracle.stdout"].decode(),ref["oracle.stderr"].decode(),int(ref["oracle.exit"]),b)
    need(rv==load(ref["oracle.receipt.json"])and rv["source"]==load(ref["official-source.json"])and len(rv["actual"]["results"])==3 and all(a["index"]is None for a in rv["actual"]["results"]),"exact prior actual three vertex-only positives")
    j=load(d["native-join.json"]);rec={};core=[];raw=[]
    for q in ("debug","release"):
        n=q+"-core-healthy";v=g["native"](d[n+".stdout"].decode(),d[n+".stderr"].decode(),int(d[n+".exit"]),"core-healthy");need(v==load(d[n+".receipt.json"]),"literal healed old native core");rec[n]=v;core.append(v["rows"])
        n=q+"-core-compile";rec[n]=prior_missing(r,d,n,"core",old)
    for f in ("base","assets"):
        for q in ("debug","release"):
            n=f+"-"+q+"-raw-compile";rec[n]=prior_missing(r,d,n,"raw",old)
            n=f+"-"+q+"-raw-healthy";v=g["native"](d[n+".stdout"].decode(),d[n+".stderr"].decode(),int(d[n+".exit"]),"raw-old");need(v==load(d[n+".receipt.json"]),"literal healthy old raw");rec[n]=v;raw.append(v["rows"])
    need(j["results"]==rec and j["actualCoreHealthy"]==j["actualCoreMissing"]==2 and j["actualRawHealthy"]==j["actualRawMissing"]==4 and j["allExact"]and j["allHealthyRawExact"]and j["onlyDesiredTestCfgProjected"]and j["sourceRestored"]and all(v==core[0]for v in core)and all(v==raw[0]for v in raw),"exact full admitted six old native healthy and six intended compile red")
    return core[0],raw[0],rv,dict(allExact=True,oldNative=x["origin"],oldOfficial=ri["origin"],oldNativeJoin=M(d["native-join.json"]),oldOfficialJoin=M(ref["official-join.json"]),priorOfficialActual=rv,oldIndependentReceipt=old["independentReceipt"],v2Carryforward=old["v2CarryforwardReceipt"],newOfficialRuntime=False,newOldRuntime=False)
def prior_node(r,node,setup):
    g=guard(r);n,i=prior_archive(r,"node",node);s,si=prior_archive(r,"setup",setup)
    q=load(s["prior-fresh-verified.json"]);p=rd(r/HERE/"source-pins.json");old=rd(r/HERE/"prior-old-actual.json")
    need(q==load(n["prior-package.json"])and load(s["setup-join.json"])==dict(allExact=True,prior=q,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False),"exact one shared old prior setup")
    need(q["allExact"]and q["acceptedMainCanonicalIdentityExact"]and all(q[k]==v for k,v in p["priorWebJoinPins"].items())and q["priorRawMembers"]==102 and q["priorPackageMembers"]==70 and q["priorPackageFiles"]==load(n["installed-before.json"])==load(n["installed-after.json"]),"old actual prior canonical full70")
    res={}
    for lane in ("source","installed"):
        a,b,c=(n[lane+k]for k in (".stdout",".stderr",".exit"));v=g["web"](a.decode(),b.decode(),int(c),"old","tap");need(v==load(n[lane+".receipt.json"]),"actual archived old "+lane);res[lane]=v
    for mode in ("Bundler","NodeNext"):
        for lane in ("source-type","type"):
            z=lane+"-"+mode;a,b,c=(n[z+k]for k in (".stdout",".stderr",".exit"));v=g["types"](a.decode(),b.decode(),int(c),"old");need(v==load(n[z+".receipt.json"]),"actual old strict missing "+z);res[z]=v
    a,b=res["source"],res["installed"];need(a["markers"]==b["markers"]and a["names"]==b["names"]and len(a["markers"])==8,"literal old actual eight source+installed")
    j=load(n["node-join.json"]);need(j==dict(allExact=True,sourceAndInstalledHealthy=2,sourceAndInstalledIntentionalRed=6,actualRawMarkers=8,allFourStrictMissingOnly=True,installedBeforeAfterExact=True,sharedPriorVerified=True,newWebBuild=False,newPack=False,results=res),"actual old full PLY node join")
    need(i["origin"]["wholeJobConclusion"]=="failure"and i["origin"]["ownHardJoinSuccess"]and old["wholeV1SharedNodeFailureRetained"]and old["assetV1ObserverUploadAndHardJoinSuccess"],"preserve original SDK-caused shared parent failure vs PLY successful scoped hard join")
    return a["markers"],dict(allExact=True,oldNode=i["origin"],oldSetup=si["origin"],oldJoin=M(n["node-join.json"]),sharedSetupJoin=M(s["setup-join.json"]),oldRowsSha256=H(C(a["markers"])),oldIndependentReceipt=old["independentReceipt"],v2Carryforward=old["v2CarryforwardReceipt"],originalSharedJobFailureRetained=True,newOldRuntime=False,newOldPack=False)
def capture(r,o,n,argv,cwd=None):
    if cwd is None:cwd=r
    a=list(map(str,argv));env={**os.environ,"CARGO_TERM_COLOR":"never","CARGO_INCREMENTAL":"0","PYTHONDONTWRITEBYTECODE":"1"}
    x=subprocess.run(a,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    for s,b in ((".stdout",x.stdout),(".stderr",x.stderr),(".exit",(str(x.returncode)+"\n").encode())):(o/(n+s)).write_bytes(b)
    dump(o/(n+".command.json"),dict(argv=a,cwd=str(cwd),exit=x.returncode))
    return x.stdout,x.stderr,x.returncode
def execute_or_replay(r,o,rows,n,argv,cwd=None):
    cwd=r if cwd is None else cwd
    if rows is None:return capture(r,o,n,argv,cwd)
    x,e,v=(rows[n+s]for s in (".stdout",".stderr",".exit"));need(re.fullmatch(rb"(0|1|2|101)\n",v),"exact captured exit "+n);rc=int(v)
    need(load(rows[n+".command.json"])==dict(argv=list(map(str,argv)),cwd=str(cwd),exit=rc),"exact actual command "+n)
    return x,e,rc
def observe(r,o,rows,n,av,checker,keys):
    b,e,c=execute_or_replay(r,o,rows,n,av)
    v=checker(b,e,c);record(o,rows,n+".receipt.json",v)
    keys.update(n+s for s in (".stdout",".stderr",".exit",".command.json",".receipt.json"));return v
def manifest(o,lane):dump(o/"manifest.json",dict(lane=lane,files=mm({n:b for n,b in files(o).items()if n!="manifest.json"})))
def replay_manifest(o,lane):
    rows=files(o);need(load(rows["manifest.json"])==dict(lane=lane,files=mm({n:b for n,b in rows.items()if n!="manifest.json"})),"complete current actual manifest");return rows
def current_native(r,o,w,native,official,tar,rows):
    g=guard(r);old_core,old_raw,ref,prior=prior_native(r,native,official,tar);record(o,rows,"prior-native-official-join.json",prior);keys={"prior-native-official-join.json"}
    for n,av,prefix in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
        b,e,c=execute_or_replay(r,o,rows,n,av);need(c==0 and not e and b.startswith(prefix),"exact pinned actual tool "+n);keys.update(n+s for s in (".stdout",".stderr",".exit",".command.json"))
    rec={};core=[];desired=[];raw=[]
    for q in ("debug","release"):
        for test,lane,target in (("r94_ply_edge_export_controls","core-healthy",core),("r94_ply_edge_export","core-desired",desired)):
            av=["cargo","test","--locked","--target-dir",w/"core-target","-p","tria-geometry"]+(["--release"]if q=="release"else[])+["--test",test,"--","--show-output","--test-threads=1"]
            n=q+"-"+lane;v=observe(r,o,rows,n,av,lambda b,e,c:g["native"](b.decode(),e.decode(),c,lane),keys);rec[n]=M((o/(n+".receipt.json")).read_bytes());target.append(v["rows"]);need(not checkout_status(r,False),"clean current native each")
    for f in ("base","assets"):
        for q in ("debug","release"):
            av=["cargo","test","--locked","--target-dir",w/"wasm-target","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if f=="assets"else[])+(["--release"]if q=="release"else[])+["r94_ply_edges_raw_","--","--show-output","--test-threads=1"]
            n=f+"-"+q+"-raw-current";v=observe(r,o,rows,n,av,lambda b,e,c:g["native"](b.decode(),e.decode(),c,"raw-current"),keys);rec[n]=M((o/(n+".receipt.json")).read_bytes());raw.append(v["rows"]);need(not checkout_status(r,False),"clean unprojected current native each")
    need(all(x==old_core for x in core)and all(x==desired[0]for x in desired)and all(x==raw[0]for x in raw)and all(dict(healthy=x["healthy"])==old_raw for x in raw),"exact all old native healthy and corrected profile raw")
    for k in ("plain","colored","edited"):need(desired[0]["owned"][k]==raw[0]["owned"][k],"exact current native and raw wire "+k)
    of={v["case"]:v["wire"]for v in ref["actual"]["results"]};need(desired[0]["owned"]["plain"]==of["edge-plain"]and desired[0]["owned"]["colored"]==of["edge-colored"],"current exact output wires match earlier genuine positive r188 parser inputs; no edge retention claim")
    v=dict(allExact=True,oldCoreHealthy=2,oldCoreMissing=2,oldRawHealthy=4,oldRawMissing=4,currentCoreHealthyEach=1,currentCoreDesiredEach=3,currentRawPassedEach=3,currentRawFeatureProfiles=4,currentFailures=0,noCfgProjection=True,allOldHealthyRawExact=True,currentProfileRawExact=True,currentNativeAndRawWiresExact=True,currentWireMatchesPriorOfficialInputs=True,newOfficialRuntime=False,newOldRuntime=False,core=core[0],desired=desired[0],raw=raw[0],results=rec)
    record(o,rows,"native-comparison.json",v);keys.add("native-comparison.json");return v,keys
def prior_failed_web_v1(r,folder):
    g=guard(r);p=rd(r/HERE/"prior-web-v1-partial-pins.json");d0=files(folder)
    need(mm(d0)==p["members"]and len(d0)==p["memberCount"]==56 and p["allCRC"]and p["originalWholeFailureRetained"],"literal all56 first failed corrected Web actual members")
    pref="dist/r94-combined-fresh-web/";d={n.removeprefix(pref):b for n,b in d0.items()if n.startswith(pref)}
    own={n.removeprefix("ply-edge-export/"):b for n,b in d.items()if n.startswith("ply-edge-export/")}
    need(set(own)=={"source-pin.json","manifest.json","failure.json","failure-traceback.txt"}and mm(own)==p["ownerPartial"]and load(own["manifest.json"])==dict(lane="web",files=mm({n:b for n,b in own.items()if n!="manifest.json"}))and load(own["failure.json"])==dict(classification="inconclusive",error="one actual shared source SDK and canonical npm producer successful",type="ValueError"),"exact original failed owner partial4/3")
    h=p["origin"]["helper"];pin=load(direct(r,h,"scripts/r94-ply-edge-export-corrected/source-pins.json"));sp=load(own["source-pin.json"])
    need(sp==dict(head=h,tree=p["origin"]["tree"],postWeb=True,checkoutStatus=[" M "+n for n in d["changed.txt"].decode().splitlines()],**pin),"actual original V1 source and generated status")
    need(d["sdk.exit"]==b"1\n"and d["npm-consumer.exit"]==d["sdk-tee.exit"]==d["npm-consumer-tee.exit"]==b"0\n"and "strict-receipt.json"not in d,"original V1 source failure and installed success; global and owner joins absent")
    sdk=d["sdk.log"].decode();npm=d["npm-consumer.log"].decode();main,tail=sdk.split("ℹ tests 899\n",1)
    names=[z[1]for line in main.splitlines()if (z:=re.fullmatch(r"[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)",line))]
    failed=[z[1]for line in main.splitlines()if (z:=re.fullmatch(r"[ \t]*✖ (.+?) \([0-9.eE+-]+ms\)",line))]
    need(len(names)==len(set(names))==898 and failed==[p["sourceNamedFailure"]]and all(x in tail for x in ("ℹ pass 898","ℹ fail 1","types.d.ts:     readonly materialId: MaterialId;","types.d.ts:     readonly slots: readonly TextureMaterialSlot[];")),"literal original V1 source 898/899 and sole JSDoc failure")
    need([n for n in names if n in p["plySourceNamedSuccess"]]==p["plySourceNamedSuccess"],"genuine own eight prior V1 source positives, no whole success transfer")
    blocks=[m.group(0)for m in re.finditer(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm)]
    need(len(blocks)==70 and sum(len(re.findall(r"(?m)^ok \d+ - [^\n]+$",x))for x in blocks)==531 and all(not re.search(r"(?m)^not ok ",x)for x in blocks),"genuine previous complete installed531")
    match=[b for b in blocks if "CPU: R94 existing PLY edge imports and legacy exports"in b];need(len(match)==1,"literal prior owner installed block")
    pk=g["web"](match[0],"",0,"corrected","tap");tag="R94_PLY_EDGES_WEB"
    a=[line[len(tag)+1:]for line in sdk.splitlines()if line.startswith(tag+" ")];b=[line[len(tag)+3:]for line in npm.splitlines()if line.startswith("# "+tag+" ")]
    need(a==b and len(a)==8 and [load(x)for x in a]==pk["markers"]and H(C(pk["markers"]))==p["oldPlyMarkerRowsSha256"]and H("\n".join(a).encode())==p["oldPlyRawMarkerSha256"]and pk["names"]==p["plyInstalledNamedSuccess"],"actual exact V1 source+installed eight PLY positives retained from failed parent")
    need(M(d["npm/tria-rs-web-1.0.0.tgz"])==p["canonicalArchive"]and M(d["npm/web-package-report.json"])==p["canonicalReport"]and M(d["sdk-emission.json"])==p["sdkEmission"],"exact failed V1 actual producer outputs and canonical archive")
    return pk["markers"],dict(allExact=True,originalWholeFailureRetained=True,original=p["origin"],independentPartialReceipt=p["independentReceipt"],sourceTests=899,sourcePassed=898,sourceFailed=1,installedTests=531,installedTapBlocks=70,plyOwnRaw8Positive=True,plyFocusedSourceStrictNotObserved=True,plyOwnerJoinAbsent=True,globalStrictReceiptAbsent=True,plyRawRowsSha256=p["oldPlyMarkerRowsSha256"],plyRawMarkerSha256=p["oldPlyRawMarkerSha256"],newV1Runtime=False)
def current_web(r,e,node,setup,old_web_v1,o,rows):
    g=guard(r);old,pr=prior_node(r,node,setup);v1rows,v1prior=prior_failed_web_v1(r,old_web_v1)
    sdk=(e/"sdk.log").read_bytes();se=(e/"sdk.exit").read_bytes();npm=(e/"npm-consumer.log").read_bytes();ne=(e/"npm-consumer.exit").read_bytes()
    need(se==ne==b"0\n","one actual shared source SDK and canonical npm producer successful")
    spec=sdk.decode();installed=npm.decode()
    names=[x[1]for line in spec.splitlines()if (x:=re.fullmatch(r"[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)",line))]
    need(len(names)==899 and len(set(names))==899,"full source actual 899 unique named observations")
    sr=g["web"](spec,"",0,"corrected","spec")
    blocks=[m.group(0)for m in re.finditer(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",installed)]
    need(len(blocks)==70 and sum(len(re.findall(r"(?m)^ok \d+ - [^\n]+$",x))for x in blocks)==531 and all(not re.search(r"(?m)^not ok ",x)for x in blocks),"full actual installed 70 blocks/531 pass")
    match=[x for x in blocks if "CPU: R94 existing PLY edge imports and legacy exports"in x];need(len(match)==1,"one canonical installed PLY edge TAP8 block")
    pk=g["web"](match[0],"",0,"corrected","tap");a,b=sr["markers"],pk["markers"]
    need(a==b==v1rows and sr["names"]==pk["names"]and len(a)==8 and sr["passed"]==pk["passed"]==8,"literal V2 actual source installed all8 and prior V1 PLY raw positives")
    controls=lambda v:[x for x in v if x["case"]=="healthy"]
    joins=lambda v:[{k:x[k]for k in ("entry","gold","control")}for x in v]
    need(controls(a)==controls(old)and H(C(controls(a)))=="dde2c3c3104a8048acf48d317c57321e298c462a83033c234431e69a33aba1db"and joins(a)==joins(old)and H(C(joins(a)))=="f406b32a6b3520107c275f6138bdc55a76a7d68740fe63e4ea53be5a44384753"and H(C(old))=="87a5691ee204920625043c944eb6b24b53d8751372a0c43d0f4af89ac55c4441","literal all old healthy and all desired input/control bytes")
    ar=(e/"npm/tria-rs-web-1.0.0.tgz").read_bytes();report=(e/"npm/web-package-report.json").read_bytes();rp=load(report);em=(e/"sdk-emission.json").read_bytes();emj=load(em);members={}
    with tarfile.open(fileobj=io.BytesIO(ar),mode="r:gz")as t:
        for x in t:
            safe(x.name);need(x.isfile()and x.name.startswith("package/"),"regular canonical package")
            n=x.name[8:];safe(n);need(n.casefold()not in {k.casefold()for k in members},"distinct canonical package paths");v=t.extractfile(x).read();need(len(v)==x.size,"whole tar extent");members[n]=M(v)
    need(len(members)==70 and rp["archiveBytes"]==len(ar)and rp["archiveSha256"]==H(ar)and {x["path"]:dict(bytes=x["bytes"],sha256=x["sha256"])for x in rp["files"]}==members and emj["compiler"]=="Version 6.0.2"and rp["toolchain"]["typescript"]=="Version 6.0.2","one actual canonical report70 and compiler")
    types=dict(fixtureSha256="8c98bcca7cb10aa907a844f0d0302af61a099b20d8942344073fa3aed3e30033",resolutions=["Bundler","NodeNext"])
    need(H((r/T).read_bytes())==types["fixtureSha256"]and all(installed.splitlines().count("Packed strict declarations passed: "+mode)==1 for mode in types["resolutions"]),"actual packed strict both modes and exact type fixture")
    texts=[line.removeprefix("# R94_PLY_EDGES_WEB ")for line in match[0].splitlines()if line.startswith("# R94_PLY_EDGES_WEB ")]
    witness=dict(sourceFixtureSha256="99304a648547033188ea1edd6e100e3b2860c6b6672d356cc208d49c1dd2b556",installedFixtureSha256="dc85d121c07f0701d6ddb67bcd8ada26434484d3e4c03d68561d884d068aefc9",literalReplacements=6,inverseExact=True,tests=8,markers=a,markerRowsSha256=H(C(a)),rawMarkerSha256=H("\n".join(texts).encode()),retainedOldReferenceExact=True,allEightExact=True,bothCpuCapableEntries=True,ownedLocalBinaryPlyEdges=True,orderedAllStoredVerticesAndPairs=True,typedLossAndCaps=True,noCoercionOrIdConsumption=True,explicitFileByteBudget=8388608,storedVertexLimit=250000,indexItemLimit=750000,noEdgeExporterOrRendererParity=True,types=types)
    need(len(texts)==8 and rp["plyEdgeExportWitness"]==witness,"actual one canonical installed PLY witness literal")
    compiler=r/"packages/tria-web/node_modules/typescript/bin/tsc";keys=set();strict={}
    b0,e0,c0=execute_or_replay(r,o,rows,"typescript-version",["node",compiler,"--version"]);need(b0==b"Version 6.0.2\n"and not e0 and c0==0,"same shared locked compiler");keys.update("typescript-version"+s for s in (".stdout",".stderr",".exit",".command.json"))
    for mode,module in (("Bundler","ESNext"),("NodeNext","NodeNext")):
        n="source-type-"+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[],paths={"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")]}),files=[str(r/T)])
        record(o,rows,n+".json",cfg);keys.add(n+".json")
        v=observe(r,o,rows,n,["node",compiler,"--project",o/(n+".json"),"--pretty","false"],lambda b,e,c:g["types"](b.decode(),e.decode(),c,"corrected"),keys);strict[mode]=dict(config=M((o/(n+".json")).read_bytes()),receipt=M((o/(n+".receipt.json")).read_bytes()),actual=v)
    result=dict(allExact=True,sourceTests=8,installedTests=8,currentRawRows=8,sourceAndInstalledAll8Exact=True,oldHealthyRawExact=True,allOldControlFieldsExact=True,priorNode=pr,priorFailedWebV1=v1prior,priorV1PlyPositiveRowsExact=True,ownerFixture=M((r/F).read_bytes()),typeFixture=M((r/T).read_bytes()),sourceSdkLog=M(sdk),sourceSdkExit=M(se),installedNpmLog=M(npm),installedNpmExit=M(ne),installedTap=M(match[0].encode()),canonicalArchive=M(ar),canonicalReport=M(report),sdkEmission=M(em),packageMembers=70,rawRows=a,rawRowsSha256=H(C(a)),rawMarkerSha256=witness["rawMarkerSha256"],strictSourceModes=strict,strictInstalled=types,newWebRuntimeByOwner=False,newPackByOwner=False,newCompilerInstallByOwner=False,allFourStrictPassed=True)
    return result,keys
def run_native(r,o,w,native,official,tar,verify):
    if verify:
        rows=replay_manifest(o,"native");need(not rows["final-status.txt"],"actual clean native source");p=source(r);need(load(rows["source-pin.json"])==p,"literal current source")
        v,keys=current_native(r,o,w,native,official,tar,rows);keys.update(("source-pin.json","summary.json","manifest.json","final-status.txt"));need(set(rows)==keys and load(rows["summary.json"])==dict(classification="no_gap_observed",lane="native",failedGuards=[],**v),"exact complete current native hard replay")
        print("R94 PLY edge export corrected native PASS",len(rows));return 0
    need(not o.exists()and not w.exists()and not o.is_relative_to(r)and not w.is_relative_to(r),"fresh isolated current native evidence/work");o.mkdir(parents=True);rc=1
    try:
        p=source(r);dump(o/"source-pin.json",p);v,_=current_native(r,o,w,native,official,tar,None);need(not checkout_status(r,False),"clean current native after proof")
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="native",failedGuards=[],**v));rc=0
    except Exception as ex:dump(o/"summary.json",dict(classification="inconclusive",lane="native",type=type(ex).__name__,error=str(ex)));(o/"failure-traceback.txt").write_text(traceback.format_exc())
    finally:(o/"final-status.txt").write_bytes(git(r,"status","--porcelain","--untracked-files=all"));manifest(o,"native")
    print((o/"summary.json").read_text(),end="");return rc
def run_web(r,e,node,setup,old_web_v1,verify):
    o=e/"ply-edge-export"
    if verify:
        rows=replay_manifest(o,"web");p=source(r,True);need(load(rows["source-pin.json"])==p,"exact current generated source status")
        v,keys=current_web(r,e,node,setup,old_web_v1,o,rows);keys.update(("source-pin.json","ply-edge-export-join.json","manifest.json"));need(set(rows)==keys and C(load(rows["ply-edge-export-join.json"]))==C(v),"exact complete current Web owner hard replay")
        print("R94 PLY edge export corrected Web PASS",len(rows));return 0
    need(not o.exists(),"fresh current Web owner evidence");o.mkdir(parents=True);rc=1
    try:
        p=source(r,True);dump(o/"source-pin.json",p);v,_=current_web(r,e,node,setup,old_web_v1,o,None);dump(o/"ply-edge-export-join.json",v);rc=0
    except Exception as ex:dump(o/"failure.json",dict(classification="inconclusive",type=type(ex).__name__,error=str(ex)));(o/"failure-traceback.txt").write_text(traceback.format_exc())
    finally:manifest(o,"web")
    print("R94 PLY edge export corrected Web observer",("PASS"if rc==0 else"INCONCLUSIVE"));return rc
def main():
    a=argparse.ArgumentParser();a.add_argument("mode",choices=("source","run-native","verify-native","run-web","verify-web"))
    for n in ("repo","out","work","old-native","old-official","tar","old-node","old-setup","old-web-v1","evidence"):a.add_argument("--"+n,type=Path,required=n=="repo")
    x=a.parse_args();r=x.repo.resolve()
    if x.mode=="source":print(json.dumps(source(r),sort_keys=True));return
    if x.mode.endswith("native"):sys.exit(run_native(r,x.out.resolve(),x.work.resolve(),x.old_native.resolve(),x.old_official.resolve(),x.tar.resolve(),x.mode.startswith("verify")))
    sys.exit(run_web(r,x.evidence.resolve(),x.old_node.resolve(),x.old_setup.resolve(),x.old_web_v1.resolve(),x.mode.startswith("verify")))
if __name__=="__main__":main()
