#!/usr/bin/env python3
"""R86 corrected actual selected TGA native evidence; immutable prior actual raw replay."""
import argparse,hashlib,importlib.util,json,os,re,subprocess,sys,tarfile
from pathlib import Path
ROOT=Path.cwd().resolve()
OWN=ROOT/"scripts/r86-tga-gray-alpha-corrected"
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:{"bytes":len(b),"sha256":H(b)}
def need(ok,why):
    if not ok:raise RuntimeError(why)
def write(p,b):
    need(not p.exists(),"never overwrite evidence "+str(p))
    p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
def save(p,v):
    write(p,(json.dumps(v,indent=2,sort_keys=True)+"\n").encode())
def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod);return mod
def git(*argv):
    return subprocess.check_output(["git",*argv],cwd=ROOT)
def text(*argv):
    return git(*argv).decode().strip()
def verify_source():
    pin=(OWN/"source-pins.json").read_bytes();d=json.loads(pin)
    need(d["schema"]=="r86-tga-gray-alpha-corrected-source-v1","exact corrected owner source schema")
    base=d["base"];can=d["canonical"];pre=d["preformat"];norm=d["normalized"];head=text("rev-parse","HEAD")
    need(re.fullmatch("[0-9a-f]{40}",head) and os.environ.get("GITHUB_SHA")==head,"actual hosted helper checkout identity")
    for child,parent in ((head,norm["commit"]),(norm["commit"],pre["commit"]),(pre["commit"],can["commit"]),(can["commit"],base["commit"])):
        need(text("show","-s","--format=%P",child)==parent,"exact corrected sole-parent chain "+child)
    for ref in (base,can,pre,norm):
        need(text("rev-parse",ref["commit"]+"^{tree}")==ref["tree"],"exact prior/current tree "+ref["commit"])
    need(not text("status","--porcelain","--untracked-files=no"),"no tracked source edits")
    origin_raw=(OWN/"prior-origin.json").read_bytes();need(M(origin_raw)==d["priorOrigin"],"exact independently admitted old origin file")
    origin=json.loads(origin_raw)
    need(origin["acceptedMain"]==base and origin["correctedCanonical"]["commit"]==can["commit"] and origin["correctedCanonical"]["tree"]==can["tree"] and origin["correctedCanonical"]["soleParent"]==base["commit"] and origin["correctedCanonical"]["allOwn3AndPrior205Exact"] is True,"exact original V1/V2 lineage context")
    v1=origin["originalOldCanonical"];need(text("show","-s","--format=%P",v1["commit"])==base["commit"] and text("rev-parse",v1["commit"]+"^{tree}")==v1["tree"] and text("diff","--name-only",v1["commit"],can["commit"]).splitlines()==["apps/studio/src/r86_local_ibl_tests.rs"],"exact fixture-only V2 sibling")
    for n,v in origin["testFiles"].items():
        need(M(git("show",can["commit"]+":"+n))==v and M(git("show",pre["commit"]+":"+n))==v,"frozen test-only preformat "+n)
    for n,v in d["preformatProduct"].items():
        need(M(git("show",pre["commit"]+":"+n))==v,"exact scoped product preformat "+n)
    matrix=git("show",pre["commit"]+":docs/THREEJS_REFERENCE.md").decode()
    need(matrix.count(d["matrixExactRow"])==1,"exact merged scoped matrix row")
    f=d["formatter"];need(all(re.fullmatch("[0-9]+",f[n]) for n in ("run","artifact")) and all(re.fullmatch("[0-9a-f]{64}",f[n]) for n in ("zipSha256","scopeRowsSha256","changedRowsSha256")),"actual exact formatter origin binds")
    rows=d["normalizedFiles"];need(len(rows)==210 and sorted(rows)==d["normalizedPaths"],"complete normalized targeted closure")
    for n,v in rows.items():
        path=ROOT/n;need(path.is_file() and not path.is_symlink(),"literal normalized owner file "+n)
        b=path.read_bytes();need(M(b)==v and b==git("show",norm["commit"]+":"+n) and b==git("show","HEAD:"+n),"exact normalized source "+n)
    return d,origin,{"checkout":head,"checkoutTree":text("rev-parse","HEAD^{tree}"),"sourcePins":M(pin),"base":base,"canonical":can,"preformat":pre,"normalized":norm,"formatter":f,"sourceCount":len(rows),"oldOrigin":M(origin_raw),"run":os.environ.get("GITHUB_RUN_ID"),"attempt":os.environ.get("GITHUB_RUN_ATTEMPT"),"job":os.environ.get("GITHUB_JOB")}

def exact_prior(root,meta):
    paths=sorted(root.rglob("*"));need(all(not q.is_symlink() for q in paths),"no prior symlink")
    rows={q.relative_to(root).as_posix():q.read_bytes() for q in paths if q.is_file()}
    need({n:M(b) for n,b in rows.items()}==meta["members"],"exact previously admitted original extraction member map")
    need(json.loads(rows["manifest.json"])=={n:M(b)for n,b in rows.items()if n!="manifest.json"},"exact prior complete manifest")
    return rows

