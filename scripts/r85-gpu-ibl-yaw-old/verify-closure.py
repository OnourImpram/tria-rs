#!/usr/bin/env python3
"""R85 old native GPU conservative all-local-crate closure check.
Bound to exact merged candidate tree; canonical IDs supplied by root after acceptance.
Read-only: no checkout changes, network, runtime, or source generation.
"""
from pathlib import Path
import argparse, hashlib, json, re, stat, subprocess

MAIN="457442ffcc8a72b912d4af3f8e7e06dae65bce15"
MAIN_TREE="1655d5948d62fb8326de259f311009637efb0588"
MAIN_PARENTS=["d47f6d9bacf63c297c522d0e72d538dd67d7a82f","aba61f1f56c8ffeb65a89cac0c5e45213e8f90fd"]
MANIFEST_SHA="0e3b28a51003ea6a8647c70ea05643cf33a1f5869d1e335e73ce42bad344505a"
COUNT=808
TOTAL_BYTES=11315887
SELECTORS=["crates/tria","crates/tria-animation","crates/tria-assets","crates/tria-audio","crates/tria-camera","crates/tria-extras","crates/tria-geometry","crates/tria-lod","crates/tria-math","crates/tria-particles","crates/tria-physics","crates/tria-render","crates/tria-scene","crates/tria-shader","crates/tria-shadows","crates/tria-splats","crates/tria-text","crates/tria-wgpu","Cargo.toml","Cargo.lock","AGENTS.md",".cargo","rust-toolchain.toml"]
EXPECTED_DELTA={"crates/tria-geometry/tests/r85_convex_hull_grid_translation.rs":"A","crates/tria-render/tests/r85_specular_map_api.rs":"A","crates/tria-render/tests/r85_specular_map_desired.rs":"A","crates/tria-render/tests/r85_specular_map_legacy.rs":"A","crates/tria-render/tests/r85_specular_map_support/mod.rs":"A","crates/tria-wgpu/src/gpu.rs":"M","crates/tria-wgpu/src/ibl.rs":"M","crates/tria-wgpu/src/r85_ibl_yaw_desired.rs":"A","crates/tria-wgpu/src/r85_ibl_yaw_legacy.rs":"A","crates/tria-wgpu/src/r85_ibl_yaw_support.rs":"A","crates/tria/tests/r85_obj_proper_crossing.rs":"A"}
def sha(data): return hashlib.sha256(data).hexdigest()
def blob(data): return hashlib.sha1(("blob "+str(len(data))+"\0").encode()+data).hexdigest()
def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args])
def commit(root,oid):
    assert re.fullmatch(r"[0-9a-f]{40}",oid),oid
    headers=git(root,"cat-file","commit",oid).split(b"\n\n",1)[0].decode().splitlines()
    trees=[s[5:] for s in headers if s.startswith("tree ")]
    parents=[s[7:] for s in headers if s.startswith("parent ")]
    assert len(trees)==1 and all(re.fullmatch(r"[0-9a-f]{40}",s) for s in trees+parents)
    return trees[0],parents
def safe_name(p):
    assert p and not p.startswith("/") and "\\" not in p and "\r" not in p and "\n" not in p
    parts=p.split("/")
    assert all(c not in ("",".","..") for c in parts),p
    return p
def parse_manifest(data):
    assert len(data)==90297 and sha(data)==MANIFEST_SHA
    lines=data.decode("utf-8").splitlines()
    assert len(lines)==COUNT and data.endswith(b"\n")
    out={}
    prior=""
    for line in lines:
        m=re.fullmatch(r"([0-9a-f]{64})  (.+)",line)
        assert m,line
        p=safe_name(m[2]); assert p>prior and p not in out,p
        out[p]=m[1];prior=p
    return out
def tree(root,oid):
    entries={}
    for row in git(root,"ls-tree","-rz",oid,"--",*SELECTORS).split(b"\0"):
        if not row: continue
        meta,bpath=row.split(b"\t",1)
        mode,typ,h=meta.decode().split(" ")
        p=safe_name(bpath.decode("utf-8"))
        assert mode in ("100644","100755") and typ=="blob" and re.fullmatch(r"[0-9a-f]{40}",h),row
        assert p not in entries,p
        entries[p]=(mode,h)
    return entries
def main():
    a=argparse.ArgumentParser()
    a.add_argument("--manifest",type=Path,required=True)
    a.add_argument("--canonical",required=True)
    a.add_argument("--canonical-tree",required=True)
    a.add_argument("--helper",required=True)
    o=a.parse_args()
    root=Path.cwd().resolve()
    assert commit(root,MAIN)==(MAIN_TREE,MAIN_PARENTS)
    assert commit(root,o.canonical)==(o.canonical_tree,[MAIN])
    helper_tree,parents=commit(root,o.helper)
    assert parents==[o.canonical]
    assert git(root,"rev-parse","HEAD").decode().strip()==o.helper
    assert not git(root,"status","--porcelain","--untracked-files=no")
    manifest=parse_manifest(o.manifest.read_bytes())
    old=tree(root,MAIN); current=tree(root,o.canonical)
    assert len(old)==799 and set(current)==set(manifest), (len(old),len(current))
    delta={p:("A" if p not in old else "D" if p not in current else "M") for p in old.keys()|current.keys() if old.get(p)!=current.get(p)}
    assert delta==EXPECTED_DELTA,delta
    size=0
    for p,h in manifest.items():
        path=root/p
        assert path.resolve()==path and stat.S_ISREG(path.lstat().st_mode),p
        b=path.read_bytes()
        assert sha(b)==h and blob(b)==current[p][1],p
        assert bool(path.stat().st_mode & stat.S_IXUSR)==(current[p][0]=="100755"),p
        size+=len(b)
    assert size==TOTAL_BYTES,size
    print(json.dumps({"schema":"R85-native-gpu-conservative-local-closure-actual-v1",
        "main":MAIN,"main_tree":MAIN_TREE,"main_parents":MAIN_PARENTS,"canonical":o.canonical,
        "canonical_tree":o.canonical_tree,"helper":o.helper,"helper_tree":helper_tree,
        "manifest_sha256":MANIFEST_SHA,"paths":COUNT,"bytes":size,"delta":delta,
        "tracked_clean":True,"all_worktree_sha_and_git_blob_exact":True},sort_keys=True))
if __name__=="__main__":main()
