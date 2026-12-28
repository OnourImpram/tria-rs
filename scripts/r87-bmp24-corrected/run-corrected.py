#!/usr/bin/env python3
"""R87 native BMP24 actual corrected scope: exact source, literal previous red and current healthy controls."""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path.cwd().resolve()
OWN = ROOT / "scripts/r87-bmp24-corrected"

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
    need(pins["schema"]=="r87-bmp24-corrected-source-v1-bound","must bind exact normalized and formatter actual first")
    head=tx("rev-parse","HEAD")
    base,can,pre,norm=(pins[k] for k in ("base","canonical","preformat","normalized"))
    for obj in (base,can,pre,norm):
        need(re.fullmatch("[0-9a-f]{40}",obj["commit"]) and re.fullmatch("[0-9a-f]{40}",obj["tree"]),"bound exact identities")
        need(tx("rev-parse",obj["commit"]+"^{tree}")==obj["tree"],"actual exact source tree")
    need(os.environ.get("GITHUB_SHA")==head and re.fullmatch("[0-9a-f]{40}",head),"actual hosted helper checkout")
    chain=[head,norm["commit"],pre["commit"],can["commit"],base["commit"]]
    need(all(tx("show","-s","--format=%P",p)==q for p,q in zip(chain,chain[1:])),"exact sole parent chain")
    need(not tx("status","--porcelain","--untracked-files=no"),"no tracked checkout modifications")
    need(base["tree"]==pins["candidateTree"],"accepted exact same promoted candidate tree")
    actual=pins["acceptedMainActual"]
    need(actual=={"run":"52320920363","receiptSha256":"36bdad7707e165dd0bd9078b350d094a248f260289b139415f75a6e666cf6cbb"},"exact admitted ordinary main origin pins")
    fmt=pins["formatter"]
    need(all(re.fullmatch("[0-9]+",fmt[k]) for k in ("run","job","artifact")) and
         all(re.fullmatch("[0-9a-f]{64}",fmt[k]) for k in ("zipSha256","receiptSha256","scopeRowsSha256","changedRowsSha256")) and (fmt["scopeRows"],fmt["changedRows"],fmt["commands"])==(22,16,15),"exact admitted formatter origin")
    history=pins["priorFiles"];own=pins["ownFiles"]
    need(len(history)==pins["priorCount"]==207 and len(own)==2 and not (history.keys() & own.keys()),"complete exact prior asset/facade and own source scopes")
    canfiles,prel,norml=(pins[k] for k in ("canonicalFiles","preformatFiles","normalizedFiles"))
    need(set(canfiles)==set(prel)==set(norml)==set(history)|set(own)|{"docs/ASSETS.md","docs/THREEJS_REFERENCE.md"} and len(norml)==pins["currentCount"]==211,"complete current exact source scope")
    for n,v in history.items():
        need(M(git("show",base["commit"]+":"+n))=={k:v[k] for k in ("bytes","sha256")} and tx("rev-parse",base["commit"]+":"+n)==v["blob"] and canfiles[n]==v,"canonical prior direct bytes literal "+n)
    for n,v in own.items():
        need(canfiles[n]==v and prel[n]==v and not tx("ls-tree",base["commit"],"--",n),"own frozen source literal through preformat "+n)
    for n in norml:
        for ref,record in ((can["commit"],canfiles[n]),(pre["commit"],prel[n])):
            need(M(git("show",ref+":"+n))=={k:record[k] for k in ("bytes","sha256")} and tx("rev-parse",ref+":"+n)==record["blob"],"direct earlier source "+n)
        exact_file(norm["commit"],n,norml[n])
    need(sorted(n for n in norml if canfiles[n]!=prel[n])==pins["preformatChanged"] and sorted(n for n in norml if prel[n]!=norml[n])==pins["formatChanged"],"exact scope delta lists")
    need(all({k:prel[n][k] for k in ("bytes","sha256")}==v for n,v in pins["productPreformat"].items()),"exact owner product preformat bytes")
    need(norml["scripts/verify-r87-bmp24.py"]==own["scripts/verify-r87-bmp24.py"],"frozen Python oracle unchanged")
    prior_raw=(OWN/"prior-retained.json").read_bytes()
    need(M(prior_raw)==pins["priorRetained"],"exact previously admitted corrected actual retained origin")
    previous=L(prior_raw)
    need(previous["schema"]=="r87-bmp24-prior-r86-retained-v1" and previous["status"]=="PASS","independently admitted earlier actual")
    need(previous["acceptedR86"]==base and previous["acceptedMainActual"]==actual,"exact previous ordinary acceptance joined")
    origin=previous["correctedNative"]
    need(origin["memberCount"]==len(origin["members"])==162,"complete prior actual native member map")
    need(set(previous["profiles"])=={"debug","release"},"both earlier actual profiles")
    old_raw=(OWN/"prior-old.json").read_bytes()
    need(M(old_raw)==pins["oldOrigin"],"exact independently admitted genuine old origin")
    old=L(old_raw)
    verify_old_origin(old,pins,base,can,actual)
    source={"checkout":head,"checkoutTree":tx("rev-parse","HEAD^{tree}"),"sourcePins":M(raw),
            "base":base,"canonical":can,"preformat":pre,"normalized":norm,"formatter":fmt,
            "acceptedMainActual":actual,"priorOrigin":M(prior_raw),"oldOrigin":M(old_raw),
            "priorCorrectedNative":{k:v for k,v in origin.items() if k!="members"},
            "priorCount":len(history),"ownCount":len(own),"sourceCount":len(norml),
            "run":os.environ.get("GITHUB_RUN_ID"),"attempt":os.environ.get("GITHUB_RUN_ATTEMPT"),"job":os.environ.get("GITHUB_JOB")}
    return source,previous,old

