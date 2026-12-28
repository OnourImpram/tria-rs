#!/usr/bin/env python3
"""R86 old actual native/official evidence runner. Exact source, named tests only."""
import argparse,hashlib,importlib.util,json,os,re,subprocess,sys,tarfile
from pathlib import Path
ROOT=Path.cwd().resolve()
OWN=ROOT/"scripts/r86-tga-gray-alpha-old"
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
    pin=(OWN/"source-pins.json").read_bytes()
    d=json.loads(pin);need(d["schema"]=="r86-tga-gray-alpha-old-source-v1","exact owner source schema")
    base=d["base"];test=d["canonical"];head=text("rev-parse","HEAD")
    need(re.fullmatch("[0-9a-f]{40}",head) and os.environ.get("GITHUB_SHA")==head,"actual hosted checkout identity")
    need(text("show","-s","--format=%P",head)==test["commit"] and text("rev-parse",test["commit"]+"^{tree}")==test["tree"],"helper direct canonical/tree")
    need(text("show","-s","--format=%P",test["commit"])==base["commit"] and text("rev-parse",base["commit"]+"^{tree}")==base["tree"],"canonical sole exact prior parent")
    need(re.fullmatch(r"[0-9]+",base["acceptedQualityRun"]) and re.fullmatch("[0-9a-f]{64}",base["acceptedDistributionReceiptSha256"]),"accepted previous main proof pin")
    need(not text("status","--porcelain","--untracked-files=no"),"no tracked source changes")
    for group,commit in (("baseFiles",base["commit"]),("ownFiles",test["commit"])):
        rows=d[group]
        need(len(rows)==(205 if group=="baseFiles" else 3),"exact owner closure count")
        for n,v in rows.items():
            path=ROOT/n;need(path.is_file() and not path.is_symlink(),"literal owner file "+n)
            b=path.read_bytes();need(M(b)==v and b==git("show",commit+":"+n) and b==git("show","HEAD:"+n),"owner source byte closure "+n)
    return d,{"checkout":head,"checkoutTree":text("rev-parse","HEAD^{tree}"),"sourcePins":M(pin),"base":base,"canonical":test,"baseCount":len(d["baseFiles"]),"fixtureCount":len(d["ownFiles"]),"run":os.environ.get("GITHUB_RUN_ID"),"attempt":os.environ.get("GITHUB_RUN_ATTEMPT"),"job":os.environ.get("GITHUB_JOB")}
def observe(out,label,cmd,env):
    save(out/(label+".argv.json"),cmd)
    p=subprocess.run(cmd,cwd=ROOT,env=env,capture_output=True)
    for suffix,b in ((".stdout",p.stdout),(".stderr",p.stderr),(".exit",(str(p.returncode)+"\n").encode())):write(out/(label+suffix),b)
    return p.stdout,p.stderr,p.returncode
def exact_manifest(out):
    paths=sorted(p for p in out.rglob("*") if p.is_file())
    need(all(not p.is_symlink() for p in paths),"regular evidence only")
    save(out/"manifest.json",{p.relative_to(out).as_posix():M(p.read_bytes()) for p in paths})