def replay_prior(out,origin,verify,retained,prior_native,prior_official):
    old=origin["originalOld"];n=exact_prior(prior_native,old["native"]);o=exact_prior(prior_official,old["official"])
    need(len(n)==161 and len(o)==8 and json.loads(n["summary.json"])==old["actualNativeSummary"],"exact old native and official source and summary")
    native_source=json.loads(n["source.json"]);official_source=json.loads(o["source.json"])
    need(native_source["checkout"]==official_source["checkout"]==old["helper"] and native_source["checkoutTree"]==official_source["checkoutTree"]==old["helperTree"] and native_source["run"]==official_source["run"]==old["run"] and native_source["canonical"]==official_source["canonical"]==origin["originalOldCanonical"],"exact actual historical helper lineage")
    need(n["source.json"]!=o["source.json"] and native_source["job"]=="tga-gray-alpha-old" and official_source["job"]=="r188-shared-source","exact original independent jobs")
    prior={}
    for profile in ("debug","release"):
        d=profile+"/"
        raw=lambda label:(n[d+label+".stdout"],n[d+label+".stderr"],int(n[d+label+".exit"]))
        a,b,rc=raw("r86");r86=verify.native(a.decode(),b.decode(),rc,"old")
        a,b,rc=raw("r72");r72=retained.prior_r72(a,b,rc)
        a,b,rc=raw("r79");r79=retained.prior_r79(ROOT,a,b,rc,prior_native/profile/"r79-raw")
        ext={name:retained.extension(*raw(name),name) for name in retained.EXT_NAMES}
        for label,result in (("r86",r86),("r72",r72),("r79",r79),("extensions",ext)):
            need(result==json.loads(n[d+label+"-receipt.json"]),"independent replay exact prior "+d+label)
        prior[profile]={"r86":r86,"r72":r72,"r79":r79,"extensions":ext}
    need(o["official.exit"]==b"0\n" and not o["official.stderr"],"original official exit0")
    official=verify.official(o["official.stdout"].decode())
    need(official==old["officialReference"]==json.loads(o["summary.json"])["result"],"exact full actual official13 positive reference")
    save(out/"prior-replay.json",{"status":"PASS","nativeMembers":len(n),"officialMembers":len(o),"nativeArtifact":old["native"]["artifact"],"officialArtifact":old["official"]["artifact"],"run":old["run"],"oldSource":native_source,"officialSource":official_source,"oldIndependentReceipt":old["independentReceipt"],"allPriorRawMembersLiteralExact":True,"allOriginalNativeReceiptsIndependentlyReplayed":True,"officialPositiveRowsIndependentlyReplayed":13,"priorNativeSummary":old["actualNativeSummary"],"officialResult":official})
    return prior,official

def observe(out,label,cmd,env):
    save(out/(label+".argv.json"),cmd)
    p=subprocess.run(cmd,cwd=ROOT,env=env,capture_output=True)
    for suffix,b in ((".stdout",p.stdout),(".stderr",p.stderr),(".exit",(str(p.returncode)+"\n").encode())):write(out/(label+suffix),b)
    return p.stdout,p.stderr,p.returncode
def exact_manifest(out):
    paths=sorted(p for p in out.rglob("*") if p.is_file())
    need(all(not p.is_symlink() for p in paths),"regular evidence only")
    save(out/"manifest.json",{p.relative_to(out).as_posix():M(p.read_bytes()) for p in paths})
