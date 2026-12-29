#!/usr/bin/env python3
"""R94 targeted corrected V2 four raw profiles; immutable failed V1 and actual prior core carry."""
import argparse,ast,hashlib,json,os,re,runpy,subprocess,sys,traceback
from pathlib import Path,PurePosixPath
HERE=Path("scripts/r94-ply-edge-export-corrected-v2")
G=Path("scripts/verify-r94-ply-edge-export.py")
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
def parents(r,c):
    b=git(r,"cat-file","commit",c);need(hashlib.sha1(b"commit "+str(len(b)).encode()+b"\0"+b).hexdigest()==c,"exact raw Git commit")
    return [x.decode()[7:]for x in b.split(b"\n\n",1)[0].splitlines()if x.startswith(b"parent ")]
def status(r):return git(r,"status","--porcelain","--untracked-files=all")
def safe(n):
    p=PurePosixPath(n);need(p.as_posix()==n and not p.is_absolute()and "\\"not in n and all(x not in ("",".","..")for x in n.split("/")),"unsafe member "+n)
def files(p):
    need(p.is_dir()and not p.is_symlink(),"actual evidence directory")
    d={}
    for x in sorted(p.rglob("*")):
        need(not x.is_symlink()and x.resolve()==x,"unsafe evidence path")
        if x.is_file():n=x.relative_to(p).as_posix();safe(n);d[n]=x.read_bytes()
        else:need(x.is_dir(),"regular evidence only")
    need(len(d)==len({n.casefold()for n in d}),"distinct member paths");return d
def mm(d):return {n:M(b)for n,b in d.items()}
def source(r):
    p=rd(r/HERE/"source-pins.json");need(p["status"]=="BOUND-SOURCE-ONLY","exact source-bound owner")
    v1,v2,eff,h1=[p[k]for k in ("v1Normalized","v2Canonical","effectiveCanonical","v1Helper")];h,t=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    for q in (v1,v2,eff,h1):need(git(r,"rev-parse",q["commit"]+"^{tree}").decode().strip()==q["tree"],"exact historical tree")
    need(parents(r,h)==[eff["commit"]]and parents(r,eff["commit"])==[v2["commit"]]and parents(r,v2["commit"])==parents(r,h1["commit"])==[v1["commit"]]and not status(r),"sole exact fixture and comments children and clean helper")
    n=p["fixture"]["path"];a,b=direct(r,v1["commit"],n),direct(r,v2["commit"],n);i=p["fixture"]["offset"];old=p["fixture"]["oldLines"].encode();new=p["fixture"]["newLines"].encode()
    need(git(r,"diff-tree","--no-commit-id","--name-only","-r",v1["commit"],v2["commit"]).decode().splitlines()==[n]and M(a)=={k:p["fixture"]["before"][k]for k in ("bytes","sha256")}and M(b)=={k:p["fixture"]["after"][k]for k in ("bytes","sha256")}and a[i:i+len(old)]==old and b[i:i+len(new)]==new and a[:i]+new+a[i+len(old):]==b and b[:i]+old+b[i+len(new):]==a,"sole exact adjacent fixture statement swap, reversible")
    doc=p["comments"];dn=doc["path"];da,db=direct(r,v2["commit"],dn),direct(r,eff["commit"],dn)
    need(git(r,"diff-tree","--no-commit-id","--name-only","-r",v2["commit"],eff["commit"]).decode().splitlines()==[dn]and M(da)==doc["before"]and M(db)==doc["after"],"sole SDK comments-only child")
    restored=db
    for comment in doc["insertedComments"]:
        q=comment.encode();need(restored.count(q)==1,"literal exact SDK doc comment");restored=restored.replace(q,b"",1)
    need(restored==da,"exact inverse both comments; no product semantics changed")
    need(M(direct(r,h1["commit"],"scripts/r94-ply-edge-export-corrected/source-pins.json"))==p["v1OwnerSourcePins"]and load(direct(r,h1["commit"],"scripts/r94-ply-edge-export-corrected/source-pins.json"))["currentInputs"]==p["v1CurrentClosure"],"exact previously bound owner closure")
    need(set(p["v1CurrentClosure"])==set(p["v2CurrentClosure"])and len(p["v2CurrentClosure"])==290,"full original and current closure")
    for k,v in p["v2CurrentClosure"].items():
        a,b=direct(r,v1["commit"],k),direct(r,eff["commit"],k)
        need(M(a)==p["v1CurrentClosure"][k]and M(b)==v and (a!=b)==(k in (n,dn))and b==direct(r,h,k)==(r/k).read_bytes(),"literal current source closure "+k)
    need(M((r/HERE/"prior-v1-partial-pins.json").read_bytes())==p["priorPartialMap"],"exact original failed archive and independent scoped receipt")
    return dict(head=h,tree=t,checkoutStatus=[],**p)
