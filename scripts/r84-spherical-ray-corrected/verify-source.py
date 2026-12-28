#!/usr/bin/env python3
"""Exact old actual, preformat and actual normalized physics closure, corrected helper only."""
import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

if not __debug__:
    raise RuntimeError("strict source assertions required")
ROOTS = ["Cargo.toml", "Cargo.lock", "rust-toolchain.toml", "rustfmt.toml",
         "crates/tria-physics", "crates/tria-scene", "crates/tria-geometry", "crates/tria-math"]
FIXTURE = "crates/tria-physics/tests/r84_spherical_ray_origin.rs"
FROZEN_FIXTURE = {"bytes":15177, "sha256":"fe3b85df193b187d8b2e40b300c31dff6b157c354fe8b01938a8abf8c5aee585"}
H = Path(__file__).resolve().parent


def git(repo, *args):
    return subprocess.check_output(["git","-C",str(repo),*args],
                                   env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})


def digest(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}


def ident(repo, rev):
    lines=git(repo,"cat-file","-p",rev).split(b"\n\n",1)[0].decode().splitlines()
    return {"commit":git(repo,"rev-parse",rev).decode().strip(),
            "tree":next(s[5:] for s in lines if s.startswith("tree ")),
            "parents":[s[7:] for s in lines if s.startswith("parent ")]}


def source(repo, rev):
    raw=git(repo,"ls-tree","-r",rev,"--",*ROOTS)
    names=git(repo,"ls-tree","-r","--name-only","-z",rev,"--",*ROOTS).decode().rstrip("\0").split("\0")
    assert len(names)==len(set(names))==len(raw.splitlines())
    return {"closure":dict(digest(raw),entries=len(names)),
            "files":{p:digest(git(repo,"show",rev+":"+p)) for p in sorted(names)}}



OLD_PINS = json.loads((H/"old-source-pins.json").read_bytes())
PRE_FORMAT = {"commit":"f4789ffef19ba399c284bdb5b9143784939ddf5e","tree":"4d604e0eba06780f1c06c055c326da1ab82c2b73","parents":[OLD_PINS["canonical"]["commit"]]}
PRE_FILES = {
    "crates/tria-physics/src/collision.rs":{"bytes":77759,"sha256":"e5bf1977ae189da7c272a1e008000652a56f3258490a4aabccdf9b017fcdc5ed"},
    "crates/tria-geometry/src/formats.rs":{"bytes":87010,"sha256":"02cf9b8a1c41faa23acda5e801a3660c7e3791cf06d601229c63c29affefcec8"},
    "crates/tria-geometry/src/lib.rs":{"bytes":1551,"sha256":"68eb0f7a2260fbf778b9f224f1c09670d40c02d4333f6c94b2bf8570f59e87d1"},
}
DOC = "docs/PHYSICS_ORDERED_RAYCAST.md"
DOC_PIN = {"bytes":3767,"sha256":"b3292acbebeeb4058546ce885ca2ccb983c689dcfec388d865948823533e9bae"}

def rows(repo, pre, normalized, changed_bytes, scope_bytes):
    # The root's independent formatter admission binds every direct before
    # and after file; no generic token/whitespace exception during runtime.
    changed = json.loads(changed_bytes); scope = json.loads(scope_bytes)
    assert len(scope)==len({v["path"] for v in scope})
    assert len(changed)==len({v["path"] for v in changed})
    assert all(isinstance(v["changed"],bool) for v in scope)
    assert {v["path"] for v in scope if v["changed"]}=={v["path"] for v in changed}
    delta=git(repo,"diff","--name-status",pre,normalized).decode().splitlines()
    assert all(v.startswith("M\t") for v in delta)
    assert {v[2:] for v in delta}=={v["path"] for v in changed}
    by={v["path"]:v for v in scope}
    for row in scope:
        p=row["path"]
        assert p.endswith(".rs")
        b=git(repo,"show",pre+":"+p);a=git(repo,"show",normalized+":"+p)
        assert digest(b)=={"bytes":row["oldBytes"],"sha256":row["oldSha256"]}
        assert digest(a)=={"bytes":row["newBytes"],"sha256":row["newSha256"]}
        assert row["changed"] == (b!=a)
        if "oldGitBlob" in row:
            assert row["oldGitBlob"]==git(repo,"rev-parse",pre+":"+p).decode().strip()
            assert row["newGitBlob"]==git(repo,"rev-parse",normalized+":"+p).decode().strip()
    for row in changed:
        assert all(row[k]==by[row["path"]][k] for k in ("oldBytes","oldSha256","newBytes","newSha256"))
    return {"rows":digest(changed_bytes),"scope_rows":digest(scope_bytes),"changed":len(changed),"scope":len(scope),"paths":sorted(v["path"] for v in changed)}