def native(out,source,origin,previous_native,previous_official):
    verify=load(ROOT/"scripts/verify-r86-tga-gray-alpha.py","r86_tga_fixture_guard")
    retained=load(OWN/"verify-retained.py","r86_tga_retained_guard")
    prior,official=replay_prior(out,origin,verify,retained,previous_native,previous_official)
    env=os.environ.copy();env.update(PYTHONDONTWRITEBYTECODE="1",CARGO_TERM_COLOR="never",RUSTUP_TOOLCHAIN="1.101.0")
    env.pop("TRIA_ASSET_CORPUS_DIR",None)
    target=Path(env["CARGO_TARGET_DIR"]).resolve();need(not target.exists(),"fresh native target directory")
    versions={}
    for name,argv in (("rust",["rustc","+1.101.0","-Vv"]),("cargo",["cargo","+1.101.0","-Vv"])):
        raw,err,rc=observe(out,name,argv,env)
        need(rc==0 and err==b"" and b"1.101.0" in raw,"exact pinned toolchain "+name);versions[name]=M(raw)
    results={}
    by_official={r["name"]:r for r in official["results"]}
    for profile,flags in (("debug",[]),("release",["--release"])):
        d=out/profile;d.mkdir()
        def run(label,pkg,test,name=None,features=None,extraenv=None):
            cmd=["cargo","+1.101.0","test","--locked","-p",pkg,*flags,"--test",test]
            if features:cmd+=["--features",features]
            if name:cmd.append(name)
            cmd+=["--","--test-threads=1","--nocapture"]
            if name:cmd.append("--exact")
            return observe(d,label,cmd,{**env,**(extraenv or {})})
        a,b,rc=run("r86","tria","r86_tga_gray_alpha")
        own=verify.native(a.decode(),b.decode(),rc,"corrected")
        save(d/"r86-receipt.json",own)
        old=prior[profile]["r86"];now=own["rows"];before=old["rows"]
        need(now["legacy"]==before["legacy"] and now["domain"]==before["domain"] and now["content"]["encoded-cap"]==before["content"]["encoded-cap"],"exact all prior legacy/domain and encoded cap rows")
        need(now["facade"]["healthy-rgba32"]==before["facade"]["healthy-rgba32"] and own["healthyFacade"]==old["healthyFacade"],"exact prior whole healthy stage frame/depth/GLB/PNG")
        for k,row in now["valid"].items():
            p=before["valid"][k];r=by_official[k]
            need(all(row[f]==p[f] for f in ("wire","width","height")) and row["wire"]==r["wire"] and row["rgba"]==r["rgba"] and row["width"]==str(r["width"]) and row["height"]==str(r["height"]),"exact old authored and genuine official full pixel wire "+k)
        for k,row in now["content"].items():
            p=before["content"][k];need(all(row[f]==p[f] for f in ("wire","dimension_cap","pixels_cap","bytes_cap")),"exact prior denied source/cap wire "+k)
        need(all(now["facade"]["target-rle-v2"][f]==before["facade"]["target-rle-v2"][f] for f in ("source","mtl","wire")),"exact retained target resource wire")
        a,b,rc=run("r72","tria-assets","r72_indexed_tga")
        r72=retained.prior_r72(a,b,rc);save(d/"r72-receipt.json",r72)
        rawdir=d/"r79-raw";rawdir.mkdir()
        a,b,rc=run("r79","tria","r79_dds_bc3",extraenv={"TRIA_R79_DDS_RAW":str(rawdir.resolve())})
        r79=retained.prior_r79(ROOT,a,b,rc,rawdir);save(d/"r79-receipt.json",r79)
        need(r72["rows"]==prior[profile]["r72"]["rows"] and r79["rows"]==prior[profile]["r79"]["rows"] and r79["rawFiles"]==prior[profile]["r79"]["rawFiles"],"prior complete R72/R79 rows and all47 raw retained literally")
        extensions={}
        for name in retained.EXT_NAMES:
            a,b,rc=run(name,"tria-assets","v1_extensions",name,features="ktx2" if name.startswith("ktx2_") else None)
            extensions[name]=retained.extension(a,b,rc,name)
            p=prior[profile]["extensions"][name];need(all(extensions[name][k]==p[k] for k in ("names","passed","exit")),"exact retained v1 named result")
        save(d/"extensions-receipt.json",extensions)
        results[profile]={"r86":own,"r72":r72,"r79":r79,"extensions":extensions}
    a,b=results["debug"],results["release"]
    need(a["r86"]["rows"]==b["r86"]["rows"] and a["r72"]["rows"]==b["r72"]["rows"] and a["r79"]["rows"]==b["r79"]["rows"] and a["r79"]["rawFiles"]==b["r79"]["rawFiles"],"complete actual both profile raw and rows exact")
    save(out/"summary.json",{"status":"no_gap_observed","source":source,"versions":versions,
       "priorOriginalActualExact":True,"official13FullPixelsExact":True,"priorLegacyDomainAndEncodedCapExact":True,"priorHealthyFullFrameDepthGlbExact":True,"targetFullFrameDepthGlbMatchesHealthy":True,
       "retainedAllR72R79RawRowsExact":True,"profileExactRawAndRows":True,"optionalCorpusNotRun":True,
       "profiles":{k:{"ownPass":v["r86"]["namedResult"]["passed"],"ownFail":v["r86"]["namedResult"]["failed"],"validMissing":0,"contentMissing":0,"facadeMissing":False,"retainedR72Pass":v["r72"]["passed"],"retainedR72Rows":v["r72"]["rowCount"],"retainedR79Pass":v["r79"]["passed"],"retainedR79Rows":v["r79"]["rowCount"],"retainedR79Raw":len(v["r79"]["rawFiles"]),"retainedNamedExtensions":sorted(v["extensions"])} for k,v in results.items()}})
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",required=True,type=Path);p.add_argument("--prior-native",required=True,type=Path);p.add_argument("--prior-official",required=True,type=Path)
    a=p.parse_args();out=a.out.resolve();need(out.is_relative_to(ROOT/"dist") and not out.exists(),"fresh isolated owner output");out.mkdir(parents=True)
    try:
        pins,origin,source=verify_source();save(out/"source.json",source)
        native(out,source,origin,a.prior_native,a.prior_official)
    finally:
        exact_manifest(out)
if __name__=="__main__":main()