def verify_old_origin(old,pins,base,can,actual):
    need(old["schema"]=="r87-bmp24-genuine-old-origin-v1" and old["status"]=="PASS" and old["run"]=="52329903512","genuine original actual old only")
    guard=load(ROOT/"scripts/verify-r87-bmp24.py","r87_prior_old_guard")
    for label,count,job,artifact,indfile,expected in (
        ("native",171,"161845984800","18063949232","prior-native-independent.json",{"bytes":47156,"sha256":"a03cb6ff44043800c7da2d4da5e67c2415f434cf19a62bf46f942255dfe174c3"}),
        ("official",4,"161845984233","18064012290","prior-official-independent.json",{"bytes":7431,"sha256":"c796c463038a5b38af62a95c48c240d79b9feec9b290509a43af0251db5d86ab"})):
        data=(OWN/indfile).read_bytes()
        need(M(data)==old[label+"Independent"]==expected,"exact independently admitted original receipt "+label)
        independent=L(data);r=old[label]
        need(independent["allExact"] is True and independent["run"]==old["run"] and r["job"]==job and r["artifact"]==artifact and r["crc"]==count and r["manifestRows"]==count-1 and len(r["members"])==count,"exact old provider artifact and full member map")
        need(all(r[k]==independent[k] for k in r),"literal old source and original receipt map "+label)
        src=r["source"]
        need(src["checkout"]=="758ad1982d4414b66e5e156eab6db813b94ee16b" and src["checkoutTree"]=="0368508b17db6e0537765396910b6ae8c8bab54b" and
             src["base"]==base and src["canonical"]==can and src["acceptedMainActual"]==actual and src["sourcePins"]==pins["oldOwnerSourcePins"] and src["priorOrigin"]==pins["priorRetained"],"exact prior original source/lineage "+label)
    need(old["official"]["nativeCodecOrPixelParityClaim"] is False and old["official"]["officialTar"]==old["officialSourceShared"]["inner"] and
         old["official"]["officialSourceExact"]["scope"]=="source only, browser image element delegation; no r188 native BMP codec or pixel parity claim","source-only official claim retained")
    need(set(old["profiles"])=={"debug","release"},"old both profiles")
    for profile,record in old["profiles"].items():
        raw=record["ownRaw"];member=old["native"]["members"]
        need(set(raw)=={"stdout","stderr","exit","argv.json"},"complete old command raw")
        need(all(M(v.encode())==member[profile+"/r87."+k] for k,v in raw.items()),"literal old native stdout/stderr/exit/argv")
        need(M((json.dumps(record["receipt"],indent=2,sort_keys=True)+"\n").encode())==member[profile+"/r87-receipt.json"],"literal old receipt source")
        obs=guard.native(raw["stdout"],raw["stderr"],int(raw["exit"]),"old")
        need(obs==record["receipt"] and obs["oldMissing"]==49 and obs["namedResult"]["passed"]==1 and obs["namedResult"]["failed"]==3,"actual old raw replay 1 healthy 3 deliberate red")
    need(old["profiles"]["debug"]["receipt"]["rows"]==old["profiles"]["release"]["receipt"]["rows"],"actual both old complete rows exact")

