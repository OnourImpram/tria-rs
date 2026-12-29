#!/usr/bin/env python3
"""R92 exact immutable focused source plus literal prospective fixture projection."""
import argparse, hashlib, json, os, re, subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
PINS=json.loads((HERE/"source-pins.json").read_bytes())
PRIOR=json.loads((HERE/"prior-r91-retained.json").read_bytes())["source"]
def info(b): return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def blob(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def git(repo,*a):
    return subprocess.check_output(["git","-C",str(repo),*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
def text(repo,*a): return git(repo,*a).decode().strip()
def commit(repo,identity,tree,parent=None):
    assert re.fullmatch("[0-9a-f]{40}",identity) and re.fullmatch("[0-9a-f]{40}",tree),"immutable binding required"
    b=git(repo,"cat-file","commit",identity)
    assert hashlib.sha1(b"commit "+str(len(b)).encode()+b"\0"+b).hexdigest()==identity
    lines=b.split(b"\n\n",1)[0].splitlines();assert lines[0]==b"tree "+tree.encode()
    parents=[r[7:].decode()for r in lines if r.startswith(b"parent ")]
    if parent is not None:assert parents==[parent]
    return parents
def records(raw):
    out={}
    for x in raw.rstrip(b"\0").split(b"\0"):
        a,n=x.split(b"\t");mode,kind,oid=a.decode().split();n=n.decode()
        assert kind=="blob" and mode=="100644" and n not in out
        out[n]={"mode":mode,"blob":oid}
    return out
def snap(repo,ref):
    raw=git(repo,"ls-tree","-r","-z",ref,"--",*PINS["focus"])
    rows=records(raw)
    for n,x in rows.items():
        b=git(repo,"show",ref+":"+n);assert blob(b)==x["blob"];x.update(info(b))
    return dict(closure={**info(raw),"entries":len(rows)},files=rows)
def project():
    f=PINS["fixture"];rows={**PINS["baseFiles"],f["path"]:{k:v for k,v in f.items()if k!="path"}}
    raw=b"".join(f'{v["mode"]} blob {v["blob"]}\t{k}'.encode()+b"\0"for k,v in sorted(rows.items()))
    assert len(rows)==60 and {**info(raw),"entries":len(rows)}==PINS["projectedCanonicalClosure"]
    return dict(closure=PINS["projectedCanonicalClosure"],files=rows)
def preflight(repo):
    b=PINS["preliminaryCommit"];t=PINS["preliminaryTree"]
    commit(repo,b,t)
    assert snap(repo,b)==dict(closure=PINS["baseClosure"],files=PINS["baseFiles"])
    assert len(PINS["baseFiles"])==59 and PINS["fixture"]["path"] not in PINS["baseFiles"]
    # Historical proof object is a separate retained branch, not an ancestor
    # of the flattened ordinary candidate. Require exact identities AND
    # direct old/current source bytes for all 58 historical focused files.
    commit(repo,PRIOR["normalized"],PRIOR["normalizedTree"],PRIOR["preformat"])
    commit(repo,PRIOR["helper"],PRIOR["helperTree"],PRIOR["normalized"])
    historical=PRIOR["focusedFiles"]
    assert len(historical)==58 and set(PINS["baseFiles"])-set(historical)=={"crates/tria/tests/v04_integration.rs"}
    for n,row in historical.items():
        a=git(repo,"show",PRIOR["helper"]+":"+n)
        assert a==git(repo,"show",PRIOR["normalized"]+":"+n)==git(repo,"show",b+":"+n)
        assert {**info(a),"blob":blob(a),"mode":row["mode"]}==row==PINS["baseFiles"][n]
    return project()
def verify(repo):
    wanted=preflight(repo)
    base,bt,canon,ct=(PINS[n]for n in ("acceptedBase","acceptedBaseTree","canonical","canonicalTree"))
    assert all(re.fullmatch("[0-9a-f]{40}",x)for x in (base,bt,canon,ct)),"unbound old helper cannot claim actual"
    # Accepted release may have different docs/generated files; complete focused
    # source projection must remain literal identical, with no extra focused paths.
    assert PINS["status"]=="bound_exact_accepted_main_and_canonical"
    assert type(PINS["acceptedQualityRun"])is int and PINS["acceptedQualityRun"]>0
    commit(repo,base,bt)
    commit(repo,canon,ct,base)
    head=text(repo,"rev-parse","HEAD");ht=text(repo,"rev-parse","HEAD^{tree}")
    assert head==os.environ["GITHUB_SHA"];commit(repo,head,ht,canon)
    assert not git(repo,"status","--porcelain","--untracked-files=no")
    assert snap(repo,base)==dict(closure=PINS["baseClosure"],files=PINS["baseFiles"])
    assert snap(repo,canon)==snap(repo,head)==wanted
    for n,x in wanted["files"].items():
        data=git(repo,"show",canon+":"+n);path=repo/n
        assert path.is_file()and not path.is_symlink()and path.read_bytes()==data==git(repo,"show",head+":"+n)
        assert {**info(data),"mode":x["mode"],"blob":blob(data)}==x
    paths=git(repo,"diff","--name-status",base,canon,"--",*PINS["focus"]).decode().splitlines()
    assert paths==["A\t"+PINS["fixture"]["path"]]
    print(json.dumps(dict(classification="actual_old_exact_focused_source",actualHostedSource=True,base=base,baseTree=bt,canonical=canon,canonicalTree=ct,helper=head,helperTree=ht,
      historicalPrior=PRIOR,focusedClosure=wanted["closure"],focusedFiles=wanted["files"],fixture=PINS["fixture"],preliminaryCommit=PINS["preliminaryCommit"],preliminaryTree=PINS["preliminaryTree"],acceptedQualityRun=PINS["acceptedQualityRun"]),sort_keys=True,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--repo",type=Path,default=Path.cwd());p.add_argument("--predict",action="store_true");a=p.parse_args()
    if a.predict:print(json.dumps(preflight(a.repo),sort_keys=True,indent=2))
    else:verify(a.repo.resolve())
