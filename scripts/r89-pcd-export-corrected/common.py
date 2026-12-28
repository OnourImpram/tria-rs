#!/usr/bin/env python3
"""Exact R89 PCD corrected source and complete previous actual receipt bindings."""
import hashlib,json,subprocess,sys,os
from pathlib import Path
M=lambda b:dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
H=lambda b:hashlib.sha256(b).hexdigest()
SCOPE="scripts/r89-pcd-export-corrected"
BASE="6ed7ff8397fcfb49ac061867947e83d28545a8fa"
CAN="d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8"
CAN_TREE="a138bd11f7e29c1367d6334f38cf85deaedae2f7"
NORM="9daa6348d09721a5ddeb38f68c4fcae11f565c62"
NORM_TREE="5c453b746fa07a1f0628af83652980dfc6c01550"
PRE="6b340d4ee74f9d0097dcd62edd864ec7e601d2c7"
PRE_TREE="3300cbbf66c3a91f10fef434c15ce70a05235cc8"
def need(v,m):
    if not v:raise ValueError(m)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*x):return subprocess.check_output(["git","-C",str(r),*x],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def direct(r,rev,n):return git(r,"show",rev+":"+n)
def status(r):return git(r,"status","--porcelain","--untracked-files=all")
def files(root):
    out={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe raw member")
        if p.is_file():out[p.relative_to(root).as_posix()]=p.read_bytes()
        else:need(p.is_dir(),"unsafe raw file type")
    need(len(out)==len({n.casefold()for n in out}),"casefold distinct raw members");return out
def capture(out,n,argv,cwd):
    argv=list(map(str,argv));x=subprocess.run(argv,cwd=cwd,env={**os.environ,"CARGO_TERM_COLOR":"never","CARGO_INCREMENTAL":"0","PYTHONDONTWRITEBYTECODE":"1"},stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    (out/(n+".stdout")).write_bytes(x.stdout);(out/(n+".stderr")).write_bytes(x.stderr);(out/(n+".exit")).write_text(str(x.returncode)+"\n")
    dump(out/(n+".command.json"),dict(argv=argv,cwd=str(cwd),exit=x.returncode));return x.stdout,x.stderr,x.returncode
def finalize(o,lane):dump(o/"manifest.json",dict(scope="R89 corrected PCD "+lane+" genuine actual",files={n:M(b)for n,b in files(o).items()if n!="manifest.json"}))
def source(r,web=False):
    p=load((r/SCOPE/"source-pins.json").read_bytes());head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(p["normalized"]==NORM and p["normalizedTree"]==NORM_TREE and p["preformat"]==PRE and p["preformatTree"]==PRE_TREE and p["canonical"]==CAN and p["canonicalTree"]==CAN_TREE and p["base"]==BASE,"exact corrected lineage pins")
    for rev,parent,t in ((head,NORM,tree),(NORM,PRE,NORM_TREE),(PRE,CAN,PRE_TREE),(CAN,BASE,CAN_TREE)):
        need(git(r,"show","-s","--format=%P",rev).decode().strip()==parent and git(r,"rev-parse",rev+"^{tree}").decode().strip()==t,"exact sole parent/tree "+rev)
    for n,v in p["oldFixtures"].items():need(M(direct(r,CAN,n))==v,"exact immutable old fixture "+n)
    for n,v in p["normalizedInputs"].items():need(M(direct(r,NORM,n))==v and (r/n).read_bytes()==direct(r,NORM,n)==direct(r,head,n),"exact normalized scoped source "+n)
    changed=status(r).decode().splitlines()
    if web:need(all(x.startswith(" M packages/tria-web/wasm/")and x[3:]in p["generatedPaths"]for x in changed),"only current actual generated ten outputs can differ")
    else:need(not changed,"native/official corrected source clean")
    return dict(head=head,tree=tree,normalized=NORM,normalizedTree=NORM_TREE,preformat=PRE,preformatTree=PRE_TREE,canonical=CAN,canonicalTree=CAN_TREE,base=BASE,oldFixtures=p["oldFixtures"],normalizedInputs=p["normalizedInputs"],formatter=p["formatter"],generatedPaths=p["generatedPaths"])
def guard(r):
    p=r/"scripts/verify-r89-pcd-export.py";g={"__name__":"r89_frozen_expected"};exec(compile(p.read_bytes(),str(p),"exec"),g);return g
def receipt(r,name,pin):
    b=(r/SCOPE/name).read_bytes();need(M(b)==pin,"exact independently admitted actual receipt "+name);return load(b)
NATIVE_PIN=dict(bytes=175101,sha256="abf1ea77cbbcbe37d91f6202822d3b9d03bc2a4550587e9ebd75a95f457c2375")
NODE_PIN=dict(bytes=212181,sha256="6cee4eadf3902e40a5cd9c58af55e4d69570a560be3ae2ba785f48a87f9dce58")
HIST_PIN=dict(bytes=23394,sha256="849dbfeaec1ffc069735204b65e55f30dfecbe1b7d6d3fd6596dd167d8aedac3")
def previous_native(r,old):
    v=receipt(r,"prior-native-independent.json",NATIVE_PIN);rows=files(old)
    need(v["originalProviderConclusion"]=="failure"and v["all12Actual"]and not v["nativeRerun"]and v["all86Crc"]and v["all85Manifest"]and v["wholeImportMetadataOnlyRecovered"]==["core-debug-missing","core-release-missing"]and v["restoration"]["exact"]and v["restoration"]["clean"],"original whole failure retained and independently admitted actual all12 scope")
    need(len(rows)==86 and {n:M(b)for n,b in rows.items()}==v["memberMap"]and load(rows["manifest.json"])["files"]=={n:M(b)for n,b in rows.items()if n!="manifest.json"}and load(rows["summary.json"])==v["originalSummary"]and load(rows["source-pin.json"])==v["source"],"exact admitted original actual all86 expanded raw")
    return v
def previous_web(r,v1dir,v2dir,setupdir):
    from tap_transport import replay_web
    g=guard(r);v=receipt(r,"prior-node-v2-independent.json",NODE_PIN);hist=receipt(r,"prior-node-v1-official-independent.json",HIST_PIN)
    need(v["allExact"]and v["providerConclusion"]=="success"and v["v1FailureRetained"]and v["allEightV1SourceMarkersLiteralV2"]and hist["nodePartial"]["providerWholeConclusion"]=="failure"and hist["nodePartial"]["installedRuntimeNotRun"]and hist["nodePartial"]["strictTypeScriptNotRun"]and hist["official"]["providerConclusion"]=="success","exact prior actual V1 failure and V2 recovery/official positive")
    sets=[]
    for path,pin,count in ((v1dir,hist["nodePartial"]["original"]["members"],28),(v2dir,v["actualNode"]["memberMap"],60),(setupdir,v["actualSetup"]["memberMap"],21)):
        rows=files(path);need(len(rows)==count and {n:M(b)for n,b in rows.items()}==pin and load(rows["manifest.json"])["files"]=={n:M(b)for n,b in rows.items()if n!="manifest.json"},"all exact actual previous expanded raw members");sets.append(rows)
    v1,v2,setup=sets
    need(load(v1["summary.json"])==hist["nodePartial"]["originalSummary"]and load(v2["summary.json"])==dict(classification="confirmed_guarded_red",lane="node",failedGuards=[])and load(setup["summary.json"])==dict(classification="no_gap_observed",lane="setup",failedGuards=[]),"literal prior V1/V2 status distinction")
    prior=[]
    for rows,n in ((v1,"source"),(v2,"source"),(v2,"installed")):
        x=replay_web(g,rows[n+".stdout"],rows[n+".stderr"],int(rows[n+".exit"]),"old")
        prior.append(x["markers"])
    need(prior[0]==prior[1]==prior[2]==v["actualMarkers"],"literal all8 previous actual source/installed and V1 source markers")
    for n in ("source-type-Bundler","source-type-NodeNext","installed-type-Bundler","installed-type-NodeNext"):
        out=g["types"](v2[n+".stdout"].decode(),v2[n+".stderr"].decode(),int(v2[n+".exit"]),"old")
        need(out==load(v2[n+".receipt.json"]),"exact prior actual strict two errors "+n)
    need(load(v2["installed-before.json"])==load(v2["installed-after.json"])==v["priorCanonical"]["packageFiles"] and len(v["priorCanonical"]["packageFiles"])==70,"exact prior installed70")
    return v,hist
def previous_official(r,old):
    v=receipt(r,"prior-node-v1-official-independent.json",HIST_PIN)["official"];rows=files(old)
    need(v["providerConclusion"]=="success"and v["actualTwoPositive"]and v["noExporterParity"]and v["noRendererParity"]and len(rows)==15 and {n:M(b)for n,b in rows.items()}==v["original"]["members"],"exact genuine prior PCD official original all15")
    need(load(rows["manifest.json"])["files"]=={n:M(b)for n,b in rows.items()if n!="manifest.json"}and load(rows["official-source.json"])==v["officialSource"],"exact original official manifest/raw source")
    file="scripts/r89-pcd-export-official.mjs";need((r/file).read_bytes()==direct(r,CAN,file),"unchanged authentic official parser reference script; no rerun")
    g=guard(r);result=g["official"](rows["oracle.stdout"].decode(),rows["oracle.stderr"].decode(),int(rows["oracle.exit"]))
    need(result==v["actualReference"]==load(rows["oracle.receipt.json"]),"pure exact replay of genuine old two positive parser rows")
    return dict(original=v["original"]["original"],sharedTar=v["sharedTarOriginal"]["original"],officialSource=v["officialSource"],actualTwoPositive=True,oldActualOnly=True,newOfficialRuntime=False)
