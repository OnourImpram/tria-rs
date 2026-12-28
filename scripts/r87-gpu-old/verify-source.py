#!/usr/bin/env python3
"""R87 exact test-only old proof source closure. No source writes."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

PREFIX = "scripts/r87-gpu-old"
ROOT_FILES = {"AGENTS.md", "Cargo.toml", "Cargo.lock", "rust-toolchain.toml"}
CACHE = "crates/tria-wgpu/src/cache.rs"
GPU = "crates/tria-wgpu/src/gpu.rs"
TEST = "crates/tria-wgpu/src/r87_cluster_index_upload_tests.rs"
GUARD = "scripts/r87-gpu-cluster-index/verify.py"
R65 = "crates/tria-wgpu/tests/r65_cluster_jitter.rs"
FROZEN = {
    CACHE: {"old_bytes": 108685, "old_sha256": "dd72af3a4e918c83f56e070dbc1f2ba5fbedd205d7195df64d049e41f9e16d47",
            "bytes": 111058, "sha256": "06ddc778e179c4258f9c4e454e58956ec885bfa7ec43b117e95095183efb8c7f"},
    GPU: {"old_bytes": 268036, "old_sha256": "73bbeb0002c75fc2155e68a16a8b2c23e01f6e04fa2da5a71d1c5580cac5acdb",
          "bytes": 268166, "sha256": "aae006d154e63786d17ba88dea6b88252a120990f176064848b84099b7fb0623"},
    TEST: {"bytes": 12228, "sha256": "ba0ba3a0668c8e01a3fbb800a40fb62176aaa318b673e54c0913dfceb8e0be00"},
    GUARD: {"bytes": 12157, "sha256": "7c84f6be4d81142c080d5ce2915a9333d6471eb722ce9fb6d2d9dd10955f8003"},
}
REGISTRATION = (
    b'\n#[cfg(all(test, not(target_arch = "wasm32")))]\n'
    b'#[path = "r87_cluster_index_upload_tests.rs"]\n'
    b'mod r87_cluster_index_upload_tests;\n'
)

def h(data):
    return hashlib.sha256(data).hexdigest()

def identity(commit):
    raw = git("cat-file", "commit", commit)
    header = raw.split(b"\n\n", 1)[0].splitlines()
    trees = [r[5:].decode("ascii") for r in header if r.startswith(b"tree ")]
    parents = [r[7:].decode("ascii") for r in header if r.startswith(b"parent ")]
    assert len(trees) == 1
    return {"commit": commit, "tree": trees[0], "parents": parents}

def git(*args):
    return subprocess.check_output(["git", *args], env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})

def pin(name, digits):
    val = os.environ[name]
    assert re.fullmatch(f"[0-9a-f]{{{digits}}}", val), (name, val)
    return val

def tree_entries(commit):
    result = {}
    for row in git("ls-tree", "-rz", commit).split(b"\0"):
        if not row:
            continue
        meta, raw = row.split(b"\t", 1)
        mode, typ, blob = meta.decode("ascii").split()
        path = raw.decode("utf-8")
        assert path not in result
        result[path] = (mode, typ, blob)
    return result

def native(path):
    return path in ROOT_FILES or (path.startswith("crates/") and not path.startswith("crates/tria-wasm/"))

def record(data):
    return {"bytes": len(data), "sha256": h(data),
            "blob": hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()}

def direct(items, path):
    mode, typ, blob = items[path]
    assert mode in ("100644", "100755") and typ == "blob", path
    b = git("cat-file", "blob", blob)
    assert record(b)["blob"] == blob, path
    return b

def main():
    assert len(sys.argv) == 2
    out = Path(sys.argv[1])
    assert not out.exists()
    main_sha = pin("R87_MAIN_SHA", 40)
    can_sha = pin("R87_CANONICAL_SHA", 40)
    help_sha = pin("GITHUB_SHA", 40)
    main_id, can_id, helper_id = map(identity, (main_sha, can_sha, help_sha))
    assert main_id["tree"] == pin("R87_MAIN_TREE", 40)
    assert can_id["tree"] == pin("R87_CANONICAL_TREE", 40)
    assert can_id["parents"] == [main_sha] and helper_id["parents"] == [can_sha]
    assert git("rev-parse", "HEAD", "HEAD^{tree}").decode().splitlines() == [help_sha,helper_id["tree"]]
    assert git("status", "--porcelain", "--untracked-files=all") == b""
    main_map, can_map, help_map = map(tree_entries, (main_sha,can_sha,help_sha))
    names = sorted(p for p in can_map if native(p))
    assert ROOT_FILES <= set(names) and names == sorted(p for p in help_map if native(p))
    assert all(help_map[n] == can_map[n] for n in names)
    manifest = Path(PREFIX,"source.sha256").read_bytes()
    assert h(manifest) == pin("R87_SOURCE_SHA",64)
    rows = {}
    for line in manifest.decode().splitlines():
        sha, name = line.split("  ",1)
        assert name not in rows and re.fullmatch("[0-9a-f]{64}",sha)
        rows[name] = sha
    assert list(rows) == names and len(rows) == int(os.environ["R87_SOURCE_COUNT"])
    assert manifest == "".join(f"{v}  {n}\n" for n,v in rows.items()).encode()
    size = 0
    for n, sha in rows.items():
        p=Path(n)
        mode, typ, blob=can_map[n]
        assert mode in ("100644","100755") and typ=="blob" and p.is_file() and not p.is_symlink(),n
        data=p.read_bytes()
        got=record(data)
        assert got["blob"]==blob and got["sha256"]==sha,n
        size+=len(data)
    assert size == int(os.environ["R87_SOURCE_TOTAL"])
    # The owner changes EXACTLY two existing GPU files and introduces one
    # private test module and one independent raw verifier, no other GPU path.
    changes={n for n in set(main_map)|set(can_map)
             if n.startswith("crates/tria-wgpu/") and main_map.get(n)!=can_map.get(n)}
    assert changes == {CACHE,GPU,TEST}
    frozen={}
    for n,want in FROZEN.items():
        b=direct(can_map,n)
        got=record(b)
        assert got["bytes"]==want["bytes"] and got["sha256"]==want["sha256"]
        assert can_map[n]==help_map[n] and Path(n).read_bytes()==b
        frozen[n]={"canonical":got}
        if "old_sha256" in want:
            old=direct(main_map,n)
            x=record(old)
            assert x["bytes"]==want["old_bytes"] and x["sha256"]==want["old_sha256"]
            frozen[n]["accepted"]=x
            if n==GPU:
                assert old+REGISTRATION==b
        else:
            assert n not in main_map
    # The adjacent R65 test target must be exact literal previously accepted
    # source, not edited to accept a different image or failure.
    r65=direct(main_map,R65)
    assert main_map[R65]==can_map[R65]==help_map[R65] and Path(R65).read_bytes()==r65
    assert h(r65)==pin("R87_R65_SOURCE_SHA",64)
    receipt={"schema":"tria-r87-old-source-v1","main":main_id,"canonical":can_id,"helper":helper_id,
             "native_closure":{"count":len(rows),"bytes":size,"sha256":h(manifest)},
             "frozen_owner":frozen,"r65_retained_literal":record(r65),"ordinary_test_registration_only":True,
             "clean_tracked_and_untracked_status":True}
    out.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print(f"R87_SOURCE_PASS main={main_sha} canonical={can_sha} helper={help_sha} closure={len(rows)} bytes={size}")

if __name__=="__main__":
    main()