def compare_old_current(old,current):
    a,b=old["rows"],current["rows"]
    need(current["namedResult"]["passed"]==4 and current["namedResult"]["failed"]==0 and current["oldMissing"]==0,"all current actual native tests")
    need(a["legacy"]==b["legacy"] and a["legacyDenial"]==b["legacyDenial"] and old["healthyFacade"]==current["healthyFacade"] and a["facade"]["healthy-tga24"]==b["facade"]["healthy-tga24"],"exact old healthy complete RGBA/CPU/GLB/owned rows retained")
    need(set(a["valid"])==set(b["valid"]) and set(a["denials"])==set(b["denials"]) and set(a["facade"])==set(b["facade"]),"all old/current case identities")
    need(all(all(v[k]==b["valid"][n][k] for k in ("case","wire","width","height")) for n,v in a["valid"].items()),"all 10 valid old input literal")
    need(all(all(v[k]==b["denials"][n][k] for k in ("case","wire","bytes_cap","dimension_cap","pixels_cap")) for n,v in a["denials"].items()) and a["denials"]["encoded-cap"]==b["denials"]["encoded-cap"],"all 38 old exact malformed wires/caps and same encoded cap")
    need(all(all(v[k]==b["facade"][n][k] for k in ("case","wire","source","mtl","resource_exact")) for n,v in a["facade"].items()),"all old/current exact MTL/OBJ/image inputs")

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

def native(out,source,previous,old):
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
        own=verify.native(a.decode(),b.decode(),rc,"corrected")
        compare_old_current(old["profiles"][profile]["receipt"],own)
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
    save(out/"summary.json",{"status":"confirmed_corrected_native","source":source,"versions":versions,
         "allFourActualTestsExact":True,"priorGenuineOldRawReplayed":True,"allPriorOldHealthyAndInputWiresExact":True,"allPreviouslyAdmittedR86RawExact":True,
         "allPriorR72R79RawExact":True,"bothProfilesExact":True,"optionalCorpusNotRun":True,
         "profiles":{k:{"ownPass":v["r87"]["namedResult"]["passed"],"ownFail":v["r87"]["namedResult"]["failed"],
             "valid":10,"denials":38,"correctedFacade":2,"oldMissing":v["r87"]["oldMissing"],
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
        source,previous,old=verify_source()
        save(out/"source.json",source)
        if a.mode=="native":
            native(out,source,previous,old)
        else:
            need(a.official_tar is not None,"one shared actual official source tar")
            guard=load(ROOT/"scripts/verify-r87-bmp24.py","r87_official_source_guard")
            ref=guard.official_source(a.official_tar.read_bytes())
            need(ref==old["official"]["officialSourceExact"],"exact same earlier official source-only reference")
            save(out/"official-source.json",ref)
            save(out/"summary.json",{"status":"official_source_only","source":source,"reference":ref,
                 "nativeCodecOrPixelParityClaim":False})
    finally:
        exact_manifest(out)

if __name__=="__main__":
    main()