def guard(r):return runpy.run_path(str(r/G),run_name="frozen_r94_ply_edges_v2")
def prior_v1(r,folder):
    g=guard(r);p=rd(r/HERE/"source-pins.json");old=rd(r/HERE/"prior-v1-partial-pins.json");d=files(folder)
    need(mm(d)==old["members"]and len(d)==old["memberCount"]==38 and old["allCRC"]and old["allManifestLiteral"]and old["originalFailurePreserved"],"all38 literal original failed actual archive members")
    need(load(d["manifest.json"])==dict(lane="native",files=mm({n:b for n,b in d.items()if n!="manifest.json"}))and not d["final-status.txt"]and load(d["summary.json"])==dict(classification="inconclusive",error="actual all successful native records",lane="native",type="ValueError"),"original actual V1 whole failure and clean checkout")
    h=p["v1Helper"];v=load(direct(r,h["commit"],"scripts/r94-ply-edge-export-corrected/source-pins.json"))
    need(load(d["source-pin.json"])==dict(head=h["commit"],tree=h["tree"],postWeb=False,checkoutStatus=[],**v),"original actual exact V1 normalized source pin")
    prev=load(d["prior-native-official-join.json"]);need(M(d["prior-native-official-join.json"])==old["priorNativeOfficialJoin"]and prev["oldIndependentReceipt"]==old["priorNativeHistoricalReceipt"]and prev["v2Carryforward"]==old["priorV2Carryforward"]and prev["allExact"]and not prev["newOfficialRuntime"]and not prev["newOldRuntime"],"original admitted previous old native and official reference, no rerun")
    ref=prev["priorOfficialActual"]["actual"]["results"];need(len(ref)==3 and all(a["index"]is None for a in ref),"prior three genuine vertex-only positive observations")
    cwd=Path(load(d["rustc.command.json"])["cwd"]);av=load(d["debug-core-healthy.command.json"])["argv"];w=Path(av[av.index("--target-dir")+1]).parent
    core={};digest={}
    for q in ("debug","release"):
        for target,lane in (("r94_ply_edge_export_controls","core-healthy"),("r94_ply_edge_export","core-desired")):
            n=q+"-"+lane;b,e,c=(d[n+k]for k in (".stdout",".stderr",".exit"));av=["cargo","test","--locked","--target-dir",str(w/"core-target"),"-p","tria-geometry"]+(["--release"]if q=="release"else[])+["--test",target,"--","--show-output","--test-threads=1"]
            need(c==b"0\n"and load(d[n+".command.json"])==dict(argv=av,cwd=str(cwd),exit=0),"literal actual previous core command "+n)
            z=g["native"](b.decode(),e.decode(),0,lane);need(z==load(d[n+".receipt.json"])and M(d[n+".receipt.json"])==old["actualFourCore"][n]["receipt"]and H(C(z["rows"]))==old["actualFourCore"][n]["rowsSha256"],"actual V1 scoped core raw positive "+n);core[n]=z["rows"];digest[n]=M(d[n+".receipt.json"])
    need(core["debug-core-healthy"]==core["release-core-healthy"]and core["debug-core-desired"]==core["release-core-desired"],"literal core profile equality from V1 actual")
    n="base-debug-raw-current";b,e,c=(d[n+k]for k in (".stdout",".stderr",".exit"));src=b.decode();meta=old["actualBaseDebugRaw"]
    need(c==b"101\n"and M(b)==meta["stdout"]and M(e)==meta["stderr"]and load(d[n+".command.json"])==meta["actualCommand"],"actual failed V1 base/debug raw exact bytes")
    outcomes=re.findall(r"(?m)^test (.+?) \.\.\. (ok|FAILED)$",src);need([list(x)for x in outcomes]==meta["namedOutcomes"]and re.findall(r"(?m)^test result: FAILED\. (\d+) passed; (\d+) failed; 0 ignored; 0 measured;",src)==[("2","1")],"actual raw two successes one named failure")
    rows=g["native_words"](src,"R94_PLY_EDGES_RAW");need(set(rows)=={"healthy","owned"}and H(C(rows))==meta["actualRowsSha256"],"literal two actual raw positives, no unobserved denial receipt")
    m=re.search(r"(?m)^thread 'geometry::r94_ply_edge_export_tests::r94_ply_edges_raw_exact_atomic_denials' \(\d+\) panicked at src/geometry/r94_ply_edge_export_tests\.rs:111:9:\nassertion `left == right` failed\n  left: (.+)\n right: (.+)$",src)
    need(m is not None and len(re.findall(r"(?m)^thread .* panicked at ",src))==1,"sole original failed fixture assertion")
    l,q=map(ast.literal_eval,m.groups());lt,rt=map(load,(l[2],q[2]));need(l[0]==q[0]==meta["counts"]and l[1]==q[1]and M(l[1].encode())==meta["scene"]and lt==meta["telemetryAfterExplicitFrame"]and rt==meta["telemetryBeforeExplicitFrame"]and {k:(rt[k],lt[k])for k in lt if lt[k]!=rt[k]}=={"frame_count":(0,1),"draws":(0,1)},"complete actual V1 pre-render telemetry mismatch only")
    need(all(core["debug-core-desired"]["owned"][k]==rows["owned"][k]for k in ("plain","colored","edited")),"actual prior V1 core and raw golden wires")
    of={a["case"]:a["wire"]for a in ref};need(rows["owned"]["plain"]==of["edge-plain"]and rows["owned"]["colored"]==of["edge-colored"],"prior exact r188 vertex-only inputs")
    j=dict(allExact=True,originalV1FailureRetained=True,originalV1=old["origin"],independentV1PartialReceipt=old["independentReceipt"],priorNativeOfficial=prev,priorCore4Each=True,priorCoreActual=digest,priorRaw2Passed1Failed=True,priorRawActualRowsSha256=H(C(rows)),priorRawUnobservedProfiles=["base-release","assets-debug","assets-release"],newOldRuntime=False,newCoreRuntime=False,newOfficialRuntime=False)
    return core,rows,j