def bind(repo, normalized, normalized_tree, formatter_sha, changed_bytes, scope_bytes):
    assert len(formatter_sha)==64 and all(v in "0123456789abcdef" for v in formatter_sha)
    base=OLD_PINS["accepted"];old=OLD_PINS["canonical"]
    pre=PRE_FORMAT["commit"]
    assert ident(repo,base["commit"])==base and ident(repo,old["commit"])==old and ident(repo,pre)==PRE_FORMAT
    assert old["parents"]==[base["commit"]]
    assert ident(repo,normalized)=={"commit":normalized,"tree":normalized_tree,"parents":[pre]}
    assert source(repo,base["commit"])==OLD_PINS["accepted_source"]
    original=source(repo,old["commit"]); assert original==OLD_PINS["canonical_source"]
    pre_rows=source(repo,pre)
    assert git(repo,"diff","--name-status",old["commit"],pre,"--",*ROOTS).decode().splitlines()==sorted("M\t"+p for p in PRE_FILES)
    expected=dict(original["files"],**PRE_FILES)
    assert pre_rows["files"]==expected
    assert digest(git(repo,"show",pre+":"+DOC))==DOC_PIN
    assert digest(git(repo,"show",normalized+":"+DOC))==DOC_PIN
    fmt=rows(repo,pre,normalized,changed_bytes,scope_bytes)
    c=source(repo,normalized)
    assert set(c["files"])==set(expected)
    for p in expected:
        if p not in fmt["paths"]: assert c["files"][p]==expected[p],p
    return {"status":"bound_corrected","old_source_pins":digest((H/"old-source-pins.json").read_bytes()),"accepted":base,"canonical":old,"preformat":PRE_FORMAT,"normalized":ident(repo,normalized),"canonical_scope":original["closure"],"preformat_scope":pre_rows,"normalized_scope":c,"actual_formatter":{"outer_original_sha256":formatter_sha,**fmt},"product_paths":PRE_FILES,"product_doc":DOC_PIN,"frozen_preformat_fixture":FROZEN_FIXTURE}

def main():
    p=argparse.ArgumentParser();p.add_argument("--phase",choices=["bind","check"],required=True)
    p.add_argument("--repo",type=Path,required=True);p.add_argument("--pins",type=Path)
    p.add_argument("--helper");p.add_argument("--normalized");p.add_argument("--normalized-tree")
    p.add_argument("--formatter-sha");p.add_argument("--format-rows",type=Path);p.add_argument("--scope-rows",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve()
    assert not a.out.exists() and not git(r,"status","--porcelain","--untracked-files=no")
    if a.phase=="bind":
        assert a.normalized and a.normalized_tree and a.formatter_sha and a.format_rows and a.scope_rows
        assert ident(r,"HEAD")["commit"]==a.normalized and not a.helper and not a.pins
        result=bind(r,a.normalized,a.normalized_tree,a.formatter_sha,a.format_rows.read_bytes(),a.scope_rows.read_bytes())
    else:
        assert a.pins and a.helper and not a.normalized and not a.format_rows and not a.scope_rows
        pins=json.loads(a.pins.read_bytes());n=pins["normalized"]
        q=r/"scripts/r84-root-corrected"
        result=bind(r,n["commit"],n["tree"],pins["actual_formatter"]["outer_original_sha256"],(q/"rows.json").read_bytes(),(q/"scope-rows.json").read_bytes())
        assert result==pins
        helper=ident(r,"HEAD")
        assert helper["commit"]==a.helper and helper["parents"]==[n["commit"]]
        assert source(r,"HEAD")==pins["normalized_scope"]
        for name,pin in pins["normalized_scope"]["files"].items():assert digest((r/name).read_bytes())==pin,name
        delta=git(r,"diff","--name-status",n["commit"],"HEAD").decode().splitlines()
        assert delta and all(len(row.split("\t"))==2 and (row.split("\t")[1]==".github/workflows/ci.yml" or row.split("\t")[1].startswith((".github/workflows/r84-","scripts/r84-","scripts/verify-r84-"))) for row in delta)
        result=dict(pins,actual_helper=helper,helper_only_delta=delta)
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")

if __name__=="__main__": main()