def native(out,source):
    verify=load(ROOT/"scripts/verify-r86-tga-gray-alpha.py","r86_tga_fixture_guard")
    retained=load(OWN/"verify-retained.py","r86_tga_retained_guard")
    env=os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE="1",CARGO_TERM_COLOR="never",RUSTUP_TOOLCHAIN="1.101.0")
    env.pop("TRIA_ASSET_CORPUS_DIR",None)
    target=Path(env["CARGO_TARGET_DIR"]).resolve();need(not target.exists(),"fresh native target directory")
    versions={}
    for name,argv in (("rust",["rustc","+1.101.0","-Vv"]),("cargo",["cargo","+1.101.0","-Vv"])):
        raw,err,rc=observe(out,name,argv,env)
        need(rc==0 and err==b"" and b"1.101.0" in raw,"exact toolchain "+name);versions[name]=M(raw)
    results={}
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
        own=verify.native(a.decode(),b.decode(),rc,"old")
        save(d/"r86-receipt.json",own)
        a,b,rc=run("r72","tria-assets","r72_indexed_tga")
        r72=retained.prior_r72(a,b,rc);save(d/"r72-receipt.json",r72)
        rawdir=d/"r79-raw";rawdir.mkdir()
        a,b,rc=run("r79","tria","r79_dds_bc3",extraenv={"TRIA_R79_DDS_RAW":str(rawdir.resolve())})
        r79=retained.prior_r79(ROOT,a,b,rc,rawdir);save(d/"r79-receipt.json",r79)
        extensions={}
        for name in retained.EXT_NAMES:
            a,b,rc=run(name,"tria-assets","v1_extensions",name,features="ktx2" if name.startswith("ktx2_") else None)
            extensions[name]=retained.extension(a,b,rc,name)
        save(d/"extensions-receipt.json",extensions)
        results[profile]={"r86":own,"r72":r72,"r79":r79,"extensions":extensions}
    a,b=results["debug"],results["release"]
    need(a["r86"]["rows"]==b["r86"]["rows"],"exact full R86 old rows both profiles")
    need(a["r72"]["rows"]==b["r72"]["rows"] and a["r79"]["rows"]==b["r79"]["rows"] and a["r79"]["rawFiles"]==b["r79"]["rawFiles"],"exact retained full row/raw maps both profiles")
    save(out/"summary.json",{"status":"confirmed_guarded_red","source":source,"versions":versions,
        "profiles":{k:{"ownPass":v["r86"]["namedResult"]["passed"],"ownFail":v["r86"]["namedResult"]["failed"],"validMissing":13,"contentMissing":17,"facadeMissing":True,"retainedR72Pass":v["r72"]["passed"],"retainedR72Rows":v["r72"]["rowCount"],"retainedR79Pass":v["r79"]["passed"],"retainedR79Rows":v["r79"]["rowCount"],"retainedR79Raw":len(v["r79"]["rawFiles"]),"retainedNamedExtensions":sorted(v["extensions"])} for k,v in results.items()},
        "actualNativeMissingOnly":True,"profileExactRawAndRows":True,"optionalCorpusNotRun":True})
def official(out,pins,source,tar):
    verify=load(ROOT/"scripts/verify-r86-tga-gray-alpha.py","r86_tga_fixture_guard")
    need(M(tar.read_bytes())==pins["official"]["tar"],"exact shared physical r188 tar")
    # Only explicit package files, no general extraction or links.
    wanted=set(pins["official"]["members"])|{"package/package.json"}
    selected={}
    with tarfile.open(tar,"r:gz") as t:
        for x in t:
            if x.name not in wanted:continue
            need(x.isfile() and x.name not in selected and 0<x.size<=4*1024*1024,"exact regular selected official source file")
            b=t.extractfile(x).read();need(len(b)==x.size,"exact source member extent");selected[x.name]=b
    need(set(selected)==wanted,"all exact selected official package files")
    need(json.loads(selected["package/package.json"])["version"]==pins["official"]["packageVersion"],"exact package self-import metadata")
    directory=Path(os.environ["RUNNER_TEMP"])/"r86-tga-official-selected"
    need(not directory.exists(),"isolated fresh official extraction");directory.mkdir()
    for n,b in selected.items():
        if n in pins["official"]["members"]:need(H(b)==pins["official"]["members"][n],"exact official source digest "+n)
        write(directory/n,b)
    save(out/"official-source.json",{n:M(b) for n,b in sorted(selected.items())})
    raw,err,rc=observe(out,"official",["node",str(ROOT/"scripts/r86-tga-gray-alpha-official.mjs"),str(directory/"package")],{**os.environ,"PYTHONDONTWRITEBYTECODE":"1"})
    need(rc==0 and err==b"","genuine official positive exact exit/empty stderr")
    result=verify.official(raw.decode());save(out/"summary.json",{"status":"official_positive_reference","source":source,"tar":pins["official"]["tar"],"scope":result["scope"],"actualCases":13,"result":result})
def main():
    p=argparse.ArgumentParser();p.add_argument("mode",choices=("native","official"));p.add_argument("--out",required=True,type=Path);p.add_argument("--tar",type=Path)
    a=p.parse_args();out=a.out.resolve()
    need(out.is_relative_to(ROOT/"dist") and not out.exists(),"fresh isolated owner output");out.mkdir(parents=True)
    try:
        pins,source=verify_source();save(out/"source.json",source)
        if a.mode=="native":native(out,source)
        else:need(a.tar is not None,"shared official tar");official(out,pins,source,a.tar)
    finally:
        exact_manifest(out)
if __name__=="__main__":main()
