#!/usr/bin/env python3
"""Verify exact immutable old geometry closure, worktree bytes and lineage."""
import hashlib,json,subprocess,sys
from pathlib import Path
if not __debug__:raise RuntimeError("strict assertions required")
BASE="457442ffcc8a72b912d4af3f8e7e06dae65bce15"
BASE_TREE="1655d5948d62fb8326de259f311009637efb0588"
CANONICAL="d4a97a71d3aaa5f911c4e623ef005029332725a1"
CANONICAL_TREE="3bc3f66da7b0ac0abd646fcc685ae059e9917091"
ROOTS=("Cargo.toml","Cargo.lock","rust-toolchain.toml","rustfmt.toml","crates/tria-geometry","crates/tria-math")
FIXTURE="crates/tria-geometry/tests/r85_convex_hull_grid_translation.rs"
FIXTURE_BLOB="be342a5a244f7d5862f90171f4483d39f477e466"
FIXTURE_SHA="c2baf6345564232abdba3a9b23a84998d3d99b1aeaa4567b913530c75deb4af5"
BASE_SCOPE_SHA="95cc7d94cbfc292ac222f08c7bc6a5901e144d9c72bf4248b6afd81aa1e3c570"
CANONICAL_SCOPE_SHA="cb44dbdd252e9421978804af0fc36161b40df12985045f04246717309788efc7"
OWNER_TOOLS_SHA="1fe483b90939138ebd9b797b972d0ae2a79f5e5874b3f3c8ff46d49a6112a4a5"
def sh(b):return hashlib.sha256(b).hexdigest()
def git(*args):
    return subprocess.check_output(["git",*args])
def oid(x):return git("rev-parse",x).decode().strip()
def exact_rows(commit):
    raw=git("ls-tree","-r",commit,"--",*ROOTS)
    rows={}
    for line in raw.decode().splitlines():
        meta,path=line.split("\t",1)
        mode,kind,blob=meta.split()
        assert mode in ("100644","100755") and kind=="blob" and path not in rows
        rows[path]=(mode,blob)
    return raw,rows
def checked():
    assert oid(BASE+"^{tree}")==BASE_TREE
    assert oid(CANONICAL+"^{tree}")==CANONICAL_TREE
    assert git("show","-s","--format=%P",CANONICAL).decode().strip()==BASE
    assert git("show","-s","--format=%P","HEAD").decode().strip()==CANONICAL
    assert git("status","--porcelain","--untracked-files=no")==b""
    prev,old=exact_rows(BASE)
    current,new=exact_rows(CANONICAL)
    assert len(old)==88 and sh(prev)==BASE_SCOPE_SHA
    assert len(new)==89 and sh(current)==CANONICAL_SCOPE_SHA
    assert set(new)-set(old)=={FIXTURE} and not set(old)-set(new)
    assert all(old[p]==new[p] for p in old)
    assert git("diff","--name-only",CANONICAL,"HEAD","--",*ROOTS)==b""
    assert exact_rows("HEAD")[0]==current
    assert new[FIXTURE][1]==FIXTURE_BLOB
    files={}
    for name,(mode,blob) in new.items():
        path=Path(name)
        assert path.is_file() and not path.is_symlink(),name
        actual=path.read_bytes()
        assert actual==git("cat-file","blob",blob),name
        assert git("hash-object",name).decode().strip()==blob,name
        files[name]={"bytes":len(actual),"sha256":sh(actual),"blob":blob,"mode":mode}
    assert files[FIXTURE]["bytes"]==13298 and files[FIXTURE]["sha256"]==FIXTURE_SHA
    assert files["crates/tria-geometry/src/tools.rs"]["bytes"]==33196
    assert files["crates/tria-geometry/src/tools.rs"]["sha256"]==OWNER_TOOLS_SHA
    return {"classification":"exact_immutable_old_source","base":BASE,"base_tree":BASE_TREE,"canonical":CANONICAL,"canonical_tree":CANONICAL_TREE,"helper":oid("HEAD"),"helper_tree":oid("HEAD^{tree}"),"base_entries":88,"base_scope_sha256":sh(prev),"canonical_entries":89,"canonical_scope_sha256":sh(current),"sole_owner_source_delta":[FIXTURE],"sources":files}
if __name__=="__main__":
    assert len(sys.argv)==1
    print(json.dumps(checked(),sort_keys=True,indent=2))
