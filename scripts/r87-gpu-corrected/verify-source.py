#!/usr/bin/env python3
"""Immutable R87 canonical, preformat, normalized and helper source closure."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

PREFIX = "scripts/r87-gpu-corrected"
ROOT_FILES = {"AGENTS.md", "Cargo.toml", "Cargo.lock", "rust-toolchain.toml"}
CACHE = "crates/tria-wgpu/src/cache.rs"
GPU = "crates/tria-wgpu/src/gpu.rs"
TEST = "crates/tria-wgpu/src/r87_cluster_index_upload_tests.rs"
GUARD = "scripts/r87-gpu-cluster-index/verify.py"
R65 = "crates/tria-wgpu/tests/r65_cluster_jitter.rs"
CANONICAL = {
    CACHE: (111058, "06ddc778e179c4258f9c4e454e58956ec885bfa7ec43b117e95095183efb8c7f"),
    GPU: (268166, "aae006d154e63786d17ba88dea6b88252a120990f176064848b84099b7fb0623"),
    TEST: (12228, "ba0ba3a0668c8e01a3fbb800a40fb62176aaa318b673e54c0913dfceb8e0be00"),
    GUARD: (12157, "7c84f6be4d81142c080d5ce2915a9333d6471eb722ce9fb6d2d9dd10955f8003"),
}
PREFORMAT = {
    CACHE: (115186, "23c078197807ee2e05fece1c7342694f9cb5cbbe448eec785f2470702bef1625"),
    GPU: (268330, "110d8a176f23faf236c34bec993d6c97be3f711271e7817041a4ef06e906f3bd"),
}


def git(*args):
    return subprocess.check_output(["git", *args], env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})


def pin(name, digits):
    val = os.environ[name]
    assert re.fullmatch(f"[0-9a-f]{{{digits}}}", val), (name, val)
    return val


def identity(commit):
    header = git("cat-file", "commit", commit).split(b"\n\n", 1)[0].splitlines()
    trees = [r[5:].decode("ascii") for r in header if r.startswith(b"tree ")]
    parents = [r[7:].decode("ascii") for r in header if r.startswith(b"parent ")]
    assert len(trees) == 1
    return {"commit": commit, "tree": trees[0], "parents": parents}


def tree_entries(commit):
    result = {}
    for row in git("ls-tree", "-rz", commit).split(b"\0"):
        if row:
            meta, raw = row.split(b"\t", 1)
            mode, typ, blob = meta.decode("ascii").split()
            path = raw.decode("utf-8")
            assert path not in result
            result[path] = (mode, typ, blob)
    return result


def native(path):
    return path in ROOT_FILES or (path.startswith("crates/") and not path.startswith("crates/tria-wasm/"))


def record(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "blob": hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()}


def direct(items, path):
    mode, typ, blob = items[path]
    assert mode in ("100644", "100755") and typ == "blob", path
    data = git("cat-file", "blob", blob)
    assert record(data)["blob"] == blob, path
    return record(data)


def check_row(data, want):
    assert (data["bytes"], data["sha256"]) == want


def main():
    assert len(sys.argv) == 2
    out = Path(sys.argv[1])
    assert not out.exists()
    ids = [pin(k, 40) for k in ("R87_MAIN_SHA", "R87_CANONICAL_SHA", "R87_PREFORMAT_SHA", "R87_PRODUCT_SHA", "GITHUB_SHA")]
    identities = list(map(identity, ids))
    for i, key in enumerate(("R87_MAIN_TREE", "R87_CANONICAL_TREE", "R87_PREFORMAT_TREE", "R87_PRODUCT_TREE")):
        assert identities[i]["tree"] == pin(key, 40)
    for i in range(1, 5):
        assert identities[i]["parents"] == [ids[i - 1]], identities[i]
    assert git("rev-parse", "HEAD", "HEAD^{tree}").decode().splitlines() == [ids[-1], identities[-1]["tree"]]
    assert git("status", "--porcelain", "--untracked-files=all") == b""
    main_map, can_map, pre_map, prod_map, helper_map = map(tree_entries, ids)
    names = sorted(p for p in prod_map if native(p))
    assert ROOT_FILES <= set(names) and names == sorted(p for p in helper_map if native(p))
    assert all(helper_map[n] == prod_map[n] for n in names)
    manifest = Path(PREFIX, "source.sha256").read_bytes()
    assert record(manifest)["sha256"] == pin("R87_SOURCE_SHA", 64)
    rows = {}
    for line in manifest.decode("utf-8").splitlines():
        sha, name = line.split("  ", 1)
        assert name not in rows and re.fullmatch("[0-9a-f]{64}", sha)
        rows[name] = sha
    assert list(rows) == names and len(rows) == int(os.environ["R87_SOURCE_COUNT"])
    assert manifest == "".join(f"{v}  {n}\n" for n, v in rows.items()).encode()
    size = 0
    for n, sha in rows.items():
        p = Path(n)
        mode, typ, blob = prod_map[n]
        assert mode in ("100644", "100755") and typ == "blob" and p.is_file() and not p.is_symlink(), n
        got = record(p.read_bytes())
        assert got["blob"] == blob and got["sha256"] == sha, n
        size += got["bytes"]
    assert size == int(os.environ["R87_SOURCE_TOTAL"])
    for n, want in CANONICAL.items():
        check_row(direct(can_map, n), want)
    for n, want in PREFORMAT.items():
        check_row(direct(pre_map, n), want)
    assert {n for n in set(can_map) | set(pre_map) if n.startswith("crates/tria-wgpu/") and can_map.get(n) != pre_map.get(n)} == {CACHE, GPU}
    assert can_map[TEST] == pre_map[TEST]
    assert can_map[GUARD] == pre_map[GUARD] == prod_map[GUARD] == helper_map[GUARD]
    check_row(record(Path(GUARD).read_bytes()), CANONICAL[GUARD])
    assert direct(prod_map, TEST)["sha256"] == pin("R87_CURRENT_TEST_SHA", 64)
    r65 = direct(main_map, R65)
    assert main_map[R65] == can_map[R65] == pre_map[R65] == prod_map[R65] == helper_map[R65]
    assert r65["sha256"] == pin("R87_R65_SOURCE_SHA", 64)
    result = {
        "schema": "tria-r87-corrected-source-v1",
        **dict(zip(("main", "canonical", "preformat", "product", "helper"), identities, strict=True)),
        "native_closure": {"count": len(rows), "bytes": size, "sha256": record(manifest)["sha256"]},
        "owner": {n: {"canonical": direct(can_map, n), "preformat": direct(pre_map, n), "normalized": direct(prod_map, n)} for n in CANONICAL},
        "r65_retained_literal": r65,
        "clean_tracked_and_untracked_status": True,
    }
    out.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(f"R87_CORRECTED_SOURCE_PASS canonical={ids[1]} product={ids[3]} helper={ids[4]} closure={len(rows)} bytes={size}")


if __name__ == "__main__":
    main()
