#!/usr/bin/env python3
"""R87 native BMP24 actual old scope: exact source, literal runtime red and healthy controls."""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path.cwd().resolve()
OWN = ROOT / "scripts/r87-bmp24-old"

def H(raw):
    return hashlib.sha256(raw).hexdigest()

def M(raw):
    return {"bytes":len(raw),"sha256":H(raw)}

def need(ok, why):
    if not ok:
        raise RuntimeError(why)

def save_bytes(path, raw):
    need(not path.exists(),"never overwrite evidence "+str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)

def save(path, obj):
    save_bytes(path,(json.dumps(obj,indent=2,sort_keys=True)+"\n").encode())

def unique(rows):
    out={}
    for k,v in rows:
        need(k not in out,"duplicate JSON key "+k)
        out[k]=v
    return out

def L(raw):
    return json.loads(raw,object_pairs_hook=unique)

def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)

def tx(*args):
    return git(*args).decode().strip()

def exact_file(ref, path, record):
    f=ROOT/path
    need(f.is_file() and not f.is_symlink(),"direct regular tracked source "+path)
    raw=f.read_bytes()
    need(M(raw)=={k:record[k] for k in ("bytes","sha256")},"literal source digest "+path)
    need(tx("rev-parse",ref+":"+path)==record["blob"] and git("show",ref+":"+path)==raw,"literal direct Git source "+path)
    need(git("show","HEAD:"+path)==raw,"same helper source "+path)

def verify_source():
    raw=(OWN/"source-pins.json").read_bytes()
    pins=L(raw)
    need(pins["schema"]=="r87-bmp24-old-source-v1-bound","must bind accepted and canonical first")
    head=tx("rev-parse","HEAD")
    base=pins["base"];can=pins["canonical"]
    for obj in (base,can):
        need(re.fullmatch("[0-9a-f]{40}",obj["commit"]) and re.fullmatch("[0-9a-f]{40}",obj["tree"]),"bound exact identities")
        need(tx("rev-parse",obj["commit"]+"^{tree}")==obj["tree"],"actual exact source tree")
    need(os.environ.get("GITHUB_SHA")==head and re.fullmatch("[0-9a-f]{40}",head),"actual hosted helper checkout")
    need(tx("show","-s","--format=%P",head)==can["commit"] and tx("show","-s","--format=%P",can["commit"])==base["commit"],"exact sole parent chain")
    need(not tx("status","--porcelain","--untracked-files=no"),"no tracked checkout modifications")
    need(base["tree"]==pins["candidateTree"],"accepted exact same promoted candidate tree")
    actual=pins["acceptedMainActual"]
    need(re.fullmatch("[0-9]+",actual["run"]) and re.fullmatch("[0-9a-f]{64}",actual["receiptSha256"]),"exact admitted ordinary main origin pins")
    history=pins["priorFiles"];own=pins["ownFiles"]
    need(len(history)==pins["priorCount"]==207 and len(own)==2 and not (history.keys() & own.keys()),"complete exact asset/facade and own source scopes")
    for n,v in history.items():
        exact_file(base["commit"],n,v)
        need(git("show",can["commit"]+":"+n)==git("show",base["commit"]+":"+n),"all retained canonical prior bytes literal "+n)
    for n,v in own.items():
        exact_file(can["commit"],n,v)
        need(tx("ls-tree",base["commit"],"--",n)=="","new own frozen fixture absent in accepted base")
    prior_raw=(OWN/"prior-retained.json").read_bytes()
    need(M(prior_raw)==pins["priorRetained"],"exact previously admitted corrected actual retained origin")
    previous=L(prior_raw)
    need(previous["schema"]=="r87-bmp24-prior-r86-retained-v1" and previous["status"]=="PASS","independently admitted prior actual")
    need(previous["acceptedR86"]==base and previous["acceptedMainActual"]==actual,"exact previous ordinary acceptance joined")
    origin=previous["correctedNative"]
    need(re.fullmatch("[0-9]+",origin["run"]) and re.fullmatch("[0-9]+",origin["job"]) and re.fullmatch("[0-9]+",origin["artifact"]),"actual previous native IDs")
    for k in ("zip","log","independentReceipt"):
        need(re.fullmatch("[0-9a-f]{64}",origin[k]["sha256"]) and origin[k]["bytes"]>0,"exact original prior evidence "+k)
    need(origin["memberCount"]==len(origin["members"]) and len(origin["members"])>=160,"complete previously admitted actual native member map")
    need(set(previous["profiles"])=={"debug","release"},"both previously admitted actual native profiles")
    source={"checkout":head,"checkoutTree":tx("rev-parse","HEAD^{tree}"),"sourcePins":M(raw),
            "base":base,"canonical":can,"candidate":pins["candidate"],"acceptedMainActual":actual,
            "priorOrigin":M(prior_raw),"priorCorrectedNative":{k:v for k,v in origin.items() if k!="members"},
            "priorCount":len(history),"ownCount":len(own),"run":os.environ.get("GITHUB_RUN_ID"),
            "attempt":os.environ.get("GITHUB_RUN_ATTEMPT"),"job":os.environ.get("GITHUB_JOB")}
    return source,previous

