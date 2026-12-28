#!/usr/bin/env python3
"""Fail-closed normalized native closure. Exact source rows, lineage, and all ancestor deltas are bound before dispatch."""
import hashlib,json,re,stat,subprocess,sys
from pathlib import Path
root=Path.cwd().resolve()
MAIN="457442ffcc8a72b912d4af3f8e7e06dae65bce15"
MAIN_TREE="1655d5948d62fb8326de259f311009637efb0588"
MAIN_PARENTS=["d47f6d9bacf63c297c522d0e72d538dd67d7a82f","aba61f1f56c8ffeb65a89cac0c5e45213e8f90fd"]
CANONICAL="e00dd0023de51a1d83e3312cd6192a28834837be"
CANONICAL_TREE="417aad37655f39eddec0a234da9860e6936208c7"
PREFORMAT="e9b6f91d554ab22b00fb6ad5c50f388f8f7a118c"
PREFORMAT_TREE="e707d4afac9db2af8e5086febde669b8e310994c"
NORMALIZED="80863cc3e589a73a95315fab0b5e708a4095ed23"
NORMALIZED_TREE="a7bc42b0de77e129a7faee25ae201b96f87d50ab"
MANIFEST_SHA="3e45b707c1804675cc1e854545c49c9a5955ea2d946af31369756e94860545e0"
MANIFEST_BYTES=90505
COUNT=810
TOTAL_BYTES=11381486
DELTA_SHA="ab96d9d4d586112870470e9043a5598eaa71b06ac4ad5bf80412a9b78d14c6fb"
SELECTORS=["crates/tria","crates/tria-animation","crates/tria-assets","crates/tria-audio","crates/tria-camera","crates/tria-extras","crates/tria-geometry","crates/tria-lod","crates/tria-math","crates/tria-particles","crates/tria-physics","crates/tria-render","crates/tria-scene","crates/tria-shader","crates/tria-shadows","crates/tria-splats","crates/tria-text","crates/tria-wgpu","Cargo.toml","Cargo.lock","AGENTS.md",".cargo","rust-toolchain.toml"]
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()
def git(*args):return subprocess.check_output(["git","-C",str(root),*args])
def commit(oid):
    assert re.fullmatch(r"[0-9a-f]{40}",oid)
    h=git("cat-file","commit",oid).split(b"\n\n",1)[0].decode().splitlines()
    t=[s[5:] for s in h if s.startswith("tree ")]
    p=[s[7:] for s in h if s.startswith("parent ")]
    assert len(t)==1 and all(re.fullmatch(r"[0-9a-f]{40}",s) for s in t+p)
    return t[0],p
def safe_name(p):
    assert p and not p.startswith("/") and not any(x in p for x in ("\\","\r","\n"))
    assert all(c not in ("",".","..") for c in p.split("/")),p
    return p
def tree(oid):
    out={}
    for row in git("ls-tree","-rz",oid,"--",*SELECTORS).split(b"\0"):
        if not row:continue
        meta,p=row.split(b"\t",1); mode,typ,h=meta.decode().split(" "); p=safe_name(p.decode("utf-8"))
        assert mode in ("100644","100755") and typ=="blob" and re.fullmatch(r"[0-9a-f]{40}",h) and p not in out,row
        out[p]=(mode,h)
    return out
def delta(a,b):
    return {p:("A" if p not in a else "D" if p not in b else "M") for p in a.keys()|b.keys() if a.get(p)!=b.get(p)}
def main():
    helper=git("rev-parse","HEAD").decode().strip()
    assert commit(MAIN)==(MAIN_TREE,MAIN_PARENTS)
    assert commit(CANONICAL)==(CANONICAL_TREE,[MAIN])
    assert commit(PREFORMAT)==(PREFORMAT_TREE,[CANONICAL])
    assert commit(NORMALIZED)==(NORMALIZED_TREE,[PREFORMAT])
    ht,parents=commit(helper);assert parents==[NORMALIZED]
    assert not git("status","--porcelain","--untracked-files=no")
    m=Path(sys.argv[1]).read_bytes()
    assert len(m)==MANIFEST_BYTES and sha(m)==MANIFEST_SHA and m.endswith(b"\n")
    pins={};prev=""
    for l in m.decode().splitlines():
        x=re.fullmatch(r"([0-9a-f]{64})  (.+)",l);assert x,l
        p=safe_name(x[2]);assert p>prev and p not in pins;pins[p]=x[1];prev=p
    a,c,f,n,h=[tree(oid) for oid in (MAIN,CANONICAL,PREFORMAT,NORMALIZED,helper)]
    assert len(a)==799 and len(c)==808 and len(n)==COUNT and n==h and set(pins)==set(n)
    deltas={"main_to_canonical":delta(a,c),"canonical_to_preformat":delta(c,f),"preformat_to_normalized":delta(f,n)}
    assert sha(json.dumps(deltas,sort_keys=True,separators=(",",":")).encode())==DELTA_SHA,deltas
    total=0
    for p,d in pins.items():
        path=root/p
        assert path.resolve()==path and stat.S_ISREG(path.lstat().st_mode),p
        b=path.read_bytes();assert sha(b)==d and blob(b)==n[p][1],p
        assert bool(path.stat().st_mode&stat.S_IXUSR)==(n[p][0]=="100755"),p
        total+=len(b)
    assert total==TOTAL_BYTES
    print(json.dumps(dict(schema="R85-corrected-native-GPU-complete-closure-v1",helper=helper,helper_tree=ht,main=MAIN,main_tree=MAIN_TREE,canonical=CANONICAL,canonical_tree=CANONICAL_TREE,preformat=PREFORMAT,preformat_tree=PREFORMAT_TREE,normalized=NORMALIZED,normalized_tree=NORMALIZED_TREE,manifest_sha256=MANIFEST_SHA,paths=COUNT,bytes=total,delta=deltas,tracked_clean=True,all_worktree_sha_and_git_blob_exact=True),sort_keys=True))
if __name__=="__main__": main()
