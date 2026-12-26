#!/usr/bin/env python3
"""Bind exact accepted main, test-only source, helper-only current checkout."""
import argparse, hashlib, json, pathlib, subprocess

def H(data):
    return hashlib.sha256(data).hexdigest()

def require(ok, detail):
    if not ok:
        raise AssertionError(detail)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",required=True)
    p.add_argument("--base-tree",required=True)
    p.add_argument("--source",required=True)
    p.add_argument("--source-tree",required=True)
    p.add_argument("--map",type=pathlib.Path,required=True)
    a=p.parse_args()
    repo=pathlib.Path.cwd()
    git=lambda *argv:subprocess.check_output(["git",*argv],cwd=repo)
    text=lambda *argv:git(*argv).decode().strip()
    head=text("rev-parse","HEAD")
    tree=text("rev-parse","HEAD^{tree}")
    data=json.loads(a.map.read_bytes())
    require(data["schema"]=="tria-r67-native-old-test-source-map-v1","frozen source map")
    require(a.base_tree==data["provisional_base_tree"] and a.source_tree==data["provisional_test_tree"],
            "accepted source trees must match frozen provisional trees; repin deliberately if different")
    require(text("rev-parse",a.base+"^{tree}")==a.base_tree and text("rev-parse",a.source+"^{tree}")==a.source_tree,
            "actual direct accepted and test-only objects")
    require(text("rev-parse",a.source+"^")==a.base and text("rev-parse","HEAD^")==a.source,"direct source parent lineage")
    require(not git("status","--porcelain","--untracked-files=no"),"clean exact current helper checkout")
    rows=dict((line.split("\t",1)[1],line.split("\t",1)[0]) for line in git("diff","--name-status",a.base,a.source).decode().splitlines())
    expected=data["test_changes"]
    require(len(rows)==18 and rows=={name:r["status"] for name,r in expected.items()},"exact 18 test-only path delta")
    for name,r in expected.items():
        current=git("show",a.source+":"+name)
        require(current==(repo/name).read_bytes(),"exact staged test bytes "+name)
        require(H(current)==r["sha256"] and len(current)==r["bytes"] and
                text("rev-parse",a.source+":"+name)==r["git_blob"],"exact frozen test hash "+name)
    anchors=data["product_anchors"]
    for name,r in anchors.items():
        prior,current=git("show",a.base+":"+name),git("show",a.source+":"+name)
        require(prior==current==(repo/name).read_bytes(),"unchanged product anchor "+name)
        require(H(prior)==r["sha256"] and len(prior)==r["bytes"] and
                text("rev-parse",a.base+":"+name)==r["git_blob"],"exact frozen product anchor "+name)
    delta=git("diff","--name-status",a.source,head).decode().splitlines()
    require(delta and all(line=="M\t.github/workflows/ci.yml" or line.startswith("A\tscripts/") or
        line.startswith("A\t.github/workflows/r67-") for line in delta),"helper-only source delta")
    # Never infer a source identity from the test result. The commit/tree
    # checks above bind it before any owner command runs.
    print(json.dumps({"classification":"exact_accepted_parent_and_frozen_test_only_source",
        "accepted_main":a.base,"accepted_tree":a.base_tree,"test_source":a.source,"test_tree":a.source_tree,
        "helper":head,"helper_tree":tree,"helper_delta":delta,"test_changes":expected,"unchanged_product_anchors":anchors,
        "source_map_sha256":H(a.map.read_bytes()),"scope":"Source binding only; no native runtime claim."},sort_keys=True,indent=2))

if __name__=="__main__":
    main()