def observe(out,label,cmd,env):
    save(out/(label+".argv.json"),cmd)
    completed=subprocess.run(cmd,cwd=ROOT,env=env,capture_output=True)
    for suffix,raw in ((".stdout",completed.stdout),(".stderr",completed.stderr),(".exit",(str(completed.returncode)+"\n").encode())):
        save_bytes(out/(label+suffix),raw)
    return completed.stdout,completed.stderr,completed.returncode

def exact_manifest(out):
    entries=list(out.rglob("*"))
    need(all(not p.is_symlink() for p in entries),"regular evidence only")
    save(out/"manifest.json",{p.relative_to(out).as_posix():M(p.read_bytes()) for p in sorted(entries) if p.is_file()})

def native(out,source,previous):
    verify=load(ROOT/"scripts/verify-r87-bmp24.py","r87_bmp24_guard")
    tga=load(ROOT/"scripts/verify-r86-tga-gray-alpha.py","r86_tga_guard")
    retained=load(OWN/"verify-retained.py","r87_retained_guard")
    env=os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE="1",CARGO_TERM_COLOR="never",RUSTUP_TOOLCHAIN="1.101.0")
    env.pop("TRIA_ASSET_CORPUS_DIR",None)
    target=Path(env["CARGO_TARGET_DIR"]).resolve()
    need(not target.exists(),"fresh native target directory")
    versions={}
    for label,cmd in (("rust",["rustc","+1.101.0","-Vv"]),("cargo",["cargo","+1.101.0","-Vv"])):
        raw,err,rc=observe(out,label,cmd,env)
        need(rc==0 and not err and b"1.101.0" in raw,"exact pinned toolchain "+label)
        versions[label]=M(raw)
    results={}
    for profile,flags in (("debug",[]),("release",["--release"])):
        d=out/profile
        d.mkdir()
        def run(label,pkg,test,name=None,features=None,extraenv=None):
            cmd=["cargo","+1.101.0","test","--locked","-p",pkg,*flags,"--test",test]
            if features:
                cmd+=["--features",features]
            if name:
                cmd.append(name)
            cmd+=["--","--test-threads=1","--nocapture"]
            if name:
                cmd.append("--exact")
            return observe(d,label,cmd,{**env,**(extraenv or {})})
        a,b,rc=run("r87","tria","r87_bmp24")
        own=verify.native(a.decode(),b.decode(),rc,"old")
        need(own["namedResult"]["passed"]==1 and own["namedResult"]["failed"]==3 and own["oldMissing"]==49,"actual genuine old-red row and test counts")
        save(d/"r87-receipt.json",own)
        a,b,rc=run("r86","tria","r86_tga_gray_alpha")
        r86=tga.native(a.decode(),b.decode(),rc,"corrected")
        save(d/"r86-receipt.json",r86)
        p=previous["profiles"][profile]
        need(r86["namedResult"]==p["r86"]["namedResult"] and r86["rows"]==p["r86"]["rows"] and r86["healthyFacade"]==p["r86"]["healthyFacade"],"all actual previously admitted R86 TGA full raw/rows retained")
        a,b,rc=run("r72","tria-assets","r72_indexed_tga")
        r72=retained.prior_r72(a,b,rc)
        save(d/"r72-receipt.json",r72)
        rawdir=d/"r79-raw"
        rawdir.mkdir()
        a,b,rc=run("r79","tria","r79_dds_bc3",extraenv={"TRIA_R79_DDS_RAW":str(rawdir.resolve())})
        r79=retained.prior_r79(ROOT,a,b,rc,rawdir)
        save(d/"r79-receipt.json",r79)
        need(r72["rows"]==p["r72"]["rows"] and r79["rows"]==p["r79"]["rows"] and r79["rawFiles"]==p["r79"]["rawFiles"],"all previous R72/R79 literal rows and 47 complete raw files exact")
        extensions={}
        for name in retained.EXT_NAMES:
            a,b,rc=run(name,"tria-assets","v1_extensions",name,features="ktx2" if name.startswith("ktx2_") else None)
            current=retained.extension(a,b,rc,name)
            need(all(current[k]==p["extensions"][name][k] for k in ("names","passed","exit")),"exact previous named extension result "+name)
            extensions[name]=current
        save(d/"extensions-receipt.json",extensions)
        results[profile]={"r87":own,"r86":r86,"r72":r72,"r79":r79,"extensions":extensions}
    a,b=results["debug"],results["release"]
    need(all(a[k]["rows"]==b[k]["rows"] for k in ("r87","r86","r72","r79")) and a["r79"]["rawFiles"]==b["r79"]["rawFiles"],"all actual both-profile complete raw/rows exact")
    save(out/"summary.json",{"status":"confirmed_guarded_red","source":source,"versions":versions,
         "allOldRuntimeNamedRedExact":True,"allPreviouslyAdmittedR86RawExact":True,
         "allPriorR72R79RawExact":True,"bothProfilesExact":True,"optionalCorpusNotRun":True,
         "profiles":{k:{"ownPass":v["r87"]["namedResult"]["passed"],"ownFail":v["r87"]["namedResult"]["failed"],
             "validMissing":10,"denialMissing":37,"facadeMissing":2,"oldMissing":v["r87"]["oldMissing"],
             "priorR86Pass":v["r86"]["namedResult"]["passed"],"priorR86Fail":v["r86"]["namedResult"]["failed"],
             "retainedR72Pass":v["r72"]["passed"],"retainedR72Rows":v["r72"]["rowCount"],
             "retainedR79Pass":v["r79"]["passed"],"retainedR79Rows":v["r79"]["rowCount"],
             "retainedR79Raw":len(v["r79"]["rawFiles"]),"retainedNamedExtensions":sorted(v["extensions"])} for k,v in results.items()}})

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("native","official-source"))
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--official-tar",type=Path)
    a=p.parse_args()
    out=a.out.resolve()
    need(out.is_relative_to(ROOT/"dist") and not out.exists(),"fresh isolated output")
    out.mkdir(parents=True)
    try:
        source,previous=verify_source()
        save(out/"source.json",source)
        if a.mode=="native":
            native(out,source,previous)
        else:
            need(a.official_tar is not None,"one shared actual official source tar")
            guard=load(ROOT/"scripts/verify-r87-bmp24.py","r87_official_source_guard")
            ref=guard.official_source(a.official_tar.read_bytes())
            save(out/"official-source.json",ref)
            save(out/"summary.json",{"status":"official_source_only","source":source,"reference":ref,
                 "nativeCodecOrPixelParityClaim":False})
    finally:
        exact_manifest(out)

if __name__=="__main__":
    main()