def capture(r,o,n,av,rows):
    a=list(map(str,av))
    if rows is None:
        v=subprocess.run(a,cwd=r,env={**os.environ,"CARGO_TERM_COLOR":"never","CARGO_INCREMENTAL":"0","PYTHONDONTWRITEBYTECODE":"1"},stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False);b,e,c=v.stdout,v.stderr,v.returncode
        for k,x in ((".stdout",b),(".stderr",e),(".exit",(str(c)+"\n").encode())):(o/(n+k)).write_bytes(x)
        dump(o/(n+".command.json"),dict(argv=a,cwd=str(r),exit=c))
    else:
        b,e,v=(rows[n+k]for k in (".stdout",".stderr",".exit"));need(re.fullmatch(rb"(0|1|2|101)\n",v),"literal actual exit");c=int(v)
        need(load(rows[n+".command.json"])==dict(argv=a,cwd=str(r),exit=c),"exact current captured command "+n)
    return b,e,c
def record(o,rows,n,v):
    if rows is None:dump(o/n,v)
    else:need(load(rows[n])==v,"literal pure current replay "+n)
def current(r,o,w,old,rows):
    g=guard(r);core,prior,j=prior_v1(r,old);record(o,rows,"prior-v1-join.json",j);keys={"prior-v1-join.json"}
    for n,av,prefix in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
        b,e,c=capture(r,o,n,av,rows);need(c==0 and not e and b.startswith(prefix),"actual pinned current tool");keys.update(n+k for k in (".stdout",".stderr",".exit",".command.json"))
    observed={};raw=[]
    for f in ("base","assets"):
        for q in ("debug","release"):
            n=f+"-"+q+"-raw-current";av=["cargo","test","--locked","--target-dir",w/"wasm-target","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if f=="assets"else[])+(["--release"]if q=="release"else[])+["r94_ply_edges_raw_","--","--show-output","--test-threads=1"]
            b,e,c=capture(r,o,n,av,rows);v=g["native"](b.decode(),e.decode(),c,"raw-current")
            record(o,rows,n+".receipt.json",v);observed[n]=M((o/(n+".receipt.json")).read_bytes());raw.append(v["rows"])
            keys.update(n+k for k in (".stdout",".stderr",".exit",".command.json",".receipt.json"));need(not status(r),"clean V2 actual source after every raw profile")
    need(all(x==raw[0]for x in raw)and all(x["healthy"]==prior["healthy"]and x["owned"]==prior["owned"]for x in raw),"all four actual raw profiles identical and complete V1 raw positives retained")
    need(all(raw[0]["owned"][k]==core["debug-core-desired"]["owned"][k]for k in ("plain","colored","edited")),"all fresh V2 raw wire equal actual archived V1 core positives")
    result=dict(allExact=True,originalV1FailureRetained=True,carriedV1CoreHealthyEach=1,carriedV1CoreDesiredEach=3,carriedV1RawTwoPositive=True,currentRawFeatureProfiles=4,currentRawPassedEach=3,currentRawFailures=0,currentTypedDenialsAllFour=True,noCfgProjection=True,allCurrentRawExact=True,v1CoreAndV1RawPositiveRetainedExact=True,newCoreRuntime=False,newOfficialRuntime=False,newOldRuntime=False,priorCore=core,priorV1RawPositive=prior,currentRaw=raw[0],results=observed)
    record(o,rows,"raw-comparison.json",result);keys.add("raw-comparison.json");return result,keys
def manifest(o):return dict(lane="raw-v2",files=mm({n:b for n,b in files(o).items()if n!="manifest.json"}))
def run(r,o,w,old,verify):
    if verify:
        rows=files(o);need(load(rows["manifest.json"])==manifest(o)and not rows["final-status.txt"],"complete exact actual raw V2 manifest and clean source");p=source(r);need(load(rows["source-pin.json"])==p,"exact current source binding")
        v,keys=current(r,o,w,old,rows);keys.update(("source-pin.json","summary.json","manifest.json","final-status.txt"));need(set(rows)==keys and len(rows)==34 and load(rows["summary.json"])==dict(classification="no_gap_observed",lane="raw-v2",failedGuards=[],**v),"mandatory full current actual pure hard replay")
        print("R94 PLY targeted corrected V2 raw PASS",len(rows));return 0
    need(not o.exists()and not w.exists()and not o.is_relative_to(r)and not w.is_relative_to(r),"fresh isolated raw proof")
    o.mkdir(parents=True);rc=1
    try:
        p=source(r);dump(o/"source-pin.json",p);v,_=current(r,o,w,old,None);need(not status(r),"exact clean final source");dump(o/"summary.json",dict(classification="no_gap_observed",lane="raw-v2",failedGuards=[],**v));rc=0
    except Exception as ex:dump(o/"summary.json",dict(classification="inconclusive",lane="raw-v2",error=str(ex),type=type(ex).__name__));(o/"failure-traceback.txt").write_text(traceback.format_exc())
    finally:(o/"final-status.txt").write_bytes(status(r));dump(o/"manifest.json",manifest(o))
    print((o/"summary.json").read_text(),end="");return rc
def main():
    a=argparse.ArgumentParser();a.add_argument("mode",choices=("source","run","verify"));a.add_argument("--repo",type=Path,required=True);a.add_argument("--out",type=Path);a.add_argument("--work",type=Path);a.add_argument("--old-v1",type=Path)
    x=a.parse_args();r=x.repo.resolve()
    if x.mode=="source":print(json.dumps(source(r),sort_keys=True));return
    sys.exit(run(r,x.out.resolve(),x.work.resolve(),x.old_v1.resolve(),x.mode=="verify"))
if __name__=="__main__":main()
