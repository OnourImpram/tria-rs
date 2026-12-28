#!/usr/bin/env python3
"""Bind exact accepted/canonical source and entire physics dependency closure.
The final binder must use immutable root-supplied accepted and canonical IDs."""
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
PROVISIONAL = {"commit":"6df8dc0a5f2034927d093dcd409af57e624dccc9",
               "tree":"6cbb6e17140a090452fe7bf77ba5cd6a05c6deff"}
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


def bind(repo, base, base_tree, canonical, canonical_tree, extra):
    a=ident(repo,base)
    assert a["commit"]==base and a["tree"]==base_tree
    c=ident(repo,canonical)
    assert c=={"commit":canonical,"tree":canonical_tree,"parents":[base]}
    previous=source(repo,base)
    provisional=json.loads((H/"provisional-source.json").read_bytes())
    assert previous==provisional["source"], "scope source changed since provisional: explicitly re-audit, no silent repin"
    current=source(repo,canonical)
    delta=git(repo,"diff","--name-status",base,canonical,"--",*ROOTS).decode().splitlines()
    assert delta==sorted(["A\t"+FIXTURE,*extra],key=lambda v:v.split("\t")[1]), delta
    assert current["files"][FIXTURE]==FROZEN_FIXTURE
    # Own runtime products must be byte-exact old; other isolated test-only
    # lane additions in this transitive subtree (if any) are explicitly
    # admitted by root and their full bytes are bound, never silently allowed.
    for p,v in previous["files"].items():
        if "M\t"+p not in extra:
            assert current["files"][p]==v,p
    return {"status":"bound_old","accepted":a,"canonical":c,
            "accepted_source":previous,"canonical_source":current,
            "exact_scope_delta":delta,"explicit_other_lane_tests":extra,
            "frozen_fixture":FROZEN_FIXTURE}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--phase",choices=["provisional","bind","check"],required=True)
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--base");p.add_argument("--base-tree")
    p.add_argument("--canonical");p.add_argument("--canonical-tree")
    p.add_argument("--extra-delta",action="append",default=[])
    p.add_argument("--helper")
    p.add_argument("--pins",type=Path);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve()
    assert not a.out.exists() and not git(r,"status","--porcelain","--untracked-files=no")
    if a.phase=="provisional":
        current=ident(r,"HEAD")
        assert all(current[k]==v for k,v in PROVISIONAL.items())
        result={"identity":current,"source":source(r,current["commit"])}
    elif a.phase=="bind":
        assert all([a.base,a.base_tree,a.canonical,a.canonical_tree])
        assert ident(r,"HEAD")["commit"]==a.canonical
        result=bind(r,a.base,a.base_tree,a.canonical,a.canonical_tree,a.extra_delta)
    else:
        assert a.helper and a.pins and not a.extra_delta
        prior=json.loads(a.pins.read_bytes())
        base=prior["accepted"];canonical=prior["canonical"]
        assert prior==bind(r,base["commit"],base["tree"],canonical["commit"],canonical["tree"],prior["explicit_other_lane_tests"])
        helper=ident(r,"HEAD")
        assert helper["commit"]==a.helper and helper["parents"]==[canonical["commit"]]
        assert source(r,"HEAD")==prior["canonical_source"]
        for name,pin in prior["canonical_source"]["files"].items():
            assert digest((r/name).read_bytes())==pin,name
        delta=git(r,"diff","--name-status",canonical["commit"],"HEAD").decode().splitlines()
        assert delta and all(len(row.split("\t"))==2 and (
            row.split("\t")[1]==".github/workflows/ci.yml" or
            row.split("\t")[1].startswith((".github/workflows/r84-","scripts/r84-","scripts/verify-r84-")))
            for row in delta)
        result=dict(prior,actual_helper=helper,helper_only_delta=delta)
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    main()
